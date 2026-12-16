"""Small synthetic desks, independent of the growing puzzle stock."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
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
    def test_missing_extra_and_mismatched_record(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            directory = root / info.puzzle_record.DIRECTORY
            directory.mkdir(parents=True)
            for key in (A, C):
                (directory / (key + ".json")).write_bytes(b"{}")
            rows = [{"id": A}, {"id": B}]
            with (patch.object(info.categories, "validate"),
                  patch.object(info.catalog_io, "read", return_value=b"{}"),
                  patch.object(info.catalog_io, "json_bytes", return_value=dict(entries=rows, categories=[])),
                  patch.object(info.puzzle_catalog, "validate_runtime"),
                  patch.object(info.puzzle_record, "decode", return_value={}),
                  patch.object(info.puzzle_record, "runtime_row", return_value={"id": C})):
                stock, errors = info.inventory(root)
            self.assertFalse(stock)
            self.assertEqual(set(errors), {A, B, C})
            self.assertIn("differs", errors[A])
            self.assertIn("Missing", errors[B])
            self.assertIn("absent", errors[C])
