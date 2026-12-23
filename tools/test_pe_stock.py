"""PE-PFLEGE-B: own stock, replay on a newer main, conflicts and publication (#1115).

Synthetic content, a local bare Git origin and a fake GitHub API that merges by
writing the squash commit to the origin. No network, no real repository.
"""
from copy import deepcopy
from hashlib import sha256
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
        self.merges = []
        self.run = None
        self.jobs = []

    def test_merge(self, pr):
        s = self.stock
        base = s.remote_main()
        if not s.has_commit(base):
            s.git("fetch", "--no-tags", "--no-write-fetch-head", "--", str(self.origin), "main")
        head = pr["head"]["sha"]
        tree = s.text("merge-tree", "--write-tree", base, head)
        pr["base"]["sha"] = base
        pr["merge_commit_sha"] = s.text("commit-tree", tree, "-p", base, "-p", head, "-m", "test", env=IDENT)

    def schedule(self, pr):
        head, base, merge = pr["head"]["sha"], pr["base"]["sha"], pr["merge_commit_sha"]
        branch = pr["head"]["ref"]
        repo = {"full_name": "venomenon328/picross"}
        run = 1 if not self.run else self.run["id"] + 1
        self.run = dict(id=run, run_attempt=1, path=".github/workflows/ci-modular.yml", event="pull_request",
                        head_sha=head, head_branch=branch, repository=repo, head_repository=repo,
                        status="completed", conclusion="success")
        path = publication.ci_plan.plan_path(repo["full_name"], branch)
        if not self.stock.text("ls-tree", head, "--", path):
            path = ".ci/package.json"
        digest = sha256(self.stock.git("show", head + ":" + path)).hexdigest()
        self.jobs = []
        for i, (name, step) in enumerate((
                ("docs", f"PR {pr['number']} / {head} / {base} / {merge}"),
                ("verify (source)", "Verify"), ("ci-required", f"Plan {path} / {digest}"))):
            self.jobs.append(dict(name=name, id=run * 10 + i, run_id=run, run_attempt=1, head_sha=head,
                                  status="completed", conclusion="success",
                                  steps=[dict(name=step, status="completed", conclusion="success")]))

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
                if row["sha"] is None: s.git("update-index", "--force-remove", "--", row["path"], cwd=s.data, env=env)
                else: s.git("update-index", "--add", "--cacheinfo", "100644," + row["sha"] + "," + row["path"], env=env)
            tree = s.text("write-tree", env=env); index.unlink()
            return {"sha": tree}
        if path == "git/commits":
            sha = s.text("commit-tree", value["tree"], "-p", value["parents"][0], "-m", value["message"], env=IDENT)
            # GitHub stores the message as given; git adds a final newline.
            return {"sha": sha}
        if path == "git/ref/heads/main":
            return {"object": {"sha": s.remote_main()}}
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
            repo = {"full_name": "venomenon328/picross"}
            pr = self.pulls[number] = {"number": number, "state": "open", "merged": False,
                                       "head": {"ref": value["head"], "sha": self.refs[value["head"]], "repo": repo},
                                       "base": {"ref": "main", "repo": repo}, "title": value["title"]}
            self.test_merge(pr)
            self.schedule(pr)
            return deepcopy(pr)
        if path.startswith("commits/"):
            checks = [dict(j, conclusion=self.checks) for j in self.jobs]
            return {"total_count": len(checks), "check_runs": checks}
        if path.startswith("actions/workflows/ci-modular.yml/runs?"):
            return {"workflow_runs": [self.run] if self.run else []}
        if self.run and path == f"actions/runs/{self.run['id']}/attempts/1/jobs?per_page=100":
            return {"total_count": len(self.jobs), "jobs": self.jobs}
        if path.endswith("/merge"):
            pr = self.pulls[int(path.split("/")[1])]
            self.merges.append((pr["number"], value["sha"], pr["base"]["sha"], pr["merge_commit_sha"]))
            tree = s.text("rev-parse", pr["merge_commit_sha"] + "^{tree}")
            main = s.text("ls-remote", "--", str(self.origin), "refs/heads/main").split()[0]
            s.fetch(main)
            squash = s.text("commit-tree", tree, "-p", main, "-m", value["commit_title"], env=IDENT)
            s.git("push", "--", str(self.origin), squash + ":refs/heads/main")
            pr.update(merged=True, merge_commit_sha=squash, state="closed"); return {}
        if path.startswith("pulls/"):
            pr = self.pulls[int(path.split("/")[1])]
            if method == "PATCH": pr.update(value); return pr
            pr["mergeable"] = self.mergeable.pop(0) if self.mergeable else True
            return deepcopy(pr)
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

    def test_palette_service_and_queue(self):
        from tools.puzzle_editor.server import Service
        service = Service(self.stock.data, stock=self.stock, state=self.work)
        try:
            self.check_palette_service(service)
        finally:
            service.close()

    def check_palette_service(self, service):

        def job(action, **body):
            getattr(service, action)(dict(body, id=self.pid))
            thread = service.thread
            if thread:
                thread.join(30)
            result = service.status()["job"]
            self.assertEqual(result["state"], "done", result["error"])
            return result["result"]

        def detail():
            return job("detail", snapshot=edit.listing(self.stock.data)["snapshot"])

        opened = detail()
        for colors, first, revision in [(["#112233"], 0, 1), (["#112233", "#ff9900"], 2, 2),
                                        (["#ff9900"], 1, 3)]:
            matrix = [[first, 1, 0], [1, 1, 1], [1, 1, 1]]
            request = {key: opened[key] for key in ("snapshot", "record_sha256", "definition_sha256")}
            request.update(profile="line", colors=colors, matrix=matrix)
            if revision == 1:
                with self.assertRaises(ValueError):
                    service.plan(dict(request, id=self.pid, record_sha256="0"*64))
                cancelled = job("plan", **request)
                service.invalidate()
                with self.assertRaises(ValueError):
                    service.apply({"id": self.pid, "plan": cancelled["plan"]})
                stale = job("plan", **request)
                path = self.stock.data/puzzle_record.path(self.pid)
                original = path.read_bytes()
                path.write_bytes(original+b" ")
                self.assertEqual(job("apply", plan=stale["plan"])["status"], "conflict")
                self.assertEqual(path.read_bytes(), original+b" ")
                self.assertFalse(self.stock.entries())
                path.write_bytes(original)
            checked = job("plan", **request)
            self.assertEqual(checked["after"]["definition"]["revision"], revision)
            self.assertEqual(checked["logic_changed"], revision > 1)
            puzzle = dict(name="Test", category="Test", reveal=opened["detail"]["runtime"]["reveal"],
                          background=None, palette=[dict(id=i, color=c[1:]) for i, c in enumerate(colors, 1)],
                          raster="\n".join(" ".join(map(str, row)) for row in matrix))
            prompt = dict(id=self.pid, snapshot=opened["snapshot"], target="raster", wish="Test",
                          puzzle=puzzle, plan=checked["plan"])
            text = service.prompt(prompt)["text"]
            self.assertIn(checked["plan_hash"], text)
            self.assertIn(colors[-1], text)
            puzzle["palette"][0]["color"] = "abcdef"
            with self.assertRaises(ValueError):
                service.prompt(prompt)
            self.assertEqual(job("apply", plan=checked["plan"])["status"], "updated")
            opened = detail()
            self.assertEqual(opened["raster"]["text"], puzzle["raster"])
            self.assertEqual(opened["raster"]["revision"], revision)
            self.assertEqual(["#"+c["color"] for c in opened["raster"]["palette"]], colors)
        entries = self.stock.entries()
        self.assertEqual(len(entries), 3)
        self.stock.reset(self.stock.state()["base"])
        for entry in entries:
            self.assertIn("Palette", entry["summary"])
            self.assertEqual(self.replay(entry["name"])["status"], "applied")
        self.assertEqual(detail()["record_sha256"], opened["record_sha256"])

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
        target.write_bytes(text.encode("utf-8"))
        git(self.source, "add", "-A"); git(self.source, "commit", "-q", "-m", "other")
        git(self.source, "push", "-q", str(self.origin), "main")
        return git(self.source, "rev-parse", "HEAD")

    def record_bytes(self):
        return (self.stock.data/puzzle_record.path(self.pid)).read_bytes()

    def note(self, action, **fields):
        from tools.puzzle_editor import notes
        if not hasattr(self, "session"):
            self.session = {}
        if action != "list":
            fields.setdefault("id", self.pid)
            if action != "open":
                fields.setdefault("view", self.view["view"])
        with io.budget():
            value = notes.run(self.stock.data, dict(action=action, body=fields, epoch="session",
                              own=True, directory=str(self.stock.base.parent)), self.session)
        if "view" in value:
            self.view = value
        return value

    def preview_note(self, text="Öl 🌙\n\n夢", claim="Beleg"):
        self.note("open")
        draft = dict(text=text, kind="mixed", sources=[dict(title="Titel", locator="S. 1", claim=claim)],
                     exception="Kurzform")
        self.note("edit", draft=draft)
        self.note("review", revision=self.view["revision"])
        plan = self.note("preview")
        return {key: plan[key] for key in ("plan", "previous", "revision")}

    def test_language_pr_is_separate_and_retry_reuses_verified_head(self):
        from tools.puzzle_editor import language_management as languages
        api = FakeGitHub(self.stock, self.origin)
        base = self.stock.remote_main()
        files = {"game/data/extra-languages.json": b'["fr-FR"]\n'}
        with patch.object(publication, "api", side_effect=api.api) as calls:
            result = languages.publish(self.stock, base, "fr-FR", files, "a"*64)
            self.assertEqual(languages.publish(self.stock, base, "fr-FR", files, "a"*64), result)
            creates = [c.args[2] for c in calls.call_args_list if c.args[:2] == ("pulls", "POST")]
            self.assertEqual(len(creates), 1)
            self.assertTrue(creates[0]["draft"])
            with self.assertRaises(ValueError):
                languages.publish(self.stock, base, "fr-FR", {"game/data/extra-languages.json": b"[]"}, "a"*64)
        self.assertEqual(self.stock.remote_main(), base)
        self.assertFalse(api.merges or self.stock.changed_paths() or publication.load(self.stock))

    def test_info_developer_rejects_oversize_and_forged_review(self):
        from tools.puzzle_editor import notes
        state = {}
        def call(action, **fields):
            return notes.run(self.stock.data, dict(action=action, body=dict(id=self.pid, **fields), epoch="dev",
                             own=False, directory=str(self.stock.base.parent)), state)
        initial = call("open")
        draft = dict(kind="fiction", text="Test", exception="Kurz", sources=[])
        with self.assertRaises(ValueError):
            call("edit", view=initial["view"], draft=draft, reviewed=True)
        with self.assertRaisesRegex(ValueError, "128 KiB"):
            call("edit", view=initial["view"], draft=dict(draft, exception="x" * 131072))
        view = call("edit", view=initial["view"], draft=draft)
        with self.assertRaises(ValueError):
            call("review", view=view["view"], revision="0"*64)
        view = call("review", view=view["view"], revision=view["revision"])
        plan = call("preview", view=view["view"])
        call("apply", view=view["view"], plan=plan["plan"], previous=None, revision=view["revision"])
        self.assertEqual(call("open")["saved"]["player"]["row"]["text"], draft["text"])
        self.assertFalse(self.stock.entries())

    def test_info_correction_private_language_and_noop(self):
        from tools import i18n_model as model
        from tools.puzzle_editor import translations
        before = self.record_bytes()
        plan = self.preview_note()
        self.assertIsNone(plan["previous"])
        self.note("apply", **plan)
        after = self.record_bytes()
        self.assertEqual(self.stock.changed_paths(), {puzzle_record.path(self.pid)})
        restored = json.loads(after)
        restored.pop("info")
        restored["format"] = json.loads(before)["format"]
        self.assertEqual(restored, json.loads(before))
        self.note("open")
        self.assertTrue(self.note("preview")["identical"])
        self.assertEqual(len(self.stock.entries()), 1)
        source = self.view["saved"]["player"]["row"]
        policy = dict(locale="en", forms=["one", "other"])
        target = model.translation(source, "Private", "manual", reviewed=True, **policy)
        public = self.stock.data/translations.ENGLISH
        public.parent.mkdir(exist_ok=True)
        public.write_bytes(model.encode([], **policy))
        def status():
            return self.note("list", locale="en")["rows"][0]["language"]
        self.assertTrue(status()["missing"])
        private = self.stock.base.parent/"catalog-translations"/translations.filename("en")
        private.parent.mkdir()
        # An older v1 draft: unknown history stays unresolved and shows the private row.
        private.write_bytes(stocks.dump(dict(format="picross-pe-catalog-titles-v1", forms=policy["forms"],
                                             target=json.loads(model.encode([target], **policy)))))
        public.unlink()
        self.assertTrue(status()["text_ready"])
        plan = self.preview_note(claim="Besser")
        self.assertNotEqual(plan["previous"], plan["revision"])
        with self.assertRaises(ValueError):
            self.note("apply", **dict(plan, previous=None))
        self.assertEqual(self.record_bytes(), after)
        plan = self.note("preview")
        self.note("apply", **{k: plan[k] for k in ("plan", "previous", "revision")})
        self.assertTrue(status()["text_ready"])
        self.note("apply", **self.preview_note("Textänderung"))
        self.assertTrue(status()["stale"])
        self.assertIn(b"Private", private.read_bytes())
        self.assertEqual(len(self.stock.dependents(self.stock.entries()[0]["name"])), 3)

    def test_info_suggestion_and_session_protection(self):
        self.note("open")
        draft = dict(kind="fact", text="Manuell", exception="Kurz", sources=[])
        with self.assertRaisesRegex(ValueError, "Sources required"):
            self.note("edit", draft=draft)
        draft["kind"] = "fiction"
        self.note("edit", draft=draft)
        reply = json.loads(self.note("request", wish="Korrektur")["prompt"])["response"]
        reply["rows"][0]["draft"] = dict(draft, text="Vorschlag")
        raw = json.dumps(reply)
        for bad in (raw.replace(self.pid, "pz-other"), raw.replace('"text":', '"text":"x","text":'),
                    json.dumps(dict(reply, token="unknown"))):
            with self.assertRaises(ValueError):
                self.note("reply", raw=bad)
        self.note("edit", draft=dict(draft, text="Neuer"))
        with self.assertRaisesRegex(ValueError, "stale"):
            self.note("reply", raw=raw)
        reply["token"] = json.loads(self.note("request", wish="")["prompt"])["response"]["token"]
        for _ in range(2):
            self.note("reply", raw=json.dumps(reply))
            self.assertEqual(self.view["prior"]["draft"]["text"], "Neuer")
        with self.assertRaises(ValueError):
            self.note("review", revision=self.view["revision"])
        self.note("discard")
        self.assertEqual(self.view["current"]["draft"]["text"], "Neuer")
        plan = self.preview_note()
        self.session.clear()
        with self.assertRaisesRegex(ValueError, "Stand geändert"):
            self.note("apply", **plan)
        plan = self.preview_note()
        self.change({"name": "Neu"})
        with self.assertRaisesRegex(ValueError, "Stand geändert"):
            self.note("apply", **plan)
        self.assertEqual(self.note("open")["status"], "conflict")
        self.note("edit", draft=self.view["current"]["draft"])
        self.note("review", revision=self.view["revision"])
        self.assertEqual(self.view["status"], "reviewed")

    def test_info_pending_replay_no_desk_mixed_publication(self):
        from tools.puzzle_editor import info_queue
        self.change({"visible": False})
        plan = self.preview_note()
        with patch.object(self.stock.__class__, "save_entries", side_effect=OSError("interrupted")):
            with self.assertRaisesRegex(OSError, "interrupted"):
                self.note("apply", **plan)
        self.assertEqual(len(self.stock.entries()), 1)
        info_queue.reconcile(self.stock)
        info_queue.reconcile(self.stock)
        self.assertEqual(len(self.stock.entries()), 2)
        self.assertTrue(self.note("list", locale=None)["rows"][0]["hidden"])
        self.note("apply", **self.preview_note(claim="Privat"))
        expected = self.record_bytes()
        (self.stock.base.parent/"motif-desk.sqlite").unlink()
        self.assertEqual(self.note("open")["saved"]["internal"]["sources"][0]["claim"], "Privat")
        self.advance_main("README.md", "advance")
        publication.update(self.stock, self.replay, lambda _: None)
        self.assertEqual(self.record_bytes(), expected)
        fake = FakeGitHub(self.stock, self.origin)
        self.publish(fake)
        self.assertNotIn("Privat", str(fake.pulls))
        self.assertEqual(self.stock.entries(), [])
        self.assertEqual(self.record_bytes(), expected)

    def test_info_replay_rejects_tampering_and_changed_dependencies_even_if_done(self):
        self.note("apply", **self.preview_note())
        name = self.stock.entries()[0]["name"]
        entry = self.stock.entry(name)
        self.assertEqual(self.replay(name)["status"], "done")
        entry["info"]["internal"]["exception"] = "Changed"
        with self.assertRaises(stocks.Conflict):
            stocks.replay(self.stock.data, self.stock.queue/name, self.work, entry)
        path = self.stock.data/json.loads(self.record_bytes())["reveal"]["asset"]["file"]
        path.write_bytes(b"changed")
        with self.assertRaises(stocks.Conflict):
            self.replay(name)
        self.assertEqual(path.read_bytes(), b"changed")
        self.assertEqual(len(self.stock.entries()), 1)

    def drop_chain(self):
        from tools.puzzle_editor.server import summary
        from tools.puzzle_production.editor_image_input import validate_reveal
        from io import BytesIO
        from PIL import Image

        def save(key, metadata, uploads=None):
            request = dict(id=key, metadata=metadata, text=None, profile=None,
                           reveal={"upload": "reveal"} if uploads else None, background=None)
            with io.budget():
                plan = edit.plan(self.stock.data, request, uploads=uploads)
                edit.apply(self.stock.data, plan)
            changes = {p: {k: io.checksum(edit.unpack(v)) if v else None for k, v in pair.items()}
                       for p, pair in plan["changes"].items()}
            imports = {"reveal": ("png", uploads["reveal"]["raw"])} if uploads else {}
            return self.stock.record(request, imports, changes, summary(request, plan["after"]))

        rename = save(None, [dict(op="category_rename", id="voegel", name="Neu")])
        self.note("apply", **self.preview_note())
        independent = save(None, [dict(op="category_create", id="cat-control", name="Kontrolle")])
        stream = BytesIO()
        Image.new("RGBA", (64, 64), "blue").save(stream, format="PNG")
        raw = stream.getvalue()
        image = save(self.pid, None, {"reveal": dict(raw=raw, suffix="png", checked=validate_reveal(raw, ".png"))})
        return rename, independent, image

    def test_drop_preview_cancel_stale_selection_and_confirm(self):
        from tools.puzzle_editor.server import Service
        service = Service(self.stock.data, state=self.stock.base.parent, stock=self.stock)
        self.addCleanup(service.close)
        original = self.record_bytes()
        rename, independent, image = self.drop_chain()

        def snapshot():
            return (self.stock.state(), {p: p.read_bytes() for root in (self.stock.queue, self.stock.data)
                                         for p in root.rglob("*") if p.is_file()})

        def confirm(preview):
            service.drop(dict(name=rename, selection=preview["selection"]))
            thread = service.thread
            if thread:
                thread.join(30)
            return service.status()["job"]

        before = snapshot()
        preview = service.preview_drop(dict(name=rename))
        self.assertEqual([r["id"] for r in preview["affected"]], [None, self.pid, self.pid])
        self.assertEqual([r["imports"] for r in preview["affected"]], [False, False, True])
        self.assertIn("Abschlussbild", preview["affected"][2]["summary"])
        self.assertEqual(snapshot(), before)  # Cancelling sends no drop.
        self.change({"visible": False})
        extended = snapshot()
        self.assertIn("Auswahl erneut prüfen", confirm(preview)["error"])
        self.assertEqual(snapshot(), extended)
        self.assertTrue((self.stock.queue/image/"reveal.png").exists())
        fresh = service.preview_drop(dict(name=rename))
        result = confirm(fresh)
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(result["result"]["dropped"], 4)
        self.assertEqual([r["name"] for r in self.stock.entries()], [independent])
        self.assertEqual(self.stock.state()["applied"], 1)
        self.assertIn("Kontrolle", (self.stock.data/"content/categories.json").read_text())
        self.assertEqual(self.record_bytes(), original)
        self.assertFalse((self.stock.queue/image).exists())

    def test_info_changed_category_on_done_record_and_dependent_drop(self):
        self.note("apply", **self.preview_note())
        first = self.stock.entries()[0]["name"]
        request = dict(id=None, metadata=[dict(op="category_rename", id="voegel", name="Neu")],
                       text=None, profile=None, reveal=None, background=None)
        with io.budget():
            edit.apply(self.stock.data, edit.plan(self.stock.data, request))
        rename = self.stock.record(request, {}, {}, "Kategorie")
        with self.assertRaises(stocks.Conflict):
            self.replay(first)
        self.assertTrue(self.note("list", locale=None)["rows"][0]["suspended"])
        self.note("apply", **self.preview_note())
        names = self.stock.dependents(rename)
        self.assertEqual(names, [rename, self.stock.entries()[2]["name"]])
        self.stock.reset(self.stock.state()["base"])
        for name in names:
            self.stock.drop(name)
        publication.update(self.stock, self.replay, lambda _: None)
        self.assertEqual(self.stock.state()["applied"], 1)
        self.assertEqual(self.note("open")["saved"]["internal"]["context"]["category"], "Test")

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
        fake.mergeable = [False, False]  # first attempt: main moved -> new attempt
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

    def publish(self, fake, report=lambda _: None):
        with (patch.object(publication, "api", side_effect=fake.api),
              patch.object(publication, "publisher_auth", return_value=_null()),
              patch.object(publication, "CI_LIMIT_SECONDS", 0)):
            return publication.publish(self.stock, self.replay, report, "gh")

    def test_legacy_journals_stop_before_mutation_and_queue_can_restart(self):
        self.change({"visible": False})
        fake = FakeGitHub(self.stock, self.origin)
        self.advance_main(".ci/package.json", "old main plan\n")

        def lost(path, method="GET", value=None):
            result = fake.api(path, method, value)
            if path == "git/refs":
                raise ConnectionError("lost ref response")
            return result

        # The old writer modified an existing singleton. Reproduce its actual tree and
        # lose the response after GitHub has stored the ref, before the next journal save.
        base = publication.update(self.stock, self.replay, lambda _: None)
        stamp = "20261201-100000"
        branch = f"pe/pflege-{stamp}-v1"
        rows = self.stock.entries()
        summaries = [r["summary"] for r in rows]
        with (patch.object(publication, "plan_path", return_value=".ci/package.json"),
              patch.object(publication.ci_plan, "inventory")):
            tree, changes = publication.local_tree(self.stock, base, branch, publication.package_plan(summaries, stamp))
        op = dict(format=publication.OPERATION, step="commit", base=base, tree=tree, branch=branch,
                  title="PE-Pflege", summaries=summaries, entries=[r["name"] for r in rows],
                  commit=None, pr=None, merge=None, attempt=1)
        with patch.object(publication, "api", side_effect=lost):
            publication.remote_commit(self.stock, op, base, tree, changes, op["title"], lambda _: None)
            with self.assertRaises(ConnectionError):
                publication.create_ref(self.stock, op)
        saved = publication.load(self.stock)
        journal = publication.operation_path(self.stock)
        original = journal.read_bytes()
        head, branch = saved["commit"], saved["branch"]
        self.assertEqual(head, fake.refs[branch])
        plan = self.stock.git("show", head + ":.ci/package.json")
        # Also model a PR already open and green before the cutover.
        pr = fake.api("pulls", "POST", {"head": branch, "title": saved["title"]})
        base = self.advance_main(publication.plan_path("feat/cutover"), "other plan\n")
        fake.test_merge(fake.pulls[1])
        merge = fake.pulls[1]["merge_commit_sha"]
        self.assertNotEqual(pr["merge_commit_sha"], merge)
        self.assertEqual(self.stock.text("diff", "--name-status", base, merge, "--", ".ci"), "M\t.ci/package.json")
        with self.assertRaisesRegex(ValueError, "Branchplan"):
            self.publish(fake)
        self.assertEqual(journal.read_bytes(), original)
        publication.save(self.stock, dict(saved, step="ci", pr=1))
        original = journal.read_bytes()
        with self.assertRaisesRegex(ValueError, "Branchplan"):
            self.publish(fake)
        self.assertEqual(journal.read_bytes(), original)
        self.assertEqual(fake.merges, [])
        self.assertEqual(fake.pulls[1]["state"], "open")
        self.assertEqual(fake.refs, {branch: head})

        # Explicit owner actions from PE §16. The editor never closes or rewrites the old PR.
        fake.pulls[1]["state"] = "closed"
        archive = journal.rename(journal.parent.parent / "old.json")
        self.assertEqual(self.publish(fake)["pr"], 2)
        self.assertEqual(archive.read_bytes(), original)
        self.assertEqual(fake.refs[branch], head)
        self.assertEqual(self.stock.text("rev-parse", head + "^{tree}"), saved["tree"])
        self.assertEqual(self.stock.git("show", head + ":.ci/package.json"), plan)
        self.assertEqual(fake.merges[0][2], base)
        self.assertEqual(self.stock.git("show", fake.merges[0][1] + ":.ci/package.json"), b"old main plan\n")

    def test_current_attempt_required_after_base_progress_and_at_merge(self):
        self.change({"visible": False})
        fake = FakeGitHub(self.stock, self.origin)
        fake.checks = "failure"
        with self.assertRaisesRegex(ValueError, "CI fehlgeschlagen"):
            self.publish(fake)
        fake.checks = "success"
        pr = fake.pulls[1]
        head = pr["head"]["sha"]

        def advance(stage):
            if stage == "Mergen …":
                self.advance_main("docs/other.md", "advance\n")
                fake.test_merge(pr)

        with self.assertRaisesRegex(ValueError, "gewechselt"):
            self.publish(fake, advance)
        with self.assertRaisesRegex(ValueError, "Frischer PR-Lauf"):
            self.publish(fake)  # Still green on H, but the successful checkout used the old B and M.
        with patch.object(fake, "run", None), self.assertRaisesRegex(ValueError, "CI läuft"):
            self.publish(fake)
        fake.schedule(pr)
        fake.run["conclusion"] = "failure"
        with self.assertRaisesRegex(ValueError, "CI fehlgeschlagen"):
            self.publish(fake)
        fake.run["conclusion"] = "success"
        for field, value in (("run_attempt", 2), ("run_id", 99), ("head_sha", "f"*40),
                             ("conclusion", "skipped"), ("name", "other")):
            with self.subTest(field=field), patch.dict(fake.jobs[0], {field: value}), self.assertRaises(ValueError):
                self.publish(fake)
        with patch.object(fake, "jobs", fake.jobs[:-1]), self.assertRaisesRegex(ValueError, "Pflichtcheck"):
            self.publish(fake)
        with patch.dict(pr["head"], ref="pe/foreign"), self.assertRaisesRegex(ValueError, "anderen Stand"):
            self.publish(fake)
        with patch.dict(fake.run), self.assertRaisesRegex(ValueError, "CI-Versuch gewechselt"):
            self.publish(fake, lambda stage: fake.run.update(run_attempt=2) if stage == "Mergen …" else None)
        step = fake.jobs[-1]["steps"][0]
        for wrong in ("Plan .ci/package.json / " + step["name"].split()[-1], step["name"] + "0"):
            with patch.dict(step, name=wrong), self.assertRaisesRegex(ValueError, "Branchplan"):
                self.publish(fake)
        self.assertEqual(fake.merges, [])
        expected = (1, head, pr["base"]["sha"], pr["merge_commit_sha"])
        self.assertEqual(self.publish(fake)["pr"], 1)
        self.assertEqual(fake.merges, [expected])
        self.assertEqual((self.stock.data/"docs/other.md").read_bytes(), b"advance\n")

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
            unchanged = job("plan", {"snapshot": detail["snapshot"], "id": self.pid, "metadata": None,
                                     "text": None, "profile": "line", "reveal": None, "background": None})
            self.assertEqual(unchanged["files"], [])
            receipt = job("apply", {"plan": unchanged["plan"], "id": self.pid})
            self.assertEqual(receipt["status"], "noop")
            self.assertEqual(call(API+"status")["stock"]["entries"], [])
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


