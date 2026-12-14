"""PE-PFLEGE-B: own stock, replay on a newer main, conflicts and publication (#1115).

Synthetic content, a local bare Git origin and a fake GitHub API that merges by
writing the squash commit to the origin. No network, no real repository.
"""
import base64
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tests.puzzle_production.catalog_fixtures import registered
from tools.puzzle_editor import publication, stock as stocks
from tools.puzzle_production import catalog_io as io, editor_change as edit, puzzle_record


def git(cwd, *args, data=None):
    return subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(cwd), *args], check=True,
                          capture_output=True, input=data).stdout.decode().strip()


IDENT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
         "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


class FakeGitHub:
    """Just enough Git Data, pulls and checks API; merges into the bare origin."""

    def __init__(self, stock, origin):
        self.stock, self.origin = stock, origin
        self.refs, self.pulls, self.checks, self.mergeable = {}, {}, "success", [True]

    def api(self, path, method="GET", value=None):
        s = self.stock
        if path.startswith("git/commits/") and method == "GET":
            sha = path.rsplit("/", 1)[1]
            raw = s.text("cat-file", "commit", sha)
            head, _, message = raw.partition("\n\n")
            lines = head.splitlines()
            return {"sha": sha, "tree": {"sha": lines[0].split()[1]}, "message": message,
                    "parents": [{"sha": l.split()[1]} for l in lines if l.startswith("parent ")]}
        if path == "git/blobs":
            raw = base64.b64decode(value["content"])
            return {"sha": s.text("hash-object", "-w", "--stdin", data=raw)}
        if path == "git/trees":
            index = s.base/".fake-index"
            env = {"GIT_INDEX_FILE": str(index)}
            s.git("read-tree", value["base_tree"], env=env)
            for row in value["tree"]:
                if row["sha"] is None: s.git("update-index", "--force-remove", "--", row["path"], env=env)
                else: s.git("update-index", "--add", "--cacheinfo", "100644," + row["sha"] + "," + row["path"], env=env)
            tree = s.text("write-tree", env=env); index.unlink()
            return {"sha": tree}
        if path == "git/commits":
            sha = s.text("commit-tree", value["tree"], "-p", value["parents"][0], "-m", value["message"], env=IDENT)
            # GitHub stores the message as given; git adds a final newline.
            return {"sha": sha}
        if path.startswith("git/ref/heads/"):
            name = path.removeprefix("git/ref/heads/")
            if name not in self.refs:
                from tools.puzzle_production import github_rest
                raise github_rest.Failure("access", "missing", 404)
            return {"object": {"sha": self.refs[name]}}
        if path == "git/refs":
            self.refs[value["ref"].removeprefix("refs/heads/")] = value["sha"]; return {}
        if path.startswith("git/refs/heads/") and method == "DELETE":
            self.refs.pop(path.removeprefix("git/refs/heads/"), None); return None
        if path.startswith("pulls?"):
            return list(self.pulls.values())
        if path == "pulls":
            number = len(self.pulls) + 1
            self.pulls[number] = {"number": number, "state": "open", "merged": False, "merge_commit_sha": None,
                                  "head": {"ref": value["head"], "sha": self.refs[value["head"]]}, "base": {"ref": "main"},
                                  "title": value["title"]}
            return self.pulls[number]
        if path.startswith("commits/"):
            return {"total_count": 1, "check_runs": [{"name": "ci-required", "status": "completed", "conclusion": self.checks}]}
        if path.endswith("/merge"):
            pr = self.pulls[int(path.split("/")[1])]
            tree = s.text("rev-parse", value["sha"] + "^{tree}")
            main = s.text("ls-remote", "--", str(self.origin), "refs/heads/main").split()[0]
            s.fetch(main)
            squash = s.text("commit-tree", tree, "-p", main, "-m", value["commit_title"], env=IDENT)
            s.git("push", "--", str(self.origin), squash + ":refs/heads/main")
            pr.update(merged=True, merge_commit_sha=squash, state="closed"); return {}
        if path.startswith("pulls/"):
            pr = self.pulls[int(path.split("/")[1])]
            if method == "PATCH": pr.update(value); return pr
            pr["mergeable"] = self.mergeable.pop(0) if self.mergeable else True
            return pr
        raise AssertionError("unexpected API call " + method + " " + path)


class StockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory(prefix="pe-stock-base-")
        registered(Path(cls.fixture.name), stem="stock", save_slot="stock")

    @classmethod
    def tearDownClass(cls): cls.fixture.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="pe-stock-")
        home = Path(self.temp.name)
        self.source, self.origin = home/"source", home/"origin.git"
        shutil.copytree(Path(self.fixture.name)/"base", self.source)
        shutil.rmtree(self.source/".git", ignore_errors=True)
        git(home, "init", "-q", "--bare", str(self.origin))
        git(home, "init", "-q", "-b", "main", str(self.source))
        for key, value in (("user.name", "t"), ("user.email", "t@example.invalid")):
            git(self.source, "config", key, value)
        git(self.source, "add", "-A"); git(self.source, "commit", "-q", "-m", "base")
        git(self.source, "push", "-q", str(self.origin), "main")
        self.stock = stocks.Stock(home/"state", remote=str(self.origin))
        self.stock.setup()
        self.work = home/"work"
        self.pid = sorted(puzzle_record.inventory(self.stock.data))[0]

    def tearDown(self): self.temp.cleanup()

    def replay(self, name):
        work = self.work/name; work.mkdir(parents=True, exist_ok=True)
        with io.budget(300):
            return stocks.replay(self.stock.data, self.stock.queue/name, work, self.stock.entry(name))

    def change(self, metadata):
        request = {"id": self.pid, "metadata": metadata, "text": None, "profile": None, "reveal": None, "background": None}
        with io.budget(300):
            plan = edit.plan(self.stock.data, request)
            edit.apply(self.stock.data, plan)
        hashes = {p: {s: None if pair[s] is None else io.checksum(base64.b64decode(pair[s])) for s in ("old", "new")}
                  for p, pair in plan["changes"].items()}
        return self.stock.record(request, {}, hashes, "Test: " + json.dumps(metadata))

    def advance_main(self, path, text):
        git(self.source, "pull", "-q", str(self.origin), "main")
        target = self.source/path; target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        git(self.source, "add", "-A"); git(self.source, "commit", "-q", "-m", "other")
        git(self.source, "push", "-q", str(self.origin), "main")
        return git(self.source, "rev-parse", "HEAD")

    def record_bytes(self):
        return (self.stock.data/puzzle_record.path(self.pid)).read_bytes()

    def test_update_replays_own_change_on_newer_main(self):
        self.change({"visible": False})
        expected = self.record_bytes()
        main = self.advance_main("docs/other.md", "unrelated\n")
        self.assertEqual(publication.update(self.stock, self.replay, lambda _: None), main)
        self.assertEqual(self.stock.state(), {"format": stocks.STOCK, "base": main, "applied": 1})
        self.assertEqual(self.record_bytes(), expected)
        self.assertEqual((self.stock.data/"docs/other.md").read_text(encoding="utf-8"), "unrelated\n")

    def test_foreign_edit_blocks_and_main_change_of_same_record_conflicts(self):
        self.change({"name": "Neuer Name"})
        (self.stock.data/"docs").mkdir(exist_ok=True)
        (self.stock.data/"docs/foreign.md").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Fremde Änderungen"):
            publication.update(self.stock, self.replay, lambda _: None)
        (self.stock.data/"docs/foreign.md").unlink()
        record = json.loads((self.source/puzzle_record.path(self.pid)).read_text(encoding="utf-8"))
        record["name"] = "Auf main geändert"
        self.advance_main(puzzle_record.path(self.pid), json.dumps(record, ensure_ascii=False, indent=2) + "\n")
        with self.assertRaisesRegex(stocks.Conflict, "Konflikt"):
            publication.update(self.stock, self.replay, lambda _: None)
        self.assertEqual(self.stock.state()["applied"], 0)

    def test_drop_rebuilds_without_the_change_and_its_dependents(self):
        first = self.change({"visible": False})
        second = self.change({"name": "Zweiter Name"})
        self.assertEqual(self.stock.dependents(first), [first, second])
        self.assertEqual(self.stock.dependents(second), [second])
        state = self.stock.state()
        self.stock.reset(state["base"])
        for name in self.stock.dependents(first): self.stock.drop(name)
        publication.update(self.stock, self.replay, lambda _: None)
        record = json.loads(self.record_bytes())
        self.assertIs(record["visible"], True)
        self.assertNotEqual(record["name"], "Zweiter Name")
        self.assertFalse(self.stock.changed_paths())

    def test_tree_contains_only_own_changes_and_plan(self):
        self.change({"visible": False})
        main = self.stock.state()["base"]
        tree, changes = publication.local_tree(self.stock, main, "pe/test", publication.package_plan(["x"], "s"))
        paths = {row["path"] for row in changes}
        self.assertEqual(paths, {puzzle_record.path(self.pid), "game/data/registry.json", publication.plan_path("pe/test")})
        publication.check_changes(self.stock, changes, "pe/test")
        with self.assertRaisesRegex(ValueError, "Unerwartete Datei"):
            publication.check_changes(self.stock, changes + [{"path": "tools/x.py", "mode": "100644", "sha": "0", "status": "A"}], "pe/test")
        self.assertTrue(git(self.stock.data, "status", "--porcelain").strip())  # worktree index untouched

    def test_publish_merges_and_resets_stock_to_main(self):
        self.change({"visible": False})
        other = self.advance_main("docs/other.md", "unrelated\n")
        fake = FakeGitHub(self.stock, self.origin)
        fake.mergeable = [False]  # first attempt: main moved -> new attempt
        with patch.object(publication, "api", side_effect=fake.api), \
                patch.object(publication, "publisher_auth", return_value=_null()), \
                patch.object(publication, "CI_POLL_SECONDS", 0):
            result = publication.publish(self.stock, self.replay, lambda _: None, "gh")
        self.assertEqual(result["status"], "merged")
        main = git(self.source, "ls-remote", str(self.origin), "refs/heads/main").split()[0]
        self.assertNotEqual(main, other)
        self.assertEqual(self.stock.state(), {"format": stocks.STOCK, "base": main, "applied": 0})
        self.assertEqual(self.stock.entries(), [])
        self.assertFalse(self.stock.changed_paths())
        self.assertIs(json.loads(self.record_bytes())["visible"], False)
        plan = json.loads(self.stock.text("show", main + ":" + publication.plan_path(publication.last(self.stock)["branch"])))
        self.assertEqual(plan["format"], "development-ci-plan/v1")
        self.assertEqual(len(fake.pulls), 2)
        first, second = [publication.plan_path(fake.pulls[i]["head"]["ref"]) for i in (1, 2)]
        self.assertNotEqual(first, second)
        self.assertFalse(self.stock.text("ls-tree", main, "--", first))
        self.assertTrue(self.stock.text("ls-tree", fake.pulls[1]["head"]["sha"], "--", first))
        self.assertEqual(fake.pulls[1]["state"], "closed")
        self.assertIsNone(publication.load(self.stock))
        self.assertEqual(publication.last(self.stock)["pr"], 2)

    def test_bound_ref_journal_survives_lost_response_and_writer_change(self):
        self.change({"visible": False})
        fake = FakeGitHub(self.stock, self.origin)

        def lost(path, method="GET", value=None):
            result = fake.api(path, method, value)
            if path == "git/refs":
                raise ConnectionError("lost ref response")
            return result

        with (patch.object(publication, "publisher_auth", return_value=_null()),
              patch.object(publication, "api", side_effect=lost),
              patch.object(publication, "plan_path", return_value=".ci/package.json"),
              patch.object(publication.ci_plan, "inventory"),
              self.assertRaises(ConnectionError)):
            publication.publish(self.stock, self.replay, lambda _: None, "gh")
        saved = publication.load(self.stock)
        self.assertEqual(saved["commit"], fake.refs[saved["branch"]])
        self.assertEqual(saved["tree"], self.stock.text("rev-parse", saved["commit"] + "^{tree}"))
        with (patch.object(publication, "api", side_effect=fake.api),
              patch.object(publication, "publisher_auth", return_value=_null()),
              patch.object(publication, "local_tree", side_effect=AssertionError("rewrote journal"))):
            publication.publish(self.stock, self.replay, lambda _: None, "gh")
        self.assertEqual(fake.pulls[1]["head"], {"ref": saved["branch"], "sha": saved["commit"]})

    def test_failed_ci_stops_with_open_pr_and_resumes(self):
        self.change({"visible": False})
        fake = FakeGitHub(self.stock, self.origin)
        fake.checks = "failure"
        with patch.object(publication, "api", side_effect=fake.api), \
                patch.object(publication, "publisher_auth", return_value=_null()):
            with self.assertRaisesRegex(ValueError, "CI fehlgeschlagen"):
                publication.publish(self.stock, self.replay, lambda _: None, "gh")
            self.assertEqual(publication.load(self.stock)["step"], "ci")
            fake.checks = "success"
            self.assertEqual(publication.publish(self.stock, self.replay, lambda _: None, "gh")["pr"], 1)


    def test_http_apply_records_entry_and_update_task_replays_it(self):
        """HTTP plan/apply with the real worker records one replayable entry."""
        import http.client
        import time
        from tools.puzzle_editor.server import Service, API
        service = Service(self.stock.data, temporary=self.work.parent, state=self.stock.base.parent, stock=self.stock)
        service.bind()
        def call(route, body=None):
            conn = http.client.HTTPConnection("127.0.0.1", service.http.server_port, timeout=60)
            headers = {"X-PE-Session": service.secret}
            if body is not None: headers.update({"Origin": service.origin, "Content-Type": "application/json"})
            conn.request("POST" if body is not None else "GET", route, json.dumps(body).encode() if body is not None else None, headers)
            response = conn.getresponse(); value = json.loads(response.read()); conn.close()
            self.assertIn(response.status, (200, 202), value); return value
        def job(route, body):
            start = call(API+route, body)
            for _ in range(1200):
                state = call(API+"status")
                if state["job"]["id"] == start["job"] and state["job"]["state"] != "running":
                    self.assertEqual(state["job"]["state"], "done", state["job"]["error"]); return state["job"]["result"]
                time.sleep(.05)
            self.fail("job timeout")
        try:
            snapshot = call(API+"catalog")["snapshot"]
            detail = job("detail", {"id": self.pid, "snapshot": snapshot})
            # PE-PFLEGE-C: suggestions come from the worker, bound to the shown detail.
            offers = job("raster/offer", {"id": self.pid, "snapshot": detail["snapshot"], "upload": None})
            self.assertEqual(offers["definition_sha256"], detail["definition_sha256"])
            self.assertTrue(offers["candidates"])
            self.assertEqual(len(call(API+"status")["stock"]["entries"]), 0)
            # PE-PFLEGE-D: the prompt names the stock's main commit and writes nothing.
            shown = {"name": "Neu", "category": "Vögel", "reveal": detail["detail"]["runtime"]["reveal"], "background": None,
                     "palette": detail["raster"]["palette"], "raster": detail["raster"]["text"]}
            prompt = call(API+"prompt", {"id": self.pid, "snapshot": detail["snapshot"], "target": "raster",
                                         "wish": "Weniger Einzelzellen", "puzzle": shown})
            self.assertIn(self.stock.state()["base"], prompt["text"])
            self.assertIs(prompt["local"], False)
            plan = job("plan", {"snapshot": detail["snapshot"], "id": self.pid, "metadata": {"visible": False},
                                "text": None, "profile": None, "reveal": None, "background": None})
            self.assertNotIn("hashes", plan)
            job("apply", {"plan": plan["plan"], "id": self.pid})
            stock = call(API+"status")["stock"]
            self.assertEqual(len(stock["entries"]), 1)
            self.assertTrue(stock["entries"][0]["summary"].endswith(": ausgeblendet"))
            self.assertEqual(stock["applied"], 1)
            main = self.advance_main("docs/other.md", "x" + chr(10))
            self.assertEqual(job("stock/update", {})["main"], main)
            self.assertIs(json.loads(self.record_bytes())["visible"], False)
        finally:
            service.close()


