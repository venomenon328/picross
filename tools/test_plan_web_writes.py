"""Change-scoped C tests. A small persistent, CAS-capable synthetic GitHub counterpart."""
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch
from uuid import uuid4

from server.plan_web import admin
from server.plan_web.contracts import (FORMATS, RES, INBOX, Fault, decode, document, encode, utc)
from server.plan_web.http import server
from server.plan_web.local import Runtime
from server.plan_web.provider import GitHub, BRANCH, MUTATION, StaleHead
from server.plan_web.security import Security, SHORT, LONG, b64
from server.plan_web.service import Service
from tools.plan_web import model, publication
from tools import test_plan_web as publication_tests


def uid():
    return str(uuid4())


def blob_id(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


class ProviderCommitTest(unittest.TestCase):
    """Real adapter, synthetic GraphQL replies; no credentials or network."""

    def setUp(self):
        self.provider = GitHub("test/planning", "synthetic")
        self.expected, self.current = "1" * 40, "2" * 40
        self.raw = encode({"format": FORMATS[INBOX], "entries": {}})

    def commit_error(self, error, exception, code):
        response = {"data": {"createCommitOnBranch": None}, "errors": [error]}
        with patch.object(self.provider, "call", return_value=response) as call:
            with self.assertRaises(exception) as raised:
                self.provider.commit(self.expected, INBOX, self.raw)
            self.assertIs(type(raised.exception), exception)
            self.assertEqual(raised.exception.code, code)
        call.assert_called_once()
        self.assertEqual(call.call_args.args[0], "/graphql")
        self.assertEqual(call.call_args.args[1]["variables"]["input"]["expectedHeadOid"], self.expected)

    def test_explicit_head_conflicts(self):
        # The first and third replies reproduce the two shapes observed at A01;
        # the middle one retains the pre-existing fallback.
        errors = [
            {"type": "STALE_DATA", "path": ["createCommitOnBranch"],
             "message": f'Expected branch to point to "{self.expected}" but it did not. Pull and try again.'},
            {"type": "UNKNOWN", "message": f"Expected branch to point to {self.expected} but it did not"},
            {"type": "FORBIDDEN", "path": ["createCommitOnBranch"],
             "locations": [{"line": 2, "column": 3}],
             "message": f"is at {self.current} but expected {self.expected}"},
        ]
        for error in errors:
            with self.subTest(error=error):
                self.commit_error(error, StaleHead, "write_conflict")

    def test_other_errors_remain_unconfirmed(self):
        conflict = {"type": "FORBIDDEN", "path": ["createCommitOnBranch"],
                    "message": f"is at {self.current} but expected {self.expected}"}
        errors = [
            conflict | {"message": "Resource not accessible by personal access token"},
            conflict | {"message": f"is at {self.current} but expected {'3' * 40}"},
            conflict | {"message": f"is at {self.expected} but expected {self.expected}"},
            conflict | {"message": f"is at 123 but expected {self.expected}"},
            conflict | {"message": conflict["message"] + " (permission denied)"},
            conflict | {"path": ["anotherMutation"]},
            conflict | {"path": None},
            conflict | {"type": "UNKNOWN"},
        ]
        for error in errors:
            with self.subTest(error=error):
                self.commit_error(error, Fault, "write_unconfirmed")

    def test_success_and_exact_mutation(self):
        with patch.object(self.provider, "call", return_value={
            "data": {"createCommitOnBranch": {"commit": {"oid": self.current}}}
        }) as call:
            self.assertEqual(self.provider.commit(self.expected, INBOX, self.raw), self.current)
        call.assert_called_once_with("/graphql", {"query": MUTATION, "variables": {"input": {
            "branch": {"repositoryNameWithOwner": "test/planning", "branchName": BRANCH},
            "expectedHeadOid": self.expected, "message": {"headline": "Update planning data"},
            "fileChanges": {"additions": [{"path": INBOX,
                                           "contents": base64.b64encode(self.raw).decode()}]},
        }}})


class SyntheticGitHub(GitHub):
    """Expose just the Git Data reads and GraphQL commit used by the real adapter."""
    def __init__(self, path):
        super().__init__("test/planning", "synthetic")
        self.path = path
        self.delay = self.lose = self.down = False
        self.barrier = None
        self.delayed = None
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS commits(oid TEXT PRIMARY KEY, parent TEXT, files TEXT);
                CREATE TABLE IF NOT EXISTS ref(oid TEXT);
            """)
            if not db.execute("SELECT oid FROM ref").fetchone():
                migration = dict(source_main="f"*40, puzzles_sha256="b"*64, candidates_sha256="c"*64,
                                 completed_at=utc(), imported_puzzles=0)
                data = {RES: encode(dict(format=FORMATS[RES], entries={}, migration=migration)).decode(),
                        INBOX: encode(dict(format=FORMATS[INBOX], entries={})).decode()}
                oid = "1" * 40
                db.execute("INSERT INTO commits VALUES(?,?,?)", (oid, None, json.dumps(data)))
                db.execute("INSERT INTO ref VALUES(?)", (oid,))
                db.commit()

    def call(self, endpoint, payload=None):
        if self.down:
            raise Fault("upstream_unavailable", retryable=True)
        if endpoint == "/graphql":
            self.assert_mutation(payload)
            if self.delay:
                self.delayed = payload
                raise Fault("upstream_unavailable", retryable=True)
            barrier = self.barrier
            if barrier:
                barrier.wait(timeout=5)
                self.barrier = None
        with closing(sqlite3.connect(self.path)) as db:
            if endpoint == "/graphql":
                db.execute("BEGIN IMMEDIATE")
            head = db.execute("SELECT oid FROM ref").fetchone()[0]
            if endpoint == "/graphql":
                args = payload["variables"]["input"]
                if args["expectedHeadOid"] != head:
                    return {"errors": [{"type": "STALE_DATA", "message": "head changed"}]}
                addition, = args["fileChanges"]["additions"]
                files = json.loads(db.execute("SELECT files FROM commits WHERE oid=?", (head,)).fetchone()[0])
                files[addition["path"]] = base64.b64decode(addition["contents"]).decode()
                oid = hashlib.sha1((head + json.dumps(files)).encode()).hexdigest()
                db.execute("INSERT INTO commits VALUES(?,?,?)", (oid, head, json.dumps(files)))
                db.execute("UPDATE ref SET oid=?", (oid,))
                db.commit()
                if self.lose:
                    self.lose = False
                    raise Fault("write_unconfirmed", retryable=True)
                return {"data": {"createCommitOnBranch": {"commit": {"oid": oid}}}}
            if endpoint == "/git/ref/heads/" + BRANCH:
                return {"ref": "refs/heads/" + BRANCH, "object": {"type": "commit", "sha": head}}
            if endpoint.startswith("/compare/"):
                ancestor, target = endpoint[9:].split("?")[0].split("...")
                cursor = target
                while cursor and cursor != ancestor:
                    cursor = db.execute("SELECT parent FROM commits WHERE oid=?", (cursor,)).fetchone()[0]
                return {"status": "ahead" if cursor else "diverged", "merge_base_commit": {"sha": cursor}}
            oid = endpoint.rsplit("/", 1)[1].split("?")[0]
            if endpoint.startswith("/git/blobs/"):
                for (files,) in db.execute("SELECT files FROM commits"):
                    for raw in json.loads(files).values():
                        raw = raw.encode()
                        if blob_id(raw) == oid:
                            return dict(sha=oid, size=len(raw), content=base64.b64encode(raw).decode(), encoding="base64")
            parent, files = db.execute("SELECT parent, files FROM commits WHERE oid=?", (oid,)).fetchone()
            if endpoint.startswith("/git/commits/"):
                return dict(sha=oid, tree={"sha": oid}, parents=[{"sha": parent}] if parent else [])
            assert endpoint == "/git/trees/" + oid + "?recursive=1"
            rows = [dict(path="planning", mode="040000", type="tree")]
            for path, value in json.loads(files).items():
                raw = value.encode()
                rows.append(dict(path=path, mode="100644", type="blob", sha=blob_id(raw), size=len(raw)))
            return dict(sha=oid, truncated=False, tree=rows)

    def assert_mutation(self, payload):
        assert payload["query"] == MUTATION
        args = payload["variables"]["input"]
        assert args["branch"] == {"repositoryNameWithOwner": self.repository, "branchName": BRANCH}
        assert set(args["fileChanges"]) == {"additions"}
        item, = args["fileChanges"]["additions"]
        assert item["path"] in FORMATS


def secrets_config():
    return dict(code=b64(secrets.token_bytes(16)), key=b64(secrets.token_bytes(32)),
                auth_epoch=b64(secrets.token_bytes(16)), origin="https://planung.test", base_path="/planung/")


@contextmanager
def running(service, security):
    http = server(service, security, 0)
    thread = threading.Thread(target=http.serve_forever)
    thread.start()
    try:
        yield http.server_port
    finally:
        http.shutdown()
        thread.join()
        http.server_close()


@unittest.skipUnless(os.name == "posix", "POSIX publication/service locks")
class WriteTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        root = self.work / "public"
        root.mkdir()
        state = self.work / "state"
        state.mkdir()
        self.runtime = Runtime(root, state)
        self.runtime.write_marker(None)
        self.github = SyntheticGitHub(self.work / "synthetic.db")
        self.service = Service(self.github, self.runtime)
        self.cfg = secrets_config()
        self.now = 1800000000
        self.security = Security(state, self.cfg, clock=lambda: self.now)
        self.security.initialize()
        fixture = publication_tests.PublicationTest()
        fixture.work, fixture.root, fixture.marker = self.work, root, self.runtime.marker
        self.archive = fixture.fixture(1)
        self.identifier = fixture.publish(self.archive)
        self.folder = root / "snapshots" / self.identifier
        self.change_report()
        self.report = self.service.state()["report"]

    def change_report(self, *, hidden=False, remove=False):
        path = self.folder / "report.json"
        report = decode(path.read_bytes())
        report["chapters"] = [{"id": name, "name": name.title()} for name in ("nord", "sued")]
        if remove:
            report["puzzles"] = []
            for name in ("images", "grids"):
                (self.folder / name / "pz-tasse.png").unlink()
        else:
            report["puzzles"][0].update(visible=not hidden, assessment=dict(note=None, status="assessed",
                matches=[{"chapter": "nord", "strength": "passend"}, {"chapter": "sued", "strength": "denkbar"}]))
        path.write_bytes(encode(report))
        (self.folder / "manifest.json").unlink()
        (self.folder / "manifest.json").write_bytes(encode(publication.manifest_for(self.folder, report["snapshot"])))

    def request(self, port, path, body=None, *, method=None, cookie="", csrf="", origin=None, raw=None):
        headers = {"Content-Type": "application/json", "X-Plan-Web-Request": "1", "Cookie": cookie,
                   "X-CSRF-Token": csrf, "Origin": self.cfg["origin"] if origin is None else origin}
        method = method or ("GET" if body is None and raw is None else "POST")
        with closing(HTTPConnection("127.0.0.1", port, timeout=15)) as http:
            http.request(method, "/planung/api/v1/" + path, raw if raw is not None else encode(body) if body is not None else None, headers)
            r = http.getresponse()
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            return r.status, decode(r.read()), r.headers

    def intent(self, revision=0, chapter="nord"):
        return dict(operation_id=uid(), expected_revision=revision, chapter_id=chapter, report=self.report)

    def test_http_access_quota_session_lifecycle_and_durability(self):
        intent = self.intent()
        path = "reservations/pz-tasse"
        with running(self.service, self.security) as port:
            ask = lambda *a, **kw: self.request(port, *a, **kw)
            self.assertEqual(ask(path, intent, method="PUT")[0], 401)
            self.assertEqual(ask("unlock", {"code": "wrong", "remember": False})[0], 401)
            self.assertEqual(ask("ideas", {}, origin="null")[0], 403)
            self.assertEqual(ask("ideas", raw=b"x"*4097)[0], 413)
            self.assertEqual(ask("ideas", raw=b'{"name":"a","name":"b"}')[0], 400)
            self.assertEqual(ask("ideas?branch=main", {})[0], 400)
            self.assertEqual(ask("state", {})[0], 405)
            self.assertEqual(ask("anything")[0], 404)
            self.assertEqual(ask("ideas", dict(request_id=uid(), name="a\nb"))[0], 422)
            self.assertEqual(ask("ideas", dict(request_id=uid(), name="a"*161))[0], 422)
            for remember in [False, True]:
                status, session, headers = ask("unlock", dict(code=self.cfg["code"], remember=remember))
                self.assertEqual(status, 200)
                attrs = headers["Set-Cookie"]
                self.assertEqual("Max-Age=" in attrs, remember)
                self.assertEqual("Expires=" in attrs, remember)
                self.assertIn("HttpOnly; SameSite=Strict", attrs)
                cookie = attrs.split(";")[0]
                self.assertEqual(ask("session", cookie=cookie)[1], session)
                self.now += LONG if remember else SHORT
                self.assertFalse(ask("session", cookie=cookie)[1]["editing"])
            _, session, headers = ask("unlock", dict(code=self.cfg["code"], remember=False))
            cookie = headers["Set-Cookie"].split(";")[0]
            self.assertEqual(ask(path, intent, method="PUT", cookie=cookie)[0], 403)
            self.assertEqual(ask(path, intent, method="PUT", cookie=cookie, csrf=session["csrf_token"])[0], 200)
            self.assertEqual(ask("logout", {}, cookie=cookie, csrf=session["csrf_token"])[0], 200)
        with running(self.service, Security(self.runtime.state, self.cfg, clock=lambda: self.now)) as port:
            self.assertEqual(self.request(port, path, intent, method="PUT", cookie=cookie, csrf=session["csrf_token"])[0], 401)
            self.assertEqual(self.request(port, "logout", {}, cookie=cookie)[0], 200)
            self.assertEqual(self.request(port, "state")[1]["reservations"][0]["revision"], 1)
        self.security.limits["ideas_ip"] = (600, 1)
        with running(self.service, self.security) as port:
            body = dict(request_id=uid(), name="  cafe\u0301  ")
            self.assertEqual(self.request(port, "ideas", body)[1]["entry"]["name"], "café")
            head = self.github.head()
            status, value, headers = self.request(port, "ideas", body)
            self.assertEqual(status, 429)
            self.assertEqual(int(headers["Retry-After"]), value["error"]["retry_after_seconds"])
            self.assertEqual(self.github.head(), head)
            (self.runtime.state / "security.json").write_bytes(b"{}")
            self.assertEqual(self.request(port, "unlock", dict(code=self.cfg["code"], remember=False))[0], 503)

    def test_rotation_and_strict_data(self):
        session, header = self.security.authorize("unlock", "", "", "127.0.0.1", dict(code=self.cfg["code"], remember=True))
        partial = Security(self.runtime.state, self.cfg | {"code": secrets_config()["code"]})
        with self.assertRaises(Fault):
            partial.load(self.now)
        rotated = Security(self.runtime.state, secrets_config(), clock=lambda: self.now)
        with self.assertRaises(Fault):
            rotated.load(self.now)
        rotated.save(rotated.initial())
        self.assertFalse(rotated.authorize("read", header.split(";")[0], "", "127.0.0.1", {})[0]["editing"])
        self.assertTrue(session["editing"])
        from server.plan_web.__main__ import provider_probe
        with patch.object(self.github, "head", wraps=self.github.head) as read_head:
            read_head.side_effect = lambda branch=BRANCH: "f"*40 if branch == "main" else GitHub.head(self.github)
            self.assertEqual(provider_probe(self.github, self.github.repository)["changed"], INBOX)
        raw = self.github.read().blobs[INBOX]
        for invalid in [b"\xef\xbb\xbf" + raw, raw.replace(b"\n", b"\r\n"), raw[:-1],
                        encode({"format": FORMATS[INBOX], "entries": [], "extra": 1})]:
            with self.assertRaises(Fault):
                document(INBOX, invalid)

    def test_two_writers_replay_clear_and_delayed_commit(self):
        reserve = lambda request: self.service.reserve("pz-tasse", request)
        first = self.intent()
        self.github.lose = True
        self.assertEqual(reserve(first)["applied_revision"], 1)
        self.assertTrue(reserve(first)["replayed"])
        with self.assertRaisesRegex(Fault, "operation_conflict"):
            reserve(first | {"chapter_id": "sued"})
        with ThreadPoolExecutor(2) as pool:
            outcomes = [pool.submit(reserve, self.intent(1, chapter)) for chapter in ("sued", None)]
        self.assertEqual(sum(f.exception() is None for f in outcomes), 1)
        with self.assertRaisesRegex(Fault, "revision_conflict"):
            reserve(first)
        self.github.barrier = threading.Barrier(2)
        with ThreadPoolExecutor(2) as pool:
            idea = pool.submit(self.service.submit, {"request_id": uid(), "name": "Kanne"})
            reservation = pool.submit(reserve, self.intent(2, "nord"))
            self.assertEqual(idea.result()["entry"]["name"], "Kanne")
            self.assertEqual(reservation.result()["entry"]["revision"], 3)
        delayed = self.intent(3, None)
        self.github.delay = True
        with self.assertRaisesRegex(Fault, "write_unconfirmed"):
            reserve(delayed)
        restarted = Service(SyntheticGitHub(self.github.path), self.runtime)
        with self.assertRaisesRegex(Fault, "write_unconfirmed"):
            restarted.reserve("pz-tasse", self.intent(3, None))
        fixture = publication_tests.PublicationTest()
        fixture.work, fixture.root, fixture.marker = self.work, self.runtime.root, self.runtime.marker
        newer = fixture.fixture(2)
        with self.assertRaisesRegex(ValueError, "Schreibmerker"):
            fixture.publish(newer)
        self.github.delay = False
        self.github.call("/graphql", self.github.delayed)
        self.assertTrue(restarted.reserve("pz-tasse", delayed)["replayed"])
        self.assertIsNone(self.runtime.pending())
        self.assertEqual(restarted.state()["reservations"][0]["validity"], "cleared")
        fixture.publish(newer)

    def test_old_report_orphan_and_idea_outage(self):
        self.service.reserve("pz-tasse", self.intent())
        self.change_report(hidden=True)
        state = self.service.state()
        self.assertNotEqual(self.report, state["report"])
        self.assertEqual(state["reservations"][0]["reason"], "puzzle_hidden")
        with self.assertRaisesRegex(Fault, "report_conflict"):
            self.service.reserve("pz-tasse", self.intent(1, "sued"))
        self.change_report(remove=True)
        self.report = self.service.state()["report"]
        self.assertEqual(self.service.reserve("pz-tasse", self.intent(1, None))["entry"]["validity"], "cleared")
        self.github.down = True
        with self.assertRaisesRegex(Fault, "upstream_unavailable"):
            self.service.state()
        self.github.down = False
        (self.runtime.root / "index.html").unlink()
        body = {"request_id": uid(), "name": "Kanne"}
        self.assertFalse(self.service.submit(body)["replayed"])
        self.assertTrue(self.service.submit(body)["replayed"])
        with self.assertRaisesRegex(Fault, "operation_conflict"):
            self.service.submit(body | {"name": "Tasse"})

    def test_migration_reports_all_legacy_values_and_preserves_later_entries(self):
        from unittest.mock import Mock
        p = Mock()
        main = "f"*40
        p.contains.return_value = True
        p.head.return_value = main
        source = {"tools/plan_web/puzzles.json": encode({"pz-tasse": {"preferred": "nord"}, "pz-other": {"preferred": "no"}}),
                  "tools/plan_web/candidates.json": encode({"idee-tasse": {"preferred": "nord"}})}
        p.tree.return_value = [], source
        p.bytes.side_effect = lambda value: value
        service = Service(p, self.runtime)
        plan = admin.initialize(service, main)
        self.assertEqual(set(plan["issues"]), {"puzzles/pz-other", "candidates/idee-tasse"})
        self.assertEqual(plan["imports"], {"pz-tasse": "nord"})
        p.head.side_effect = lambda branch=BRANCH, optional=False: main if branch == "main" else None
        with self.assertRaisesRegex(ValueError, "Altvormerkungen"):
            admin.initialize(service, main, apply=True)
        source["tools/plan_web/puzzles.json"] = encode({"pz-tasse": {"preferred": "nord"}})
        source["tools/plan_web/candidates.json"] = encode({})
        from server.plan_web.provider import Snapshot
        storage = {}
        def prepare(docs):
            storage["root"] = Snapshot("b"*40, [], {k:encode(v) for k,v in docs.items()}, docs)
            return storage["root"]
        p.prepare_root.side_effect = prepare
        p.create_ref.side_effect = lambda oid: storage.update(head=oid)
        p.head.side_effect = lambda branch=BRANCH, optional=False: main if branch == "main" else storage.get("head")
        p.read.side_effect = lambda head: storage["root"]
        initial = admin.initialize(service, main, apply=True)
        from copy import deepcopy
        later = deepcopy(storage["root"])
        later.parents, later.head = [storage["root"].head], "c"*40
        later.docs[RES]["entries"]["pz-tasse"].update(chapter_id=None, revision=2)
        storage["head"] = later.head
        p.read.side_effect = lambda head: later if head == later.head else storage["root"]
        self.assertEqual(admin.initialize(service, main, apply=True), initial | {"head": later.head})
        self.assertIsNone(later.docs[RES]["entries"]["pz-tasse"]["chapter_id"])
        self.assertEqual(p.create_ref.call_count, 1)

    def test_verified_closure_and_historical_read(self):
        identifier = uid()
        self.service.submit({"request_id": identifier, "name": "Tasse"})
        result = dict(candidate_id="idee-tasse", integration_commit="a"*40)
        req = dict(entry_id=identifier, operation_id=uid(), expected_revision=1, status="accepted", resolution=result)
        from unittest.mock import Mock
        main = Mock()
        main.contains.return_value = False
        verify = lambda *a: admin.verify_closure(main, *a)
        with self.assertRaises(ValueError):
            self.service.resolve(req, verify)
        main.contains.return_value = True
        chapters = {"nord": model.digest("nord")}
        assessment = dict(basis="d"*64, chapter_basis={"nord": chapters["nord"]}, outcome="assessed", note=None,
                          matches=[dict(chapter="nord", strength="denkbar", reason="Form")], preferred=None)
        main.tree.return_value = [], {"tools/plan_web/candidates.json": encode({"idee-tasse": assessment}), model.PLAN: b"{}"}
        main.bytes.side_effect = lambda value: value
        with patch.object(admin, "official", return_value={"idee-tasse": {"basis":"d"*64}}), patch.object(model, "chapter_data", return_value=chapters):
            self.github.lose = True
            self.assertEqual(self.service.resolve(req, verify)["status"], "accepted")
        main.contains.return_value = False
        self.assertEqual(self.service.resolve(req, verify)["revision"], 2)
        self.assertEqual(self.service.submit({"request_id":identifier, "name":"Tasse"})["entry"]["resolution"], result)
        second = uid()
        self.service.submit({"request_id":second, "name":"Becher"})
        duplicate = req | dict(entry_id=second, operation_id=uid(), status="duplicate",
                               resolution=dict(kind="inbox", id=identifier, reason="Gleiches Motiv"))
        self.assertEqual(self.service.resolve(duplicate, verify)["status"], "duplicate")
