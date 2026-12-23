"""Small synthetic PLAN-WEB regressions. Real report and Firefox checks are review evidence."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import stat
import struct
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib
from zipfile import ZipFile, ZipInfo

from tools.plan_web import model, publication, raster
from tools.plan_web.__main__ import build, campaign_rules


def background_png(height, *, color=6, width=2304, transparent_edge=False):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    channels = {0: 1, 2: 3, 6: 4}[color]
    pixels = bytes([160]) * (width * channels)
    if transparent_edge:
        pixels = b"\x00" * channels + pixels[channels:]
    rows = (b"\x00" + pixels) * height
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, color, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def chapter_png():
    return background_png(publication.CHAPTER_IMAGE_SIZE, width=publication.CHAPTER_IMAGE_SIZE, transparent_edge=True)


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

    def test_puzzle_motif_basis_survives_presentation_changes(self):
        puzzle = dict(id="pz-tasse", name="Tasse", category="haushalt", preview="old.png", width=12, height=10)
        basis = model.puzzle_basis(puzzle)
        self.assertEqual(basis, model.digest(["puzzle-motif-v2", "pz-tasse", "Tasse", "haushalt"]))
        self.assertEqual(basis, model.puzzle_basis(puzzle | {"preview": "new.png", "width": 20,
                                                               "grid": "new-grid.png", "background": "new-bg.png"}))
        for change in ({"id": "pz-kanne"}, {"name": "Kanne"}, {"category": "essen"}):
            self.assertNotEqual(basis, model.puzzle_basis(puzzle | change))

    def test_stale_and_invalid_are_distinct(self):
        basis = model.digest("motiv")
        chapters = {"nord": model.digest("nord"), "sued": model.digest("sued")}
        review = dict(basis=basis, chapter_basis={"nord": chapters["nord"]}, outcome="assessed",
                      note=None, matches=[dict(chapter="nord", strength="passend", reason="Begründung")], preferred="nord",
                      familiarity=None)
        self.assertEqual(model.assessment(review, "p1", basis, chapters)["status"], "assessed")
        self.assertEqual(model.assessment(review, "p1", basis, chapters | {"sued": model.digest("neu")})["status"], "assessed")
        self.assertEqual(model.assessment(review, "p1", basis, chapters | {"nord": model.digest("neu")})["status"], "stale")
        self.assertEqual(model.assessment(review, "p1", model.digest("neu"), chapters)["status"], "stale")
        with self.assertRaisesRegex(ValueError, "Unbekanntes oder doppeltes Kapitel"):
            model.assessment(review, "p1", basis, {"sued": chapters["sued"]})
        self.assertNotIn("preferred", model.assessment(review | {"preferred": "absent"}, "p1", basis, chapters))
        for value in ("familiar", "rare", None):
            self.assertEqual(model.assessment(review | {"familiarity": value}, "p1", basis, chapters)["familiarity"], value)
        former = {key: value for key, value in review.items() if key != "familiarity"}
        self.assertEqual(model.assessment(former, "p1", basis, chapters, former=True)["status"], "assessed")
        for value, options in ((review | {"familiarity": "open"}, {}), (former, {}), (review, {"former": True})):
            with self.assertRaisesRegex(ValueError, "p1"):
                model.assessment(value, "p1", basis, chapters, **options)
        rows = {"p1": {"basis": basis}}
        model.annotate(rows, {}, chapters, "puzzles")
        self.assertEqual(rows["p1"]["assessment"],
                         {"status": "unreviewed", "note": None, "matches": [], "familiarity": None})
        with self.assertRaisesRegex(ValueError, "Unbekannte Kennungen"):
            model.annotate(rows, {"foreign": review}, chapters, "puzzles")

    def test_plan_targets_and_former_format(self):
        chapter = dict(id="nord", name="Nord", kind="geographic", scope="Norden")
        targets = dict(regular=26, master=4, roles=dict(start=4, junction=3, way=16, goal=3, master=4),
                       miles={"1": 12, "2": 12, "3": 6})
        plan = dict(format=model.PLAN_FORMAT, targets=targets, chapters=[chapter], produced={})
        bindings = {"nord": model.digest(chapter)}
        self.assertEqual(model.chapter_data(plan), bindings)
        for change in ({"miles": {"1": 12, "2": 12, "3": 7}}, {"miles": {"1": 12, "2": 18}}, {"master": 5},
                       {"miles": {"1": 12, "2": 12, "3": True}}, {"groups": []},
                       {"roles": targets["roles"] | {"way": 17}}, {"roles": targets["roles"] | {"goal": 4, "master": 3}}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "[Zz]iel"):
                model.chapter_data(plan | {"targets": targets | change})
        former = plan | {"format": model.FORMER_PLAN_FORMAT, "targets": {"regular": 26, "master": 4, "groups": []}}
        self.assertEqual(model.chapter_data(former, former=True), bindings)
        for value, options in ((former, {}), (plan, {"former": True})):
            with self.assertRaisesRegex(ValueError, "Unbekannte Version"):
                model.chapter_data(value, **options)

    def test_report_rules_follow_the_campaign(self):
        rules = campaign_rules()
        self.assertEqual(rules["miles"], {
            "L1": {"mono": 1, "color": 1}, "L2": {"mono": 1, "color": 2}, "L3": {"mono": 2, "color": 2},
            "L4": {"mono": 3, "color": 3}, "L5": {"mono": 3, "color": 3}})
        self.assertEqual(rules["gates"], {"goal": [20, 20, 20], "master": [28, 28, 36, 36]})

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

    def fixture(self, run, *, kind="main", corrupt=False, version=publication.REPORT_FORMAT,
                status="none", height=768):
        snapshot = {"kind": kind, "commit": "a" * 40, "runNumber": run, "runAttempt": 1,
                    "generatedAt": "2026-01-01T10:00:00+00:00"}
        grid = raster.render({"palette": [{"id": 1, "color": "aabbcc"}], "solution": [[1]]},
                             "pz-tasse", width=1, height=1)
        images = {"images/pz-tasse.png": b"synthetic", "grids/pz-tasse.png": grid}
        data = {"candidates": [], "puzzles": [{"assessment": {"status": "unreviewed", "note": None, "matches": []}, "id": "pz-tasse", "preview": "images/pz-tasse.png",
                             "grid": "grids/pz-tasse.png", "difficulty": "L2", "width": 1, "height": 1}]}
        if version == publication.REPORT_FORMAT:
            data["puzzles"][0]["assessment"]["familiarity"] = None
        if version in publication.BACKGROUND_REPORT_FORMATS:
            background = {"status": status, "file": None, "width": None, "height": None}
            if status == "selected":
                path = "backgrounds/pz-tasse.png"
                background.update(file=path, width=2304, height=height)
                images[path] = background_png(height, color=2 if height == 576 else 6)
            data["puzzles"][0]["background"] = background
        elif version == publication.LEGACY_REPORT_FORMAT:
            del data["puzzles"][0]["grid"]
            del images["grids/pz-tasse.png"]
        source = self.work / f"report-{run}"
        illustrations = {}
        if version in publication.ILLUSTRATED_REPORT_FORMATS:
            data["chapters"] = [{"id": name, "name": name.title()} for name in ("nord", "sued")]
            illustrations = {name: chapter_png() for name in publication.chapter_image_names(data["chapters"])}
        if version == publication.REPORT_FORMAT:
            with (patch("tools.plan_web.model.compile_data", return_value=(data, images)),
                  patch("tools.plan_web.__main__.chapter_images", return_value=illustrations)):
                build(Path(__file__).resolve().parents[1], source, snapshot)
        else:
            source.mkdir()
            for name in publication.STATIC - {"report.json"}:
                (source / name).write_bytes(b"synthetic")
            (source / "report.json").write_bytes(publication.encode(
                data | {"format": version, "snapshot": snapshot}))
            for name, raw in (images | illustrations).items():
                target = source / name
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(raw)
            (source / publication.MANIFEST).write_bytes(
                publication.encode(publication.manifest_for(source, snapshot)))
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

    def test_historical_formats_and_closed_assessments(self):
        for run, version in enumerate((publication.LEGACY_REPORT_FORMAT, publication.V2_REPORT_FORMAT,
                                       publication.V3_REPORT_FORMAT, publication.V4_REPORT_FORMAT,
                                       publication.V5_REPORT_FORMAT, publication.REPORT_FORMAT), 1):
            with self.subTest(version=version):
                source = self.root / str(run)
                publication.extract(self.fixture(run, version=version), source)
                path = source / "report.json"
                report = publication.decode(path.read_bytes())
                review = report["puzzles"][0]["assessment"]
                if version == publication.REPORT_FORMAT:
                    self.assertEqual(report["campaign"], campaign_rules())
                    for invalid in ({"familiarity": "open"}, None):
                        report["puzzles"][0]["assessment"] = review | invalid if invalid else {
                            key: review[key] for key in ("status", "note", "matches")}
                        path.write_bytes(publication.encode(report))
                        self.rebind(source, report)
                        with self.assertRaisesRegex(ValueError, "Ungültige Beurteilung"):
                            publication.validate(source)
                    report["puzzles"][0]["assessment"] = review
                review["preferred"] = "nord"
                path.write_bytes(publication.encode(report))
                self.rebind(source, report)
                if version in publication.WRITABLE_REPORT_FORMATS:
                    with self.assertRaisesRegex(ValueError, "Ungültige Beurteilung"):
                        publication.validate(source)
                else:
                    self.assertEqual(publication.validate(source), report["snapshot"])

    def rebind(self, source, report):
        manifest = source / publication.MANIFEST
        manifest.unlink()
        manifest.write_bytes(publication.encode(publication.manifest_for(source, report["snapshot"])))

    def test_chapter_images_are_bound_by_id_and_format(self):
        source = self.root / "illustrated"
        publication.extract(self.fixture(1), source)
        path = source / "report.json"
        report = publication.decode(path.read_bytes())
        image = source / "chapter-images/nord.png"
        original = image.read_bytes()
        for variant in ("missing", "foreign", "rgb", "changed"):
            with self.subTest(variant=variant):
                if variant == "missing":
                    image.unlink()
                elif variant == "foreign":
                    image.rename(image.with_name("west.png"))
                else:
                    image.write_bytes(background_png(256, width=256, color=2) if variant == "rgb"
                                      else background_png(256, width=256))
                if variant != "changed":
                    self.rebind(source, report)
                with self.assertRaisesRegex(ValueError, "Kapitelbilder|Kapitel-PNG|Dateibindung"):
                    publication.validate(source)
                if variant == "foreign":
                    image.with_name("west.png").unlink()
                image.write_bytes(original)
                self.rebind(source, report)
        report["chapters"].append(report["chapters"][0])
        path.write_bytes(publication.encode(report))
        self.rebind(source, report)
        with self.assertRaisesRegex(ValueError, "Doppelte Kapitel-ID"):
            publication.validate(source)
        report["chapters"].pop()
        report["format"] = publication.V4_REPORT_FORMAT
        path.write_bytes(publication.encode(report))
        self.rebind(source, report)
        with self.assertRaisesRegex(ValueError, "Kapitelbilder benötigen v5"):
            publication.validate(source)

    def test_background_format_paths_framing_and_binding(self):
        for run, (status, height) in enumerate((("selected", 576), ("selected", 768),
                                                ("none", 768), ("standard", 768)), 1):
            with self.subTest(status=status, height=height):
                source = self.root / str(run)
                publication.extract(self.fixture(run, status=status, height=height), source)
                path = source / "report.json"
                report = publication.decode(path.read_bytes())
                background = report["puzzles"][0]["background"]
                if status != "selected":
                    self.assertEqual(background, dict(status=status, file=None, width=None, height=None))
                    self.assertFalse((source / "backgrounds").exists())
                    continue
                image = source / background["file"]
                original = image.read_bytes()
                foreign = image.with_name("pz-foreign.png")
                foreign.write_bytes(original)
                with self.assertRaisesRegex(ValueError, "zusätzliche Paketdateien"):
                    publication.validate(source)
                self.rebind(source, report)
                with self.assertRaisesRegex(ValueError, "nicht vollständig"):
                    publication.validate(source)
                foreign.unlink()
                for key, invalid, error in (("file", "backgrounds/pz-foreign.png", "Hintergrundreferenz"),
                                            ("height", 576 if height == 768 else 768, "Hintergrundmaße"),
                                            ("status", "none", "Hintergrundstatus")):
                    previous = background[key]
                    background[key] = invalid
                    path.write_bytes(publication.encode(report))
                    self.rebind(source, report)
                    with self.assertRaisesRegex(ValueError, error):
                        publication.validate(source)
                    background[key] = previous
                path.write_bytes(publication.encode(report))
                self.rebind(source, report)
                image.write_bytes(background_png(height, color=0 if height == 576 else 6) + b"bad")
                self.rebind(source, report)
                with self.assertRaisesRegex(ValueError, "Hintergrund-PNG"):
                    publication.validate(source)
                image.write_bytes(original)
                with self.assertRaisesRegex(ValueError, "Dateibindung"):
                    publication.validate(source)
                self.rebind(source, report)
                image.unlink()
                with self.assertRaisesRegex(ValueError, "Fehlende"):
                    publication.validate(source)
                image.write_bytes(original)
                report["format"] = publication.V3_REPORT_FORMAT
                path.write_bytes(publication.encode(report))
                self.rebind(source, report)
                with self.assertRaisesRegex(ValueError, "Hintergründe benötigen v4"):
                    publication.validate(source)

    def test_background_archive_requires_regular_entries(self):
        for number, name, mode in ((1, "backgrounds/../pz-tasse.png", stat.S_IFREG),
                                   (2, "backgrounds/pz-tasse.png", stat.S_IFLNK),
                                   (3, "chapter-images/../nord.png", stat.S_IFREG),
                                   (4, "chapter-images/nord.png", stat.S_IFLNK)):
            archive = self.work / f"invalid-{number}.zip"
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (mode | 0o644) << 16
            with ZipFile(archive, "x") as output:
                output.writestr(entry, b"report.json")
            with self.assertRaisesRegex(ValueError, "Archiveinträge|Archivdatei"):
                publication.extract(archive, self.root / "invalid")

    @unittest.skipUnless(os.name == "posix", "Die Zielaktivierung verwendet POSIX-Dateisperren")
    def test_marker_blocks_switches_in_both_directions(self):
        for run, version in enumerate((publication.V3_REPORT_FORMAT, publication.REPORT_FORMAT,
                                       publication.V3_REPORT_FORMAT), 1):
            archive = self.fixture(run, version=version)
            previous = publication.active_identifier(self.root / "index.html")
            if previous:
                self.marker.write_bytes(publication.encode({"format": "picross-plan-web-pending-v1",
                                                            "operation": {"kind": "comment_create"}}))
                with self.assertRaisesRegex(ValueError, "Schreibmerker"):
                    self.publish(archive)
                self.assertEqual(publication.active_identifier(self.root / "index.html"), previous)
                self.marker.write_bytes(publication.encode({"format": "picross-plan-web-pending-v1", "operation": None}))
            current = self.publish(archive)
            self.assertEqual(current, f"{run}-1-{'a' * 40}")

    def publish(self, archive):
        return publication.activate(self.root, archive, publication.sha256(archive), self.marker)

    @unittest.skipUnless(os.name == "posix", "Die Zielaktivierung verwendet POSIX-Dateisperren")
    def test_published_image_directories_ignore_restrictive_umask(self):
        archive = self.fixture(1, status="selected")
        previous_umask = os.umask(0o077)
        try:
            identifier = self.publish(archive)
        finally:
            os.umask(previous_umask)
        target = self.root / "snapshots" / identifier
        for name in ("images", "grids", "backgrounds", "chapter-images"):
            with self.subTest(directory=name):
                self.assertEqual((target / name).stat().st_mode & 0o777, 0o755)
                for image in (target / name).iterdir():
                    self.assertEqual(image.stat().st_mode & 0o777, 0o644)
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
