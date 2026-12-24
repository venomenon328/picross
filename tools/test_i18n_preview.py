"""Partial PE drafts and current synthetic catalog sources."""
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import i18n_preview as preview, i18n_model as model, i18n_audit, i18n_web
else:
    import i18n_preview as preview
    import i18n_model as model
    import i18n_audit
    import i18n_web


EN = dict(locale="en", forms=["one", "other"])


def draft(rows):
    return json.dumps(dict(format="picross-pe-catalog-titles-v1", forms=["other", "one"],
                           target=json.loads(model.encode(rows, **EN)))).encode()


def bundle(scope, overrides, locale="en"):
    return model._bytes(dict(format=f"picross-{scope}-preview/v1", locale=locale, overrides=overrides)) + b"\n"


class SmallCheckout(unittest.TestCase):
    """Binding rules on a tiny synthetic checkout. Delivered languages and texts are stock and stay unread."""

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(preview, "ROOT", self.root))

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path

    def rows(self, *pairs):
        return [model.translation(source, text, "manual", reviewed=True, **EN) for source, text in pairs]

    def test_every_scope_has_an_editor_area(self):
        editor = (Path(preview.__file__).resolve().parent / "puzzle_editor/ui/index.html").read_text(encoding="utf-8")
        for area, _, _, _ in preview.SCOPES.values():
            self.assertIn(f'value="{area[:-1]}"', editor)

    def test_diagnostics_name_every_kind_of_difference(self):
        title, guide = model.ui("ui.options.web.title", "Titel", "Shell"), model.ui("ui.options.web.guide", "Hilfe", "Shell")
        self.put("content/i18n/en.json", model.encode(self.rows((title, "Title"), (guide, "Guide")), **EN))
        for scope in preview.SCOPES:
            words = {"web.title": "Title", "web.guide": "Guide"} if scope == "settings" else {}
            self.put(f"game/data/i18n-{scope}-en.json", bundle(scope, words))
        with patch.object(preview.sources, "extract", return_value=[title, guide]):
            self.assertTrue(i18n_audit.audit(**EN)["complete"])
        self.put("game/data/i18n-foreign-en.json", b"{}")
        current = [dict(title, text="Titel!"), model.ui("ui.new.message", "Neu", "New area")]
        with patch.object(preview.sources, "extract", return_value=current):
            result = i18n_audit.audit(**EN)
        self.assertEqual((result["unmapped"], result["missing"]), (["ui.new.message"], ["ui.new.message"]))
        self.assertEqual((result["stale"], result["retired"]), (["ui.options.web.title"], ["ui.options.web.guide"]))
        self.assertEqual((result["different"], result["unexpected"]),
                         (["i18n-settings-en.json"], ["i18n-foreign-en.json"]))
        self.assertFalse(result["complete"])

    def test_shell_before_attachment(self):
        script = 'const RELEASED: Array[String] = '
        for ids, expected in [(["de"], "de"), (["en"], "de"), (["de", "xx-XX"], "de"), (["de", "en-GB"], "en-GB")]:
            self.assertEqual(i18n_web.start_language(script + json.dumps(ids)), expected)
        self.put("game/model/language_preference.gd", script + '["de", "en-GB"]\n')
        messages = {"de": {"guide": "Hilfe"}, "en-GB": {"guide": '</ScRiPt><script>&"\\\n\u2028@@LANG@@'}}
        with patch.object(i18n_web, "messages", return_value=messages):
            html = i18n_web.embed('<html lang="@@LANG@@"><script>const messages = @@MESSAGES@@;\n</script>', self.root)
            for shell in ("@@LANG@@", "@@MESSAGES@@", "@@LANG@@@@LANG@@@@MESSAGES@@"):
                with self.assertRaisesRegex(ValueError, "shell translation marker"):
                    i18n_web.embed(shell, self.root)
        self.assertIn('<html lang="en-GB">', html)
        data = html.split("const messages = ", 1)[1].split(";\n", 1)[0]
        self.assertNotIn("<", data)
        self.assertEqual(json.loads(data), messages)

    def test_shell_messages_require_the_reviewed_projection(self):
        words = {"web.title": "Titel", "web.guide": "Hilfe"}
        title, guide = (model.ui("ui.options." + key, text, "Shell") for key, text in words.items())
        self.put(preview.sources.SETTINGS, "")
        self.enterContext(patch.object(preview, "INSTALLED", ("en",)))
        self.enterContext(patch.object(preview.sources, "_dictionary", return_value=words))
        self.enterContext(patch.object(preview.sources, "_ui", return_value=[title, guide]))
        rows = self.rows((title, "Title"), (dict(guide, text="Alt"), "Guide"))
        self.put("content/i18n/en.json", model.encode(rows, **EN))
        self.put("game/data/i18n-settings-en.json", bundle("settings", {"web.title": "Title"}))
        # The stale guide is left out, not mixed in.
        self.assertEqual(i18n_web.messages(self.root),
                         {"de": {"title": "Titel", "guide": "Hilfe"}, "en-GB": {"title": "Title"}})
        self.put("game/data/i18n-settings-en.json", bundle("settings", {"web.title": "Other"}))
        with self.assertRaisesRegex(ValueError, "Regenerate the reviewed settings projection"):
            i18n_web.messages(self.root)

    def test_play_omits_stale_message_as_one_unit(self):
        forms = dict(one="{count} Fehler", other="{count} Fehler")
        marked = dict(model.ui("ui.play.check.marked", "x", "Result"), text=forms, plural="count", variables=["count"])
        clean = model.ui("ui.play.check.clean", "Keine Fehler", "Result")
        target = self.rows((marked, dict(one="{count} mistake", other="{count} mistakes")), (clean, "No mistakes"))
        data, _ = preview._project([marked, clean], target, scope="play", **EN)
        self.assertEqual(json.loads(data)["overrides"]["check.marked"]["one"], "{count} mistake")
        stale = dict(marked, text=dict(forms, other="{count} Fehler!"))
        data, report = preview._project([stale, clean], target, scope="play", **EN)
        self.assertEqual(report["omitted"][stale["key"]], ["stale"])
        self.assertEqual(json.loads(data)["overrides"], {"check.clean": "No mistakes"})

    def test_title_digest_cannot_substitute_for_bound_file(self):
        src = preview.sources
        folder = Path(src.MANIFEST).parent
        german = dict(help="Hilfe", catalog="Katalog", settings="Optionen")
        english = dict(help="Help", catalog="Catalogue", settings="Settings")
        manifests, files = {}, {}
        for locale, words, suffix in (("de", german, ""), ("en", english, "-en")):
            assets = []
            for role, text in words.items():
                name = f"{role}{suffix}.png"
                raw = files[name] = b"\x89PNG synthetic " + name.encode()
                self.put(folder / name, raw)
                assets.append(dict(role=role, file=name, title=text, sha256=sha256(raw).hexdigest(), bytes=len(raw)))
            name = (folder / f"manifest{suffix}.json").as_posix()
            raw = json.dumps(dict(format="picross-view-title-art-v1", locale=locale, assets=assets)).encode()
            self.put(name, raw)
            manifests[locale] = (name, sha256(raw).hexdigest())
        self.enterContext(patch.object(src, "TITLE_MANIFESTS", manifests))
        current = [model.title(role, text) for role, text in german.items()]
        rows = [model.translation(row, english[row["role"]], "manual", reviewed=True, illustrated=True, **EN)
                for row in current]
        key = "ui.title.help"
        help_row = next(row for row in rows if row["key"] == key)
        bound = json.loads((self.root / manifests["en"][0]).read_bytes())["assets"]

        def audit(expected, text="Help", ready=False):
            data, report = preview._project(current, rows, "en", EN["forms"], "titles")
            row = report["titles"][key]
            self.assertEqual((row["artwork"]["file"], row["ready"]), (expected, ready))
            digest = bound[0]["sha256"] if ready else None
            self.assertEqual(json.loads(data)["overrides"]["help"], dict(text=text, sha256=digest))
            self.assertTrue(report["titles"]["ui.title.catalog"]["ready"] or expected.startswith("manifest"))

        audit("verified", ready=True)
        path = self.root / folder / "help-en.png"
        path.unlink()
        audit("missing")
        for raw in (b"", files["help-en.png"][:-1], files["help.png"], files["catalog-en.png"]):
            path.write_bytes(raw)
            audit("invalid")
        path.write_bytes(files["help-en.png"])
        manifest = self.root / manifests["en"][0]
        raw = manifest.read_bytes()
        for before, after in ((b'"en"', b'"de"'), (b'"help"', b'"catalog"'), (b"help-en.png", b"../other.png")):
            manifest.write_bytes(raw.replace(before, after))
            audit("manifest_invalid")
        manifest.write_bytes(raw)
        image = help_row["image"]
        help_row["image"] = "0" * 64
        audit("verified")
        help_row["image"] = image
        help_row.update(model.translation(next(row for row in current if row["key"] == key), "Guide", "manual",
                                          reviewed=True, illustrated=True, **EN))
        audit("verified", "Guide")


