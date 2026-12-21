"""Small synthetic checkouts for the German vocabulary exporter."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

if __package__:
    from . import i18n_sources as src, i18n_model as model, i18n_edit as edit
else:
    import i18n_sources as src
    import i18n_model as model
    import i18n_edit as edit


class Sources(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.root = Path(temp.name)
        self.addCleanup(lambda: self.assertFalse(self.root.exists()))
        self.addCleanup(temp.cleanup)
        self.words = {key: "Übung 漢字" for key in src.CONTEXT}
        for key, names in src.VARIABLES.items():
            value = "Nr. " + " ".join("{" + name + "}" for name in names)
            self.words[key] = dict(one=value, other=value) if key in src.SELECTORS else value
        self.titles = {"help": "Rat", "settings": "Optionen", "catalog": "Bücher"}
        self.language = {key: "Kurz" for key in src.LANGUAGE_METADATA}
        self.language["language.accessible"] = "{name} gewählt"
        self.assets = [dict(file=f"{k}.png", title=v) for k, v in self.titles.items()]
        self.categories = [dict(id="z", name="Vögel {鳥}", order=1),
                           dict(id="a", name="Vögel {鳥}", order=2)]
        self.output = self.root / "sample.json"
        self.write()

    def put(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def write(self):
        self.put(src.categories.PATH, json.dumps(dict(format=src.categories.FORMAT, categories=self.categories)))
        self.put("game/data/registry.json", json.dumps(dict(format="picross-runtime-registry-v9",
                 categories=sorted(self.categories, key=lambda row: row["order"]), entries=[])))
        words = json.dumps(self.words, ensure_ascii=False, indent=2)
        filters = json.dumps(src.FILTERS)
        self.catalog = f"const DE := {words}\nconst FILTER_KEYS := {filters}\n"
        self.put(src.CATALOG, self.catalog)
        self.choice = 'const LANGUAGES := {"zz": {"flag":"skip"}}\nconst DE := ' + json.dumps(self.language, ensure_ascii=False)
        self.put(src.LANGUAGE, self.choice)
        self.help = (Path(__file__).resolve().parents[1] / src.HELP).read_text(encoding="utf-8")
        self.put(src.HELP, self.help)
        self.settings = (Path(__file__).resolve().parents[1] / src.SETTINGS).read_text(encoding="utf-8")
        self.put(src.SETTINGS, self.settings)
        self.account = (Path(__file__).resolve().parents[1] / src.ACCOUNT).read_text(encoding="utf-8")
        self.put(src.ACCOUNT, self.account)
        self.play = (Path(__file__).resolve().parents[1] / src.PLAY).read_text(encoding="utf-8")
        self.put(src.PLAY, self.play)
        self.put(src.TITLES, "const TITLES = " + json.dumps(self.titles, ensure_ascii=False))
        self.put(src.MANIFEST, json.dumps(dict(format="picross-view-title-art-v1", assets=self.assets)))

    def test_play_forms_variables_and_icon_contract(self):
        icons = json.loads((Path(__file__).resolve().parents[1] / "game/art/book/icons.json").read_bytes())
        words = src._dictionary(self.play, src.PLAY, "DE")
        for tool in ("fill", "erase", "undo", "redo", "minus", "plus"):
            self.assertEqual(words["tool." + tool], icons[tool][1])
        for old, new in (("{key}", "{number}"), ("{role}", "{name}"), ('"other":', '"few":')):
            self.put(src.PLAY, self.play.replace(old, new, 1))
            self.reject(src.PLAY, "DE")

    def test_account_rejects_bad_names_and_untracked_messages(self):
        for changed in ("{user}", "{name}{name}", ""):
            self.put(src.ACCOUNT, self.account.replace("{name}", changed, 1))
            with self.assertRaisesRegex(ValueError, "account_messages"):
                src.extract(self.root)
        self.put(src.ACCOUNT, self.account.replace('"copy":', '"extra": "X", "copy":'))
        with self.assertRaisesRegex(ValueError, "missing translation metadata"):
            src.extract(self.root)

    def test_settings_require_both_forms_and_exact_variables(self):
        for old, new in (('"other":', '"few":'), ("{width}", "{count}"), ("{count}", "{width}")):
            self.put(src.SETTINGS, self.settings.replace(old, new, 1))
            with self.assertRaisesRegex(ValueError, "settings_text"):
                src.extract(self.root)

    def test_order_and_exclusive_output(self):
        src.export(self.root, self.output)
        before = self.output.read_bytes()
        self.words = dict(reversed(self.words.items()))
        self.titles = dict(reversed(self.titles.items()))
        self.language = dict(reversed(self.language.items()))
        self.assets.reverse()
        self.categories.reverse()
        for order, entry in enumerate(self.categories, 1):
            entry["order"] = order
        self.write()
        rows = src.extract(self.root)
        self.assertEqual(before, model.encode(rows, locale="de"))
        self.assertEqual([r["key"] for r in rows], sorted(
            ["ui.catalog." + k for k in self.words] + ["ui.title." + k for k in self.titles]
            + ["ui.settings." + k for k in self.language] + ["category.a.name", "category.z.name"]
            + ["ui.play." + k for k in src.PLAY_METADATA]
            + ["ui.account." + k for k in src.ACCOUNT_CONTEXT]
            + ["ui.options." + k for k in src.SETTINGS_METADATA]
            + ["ui.help." + k for k in src._dictionary(self.help, src.HELP, "DE")]))
        for row, entry in zip(rows, self.categories):
            self.assertEqual(row["kind"], "category")
            self.assertEqual(row["text"], entry["name"])
            self.assertIn(f"id={entry['id']}", row["location"])
            self.assertTrue(row["context"] and row["hint"])
            self.assertEqual(row["variables"], [])
        for row in rows:
            if row["key"].startswith("ui.settings."):
                key = row["key"].removeprefix("ui.settings.")
                self.assertEqual(row["text"], self.language[key])
                self.assertEqual(row["variables"], ["name"] if key == "language.accessible" else [])
                self.assertEqual(row["location"], f"{src.LANGUAGE}:DE[{key}]")
                self.assertTrue(row["context"] and row["hint"])
        best = next(row for row in rows if row["key"] == "ui.catalog.best")
        self.assertEqual((best["plural"], best["variables"], best["text"]),
                         ("count", ["count"], dict(one="Nr. {count}", other="Nr. {count}")))
        self.assertIn("Übung 漢字", before.decode())
        self.assertEqual({r["role"]: r["text"] for r in rows if r["role"]}, self.titles)
        self.output.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            src.export(self.root, self.output)
        self.assertEqual(self.output.read_bytes(), b"keep")

    def reject(self, path, message):
        with self.assertRaisesRegex(ValueError, path + ".*" + message):
            src.export(self.root, self.output)
        self.assertFalse(self.output.exists())

    def test_category_read_boundary(self):
        path = self.root / src.categories.PATH
        raw = path.read_bytes()
        path.unlink()
        self.reject(src.categories.PATH, "")
        for data, reason in [
            (raw.replace(b'"id":', b'"id":"b","id":'), "duplicate"),
            (raw.replace(b'"z"', b'"1z"'), "ID"),
            (raw.replace(b'"order": 1', b'"order": true'), "order"),
            (raw + b"\r\n" * 65536, "131072"),
            (b"\xff", "utf-8"),
        ]:
            with self.subTest(reason=reason):
                path.write_bytes(data)
                self.reject(src.categories.PATH, reason)

    def test_catalog_errors(self):
        for old, new, message in [
            ('"one": "Nr. {count}"', '"few": "Nr. {count}"', "missing or unexpected fields"),
            ('"one": "Nr. {count}"', '"other": "Nr. {count}"', "duplicate"),
            ('"sheet": "Nr. {number}"', '"sheet": {"other": "Nr. {number}"}', "unexpected forms"),
            ("{number}", "{n}", "sheet"),
            ("{number}", "{number}{number}", "sheet"),
            ('"sheet":', '"extra":"X","sheet":', "extra"),
            ('"sheet":', '"sheet":"X","sheet":', "duplicate"),
            ('"sheet":', '"sheet": get_text() +', "literal"),
            ('"all": "filter.all"', '"all": "unknown"', "all"),
            ("const FILTER_KEYS", "const OTHER", "FILTER_KEYS"),
            ("const DE", "const DE = {}\nconst DE", "DE"),
            ("}\nconst FILTER", "} + {}\nconst FILTER", "suffix"),
            ("{\n", "{\n# skipped?\n", "literal"),
        ]:
            with self.subTest(new=new):
                self.put(src.CATALOG, self.catalog.replace(old, new))
                self.reject(src.CATALOG, message)

    def test_language_errors(self):
        for old, new, message in [
            ("{name}", "", "accessible"),
            ("{name}", "{name}{name}", "accessible"),
            ("{name}", "{other}", "accessible"),
            ('"language.label": "Kurz"', '"language.label": "{name}"', "label"),
            ('"language.label": "Kurz", ', "", "missing text"),
            ('"language.label":', '"extra":"X","language.label":', "metadata"),
            ('"language.label":', '"language.label":"X","language.label":', "duplicate"),
            ("const DE", "const DE = {}\nconst DE", "declaration"),
            ("const DE :=", "const DE: Dictionary =", "unsupported"),
            ('"Kurz"', 'get_text()', "literal"),
        ]:
            with self.subTest(new=new):
                self.put(src.LANGUAGE, self.choice.replace(old, new))
                self.reject(src.LANGUAGE, message)

    def test_help_roles_and_invalid_bindings(self):
        rows = [r for r in src.extract(self.root) if r["key"].startswith("ui.help.")]
        self.assertEqual(len(rows), 95)
        blocks = list(src.HELP_BLOCKS)
        start = blocks.index("controls.tools") + 1
        hints = ["check", "check_result", "reveal", "uses", "stars", "undo_hint", "new_attempt", "stars_example"]
        self.assertEqual(blocks[start:blocks.index("controls.fill")],
                         ["controls.hints", *("controls." + key for key in hints)])
        keys = {row["key"] for row in rows}
        for key in ["hints.heading", "hints.body", *hints]:
            self.assertIn("ui.help.controls." + key, keys)
        self.assertTrue(all(r["hint"] and r["context"] and r["location"].startswith(src.HELP)
                            and not r["variables"] and r["plural"] is None for r in rows))
        for old, new in [('"basics.picture.heading"', '"basics.unknown"'),
                         ('"controls.erase.effect"', '"controls.extra"'),
                         ('"caption:e3-first"', '"caption:e3-last"'),
                         ('"repeat:e1"', '"caption:e1"'),
                         ('"action:fill"', '"action:erase"'),
                         ('"tips.tab"', '"missing.tips.tab')]:
            self.put(src.HELP, self.help.replace(old, new, 1))
            self.reject(src.HELP, "")
        self.put(src.HELP, self.help + " " * 1048576)
        self.reject(src.HELP, "1 MiB")

    def test_title_errors(self):
        original = self.assets
        for change in [original[:-1], original + original[:1],
                       [dict(original[0], file="other.png"), *original[1:]],
                       [dict(original[0], title="Wrong"), *original[1:]],
                       [dict(original[0], role="catalog"), *original[1:]]]:
            with self.subTest(change=change):
                self.assets = change
                self.write()
                self.reject(src.MANIFEST, "")
        self.put(src.MANIFEST, '{"assets": [], "assets": []}')
        self.reject(src.MANIFEST, "duplicate")
        for extra in ['', ',"other":"X"', ',"catalog":"Y"']:
            self.put(src.TITLES, 'const TITLES = {"catalog":"X","settings":"Z"' + extra + '}')
            self.reject(src.TITLES, "TITLES")

    def test_only_changed_entry_stales(self):
        policy = dict(locale="zz", forms=["one", "other"])
        saved = [model.translation(r, r["text"], "manual", reviewed=True, **policy)
                 for r in src.extract(self.root)]
        self.words["sheet"] = "Seite {number}"
        self.write()
        src.export(self.root, self.output)
        stock = edit.Stock(self.output.read_bytes(), model.encode(saved, **policy), **policy)
        rows, retired = stock.inventory()
        self.assertFalse(retired)
        self.assertEqual([k for k, v in rows.items() if v["status"]["stale"]], ["ui.catalog.sheet"])
        self.assertEqual([r["target"] for r in rows.values()], saved)
        job, = stock.groups(stale=True)
        _, view = job.direct(stock, "Page {number}")
        self.assertTrue(view["ui.catalog.sheet"]["confirm"])
