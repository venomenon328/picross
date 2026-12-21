"""Small synthetic desks, independent of the growing puzzle stock."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from tools import motif_info as info

A, B, C = "pz-a", "pz-b", "pz-c"
STORY = dict(kind="fiction", text="Öl 🌙\n\n夢", sources=[], exception="Kurzform für die Pointe")
FACT = dict(kind="fact", text="Wort " * 50,
            sources=[dict(title="Quelle", locator="S. 42", claim="Beobachtung")], exception=None)


class Editorial(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "desk.db"
        self.stock = {}
        for key in (A, B, C):
            (self.root / key).write_bytes(key.encode())
            self.stock[key] = dict(id=key, name="Gleich", category_id="test", category="Test",
                                   revision=1, image=info.current_content.ref(key, key.encode()))
        self.errors = {}
        self.enterContext(patch.object(info, "inventory", return_value=(self.stock, self.errors)))
        self.db = self.enterContext(info.session(self.path))
        self.desk = info.Desk(self.db, self.root)

    def answer(self):
        answer = self.desk.request([A, B, C])["response"]
        for row in answer["rows"]:
            row["draft"] = deepcopy(STORY)
        return answer

    def approve(self, key):
        self.desk.review(key, self.desk.show(key)["revision"])

    def test_partial(self):
        response = self.answer()
        response["rows"].pop()
        response["rows"].extend([response["rows"][1], {"id": "pz-other"}, None])
        result = self.desk.receive(response)
        self.assertEqual(result["proposed"], [A])
        for reason in ("duplicate", "foreign", "missing", "invalid"):
            self.assertIn(reason, str(result["issues"]))
        self.assertEqual(self.desk.report(state="proposed")[0]["id"], A)
        self.assertEqual(self.desk.export()[0]["player"], [])
        self.desk.discard(A)
        self.assertEqual(self.desk.status(A), "missing")
        self.assertFalse(self.desk.receive(response)["proposed"])

    def test_protection(self):
        response = self.answer()
        response["rows"][2]["reviewed"] = True
        self.desk.edit(B, FACT)
        self.assertEqual(self.desk.receive(response)["proposed"], [A])
        self.desk.receive(response)
        self.assertEqual(len(self.desk.history[A]), 1)
        self.assertEqual(self.desk.latest(B)["draft"], FACT)
        self.approve(A)
        self.assertFalse(self.desk.receive(response)["proposed"])
        self.assertFalse(self.desk.receive(self.answer())["proposed"].count(A))
        self.assertEqual(self.desk.status(A), "reviewed")
        self.assertEqual(self.desk.status(C), "proposed")

    def test_sources_and_limits(self):
        for kind in ("fact", "mixed"):
            with self.assertRaises(ValueError):
                self.desk.edit(A, dict(STORY, kind=kind))
        with self.assertRaises(ValueError):
            self.desk.edit(A, dict(STORY, exception=None))
        self.desk.edit(A, STORY)
        self.approve(A)
        old = self.desk.show(A)["revision"]
        self.desk.edit(A, dict(STORY, text="Neu"))
        with self.assertRaises(ValueError):
            self.desk.review(A, old)
        self.desk.discard(A)
        self.assertEqual(self.desk.status(A), "reviewed")

    def test_transfer(self):
        self.desk.edit(A, FACT)
        self.desk.edit(B, STORY)
        self.approve(A)
        self.approve(B)
        data, skipped = self.desk.export()
        self.assertEqual(skipped, {C: "missing"})
        path = self.root / "out.json"
        path.write_bytes(info.encode(data).encode())
        self.assertEqual(info.verify(info.read(path), self.stock), data)
        self.assertNotIn("Quelle", info.encode(data["player"]))
        self.assertEqual(data["player"][1]["row"]["text"], STORY["text"])
        self.assertEqual(data["player"][0]["row"]["key"], "puzzle.pz-a.info")
        data["internal"][0]["sources"][0]["locator"] = "Andere"
        with self.assertRaises(ValueError):
            info.verify(data, self.stock)
        self.desk.edit(A, dict(FACT, sources=data["internal"][0]["sources"]))
        self.assertEqual(self.desk.export()[1][A], "edited")
        self.assertEqual(self.desk.history[A][1]["draft"], FACT)

    def test_context_and_image(self):
        response = self.answer()
        self.desk.edit(A, FACT)
        self.approve(A)
        self.stock[B]["revision"] += 1
        self.stock[A]["name"] = "Neu"
        self.assertEqual(self.desk.receive(response)["proposed"], [C])
        self.assertEqual(self.desk.export()[1][A], "conflict")
        self.approve(C)
        (self.root / C).write_bytes(b"other")
        self.assertIn(C, self.desk.export()[1])
        self.errors[B] = "Missing record"
        del self.stock[B]
        self.assertEqual(self.desk.report([B])[0]["reason"], "Missing record")

    def test_interruption(self):
        path = self.root / "resume.db"
        with info.session(path) as db:
            desk = info.Desk(db, self.root)
            desk.edit(A, STORY)
            answer = desk.request([B])["response"]
        with self.assertRaises(KeyboardInterrupt):
            with info.session(path) as db:
                info.Desk(db, self.root).edit(A, FACT)
                raise KeyboardInterrupt
        with info.session(path) as db:
            desk = info.Desk(db, self.root)
            self.assertEqual(desk.latest(A)["draft"], STORY)
            answer["rows"][0]["draft"] = FACT
            self.assertEqual(desk.receive(answer)["proposed"], [B])


class Inventory(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.enterContext(info.session(self.root / "desk.db"))
        categories = [dict(id="test", name="Test", order=1)]
        self.write(info.categories.PATH, info.encode(dict(
            format=info.categories.FORMAT, categories=categories)).encode())
        fixture = info.ROOT / "tests/puzzle_production/fixtures/catalog/ci-record.json"
        template = fixture.read_text(encoding="utf-8")
        rows = []
        for key in (A, B):
            record = json.loads(template.replace("pz-synthetic", key))["record"]
            image = record["reveal"]["asset"]["file"]
            self.write(image, key.encode())
            record["reveal"]["asset"] = info.current_content.ref(image, key.encode())
            if key == A:
                record["background"] = dict(status="selected", image_revision=1,
                    asset=info.current_content.ref(f"game/art/backgrounds/{key}.png", b"background"))
                self.record = record
            self.write(info.puzzle_record.path(key), info.puzzle_record.encode(record))
            rows.append(info.puzzle_record.runtime_row(record))
        runtime = dict(format=info.current_content.RUNTIME_FORMAT, categories=categories, entries=rows)
        self.write(info.current_content.RUNTIME, info.encode(runtime).encode())

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def test_pe_overview_same_names_hidden_id_and_filter_intersection(self):
        import subprocess
        from tools.puzzle_editor import notes

        runtime = json.loads((self.root/info.current_content.RUNTIME).read_bytes())
        for entry in runtime["entries"]:
            key = entry["id"]
            path = info.puzzle_record.path(key)
            record = json.loads((self.root/path).read_bytes())
            record.update(name="Gleich", visible=key == B)
            self.write(path, info.puzzle_record.encode(record))
            entry.update(info.puzzle_record.runtime_row(record))
        self.write(info.current_content.RUNTIME, info.encode(runtime).encode())
        work = info.Desk(self.db, self.root)
        work.edit(A, STORY)
        with patch.object(info.current_content, "bound", side_effect=AssertionError("image scan")):
            rows = notes.overview(self.root, None, self.db, None, None)["rows"]
        self.assertEqual([(r["id"], r["hidden"]) for r in rows], [(A, True), (B, False)])
        script = (info.ROOT/"tools/puzzle_editor/ui/notes.js").read_text(encoding="utf-8")
        subprocess.run(["node", "-e", script + """