class Preview(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.folder = Path(tmp.name)
        self.addCleanup(lambda: self.assertFalse(self.folder.exists()))
        self.addCleanup(tmp.cleanup)
        self.root = self.folder / "checkout"
        self.root.mkdir()
        self.enterContext(patch.object(preview, "ROOT", self.root))
        self.copy = self.folder / "copy.json"
        self.out = self.folder / "preview.json"
        self.sheet = model.ui("ui.catalog.sheet", "Blatt {number}", "Sheet", variables=["number"])
        self.current = [self.sheet, model.ui("ui.catalog.status.new", "Neu", "Shared"),
                        model.ui("ui.catalog.action.play", "Start", "Button"),
                        model.ui("ui.catalog.filter.open", "Offen", "Filter"),
                        model.ui("ui.catalog.filter.all", "Alle", "Filter"),
                        *[model.title(role, role) for role in ("help", "catalog", "settings")]]
        self.extract = self.enterContext(patch.object(preview.sources, "extract", return_value=self.current))

    def test_literal_names_do_not_share_review_or_leak_info(self):
        first, info = model.puzzle("pz-a", "Kō {x}", "Secret")
        second, _ = model.puzzle("pz-b", first["text"])
        self.current.extend([first, second, info])
        literal = "Ā {x}" + "a" * 123
        for bad in (literal + "x", "a\tb", "a\nb", "a\u2028b", "a\x85b", {"one": "x"}):
            with self.assertRaisesRegex(ValueError, "puzzle.pz-a.name"):
                model.translation(first, bad, "manual", **EN)
        rows = [model.translation(source, text, "manual", reviewed=True, **EN)
                for source, text in [(first, literal), (second, "Other"), (info, "Secret")]]
        self.copy.write_bytes(draft(rows))
        second["text"] = "New"
        report = preview.export(self.copy, self.out, scope="names", **EN)
        self.assertEqual(report["omitted"][second["key"]], ["stale"])
        self.assertEqual(report["omitted"][info["key"]], ["outside_scope"])
        self.assertEqual(json.loads(self.out.read_bytes())["overrides"], {
            "pz-a": dict(text=literal, source=sha256("puzzle.pz-a.name\nKō {x}".encode()).hexdigest())})

    def test_v2_copy_exports_only_resolved_effective_rows(self):
        new, play, opened = self.current[1:4]
        rows = {source["key"]: model.translation(source, text, "manual", reviewed=True, **EN)
                for source, text in [(new, "New"), (play, "Play")]}
        public = self.root / "content/i18n/en.json"
        public.parent.mkdir(parents=True)
        public.write_bytes(model.encode(list(rows.values()), **EN))

        def local(source, text):
            return model.translation(source, text, "manual", reviewed=True, **EN)

        edits = {new["key"]: dict(local=local(new, "Fresh"), baseline=rows[new["key"]], review=False, exact=False),
                 play["key"]: dict(local=local(play, "Go"), baseline="unknown", review=False, exact=False),
                 opened["key"]: dict(local=local(opened, "Open"), baseline=None, review=False, exact=False)}
        self.copy.write_bytes(json.dumps(dict(format="picross-pe-translation-draft-v2", locale="en",
                                              forms=["one", "other"], edits=edits)).encode())
        preview.export(self.copy, self.out, **EN)
        overrides = json.loads(self.out.read_bytes())["overrides"]
        # Own resolved changes and public rows; the unresolved key keeps the public wording.
        self.assertEqual((overrides["status.new"], overrides["action.play"], overrides["filter.open"]),
                         ("Fresh", "Play", "Open"))
        self.out.unlink()
        edits[play["key"]]["baseline"] = "maybe"
        self.copy.write_bytes(json.dumps(dict(format="picross-pe-translation-draft-v2", locale="en",
                                              forms=["one", "other"], edits=edits)).encode())
        with self.assertRaisesRegex(ValueError, "baseline"):
            preview.export(self.copy, self.out, **EN)
        self.assertFalse(self.out.exists())

    def test_projection(self):
        rows = [model.translation(source, text, "manual", reviewed=True, **EN)
                for source, text in zip(self.current, ["頁 {number} 🦉", "New", "Play", "Open",
                                                       "All", "Help"])]
        self.current[2]["text"] = "Spielen"
        rows[3]["text"] = "Edited"
        del rows[4]
        for key in ("ui.catalog.gone", "ui.other.sheet"):
            rows.append(model.translation(model.ui(key, "Alt", "Old"), "Old", "ai", reviewed=True, **EN))
        raw = draft(rows)
        self.copy.write_bytes(raw)
        report = preview.export(self.copy, self.out, **EN)
        self.extract.assert_called_once_with(self.root)
        self.assertEqual(self.copy.read_bytes(), raw)
        self.assertEqual(report["counts"], dict(included=2, omitted=3))
        self.assertEqual(report["omitted"], {"ui.catalog.action.play": ["stale"],
                                             "ui.catalog.filter.open": ["unchecked"],
                                             "ui.catalog.filter.all": ["missing"]})
        self.assertEqual(report["retired"], ["ui.catalog.gone", "ui.other.sheet"])
        title = report["titles"]["ui.title.help"]
        self.assertEqual((title["text_ready"], title["reasons"], title["image_binding"]), (True, [], "missing"))
        self.assertFalse(title["ready"])
        self.assertEqual(title["artwork"]["file"], "manifest_missing")
        self.assertEqual(len(report["titles"]), 3)
        data = self.out.read_bytes()
        self.assertIn("頁".encode(), data)
        self.assertEqual(json.loads(data), dict(format="picross-catalog-preview/v1", locale="en",
                                                overrides={"sheet": "頁 {number} 🦉", "status.new": "New"}))
        self.current.reverse()
        self.copy.write_bytes(draft(rows[::-1]))
        other = self.folder / "second"
        self.assertEqual(preview.export(self.copy, other, **EN), report)
        self.assertEqual(other.read_bytes(), data)

    def test_help_tab_rejects_bad_draft_before_export_but_paragraph_keeps_whitespace(self):
        tab = model.ui("ui.help.basics.tab", "Spielprinzip", "Tab")
        body = model.ui("ui.help.basics.picture.body", "Bild", "Paragraph")
        self.current.extend([tab, body])
        text = "A picture\non a\tgrid"
        raw = draft([model.translation(row, value, "ai", reviewed=True, **EN)
                     for row, value in [(tab, "Basics"), (body, text)]])
        for bad in ("How to\nplay", "How to\tplay"):
            doc = json.loads(raw)
            entry = doc["target"]["entries"][0]
            entry["text"] = bad
            entry["review"] = model._review("en", entry)
            self.copy.write_bytes(json.dumps(doc).encode())
            with self.assertRaisesRegex(ValueError, r"ui\.help\.basics\.tab"):
                preview.export(self.copy, self.out, scope="help", **EN)
            self.assertFalse(self.out.exists())
        self.copy.write_bytes(raw)
        preview.export(self.copy, self.out, scope="help", **EN)
        self.assertEqual(json.loads(self.out.read_bytes())["overrides"]["basics.picture.body"], text)

    def test_help_is_separate_from_title_and_catalog(self):
        rows = [model.ui("ui.help." + key, "Grundlagen", "Tab")
                for key in ("basics.tab", "controls.tab", "tips.tab", "colours.tab")]
        title = next(r for r in self.current if r["key"] == "ui.title.help")
        self.current.extend(rows)
        self.copy.write_bytes(draft([model.translation(r, "Basics …", "manual", reviewed=r != rows[1], **EN)
                                     for r in [self.current[1], title, *rows[:3]]]))
        rows[2]["text"] = "Neu"
        report = preview.export(self.copy, self.out, scope="help", **EN)
        self.assertEqual(json.loads(self.out.read_bytes()), dict(format="picross-help-preview/v1",
                         locale="en", overrides={"basics.tab": "Basics …"}))
        for row, reason in zip(rows[1:], ("unchecked", "stale", "missing")):
            self.assertEqual(report["omitted"][row["key"]], [reason])
        self.assertTrue(report["titles"]["ui.title.help"]["text_ready"])
        self.assertEqual(report["omitted"]["ui.catalog.status.new"], ["outside_scope"])
        self.assertEqual(preview.export(self.copy, self.folder/"catalog", **EN)["omitted"][rows[0]["key"]],
                         ["outside_scope"])

    def test_separate_scopes(self):
        name = model.ui("ui.settings.language.accessible", "{name} gewählt", "Name", variables=["name"])
        label = model.ui("ui.settings.language.label", "Wahl", "Label")
        retry = model.ui("ui.settings.language.retry", "Wiederholen", "Button")
        self.current.extend([name, label, retry, model.ui("ui.settings.other", "X", "Other")])
        rows = [model.translation(source, text, "manual", reviewed=source != retry, **EN)
                for source, text in [(self.sheet, "Page {number}"), (name, "選択 {name}"),
                                     (label, "Language"), (retry, "Retry")]]
        category = model.category("category-name", "Tiere")
        self.current.append(category)
        rows.append(model.translation(category, "Pets", "manual", reviewed=True, **EN))
        label["text"] = "Auswahl"
        self.copy.write_bytes(draft(rows))
        catalog = preview.export(self.copy, self.out, **EN)
        self.assertEqual(self.out.read_bytes(), b'{"format":"picross-catalog-preview/v1","locale":"en",'
                         b'"overrides":{"sheet":"Page {number}"}}\n')
        self.assertEqual(catalog["omitted"][name["key"]], ["outside_scope"])
        other = self.folder / "language"
        report = preview.export(self.copy, other, scope="language", **EN)
        self.assertEqual(json.loads(other.read_bytes()), dict(format="picross-language-preview/v1",
                         locale="en", overrides={"language.accessible": "選択 {name}"}))
        self.assertEqual(other.read_bytes(), ('{"format":"picross-language-preview/v1","locale":"en",'
                         '"overrides":{"language.accessible":"選択 {name}"}}\n').encode())
        categories = self.folder / "categories"
        names = preview.export(self.copy, categories, scope="categories", **EN)
        self.assertEqual(json.loads(categories.read_bytes())["overrides"], {"category-name": "Pets"})
        self.assertEqual(names["titles"], catalog["titles"])
        for result in (catalog, report):
            self.assertEqual(result["omitted"][category["key"]], ["outside_scope"])
        self.assertEqual(report["titles"], catalog["titles"])
        self.assertEqual(report["retired"], [])
        self.assertEqual(report["included"], {name["key"]: "current_reviewed"})
        self.assertEqual(report["counts"], dict(included=1, omitted=9))
        for key in (self.sheet["key"], "ui.settings.other"):
            self.assertEqual(report["omitted"][key], ["outside_scope"])
        self.assertEqual(report["omitted"][label["key"]], ["stale"])
        self.assertEqual(report["omitted"][retry["key"]], ["unchecked"])
        self.copy.write_bytes(draft(rows[:1]))
        empty = self.folder / "empty"
        report = preview.export(self.copy, empty, scope="language", **EN)
        self.assertEqual(json.loads(empty.read_bytes())["overrides"], {})
        self.assertEqual(report["omitted"][name["key"]], ["missing"])
        self.assertEqual(report["counts"], dict(included=0, omitted=10))

    def test_category_ids_and_omissions(self):
        current = model.category("category-name", "Tiere")
        stale = model.category("old", "Alt")
        unchecked = model.category("new", "Neu")
        gone = model.category("gone", "Neu")
        self.current.extend([current, stale, unchecked])
        rows = [model.translation(source, "Pets {猫}", "manual", reviewed=source != unchecked, **EN)
                for source in (current, stale, unchecked, gone)]
        stale["text"] = "Anders"
        self.copy.write_bytes(draft(rows))
        report = preview.export(self.copy, self.out, scope="categories", **EN)
        self.assertEqual(json.loads(self.out.read_bytes()), dict(format="picross-categories-preview/v1",
                         locale="en", overrides={"category-name": "Pets {猫}"}))
        self.assertEqual(report["retired"], [gone["key"]])
        self.assertEqual(report["counts"], dict(included=1, omitted=7))
        self.assertEqual(report["omitted"][self.sheet["key"]], ["outside_scope"])
        self.assertEqual(report["omitted"][stale["key"]], ["stale"])
        self.assertEqual(report["omitted"][unchecked["key"]], ["unchecked"])
        self.copy.write_bytes(draft(rows[1:]))
        empty = self.folder / "empty"
        report = preview.export(self.copy, empty, scope="categories", **EN)
        self.assertEqual(json.loads(empty.read_bytes())["overrides"], {})
        self.assertEqual(report["omitted"][current["key"]], ["missing"])

    def test_empty_and_collisions(self):
        raw = draft([])
        self.copy.write_bytes(raw)
        preview.export(self.copy, self.out, **EN)
        data = self.out.read_bytes()
        self.assertEqual(json.loads(data)["overrides"], {})
        for path in (self.out, self.copy):
            with self.assertRaises(FileExistsError):
                preview.export(self.copy, path, **EN)
        self.assertEqual(self.copy.read_bytes(), raw)
        self.assertEqual(self.out.read_bytes(), data)
        with self.assertRaisesRegex(ValueError, "outside"):
            preview.export(self.copy, self.root / "output", **EN)
        self.assertFalse(list(self.root.iterdir()))

    def test_rejection_before_write(self):
        row = model.translation(self.sheet, "Sheet {number}", "ai", **EN)
        raw = draft([row])
        for bad, reason in [
            (model.encode([row], **EN), "fields"),
            (b'{"extra":0,' + raw[1:], "fields"),
            (raw.replace(b'"target":', b'"target":{},"target":'), "duplicate"),
            (raw.replace(b'"text":', b'"text":0,"text":'), "duplicate"),
            (raw.replace(b'"en"', b'"fr"'), "locale"),
            (raw.replace(b', "one"', b''), "forms"),
            (raw.replace(b'{number}', b'{n}'), "placeholder"),
            (b' ' * (preview.LIMIT + 1), "exceeds"),
        ]:
            with self.subTest(reason=reason):
                self.copy.write_bytes(bad)
                with self.assertRaisesRegex(ValueError, reason):
                    preview.export(self.copy, self.out, **EN)
                self.assertFalse(self.out.exists())
        self.copy.write_bytes(draft([]).replace(b', "one"', b''))
        with self.assertRaisesRegex(ValueError, "en requires"):
            preview.export(self.copy, self.out, locale="en", forms=["other"])
        self.copy.write_bytes(raw)
        self.extract.side_effect = ValueError("broken DE")
        with self.assertRaisesRegex(ValueError, "broken DE"):
            preview.export(self.copy, self.out, **EN)
        self.assertFalse(self.out.exists())


class OfflineNotes(unittest.TestCase):
    def test_exact_source_review_fallback_and_audit(self):
        from tools import i18n_edit
        first, note = model.puzzle("pz-one", "Gleich", "Über den Wolken.\n\n夢")
        _, missing = model.puzzle("pz-two", "Gleich")
        other = model.ui("ui.catalog.nav.info", "Info", "Link")
        current = [first, note, missing, other]
        german = model.encode(current, locale="de")
        english = "Above the clouds.\n\n夢"
        key = note["key"]
        for checked in [None, False, True]:
            target = [] if checked is None else [model.translation(note, english, "ai", reviewed=checked, **EN)]
            stock = i18n_edit.Stock(german, model.encode(target, **EN), **EN)
            state = stock.inventory()[0][key]["status"]
            self.assertTrue(state[{None: "missing", False: "unchecked", True: "ready"}[checked]])
            job, = stock.groups(area="puzzle.info", include_reviewed=True)
            self.assertEqual(json.loads(job.prompt())["german"][0]["text"], note["text"])
            self.assertEqual(len(json.loads(job.template())["entries"]), 1)
            raw, _ = preview._project(current, target, scope="info", **EN)
            expected = {"pz-one": dict(text=english, source=model.version(note))} if checked else {}
            self.assertEqual(json.loads(raw)["overrides"], expected)
        note["text"] += "!"
        raw, report = preview._project(current, target, scope="info", **EN)
        self.assertEqual(report["omitted"][key], ["stale"])
        self.assertEqual(json.loads(raw)["overrides"], {})
        self.assertEqual(json.loads(preview.german_info(current))["overrides"],
                         {"pz-one": dict(text=note["text"], source=model.version(note))})
        with TemporaryDirectory() as work, patch.object(preview, "ROOT", Path(work)), \
                patch.object(preview.sources, "extract", return_value=current):
            (Path(work) / "content/i18n").mkdir(parents=True)
            (Path(work) / "content/i18n/en.json").write_bytes(model.encode(target, **EN))
            result = i18n_audit.audit(**EN)
        self.assertEqual(result["info"]["fallback"], [key])
        self.assertEqual(result["missing_source"], [missing["key"]])
        self.assertFalse(result["unmapped"] or result["collisions"] or result["complete"])
        self.assertNotIn("i18n-info-en.json", result["different"])