class SummaryTests(unittest.TestCase):
    def test_labels_name_changes_and_categories(self):
        from tools.puzzle_editor.server import summary
        request = {"id": "pz-a", "metadata": {"visible": False, "name": "B"}, "text": "1", "profile": "line",
                   "reveal": None, "background": {"status": "none", "upload": None}}
        self.assertEqual(summary(request, {"metadata": {"name": "B"}}), "B: Name, ausgeblendet, Raster, Hintergrund")
        create = {"id": None, "metadata": [{"op": "category_create", "name": "Neu", "id": "cat-1"}]}
        after = [{"kind": "category", "id": "cat-1", "before": None, "after": {"name": "Neu"}}]
        self.assertEqual(summary(create, after), "Kategorie angelegt: Neu")
        rows = [{"kind": "puzzle", "id": "pz-a", "before": {"name": "A"}, "after": {"name": "A", "visible": False}}]
        self.assertEqual(summary({**request, "metadata": {"visible": False}, "text": None, "background": None}, rows), "A: ausgeblendet")
        from tools.puzzle_editor.server import replayable
        self.assertEqual(replayable({"id": None, "metadata": [{"op": "category_create", "name": "Neu"}]}, after)["metadata"][0]["id"], "cat-1")


class _null:
    def __enter__(self): return self
    def __exit__(self, *args): return False


if __name__ == "__main__":
    unittest.main()