const rows = JSON.parse(process.argv[1]);
const ok = r => matchesNote(r, 'GLEICH', 'no', ['draft', 'check']);
if (!ok(rows[0]) || ok(rows[1]) || matchesNote(rows[0], '', 'yes', [])) process.exit(1);
rows[0].language = {stale:true};
if (!matchesNote(rows[0], 'pz-a', '', ['draft','stale']) ||
    matchesNote(rows[0], '', '', ['missing','stale'])) process.exit(1);
""", json.dumps(rows)], check=True)

    def test_build_uses_current_approved_hidden_record_only(self):
        from tools import i18n_info as build, i18n_model as model

        policy = dict(locale="en", forms=["one", "other"])
        runtime = json.loads((self.root / info.current_content.RUNTIME).read_bytes())
        self.record["visible"] = False
        note = model.puzzle(A, self.record["name"], STORY["text"])[1]
        orphan = model.puzzle(C, "Other", "Other")[1]
        translated = model.translation(note, "Literal {x} 🌙", "manual", reviewed=True, **policy)
        target = model.encode([translated, model.translation(orphan, "Retired", "manual",
                                                             reviewed=True, **policy)], **policy)
        self.write(build.TARGET, target)
        for locale in ("en-US", "es-ES"):
            self.write(f"content/i18n/{locale}.json", model.encode([], locale=locale, forms=policy["forms"]))

        def publish(draft):
            player, internal = info.package(info.puzzle_record.context(self.record, dict(format=info.categories.FORMAT, categories=runtime["categories"])), draft)
            self.record.update(format=info.puzzle_record.INFO_FORMAT, info=dict(player=player, internal=internal))
            self.write(info.puzzle_record.path(A), info.puzzle_record.encode(self.record))
            runtime["entries"][0] = info.puzzle_record.runtime_row(self.record)
            self.write(info.current_content.RUNTIME, info.encode(runtime).encode())

        def rows(pair):
            return [json.loads(pair[k])["overrides"] for k in ("de", "en")]

        self.assertEqual(rows(build.project(self.root)), [{}, {}])
        publish(STORY)
        pair = build.project(self.root)
        version = model.version(note)
        self.assertEqual(rows(pair), [{A: dict(source=version, text=STORY["text"])},
                                     {A: dict(source=version, text=translated["text"])}])
        publish(dict(STORY, exception="INTERNAL"))
        self.assertEqual(build.project(self.root), pair)
        self.write(build.TARGET, model.encode([dict(translated, review=None)], **policy))
        self.assertEqual(rows(build.project(self.root))[1], {})
        self.write(build.TARGET, target)
        publish(dict(STORY, text="Geändert"))
        de, en = rows(build.project(self.root))
        self.assertEqual((de[A]["text"], en), ("Geändert", {}))
        self.assertEqual((self.root / build.TARGET).read_bytes(), target)
        self.record["name"] += "!"
        self.write(info.puzzle_record.path(A), info.puzzle_record.encode(self.record))
        with self.assertRaises(ValueError):
            build.project(self.root)
        runtime["entries"][0] = info.puzzle_record.runtime_row(self.record)
        self.write(info.current_content.RUNTIME, info.encode(runtime).encode())
        self.assertEqual(rows(build.project(self.root)), [{}, {}])
        self.write(build.TARGET, b"\xff")
        with self.assertRaisesRegex(ValueError, "en.json"):
            build.project(self.root)

    def test_invalid_path_is_local_to_one_record(self):
        self.assertEqual(set(info.inventory(self.root)[0]), {A, B})
        reveal = self.record["reveal"]
        paths = {"reveal.asset": reveal["asset"], "definition": self.record["definition"],
                 "background.asset": self.record["background"]["asset"]}
        for index, profile in enumerate(reveal["catalog"]["profiles"]):
            paths[f"reveal.catalog.profiles[{index}].asset"] = profile["asset"]
        for field, asset in paths.items():
            with self.subTest(field=field), patch.dict(asset, file=None):
                self.write(info.puzzle_record.path(A), info.puzzle_record.encode(self.record))
                desk = info.Desk(self.db, self.root)
                reason = f"Invalid {field}.file"
                self.assertEqual(desk.report(state="error"),
                                 [dict(id=A, status="error", context=None, reason=reason)])
                desk.edit(B, STORY)
                desk.review(B, desk.show(B)["revision"])
                data, omitted = desk.export()
                self.assertEqual(omitted, {A: reason})
                self.assertEqual([row["id"] for row in data["player"]], [B])

    def test_missing_extra_and_mismatched_record(self):
        self.record["name"] = "Changed"
        self.write(info.puzzle_record.path(A), info.puzzle_record.encode(self.record))
        (self.root / info.puzzle_record.path(B)).rename(self.root / info.puzzle_record.path(C))
        stock, errors = info.inventory(self.root)
        self.assertFalse(stock)
        self.assertEqual(set(errors), {A, B, C})
        self.assertIn("differs", errors[A])
        self.assertIn("Missing", errors[B])
        self.assertIn("absent", errors[C])
