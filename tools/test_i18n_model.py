"""Synthetic tests only. Real German inputs remain with their owners."""
import unittest

if __package__:
    from . import i18n_model as model
else:
    import i18n_model as model


EN = dict(locale="en", forms=["one", "other"])
JA = dict(locale="ja", forms=["other"])


class ModelTests(unittest.TestCase):
    def roundtrip(self, rows, **policy):
        raw = model.encode(rows, **policy)
        result = model.decode(raw, **policy)
        self.assertEqual(rows, result)
        self.assertEqual(raw, model.encode(result, **policy))
        return result

    def test_isolated_changes_and_return(self):
        name = "Šíša {!?} 100%"
        a, info = model.puzzle("pz-a", name, "Eins.\n\nZwei.")
        b, missing = model.puzzle("pz-b", name)
        sources = self.roundtrip([a, info, b, missing], locale="de")
        targets = self.roundtrip([
            model.translation(a, name, "manual", reviewed=True, **EN),
            model.translation(info, "One.\n\nTwo.", "ai", **EN),
            model.translation(b, name, "manual", reviewed=True, **EN),
        ], **EN)
        before = model.encode(targets, **EN)
        states, retired = model.evaluate(sources, targets, **EN)
        self.assertFalse(retired)
        self.assertTrue(states["puzzle.pz-b.info"]["missing_source"])
        self.assertFalse(states[missing["key"]]["missing"])
        self.assertTrue(states[info["key"]]["unchecked"])
        with self.assertRaisesRegex(ValueError, "missing German"):
            model.translation(missing, "No", "manual", **EN)
        revised = dict(info, text="Eins.\n\nDrei.")
        states, retired = model.evaluate([a, revised, b, missing], targets, **EN)
        self.assertTrue(states[a["key"]]["ready"] and states[b["key"]]["ready"])
        self.assertTrue(states[info["key"]]["stale"] and states[info["key"]]["unchecked"])
        c, _ = model.puzzle("pz-c", name)
        states, retired = model.evaluate([b, c], targets, **EN)
        self.assertEqual(retired, ["puzzle.pz-a.info", "puzzle.pz-a.name"])
        self.assertTrue(states[c["key"]]["missing"])
        self.assertTrue(model.evaluate(sources, targets, **EN)[0][a["key"]]["ready"])
        self.assertEqual(before, model.encode(targets, **EN))

    def test_version(self):
        row = model.ui("ui.demo.label", "Grün", "Button")
        self.assertEqual(model.version(row),
                         "d9d3a356203349df668e4f5b49b4037c0af4143ae33ee07e66c324728e56bac1")
        self.assertEqual(model.version(row), model.version(dict(row, location="moved.gd")))
        for change in (dict(hint="Short"), dict(context="Link"), dict(text="Gru\u0308n")):
            self.assertNotEqual(model.version(row), model.version(dict(row, **change)))

    def test_word_order_and_plural_policy(self):
        sheet = model.ui("ui.catalog.sheet", "Seite {number}", "Page", variables=["number"])
        count = model.ui("ui.demo.count", {"one": "{n} Teil", "other": "{n} Teile"},
                         "Counter", variables=["n"], plural="n")
        for policy, label, variants in (
            (EN, "Page {number}", {"one": "{n} piece", "other": "{n} pieces"}),
            (JA, "{number}ページ", {"other": "{n}個"}),
        ):
            rows = self.roundtrip([
                model.translation(sheet, label, "manual", reviewed=True, **policy),
                model.translation(count, variants, "ai", reviewed=True, **policy),
            ], **policy)
            states, _ = model.evaluate([sheet, count], rows, **policy)
            self.assertTrue(all(s["ready"] for s in states.values()))
        for invalid in ({"other": "{n}"}, {"one": "{n}", "other": "{m}"}, "word", {}):
            with self.assertRaisesRegex(ValueError, "ui.demo.count"):
                model.translation(count, invalid, "ai", **EN)
        with self.assertRaisesRegex(ValueError, "forms"):
            model.encode([], locale="en", forms=[])
        with self.assertRaisesRegex(ValueError, "text"):
            model.encode(rows, **EN)
        new = model.ui("ui.catalog.sheet", "{id}", "Page", variables=["id"])
        state = model.evaluate([new], rows, **JA)[0][new["key"]]
        self.assertTrue(state["stale"] and not state["unchecked"] and not state["ready"])
        with self.assertRaisesRegex(ValueError, "contract"):
            model.evaluate([new], [dict(rows[0], source=model.version(new))], **JA)

    def test_image_and_review_have_separate_bindings(self):
        title = model.title("help", "Hinweise")
        key = title["key"]
        target = model.translation(title, "Guide", "manual", reviewed=True, **EN)

        def state(row):
            return model.evaluate([title], [row], **EN)[0][key]

        self.assertTrue(state(target)["text_ready"])
        self.assertEqual(state(target)["image"], "missing")
        self.assertFalse(state(target)["ready"])
        art = model.translation(title, "Guide", "manual", reviewed=True, illustrated=True, **EN)
        self.assertEqual(state(art)["image"], "current")
        self.assertFalse(state(art)["ready"])  # no file evidence in the codec
        changed = self.roundtrip([dict(art, text="Help")], **EN)[0]
        self.assertTrue(state(changed)["unchecked"])
        self.assertEqual(state(changed)["image"], "stale")
        approved = model.translation(title, "Help", "manual", reviewed=True, **EN)
        approved["image"] = changed["image"]
        self.assertTrue(state(approved)["text_ready"])
        self.assertFalse(state(approved)["ready"])

    def test_closed_codec_and_errors(self):
        row = model.category("demo", "Beispiel")
        target = model.translation(row, "Example", "manual", **EN)
        raw = model.encode([target], **EN)
        for bad, where in (
            (raw.replace(b"/v1", b"/v9"), "format"),
            (raw.replace(b'"en"', b'"ja"'), "locale"),
            (raw.replace(b'"text":', b'"text":"x","text":'), r"entries\[0\].*duplicate field"),
            (raw.replace(b'"Example"', b'""'), "text"),
            (raw + b"\xff", "utf-8"),
        ):
            with self.assertRaisesRegex(ValueError, where):
                model.decode(bad, **EN)
        for change in (dict(extra=1), dict(origin="auto"), dict(source=False), dict(review=1),
                       dict(variables=None), dict(text=" " * 3), dict(text="a" * 16385)):
            with self.assertRaisesRegex(ValueError, r"entries\[0\]"):
                model.encode([dict(target, **change)], **EN)
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            model.encode([row, row], locale="de")
        for locale in ("", "EN", "fr_CA", "de-AT", "../en", 3):
            with self.assertRaisesRegex(ValueError, "locale"):
                model.encode([], locale=locale, forms=["other"])
        self.assertEqual(model.encode([target], **EN), raw)

    def test_placeholders(self):
        row = model.ui("ui.demo.test", "{x} vor {y}", "Order", variables=["x", "y"])
        model.translation(row, "{y} after {x}", "ai", **EN)
        for text in ("{x}", "{x} {x} {y}", "{x} {y} {z}", "{{x}} {y}", "{x:2} {y}", "{x} {y} }"):
            with self.assertRaisesRegex(ValueError, "text"):
                model.translation(row, text, "ai", **EN)
        for names in (["x", "x"], ["1"], ["x y"]):
            with self.assertRaisesRegex(ValueError, "variable|expected"):
                model.version(dict(row, variables=names))
