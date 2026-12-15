"""Partial PE drafts and current synthetic catalog sources."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import i18n_preview as preview, i18n_model as model
else:
    import i18n_preview as preview
    import i18n_model as model


EN = dict(locale="en", forms=["one", "other"])


def draft(rows):
    return json.dumps(dict(format="picross-pe-catalog-titles-v1", forms=["other", "one"],
                           target=json.loads(model.encode(rows, **EN)))).encode()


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
        self.assertEqual(report["titles"]["ui.title.help"],
                         dict(text_ready=True, reasons=[], image_binding="missing"))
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
