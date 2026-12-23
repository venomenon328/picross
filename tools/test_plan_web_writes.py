"""Change-scoped C tests. A small persistent, CAS-capable synthetic GitHub counterpart."""
import base64
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager, nullcontext
import hashlib
from io import BytesIO
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from uuid import uuid4

from server.plan_web import admin, comments, resolve_batch
from server.plan_web.contracts import (FORMATS, RES, INBOX, COMMENTS, LIMIT, Fault, decode, document, encode, utc)
from server.plan_web.http import server
from server.plan_web.local import Runtime
from server.plan_web.provider import GitHub, BRANCH, MUTATION, READ_REF, READ_OID, StaleHead
from server.plan_web.security import Security, SHORT, LONG, b64
from server.plan_web.service import Service
from tools.plan_web import model, publication
from tools.plan_web.idea_resolution import FORMAT, parse_batch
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

    def test_rate_limit_blocks_retries_before_transport(self):
        headers = {"Retry-After": "17", "X-RateLimit-Remaining": "23"}
        error = HTTPError("https://api.github.com/graphql", 429, "Rate limit", headers, BytesIO())
        with patch.object(self.provider.http, "open", side_effect=error) as transport:
            for _ in range(2):
                with self.assertRaisesRegex(Fault, "rate_limited") as limited:
                    self.provider.read()
                self.assertGreaterEqual(limited.exception.error["retry_after_seconds"], 1)
            transport.assert_called_once()
        self.assertEqual(self.provider.usage(), {"calls": {"graphql": 1}, "quota": {"graphql_remaining": 23}})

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


def synthetic_snapshot(oid, parent, files):
    def tree(rows):
        contents = b"".join(("%o %s\0" % (r["mode"], r["name"])).encode() + bytes.fromhex(r["oid"])
                            for r in sorted(rows, key=lambda row: row["name"]))
        return dict(oid=hashlib.sha1(b"tree %d\0" % len(contents) + contents).hexdigest(), entries=rows)

    rows = []
    for path, value in files.items():
        raw = value.encode()
        blob = dict(oid=blob_id(raw), byteSize=len(raw), isTruncated=False, text=value)
        rows.append(dict(name=path.split("/")[1], mode=0o100644, type="blob", oid=blob["oid"], object=blob))
    folder = tree(rows)
    return dict(oid=oid, parents=dict(totalCount=int(bool(parent)), nodes=[{"oid": parent}] if parent else [],
                                     pageInfo={"hasNextPage": False}),
                tree=tree([dict(name="planning", mode=0o40000, type="tree", oid=folder["oid"], object=folder)]))


