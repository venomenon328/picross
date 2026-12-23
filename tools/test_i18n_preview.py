"""Partial PE drafts and current synthetic catalog sources."""
import json
from hashlib import sha256
import shutil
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


def _source_stamp(root):
    """Watch extract's inputs without reading record contents again."""
    s = preview.sources
    s.catalog_publication.require_idle(root)
    paths = [root / name for name in (
        s.CATALOG, s.ACCOUNT, s.PLAY, s.SETTINGS, s.HELP, s.TITLES, s.MANIFEST,
        s.LANGUAGE, s.categories.PATH, s.current_content.RUNTIME,
    )]
    paths.extend(sorted((root / s.puzzle_record.DIRECTORY).iterdir()))
    result = []
    for path in paths:
        info = path.stat()
        result.append((path, s.catalog_io.signature(info), info.st_ctime_ns, info.st_mode))
    return result


def _snapshot(checkout, extract, stamp):
    """Keep only immutable JSON between calls. Never cache custom readers."""
    previous = frozen = None

    def rows(root, **kwargs):
        nonlocal previous, frozen
        if root != checkout or kwargs:
            return extract(root, **kwargs)
        current = stamp(root)
        if frozen is None or current != previous:
            frozen = None
            raw = json.dumps(extract(root), ensure_ascii=False)
            if stamp(root) != current:
                raise RuntimeError("Translation sources changed during extraction")
            previous, frozen = current, raw
        return json.loads(frozen)

    return rows


class SnapshotIsolation(unittest.TestCase):
    def test_one_read_per_revision_and_independent_plural_forms(self):
        calls = []

        def extract(root):
            calls.append(root)
            return [{"text": {"other": len(calls)}}]

        revision = 1
        rows = _snapshot("checkout", extract, lambda root: revision)
        rows("checkout")[0]["text"]["other"] = -1
        self.assertEqual(rows("elsewhere")[0]["text"]["other"], 2)
        self.assertEqual(rows("checkout")[0]["text"]["other"], 1)
        revision += 1
        self.assertEqual(rows("checkout")[0]["text"]["other"], 3)
        self.assertEqual(calls, ["checkout", "elsewhere", "checkout"])


