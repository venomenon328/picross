"""Small synthetic editing sessions, independent of production data."""
import json
import unittest
from unittest.mock import patch

if __package__:
    from . import i18n_edit as edit, i18n_model as m
else:
    import i18n_edit as edit
    import i18n_model as m

JA = dict(locale="ja", forms=["other"])
PAGE = m.ui("ui.demo.page", "Blatt {number}", "Page", variables=["number"],
            location="private.gd", hint="Short")
COUNT = m.ui("ui.demo.count", {"one": "{n} Teil", "other": "{n} Teile"},
             "Total", variables=["n"], plural="n")
TITLE = m.title("help", "Hilfe")
NAME, INFO = m.puzzle("pz-a", "Kō", "Eins.\n\nZwei.")
TWIN, EMPTY = m.puzzle("pz-b", "Kō")
PAGE_TEXT = "{number}ページ"


def stock(sources, *targets):
    return edit.Stock(m.encode(sources, locale="de"), m.encode(list(targets), **JA), **JA)


def reply(job, values):
    doc = json.loads(job.template())
    for row in doc["entries"]:
        row["text"] = values[row["key"]]
    doc["entries"].reverse()
    return m._bytes(doc)


def choose(row, confirm=False, review=False):
    return dict(accept=row["accept"], confirm=row["confirm"] if confirm else None,
                review=row["review"] if review else None)