class LanguagePublicationTests(unittest.TestCase):
    """PE-I18N-C: selected keys, bound preview, private proof and reconciliation after the merge.

    Real loopback service on the synthetic managed stock, fake GitHub, no network.
    """

    setUpClass = classmethod(StockTests.setUpClass.__func__)
    tearDownClass = classmethod(StockTests.tearDownClass.__func__)
    advance_main = StockTests.advance_main
    PLURAL = "ui.play.check.marked"

    def setUp(self):
        from tools import i18n_model as model, i18n_sources as sources
        self.model = model
        StockTests.setUp(self)
        repository = Path(__file__).resolve().parents[1]
        paths = (sources.CATALOG, sources.HELP, sources.PLAY, sources.ACCOUNT, sources.SETTINGS,
                 sources.LANGUAGE, sources.TITLES, sources.MANIFEST)
        for path in paths:
            (self.source/path).parent.mkdir(parents=True, exist_ok=True)
            (self.source/path).write_bytes((repository/path).read_bytes().replace(b"\r\n", b"\n"))
        self.german = {row["key"]: row for row in sources.extract(self.source)}
        self.name = f"puzzle.{self.pid}.name"
        self.category = next(key for key, row in self.german.items() if row["kind"] == "category")
        self.public = {"en": [self.row(self.category, "Animals"), self.row(self.name, "Sky whale")],
                       "fr-FR": [self.row(self.category, "Animaux", "fr-FR"), self.row(self.name, "Baleine", "fr-FR")]}
        (self.source/"content/i18n").mkdir(parents=True)
        for locale, rows in self.public.items():
            (self.source/f"content/i18n/{locale}.json").write_bytes(self.encode(locale, rows))
        self.advance_main("game/data/extra-languages.json", '["fr-FR"]\n')
        publication.update(self.stock, None, lambda _: None)
        self.fake = FakeGitHub(self.stock, self.origin)
        self.creates, self.lose = [], None
        self.private = self.stock.base.parent/"catalog-translations"
        for target in (patch.object(publication, "api", side_effect=self.api),
                       patch.object(publication, "publisher_auth", side_effect=lambda auth: _null())):
            target.start()
            self.addCleanup(target.stop)
        self.start()

    def tearDown(self):
        self.service.close()
        self.temp.cleanup()

    def start(self):
        from tools.puzzle_editor.server import Service
        self.service = Service(self.stock.data, temporary=self.work.parent, state=self.stock.base.parent, stock=self.stock)
        self.service.bind()

    def restart(self):
        self.service.close()
        self.start()

    def api(self, path, method="GET", value=None):
        from tools.puzzle_production import github_rest
        if (path, method) == self.lose == ("git/refs", "POST"):
            raise github_rest.Failure("network", "offline")
        result = self.fake.api(path, method, value)
        if (path, method) == ("pulls", "POST"):
            self.creates.append(value)
        if (path, method) == self.lose:
            raise github_rest.Failure("network", "lost answer")
        return result

    def encode(self, locale, rows):
        return self.model.encode(rows, locale=locale, forms=["one", "other"])

    def row(self, key, text, locale="en", reviewed=True):
        return self.model.translation(self.german[key], text, "manual", reviewed=reviewed,
                                      locale=locale, forms=["one", "other"])

    def http(self, route, body=None):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.service.http.server_port, timeout=60)
        headers = {"X-PE-Session": self.service.secret}
        if body is not None:
            headers.update({"Origin": self.service.origin, "Content-Type": "application/json"})
        conn.request("GET" if body is None else "POST", "/api/pe/v1/" + route,
                     None if body is None else json.dumps(body).encode(), headers)
        response = conn.getresponse()
        value = json.loads(response.read())
        conn.close()
        return response.status, value

    def call(self, action, status=200, **body):
        code, value = self.http("translations/" + action, body)
        self.assertEqual(code, status, value)
        return value

    def save(self, key, text, locale="en", review=True):
        data = self.call("open", locale=locale)
        view = self.call("direct", locale=locale, revision=data["revision"], key=key, text=text)
        choice = dict(confirm=view["changes"][key]["protected"], review=review)
        return self.call("apply", job=view["job"], preview=view["preview"], choices={key: choice})

    def select(self, *keys, locale="en"):
        packet = dict(locale=locale, revision=self.call("open", locale=locale)["revision"], keys=list(keys))
        return packet, self.call("implementation", **packet)

    def publish(self, *keys, locale="en"):
        packet, view = self.select(*keys, locale=locale)
        return self.call("implement", **packet, preview=view["preview"], auth="gh")

    def refresh(self):
        import time
        code, start = self.http("stock/update", {})
        self.assertEqual(code, 202, start)
        for _ in range(1200):
            job = self.http("status")[1]["job"]
            if job["state"] != "running":
                self.assertEqual((job["id"], job["state"]), (start["job"], "done"), job["error"])
                return job["result"]["translations"]
            time.sleep(.05)
        self.fail("refresh timeout")

    def files(self):
        return {path.name: path.read_bytes() for path in sorted(self.private.iterdir())}

    def proof(self, locale="en"):
        return json.loads((self.private/f"published-{locale}.json").read_bytes())["receipts"]

    def edits(self, locale="en"):
        return json.loads((self.private/f"draft-{locale}.json").read_bytes())["edits"]

    def test_selected_name_survives_lost_answer_merge_and_newer_edit(self):
        cat, name, plural = self.category, self.name, self.PLURAL
        forms = {form: text + " {count}" for form, text in (("one", "Mark"), ("other", "Marks"))}
        self.save(name, "Cloud whale")
        self.save(plural, forms)
        # A French v1 draft diverges from public and is decided explicitly.
        self.private.joinpath("draft-fr-FR.json").write_bytes(stocks.dump(dict(
            format="picross-pe-catalog-titles-v1", forms=["one", "other"],
            target=json.loads(self.encode("fr-FR", [self.row(cat, "Betes", "fr-FR")])))))
        french = self.call("open", locale="fr-FR")
        self.assertEqual(french["reconcile"][cat]["blocked"], "unresolved")
        self.call("implementation", 409, locale="fr-FR", revision=french["revision"], keys=[cat])
        self.call("decide", locale="fr-FR", revision=french["revision"], key=cat, choice="local")
        self.restart()

        packet, view = self.select(name)
        self.assertEqual(view["changes"], {name: dict(before="Sky whale", after="Cloud whale")})
        for keys in ([], [name, name], [name, cat]):
            self.call("implementation", 409, **dict(packet, keys=keys))
        bad = dict(packet, preview=view["preview"], auth="gh")
        self.call("implement", 409, **dict(bad, keys=[name, plural]))  # Another selection needs its own preview.
        self.save(plural, dict(forms, other="Many {count}"))
        self.call("implement", 409, **bad)  # So does any later edit.
        self.assertFalse(self.fake.refs or self.creates)
        # A failure before the PR and a lost answer after it both leave the private state as it was.
        before = self.files()
        packet, view = self.select(name)
        for self.lose in (("git/refs", "POST"), ("pulls", "POST")):
            self.call("implement", 409, **packet, preview=view["preview"], auth="gh")
            self.assertEqual(self.files(), before)
        self.lose = None
        self.restart()
        packet, again = self.select(name)
        self.assertEqual(again["preview"], view["preview"])
        answer = self.call("implement", **packet, preview=again["preview"], auth="gh")
        self.assertEqual(self.call("implement", **packet, preview=again["preview"], auth="gh"), answer)
        self.assertEqual((answer["pr"], len(self.creates), len(self.fake.refs)), (1, 1, 1))
        self.assertTrue(self.creates[0]["draft"])
        receipt, = self.proof()
        self.assertEqual(receipt, dict(pr=1, branch=answer["branch"], head=answer["head"], base=view["main"],
                                       rows={name: self.row(name, "Cloud whale")}))
        self.assertEqual({k: v for k, v in self.files().items() if k != "published-en.json"}, before)
        # Exactly one public row differs in the PR.
        published = self.stock.git("show", answer["head"] + ":content/i18n/en.json")
        self.assertEqual(published, self.encode("en", [self.public["en"][0], self.row(name, "Cloud whale")]))
        shown = self.call("open", locale="en")["reconcile"]
        self.assertEqual((shown[name]["blocked"], shown[name]["pr"], shown[plural]["blocked"]), ("published", 1, None))
        self.call("implementation", 409, **packet)
        # An open PR clears nothing.
        report = self.refresh()
        self.assertEqual((report["en"]["status"], report["en"]["open"], report["en"]["local"]), ("unchanged", [1], 2))

        newer = self.save(name, "Whale of clouds")
        self.assertIsNone(newer["reconcile"][name]["blocked"])
        untouched, french = self.edits()[plural], self.files()["draft-fr-FR.json"]
        merged = [self.row(cat, "Beasts"), self.row(name, "Cloud whale")]
        self.advance_main("content/i18n/en.json", self.encode("en", merged).decode())
        self.fake.pulls[1].update(state="closed", merged=True)
        report = self.refresh()
        self.assertEqual({k: report["en"][k] for k in ("status", "integrated", "local", "conflict", "open")},
                         dict(status="settled", integrated=1, local=2, conflict=0, open=[]))
        self.assertEqual(report["fr-FR"]["status"], "unchanged")
        data = self.call("open", locale="en")
        self.assertEqual(data["rows"][cat]["target"]["text"], "Beasts")
        entry = data["reconcile"][name]
        self.assertEqual((entry["status"], entry["baseline"], entry["local"]["text"], entry["blocked"]),
                         ("local", merged[1], "Whale of clouds", None))
        self.assertEqual((set(data["reconcile"]), data["settle"]), ({name, plural}, False))
        self.assertEqual((self.edits()[plural], self.proof()), (untouched, []))
        final = self.files()
        self.assertEqual(final["draft-fr-FR.json"], french)
        self.assertEqual(self.refresh()["en"]["status"], "unchanged")
        self.restart()
        self.refresh()
        self.assertEqual(self.files(), final)
        self.assertEqual(self.select(name)[1]["changes"], {name: dict(before="Cloud whale", after="Whale of clouds")})

    def test_unmerged_unproven_and_offline_results_never_lose_work(self):
        name = self.name
        self.save(name, "Cloud whale")
        self.publish(name)
        draft = self.files()["draft-en.json"]
        # Offline nothing is claimed about the closed PR; verified closure frees only the proof.
        self.fake.pulls[1].update(state="closed")
        with patch.object(publication, "publisher_auth", side_effect=ValueError("offline")):
            self.assertEqual(self.refresh()["en"]["open"], [1])
        self.fake.pulls[1]["head"]["ref"] = "foreign"
        self.assertEqual(self.refresh()["en"]["open"], [1])
        self.fake.pulls[1]["head"]["ref"] = self.proof()[0]["branch"]
        report = self.refresh()["en"]
        self.assertEqual((report["released"], report["local"], self.proof()), ([1], 1, []))
        self.assertEqual(self.files()["draft-en.json"], draft)
        # The identical state names the closed PR instead of opening another one.
        packet, view = self.select(name)
        error = self.call("implement", 409, **packet, preview=view["preview"], auth="gh")["error"]
        self.assertIn("PR #1", error)
        self.fake.pulls[1].update(state="open")
        self.call("implement", **packet, preview=view["preview"], auth="gh")
        self.assertEqual((len(self.creates), len(self.proof())), (1, 1))
        # An open PR without its proof blocks a second one for the same language.
        saved = self.files()["published-en.json"]
        (self.private/"published-en.json").unlink()
        self.save(self.PLURAL, dict(one="Mark {count}", other="Marks {count}"))
        packet, view = self.select(self.PLURAL)
        error = self.call("implement", 409, **packet, preview=view["preview"], auth="gh")["error"]
        self.assertIn("ohne lokalen Nachweis", error)
        (self.private/"published-en.json").write_bytes(saved)
        # A merged PR whose row main does not hold proves nothing: normal conflict, nothing dropped.
        self.advance_main("content/i18n/en.json", self.encode("en", [self.row(name, "Moon whale")]).decode())
        self.fake.pulls[1].update(state="closed", merged=True)
        report = self.refresh()["en"]
        self.assertEqual((report["integrated"], report["conflict"], report["local"], report["released"]), (0, 1, 1, [1]))
        self.assertEqual(self.edits()[name]["local"]["text"], "Cloud whale")
        self.assertEqual(self.call("open", locale="en")["reconcile"][name]["blocked"], "conflict")

    def test_interrupted_settlement_and_damaged_proof_stay_local(self):
        from tools.puzzle_editor import translations
        name = self.name
        self.save(name, "Cloud whale")
        self.publish(name)
        self.save(name, "Whale of clouds")
        self.save(name, "Nuage", "fr-FR")
        self.publish(name, locale="fr-FR")
        self.save(name, "Grand nuage", "fr-FR")
        for locale, text in (("en", "Cloud whale"), ("fr-FR", "Nuage")):
            rows = [self.public[locale][0], self.row(name, text, locale)]
            self.advance_main(f"content/i18n/{locale}.json", self.encode(locale, rows).decode())
        real = translations.write_atomic

        def interrupted(directory, file, raw):
            if file == "published-en.json":
                raise OSError("lost write")
            return real(directory, file, raw)

        with patch.object(translations, "write_atomic", side_effect=interrupted):
            report = self.refresh()
        self.assertEqual((report["en"]["status"], report["fr-FR"]["status"]), ("error", "settled"))
        self.assertEqual(self.edits()[name]["local"]["text"], "Whale of clouds")
        self.assertTrue(self.call("open", locale="en")["settle"])
        self.assertEqual(self.refresh()["en"]["integrated"], 1)
        self.assertEqual(self.edits()[name]["baseline"]["text"], "Cloud whale")
        # A damaged or foreign proof stops only its own language and is never rewritten.
        path = self.private/"published-en.json"
        good = json.loads(path.read_bytes())
        for bad in (dict(good, extra=1), dict(good, locale="fr-FR"), dict(good, format="v0"),
                    dict(good, receipts=[dict(pr=1, branch="main", head="a"*40, base="b"*40, rows={})])):
            path.write_bytes(stocks.dump(bad))
            before = self.files()
            report = self.refresh()
            self.assertEqual((report["en"]["status"], report["fr-FR"]["status"]), ("error", "unchanged"))
            self.call("open", 409, locale="en")
            self.assertEqual(self.files(), before)