class IntegratedEnglish(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._rows = staticmethod(_snapshot(preview.ROOT, preview.sources.extract, _source_stamp))
        cls.addClassCleanup(delattr, cls, "_rows")

    def setUp(self):
        # Direct TestCase.run() has no class fixture and needs no shared state.
        if hasattr(self, "_rows"):
            self.enterContext(patch.object(preview.sources, "extract", self._rows))

    def test_inventory_routing_and_independent_diagnostics(self):
        root = preview.ROOT
        local = (root / "game/ui/local_text.gd").read_text(encoding="utf-8")
        editor = (root / "tools/puzzle_editor/ui/index.html").read_text(encoding="utf-8")
        current = preview.sources.extract(root)
        for scope, (area, _, _, _) in preview.SCOPES.items():
            for bundle in preview.INSTALLED:
                self.assertIn(f'"{bundle}": "res://data/i18n-{scope}-{bundle}.json"', local)
            self.assertIn(f'value="{area[:-1]}"', editor)
        # Exercise diagnostics on an altered in-memory inventory. No publication
        # gate on later additions/renames to the German puzzle collection.
        current.append(model.ui("ui.new.message", "Neu", "New area"))
        current.remove(next(row for row in current if row["key"] == "ui.options.web.guide"))
        next(row for row in current if row["key"] == "ui.options.web.title")["text"] += "!"
        with patch.object(preview.sources, "extract", return_value=current):
            result = i18n_audit.audit(**EN)
        self.assertIn("ui.new.message", result["unmapped"])
        self.assertIn("ui.new.message", result["missing"])
        self.assertIn("ui.options.web.title", result["stale"])
        self.assertIn("ui.options.web.guide", result["retired"])
        self.assertIn("i18n-settings-en.json", result["different"])
        self.assertFalse(result["complete"])

    def test_shell_before_attachment(self):
        root = preview.ROOT
        shell = (root / "game/web/shell.html").read_text(encoding="utf-8")
        script = 'const RELEASED: Array[String] = '
        for ids, expected in [(["de"], "de"), (["en"], "de"), (["de", "en-US"], "de"), (["de", "es-ES"], "de"),
                              (["de", "en-GB"], "en-GB")]:
            self.assertEqual(i18n_web.start_language(script + json.dumps(ids)), expected)
        messages = i18n_web.messages(root)
        self.assertEqual(messages["en-US"].keys(), messages["de"].keys())
        self.assertEqual(messages["es-ES"].keys(), messages["de"].keys())
        self.assertEqual(messages["es-ES"]["progress"], "Cargando el juego: {percent} %")
        self.assertEqual(messages["de"].keys(), messages["en-GB"].keys())
        self.assertEqual(messages["en-GB"]["progress"], "Loading game: {percent}%")
        messages["en-GB"]["guide"] = '</ScRiPt><script>&"\\\n\u2028@@LANG@@'
        with patch.object(i18n_web, "messages", return_value=messages):
            html = i18n_web.embed(shell, root)
        self.assertIn('<html lang="en-GB">', html)
        data = html.split("const messages = ", 1)[1].split(";\n", 1)[0]
        self.assertNotIn("<", data)
        self.assertEqual(json.loads(data), messages)

    def test_public_target_and_player_files_cover_the_same_reviewed_sources(self):
        target = (preview.ROOT / "content/i18n/en.json").read_bytes()
        current = preview.sources.extract(preview.ROOT)
        rows = model.decode(target, **EN)
        states, _ = model.evaluate(current, rows, **EN)
        by_key = {row["key"]: row["text"] for row in rows}
        for scope, prefix, suffix in (("catalog", "ui.catalog.", ""), ("categories", "category.", ".name"),
                                      ("language", "ui.settings.", ""), ("help", "ui.help.", ""),
                                      ("settings", "ui.options.", ""), ("account", "ui.account.", ""),
                                      ("play", "ui.play.", "")):
            with self.subTest(scope=scope):
                keys = {r["key"] for r in current if r["key"].startswith(prefix)}
                data, report = preview.project(target, scope=scope, **EN)
                self.assertEqual(set(report["included"]), keys)
                self.assertEqual([key for key in keys if not states[key]["text_ready"]], [])
                expected = {key.removeprefix(prefix).removesuffix(suffix): by_key[key] for key in keys}
                self.assertEqual(json.loads(data), dict(format=f"picross-{scope}-preview/v1",
                                                       locale="en", overrides=expected))
                self.assertEqual((preview.ROOT / f"game/data/i18n-{scope}-en.json").read_bytes(), data)

    def test_reviewed_names_match_current_records_by_id(self):
        target = (preview.ROOT / "content/i18n/en.json").read_bytes()
        data, report = preview.project(target, scope="names", **EN)
        actual = json.loads(data)["overrides"]
        registry = json.loads((preview.ROOT / "game/data/registry.json").read_bytes())
        names = {row["id"]: row["name"] for row in registry["entries"]}
        current = preview.sources.extract(preview.ROOT)
        self.assertEqual({row["key"]: row["text"] for row in current if row["kind"] == "name"},
                         {f"puzzle.{identifier}.name": name for identifier, name in names.items()})
        rows = model.decode(target, **EN)
        states, _ = model.evaluate(current, rows, **EN)
        translations = {row["key"]: row["text"] for row in rows}
        # German publication may precede translation. Compare only still-bound player rows.
        bundled = (preview.ROOT / "game/data/i18n-names-en.json").read_bytes()
        live = json.loads(bundled)["overrides"]
        expected, bound = {}, {}
        for identifier, name in names.items():
            key = f"puzzle.{identifier}.name"
            source = sha256(f"{key}\n{name}".encode()).hexdigest()
            if live.get(identifier, {}).get("source") == source:
                bound[identifier] = live[identifier]
            if states[key]["text_ready"]:
                self.assertEqual(report["included"][key], "current_reviewed")
                expected[identifier] = dict(text=translations[key], source=source)
        self.assertEqual(actual, expected)
        self.assertEqual(bound, expected)
        if live == bound:
            self.assertEqual(bundled, data)

    def test_play_omits_stale_message_as_one_unit(self):
        target = (preview.ROOT / "content/i18n/en.json").read_bytes()
        rows = preview.sources.extract(preview.ROOT)
        stale = next(row for row in rows if row["key"] == "ui.play.check.marked")
        stale["text"]["other"] += "!"
        with patch.object(preview.sources, "extract", return_value=rows):
            data, report = preview.project(target, scope="play", **EN)
        self.assertEqual(report["omitted"][stale["key"]], ["stale"])
        messages = json.loads(data)["overrides"]
        self.assertNotIn("check.marked", messages)
        self.assertEqual(messages["check.clean"], "No mistakes found")

    def test_title_originals_and_projection(self):
        from PIL import Image

        target = (preview.ROOT / "content/i18n/en.json").read_bytes()
        data, report = preview.project(target, scope="titles", **EN)
        self.assertEqual((preview.ROOT / "game/data/i18n-titles-en.json").read_bytes(), data)
        words = json.loads(data)["overrides"]
        self.assertEqual({key: value["text"] for key, value in words.items()},
                         dict(help="Help", catalog="Puzzle Catalogue", settings="Settings"))
        catalogs = {
            "pt-BR": "Catálogo de nonogramas",
            "it-IT": "Catalogo dei rompicapi",
            "en": "Puzzle Catalogue",
            "en-US": "Puzzle Catalog",
            "es-ES": "Catálogo de puzles",
            "fil-PH": "Katalogo ng mga puzzle",
            "fr-FR": "Catalogue de grilles",
            "sv-SE": "Pusselkatalog"
        }
        self.assertEqual(set(preview.sources.TITLE_MANIFESTS), set(catalogs) | {"de"})
        seen = set()
        for locale, (name, digest) in sorted(preview.sources.TITLE_MANIFESTS.items()):
            if locale != "de":
                target = (preview.ROOT / f"content/i18n/{locale}.json").read_bytes()
                data, report = preview.project(target, locale=locale, forms=EN["forms"], scope="titles")
                self.assertEqual(data, (preview.ROOT / f"game/data/i18n-titles-{locale}.json").read_bytes())
                words = json.loads(data)["overrides"]
                self.assertEqual(words["catalog"]["text"], catalogs[locale])
            path = preview.ROOT / name
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), digest)
            manifest = json.loads(path.read_bytes())
            self.assertEqual(manifest.get("locale", "de"), locale)
            roles = []
            for entry in manifest["assets"]:
                role = entry["role"] if locale != "de" else Path(entry["file"]).stem
                roles.append(role)
                title = report["titles"]["ui.title." + role]
                self.assertTrue(title["ready"])
                binding = title["german" if locale == "de" else "artwork"]
                self.assertTrue(binding["matches"])
                self.assertEqual(binding["file"], "verified")
                self.assertEqual(binding["text"], entry["title"])
                if locale != "de":
                    self.assertEqual(words[role]["sha256"], entry["sha256"])
                png = path.parent / entry["file"]
                if locale == "en-US" and role != "catalog":
                    self.assertIn(entry["sha256"], seen)
                else:
                    self.assertNotIn(entry["sha256"], seen)
                seen.add(entry["sha256"])
                self.assertEqual(png.stat().st_size, entry["bytes"])
                self.assertEqual(sha256(png.read_bytes()).hexdigest(), entry["sha256"])
                config = png.with_suffix(".png.import").read_text(encoding="utf-8").splitlines()
                self.assertIn("compress/mode=0", config)
                self.assertIn("mipmaps/generate=true", config)
                with Image.open(png) as image:
                    self.assertEqual((image.format, image.mode), ("PNG", "RGBA"))
                    self.assertEqual(image.size, (entry["width"], entry["height"]))
                    alpha = image.getchannel("A")
                    self.assertEqual(list(alpha.getextrema()), entry["alpha_extrema"])
                    self.assertEqual(list(alpha.getbbox()), entry["alpha_bounds"])
                    self.assertEqual(entry["optical_alpha_min"], 16)
                    self.assertEqual(list(alpha.point(lambda x: 255 if x >= 16 else 0).getbbox()),
                                     entry["optical_bounds"])
            self.assertCountEqual(roles, ["catalog", "help", "settings"])

    def test_title_digest_cannot_substitute_for_bound_file(self):
        root = preview.ROOT
        current = preview.sources.extract(root)
        rows = model.decode((root / "content/i18n/en.json").read_bytes(), **EN)
        key = "ui.title.help"
        folder = Path(preview.sources.MANIFEST).parent
        with TemporaryDirectory() as work, patch.object(preview, "ROOT", Path(work)):
            directory = shutil.copytree(root / folder, Path(work) / folder)

            def audit(expected, text="Help"):
                data, report = preview._project(current, rows, "en", EN["forms"], "titles")
                row = report["titles"][key]
                self.assertEqual(row["artwork"]["file"], expected)
                self.assertFalse(row["ready"])
                self.assertEqual(json.loads(data)["overrides"]["help"], dict(text=text, sha256=None))
                self.assertTrue(report["titles"]["ui.title.catalog"]["ready"] or expected.startswith("manifest"))

            path = directory / "help-en.png"
            original = path.read_bytes()
            path.unlink()
            audit("missing")
            for raw in (b"", original[:-1], (directory / "help.png").read_bytes(),
                        (directory / "catalog-en.png").read_bytes()):
                path.write_bytes(raw)
                audit("invalid")
            path.write_bytes(original)
            manifest = directory / "manifest-en.json"
            raw = manifest.read_bytes()
            for before, after in ((b'"en"', b'"de"'), (b'"help"', b'"catalog"'),
                                  (b'help-en.png', b'../other.png')):
                manifest.write_bytes(raw.replace(before, after))
                audit("manifest_invalid")
            manifest.write_bytes(raw)
            help_row = next(row for row in rows if row["key"] == key)
            help_row["image"] = "0" * 64
            audit("verified")
            source = next(row for row in current if row["key"] == key)
            help_row.update(model.translation(source, "Guide", "manual", reviewed=True, illustrated=True, **EN))
            audit("verified", "Guide")

    def test_published_help_matches_every_current_binding(self):
        target = (preview.ROOT / "content/i18n/en.json").read_bytes()
        data, report = preview.project(target, scope="help", **EN)
        self.assertEqual(len(report["included"]), 95)
        self.assertFalse(any(key.startswith("ui.help.") for key in report["omitted"]))
        self.assertEqual((preview.ROOT / "game/data/i18n-help-en.json").read_bytes(), data)
        words = json.loads(data)["overrides"]
        self.assertEqual(words["controls.hints.heading"], "Hints and stars")
        for key, phrase in [("check", "Check for mistakes"), ("check_result", "No mistakes found"),
                            ("reveal", "Reveal a cell"), ("stars_example", "This attempt"),
                            ("stars_example", "Best")]:
            self.assertIn(phrase, words["controls." + key])
        self.assertIn("Press F", words["controls.fill.effect"])
        self.assertIn("Press R", words["controls.erase.effect"])
        self.assertIn(words["basics.tab"], words["tips.crossings"])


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
        with patch.object(preview.sources, "extract", return_value=current):
            result = i18n_audit.audit(**EN)
        self.assertEqual(result["info"]["fallback"], [key])
        self.assertEqual(result["missing_source"], [missing["key"]])
        self.assertFalse(result["unmapped"] or result["collisions"] or result["complete"])
        self.assertNotIn("i18n-info-en.json", result["different"])