class EditTests(unittest.TestCase):
    def test_mixed_selection_and_full_reply_up_to_150(self):
        rows = [m.puzzle(f"pz-n{i}", str(i))[0] for i in range(149)] + [PAGE, TITLE]
        data = stock(rows)
        inventory, _ = data.inventory()
        keys = list(inventory)
        jobs = list(edit.exact_groups(data, inventory, keys, 150, False, None, lambda job: True))
        self.assertEqual([len(part) for _, part in jobs], [150, 1])
        job, part = jobs[0]
        self.assertIn(PAGE["key"], part)
        result = job.preview(data, reply(job, {key: PAGE_TEXT if key == PAGE["key"] else "Test" for key in part}))
        self.assertEqual(set(result), set(part))
        with self.assertRaises(ValueError):
            list(edit.exact_groups(data, inventory, keys, 151, False, None, lambda job: True))

    def test_roundtrip(self):
        data = stock([PAGE, COUNT, NAME, TWIN, INFO])
        job, = data.groups()
        prompt = json.loads(job.prompt("Kō = Kō"))
        self.assertEqual(prompt["reply"], json.loads(job.template()))
        self.assertNotIn(b"private.gd", job.prompt())
        page, count, name, twin, info = [r["key"] for r in [PAGE, COUNT, NAME, TWIN, INFO]]
        raw = reply(job, {page: PAGE_TEXT, count: {"other": "{n}個"}, name: "Kō",
                          twin: "Kō", info: "一。\n\n二。"})
        manual = job.preview(data, raw, origin="manual")
        self.assertEqual(manual[page]["after"]["origin"], "manual")
        hand = job.apply(data, raw, {page: choose(manual[page])}, origin="manual")
        self.assertEqual(m.decode(hand, **JA)[0]["text"], PAGE_TEXT)
        edits = {name: "こう", page: PAGE_TEXT}
        view = job.preview(data, raw, edits=edits)
        self.assertEqual(view[count]["changed_forms"], ["other"])
        self.assertEqual(job.apply(data, raw, {}), data.target)
        result = job.apply(data, raw, {k: choose(view[k]) for k in view if k != twin}, edits=edits)
        saved = edit.Stock(data.german, result, **JA)
        rows, _ = saved.inventory()
        self.assertEqual(rows[info]["target"]["text"], "一。\n\n二。")
        self.assertEqual(rows[page]["target"]["origin"], "ai")
        self.assertEqual(rows[name]["target"]["origin"], "manual")
        self.assertTrue(rows[twin]["status"]["missing"])
        self.assertTrue(all(rows[k]["status"]["unchecked"] for k in view if k != twin))
        with self.assertRaisesRegex(ValueError, "target changed"):
            job.preview(saved, raw)

    def test_selection(self):
        old = m.translation(PAGE, PAGE_TEXT, "manual", **JA)
        retired = m.translation(NAME, "Kō", "manual", **JA)
        data = stock([EMPTY, COUNT, dict(PAGE, hint="New")], old, retired)
        rows, gone = data.inventory()
        self.assertEqual(gone, [NAME["key"]])
        self.assertTrue(rows[EMPTY["key"]]["status"]["missing_source"])
        self.assertEqual(len(data.groups(size=1)), 2)
        for filters in (dict(stale=True), dict(unchecked=True), dict(stale=True, unchecked=True)):
            job, = data.groups(area="ui.demo", **filters)
            self.assertEqual(json.loads(job.template())["entries"][0]["key"], PAGE["key"])
        self.assertEqual(len(data.groups(missing=True)), 1)
        self.assertFalse(data.groups(area="puzzle", include_reviewed=True))
        self.assertNotIn(b"K\xc5\x8d", job.prompt())
        self.assertNotIn(PAGE_TEXT.encode(), job.prompt())

    def test_explicit_decisions(self):
        key = TITLE["key"]
        old = m.translation(TITLE, "案内", "manual", reviewed=True, illustrated=True, **JA)
        data = stock([TITLE], old)
        self.assertEqual(data.groups(), [])
        job, = data.groups(include_reviewed=True)
        same = reply(job, {key: old["text"]})
        change = job.preview(data, same)[key]
        self.assertEqual(job.apply(data, same, {key: choose(change)}), data.target)
        for source in (TITLE, dict(TITLE, text="Anleitung")):
            data = stock([source], old)
            job, = data.groups(include_reviewed=True)
            raw, view = job.direct(data, "ヘルプ")
            proposal = view[key]
            self.assertEqual(proposal["resulting_status"]["image"], "stale")
            self.assertTrue(proposal["resulting_status"]["unchecked"])
            with self.assertRaisesRegex(ValueError, "confirm"):
                job.apply(data, raw, {key: choose(proposal)}, origin="manual")
            choice = choose(proposal, confirm=True, review=True)
            with self.assertRaisesRegex(ValueError, "accept"):
                job.apply(data, raw, {key: choice}, edits={key: "別"}, origin="manual")
            approved = job.apply(data, raw, {key: choice}, origin="manual")
            status = edit.Stock(data.german, approved, **JA).inventory()[0][key]["status"]
            self.assertTrue(status["text_ready"])
            self.assertFalse(status["ready"])
        raw, view = job.direct(data, old["text"])
        self.assertIsNotNone(view[key]["confirm"])
        self.assertEqual(view[key]["resulting_status"]["image"], "current")
        rebound = job.apply(data, raw, {key: choose(view[key], confirm=True)}, origin="manual")
        current = edit.Stock(data.german, rebound, **JA)
        job, = current.groups()
        raw, view = job.direct(current, old["text"])
        checked = job.apply(current, raw, {key: choose(view[key], review=True)}, origin="manual")
        row = edit.Stock(data.german, checked, **JA).inventory()[0][key]
        self.assertTrue(row["status"]["text_ready"])
        self.assertEqual(row["status"]["image"], "current")
        self.assertFalse(row["status"]["ready"])  # no artwork in the draft
        self.assertEqual(row["target"]["origin"], "manual")

    def test_invalid_batch(self):
        data = stock([PAGE, COUNT])
        job, = data.groups()
        raw = reply(job, {PAGE["key"]: PAGE_TEXT, COUNT["key"]: {"other": "{n}個"}})
        doc = json.loads(raw)
        first, last = doc["entries"]
        bad = [dict(doc, **{k: "bad"}) for k in ("job", "format", "locale")]
        bad.extend([dict(doc, entries=entries) for entries in ([first], [first, first], None)])
        for fields in (dict(key="unknown"), dict(source="bad"), dict(review=True),
                       dict(image=None), dict(text={}), dict(text={"other": "{m}"}),
                       dict(text={"other": "{n}\r"}), dict(text={"other": "{n}{n}"})):
            bad.append(dict(doc, entries=[first, dict(last, **fields)]))
        for value in [m._bytes(d) for d in bad] + [
                raw.replace(b'"other":', b'"other":"x","other":'), b"\xff", raw + b"{}"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                job.apply(data, value, {})
        self.assertEqual(data.target, m.encode([], **JA))

    def test_concurrent_changes_and_output_limit(self):
        key = PAGE["key"]
        data = stock([PAGE, TITLE])
        job, = data.groups(key=key)
        raw, view = job.direct(data, PAGE_TEXT)
        decision = {key: choose(view[key])}
        other = m.translation(TITLE, "案内", "manual", **JA)
        retired = m.translation(NAME, "Kō", "ai", **JA)
        fresh = stock([PAGE, TITLE], other, retired)
        result = job.apply(fresh, raw, decision, origin="manual")
        self.assertEqual(m.decode(result, **JA)[:2], [other, retired])
        with patch.object(m, "LIMIT", len(result) - 1), self.assertRaisesRegex(ValueError, "16 MiB"):
            job.apply(fresh, raw, decision, origin="manual")
        self.assertEqual(fresh.target, m.encode([other, retired], **JA))
        for conflict in (stock([dict(PAGE, context="Other")]), stock([]),
                         stock([PAGE], view[key]["after"])):
            with self.assertRaisesRegex(ValueError, "changed"):
                job.apply(conflict, raw, decision, origin="manual")
        current = stock([PAGE], view[key]["after"])
        job, = current.groups()
        raw, view = job.direct(current, "ページ {number}")
        for text, reviewed in ((PAGE_TEXT, True), ("第{number}頁", False)):
            changed = stock([PAGE], m.translation(PAGE, text, "manual", reviewed=reviewed, **JA))
            with self.assertRaisesRegex(ValueError, "target changed"):
                job.apply(changed, raw, {key: choose(view[key])}, origin="manual")

    def test_exact_groups_reject_ineligible_and_pack_full_escaped_replies(self):
        from tools.puzzle_editor import translation_batch as batch

        data = stock([PAGE, NAME, TWIN, EMPTY, TITLE],
                     m.translation(TITLE, "Guide", "manual", reviewed=True, **JA))
        rows = data.inventory()[0]
        keys = [NAME["key"], TWIN["key"]]
        for bad in ([], keys * 2, ["unknown"], [EMPTY["key"]], [TITLE["key"]]):
            with self.assertRaises(ValueError):
                batch.pack(data, rows, bad, 10, False, None)
        groups = batch.pack(data, rows, keys[::-1], 100, False, "用語")
        job, group = next(iter(groups.items()))
        self.assertEqual(group["keys"], keys)
        limit = group["estimate"]
        for delta, count in ((-1, 2), (0, 1), (1, 1)):
            with patch.object(batch, "POST", limit + delta):
                self.assertEqual(len(batch.pack(data, rows, keys, 2, False, None)), count)
        with patch.object(batch, "POST", 10), self.assertRaisesRegex(ValueError, NAME["key"]):
            batch.pack(data, rows, keys, 2, False, None)
        with patch.object(batch.model, "LIMIT", 100), self.assertRaisesRegex(ValueError, NAME["key"]):
            batch.pack(data, rows, keys, 2, False, "X" * 100)
