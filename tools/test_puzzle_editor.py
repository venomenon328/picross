"""Small change-scoped HTTP/ownership regressions; no catalog, browser or engine replay."""
import http.client
import json
import socket
import subprocess
from pathlib import Path
import tempfile
import time
import unittest

from tools.puzzle_editor.server import Service, API, HTTP, Handler
from tools.puzzle_editor.settings import DEFAULT_CODEX_WORK_ROOT
from tools.puzzle_production.contract import write_json


def fixture(root):
    (root/".git").mkdir(parents=True)
    write_json(root/"content/categories.json", {"format": "picross-categories-v1", "categories": []})
    write_json(root/"game/data/registry.json", {"format": "picross-runtime-registry-v9", "categories": [], "entries": []})
    return root


class EditorUIRegression(unittest.TestCase):
    def test_maintenance_handlers(self):
        subprocess.run(["node", str(Path(__file__).with_name("check_editor_discard.cjs"))],
                       check=True, timeout=30)


class EditorHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="pe-http-")
        self.home = Path(self.temp.name)
        self.root = fixture(self.home/"checkout")
        self.service = Service(self.root, temporary=self.home, state=self.home/"settings")
        self.service.bind()

    def tearDown(self):
        self.service.close(); self.temp.cleanup()

    def call(self, route, body=None, *, token=True, origin=None, method=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.service.http.server_port, timeout=30)
        args = {"X-PE-Session": self.service.secret} if token else {}
        if body is not None:
            args.update({"Origin": self.service.origin, "Content-Type": "application/json"})
            if not isinstance(body, bytes): body = json.dumps(body).encode()
        if origin is not None: args["Origin"] = origin
        args.update(headers or {})
        conn.request(method or ("POST" if body is not None else "GET"), route, body, args)
        response = conn.getresponse(); raw = response.read(); status = response.status
        all_headers = dict(response.getheaders()); conn.close()
        return status, raw, all_headers

    def translation(self, action, status=200, **body):
        code, raw, _ = self.call(API+"translations/"+action, body)
        self.assertEqual(code, status, raw)
        return json.loads(raw)

    def translation_sources(self):
        from tools import i18n_sources as src

        words = {key: "Test" for key in src.CONTEXT}
        for key, names in src.VARIABLES.items():
            value = "Nr. " + " ".join("{" + name + "}" for name in names)
            words[key] = dict(one=value, other=value) if key in src.SELECTORS else value
        titles = {role: role for role in src.ART}
        language = {key: "Wahl" for key in src.LANGUAGE_METADATA}
        language["language.accessible"] = "Auswahl {name}"
        choice = self.root/src.LANGUAGE
        choice.parent.mkdir(parents=True)
        choice.write_text("const DE = " + json.dumps(language))
        (self.root/src.ACCOUNT).parent.mkdir(exist_ok=True)
        (self.root/src.PLAY).write_bytes((Path(__file__).resolve().parents[1]/src.PLAY).read_bytes())
        (self.root/src.ACCOUNT).write_bytes((Path(__file__).resolve().parents[1]/src.ACCOUNT).read_bytes())
        (self.root/src.SETTINGS).write_bytes((Path(__file__).resolve().parents[1]/src.SETTINGS).read_bytes())
        (self.root/src.HELP).write_bytes((Path(__file__).resolve().parents[1]/src.HELP).read_bytes())
        (self.root/src.CATALOG).write_text(f"const DE = {json.dumps(words)}\n"
                                          f"const FILTER_KEYS = {json.dumps(src.FILTERS)}")
        (self.root/src.TITLES).write_text("const TITLES = " + json.dumps(titles))
        assets = [dict(file=file, title=role) for role, file in src.ART.items()]
        write_json(self.root/src.MANIFEST, dict(format="picross-view-title-art-v1", assets=assets))
        return language, choice

    def test_private_intake_binding_interruption_and_replay(self):
        from unittest.mock import patch
        from uuid import uuid4
        from tools import i18n_model as model
        from tools.puzzle_production import motif_transfer as wire
        pid = "pz-current"
        row = wire.source_row(pid, "name", "Wolkenwal")
        key = row["key"]
        public = self.root/"content/i18n/en.json"
        public.parent.mkdir()
        target = model.translation(row, "Sky whale", "manual", reviewed=True, **wire.POLICY)
        public.write_bytes(model.encode([target], **wire.POLICY))
        field = dict(de=row["text"], version=model.version(row), text="Cloud whale", origin="manual", base="unknown")
        doc = dict(format=wire.FORMAT, transfer=str(uuid4()), id=pid, fields={key:field})
        raw = json.dumps(wire.seal(doc))
        svc = self.service.translations
        with patch("tools.i18n_sources.extract", return_value=[row]):
            request = dict(id=pid, revision=self.translation("open", locale="en")["revision"], raw=raw)
            for bad in (raw.replace("Cloud", "X"), raw + " "*wire.LIMIT, raw.replace("{", '{"id":"x",', 1),
                        json.dumps(wire.seal(dict(doc, path="x"))), json.dumps(wire.seal(dict(doc, id="pz-other"))),
                        json.dumps(wire.seal(dict(doc, fields={key:dict(field, version=None)})))):
                self.translation("intake", 409, **dict(request, raw=bad))
            self.translation("intake", 409, **dict(request, id="pz-other"))
            for base in (None, target):
                packet = wire.seal(dict(doc, fields={key:dict(field, base=base)}))
                self.assertEqual(wire.packet(model._bytes(packet)), packet)
            preview = self.translation("intake", **request)
            self.assertTrue(preview["comparison"][key]["protected"])
            choices = {key:dict(confirm=True, compare=False)}
            request.update(preview=preview["preview"], choices=choices)
            self.translation("receive", 409, **request)
            choices[key]["compare"] = True
            with patch.object(svc, "save", side_effect=OSError("before")):
                self.translation("receive", 409, **request)
            svc.reset()
            opened = self.translation("open", locale="en")
            self.assertFalse(opened["private"])
            retry = dict(id=pid, revision=opened["revision"], raw=raw)
            preview = self.translation("intake", **retry)
            self.assertTrue(preview["retry"])
            with patch("tools.puzzle_editor.intake.finish", side_effect=OSError("after")):
                self.translation("receive", 409, preview=preview["preview"], choices=choices, **retry)
            svc.reset()
            with patch.object(svc, "save", side_effect=AssertionError):
                for _ in range(2):
                    self.assertEqual(self.translation("intake", **retry)["received"], wire.seal(doc)["digest"])
            result = self.translation("open", locale="en")
            self.assertTrue(result["private"])
            self.assertTrue(result["rows"][key]["status"]["unchecked"])
            self.assertEqual(result["rows"][key]["target"]["text"], "Cloud whale")
            self.assertEqual(result["public"][key], target)
            self.assertEqual(result["reconcile"][key]["baseline"], target)
            self.assertEqual(result["reconcile"][key]["status"], "local")

    def test_empty_french_overview_and_reviewed_subset(self):
        from tools import i18n_model as model
        from tools.puzzle_editor import language_management as management
        self.translation_sources()
        policy = dict(locale="fr-FR", forms=["one", "other"])
        path = self.root/"content/i18n/fr-FR.json"
        path.parent.mkdir()
        original = model.encode([], **policy)
        path.write_bytes(original)
        self.assertEqual(self.translation("list")["locales"], ["fr-FR"])
        initial, = self.translation("overview")["languages"]
        self.assertFalse(initial["installed"] or initial["translated"] or initial["private"])
        data = self.translation("open", locale="fr-FR")
        for key, text, review in [("ui.settings.language.label", "Langue", True),
                                  ("ui.settings.language.retry", "Réessayer", False)]:
            view = self.translation("direct", locale="fr-FR", revision=data["revision"], key=key, text=text)
            data = self.translation("apply", job=view["job"], preview=view["preview"],
                                    choices={key: dict(confirm=False, review=review)})
        row, = self.translation("overview")["languages"]
        self.assertEqual((row["translated"], row["text_ready"], row["unchecked"]), (2, 1, 1))
        reviewed = ["ui.settings.language.label"]
        self.translation("implementation", 409, locale="fr-FR", revision=data["revision"], keys=reviewed)
        svc = self.service.translations
        draft = svc.open(svc.settings.directory/"catalog-translations", "fr-FR")
        with self.assertRaisesRegex(ValueError, "nicht geprüft"):
            management.selection(draft, ["ui.settings.language.retry"])
        rows = management.selection(draft, reviewed)
        report, files = management.candidate(self.root, draft, rows)
        self.assertEqual(report["ready"], 1)
        self.assertEqual(json.loads(files["game/data/extra-languages.json"]), ["fr-FR"])
        self.assertEqual(json.loads(files["game/data/i18n-language-fr-FR.json"])["overrides"],
                         {"language.label": "Langue"})
        self.assertEqual(len(model.decode(files["content/i18n/fr-FR.json"], **policy)), 1)
        self.assertEqual(path.read_bytes(), original)
        path.write_bytes(files["content/i18n/fr-FR.json"])
        with self.assertRaises(ValueError):
            management.candidate(self.root, draft, rows)

    def test_selection_only_release_and_source_versions(self):
        from unittest.mock import patch
        from tools import i18n_model as model, i18n_preview
        from tools.puzzle_editor import language_release as release, translations
        from tools.puzzle_production.motif_transfer import POLICY, source_row
        name, info = [source_row("pz-current", kind, value) for kind, value in
                      (("name", "Wolkenwal"), ("info", "Ein Absatz."))]
        rows = [name, info]
        retired = source_row("pz-retired", "name", "Alt")

        def reviewed(row, text):
            return model.translation(row, text, "manual", reviewed=True, **POLICY)

        old = [reviewed(name, "Sky whale"), reviewed(info, "A paragraph."), reviewed(retired, "Old")]
        private = [reviewed(name, "Cloud whale"), reviewed(info, "Keep private.")]
        public = self.root/translations.ENGLISH
        public.parent.mkdir()
        public.write_bytes(model.encode(old, **POLICY))
        formatted = (json.dumps(json.loads(public.read_bytes()), ensure_ascii=False, sort_keys=True, indent=2)
                     + "\n").encode()
        public.write_bytes(formatted)
        from tools.puzzle_editor import translation_draft as drafts
        from tools.puzzle_editor.translation_reconciliation import LocalEdit
        # Own resolved edits against their public baselines (PE-I18N-B private v2 intent).
        draft = drafts.Draft(drafts.V2, tuple(POLICY["forms"]),
                             {row["key"]: LocalEdit("en", row, before)
                              for row, before in zip(private, old)})
        stock = translations.language(model.encode(rows, locale="de"), public.read_bytes(), draft, "en", "revision")
        (self.root/release.NAMES).write_bytes(i18n_preview._project(rows, old, scope="names", **POLICY)[0])
        with patch("tools.i18n_sources.extract", return_value=rows):
            _, files = release.candidate(self.root, stock, [name["key"]])
            self.assertEqual(set(files), {translations.ENGLISH, release.NAMES})
            self.assertEqual(model.decode(files[translations.ENGLISH], **POLICY), [private[0], *old[1:]])
            def selected(row):
                return json.dumps(row, ensure_ascii=False, sort_keys=True, indent=2).replace("\n", "\n    ").encode()
            self.assertEqual(files[translations.ENGLISH], formatted.replace(selected(old[0]), selected(private[0])))
            rows[0] = dict(name, text="Abendwal")
            with self.assertRaises(ValueError):
                release.candidate(self.root, stock, [name["key"]])
            states, _ = model.evaluate(rows, private, **POLICY)
            self.assertTrue(states[name["key"]]["stale"])
            self.assertTrue(states[info["key"]]["ready"])
            rows[:] = [name, dict(info, text=None)]
            states, _ = model.evaluate(rows, private, **POLICY)
            self.assertTrue(states[info["key"]]["missing_source"])
            self.assertTrue(states[name["key"]]["ready"])
            rows[1] = dict(info, text="Anderer Absatz.")
            self.assertTrue(model.evaluate(rows, private, **POLICY)[0][info["key"]]["stale"])
            rows[1] = info
            self.assertTrue(model.evaluate(rows, private, **POLICY)[0][info["key"]]["ready"])

    def test_exact_waves_protected_review_and_one_private_write(self):
        from unittest.mock import patch
        from tools import i18n_model as model
        from tools.puzzle_editor import translation_batch as batch, translations

        policy = dict(locale="en", forms=["one", "other"])
        rows = [model.ui(f"ui.test.key{i:02}", "Text", "Label") for i in range(18)]
        keys = [r["key"] for r in rows[:-1]]
        public = self.root/"content/i18n/en.json"
        public.parent.mkdir()
        original = [model.translation(r, "Private", "manual", reviewed=True, **policy)
                    for r in (rows[0], rows[-1], model.ui("ui.test.old", "Alt", "Label"))]
        public.write_bytes(model.encode(original, **policy))
        with patch("tools.i18n_sources.extract", return_value=rows):
            opened = self.translation("open", locale="en")
            plan = dict(locale="en", revision=opened["revision"], keys=keys[::-1], size=1,
                        include_reviewed=True, glossary=None)
            self.translation("plan", 409, **dict(plan, include_reviewed=False))
            service = self.service.translations
            for foreign in (False, True):
                if foreign:
                    other = self.translation("plan", **dict(plan, keys=keys[:1]))["batch"]
                before = dict(service.batches)
                # Discard the response. Only the handle sent by this tab is known.
                handle = "a" * 32
                self.translation("plan", batch=handle, **dict(plan, keys=keys[:16]))
                self.assertEqual(batch.active(service.batches), 16)
                self.translation("plan", 409, batch=handle, **plan)
                self.translation("cancel", id=handle)
                self.assertEqual(self.translation("open", locale="en"), opened)
                self.assertEqual(service.batches, before)
                self.assertFalse(service.transfers)
                if foreign:
                    self.translation("wave", batch=other)
                    self.translation("cancel", id=other)
            first = self.translation("plan", **plan)
            self.assertEqual(len(first["prompts"]), 16)
            self.assertEqual([k for i in first["order"] for k in first["groups"][i]], keys)
            self.translation("plan", 409, **plan)
            token = first["batch"]
            self.translation("finish", 409, batch=token, answers={})
            answers = {}

            def process(wave):
                for job, prompt in reversed(list(wave["prompts"].items())):
                    self.assertNotIn("Private", prompt)
                    reply = json.loads(prompt)["reply"]
                    entry, = reply["entries"]
                    key = entry["key"]
                    entry["text"] = "Example"
                    args = dict(batch=token, job=job, raw=json.dumps(reply))
                    if key == keys[0]:
                        self.translation("stage", 409, **dict(args, raw=json.dumps(dict(reply, locale="ja"))))
                        with patch.object(batch, "POOL", 1):
                            self.translation("stage", 409, **args)
                    view = self.translation("stage", **args)
                    if key == keys[0]:
                        self.assertTrue(view["changes"][key]["protected"])
                        self.translation("stage", 409, **args)
                    choice = None if key == keys[1] else dict(confirm=False, review=True)
                    answers[job] = dict(preview=view["preview"], choices={key: choice})

            process(first)
            process(self.translation("wave", batch=token))
            with patch.object(translations, "write_atomic", wraps=translations.write_atomic) as writer:
                self.translation("finish", 409, batch=token, answers=answers)
                writer.assert_not_called()
                first_id = first["order"][0]
                answers[first_id]["choices"][keys[0]]["confirm"] = True
                saved = self.translation("finish", batch=token, answers=answers)
                writer.assert_called_once()
            self.assertTrue(saved["private"])
            self.assertEqual(saved, self.translation("open", locale="en"))
            self.assertIsNone(saved["rows"][keys[1]]["target"])
            self.assertEqual(saved["rows"][rows[-1]["key"]]["target"], original[1])
            self.assertEqual(saved["retired"], original[2:])
            self.assertEqual(public.read_bytes(), model.encode(original, **policy))
            self.assertFalse(self.service.translations.batches)

    def test_chunk_binding_reissue_and_identical_private_copy(self):
        from unittest.mock import patch
        from tools import i18n_model as model
        from tools.puzzle_editor import translations
        from hashlib import sha256

        rows = [model.ui("ui.test." + k, k, "Label") for k in ("a", "b")]
        public = self.root/"content/i18n/en.json"
        public.parent.mkdir()
        policy = dict(locale="en", forms=["one", "other"])
        public.write_bytes(model.encode([], **policy))
        with patch("tools.i18n_sources.extract", return_value=rows):
            rev = self.translation("open", locale="en")["revision"]
            raw = json.dumps(dict(locale="en", revision=rev, keys=[r["key"] for r in rows],
                                  size=2, include_reviewed=False, glossary=None, batch="b" * 32))
            start = dict(action="plan", batch="b" * 32, bytes=len(raw), sha256=sha256(raw.encode()).hexdigest())
            upload = json.loads(self.call(API+"translations/begin", start)[1])["upload"]
            self.translation("chunk", upload=upload, index=0, text=raw[:20])
            self.translation("cancel", id=start["batch"])
            self.assertFalse(self.service.translations.transfers)
            for complete in (False, True):
                upload = json.loads(self.call(API+"translations/begin", start)[1])["upload"]
                self.translation("chunk", upload=upload, index=0, text=raw[:20])
                self.translation("chunk", 409, upload=upload, index=0, text=raw[:20])
                if complete:
                    self.translation("chunk", upload=upload, index=1, text=raw[20:])
                    plan = self.translation("complete", upload=upload)
                else:
                    self.translation("complete", 409, upload=upload)
            job, = plan["groups"]
            split = self.translation("split", batch=plan["batch"], job=job)
            self.assertEqual(len(split["prompts"]), 2)
            self.assertNotIn(job, split["groups"])
            self.translation("stage", 409, batch=plan["batch"], job=job, raw="{}")
            saved = self.translation("create", **policy)
            self.assertNotEqual(saved["revision"], rev)
            with patch.object(translations, "write_atomic") as writer:
                self.translation("wave", 409, batch=plan["batch"])
                writer.assert_not_called()

    def test_language_source_and_old_draft(self):
        from tools import i18n_sources as src, i18n_model as model

        language, choice = self.translation_sources()
        policy = dict(locale="en", forms=["one", "other"])
        area = "ui.settings.language"
        old = [r for r in src.extract(self.root)
               if not r["key"].startswith((area + ".", "ui.help.", "ui.play.", "ui.options.web.")) and r["key"] not in {"ui.catalog.best", "ui.catalog.page"}]
        old.append(model.ui("ui.catalog.retired", "Alt", "Old"))
        saved = [model.translation(r, r["text"], "manual", reviewed=True,
                                   illustrated=r["kind"] == "title", **policy) for r in old]
        draft = self.home/"settings/catalog-translations/draft-en.json"
        write_json(draft, dict(format="picross-pe-catalog-titles-v1", forms=policy["forms"],
                               target=json.loads(model.encode(saved, **policy))))
        before = draft.read_bytes()
        opened = self.translation("open", locale="en")
        self.assertEqual(draft.read_bytes(), before)
        for missing in ("ui.catalog.best", "ui.catalog.page", "ui.help.basics.tab", "ui.play.sheet", "ui.options.web.progress"):
            self.assertTrue(opened["rows"][missing]["status"]["missing"])
        select = dict(locale="en", revision=opened["revision"])
        group = self.translation("group", **select, filters=dict(area=area, missing=True), index=0, glossary=None)
        self.assertEqual([r["key"] for r in json.loads(group["prompt"])["german"]],
                         sorted("ui.settings." + key for key in language))
        web = self.translation("group", **select, filters=dict(area="ui.options.web", missing=True, size=100),
                               index=0, glossary=None)
        self.assertEqual({row["key"] for row in json.loads(web["prompt"])["german"]},
                         {key for key in opened["rows"] if key.startswith("ui.options.web.")})
        key = area + ".label"
        view = self.translation("direct", **select, key=key, text="Language")
        choices = {key: dict(review=True, confirm=False)}
        result = self.translation("apply", job=view["job"], preview=view["preview"], choices=choices)
        self.assertEqual(result["retired"], saved[-1:])
        self.assertEqual([result["rows"][r["key"]]["target"] for r in saved[:-1]], saved[:-1])
        before = draft.read_bytes()
        view = self.translation("direct", locale="en", revision=result["revision"],
                                key="ui.catalog.sheet", text="Page {number}")
        language["language.label"] = "Wählen"
        choice.write_text("const DE = " + json.dumps(language, ensure_ascii=False), encoding="utf-8")
        conflict = self.translation("apply", 409, job=view["job"], preview=view["preview"],
                                    choices={"ui.catalog.sheet": dict(review=True, confirm=True)})
        self.assertIn("Bestand oder Entwurf geändert", conflict["error"])
        rows = self.translation("open", locale="en")["rows"]
        self.assertEqual([k for k, row in rows.items() if row["status"]["stale"]], [key])
        self.assertEqual(rows[key]["target"], result["rows"][key]["target"])
        choice.unlink()
        self.assertIn(src.LANGUAGE, self.translation("open", 409, locale="en")["error"])
        self.assertEqual(draft.read_bytes(), before)

    def test_published_english_starts_private_editing_without_overwriting_drafts(self):
        from tools import i18n_model as model, i18n_sources as src

        self.translation_sources()
        key = "ui.help.basics.tab"
        row = next(r for r in src.extract(self.root) if r["key"] == key)
        policy = dict(locale="en", forms=["one", "other"])
        path = self.root/"content/i18n/en.json"
        path.parent.mkdir()
        target = model.translation(row, "First", "manual", reviewed=True, **policy)
        path.write_bytes(model.encode([target], **policy))
        self.assertEqual(self.translation("list")["locales"], ["en"])
        us = dict(policy, locale="en-US")
        american = model.translation(row, "US text", "manual", reviewed=True, **us)
        path.with_name("en-US.json").write_bytes(model.encode([american], **us))
        self.assertEqual(self.translation("list")["locales"], ["en", "en-US"])
        self.assertEqual(self.translation("open", locale="en-US")["rows"][key]["target"], american)
        draft = self.home/"settings/catalog-translations/draft-en.json"
        opened = self.translation("open", locale="en")
        self.assertFalse(draft.exists())
        self.assertEqual(opened["rows"][key]["target"], target)
        view = self.translation("direct", locale="en", revision=opened["revision"], key=key, text="Local")
        apply = dict(job=view["job"], preview=view["preview"], choices={key: dict(review=True, confirm=True)})
        path.write_bytes(model.encode([], **policy))
        self.translation("apply", 409, **apply)
        self.assertFalse(draft.exists())
        path.write_bytes(model.encode([target], **policy))
        self.translation("apply", **apply)
        self.assertEqual(path.read_bytes(), model.encode([target], **policy))
        self.assertEqual(self.translation("open", locale="en")["rows"][key]["target"]["text"], "Local")

    def example_english(self):
        """A complete reviewed example translation. Delivered wording, categories and drawings stay unread."""
        from hashlib import sha256
        from unittest.mock import patch
        from tools import i18n_model as model, i18n_sources as src

        self.translation_sources()
        folder, manifests = Path(src.MANIFEST).parent, {}
        for locale, suffix in (("de", ""), ("en", "-en")):
            assets = []
            for role in src.ART:
                name, raw = f"{role}{suffix}.png", f"synthetic {role} {locale}".encode()
                (self.root/folder/name).write_bytes(raw)
                assets.append(dict(role=role, file=name, title=role if locale == "de" else "EN " + role,
                                   sha256=sha256(raw).hexdigest(), bytes=len(raw)))
            name = (folder/f"manifest{suffix}.json").as_posix()
            write_json(self.root/name, dict(format="picross-view-title-art-v1", locale=locale, assets=assets))
            manifests[locale] = (name, sha256((self.root/name).read_bytes()).hexdigest())
        self.enterContext(patch.object(src, "TITLE_MANIFESTS", manifests))
        policy = dict(locale="en", forms=["one", "other"])
        rows = []
        for row in src.extract(self.root):
            text = row["text"]
            text = {form: "EN " + value for form, value in text.items()} if isinstance(text, dict) else "EN " + text
            rows.append(model.translation(row, text, "manual", reviewed=True,
                                          illustrated=row["kind"] == "title", **policy))
        public = "content/i18n/en.json"
        (self.root/public).parent.mkdir(parents=True, exist_ok=True)
        (self.root/public).write_bytes(model.encode(rows, **policy))
        return public

    def test_private_creation_uses_saved_revision_for_first_web_edit(self):
        public = self.root/self.example_english()
        baseline = public.read_bytes()
        opened = self.translation("create", locale="en", forms=["one", "other"])
        self.assertEqual(opened["revision"], self.translation("open", locale="en")["revision"])
        self.translation("direct", locale="en", revision=opened["revision"],
                         key="ui.options.web.guide", text="Quick guide")
        self.assertEqual(public.read_bytes(), baseline)

    def test_title_file_and_private_manual_and_ai_edits(self):
        public = self.root/self.example_english()
        baseline = public.read_bytes()
        opened = self.translation("open", locale="en")
        key = "ui.title.help"
        before = opened["rows"][key]
        self.assertTrue(before["status"]["ready"])
        path = self.root/"game/art/drawing/view_titles/help-en.png"
        data = path.read_bytes()
        path.write_bytes(b"")
        bad = self.translation("open", locale="en")["rows"][key]["status"]
        self.assertEqual((bad["image"], bad["artwork"]["file"], bad["ready"]), ("current", "invalid", False))
        path.write_bytes(data)
        for action, text in (("direct", "Guide"), ("group", "Instructions")):
            binding = dict(locale="en", revision=opened["revision"])
            if action == "direct":
                view = self.translation(action, **binding, key=key, text=text)
            else:
                job = self.translation(action, **binding, filters=dict(area="ui.title", include_reviewed=True),
                                       index=0, glossary=None)
                reply = json.loads(job["prompt"])["reply"]
                for entry in reply["entries"]:
                    entry["text"] = text
                view = self.translation("reply", job=job["job"], raw=json.dumps(reply))
            status = view["changes"][key]["resulting_status"]
            self.assertEqual((status["image"], status["artwork"]["matches"]), ("stale", False))
            choices = dict.fromkeys(view["changes"])
            choices[key] = dict(review=True, confirm=True)
            self.translation("apply", job=view["job"], preview=view["preview"], choices=choices)
            opened = self.translation("open", locale="en")
            row = opened["rows"][key]
            self.assertEqual(row["target"]["image"], before["target"]["image"])
            self.assertEqual(row["target"]["text"], text)
            self.assertTrue(row["status"]["text_ready"])
            self.assertFalse(row["status"]["ready"])
            self.assertEqual(row["status"]["image"], "stale")
        self.assertEqual(public.read_bytes(), baseline)

    def test_example_baseline_and_private_help_only_draft(self):
        public = self.example_english()
        baseline = (self.root/public).read_bytes()
        draft = self.home/"settings/catalog-translations/draft-en.json"
        opened = self.translation("open", locale="en")["rows"]
        self.assertFalse(draft.exists())
        for key, row in opened.items():
            if row["de"]["kind"] != "title":
                self.assertTrue(row["status"]["text_ready"], key)
        old = json.loads(baseline)
        old["entries"] = [r for r in old["entries"] if r["key"].startswith("ui.help.")]
        write_json(draft, dict(format="picross-pe-catalog-titles-v1", forms=["one", "other"], target=old))
        original = draft.read_bytes()
        inventory = self.translation("open", locale="en")
        reopened = inventory["rows"]
        # PE-I18N-B: a v1 draft has no history. Absent rows follow public, equal rows
        # match public, nothing becomes own work and opening converts nothing.
        for key, row in reopened.items():
            self.assertEqual(row["target"], opened[key]["target"], key)
        self.assertEqual(inventory["reconcile"], {})
        self.assertTrue(inventory["legacy"] and inventory["settle"])
        self.assertEqual(draft.read_bytes(), original)
        self.assertEqual((self.root/public).read_bytes(), baseline)

    def test_account_area_keeps_reviewed_private_edits_and_rejects_bad_placeholders(self):
        self.translation_sources()
        opened = self.translation("create", locale="en", forms=["one", "other"])
        key = "ui.account.local.open"
        manual = "Open {name} locally"
        view = self.translation("direct", locale="en", revision=opened["revision"], key=key, text=manual)
        saved = self.translation("apply", job=view["job"], preview=view["preview"],
                                 choices={key: dict(review=True, confirm=False)})
        binding = dict(locale="en", revision=saved["revision"])
        filters = dict(area="ui.account", include_reviewed=True, size=100)
        job = self.translation("group", **binding, filters=filters, index=0, glossary=None)
        prompt = json.loads(job["prompt"])
        self.assertNotIn(manual, job["prompt"])
        reply = prompt["reply"]
        for entry in reply["entries"]:
            self.assertTrue(entry["key"].startswith("ui.account."))
            entry["text"] = saved["rows"][entry["key"]]["de"]["text"]
        local = next(row for row in reply["entries"] if row["key"] == key)
        local["text"] = "Open {user}"
        self.translation("reply", 409, job=job["job"], raw=json.dumps(reply))
        local["text"] = "Load {name}"
        view = self.translation("reply", job=job["job"], raw=json.dumps(reply))
        self.assertTrue(view["changes"][key]["protected"])
        choices = dict.fromkeys(view["changes"])
        other = "ui.account.login"
        choices[other] = dict(review=True, confirm=False)
        self.translation("apply", job=view["job"], preview=view["preview"], choices=choices)
        rows = self.translation("open", locale="en")["rows"]
        self.assertEqual(rows[key], saved["rows"][key])
        self.assertEqual(rows[other]["target"]["origin"], "ai")
        self.assertTrue(rows[other]["status"]["text_ready"])

    def test_play_and_settings_area_edits_and_plural_exchange(self):
        self.translation_sources()
        self.translation("create", locale="en", forms=["one", "other"])
        for area, key in (("ui.options", "ui.options.display.countdown"), ("ui.play", "ui.play.check.marked")):
            with self.subTest(area=area):
                self.exercise_plural_area(area, key)

    def exercise_plural_area(self, area, key):
        opened = self.translation("open", locale="en")
        binding = dict(locale="en", revision=opened["revision"])
        filters = dict(area=area, size=100)
        expected = {k for k in opened["rows"] if k.startswith(area + ".")}
        groups = []
        # Request every group up to the first rejection: an area may span several groups.
        for index in range(len(expected) + 1):
            code, raw, _ = self.call(API+"translations/group", dict(
                **binding, filters=filters, index=index, glossary=None))
            if code == 409:
                self.assertIn("Keine passende Gruppe", json.loads(raw)["error"])
                break
            self.assertEqual(code, 200, raw)
            job = json.loads(raw)
            groups.append((job, json.loads(job["prompt"])["reply"]))
        else:
            self.fail("group requests never ended with a rejection")
        seen = [[row["key"] for row in reply["entries"]] for _, reply in groups]
        self.assertTrue(all(seen))
        flat = [k for keys in seen for k in keys]
        self.assertEqual(len(flat), len(set(flat)), "groups overlap or repeat a key")
        self.assertEqual(set(flat), expected)
        if area == "ui.play":
            self.assertGreaterEqual(len(groups), 2)
        job, reply = next(group for group, keys in zip(groups, seen) if key in keys)
        for row in reply["entries"]:
            row["text"] = opened["rows"][row["key"]]["de"]["text"]
        count = next(row for row in reply["entries"] if row["key"] == key)
        count["text"] = {"one": "{count} second"}
        self.translation("reply", 409, job=job["job"], raw=json.dumps(reply))
        count["text"]["other"] = "{count} seconds"
        view = self.translation("reply", job=job["job"], raw=json.dumps(reply))
        choices = dict.fromkeys(view["changes"])
        choices[key] = dict(review=True, confirm=False)
        result = self.translation("apply", job=view["job"], preview=view["preview"], choices=choices)
        self.assertEqual(result["rows"][key]["target"]["origin"], "ai")
        manual = dict(one="Only {count} second", other="Only {count} seconds")
        view = self.translation("direct", locale="en", revision=result["revision"], key=key, text=manual)
        self.translation("apply", job=view["job"], preview=view["preview"], choices={key: choices[key]})
        saved = self.translation("open", locale="en")["rows"][key]
        self.assertEqual(saved["target"]["origin"], "manual")
        self.assertEqual(saved["target"]["text"], manual)
        self.assertTrue(saved["status"]["text_ready"])

    def test_help_exchange_and_source_conflict(self):
        from tools import i18n_sources as src

        self.translation_sources()
        opened = self.translation("create", locale="en", forms=["one", "other"])
        draft = self.home/"settings/catalog-translations/draft-en.json"
        before = draft.read_bytes()
        binding = dict(locale="en", revision=opened["revision"])
        job = self.translation("group", **binding, filters=dict(area="ui.help", size=100, missing=True),
                               index=0, glossary=None)
        prompt = json.loads(job["prompt"])
        self.assertEqual(len(prompt["german"]), 95)
        expected = {r["key"]: r["text"] for r in src.extract(self.root) if r["key"].startswith("ui.help.")}
        self.assertEqual({r["key"]: r["text"] for r in prompt["german"]}, expected)
        self.assertCountEqual([r["key"] for r in prompt["reply"]["entries"]], expected.keys())
        self.assertTrue(all(r["key"].startswith("ui.help.") and "location" not in r for r in prompt["german"]))
        reply = prompt["reply"]
        for row in reply["entries"]:
            row["text"] = "Example"
        row["text"] = "{bad}"
        self.translation("reply", 409, job=job["job"], raw=json.dumps(reply))
        self.assertEqual(draft.read_bytes(), before)
        row["text"] = "Corrected"
        view = self.translation("reply", job=job["job"], raw=json.dumps(reply))
        tabs = [entry for entry in reply["entries"] if entry["key"].endswith(".tab")]
        self.assertEqual(len(tabs), 4)
        for tab in tabs:
            key = tab["key"]
            for invalid in ("How to\nplay", "How to\tplay"):
                with self.subTest(key=key, text=invalid):
                    direct = self.translation("direct", 409, **binding, key=key, text=invalid)
                    original_text = tab["text"]
                    tab["text"] = invalid
                    group = self.translation("reply", 409, job=job["job"], raw=json.dumps(reply))
                    tab["text"] = original_text
                    revised = self.translation("revise", 409, job=view["job"], preview=view["preview"],
                                               edits={key: invalid})
                    for error in (direct, group, revised):
                        self.assertIn(key, error["error"])
                    self.assertEqual(draft.read_bytes(), before)
        choices = dict.fromkeys(view["changes"])
        choices[row["key"]] = dict(review=True, confirm=False)
        path = self.root/src.HELP
        original = path.read_bytes()
        path.write_bytes(original.replace(b'Spielprinzip', b'Prinzip', 1))
        self.translation("apply", 409, job=view["job"], preview=view["preview"], choices=choices)
        self.assertEqual(draft.read_bytes(), before)
        current = self.translation("open", locale="en")
        key = "ui.help.basics.tab"
        manual = self.translation("direct", locale="en", revision=current["revision"], key=key, text="Basics")
        self.translation("apply", job=manual["job"], preview=manual["preview"],
                         choices={key: dict(review=True, confirm=False)})
        path.write_bytes(original)
        stale = self.translation("open", locale="en")
        self.assertTrue(stale["rows"][key]["status"]["stale"])
        edit = self.translation("direct", locale="en", revision=stale["revision"], key=key, text="Rules")
        self.assertTrue(edit["changes"][key]["protected"])
        path.write_bytes(original + b" " * 1048576)
        self.assertIn(src.HELP, self.translation("open", 409, locale="en")["error"])

    def test_catalog_plural_group_and_export(self):
        from tools import i18n_preview
        from unittest.mock import patch

        self.translation_sources()
        policy = dict(locale="en", forms=["one", "other"])
        draft = self.translation("create", **policy)
        key = "ui.catalog.best"
        group = self.translation("group", locale="en", revision=draft["revision"],
                                 filters=dict(area="ui.catalog", size=50), index=0, glossary=None)
        reply = json.loads(group["prompt"])["reply"]
        for row in reply["entries"]:
            row["text"] = draft["rows"][row["key"]]["de"]["text"]
        rating = next(row for row in reply["entries"] if row["key"] == key)
        for bad in ({"other": "{count} stars"}, {"one": "{n} star", "other": "{count} stars"}):
            rating["text"] = bad
            self.translation("reply", 409, job=group["job"], raw=json.dumps(reply))
            self.assertEqual(draft, self.translation("open", locale="en"))
        rating["text"] = {"one": "{count} star", "other": "{count} stars"}
        view = self.translation("reply", job=group["job"], raw=json.dumps(reply))
        choices = dict.fromkeys(view["changes"])
        choices[key] = dict(review=True, confirm=False)
        self.translation("apply", job=view["job"], preview=view["preview"], choices=choices)
        source = self.home/"settings/catalog-translations/draft-en.json"
        output = self.home/"preview.json"
        with patch.object(i18n_preview, "ROOT", self.root):
            report = i18n_preview.export(source, output, **policy)
        self.assertEqual(report["counts"]["included"], 1)
        self.assertEqual(json.loads(output.read_bytes())["overrides"], {"best": rating["text"]})

    def test_motif_lifecycle_in_bound_checkout(self):
        import shutil
        from tests.puzzle_production.catalog_fixtures import registered
        from tools.puzzle_production import puzzle_record

        self.translation_sources()
        self.translation("create", locale="en", forms=["one", "other"])
        draft = self.home/"settings/catalog-translations/draft-en.json"
        old = draft.read_bytes()
        registered(self.home, stem="demo", save_slot="demo")
        key = "puzzle.pz-current.name"
        path = puzzle_record.path("pz-current")
        registry = "game/data/registry.json"
        for name in ("content/categories.json", registry, path):
            (self.root/name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(self.home/"base"/name, self.root/name)
        opened = self.translation("open", locale="en")
        self.assertTrue(opened["rows"][key]["status"]["missing"])
        self.assertEqual(draft.read_bytes(), old)
        view = self.translation("direct", locale="en", revision=opened["revision"], key=key, text="Hen {a}")
        saved = self.translation("apply", job=view["job"], preview=view["preview"],
                                 choices={key: dict(review=True, confirm=False)})
        before = draft.read_bytes()
        record = json.loads((self.root/path).read_bytes())
        runtime = json.loads((self.root/registry).read_bytes())
        record["name"] = "Huhn {a}"
        (self.root/path).write_bytes(puzzle_record.encode(record))
        self.assertIn(path, self.translation("open", 409, locale="en")["error"])
        runtime["entries"][0]["name"] = record["name"]
        write_json(self.root/registry, runtime)
        current = self.translation("open", locale="en")
        self.assertTrue(current["rows"][key]["status"]["stale"])
        self.assertEqual(current["rows"][key]["target"], saved["rows"][key]["target"])
        job = self.translation("group", locale="en", revision=current["revision"],
                               filters=dict(area="puzzle", stale=True), index=0, glossary=None)
        prompt = json.loads(job["prompt"])
        self.assertEqual([row["key"] for row in prompt["german"]], [key])
        for private in (path, "Hen {a}", "definition", "difficulty", "save_slot"):
            self.assertNotIn(private, job["prompt"])
        reply = prompt["reply"]
        reply["entries"][0]["text"] = "Chicken {a}"
        self.translation("reply", 409, job=job["job"], raw=json.dumps(dict(reply, locale="fr")))
        view = self.translation("reply", job=job["job"], raw=json.dumps(reply))
        self.assertTrue(view["changes"][key]["protected"])
        self.translation("apply", 409, job=job["job"], preview=view["preview"],
                         choices={key: dict(review=True, confirm=False)})
        (self.root/path).unlink()
        write_json(self.root/registry, dict(runtime, entries=[]))
        self.assertEqual(self.translation("open", locale="en")["retired"], [saved["rows"][key]["target"]])
        self.assertEqual(draft.read_bytes(), before)

    def test_info_exchange_preserves_prose_and_review(self):
        import shutil
        from tests.puzzle_production.catalog_fixtures import registered
        from tools import i18n_preview, motif_info, motif_stock
        from tools.puzzle_production import editor_change
        from unittest.mock import patch

        self.translation_sources()
        registered(self.home, stem="demo", save_slot="demo")
        base = self.home / "base"
        key = "puzzle.pz-current.info"
        identifier = "pz-current"
        self.translation("create", locale="en", forms=["one", "other"])
        with motif_info.session(self.home / "desk.db") as db:
            desk = motif_info.Desk(db, base)
            previous = None
            for text in ("Öl\n\n夢", "Neu\n\n夢"):
                draft = dict(text=text, kind="fact", exception="Kurz",
                             sources=[dict(title="PRIVAT", locator="Seite 1", claim="Beleg")])
                desk.edit(identifier, draft)
                revision = desk.show(identifier)["revision"]
                desk.review(identifier, revision)
                correction = {identifier: (previous, revision)} if previous else {}
                result = motif_stock.process(base, db, [identifier], data=desk.export()[0],
                                             apply=True, corrections=correction)
                self.assertEqual(result[0]["status"], "integrated")
                for path in ("content/categories.json", "game/data/registry.json", motif_info.puzzle_record.path(identifier)):
                    (self.root / path).parent.mkdir(exist_ok=True, parents=True)
                    shutil.copyfile(base / path, self.root / path)
                opened = self.translation("open", locale="en")
                row = opened["rows"][key]
                self.assertEqual(row["de"]["text"], text)
                if previous:
                    self.assertTrue(row["status"]["stale"])
                    self.assertEqual(row["target"]["text"], "Oil\n\n夢")
                    break
                self.assertTrue(row["status"]["missing"])
                job = self.translation("group", locale="en", revision=opened["revision"],
                                       filters=dict(area="puzzle.info"), index=0, glossary=None)
                self.assertNotIn("PRIVAT", job["prompt"])
                reply = json.loads(job["prompt"])["reply"]
                reply["entries"][0]["text"] = "Oil\n\n夢"
                view = self.translation("reply", job=job["job"], raw=json.dumps(reply))
                private = self.home / "settings/catalog-translations/draft-en.json"
                before = private.read_bytes()
                lock = self.root / editor_change.LOCK
                lock.write_bytes(b"pending")
                blocked = self.translation("apply", 409, job=job["job"], preview=view["preview"],
                                           choices={key: dict(review=True, confirm=False)})
                self.assertIn("publication", blocked["error"])
                self.assertEqual(private.read_bytes(), before)
                destination = self.home / "info-preview.json"
                with patch.object(i18n_preview, "ROOT", self.root), self.assertRaisesRegex(ValueError, "publication"):
                    i18n_preview.export(None, destination, locale="de", forms=None, scope="info")
                self.assertFalse(destination.exists())
                self.assertEqual(lock.read_bytes(), b"pending")
                lock.unlink()
                saved = self.translation("apply", job=job["job"], preview=view["preview"],
                                         choices={key: dict(review=True, confirm=False)})
                self.assertTrue(saved["rows"][key]["status"]["ready"])
                previous = revision

    def test_category_draft_and_conflicts(self):
        self.translation_sources()
        opened = self.translation("create", locale="en", forms=["one", "other"])
        draft = self.home/"settings/catalog-translations/draft-en.json"
        before = draft.read_bytes()
        path = self.root/"content/categories.json"
        entry = dict(id="birds", name="Vögel", order=1)
        source = dict(format="picross-categories-v1", categories=[entry])

        def write_categories():
            write_json(path, source)
            write_json(self.root/"game/data/registry.json", dict(format="picross-runtime-registry-v9",
                       entries=[], categories=[entry]))

        write_categories()
        key = "category.birds.name"
        current = self.translation("open", locale="en")
        self.assertNotEqual(opened["revision"], current["revision"])
        self.assertTrue(current["rows"][key]["status"]["missing"])
        self.assertEqual(draft.read_bytes(), before)
        select = dict(locale="en", revision=current["revision"])
        group = self.translation("group", **select, filters=dict(area="category", missing=True),
                                 index=0, glossary=None)
        self.assertEqual([r["key"] for r in json.loads(group["prompt"])["german"]], [key])
        view = self.translation("direct", **select, key=key, text="Birds")
        entry["order"] = 2
        write_categories()
        saved = self.translation("apply", job=view["job"], preview=view["preview"],
                                 choices={key: dict(review=True, confirm=False)})
        before = draft.read_bytes()
        view = self.translation("direct", locale="en", revision=saved["revision"], key=key, text="Avian")
        apply = dict(job=view["job"], preview=view["preview"], choices={key: dict(review=True, confirm=True)})
        raw = path.read_bytes()
        for bad in (raw.replace(b'"id":', b'"id":"b","id":'), raw + b"\r\n" * 65536):
            path.write_bytes(bad)
            self.assertIn("content/categories.json", self.translation("apply", 409, **apply)["error"])
            self.assertEqual(draft.read_bytes(), before)
        entry["name"] = "Vogelwelt"
        write_categories()
        self.assertIn("Bestand", self.translation("apply", 409, **apply)["error"])
        reopened = self.translation("open", locale="en")
        row = reopened["rows"][key]
        self.assertTrue(row["status"]["stale"])
        self.assertEqual(row["target"], saved["rows"][key]["target"])
        view = self.translation("direct", locale="en", revision=reopened["revision"], key=key, text="Birds")
        self.assertTrue(view["changes"][key]["protected"])
        entry.update(id="other", name="Vögel")
        write_categories()
        self.translation("apply", 409, job=view["job"], preview=view["preview"], choices=apply["choices"])
        reopened = self.translation("open", locale="en")
        self.assertEqual(reopened["retired"], [row["target"]])
        self.assertTrue(reopened["rows"]["category.other.name"]["status"]["missing"])
        self.assertEqual(draft.read_bytes(), before)

    def test_partial_drafts_scoped_to_language_and_session(self):
        from unittest.mock import ANY, patch
        from tools import i18n_model as model
        from tools.puzzle_editor.stock import Stock

        state = self.home/"settings"
        stock = Stock(state)
        stock.save_entries([{"summary": "untouched"}])
        before = {p: p.read_bytes() for root in (self.root, stock.queue) for p in root.rglob("*") if p.is_file()}
        key = "ui.catalog.sheet"
        rows = [model.ui(key, "Nr. {n}", "Blatt", variables=["n"])]
        route = API+"translations/create"
        for args in ({"token": False}, {"origin": "https://example.invalid"}):
            self.assertEqual(self.call(route, {"locale": "ja", "forms": ["other"]}, **args)[0], 403)
        with patch("tools.i18n_sources.extract", return_value=rows) as extract:
            for locale, forms in (("../en", ["other"]), ("de", ["other"]), ("ja", ["one"])):
                self.translation("create", 409, locale=locale, forms=forms)
            self.translation("create", locale="ja", forms=["other"])
            self.translation("create", 409, locale="ja", forms=["one", "other"])
            en = self.translation("create", locale="en", forms=["one", "other"])
            extract.assert_called_with(self.root, read=ANY)
            view = self.translation("direct", locale="en", revision=en["revision"], key=key, text="Sheet {n}")
            choice = {key: dict(review=True, confirm=False)}
            save = dict(job=view["job"], preview=view["preview"], choices=choice)
            with patch("tools.puzzle_editor.stock.os.replace", side_effect=OSError("interrupted")):
                self.translation("apply", 409, **save)
            self.assertEqual(self.translation("open", locale="en"), en)
            saved = self.translation("apply", **save)
            self.translation("group", 409, locale="en", revision=saved["revision"],
                             index=0, glossary=None, filters={})
            pending = self.translation("direct", locale="en", revision=saved["revision"], key=key, text="Page {n}")
            self.service.close()
            self.service = Service(self.root, temporary=self.home, state=state)
            self.service.bind()
            self.translation("apply", 409, job=pending["job"], preview=pending["preview"], choices=choice)
            self.assertTrue(self.translation("open", locale="ja")["rows"][key]["status"]["missing"])
            self.assertTrue(self.translation("open", locale="en")["rows"][key]["status"]["text_ready"])
            rows.clear()
            retired = self.translation("open", locale="en")
            self.assertEqual(retired["retired"][0]["text"], "Sheet {n}")
            self.translation("group", 409, locale="en", revision=retired["revision"], filters={}, index=0, glossary=None)
        self.assertEqual(before, {p: p.read_bytes() for root in (self.root, stock.queue)
                                  for p in root.rglob("*") if p.is_file()})

    def test_group_rejects_bad_reply_old_preview_and_concurrent_edit(self):
        from unittest.mock import patch
        from tools import i18n_model as model

        key = "ui.catalog.sheet"
        rows = [model.ui(key, "Nr. {n}", "Blatt", variables=["n"]), model.title("help", "Hilfe")]
        with patch("tools.i18n_sources.extract", return_value=rows):
            first = self.translation("create", locale="en", forms=["other"])
            select = dict(locale="en", revision=first["revision"])
            group = self.translation("group", **select, filters={}, index=0, glossary=None)
            reply = json.loads(group["prompt"])["reply"]
            reply["entries"][0]["text"] = "Page"
            reply["entries"][1]["text"] = "Help"
            self.translation("reply", 409, job=group["job"], raw=json.dumps(reply))
            self.assertEqual(first, self.translation("open", locale="en"))
            reply["entries"][0]["text"] = "Page {n}"
            ai = self.translation("reply", job=group["job"], raw=json.dumps(reply))
            manual = self.translation("direct", **select, key=key, text="Sheet {n}")
            choice = {key: dict(confirm=False, review=True)}
            current = self.translation("apply", job=manual["job"], preview=manual["preview"], choices=choice)
            self.translation("apply", 409, job=ai["job"], preview=ai["preview"],
                             choices={**choice, "ui.title.help": None})
            view = self.translation("direct", locale="en", revision=current["revision"], key=key, text="Page {n}")
            self.assertTrue(view["changes"][key]["protected"])
            self.assertNotIn("accept", view["changes"][key])
            binding = dict(job=view["job"], preview=view["preview"])
            self.translation("apply", 409, **binding, choices=choice)
            revised = self.translation("revise", **binding, edits={key: "Label {n}"})
            choice[key]["confirm"] = True
            self.translation("apply", 409, **binding, choices=choice)
            rows[0]["text"] = "Blatt {n}"
            self.translation("apply", 409, job=view["job"], preview=revised["preview"], choices=choice)
            stale = self.translation("open", locale="en")["rows"][key]
            self.assertTrue(stale["status"]["stale"])
            self.assertEqual(stale["target"]["text"], "Sheet {n}")

    def test_loopback_auth_origin_host_and_fixed_resources(self):
        self.assertEqual(self.service.http.server_address[0], "127.0.0.1")
        for args in ({"token": False}, {"origin": "https://evil.invalid"}, {"headers": {"Host": "localhost"}},
                     {"headers": {"Sec-Fetch-Site": "cross-site"}}):
            self.assertEqual(self.call(API+"catalog", **args)[0], 403)
        status, _, headers = self.call("/", token=False)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn("default-src 'none'", headers["Content-Security-Policy"])
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        for path in ("/../game/data/registry.json", "/%2e%2e/", "/api/pe/v1/catalog?path=x", "/tools/server.py"):
            self.assertGreaterEqual(self.call(path)[0], 400)
        self.assertEqual(self.call(API+"catalog", method="PUT")[0], 403)

    def test_windows_listener_is_exclusive_before_bind(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from http.server import HTTPServer
        from tools.puzzle_editor import server
        listener = HTTP(("127.0.0.1", 0), Handler, False)
        real_socket = listener.socket
        listener.socket = Mock()
        exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", -5)
        def bind(http):
            self.assertFalse(http.allow_reuse_address)
            http.socket.setsockopt.assert_called_once_with(socket.SOL_SOCKET, exclusive, 1)
        try:
            with patch.object(server, "os", SimpleNamespace(name="nt")), \
                    patch.object(socket, "SO_EXCLUSIVEADDRUSE", exclusive, create=True), \
                    patch.object(HTTPServer, "server_bind", autospec=True, side_effect=bind) as inherited_bind:
                listener.server_bind()
                inherited_bind.assert_called_once_with(listener)
        finally:
            real_socket.close()

    def test_strict_json_body_and_upload_bound_before_mutation(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        for body in (b'{"confirmed":true,"confirmed":false}', b'{"confirmed":NaN}', b'{"confirmed":true,"path":"x"}'):
            self.assertGreaterEqual(self.call(API+"discard", body)[0], 400)
        self.assertEqual(self.call(API+"discard", b"{}", headers={"Content-Length": "999999999"})[0], 413)
        self.assertEqual(self.call(API+"discard", b"{}", headers={"Transfer-Encoding": "chunked"})[0], 400)
        self.assertEqual(self.call(API+"discard", {"confirmed": True}, origin="https://evil.invalid")[0], 403)
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}, before)

    def test_checkout_single_instance_and_reopen_after_drain(self):
        with self.assertRaisesRegex(ValueError, "bereits"):
            Service(self.root, temporary=self.home, state=self.home/"settings")
        work = self.service.work
        self.service.close()
        self.assertFalse(work.exists())
        self.service = Service(self.root, temporary=self.home, state=self.home/"settings"); self.service.bind()
        self.assertEqual(self.call(API+"catalog")[0], 200)

    def test_actual_category_plan_apply_and_stale_stop(self):
        _, raw, _ = self.call(API+"catalog"); listing = json.loads(raw)
        body = {"snapshot": listing["snapshot"], "id": None,
                "metadata": [{"op": "category_create", "name": "Testgruppe"}],
                "text": None, "profile": None, "reveal": None, "background": None}
        status, raw, _ = self.call(API+"plan", body)
        self.assertEqual(status, 202, raw)
        for _ in range(200):
            value = json.loads(self.call(API+"status")[1])["job"]
            if value["state"] != "running": break
            time.sleep(.05)
        self.assertEqual(value["state"], "done", value)
        plan = value["result"]
        self.assertEqual(plan["kind"], "metadata")
        self.assertEqual(self.call(API+"apply", {"plan": plan["plan"], "id": "foreign"})[0], 409)
        status, raw, _ = self.call(API+"apply", {"plan": plan["plan"], "id": None})
        self.assertEqual(status, 202, raw)
        for _ in range(200):
            value = json.loads(self.call(API+"status")[1])["job"]
            if value["state"] != "running": break
            time.sleep(.05)
        self.assertEqual(value["state"], "done", value)
        self.assertEqual(json.loads(self.call(API+"catalog")[1])["categories"][0]["name"], "Testgruppe")
        self.assertEqual(self.call(API+"plan", body)[0], 202)
        self.assertEqual(self.finish()["state"], "error")

    def test_image_ref_rejects_changed_bytes_and_hardlinks(self):
        own = self.service.work/"test.png"; own.write_bytes(b"first")
        key = self.service.asset("test.png", root=self.service.work, expected=__import__("hashlib").sha256(b"first").hexdigest())
        own.write_bytes(b"foreign")
        self.assertGreaterEqual(self.call(API+"image/"+key)[0], 400)
        import os
        os.link(own, self.service.work/"alias.png")
        with self.assertRaises(ValueError): self.service.picture(key)

    def test_recovery_without_pending_journal_validates_and_does_not_write(self):
        from tools.puzzle_editor.worker import run
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(run(self.root, self.service.work, "recover", {})["status"], "noop")
        self.assertEqual({p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.rglob("*") if p.is_file()}, before)

    def test_bundle_inventory_rejects_missing_and_changed_program_files(self):
        from tools.puzzle_editor.bundle import verify
        from tools.puzzle_production.catalog_io import checksum
        package = self.home/"program"; package.mkdir()
        (package/"app.js").write_bytes(b"trusted program")
        write_json(package/"inventory.json", {"commit": "a"*40, "files": [{"file": "app.js", "bytes": 15, "sha256": checksum(b"trusted program")}]})
        self.assertEqual(verify(package), "a"*40)
        (package/"app.js").write_bytes(b"foreign")
        with self.assertRaises(ValueError): verify(package)

    def test_catalog_reads_only_shared_indices(self):
        from unittest.mock import patch
        from tools.puzzle_editor.server import catalog
        from tools.puzzle_production import catalog_io as io, editor_change
        original = io.read
        seen = []
        def read(root, name, *args, **kwargs):
            self.assertIn(name, editor_change.INDEXES)
            seen.append(name)
            return original(root, name, *args, **kwargs)
        with patch.object(io, "read", side_effect=read): catalog(self.root)
        self.assertCountEqual(seen, editor_change.INDEXES)

    def finish(self):
        thread = self.service.thread
        if thread: thread.join(30)
        self.assertTrue(not thread or not thread.is_alive(), "Worker did not drain")
        return self.service.status()["job"]

    def test_invalid_replacement_keeps_validated_import(self):
        from io import BytesIO
        from PIL import Image

        def upload(size):
            stream = BytesIO()
            Image.new("RGBA", (size, size), "blue").save(stream, format="PNG")
            code, _, _ = self.call(API+"upload/reveal/png", stream.getvalue(),
                                   headers={"Content-Type": "image/png"})
            self.assertEqual(code, 202)
            return self.finish()

        first = upload(64)["result"]
        self.assertEqual(upload(1)["state"], "error")
        self.assertEqual(list(self.service.uploads), [first["upload"]])
        self.assertEqual(self.call(API+"image/"+first["asset"])[0], 200)
        second = upload(32)["result"]
        self.assertEqual(list(self.service.uploads), [second["upload"]])
        self.assertEqual(len(list(self.service.work.glob("upload-*.png"))), 1)

    def test_invalid_runtime_rejects_listing_without_writes(self):
        path = self.root/"game/data/registry.json"
        value = json.loads(path.read_bytes()); value["format"] = "invalid-test-format"
        write_json(path, value)
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.rglob("*") if p.is_file()}
        self.assertGreaterEqual(self.call(API+"catalog")[0],400)
        self.assertEqual(before, {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before})

    def test_theme_persists_across_new_port_without_worker_or_content_write(self):
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.rglob("*") if p.is_file()}
        config = self.service.settings.directory/"config.json"
        config.parent.mkdir(parents=True, exist_ok=True)
        write_json(config, {"checkout": str(self.root), "port": 12345, "auth": "env"})
        self.assertEqual(json.loads(self.call(API+"settings")[1]), {"theme": "light", "codex_work_root": DEFAULT_CODEX_WORK_ROOT})
        work_root = r"D:\Mein Codex\Bilder"
        self.assertEqual(self.call(API+"settings", {"codex_work_root": work_root})[0], 200)
        self.assertEqual(json.loads(self.call(API+"settings", {"theme": "dark"})[1]),
                         {"theme": "dark", "codex_work_root": work_root})
        self.assertIsNone(self.service.job)
        self.service.settings.update(port=12346)
        self.service.close()
        self.service = Service(self.root, temporary=self.home, state=self.home/"settings")
        self.service.bind()
        self.assertEqual(json.loads(self.call(API+"settings")[1]), {"theme": "dark", "codex_work_root": work_root})
        self.assertEqual(self.service.settings.read(), {"checkout": str(self.root), "port": 12346, "theme": "dark",
                                                       "auth": "env", "codex_work_root": work_root})
        self.assertEqual(before, {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before})

    def test_work_root_validation_and_serialized_byte_limit(self):
        self.service.settings.update(checkout="x" * 1500)
        config = self.service.settings.directory/"config.json"
        for root in (None, 42, "", "relative", r"C:relative", r"\root", r"\\server", " C:\\x",
                     "C:\\x ", "C:\\x\nz", "C:\\x\x85z", "C:\\" + "x" * 1022, "C:\\" + "界" * 1021):
            before = config.read_bytes()
            self.assertGreaterEqual(self.call(API+"settings", {"theme": "dark", "codex_work_root": root})[0], 400, root)
            self.assertEqual(config.read_bytes(), before)
        for body in ({}, {"checkout": "other"}, {"theme": "invalid", "codex_work_root": r"D:\Images"}):
            before = config.read_bytes()
            self.assertGreaterEqual(self.call(API+"settings", body)[0], 400)
            self.assertEqual(config.read_bytes(), before)
        for root in (r"\\server\share\Codex Bilder", "C:\\" + "x" * 1021):
            self.assertEqual(self.call(API+"settings", {"theme": "dark", "codex_work_root": root})[0], 200)
            self.assertEqual(self.service.settings.read()["codex_work_root"], root)
        self.assertIsNone(self.service.job)
        self.assertIsNone(self.service.worker)

    def test_image_prompt_reads_saved_root_and_preserves_local_warning(self):
        from datetime import datetime, timezone
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.test_pe_prompts import SHOWN
        root = r"\\server\share\Bilder"
        self.service.settings.update(codex_work_root=root)
        self.service.details["pz-1"] = {"snapshot": "shown"}
        commit = "a" * 40
        self.service.stock = SimpleNamespace(state=lambda: {"base": commit}, entries=lambda: [{"id": "pz-1"}])
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        body = {"id": "pz-1", "snapshot": "shown", "target": "reveal", "wish": "Mehr Kontrast", "puzzle": SHOWN}
        with patch("tools.puzzle_editor.prompts.datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 8, 21, 0, 5, tzinfo=timezone.utc)
            status, raw, _ = self.call(API+"prompt", body)
        self.assertEqual(status, 200, raw)
        result = json.loads(raw)
        self.assertTrue(result["local"])
        self.assertEqual(result["commit"], commit)
        self.assertIn(root + r"\pe\pz-1\pz-1_reveal_20261208T210005Z.png", result["text"])
        self.assertGreaterEqual(self.call(API+"prompt", {**body, "codex_work_root": r"D:\other"})[0], 400)
        self.assertIsNone(self.service.job)
        self.assertIsNone(self.service.worker)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_worker_failure_exposes_phase_and_actual_v7_without_private_path(self):
        listing = json.loads(self.call(API+"catalog")[1])
        body = {"snapshot": listing["snapshot"], "id": None,
                "metadata": [{"op": "category_delete", "id": "missing"}],
                "text": None, "profile": None, "reveal": None, "background": None}
        self.assertEqual(self.call(API+"plan", body)[0], 202)
        job = self.finish()
        self.assertEqual(job["state"], "error", job)
        self.assertIn("Phase:", job["error"])
        self.assertIn("picross-runtime-registry-v9", job["error"])
        self.assertIn("kein Journal/Staging", job["error"])
        self.assertNotIn(str(self.home), job["error"])
        self.assertFalse(self.service.status()["recovery_required"])
        self.assertIsNone(job["result"])

    def test_native_status_error_keeps_the_shutdown_tick(self):
        from unittest.mock import Mock
        from tools.puzzle_editor.desktop import Window
        window = Window.__new__(Window)
        window.closing = False
        window.stop_failed = False
        window.service = Mock(stopping=False)
        window.service.status.side_effect = ValueError("concurrent source error")
        window.window = Mock(); window.status = Mock()
        window.poll()
        window.window.after.assert_called_once_with(250, window.poll)
        self.assertIn("concurrent source error", window.status.set.call_args.args[0])
        window.closing, window.drained, window.stop_error = True, True, None
        window.poll()
        window.window.destroy.assert_called_once()


class PrivateDraftTests(unittest.TestCase):
    """PE-I18N-B: versioned private intent through the real loopback service (synthetic data)."""
    call = EditorHTTPTests.call
    translation = EditorHTTPTests.translation

    def setUp(self):
        from unittest.mock import patch
        from tools import i18n_model as model
        self.temp = tempfile.TemporaryDirectory(prefix="pe-i18n-b-")
        self.home = Path(self.temp.name)
        self.root = fixture(self.home/"checkout")
        self.model = model
        self.category = model.category("tiere", "Tiere")
        self.name, self.info = model.puzzle("pz-wal", "Wolkenwal")
        self.sources = [self.category, self.name, self.info]
        extract = patch("tools.i18n_sources.extract", side_effect=lambda *a, **k: list(self.sources))
        extract.start()
        self.addCleanup(extract.stop)
        self.drafts = self.home/"settings/catalog-translations"
        self.start()

    def start(self):
        self.service = Service(self.root, temporary=self.home, state=self.home/"settings")
        self.service.bind()

    def tearDown(self):
        self.service.close(); self.temp.cleanup()

    def row(self, source, text, locale="en", reviewed=True):
        return self.model.translation(source, text, "manual", reviewed=reviewed, locale=locale, forms=["one", "other"])

    def publish(self, locale, rows):
        path = self.root/f"content/i18n/{locale}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.model.encode(rows, locale=locale, forms=["one", "other"]))

    def draft(self, locale="en"):
        return (self.drafts/f"draft-{locale}.json").read_bytes()

    def direct(self, locale, key, text, review=True):
        opened = self.translation("open", locale=locale)
        view = self.translation("direct", locale=locale, revision=opened["revision"], key=key, text=text)
        choice = dict(confirm=view["changes"][key]["protected"], review=review)
        return self.translation("apply", job=view["job"], preview=view["preview"], choices={key: choice})

    def stock(self, locale="en"):
        return self.service.translations.open(self.drafts, locale)

    def test_category_rename_keeps_only_own_motif_name_across_restart_and_languages(self):
        from tools.puzzle_editor import language_management as management, language_release as release
        from tools import i18n_preview
        cat, name = self.category["key"], self.name["key"]
        moon = self.model.puzzle("pz-mond", "Mond")[0]
        self.sources.append(moon)
        animals, sky, luna = self.row(self.category, "Animals"), self.row(self.name, "Sky whale"), self.row(moon, "Moon")
        self.publish("en", [animals, sky, luna])
        opened = self.translation("open", locale="en")
        self.assertFalse(opened["private"] or opened["reconcile"] or self.drafts.exists())
        saved = self.direct("en", name, "Cloud whale")
        entry = saved["reconcile"][name]
        self.assertEqual((entry["status"], entry["baseline"], entry["review"], entry["eligible"]), ("local", sky, True, True))
        self.assertEqual(set(saved["reconcile"]), {name})
        stored = json.loads(self.draft())
        self.assertEqual((stored["format"], set(stored["edits"])), ("picross-pe-translation-draft-v2", {name}))
        before = self.draft()
        # Preview and rejection write nothing; neither does reopening.
        opened = self.translation("open", locale="en")
        view = self.translation("direct", locale="en", revision=opened["revision"], key=cat, text="Creatures")
        self.translation("apply", job=view["job"], preview=view["preview"], choices={cat: None})
        self.assertEqual(self.draft(), before)
        # Public category A → B. Refresh and restart: B plus the own name, nothing else.
        beasts = self.row(self.category, "Beasts")
        self.publish("en", [beasts, sky, luna])
        self.service.close(); self.start()
        for _ in range(2):
            fresh = self.translation("open", locale="en")
            self.assertEqual(fresh["rows"][cat]["target"], beasts)
            self.assertEqual(fresh["rows"][name]["target"]["text"], "Cloud whale")
            self.assertEqual(set(fresh["reconcile"]), {name})
            self.assertFalse(fresh["settle"])
        self.assertEqual(self.draft(), before)
        stock = self.stock()
        result, _ = management.candidate(self.root, stock, management.selection(stock, [name]))
        self.assertEqual(set(result["changes"]), {name})
        for keys, reason in (([], "auswählen"), ([name, name], "auswählen"), ([name, cat], "Keine eigene Änderung · " + cat)):
            with self.assertRaisesRegex(ValueError, reason):
                management.selection(stock, keys)
        (self.root/release.NAMES).parent.mkdir(parents=True, exist_ok=True)
        (self.root/release.NAMES).write_bytes(i18n_preview._project(self.sources, [beasts, sky, luna], "en",
                                                                    ["one", "other"], "names", root=self.root)[0])
        self.assertEqual(set(release.candidate(self.root, stock, [name])[0]["changes"]), {name})
        with self.assertRaisesRegex(ValueError, "Keine eigene"):
            release.candidate(self.root, stock, [moon["key"]])
        # Same key in a second language stays isolated, including via an AI group.
        self.publish("es-ES", [self.row(self.category, "Animales", "es-ES")])
        opened = self.translation("open", locale="es-ES")
        group = self.translation("group", locale="es-ES", revision=opened["revision"],
                                 filters=dict(key=cat, include_reviewed=True), index=0, glossary=None)
        reply = json.loads(group["prompt"])["reply"]
        reply["entries"][0]["text"] = "Bestias"
        view = self.translation("reply", job=group["job"], raw=json.dumps(reply))
        spanish = self.translation("apply", job=view["job"], preview=view["preview"],
                                   choices={cat: dict(confirm=view["changes"][cat]["protected"], review=False)})
        self.assertEqual(set(spanish["reconcile"]), {cat})
        self.assertFalse(spanish["reconcile"][cat]["review"] or spanish["reconcile"][cat]["eligible"])
        self.assertEqual(self.draft(), before)
        self.assertEqual(set(self.translation("open", locale="en")["reconcile"]), {name})
        # Public reaches the own value: satisfied. The refresh hook removes it, a later public edit wins.
        self.publish("en", [beasts, self.row(self.name, "Cloud whale"), luna])
        self.assertTrue(self.translation("open", locale="en")["settle"])
        spanish_bytes = self.draft("es-ES")
        report = self.service.translations.settle_all()
        self.assertEqual({k: v["status"] for k, v in report.items()}, {"en": "settled", "es-ES": "unchanged"})
        self.assertEqual((report["en"]["cleared"], report["en"]["local"], report["es-ES"]["local"]), (1, 0, 1))
        self.assertEqual(json.loads(self.draft())["edits"], {})
        self.assertEqual(self.draft("es-ES"), spanish_bytes)
        self.assertEqual(self.service.translations.settle_all()["en"]["status"], "unchanged")
        later = self.row(self.name, "Whale of clouds")
        self.publish("en", [beasts, later, luna])
        final = self.translation("open", locale="en")
        self.assertEqual((final["rows"][name]["target"], final["reconcile"]), (later, {}))

    def test_legacy_draft_conversion_decisions_and_stale_binding(self):
        from unittest.mock import patch
        from tools.puzzle_editor import language_management as management, translations
        cat, name = self.category["key"], self.name["key"]
        animals, sky = self.row(self.category, "Animals"), self.row(self.name, "Sky whale")
        self.publish("en", [animals, sky])
        retired = self.row(self.model.puzzle("pz-alt", "Alt")[0], "Old")
        cloud = self.row(self.name, "Cloud whale")
        self.drafts.mkdir(parents=True)
        legacy = self.drafts/"draft-en.json"
        write_json(legacy, dict(format="picross-pe-catalog-titles-v1", forms=["one", "other"],
                                target=json.loads(self.model.encode([animals, cloud, retired], locale="en",
                                                                    forms=["one", "other"]))))
        original = legacy.read_bytes()
        opened = self.translation("open", locale="en")
        self.assertTrue(opened["legacy"] and opened["settle"])
        self.assertEqual({k: v["status"] for k, v in opened["reconcile"].items()},
                         {name: "unresolved", retired["key"]: "unresolved"})
        self.assertEqual(opened["reconcile"][name]["baseline"], "unknown")
        self.assertFalse(opened["reconcile"][retired["key"]]["source"])
        self.assertEqual(opened["rows"][name]["target"], cloud)
        self.assertEqual(legacy.read_bytes(), original)
        for key, reason in ((name, "Herkunft ungeklärt"), (retired["key"], "Herkunft ungeklärt"), (cat, "Keine eigene")):
            with self.assertRaisesRegex(ValueError, reason):
                management.selection(self.stock(), [key])
        self.translation("decide", 409, locale="en", revision="0"*64, key=name, choice="local")
        self.translation("decide", 409, locale="en", revision=opened["revision"], key=cat, choice="local")
        self.assertEqual(legacy.read_bytes(), original)
        real = translations.write_atomic

        def interrupted(directory, file, raw):
            if file == "draft-en.json":
                raise OSError("lost write")
            return real(directory, file, raw)

        with patch("tools.puzzle_editor.translations.write_atomic", side_effect=interrupted):
            self.translation("decide", 409, locale="en", revision=opened["revision"], key=name, choice="local")
        backup = self.drafts/"v1-backup-en.json"
        self.assertEqual((legacy.read_bytes(), backup.read_bytes()), (original, original))
        opened = self.translation("open", locale="en")
        decided = self.translation("decide", locale="en", revision=opened["revision"], key=name, choice="local")
        self.assertFalse(backup.exists() or decided["legacy"])
        entry = decided["reconcile"][name]
        self.assertEqual((entry["status"], entry["baseline"], entry["exact"], entry["eligible"]), ("local", sky, True, True))
        self.translation("decide", 409, locale="en", revision=opened["revision"], key=retired["key"], choice="public")
        final = self.translation("decide", locale="en", revision=decided["revision"], key=retired["key"], choice="public")
        self.assertEqual(set(final["reconcile"]), {name})
        self.assertEqual(final["retired"], [])
        stock = self.stock()
        self.assertEqual(set(management.candidate(self.root, stock, management.selection(stock, [name]))[0]["changes"]), {name})

    def test_invalid_private_envelopes_fail_closed_without_writes(self):
        from unittest.mock import patch
        self.publish("en", [self.row(self.category, "Animals")])
        self.direct("en", self.category["key"], "Creatures")
        good = self.draft()
        doc = json.loads(good)
        for bad in (dict(doc, extra=1), dict(doc, locale="es-ES"), dict(doc, format="picross-pe-translation-draft-v3"),
                    dict(doc, edits={"category.other.name": doc["edits"][self.category["key"]]}),
                    dict(doc, edits={self.category["key"]: dict(doc["edits"][self.category["key"]], review="yes")})):
            write_json(self.drafts/"draft-en.json", bad)
            raw = self.draft()
            self.translation("open", 409, locale="en")
            self.assertEqual(self.draft(), raw)
        (self.drafts/"draft-en.json").write_bytes(good)
        with patch("tools.puzzle_editor.translations.LIMIT", len(good) - 1):
            self.translation("open", 409, locale="en")
        self.assertEqual(self.translation("open", locale="en")["reconcile"][self.category["key"]]["status"], "local")


class TranslationReconciliationTests(unittest.TestCase):
    def setUp(self):
        from tools import i18n_model as model
        from tools.puzzle_editor import translation_reconciliation as reconciliation

        self.model = model
        self.r = reconciliation
        self.policy = dict(locale="en", forms=["one", "other"])
        self.category = model.category("demo", "Beispiel")
        self.name, self.info = model.puzzle("pz-demo", "Motiv", "Ein Absatz.")
        self.sources = [self.category, self.name, self.info]
        self.key = self.category["key"]

    def row(self, source, text, **kwargs):
        return self.model.translation(source, text, kwargs.pop("origin", "manual"),
                                      reviewed=kwargs.pop("reviewed", True), **self.policy, **kwargs)

    def reconcile(self, public, edits, sources=None):
        return self.r.reconcile(self.sources if sources is None else sources,
                                public, edits, **self.policy)

    def edit(self, local, baseline, **kwargs):
        return self.r.LocalEdit(self.policy["locale"], local, baseline, **kwargs)

    def remaining(self, results):
        return {key: result.remaining for key, result in results.items() if result.remaining is not None}

    def test_category_refresh_keeps_only_saved_motif_edit(self):
        old = self.row(self.category, "Example A")
        fresh = self.row(self.category, "Example B")
        original_name = self.row(self.name, "Old motif")
        local_name = self.row(self.name, "My motif")
        edits = {self.name["key"]: self.edit(local_name, original_name)}
        before = self.reconcile([old, original_name], edits)
        self.assertEqual((before[self.key].status, before[self.key].effective), ("public", old))
        self.assertEqual(before[self.name["key"]].effective, local_name)
        results = self.reconcile([fresh, original_name], self.remaining(before))
        self.assertEqual(results[self.key].effective, fresh)
        self.assertEqual(results[self.key].status, "public")
        self.assertEqual(results[self.name["key"]].effective, local_name)
        self.assertEqual(results[self.info["key"]].effective, None)
        self.assertEqual({key for key, result in results.items() if result.eligible}, {self.name["key"]})
        self.assertEqual(self.reconcile([fresh, original_name], self.remaining(results)), results)
        # Another edit keeps the first public baseline, even after refresh.
        newer = self.row(self.name, "My revised motif")
        remaining = self.remaining(results)
        remaining[self.name["key"]] = self.edit(newer, remaining[self.name["key"]].baseline)
        second = self.reconcile([fresh, original_name], remaining)
        self.assertEqual(second[self.name["key"]].remaining.baseline, original_name)
        self.assertEqual(second[self.name["key"]].effective, newer)

    def test_known_baseline_matrix_and_repeated_refresh(self):
        a, b, c = [self.row(self.category, value) for value in ("A", "B", "C")]
        for label, base, local, public, status, expected in (
            ("reverted", a, a, b, "public", b),
            ("reverted and removed", a, a, None, "public", None),
            ("local only", a, b, a, "local", b),
            ("same result", a, b, b, "public", b),
            ("both differ", a, b, c, "conflict", b),
            ("edit versus removal", a, b, None, "conflict", b),
            ("local addition", None, b, None, "local", b),
            ("same addition", None, b, b, "public", b),
            ("concurrent additions", None, b, c, "conflict", b),
        ):
            with self.subTest(case=label):
                public_rows = [] if public is None else [public]
                edit = self.edit(local, base)
                result = self.reconcile(public_rows, {self.key: edit})[self.key]
                self.assertEqual((result.status, result.effective, result.public), (status, expected, public))
                self.assertEqual(result.original, edit)
                self.assertEqual(result.remaining, None if status == "public" else edit)
                self.assertEqual(result.eligible, status == "local")
                again = self.reconcile(public_rows, self.remaining({self.key: result}))[self.key]
                self.assertEqual((again.status, again.effective, again.remaining),
                                 (result.status, result.effective, result.remaining))

        settled = self.reconcile([b], {self.key: self.edit(b, a)})
        third = self.reconcile([c], self.remaining(settled))
        self.assertEqual((third[self.key].status, third[self.key].effective), ("public", c))
        next_edit = self.edit(a, third[self.key].public)
        self.assertEqual(self.reconcile([c], {self.key: next_edit})[self.key].remaining.baseline, c)

    def test_newer_local_edit_survives_publication_of_previous_value(self):
        a, b, c = [self.row(self.category, text) for text in ("A", "B", "C")]
        before = self.reconcile([a], {self.key: self.edit(b, a)})[self.key]
        self.assertEqual(before.status, "local")
        newer = self.edit(c, before.remaining.baseline)
        result = self.reconcile([b], {self.key: newer})[self.key]
        self.assertEqual((result.status, result.effective, result.remaining), ("conflict", c, newer))
        # A caller with proof of integration can bind the remaining newer edit to that row.
        confirmed = self.edit(c, b)
        result = self.reconcile([b], {self.key: confirmed})[self.key]
        self.assertEqual((result.status, result.effective, result.remaining), ("local", c, confirmed))
        self.assertTrue(result.eligible)
        self.assertEqual(self.remaining(self.reconcile([c], {self.key: confirmed})), {})

    def test_untouched_add_remove_and_return(self):
        row = self.row(self.category, "Category")
        self.assertIsNone(self.reconcile([], {})[self.key].effective)
        self.assertEqual(self.reconcile([row], {})[self.key].effective, row)
        self.assertIsNone(self.reconcile([], {})[self.key].effective)
        self.assertNotIn(self.key, self.reconcile([], {}, sources=[self.name]))
        self.assertEqual(self.reconcile([row], {}, sources=[])[self.key].effective, row)
        self.assertEqual(self.reconcile([row], {})[self.key].effective, row)

    def test_unknown_draft_and_keywise_decisions(self):
        a, b, c = [self.row(self.category, value) for value in ("A", "B", "C")]
        note = self.row(self.info, "One paragraph.", origin="ai")
        name = self.row(self.name, "Motif")
        legacy = self.r.legacy_edits([a, note], **self.policy)
        results = self.reconcile([b, name], legacy)
        self.assertEqual(results[self.name["key"]].effective, name)
        for key, local in ((self.key, a), (self.info["key"], note)):
            result = results[key]
            self.assertEqual(result.status, "unresolved")
            self.assertEqual(result.effective, local)
            self.assertEqual(result.original.baseline, self.r.UNKNOWN)
            self.assertFalse(result.eligible)
        self.assertEqual(self.reconcile([b, name], self.remaining(results)), results)
        self.assertIsNone(self.r.resolve(results[self.key], "public"))
        selected = self.r.resolve(results[self.info["key"]], "local")
        self.assertIsNone(selected.baseline)
        classified = self.reconcile([b, name], {self.info["key"]: selected})
        self.assertTrue(classified[self.info["key"]].eligible)
        self.assertEqual(classified[self.key].effective, b)
        revised = self.r.resolve(results[self.key], "local", revised=c)
        self.assertEqual(revised.baseline, b)
        chosen = self.reconcile([b, name], {self.key: revised, self.info["key"]: selected})
        self.assertEqual(chosen[self.key].effective, c)
        self.assertTrue(chosen[self.key].eligible)
        conflict = self.reconcile([a], self.remaining(chosen))[self.key]
        self.assertEqual(conflict.status, "conflict")
        self.assertEqual(self.r.resolve(conflict, "local").baseline, a)
        same = self.reconcile([a, note], legacy)
        self.assertEqual(self.remaining(same), {})

    def test_invalid_key_binding_and_no_implicit_delete(self):
        a = self.row(self.category, "A")
        wrong = self.row(self.name, "Motif")
        for edits in ({self.key: self.edit(wrong, a)},
                      {self.key: self.edit(a, wrong)},
                      {self.key: self.edit(None, a)}):
            with self.assertRaises(ValueError):
                self.reconcile([a], edits)
        result = self.reconcile([a], {})[self.key]
        self.assertEqual(result.effective, a)
        with self.assertRaises(ValueError):
            self.r.resolve(result, "local")

    def test_retired_missing_source_and_unchecked_work_survives(self):
        name = self.row(self.name, "Motif")
        changed = self.row(self.name, "Changed")
        info = self.row(self.info, "Note", reviewed=False)
        edits = {self.name["key"]: self.edit(changed, name),
                 self.info["key"]: self.edit(info, None)}
        missing_info = self.model.puzzle("pz-demo", "Motiv")[1]
        retired = self.reconcile([name], edits, sources=[missing_info])
        self.assertIsNone(retired[self.name["key"]].source_status)
        self.assertTrue(retired[self.info["key"]].source_status["missing_source"])
        self.assertEqual(self.remaining(retired), edits)
        self.assertFalse(any(result.eligible for result in retired.values()))
        renamed = dict(self.name, text="Neuer Name")
        stale = self.reconcile([name], edits, sources=[renamed, self.info])
        self.assertTrue(stale[self.name["key"]].source_status["stale"])
        self.assertTrue(stale[self.info["key"]].source_status["unchecked"])
        self.assertFalse(any(result.eligible for result in stale.values()))
        returned = self.reconcile([name], self.remaining(stale))
        self.assertTrue(returned[self.name["key"]].eligible)
        self.assertFalse(returned[self.info["key"]].eligible)
        self.assertEqual(returned[self.info["key"]].effective, info)


if __name__ == "__main__": unittest.main()
