"""Small synthetic PLAN-WEB regressions. Real report and Firefox checks are review evidence."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.plan_web import model, publication
from tools.plan_web.__main__ import build


class EditorialTest(unittest.TestCase):
    def test_candidate_markdown_and_binding(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            source = root / model.IDEAS
            source.parent.mkdir(parents=True)
            template = """# Ideen

## Testbereich

<!-- category: essbar -->

| ID | Motiv | Rastergröße | Typ | Zusätzlicher Motivhinweis |
| --- | --- | --- | --- | --- |
| idee-tasse | Tasse | 20 × 21 | farbig | {hint} |
"""
            hint = r'<img src=bad onerror=alert(1)> \| Henkel'
            source.write_text(template.format(hint=hint))
            row = model.read_candidates(root, {"essbar"})["idee-tasse"]
            self.assertEqual(row["hint"], hint.replace(r"\|", "|"))
            self.assertIsNone(row["difficulty"])
            source.write_text(template.format(hint="Andere Silhouette"))
            edited = model.read_candidates(root, {"essbar"})["idee-tasse"]
            self.assertNotEqual(row["basis"], edited["basis"])
            with self.assertRaisesRegex(ValueError, "Unbekannte Kategorie"):
                model.read_candidates(root, {"sonstige"})
            source.write_text(template.format(hint=hint) + template.splitlines()[-1].format(hint=hint) + "\n")
            with self.assertRaisesRegex(ValueError, "doppelte Kandidaten-ID"):
                model.read_candidates(root, {"essbar"})

    def test_stale_and_invalid_are_distinct(self):
        basis = model.digest("motiv")
        chapters = {"nord": model.digest("nord"), "sued": model.digest("sued")}
        review = dict(basis=basis, chapter_basis={"nord": chapters["nord"]}, outcome="assessed",
                      note=None, matches=[dict(chapter="nord", strength="passend", reason="Begründung")], preferred="nord")
        self.assertEqual(model.assessment(review, "p1", basis, chapters)["status"], "assessed")
        self.assertEqual(model.assessment(review, "p1", basis, chapters | {"sued": model.digest("neu")})["status"], "assessed")
        self.assertEqual(model.assessment(review, "p1", basis, chapters | {"nord": model.digest("neu")})["status"], "stale")
        self.assertEqual(model.assessment(review, "p1", model.digest("neu"), chapters)["status"], "stale")
        with self.assertRaisesRegex(ValueError, "Unbekanntes oder doppeltes Kapitel"):
            model.assessment(review, "p1", basis, {"sued": chapters["sued"]})
        with self.assertRaisesRegex(ValueError, "Vormerkung ohne Beziehung"):
            model.assessment(review | {"preferred": "sued"}, "p1", basis, chapters)
        rows = {"p1": {"basis": basis}}
        model.annotate(rows, {}, chapters, "puzzles")
        self.assertEqual(rows["p1"]["assessment"]["status"], "unreviewed")
        with self.assertRaisesRegex(ValueError, "Unbekannte Kennungen"):
            model.annotate(rows, {"foreign": review}, chapters, "puzzles")

    def test_explicit_link(self):
        basis = model.digest("a")
        puzzle = {"id": "p1", "name": "Name", "basis": basis}
        idea = {"id": "i1", "name": "Name", "basis": basis}
        model.link_produced({"p1": puzzle}, {"i1": idea}, {})
        self.assertIsNone(idea["produced"])
        link = {"puzzle_id": "p1", "reason": "Redaktionelle Entscheidung", "candidate_basis": basis, "puzzle_basis": basis}
        model.link_produced({"p1": puzzle}, {"i1": idea}, {"i1": link})
        self.assertEqual(idea["produced"]["id"], "p1")
        self.assertFalse(idea["produced"]["stale"])
        model.link_produced({"p1": puzzle | {"basis": model.digest("neu")}}, {"i1": idea}, {"i1": link})
        self.assertTrue(idea["produced"]["stale"])
        with self.assertRaisesRegex(ValueError, "unbekanntem Rätsel"):
            model.link_produced({}, {"i1": idea}, {"i1": link})

    def test_javascript_filters_and_counts(self):
        subprocess.run(["node", str(Path(__file__).parent / "plan_web/report-test.mjs")], check=True)


class PublicationTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name)
        self.root = self.work / "isolated"
        self.root.mkdir()

    def fixture(self, run, *, kind="main", corrupt=False):
        snapshot = {"kind": kind, "commit": "a" * 40, "runNumber": run, "runAttempt": 1,
                    "generatedAt": "2026-01-01T10:00:00+00:00"}
        images = {"images/pz-tasse.png": b"synthetic"}
        data = {"puzzles": [{"preview": "images/pz-tasse.png"}]}
        source = self.work / f"report-{run}"
        with patch("tools.plan_web.model.compile_data", return_value=(data, images)):
            build(Path(__file__).resolve().parents[1], source, snapshot)
        archive = self.work / f"publish-{run}.zip"
        if corrupt:
            (source / "images/pz-tasse.png").write_bytes(b"other snapshot")
        with ZipFile(archive, "x") as output:
            for path in source.rglob("*"):
                if path.is_file():
                    output.write(path, path.relative_to(source).as_posix())
        return archive

    def publish(self, archive):
        return publication.activate(self.root, archive, publication.sha256(archive))

    @unittest.skipUnless(__import__("os").name == "posix", "Die Zielaktivierung verwendet POSIX-Dateisperren")
    def test_concurrent_failed_and_preview_do_not_displace_current(self):
        first, later = self.fixture(1), self.fixture(2)
        with ThreadPoolExecutor(2) as pool:
            older = pool.submit(self.publish, first)
            newer = pool.submit(self.publish, later)
            current = newer.result()
            try:
                older.result()
            except ValueError as error:
                self.assertIn("jüngerer Lauf", str(error))
        index = self.root / "index.html"
        previous = index.read_bytes()
        self.assertEqual(publication.active_identifier(index), current)
        target = self.root / "snapshots" / current
        self.assertEqual((target / "images/pz-tasse.png").read_bytes(), b"synthetic")
        with self.assertRaisesRegex(ValueError, "jüngerer Lauf"):
            self.publish(first)
        with self.assertRaisesRegex(ValueError, "Dateibindung"):
            self.publish(self.fixture(3, corrupt=True))
        with self.assertRaisesRegex(ValueError, "Main-Auswertungen"):
            self.publish(self.fixture(4, kind="preview"))
        self.assertEqual(index.read_bytes(), previous)
        self.assertFalse(list(self.root.glob(".plan-web-*")))
