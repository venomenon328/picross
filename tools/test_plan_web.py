"""Small synthetic PLAN-WEB regressions. Real report and Firefox checks are review evidence."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib
from zipfile import ZipFile

from tools.plan_web import model, publication, raster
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
            source.write_text(template.format(hint=hint), encoding="utf-8")
            row = model.read_candidates(root, {"essbar"})["idee-tasse"]
            self.assertEqual(row["hint"], hint.replace(r"\|", "|"))
            self.assertIsNone(row["difficulty"])
            source.write_text(template.format(hint="Andere Silhouette"), encoding="utf-8")
            edited = model.read_candidates(root, {"essbar"})["idee-tasse"]
            self.assertNotEqual(row["basis"], edited["basis"])
            with self.assertRaisesRegex(ValueError, "Unbekannte Kategorie"):
                model.read_candidates(root, {"sonstige"})
            source.write_text(template.format(hint=hint) + template.splitlines()[-1].format(hint=hint) + "\n", encoding="utf-8")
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
        self.assertNotIn("preferred", model.assessment(review | {"preferred": "absent"}, "p1", basis, chapters))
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

    def test_required_inventory_difficulty(self):
        for value in (None, {}, {"rating": {"level": "L6"}}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "Bewertung: pz-tasse"):
                model.difficulty(value, "pz-tasse")

    def test_solved_grid_preserves_orientation_and_palette(self):
        for palette, solution in (
            (["112233"], [[0, 1, 0], [1, 0, 0]]),
            (["0088ff", "aa3300"], [[2, 0, 1], [1, 2, 0]]),
        ):
            with self.subTest(palette=palette):
                definition = {
                    "solution": solution,
                    "palette": [{"id": pos, "color": color} for pos, color in enumerate(palette, 1)],
                }
                raw = raster.render(definition, "pz-tasse", width=3, height=2)
                width, height = struct.unpack_from(">II", raw, 16)
                self.assertEqual((width, height), (25, 17))
                size = struct.unpack_from(">I", raw, 33)[0]
                pixels = zlib.decompress(raw[41:41 + size])
                colors = [bytes.fromhex(color) for color in ["ffffff", *palette]]
                for y, row in enumerate(solution):
                    for x, cell in enumerate(row):
                        offset = (y * 8 + 4) * (width * 3 + 1) + (x * 8 + 4) * 3 + 1
                        self.assertEqual(pixels[offset:offset + 3], colors[cell])
                self.assertEqual(pixels[1:4], bytes.fromhex("cbd9d5"))
                with self.assertRaisesRegex(ValueError, "Rasterbreite: pz-tasse"):
                    raster.render(definition, "pz-tasse", width=2, height=2)

    def test_javascript_filters_and_counts(self):
        subprocess.run(["node", str(Path(__file__).parent / "plan_web/report-test.mjs")], check=True)


class PublicationTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name)
        self.root = self.work / "isolated"
        self.root.mkdir()
        self.marker = self.work / "pending.json"
        self.marker.write_bytes(publication.encode({"format": "picross-plan-web-pending-v1", "operation": None}))

    def fixture(self, run, *, kind="main", corrupt=False):
        snapshot = {"kind": kind, "commit": "a" * 40, "runNumber": run, "runAttempt": 1,
                    "generatedAt": "2026-01-01T10:00:00+00:00"}
        grid = raster.render({"palette": [{"id": 1, "color": "aabbcc"}], "solution": [[1]]},
                             "pz-tasse", width=1, height=1)
        images = {"images/pz-tasse.png": b"synthetic", "grids/pz-tasse.png": grid}
        data = {"candidates": [], "puzzles": [{"assessment": {"status": "unreviewed", "note": None, "matches": []}, "id": "pz-tasse", "preview": "images/pz-tasse.png",
                             "grid": "grids/pz-tasse.png", "difficulty": "L2", "width": 1, "height": 1}]}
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

    def test_manifest_binds_exact_grid_and_format(self):
        source = self.root / "preview"
        publication.extract(self.fixture(1), source)
        report_file = source / "report.json"
        report = publication.decode(report_file.read_bytes())
        manifest = source / publication.MANIFEST

        def rebind():
            manifest.unlink()
            manifest.write_bytes(publication.encode(publication.manifest_for(source, report["snapshot"])))

        row = report["puzzles"][0]
        row["grid"] = row["preview"]
        report_file.write_bytes(publication.encode(report))
        rebind()
        with self.assertRaisesRegex(ValueError, "Fremde oder fehlende Bildreferenz"):
            publication.validate(source)

        row["grid"] = "grids/pz-tasse.png"
        report_file.write_bytes(publication.encode(report))
        (source / row["grid"]).write_bytes(b"not a PNG")
        rebind()
        with self.assertRaisesRegex(ValueError, "Ungültiges Raster-PNG"):
            publication.validate(source)

    def test_historical_formats_and_v3_assessments(self):
        source = self.root / "legacy"
        publication.extract(self.fixture(1), source)
        report_file = source / "report.json"
        report = publication.decode(report_file.read_bytes())
        row = report["puzzles"][0]
        row["assessment"]["preferred"] = "nord"
        for version in [publication.REPORT_FORMAT, publication.V2_REPORT_FORMAT, publication.LEGACY_REPORT_FORMAT]:
            report["format"] = version
            if version == publication.LEGACY_REPORT_FORMAT:
                (source / row.pop("grid")).unlink()
            report_file.write_bytes(publication.encode(report))
            manifest = source / publication.MANIFEST
            manifest.unlink()
            manifest.write_bytes(publication.encode(publication.manifest_for(source, report["snapshot"])))
            if version == publication.REPORT_FORMAT:
                with self.assertRaisesRegex(ValueError, "v3-Beurteilung"):
                    publication.validate(source)
            else:
                self.assertEqual(publication.validate(source), report["snapshot"])

    def publish(self, archive):
        return publication.activate(self.root, archive, publication.sha256(archive), self.marker)

    @unittest.skipUnless(os.name == "posix", "Die Zielaktivierung verwendet POSIX-Dateisperren")
    def test_published_image_directories_ignore_restrictive_umask(self):
        archive = self.fixture(1)
        previous_umask = os.umask(0o077)
        try:
            identifier = self.publish(archive)
        finally:
            os.umask(previous_umask)
        target = self.root / "snapshots" / identifier
        for name in ("images", "grids"):
            with self.subTest(directory=name):
                self.assertEqual((target / name).stat().st_mode & 0o777, 0o755)
                self.assertEqual((target / name / "pz-tasse.png").stat().st_mode & 0o777, 0o644)
        self.assertEqual(publication.active_identifier(self.root / "index.html"), identifier)
        publication.validate(target)
        self.assertFalse(list(self.root.glob(".plan-web-*")))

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