class SyntheticGitHub(GitHub):
    """Expose just the Git Data reads and GraphQL commit used by the real adapter."""
    def __init__(self, path):
        super().__init__("test/planning", "synthetic")
        self.path = path
        self.requests = []
        self.truncate = set()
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
        with self.lock:
            self.requests.append(payload["query"].split()[1].split("(")[0] if endpoint == "/graphql" else endpoint)
        if self.down:
            raise Fault("upstream_unavailable", retryable=True)
        if endpoint == "/graphql" and payload["query"] in (READ_REF, READ_OID):
            variables = payload["variables"]
            assert (variables["owner"], variables["name"]) == ("test", "planning")
            with closing(sqlite3.connect(self.path)) as db:
                oid = variables["oid"] if payload["query"] == READ_OID else db.execute("SELECT oid FROM ref").fetchone()[0]
                parent, files = db.execute("SELECT parent, files FROM commits WHERE oid=?", (oid,)).fetchone()
            target = synthetic_snapshot(oid, parent, json.loads(files))
            for row in target["tree"]["entries"][0]["object"]["entries"]:
                if "planning/" + row["name"] in self.truncate:
                    row["object"].update(isTruncated=True, text=row["object"]["text"][:12])
            repo = dict(nameWithOwner=self.repository)
            if payload["query"] == READ_REF:
                repo["ref"] = dict(name=BRANCH, prefix="refs/heads/", target=target)
            else:
                repo["object"] = target
            return {"data": {"repository": repo, "rateLimit": {"cost": 1}}}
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


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.github = SyntheticGitHub(Path(tmp.name) / "provider.db")

    def test_incomplete_or_unbound_response(self):
        query = {"query": READ_REF, "variables": {"owner": "test", "name": "planning"}}
        good = self.github.call("/graphql", query)
        # Re-read with a warm cache; invalid upstream bytes/metadata must still fail.
        self.github.read()
        for case in ("partial", "repository", "branch", "head", "parent", "more", "count", "root",
                     "extra", "missing", "tree_oid", "object_oid", "mode", "hash", "size", "text"):
            value = deepcopy(good)
            repo = value["data"]["repository"]
            ref = repo["ref"]
            target = ref["target"]
            directory, = target["tree"]["entries"]
            rows = directory["object"]["entries"]
            blob = rows[0]["object"]
            if case == "partial": value["errors"] = [{"message": "partial"}]
            if case == "repository": repo["nameWithOwner"] = "other/repo"
            if case == "branch": ref["prefix"] = "refs/tags/"
            if case == "head": target["oid"] = "x"
            if case == "parent": target["parents"].update(nodes=[{"oid": "x"}], totalCount=1)
            if case == "more": target["parents"]["pageInfo"]["hasNextPage"] = True
            if case == "count": target["parents"]["totalCount"] = 1
            if case == "root": directory["name"] = "elsewhere"
            if case == "extra": rows.append(rows[0] | {"name": "other"})
            if case == "missing": rows.pop()
            if case == "tree_oid": target["tree"]["oid"] = "9"*40
            if case == "object_oid": blob["oid"] = "9"*40
            if case == "mode": rows[0]["mode"] = 0o100755
            if case == "hash": blob["text"] = blob["text"].replace("{", "[", 1)
            if case == "size": blob["byteSize"] += 1
            if case == "text": blob["text"] = blob["text"][:-1]
            with self.subTest(case=case), patch.object(self.github, "call", return_value=value):
                with self.assertRaises(Fault): self.github.read()

    def test_oid_fallback_cache_isolation_and_capacity(self):
        self.github.truncate.add(INBOX)
        cold = self.github.read()
        fallback = "/git/blobs/" + blob_id(cold.blobs[INBOX])
        self.assertEqual(self.github.requests, ["PlanRead", fallback])
        cold.docs[INBOX]["entries"]["bogus"] = {}
        self.github.requests.clear()
        warm = self.github.read()
        self.assertEqual(warm.docs[INBOX]["entries"], {})
        self.assertEqual(self.github.requests, ["PlanRead"])
        self.github.cache_limit = 0
        self.github.read()
        self.github.requests.clear()
        self.github.read()
        self.assertEqual(self.github.requests, ["PlanRead", fallback])
        raw = warm.blobs[INBOX][:-1].ljust(LIMIT - 1) + b"\n"
        self.github.commit(warm.head, INBOX, raw)
        self.github.requests.clear()
        self.assertEqual(self.github.read().blobs[INBOX], raw)
        self.assertEqual(self.github.requests, ["PlanRead", "/git/blobs/" + blob_id(raw)])
        with self.assertRaisesRegex(Fault, "capacity_exceeded"):
            self.github.blob_bytes(dict(byteSize=LIMIT + 1, oid=blob_id(raw), isTruncated=True))

    def test_successor_after_mutation_uses_current_projection(self):
        service = Service(self.github, Mock(pending=Mock(return_value=None)))
        first, later = uid(), uid()
        commit = self.github.commit
        def followed(*args):
            oid = commit(*args)
            with patch.object(self.github, "commit", side_effect=commit):
                service.submit(dict(request_id=later, name="Zweiter Eingang"))
            return oid
        with patch.object(self.github, "commit", side_effect=followed):
            result = service.submit(dict(request_id=first, name="Erster Eingang"), expanded=True)
        self.assertEqual(result["data_head"], self.github.head())
        self.assertEqual({row["entry_id"] for row in result["open_ideas"]}, {first, later})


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

    def change_report(self, *, hidden=False, remove=False, status="assessed", matches=None):
        path = self.folder / "report.json"
        report = decode(path.read_bytes())
        report["chapters"] = [{"id": name, "name": name.title()} for name in ("nord", "sued")]
        familiarity = {"familiarity": None} if report["format"] == publication.REPORT_FORMAT else {}
        report["candidates"] = [dict(id="idee-tasse", assessment=dict(status="unreviewed", note=None, matches=[], **familiarity))]
        if remove:
            report["puzzles"] = []
            for name in ("images", "grids"):
                (self.folder / name / "pz-tasse.png").unlink()
                (self.folder / name).rmdir()
        else:
            report["puzzles"][0].update(visible=not hidden, assessment=dict(familiarity, note=None, status=status,
                matches=matches if matches is not None else [
                    {"chapter": "nord", "strength": "passend"}, {"chapter": "sued", "strength": "denkbar"}]))
        path.write_bytes(encode(report))
        (self.folder / "manifest.json").unlink()
        (self.folder / "manifest.json").write_bytes(encode(publication.manifest_for(self.folder, report["snapshot"])))

    def test_active_v3_to_v6_share_state_projections(self):
        fixture = publication_tests.PublicationTest()
        fixture.work, fixture.root, fixture.marker = self.work, self.runtime.root, self.runtime.marker
        admin.upgrade_comments(self.service, apply=True, expected=self.github.head())
        earlier = "2026-12-03T22:59:59Z"
        later = "2026-12-03T23:00:00Z"
        identifiers = [f"00000000-0000-4000-8000-{index:012d}" for index in (1, 2, 3)]
        for index, timestamp in ((2, later), (1, earlier), (0, later)):
            with patch.object(comments, "utc", return_value=timestamp):
                comments.write(self.service, dict(operation_id=identifiers[index],
                    report_context=self.report, subject=dict(kind="puzzle", id="pz-tasse"), text="Probe"))
        version_projections = {}
        for run, version in enumerate((publication.V3_REPORT_FORMAT, publication.V4_REPORT_FORMAT,
                                       publication.V5_REPORT_FORMAT, publication.REPORT_FORMAT,
                                       publication.V2_REPORT_FORMAT, publication.LEGACY_REPORT_FORMAT), 2):
            archive = fixture.fixture(run, version=version,
                                      status="selected" if version != publication.V3_REPORT_FORMAT else "none")
            self.identifier = fixture.publish(archive)
            self.folder = self.runtime.root / "snapshots" / self.identifier
            if version not in publication.WRITABLE_REPORT_FORMATS:
                with self.assertRaisesRegex(Fault, "report_incompatible"):
                    self.service.state()
                continue
            self.change_report()
            responses = {}
            with running(self.service, self.security) as port:
                for projection in (None, "expanded-v1", "expanded-v2"):
                    status, payload, _ = self.request(port, "state", projection=projection)
                    self.assertEqual(status, 200)
                    self.assertEqual(payload.pop("report")["snapshot_id"], self.identifier)
                    self.assertTrue(payload.pop("observed_at").endswith("Z"))
                    if projection == "expanded-v2":
                        self.assertEqual([(row["created_at"], row["comment_id"]) for row in payload["comments"]],
                                         [(earlier, identifiers[1]), (later, identifiers[0]), (later, identifiers[2])])
                    responses[projection] = payload
                if version in publication.BACKGROUND_REPORT_FORMATS:
                    image = self.folder / ("chapter-images/nord.png" if version in publication.ILLUSTRATED_REPORT_FORMATS
                                           else "backgrounds/pz-tasse.png")
                    self.assertTrue(image.is_file())
                    image.write_bytes(b"damaged")
                    status, payload, _ = self.request(port, "state", projection="expanded-v2")
                    self.assertEqual((status, payload["error"]["code"]), (503, "report_unavailable"))
            version_projections[version] = responses
        self.assertEqual(version_projections.keys(), publication.WRITABLE_REPORT_FORMATS)
        for responses in version_projections.values():
            self.assertEqual(responses, version_projections[publication.V3_REPORT_FORMAT])

    def request(self, port, path, body=None, *, method=None, cookie="", csrf="", origin=None, raw=None, projection=None):
        headers = {"Content-Type": "application/json", "X-Plan-Web-Request": "1", "Cookie": cookie,
                   "X-CSRF-Token": csrf, "Origin": self.cfg["origin"] if origin is None else origin}
        if projection is not None:
            headers["X-Plan-Web-Projection"] = projection
        method = method or ("GET" if body is None and raw is None else "POST")
        with closing(HTTPConnection("127.0.0.1", port, timeout=15)) as http:
            http.request(method, "/planung/api/v1/" + path, raw if raw is not None else encode(body) if body is not None else None, headers)
            r = http.getresponse()
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            return r.status, decode(r.read()), r.headers

    def intent(self, revision=0, chapter="nord"):
        return dict(operation_id=uid(), expected_revision=revision, chapter_id=chapter, report=self.report)

    def batch_decision(self, entry_id=None, *, status="rejected", **result):
        if entry_id is None:
            entry_id = uid()
            self.service.submit({"request_id": entry_id, "name": 'Motiv $(false) <script>x</script>'})
        return dict(entry_id=entry_id, expected_revision=1, operation_id=uid(), status=status,
                    resolution=result or dict(reason="Redaktioneller Testfall"))

    def batch_request(self, *rows, observed=None):
        batch_id, main = uid(), "a" * 40
        raw = encode(dict(format=FORMAT, batch_id=batch_id, observed_data_head=observed or self.github.head(),
                          decisions=list(rows)))
        return parse_batch(raw, batch_id, main)

    def test_batch_partial_completion_lost_reply_and_replay(self):
        admin.upgrade_comments(self.service, apply=True, expected=self.github.head())
        foreign = self.batch_decision()
        accepted = self.batch_decision(status="accepted", candidate_id="idee-tasse")
        duplicate = self.batch_decision(status="duplicate", kind="inbox", id=accepted["entry_id"], reason="Gleiches Motiv")
        wrong_revision = self.batch_decision() | {"expected_revision": 2}
        invalid_ref = self.batch_decision(status="duplicate", kind="inbox", id=uid(), reason="Fehlende Referenz")
        rejected = self.batch_decision()
        batch = self.batch_request(foreign, wrong_revision, accepted, duplicate, invalid_ref, rejected)
        self.service.resolve(foreign | {"operation_id": uid()}, lambda *_: None)
        before = self.github.read()
        chapters = {"nord": model.digest("nord")}
        assessment = dict(basis="d"*64, chapter_basis={"nord": chapters["nord"]}, outcome="assessed", note=None,
                          matches=[dict(chapter="nord", strength="denkbar", reason="Form")], preferred=None, familiarity=None)
        tree = {"tools/plan_web/candidates.json": encode({"idee-tasse": assessment}), model.PLAN: b"{}"}
        real_head = self.github.head
        self.github.lose = True
        with patch.object(self.github, "head", side_effect=lambda branch=BRANCH: (
                batch.integration if branch == "main" else real_head(branch))), \
                patch.object(self.github, "tree", return_value=([], tree)), \
                patch.object(self.github, "bytes", side_effect=lambda value: value), \
                patch.object(admin, "official", return_value={"idee-tasse": {"basis": "d"*64}}), \
                patch.object(model, "chapter_data", return_value=chapters):
            results = resolve_batch.run_batch(self.github, batch)
        self.assertEqual([row["status"] for row in results],
                         ["conflict", "conflict", "confirmed", "confirmed", "conflict", "confirmed"])
        after = self.github.read()
        self.assertEqual(after.docs[INBOX]["entries"][accepted["entry_id"]]["resolution"],
                         dict(candidate_id="idee-tasse", integration_commit=batch.integration))
        self.assertEqual(before.blobs[RES], after.blobs[RES])
        self.assertEqual(before.blobs[COMMENTS], after.blobs[COMMENTS])
        for item in (foreign, wrong_revision, invalid_ref):
            item_id = item["entry_id"]
            self.assertEqual(after.docs[INBOX]["entries"][item_id], before.docs[INBOX]["entries"][item_id])
        with patch.object(self.github, "head", return_value="b" * 40), patch.object(self.github, "commit") as commit:
            replay = resolve_batch.run_batch(self.github, batch)
        self.assertEqual([row["status"] for row in replay],
                         ["conflict", "conflict", "replayed", "replayed", "conflict", "replayed"])
        commit.assert_not_called()
        self.assertEqual(self.github.read().blobs, after.blobs)
        self.assertTrue(all(row["code"] == "credential_missing" for row in resolve_batch.run_batch(None, batch)))
        self.github.down = True
        self.assertTrue(all(row["status"] == "open_unconfirmed" for row in resolve_batch.run_batch(self.github, batch)))

    def test_batch_cas_preserves_concurrent_documents_and_competing_closure(self):
        admin.upgrade_comments(self.service, apply=True, expected=self.github.head())
        end = self.batch_decision()
        batch = self.batch_request(end)
        real_commit = self.github.commit
        adjacent = uid()
        comment = dict(operation_id=uid(), report_context=self.report, subject=dict(kind="puzzle", id="pz-tasse"),
                       text="Gleichzeitige Anmerkung")

        def intervene(*args):
            with patch.object(self.github, "commit", side_effect=real_commit):
                self.service.submit(dict(request_id=adjacent, name="Gleichzeitiger Eingang"))
                self.service.reserve("pz-tasse", self.intent())
                comments.write(self.service, comment)
            intervening.append(self.github.read())
            return real_commit(*args)

        intervening = []
        with patch.object(self.github, "commit", side_effect=lambda *args: (
                real_commit(*args) if intervening else intervene(*args))):
            result, = resolve_batch.run_batch(self.github, batch)
        self.assertEqual((result["status"], result["revision"]), ("confirmed", 2))
        after = self.github.read()
        concurrent, = intervening
        self.assertEqual(after.parents, [concurrent.head])
        self.assertEqual(after.blobs[RES], concurrent.blobs[RES])
        self.assertEqual(after.blobs[COMMENTS], concurrent.blobs[COMMENTS])
        self.assertEqual(after.docs[INBOX]["entries"][adjacent], concurrent.docs[INBOX]["entries"][adjacent])

        end = self.batch_decision()
        first = self.batch_request(end)
        second = self.batch_request(end | {"operation_id": uid()})
        self.github.barrier = threading.Barrier(2)
        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(lambda value: resolve_batch.run_batch(self.github, value)[0], (first, second)))
        self.assertCountEqual([row["status"] for row in outcomes], ["confirmed", "conflict"])
        self.assertEqual(self.github.read().docs[INBOX]["entries"][end["entry_id"]]["revision"], 2)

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

    def test_projected_http_and_transport(self):
        exp = {"projection": "expanded-v1"}
        with running(self.service, self.security) as port:
            def ask(*args, **kw):
                self.github.requests.clear()
                return self.request(port, *args, **kw)
            self.github = self.service.provider = SyntheticGitHub(self.github.path)
            for _ in range(2):
                status, state, headers = ask("state", **exp)
                self.assertEqual((status, headers["Vary"]), (200, "X-Plan-Web-Projection"))
                self.assertEqual(set(state), set("api_version report data_head observed_at reservations open_ideas".split()))
                self.assertEqual(self.github.requests, ["PlanRead"])
            self.assertNotIn("open_ideas", ask("state")[1])
            for route, body in [("ideas", None), ("session", None), ("ideas/" + uid(), None), ("unknown", {})]:
                self.assertEqual(ask(route, body, **exp)[0], 400)
            for bad in ["", "other", "expanded-v1, expanded-v1"]:
                self.assertEqual(ask("state", projection=bad)[0], 400)
            with closing(HTTPConnection("127.0.0.1", port)) as http:
                http.putrequest("GET", "/planung/api/v1/state")
                for _ in range(2):
                    http.putheader("X-Plan-Web-Projection", "expanded-v1")
                http.endheaders()
                self.assertEqual(http.getresponse().status, 400)
            ids = sorted(uid() for _ in range(3))
            with patch("server.plan_web.service.utc", return_value="2026-12-01T10:00:00Z"):
                for identifier in reversed(ids[:2]):
                    body = dict(request_id=identifier, name="<Tasse>")
                    status, result, _ = ask("ideas", body, **exp)
                    self.assertEqual(status, 201)
                    self.assertEqual(set(result), set("api_version replayed data_head entry observed_at open_ideas".split()))
                    self.assertEqual(self.github.requests, ["PlanRead", "PlanWrite", "PlanRead"])
            body = dict(request_id=ids[2], name="Neu")
            with patch("server.plan_web.service.utc", return_value="2026-12-02T10:00:00Z"):
                ask("ideas", body, **exp)
            status, result, _ = ask("ideas", body, **exp)
            self.assertEqual((status, self.github.requests), (200, ["PlanRead"]))
            expected = [dict(entry_id=i, name="Neu" if i == ids[2] else "<Tasse>") for i in [ids[2], *ids[:2]]]
            self.assertEqual(result["open_ideas"], expected)
            _, session, headers = ask("unlock", dict(code=self.cfg["code"], remember=False))
            intent = self.intent()
            auth = dict(method="PUT", cookie=headers["Set-Cookie"].split(";")[0], csrf=session["csrf_token"])
            for calls in [["PlanRead", "PlanWrite", "PlanRead"], ["PlanRead"]]:
                status, value, _ = ask("reservations/pz-tasse", intent, **exp, **auth)
                self.assertEqual((status, self.github.requests), (200, calls))
                self.assertEqual(set(value), set("api_version operation_id replayed applied_revision data_head report entry observed_at reservations open_ideas".split()))
                self.assertEqual(value["reservations"], [value["entry"]])
                self.assertEqual(value["open_ideas"], expected)
            self.assertEqual(set(ask("reservations/pz-tasse", intent, **auth)[1]),
                             set("api_version operation_id replayed applied_revision data_head report entry".split()))
            (self.runtime.root / "index.html").unlink()
            self.assertEqual(ask("state", **exp)[1]["error"]["code"], "report_unavailable")
            listing = ask("ideas")[1]
            self.assertEqual(set(listing), set("api_version data_head observed_at open_ideas".split()))
            self.assertEqual(listing["open_ideas"], expected)
            self.service.resolve(dict(entry_id=ids[2], operation_id=uid(), status="rejected", expected_revision=1,
                                      resolution={"reason": "Probe"}), lambda *args: None)
            closed = ask("ideas", body, **exp)[1]
            self.assertEqual((closed["entry"]["status"], closed["open_ideas"]), ("rejected", expected[1:]))
            self.assertEqual(set(ask("ideas", body)[1]), {"api_version","data_head","replayed","entry"})

    def test_http_write_committed_before_rate_limited_readback(self):
        exp = {"projection": "expanded-v1"}
        provider = self.service.provider = GitHub(self.github.repository, "synthetic")
        clock = Mock()
        clock.time.return_value = self.now
        limited, wrote = None, False

        def transport(request, *, timeout):
            nonlocal wrote
            payload = decode(request.data.decode())
            if wrote and limited == "readback-429":
                raise HTTPError(request.full_url, 429, "Rate limit", {"Retry-After": "17"}, BytesIO())
            value = self.github.call("/graphql", payload)
            response = BytesIO(encode(value))
            response.headers = {}
            if payload["query"] == MUTATION:
                wrote = True
                if limited == "remaining-zero":
                    response.headers = {"X-RateLimit-Remaining": "0",
                                        "X-RateLimit-Reset": str(int(clock.time()) + 16)}
            return response

        with (running(self.service, self.security) as port,
              patch.object(provider.http, "open", side_effect=transport),
              patch("server.plan_web.provider.time", clock)):
            _, session, headers = self.request(port, "unlock", dict(code=self.cfg["code"], remember=False))
            auth = dict(method="PUT", cookie=headers["Set-Cookie"].split(";")[0], csrf=session["csrf_token"])
            for revision, limit in enumerate(("remaining-zero", "readback-429")):
                reservation = self.intent(revision, chapter=("nord", "sued")[revision])
                idea = dict(request_id=uid(), name="Probe " + limit)
                for path, body, options in [("reservations/pz-tasse", reservation, auth), ("ideas", idea, {})]:
                    with self.subTest(path=path, limit=limit):
                        before = self.github.head()
                        limited, wrote = limit, False
                        calls = provider.calls["graphql"]
                        status, failure, headers = self.request(port, path, body, **exp, **options)
                        attempts = 2 if limit == "remaining-zero" else 3
                        self.assertEqual(provider.calls["graphql"] - calls, attempts)
                        self.assertEqual((status, failure["error"]["code"]), (429, "rate_limited"))
                        self.assertTrue(failure["error"]["retryable"])
                        delay = failure["error"]["retry_after_seconds"]
                        self.assertGreaterEqual(delay, 17)
                        self.assertEqual(headers["Retry-After"], str(delay))
                        head = self.github.head()
                        self.assertNotEqual(head, before)
                        snapshot = self.github.read()
                        self.assertEqual(snapshot.parents, [before])
                        marker = self.runtime.pending()
                        if options:
                            self.assertIsNotNone(marker)
                            stored = snapshot.docs[RES]["entries"]["pz-tasse"]
                            self.assertEqual(stored["last_operation"]["id"], body["operation_id"])
                            self.assertEqual(marker, dict(kind="reservation", expected_head=before,
                                             operation_id=body["operation_id"], puzzle_id="pz-tasse",
                                             payload_sha256=stored["last_operation"]["payload_sha256"],
                                             report=body["report"], started_at=marker["started_at"]))
                        else:
                            self.assertIsNone(marker)
                            self.assertEqual(snapshot.docs[INBOX]["entries"][body["request_id"]]["name"], body["name"])

                        self.assertEqual(self.request(port, path, body, **exp, **options)[0], 429)
                        self.assertEqual(provider.calls["graphql"] - calls, attempts)
                        self.assertEqual(self.runtime.pending(), marker)
                        limited = None
                        clock.time.return_value += delay
                        self.assertEqual(self.request(port, "state", **exp)[1]["data_head"], head)
                        status, replay, _ = self.request(port, path, body, **exp, **options)
                        self.assertEqual((status, replay["replayed"], replay["data_head"]), (200, True, head))
                        if options:
                            self.assertEqual(replay["operation_id"], body["operation_id"])
                            self.assertEqual(replay["applied_revision"], revision + 1)
                        else:
                            self.assertEqual(replay["entry"]["entry_id"], body["request_id"])
                        self.assertEqual(provider.calls["graphql"] - calls, attempts + 2)
                        self.assertEqual(self.github.head(), head)
                        self.assertIsNone(self.runtime.pending())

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

    def test_comments_history_http_and_replay(self):
        exp = dict(projection="expanded-v2")
        before = self.github.read()
        add = dict(operation_id=uid(), report_context=self.report, subject=dict(kind="idea", id="idee-tasse"),
                   text="  cafe\u0301\r\n<em>🔵</em> ")
        with running(self.service, self.security) as port:
            def ask(*args, **kwargs):
                return self.request(port, *args, **exp, **kwargs)
            self.assertEqual(ask("state")[1]["error"]["code"], "comments_not_initialized")
            self.assertEqual(ask("comments", add)[1]["error"]["code"], "comments_not_initialized")
            self.assertEqual(admin.upgrade_comments(self.service)["head"], before.head)
            with self.assertRaisesRegex(Fault, "write_conflict"):
                admin.upgrade_comments(self.service, apply=True, expected="d"*40)
            self.github.lose = True
            upgraded = admin.upgrade_comments(self.service, apply=True, expected=before.head)
            fresh = self.github.read()
            self.assertEqual((fresh.parents, fresh.head), ([before.head], upgraded["migration_commit"]))
            self.assertEqual({p: fresh.blobs[p] for p in before.blobs}, self.github.read(before.head).blobs)
            self.assertNotIn("comments", self.request(port, "state", projection="expanded-v1")[1])
            self.assertEqual(ask("state")[1]["comments"], [])
            self.assertEqual(self.request(port, "comments", add)[0], 400)
            self.assertEqual(ask("reservations/pz-tasse", self.intent(), method="PUT")[0], 401)
            inbox = ask("ideas", dict(name="Probe", request_id=uid()))[1]["entry"]["entry_id"]
            for target in [dict(kind="idea", id=inbox), dict(kind="idea", id="idee-fehlt"), dict(kind="puzzle", id="pz-fehlt")]:
                self.assertIn(ask("comments", add | {"subject": target})[0], (400, 404))
            self.assertEqual(ask("comments", raw=b" " * 16385)[0], 413)
            for bad in ["", "x"*1001, "\0Text", "\ud800"]:
                self.assertEqual(ask("comments", raw=json.dumps(add | {"text": bad}).encode())[0], 400)
            for expected_status, outcome in [(201, "created"), (200, "replayed")]:
                self.github.requests.clear()
                status, result, _ = ask("comments", add)
                self.assertEqual((status, result["outcome"]), (expected_status, outcome))
                self.assertEqual(self.github.requests, ["PlanRead", "PlanWrite", "PlanRead"] if status == 201 else ["PlanRead"])
                self.assertEqual(result["comments"][0]["text"], "café\n<em>🔵</em>")
            self.assertEqual(ask("comments", add | {"text": "anders"})[0], 409)
            drop = dict(operation_id=uid(), expected_revision=1, report_context=self.report)
            path = "comments/" + add["operation_id"]
            for body, outcome in [(drop, "deleted"), (drop, "replayed"), (drop | {"operation_id": uid()}, "already_deleted")]:
                value = ask(path, body, method="DELETE")[1]
                self.assertEqual((value["outcome"], value["comments"]), (outcome, []))
            self.assertEqual(ask(path, drop | {"expected_revision": 2}, method="DELETE")[0], 409)
            self.assertEqual(ask("comments", add)[1]["outcome"], "already_deleted")
            self.assertEqual(admin.upgrade_comments(self.service, apply=True, expected=before.head)["head"], value["data_head"])

    def test_comment_recovery_and_transfer_races(self):
        admin.upgrade_comments(self.service, apply=True, expected=self.github.head())
        target = dict(kind="idea", id="idee-tasse")
        add = dict(operation_id=uid(), report_context=self.report, subject=target, text="Erste")
        self.github.delay = True
        with self.assertRaisesRegex(Fault, "write_unconfirmed"):
            comments.write(self.service, add)
        self.assertEqual(self.runtime.pending()["kind"], "comment_create")
        restarted = Service(SyntheticGitHub(self.github.path), self.runtime)
        with self.assertRaisesRegex(Fault, "write_unconfirmed"):
            restarted.reserve("pz-tasse", self.intent())
        fixture = publication_tests.PublicationTest()
        fixture.work, fixture.root, fixture.marker = self.work, self.runtime.root, self.runtime.marker
        with self.assertRaisesRegex(ValueError, "Schreibmerker"):
            fixture.publish(fixture.fixture(2))
        self.github.delay = False
        self.github.call("/graphql", self.github.delayed)
        self.assertEqual(comments.write(restarted, add)["outcome"], "replayed")
        puzzle = dict(kind="puzzle", id="pz-tasse")
        other = add | dict(operation_id=uid(), subject=puzzle)
        comments.write(self.service, other)
        transfer = dict(operation_id=uid(), idea_id=target["id"], puzzle_id=puzzle["id"],
                        source_main="a"*40, target_main="b"*40)
        # Bind the technical source proofs independently of the synthetic data branch.
        original = {"ideas": {target["id"]}}
        integrated = {"ideas": set(), "content/puzzles/pz-tasse.json": dict(mode="100644", type="blob")}
        def tree(sha):
            return [], original if sha == transfer["source_main"] else integrated
        for parallel_delete in (False, True):
            with self.subTest(delete=parallel_delete), patch.object(self.github, "tree", side_effect=tree), \
                    patch.object(self.github, "head", return_value=transfer["target_main"]), \
                    patch.object(self.github, "contains", return_value=True), \
                    patch.object(self.github, "bytes", return_value=encode(dict(id="pz-tasse"))), \
                    patch.object(admin, "official", side_effect=lambda _, t: t["ideas"]):
                # Each run has an independent idea and immutable transfer.
                if parallel_delete:
                    target = dict(kind="idea", id="idee-zwei")
                    original["ideas"].add(target["id"])
                    transfer = transfer | dict(operation_id=uid(), idea_id=target["id"])
                    add = add | dict(operation_id=uid(), subject=target)
                    path = self.folder / "report.json"
                    report = decode(path.read_bytes())
                    report["candidates"].append(report["candidates"][0] | {"id": target["id"]})
                    path.write_bytes(encode(report))
                    manifest = self.folder / "manifest.json"
                    manifest.unlink()
                    manifest.write_bytes(encode(publication.manifest_for(self.folder, report["snapshot"])))
                    add["report_context"] = self.service.state()["report"]
                    comments.write(self.service, add)
                self.assertEqual(admin.transfer_comments(self.service, transfer)["active"], 1)
                self.github.barrier = threading.Barrier(2)
                with ThreadPoolExecutor(2) as pool:
                    mapped = pool.submit(admin.transfer_comments, self.service, transfer, apply=True)
                    if parallel_delete:
                        action = pool.submit(comments.write, self.service, dict(operation_id=uid(),
                            report_context=add["report_context"], expected_revision=1), add["operation_id"])
                    else:
                        action = pool.submit(comments.write, self.service, add | dict(operation_id=uid()))
                mapped.result()
                if action.exception():
                    self.assertFalse(parallel_delete)
                    self.assertEqual(action.exception().code, "operation_conflict")
                state = self.service.state(comments=True)["comments"]
                self.assertTrue(all(row["subject"] == puzzle for row in state))
                ids = {row["comment_id"] for row in state}
                self.assertIn(other["operation_id"], ids)
                self.assertEqual(add["operation_id"] in ids, not parallel_delete)
                self.assertEqual(comments.write(self.service, add)["outcome"],
                                 "already_deleted" if parallel_delete else "replayed")
                self.assertTrue(admin.transfer_comments(self.service, transfer, apply=True)["replayed"])
                with self.assertRaisesRegex(Fault, "operation_conflict"):
                    admin.transfer_comments(self.service, transfer | {"target_main": "d"*40}, apply=True)

    def test_stale_recommendations_can_be_reserved_provisionally(self):
        self.change_report(status="stale")
        self.report = self.service.state()["report"]
        first = self.service.reserve("pz-tasse", self.intent(chapter="nord"), expanded=True)
        self.assertEqual((first["entry"]["validity"], first["entry"]["reason"]),
                         ("needs_review", "assessment_stale"))
        self.assertEqual(first["reservations"], [first["entry"]])
        second_intent = self.intent(1, "sued")
        second = self.service.reserve("pz-tasse", second_intent)
        self.assertEqual((second["entry"]["chapter_id"], second["entry"]["validity"]), ("sued", "needs_review"))
        self.assertTrue(self.service.reserve("pz-tasse", second_intent)["replayed"])
        with self.assertRaisesRegex(Fault, "chapter_not_eligible"):
            self.service.reserve("pz-tasse", self.intent(2, "west"))
        self.change_report()
        current = self.service.state()
        self.assertEqual((current["reservations"][0]["validity"], current["reservations"][0]["revision"]), ("valid", 2))
        self.change_report(status="stale", matches=[{"chapter": "nord", "strength": "passend"}])
        self.report = self.service.state()["report"]
        with self.assertRaisesRegex(Fault, "chapter_not_eligible"):
            self.service.reserve("pz-tasse", self.intent(2, "sued"))
        self.change_report(hidden=True, status="stale")
        self.report = self.service.state()["report"]
        with self.assertRaisesRegex(Fault, "chapter_not_eligible"):
            self.service.reserve("pz-tasse", self.intent(2, "nord"))
        self.assertEqual(self.service.reserve("pz-tasse", self.intent(2, None))["entry"]["validity"], "cleared")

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
                          matches=[dict(chapter="nord", strength="denkbar", reason="Form")], preferred=None, familiarity=None)
        main.tree.return_value = [], {"tools/plan_web/candidates.json": encode({"idee-tasse": assessment}), model.PLAN: b"{}"}
        main.bytes.side_effect = lambda value: value
        with patch.object(admin, "official", return_value={"idee-tasse": {"basis":"d"*64}}), patch.object(model, "chapter_data", return_value=chapters):
            self.github.lose = True
            self.assertEqual(self.service.resolve(req, verify)["status"], "accepted")
        chapter = dict(id="nord", name="Nord", kind="geographic", scope="Norden")
        plan = dict(format=model.FORMER_PLAN_FORMAT, targets={}, chapters=[chapter], produced={})
        former = {key: value for key, value in assessment.items() if key != "familiarity"} | {
            "chapter_basis": {"nord": model.digest(chapter)}}
        with patch.object(admin, "official", return_value={"idee-tasse": {"basis": "d"*64}}):
            for version, review, accepted in ((model.FORMER_PLAN_FORMAT, former, True),
                                              (model.FORMER_PLAN_FORMAT, former | {"familiarity": None}, False),
                                              ("unknown", former, False)):
                main.tree.return_value = [], {"tools/plan_web/candidates.json": encode({"idee-tasse": review}),
                                              model.PLAN: encode(plan | {"format": version})}
                with self.subTest(version=version, accepted=accepted), (
                        nullcontext() if accepted else self.assertRaises(ValueError)):
                    verify(None, identifier, "accepted", result)
        main.contains.return_value = False
        self.assertEqual(self.service.resolve(req, verify)["revision"], 2)
        self.assertEqual(self.service.submit({"request_id":identifier, "name":"Tasse"})["entry"]["resolution"], result)
        second = uid()
        self.service.submit({"request_id":second, "name":"Becher"})
        duplicate = req | dict(entry_id=second, operation_id=uid(), status="duplicate",
                               resolution=dict(kind="inbox", id=identifier, reason="Gleiches Motiv"))
        self.assertEqual(self.service.resolve(duplicate, verify)["status"], "duplicate")
