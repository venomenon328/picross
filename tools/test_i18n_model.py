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


class ReconciliationModelTests(unittest.TestCase):
    def test_whole_plural_and_input_isolation(self):
        from copy import deepcopy
        from tools.puzzle_editor import translation_reconciliation as r

        source = model.ui("ui.demo.items", {"one": "{n} Teil {x}", "other": "{n} Teile {x}"},
                          "Counter", variables=["n", "x"], plural="n")
        key = source["key"]
        baseline = model.translation(source, {"one": "{n} part {x}", "other": "{n} parts {x}"},
                                     "manual", reviewed=True, **EN)
        local = model.translation(source, {"one": "{x}: {n} part", "other": "{x}: {n} parts"},
                                  "ai", reviewed=True, **EN)
        concurrent = model.translation(source, {"one": "{n} item {x}", "other": "{n} items {x}"},
                                       "manual", reviewed=True, **EN)
        edits = {key: r.LocalEdit("en", local, baseline, review_intent=True)}
        before = deepcopy(([source], [concurrent], edits))
        result = r.reconcile([source], [concurrent], edits, **EN)[key]
        self.assertEqual(result.status, "conflict")
        self.assertEqual(result.effective, local)
        self.assertEqual(result.public, concurrent)
        self.assertEqual(result.original.baseline, baseline)
        self.assertFalse(result.eligible)
        self.assertEqual(([source], [concurrent], edits), before)
        result.effective["text"]["one"] = "mutated copy"
        self.assertEqual(([source], [concurrent], edits), before)
        reordered = dict(local, variables=["x", "n"], text=dict(reversed(list(local["text"].items()))))
        equal = r.reconcile([source], [reordered], edits, **EN)[key]
        self.assertEqual(equal.status, "public")
        self.assertIsNone(equal.remaining)
        self.assertEqual(equal.effective, reordered)
        model.encode([equal.effective], **EN)

    def test_metadata_and_explicit_review_decisions(self):
        from tools.puzzle_editor import translation_reconciliation as r

        source = model.title("help", "Hilfe")
        key = source["key"]
        unchecked = model.translation(source, "Help", "manual", **EN)
        checked = model.translation(source, "Help", "manual", reviewed=True, **EN)
        illustrated = model.translation(source, "Help", "manual", reviewed=True, illustrated=True, **EN)
        old_art = dict(checked, image="0" * 64)
        # A stale snapshot with equal wording cannot roll back current review or artwork.
        edits = {key: r.LocalEdit("en", old_art, unchecked)}
        followed = r.reconcile([source], [illustrated], edits, **EN)[key]
        self.assertEqual(followed.effective, illustrated)
        self.assertEqual(followed.status, "public")
        self.assertIsNone(followed.remaining)
        # An explicit review, even with no wording changes, is local intent.
        intentional = {key: r.LocalEdit("en", checked, unchecked, review_intent=True)}
        local = r.reconcile([source], [unchecked], intentional, **EN)[key]
        self.assertTrue(local.eligible)
        self.assertEqual(local.effective, checked)
        agreed = r.reconcile([source], [illustrated], intentional, **EN)[key]
        self.assertEqual(agreed.effective, illustrated)
        self.assertIsNone(agreed.remaining)
        # The public row gained review/artwork while the local user expressly removed review.
        unreview = {key: r.LocalEdit("en", unchecked, checked, review_intent=True)}
        conflict = r.reconcile([source], [illustrated], unreview, **EN)[key]
        self.assertEqual(conflict.status, "conflict")
        self.assertFalse(conflict.eligible)
        self.assertEqual(conflict.effective, unchecked)
        self.assertEqual(conflict.public, illustrated)
        self.assertIsNone(r.resolve(conflict, "public"))
        # Unproven v1 metadata differences stay recoverable and unclassified.
        legacy = r.legacy_edits([unchecked], **EN)
        unknown = r.reconcile([source], [illustrated], legacy, **EN)[key]
        self.assertEqual(unknown.status, "unresolved")
        self.assertEqual(unknown.original.local, unchecked)
        self.assertFalse(unknown.eligible)
        kept = r.resolve(unknown, "local")
        classified = r.reconcile([source], [illustrated], {key: kept}, **EN)[key]
        self.assertEqual(classified.status, "local")
        self.assertEqual(classified.effective, unchecked)
        self.assertFalse(classified.eligible)
        # With v1 no authorship can be inferred even from metadata-only differences.
        art_only = r.reconcile([source], [illustrated], r.legacy_edits([checked], **EN), **EN)[key]
        chosen_art = r.resolve(art_only, "local")
        self.assertEqual(r.reconcile([source], [illustrated], {key: chosen_art}, **EN)[key].effective,
                         checked)

    def test_locale_and_whole_value_binding(self):
        from tools.puzzle_editor import translation_reconciliation as r

        source = model.category("demo", "Beispiel")
        key = source["key"]
        en = model.translation(source, "English", "manual", reviewed=True, **EN)
        ja = model.translation(source, "日本語", "manual", reviewed=True, **JA)
        change = {key: r.LocalEdit("en", en, None, review_intent=True)}
        english = r.reconcile([source], [], change, **EN)[key]
        japanese = r.reconcile([source], [ja], {}, **JA)[key]
        self.assertEqual((english.effective, english.status, english.eligible), (en, "local", True))
        self.assertEqual((japanese.effective, japanese.status, japanese.eligible), (ja, "public", False))
        with self.assertRaisesRegex(ValueError, "invalid local edit"):
            r.reconcile([source], [ja], change, **JA)
        # Equal literal text in another source version cannot stand in for that version.
        older = model.translation(dict(source, text="Alt"), "English", "manual", reviewed=True, **EN)
        unknown = r.reconcile([source], [en], r.legacy_edits([older], **EN), **EN)[key]
        self.assertEqual(unknown.status, "unresolved")
        self.assertTrue(unknown.source_status["stale"])
        self.assertEqual(unknown.original.local, older)
        self.assertFalse(unknown.eligible)