class IntegratedTests(unittest.TestCase):
    """PE-LOKALABSCHLUSS-A (#1300): own PR closed unmerged, the same changes reached main another way."""

    SECRET = "s" * 64
    setUpClass = classmethod(StockTests.setUpClass.__func__)
    tearDownClass = classmethod(StockTests.tearDownClass.__func__)
    setUp, tearDown, replay, change = StockTests.setUp, StockTests.tearDown, StockTests.replay, StockTests.change
    advance_main, record_bytes, publish = StockTests.advance_main, StockTests.record_bytes, StockTests.publish

    def save(self, key, metadata, summary_text, uploads=None):
        request = dict(id=key, metadata=metadata, text=None, profile=None,
                       reveal={"upload": "reveal"} if uploads else None, background=None)
        with io.budget():
            plan = edit.plan(self.stock.data, request, uploads=uploads)
            edit.apply(self.stock.data, plan)
        changes = {p: {k: io.checksum(edit.unpack(v)) if v else None for k, v in pair.items()}
                   for p, pair in plan["changes"].items()}
        from tools.puzzle_editor.server import replayable
        imports = {"reveal": ("png", uploads["reveal"]["raw"])} if uploads else {}
        return self.stock.record(replayable(request, plan["after"]), imports, changes, summary_text)

    def guard(self, path, method="GET", value=None):
        self.assertEqual(method, "GET", "remote write on the read-only path: " + path)
        self.assertIsNone(value)
        return self.fake.api(path)

    def stalled(self):
        """#1297 analog: several entries, one path changed twice, a deletion, journal stopped in CI."""
        self.advance_main("content/obsolete/note.txt", "old\n")
        publication.update(self.stock, self.replay, lambda _: None)
        self.save(None, [dict(op="category_create", id="cat-neu", name="Neu")], "Kategorie angelegt: Neu")
        self.save(None, [dict(op="category_create", id="cat-tmp", name="Temp")], "Kategorie angelegt: Temp")
        self.save(self.pid, {"category_id": "cat-neu", "name": "Erster"}, "Erster: Name, Kategorie")
        self.save(self.pid, {"name": "Zweiter"}, "Zweiter: Name")
        self.save(None, [dict(op="category_delete", id="cat-tmp")], "Kategorie gelöscht: Temp")
        gone = self.stock.data/"content/obsolete/note.txt"
        self.stock.record(dict(id=self.pid, metadata=None, text=None, profile=None, reveal=None, background=None), {},
                          {"content/obsolete/note.txt": {"old": io.checksum(gone.read_bytes()), "new": None}},
                          "Zweiter: Datei entfernt")
        gone.unlink()
        self.stop_in_ci()

    def stop_in_ci(self):
        self.fake = FakeGitHub(self.stock, self.origin)
        self.fake.checks = "failure"
        with self.assertRaisesRegex(ValueError, "CI fehlgeschlagen"):
            self.publish(self.fake)
        self.op = publication.load(self.stock)
        self.assertEqual((self.op["step"], self.op["pr"]), ("ci", 1))

    def stalled_rename(self):
        from io import BytesIO
        from PIL import Image
        from tools.puzzle_production.editor_image_input import validate_reveal

        # A category in main independent of the existing puzzle.
        request = dict(id=None, metadata=[dict(op="category_create", id="cat-separat", name="Alt")],
                       text=None, profile=None, reveal=None, background=None)
        with io.budget():
            edit.apply(self.source, edit.plan(self.source, request))
        self.advance_main("docs/category.md", "Separate Kategorie\n")
        publication.update(self.stock, self.replay, lambda _: None)
        self.save(None, [dict(op="category_rename", id="cat-separat", name="Neu")], "Kategorie umbenannt: Neu")
        stream = BytesIO()
        Image.new("RGBA", (64, 64), "blue").save(stream, format="PNG")
        raw = stream.getvalue()
        self.save(self.pid, {"name": "Umbenannt"}, "Umbenannt: Name, Abschlussbild",
                  {"reveal": dict(raw=raw, suffix="png", checked=validate_reveal(raw, ".png"))})
        self.stop_in_ci()

    @staticmethod
    def old_category(runtime, cats):
        for rows in (runtime["categories"], cats["categories"]):
            next(row for row in rows if row["id"] == "cat-separat")["name"] = "Alt"

    def add_foreign_record(self):
        """A complete unrelated registration on the replacement main."""
        from tests.puzzle_production.current_fixtures import make, approve
        from tools.puzzle_production import catalog_integration

        request = dict(id=None, metadata=[dict(op="category_create", id="cat-oryx", name="Oryx")],
                       text=None, profile=None, reveal=None, background=None)
        with io.budget():
            edit.apply(self.source, edit.plan(self.source, request))
        self.advance_main("docs/oryx-category.md", "Foreign category\n")
        source = make(self.work/"oryx-export", identifier="pz-oryx")
        manifest = json.loads((source/"manifest.json").read_bytes())
        manifest["entry"]["category_id"] = manifest["metadata"]["category_id"] = "cat-oryx"
        approve(source, manifest)
        catalog_integration.integrate(source, self.source, apply=True)
        return self.advance_main("docs/oryx.md", "Foreign registration\n")

    def integrate(self, *, skip=(), tamper=None, oryx=True):
        """#1299 analog: a replacement commit with the same final bytes plus foreign registry growth."""
        git(self.source, "pull", "-q", str(self.origin), "main")
        for path, digest in self.stock.expected().items():
            target = self.source/path
            if path in skip:
                continue
            if digest is None:
                target.unlink(missing_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((self.stock.data/path).read_bytes())
        for path in stocks.INDEXES:
            (self.source/path).write_bytes((self.stock.data/path).read_bytes())
        runtime = json.loads((self.source/"game/data/registry.json").read_text(encoding="utf-8"))
        foreign = dict(runtime["entries"][0], id="pz-oryx", name="Oryx", category_id="cat-oryx")
        cats = json.loads((self.source/"content/categories.json").read_text(encoding="utf-8"))
        if oryx:
            runtime["entries"].append(foreign)
            runtime["categories"].append(dict(id="cat-oryx", name="Oryx", order=99))
            cats["categories"].append(dict(id="cat-oryx", name="Oryx", order=99))
        if tamper:
            tamper(runtime, cats)
        if oryx or tamper:
            (self.source/"game/data/registry.json").write_text(json.dumps(runtime, ensure_ascii=False), encoding="utf-8")
            (self.source/"content/categories.json").write_text(json.dumps(cats, ensure_ascii=False), encoding="utf-8")
        (self.source/".ci/plans").mkdir(parents=True, exist_ok=True)
        (self.source/".ci/plans/replacement.json").write_text("{}\n", encoding="utf-8")
        git(self.source, "add", "-A"); git(self.source, "commit", "-q", "-m", "replacement (#2)")
        git(self.source, "push", "-q", str(self.origin), "main")
        self.fake.pulls[1].update(state="closed", merged=False, merged_at=None, closed_at="2026-12-19T10:00:00Z")
        self.fake.refs.clear()  # The original branch was deleted; the PR data remains.
        return self.advance_main("docs/later.md", "later\n")

    def snapshot(self):
        files = {p: p.read_bytes() for root in (self.stock.base,) for p in root.rglob("*")
                 if p.is_file() and "objects.git" not in p.parts}
        return self.stock.state(), self.stock.text("rev-parse", "HEAD", cwd=self.stock.data), files

    def check(self, **kwargs):
        from tools.puzzle_editor import integrated
        with patch.object(publication, "api", side_effect=self.guard):
            return integrated.check(self.stock, kwargs.get("secret", self.SECRET))

    def complete(self, selection, secret=SECRET):
        from tools.puzzle_editor import integrated
        with patch.object(publication, "api", side_effect=self.guard):
            return integrated.complete(self.stock, secret, selection)

    def test_integrated_elsewhere_completes_locally_and_unlocks(self):
        self.stalled()
        main = self.integrate()
        with self.assertRaisesRegex(ValueError, "ohne Merge geschlossen.*Übernahme auf main prüfen"):
            self.publish(self.fake)
        before = self.snapshot()
        preview = self.check()
        self.assertEqual(self.snapshot(), before)
        self.assertTrue(preview["complete"], preview)
        self.assertEqual((preview["pr"], preview["main"], preview["commit"]), (1, main, self.op["commit"]))
        self.assertEqual([e["summary"] for e in preview["entries"]], self.op["summaries"])
        self.assertTrue(all(e["integrated"] and not e["reasons"] for e in preview["entries"]))
        with self.assertRaisesRegex(ValueError, "erneut"):
            self.complete(preview["selection"], secret="t" * 64)  # Another session never confirms this preview.
        self.assertEqual(self.snapshot(), before)
        result = self.complete(preview["selection"])
        self.assertEqual(result["status"], "integrated")
        self.assertEqual(self.stock.state(), {"format": stocks.STOCK, "base": main, "applied": 0})
        self.assertEqual(self.stock.entries(), [])
        self.assertFalse(self.stock.changed_paths())
        self.assertIsNone(publication.load(self.stock))
        last = publication.last(self.stock)
        self.assertIsNone(last["merge"])
        self.assertEqual(last["integrated"], dict(main=main, pr=1, closed_at="2026-12-19T10:00:00Z", commit=self.op["commit"]))
        self.assertEqual(json.loads(self.record_bytes())["name"], "Zweiter")
        self.assertEqual(self.fake.merges, [])
        with self.assertRaisesRegex(ValueError, "Keine offene Veröffentlichung"):
            self.complete(preview["selection"])  # Double click after success changes nothing.
        # The synthetic foreign row is no full catalog entry; a later main drops it again.
        git(self.source, "pull", "-q", str(self.origin), "main")
        for path in stocks.INDEXES:
            (self.source/path).write_bytes(self.stock.git("show", self.op["tree"] + ":" + path))
        later = self.advance_main("docs/after.md", "x\n")
        self.assertEqual(publication.update(self.stock, self.replay, lambda _: None), later)
        self.change({"visible": False})  # Editing works again.
        self.assertEqual(len(self.stock.entries()), 1)

    def test_deviations_keep_everything_and_name_entries(self):
        self.stalled()
        rows = self.op["summaries"]
        for case, kwargs, expected in (
                ("bytes", dict(skip=(puzzle_record.path(self.pid),)), {2, 3}),
                ("partial", dict(skip=("content/obsolete/note.txt",)), {5}),
                ("index", dict(tamper=lambda runtime, cats: next(
                    e for e in runtime["entries"] if e["id"] == self.pid).update(name="Anders")), {2, 3, 5}),
                ("category", dict(tamper=lambda runtime, cats: cats["categories"].append(
                    dict(id="cat-tmp", name="Temp", order=98))), {1, 4}),
        ):
            with self.subTest(case=case):
                git(self.source, "pull", "-q", str(self.origin), "main")
                start = git(self.source, "rev-parse", "HEAD")
                self.integrate(**kwargs)
                before = self.snapshot()
                preview = self.check()
                self.assertEqual(self.snapshot(), before)
                self.assertFalse(preview["complete"])
                self.assertIsNone(preview["selection"])
                flagged = {i for i, e in enumerate(preview["entries"]) if not e["integrated"]}
                self.assertEqual(flagged, expected, preview["entries"])
                self.assertEqual([e["summary"] for e in preview["entries"]], rows)
                self.assertTrue(all(e["reasons"] for e in preview["entries"] if not e["integrated"]))
                with self.assertRaisesRegex(ValueError, "erneut"):
                    self.complete("0" * 64)
                self.assertEqual(self.snapshot(), before)
                git(self.source, "push", "-q", "-f", str(self.origin), start + ":refs/heads/main")
                git(self.source, "reset", "-q", "--hard", start)

    def test_guards_block_before_any_change(self):
        from tools.puzzle_production import github_rest
        self.stalled()
        main = self.integrate()
        pr = self.fake.pulls[1]
        before = self.snapshot()
        cases = [
            ("open", lambda: pr.update(state="open"), "offen oder gemergt"),
            ("merged", lambda: pr.update(merged=True), "offen oder gemergt"),
            ("head", lambda: pr["head"].update(sha="f" * 40), "anderen Stand"),
            ("branch", lambda: pr["head"].update(ref="pe/fremd"), "anderen Stand"),
            ("repo", lambda: pr["head"].update(repo={"full_name": "x/y"}), "anderen Stand"),
            ("number", lambda: pr.update(number=7), "anderen Stand"),
            ("unclear", lambda: pr.update(merged=None), "unklar"),
        ]
        for case, damage, message in cases:
            saved = deepcopy(pr)
            with self.subTest(case=case):
                damage()
                with self.assertRaisesRegex(ValueError, message):
                    self.check()
            pr.clear(); pr.update(saved)
        def offline(path, method="GET", value=None):
            raise github_rest.Failure("network", "offline")
        from tools.puzzle_editor import integrated
        with patch.object(publication, "api", side_effect=offline), self.assertRaises(github_rest.Failure):
            integrated.check(self.stock, self.SECRET)
        record = self.stock.data/puzzle_record.path(self.pid)
        original = record.read_bytes()
        record.write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "weicht ab"):
            self.check()
        record.write_bytes(original)
        foreign = self.stock.data/"docs/foreign.md"
        foreign.parent.mkdir(exist_ok=True); foreign.write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Fremde Änderungen"):
            self.check()
        foreign.unlink()
        self.assertEqual(self.snapshot(), before)
        # A preview binds main and journal: any later change needs a new check.
        preview = self.check()
        self.assertTrue(preview["complete"])
        journal = publication.operation_path(self.stock)
        raw = journal.read_bytes()
        publication.save(self.stock, dict(publication.load(self.stock), title="anders"))
        with self.assertRaisesRegex(ValueError, "erneut"):
            self.complete(preview["selection"])
        journal.write_bytes(raw)
        self.assertNotEqual(self.advance_main("docs/moved.md", "moved\n"), main)
        with self.assertRaisesRegex(ValueError, "erneut"):
            self.complete(preview["selection"])
        self.assertEqual(self.snapshot()[0], before[0])
        self.assertEqual(self.snapshot()[2], before[2])

    def test_published_indexes_bind_partial_takeover_and_stale_confirmation(self):
        self.stalled_rename()
        # Main has taken over the puzzle but still has the old category name.
        self.integrate(tamper=self.old_category, oryx=False)
        preview = self.check()
        self.assertFalse(preview["complete"])
        self.assertIsNone(preview["selection"])
        self.assertEqual([e["integrated"] for e in preview["entries"]], [False, True])
        published = {p: (self.stock.data/p).read_bytes() for p in stocks.INDEXES}
        cats, runtime = (json.loads(published[p]) for p in stocks.INDEXES)
        self.old_category(runtime, cats)
        for path, value in zip(stocks.INDEXES, (cats, runtime), strict=True):
            (self.stock.data/path).write_bytes(edit.encoded(value))
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "ursprünglichen Journalbaum"):
            self.check()
        self.assertEqual(self.snapshot(), before)
        # Restore the published bytes and integrate both entries. A preview is
        # now valid, but either individual index change invalidates it.
        for path, raw in published.items():
            (self.stock.data/path).write_bytes(raw)
            (self.source/path).write_bytes(raw)
        self.advance_main("docs/full-takeover.md", "Full takeover\n")
        preview = self.check()
        self.assertTrue(preview["complete"])
        for path, raw in published.items():
            with self.subTest(path=path):
                (self.stock.data/path).write_bytes(raw + b" ")
                before = self.snapshot()
                with self.assertRaisesRegex(ValueError, "ursprünglichen Journalbaum"):
                    self.complete(preview["selection"])
                self.assertEqual(self.snapshot(), before)
                (self.stock.data/path).write_bytes(raw)

    def test_interrupted_completion_resumes_after_restart(self):
        from tools.puzzle_editor.server import Service
        self.stalled()
        main = self.integrate(oryx=False)  # The service validates the real catalog on start.
        preview = self.check()
        with patch.object(stocks.Stock, "clear", side_effect=OSError("power")), self.assertRaisesRegex(OSError, "power"):
            self.complete(preview["selection"])
        self.assertIn("integrated", publication.load(self.stock))
        self.assertEqual(len(self.stock.entries()), len(self.op["entries"]))
        with self.assertRaisesRegex(ValueError, "Lokaler Abschluss bereits bestätigt"):
            self.publish(self.fake)
        # Restart: a new session only continues this exact, confirmed completion.
        service = Service(self.stock.data, state=self.stock.base.parent, stock=self.stock)
        self.addCleanup(service.close)
        self.assertTrue(service.status()["stock"]["publication"]["integrated"])
        with self.assertRaisesRegex(ValueError, "Zuerst „Lokalen Abschluss fortsetzen“"):
            service.update_stock()
        def run(body, confirm):
            with patch.object(publication, "api", side_effect=self.guard), \
                    patch.object(publication, "publisher_auth", return_value=_null()):
                service.integrated(body, confirm)
                service.thread.join(60)
            job = service.status()["job"]
            self.assertEqual(job["state"], "done", job["error"])
            return job["result"]
        resumed = run({"auth": "gh"}, False)["preview"]
        self.assertTrue(resumed["resume"] and resumed["complete"])
        self.assertEqual(run({"auth": "gh", "selection": resumed["selection"]}, True)["status"], "integrated")
        self.assertEqual(self.stock.state(), {"format": stocks.STOCK, "base": main, "applied": 0})
        self.assertIsNone(publication.load(self.stock))
        self.assertIsNone(service.status()["stock"]["publication"])

    def test_interrupted_before_checkout_keeps_foreign_work(self):
        from tools.puzzle_editor import integrated
        self.stalled()
        main = self.integrate()
        preview = self.check()
        with patch.object(integrated, "checkout_main", side_effect=OSError("power")), self.assertRaisesRegex(OSError, "power"):
            self.complete(preview["selection"])
        foreign = self.stock.data/"docs/foreign.md"
        foreign.parent.mkdir(exist_ok=True); foreign.write_text("x", encoding="utf-8")
        resumed = self.check()
        with self.assertRaisesRegex(ValueError, "Fremde Änderung"):
            self.complete(resumed["selection"])
        self.assertEqual(foreign.read_text(encoding="utf-8"), "x")
        self.assertEqual(len(self.stock.entries()), len(self.op["entries"]))
        foreign.unlink()
        self.assertEqual(self.complete(resumed["selection"])["main"], main)
        self.assertFalse(self.stock.changed_paths())

    def test_interrupted_final_status_preserves_prepared_index_and_resumes(self):
        from tools.puzzle_editor import integrated
        from tools.puzzle_editor.server import Service

        self.stalled()
        main = self.integrate(oryx=False)
        preview = self.check()
        self.assertTrue(preview["complete"])
        admin = integrated.git_admin(self.stock)
        index, lock = admin/"index", admin/"index.lock"
        real_run = stocks.processes.run
        commands = []

        def interrupt_status(command, **kwargs):
            commands.append(command)
            if "status" not in command or (admin/"HEAD").read_bytes() != (main + "\n").encode():
                return real_run(command, **kwargs)
            # Run the actual final Git reader on the newly installed read-tree
            # index. Interrupt delivery of its result to the completion code.
            # Ordinary git status refreshes that index, replacing its inode.
            mark = publication.load(self.stock)["integrated"]["checkout"]
            anchor = admin/("pe-integrated-" + mark["id"] + "-index")
            self.assertTrue(index.samefile(anchor))
            original = index.read_bytes()
            self.assertFalse(lock.exists())
            result = real_run(command, **kwargs)
            self.assertEqual((result.returncode, result.stdout), (0, b""))
            self.assertTrue(index.samefile(anchor))
            self.assertEqual(index.read_bytes(), original)
            self.assertFalse(lock.exists())
            self.assertFalse((admin/"HEAD.lock").exists())
            raise OSError("power during final status")

        with patch.object(stocks.processes, "run", interrupt_status), \
                self.assertRaisesRegex(OSError, "power during final status"):
            self.complete(preview["selection"])
        self.assertTrue(all("--no-optional-locks" in command for command in commands))
        self.assertEqual(integrated.head(self.stock), main)
        self.assertEqual([row["name"] for row in self.stock.entries()], self.op["entries"])
        self.assertIn("integrated", publication.load(self.stock))
        self.assertIsNone(publication.last(self.stock))

        before = self.snapshot()
        restarted = stocks.Stock(self.stock.base.parent, remote=self.stock.remote)
        service = Service(restarted.data, temporary=self.work.parent, state=restarted.base.parent, stock=restarted)
        try:
            self.assertTrue(service.status()["stock"]["publication"]["integrated"])
            self.assertEqual(self.snapshot(), before)

            def run(body, confirm, *, success=True):
                with patch.object(publication, "api", side_effect=self.guard), \
                        patch.object(publication, "publisher_auth", return_value=_null()):
                    service.integrated(body, confirm)
                    thread = service.thread
                    if thread:
                        thread.join(60)
                job = service.status()["job"]
                self.assertEqual(job["state"], "done" if success else "error", job["error"])
                return job["result"] if success else job["error"]

            resumed = run({"auth": "gh"}, False)["preview"]
            self.assertTrue(resumed["resume"] and resumed["complete"])
            self.assertEqual(self.snapshot(), before)
            body = {"auth": "gh", "selection": resumed["selection"]}
            # A genuinely unbound lock, including the empty status-lock shape,
            # stays foreign even when all content already matches main.
            lock.write_bytes(b"")
            self.assertIn("Git-Sperre", run(body, True, success=False))
            self.assertEqual(lock.read_bytes(), b"")
            self.assertEqual(self.snapshot(), before)
            lock.unlink()
            result = run(body, True)
            self.assertEqual((result["status"], result["main"]), ("integrated", main))
            self.assertEqual({row["id"] for row in result["catalog"]["entries"]}, {self.pid})
            self.assertIsNone(service.status()["stock"]["publication"])
        finally:
            service.close()
        self.assertEqual(restarted.state(), {"format": stocks.STOCK, "base": main, "applied": 0})
        self.assertFalse(restarted.changed_paths())
        self.assertFalse(any(admin.glob("pe-integrated-*")))
        self.assertFalse(lock.exists())
        self.assertFalse((admin/"HEAD.lock").exists())
        self.assertEqual(restarted.entries(), [])
        self.assertIsNone(publication.load(restarted))
        last = publication.last(restarted)
        self.assertIsNone(last["merge"])
        self.assertEqual(last["integrated"], dict(main=main, pr=1, closed_at="2026-12-19T10:00:00Z", commit=self.op["commit"]))
        self.assertEqual(publication.update(restarted, self.replay, lambda _: None), main)
        self.change({"visible": False})
        self.assertEqual(len(restarted.entries()), 1)

    def test_interrupted_inside_checkout_reaches_explicit_resume(self):
        import http.client
        import time
        from tools.puzzle_editor import integrated
        from tools.puzzle_editor.server import API, Service, catalog

        self.stalled()
        self.integrate(oryx=False)
        main = self.add_foreign_record()
        preview = self.check()
        self.assertTrue(preview["complete"])
        real = integrated.install_path
        foreign_record = puzzle_record.path("pz-oryx")
        admin = integrated.git_admin(self.stock)
        lock = admin/"index.lock"

        # A Git lock with no bound ownership must block even the initial
        # confirmation, preserving the unconfirmed journal and the queue.
        lock.write_bytes(b"foreign lock")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "Git-Sperre"):
            self.complete(preview["selection"])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(lock.read_bytes(), b"foreign lock")
        lock.unlink()

        def crash(stock, path, before, sha, stage):
            # The real transition has reserved Git's index and HEAD locks, and
            # writes one of the new paths before the process is interrupted.
            # Its Git-created target index has not been installed yet.
            target = integrated.tree_blobs(stock, main, [foreign_record])[foreign_record]
            real(stock, foreign_record, None, target, stage)
            raise OSError("power")

        with patch.object(integrated, "install_path", crash), self.assertRaisesRegex(OSError, "power"):
            self.complete(preview["selection"])
        self.assertIn("integrated", publication.load(self.stock))
        _, anchors = integrated.checkout_locks(self.stock, publication.load(self.stock))
        self.assertTrue(lock.samefile(anchors["index"]))
        self.assertTrue((admin/"HEAD.lock").samefile(anchors["HEAD"]))
        self.assertEqual(lock.read_bytes()[:4], b"DIRC")
        self.assertEqual(integrated.head(self.stock), self.op["base"])
        # Verify the exact remainder is a real lock at Git's normal index
        # path, including the native Git refusal reproduced in the review.
        interrupted = self.snapshot()
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            git(self.stock.data, "checkout", "-f", "--detach", main)
        self.assertIn(b"index.lock", failure.exception.stderr)
        self.assertEqual(self.snapshot(), interrupted)
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            catalog(self.stock.data)
        before = self.snapshot()
        service = Service(self.stock.data, temporary=self.work.parent, state=self.stock.base.parent, stock=self.stock)
        service.bind()

        def call(route, body=None):
            conn = http.client.HTTPConnection("127.0.0.1", service.http.server_port, timeout=60)
            headers = {"X-PE-Session": service.secret}
            if body is not None:
                headers.update({"Origin": service.origin, "Content-Type": "application/json"})
            try:
                conn.request("POST" if body is not None else "GET", API+route,
                             json.dumps(body).encode() if body is not None else None, headers)
                response = conn.getresponse()
                value = json.loads(response.read())
                self.assertIn(response.status, (200, 202), value)
                return value
            finally:
                conn.close()

        def job(route, body, *, success=True):
            start = call(route, body)
            for _ in range(1200):
                item = call("status")["job"]
                if item["id"] == start["job"] and item["state"] != "running":
                    self.assertEqual(item["state"], "done" if success else "error", item["error"])
                    return item["result"] if success else item["error"]
                time.sleep(.05)
            self.fail("job timeout")

        try:
            self.assertTrue(call("status")["stock"]["publication"]["integrated"])
            self.assertEqual(self.snapshot(), before)
            with patch.object(publication, "api", side_effect=self.guard), \
                    patch.object(publication, "publisher_auth", return_value=_null()):
                resumed = job("stock/integrated/check", {"auth": "gh"})["preview"]
                self.assertTrue(resumed["resume"] and resumed["complete"])
                self.assertEqual(self.snapshot(), before)
                body = {"auth": "gh", "selection": resumed["selection"]}
                # Identical lock bytes are insufficient when the lock is not
                # the journal's own file. Preserve even this ambiguous lock.
                lock_bytes = lock.read_bytes()
                lock.unlink()
                lock.write_bytes(lock_bytes)
                self.assertFalse(lock.samefile(anchors["index"]))
                blocked = self.snapshot()
                self.assertIn("Git-Sperre", job("stock/integrated/complete", body, success=False))
                self.assertEqual(self.snapshot(), blocked)
                self.assertEqual(lock.read_bytes(), lock_bytes)
                self.assertFalse(lock.samefile(anchors["index"]))
                lock.unlink()
                import os
                os.link(anchors["index"], lock)
                # Unknown bytes must survive an attempted resume.
                for path in (foreign_record, *stocks.INDEXES):
                    with self.subTest(path=path):
                        local = self.stock.data/path
                        raw = local.read_bytes()
                        local.write_bytes(raw + b" ")
                        damaged = self.snapshot()
                        self.assertIn("Fremde Änderung", job("stock/integrated/complete", body, success=False))
                        self.assertEqual(self.snapshot(), damaged)
                        self.assertTrue(lock.samefile(anchors["index"]))
                        local.write_bytes(raw)
                # One of the two indexes has also reached main, the other
                # still has the published bytes. The catalog is still mixed.
                path = stocks.INDEXES[0]
                (self.stock.data/path).write_bytes(self.stock.git("show", main + ":" + path))
                # A file changed after the transition scan must still be
                # preserved at the last guard before the atomic replacement.
                changed = {}
                def late_change(stock, path, before, sha, stage):
                    local = stock.data/path
                    original = local.read_bytes() if local.exists() else None
                    changed[path] = original
                    local.parent.mkdir(parents=True, exist_ok=True)
                    local.write_bytes(b"foreign after scan")
                    return real(stock, path, before, sha, stage)
                with patch.object(integrated, "install_path", late_change):
                    self.assertIn("Fremde Änderung", job("stock/integrated/complete", body, success=False))
                self.assertEqual(len(changed), 1)
                for path, raw in changed.items():
                    local = self.stock.data/path
                    self.assertEqual(local.read_bytes(), b"foreign after scan")
                    if raw is None:
                        local.unlink()
                    else:
                        local.write_bytes(raw)
                self.assertEqual([row["name"] for row in self.stock.entries()], self.op["entries"])
                # Another interruption after the real index is committed but
                # before HEAD is committed must also be resumable.
                replace = os.replace
                def stop_after_index(source, target):
                    replace(source, target)
                    if source == lock and target == admin/"index":
                        raise OSError("power after index")
                with patch.object(integrated.os, "replace", stop_after_index):
                    self.assertIn("power after index", job("stock/integrated/complete", body, success=False))
                self.assertFalse(lock.exists())
                self.assertTrue((admin/"index").samefile(anchors["index"]))
                self.assertTrue((admin/"HEAD.lock").samefile(anchors["HEAD"]))
                self.assertEqual(integrated.head(self.stock), self.op["base"])
                self.assertEqual([row["name"] for row in self.stock.entries()], self.op["entries"])
                self.assertIn("integrated", publication.load(self.stock))
                result = job("stock/integrated/complete", body)
            self.assertEqual(result["status"], "integrated")
            self.assertEqual(self.stock.state(), {"format": stocks.STOCK, "base": main, "applied": 0})
            self.assertFalse(self.stock.changed_paths())
            self.assertFalse(lock.exists())
            self.assertFalse((admin/"HEAD.lock").exists())
            self.assertFalse(any(admin.glob("pe-integrated-*")))
            self.assertEqual(self.stock.entries(), [])
            self.assertIsNone(publication.load(self.stock))
            self.assertIsNone(publication.last(self.stock)["merge"])
            self.assertEqual(publication.last(self.stock)["integrated"],
                             dict(main=main, pr=1, closed_at="2026-12-19T10:00:00Z", commit=self.op["commit"]))
            self.assertIsNone(call("status")["stock"]["publication"])
            self.assertEqual({row["id"] for row in result["catalog"]["entries"]}, {self.pid, "pz-oryx"})
            self.assertEqual(job("stock/update", {})["main"], main)
            listing = call("catalog")
            detail = job("detail", {"id": self.pid, "snapshot": listing["snapshot"]})
            plan = job("plan", {"id": self.pid, "snapshot": detail["snapshot"], "metadata": {"visible": False},
                                "text": None, "profile": None, "reveal": None, "background": None})
            self.assertEqual(job("apply", {"id": self.pid, "plan": plan["plan"]})["status"], "updated")
            self.assertEqual(len(call("status")["stock"]["entries"]), 1)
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
