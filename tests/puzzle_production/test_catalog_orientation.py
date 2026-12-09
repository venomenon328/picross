"""Sole orientation-v2 method, compact stored form and the bounded 0.4 reader."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.puzzle_production.current_fixtures import checkout, default_record, fingerprints, make
from tests.puzzle_production.legacy_fixtures import difficulty as legacy_difficulty, register_legacy
from tools.puzzle_production import (catalog_analysis as analysis, catalog_integration as core, catalog_legacy as legacy,
                                     catalog_io as io, catalog_transaction as tx,
                                     catalog_metadata as metadata, catalog_method as method, catalog_orientation as orientation,
                                     catalog_rating as rating, content_registry as registry, current_rating, puzzle_record)
from tools.puzzle_production.contract import InvalidInput, canonical_bytes, digest
from tools.puzzle_production.difficulty_preview_rating import scores

ROOT = Path(__file__).resolve().parents[2]
# The verified paired-line synthetic case from test_paired.MONO, as a runtime matrix.
PAIRED = [[0, 0, 0, 0], [0, 0, 0, 0], [0, 1, 1, 0], [1, 0, 0, 1]]


def rehash(value, field):
    value = deepcopy(value)
    value.pop(field)
    return {**value, field: digest(value)}


class OrientationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.root = checkout(self.work / "repo")

    def integrate(self, identifier, **options):
        source = make(self.work / identifier, identifier=identifier, **options)
        self.assertEqual(core.integrate(source, self.root, apply=True)["status"], "registered")
        return source

    def test_sole_method_and_no_fallback(self):
        self.assertEqual(method.METHODS, ("picross-difficulty-orientation-v2",))
        self.assertEqual(method.method_hash(method.NEW), "3760676f6f73b5e48ca7ae6f8ff3b0e579722279da029f86d6416fe0040f1f06")
        for old in ("picross-difficulty-0.3", "picross-difficulty-0.4", "picross-difficulty-0.5"):
            with self.subTest(old=old), self.assertRaises(InvalidInput):
                method.method_hash(old)
        with self.assertRaisesRegex(InvalidInput, "Missing production difficulty default"):
            method.current(None)
        record = method.load(self.root)
        self.assertEqual(method.current(record)["method"], method.NEW)
        default_record(self.root, method.LEGACY)
        with self.assertRaises(InvalidInput):
            method.load(self.root)
        self.assertEqual(method.load(self.root, predecessor=True)["method"], method.LEGACY)
        definition = make(self.work / "src", identifier="pz-src") / "definition.json"
        with self.assertRaises(InvalidInput):
            analysis.analyze_single(definition, self.work / "old", production_mode="mono", method="picross-difficulty-0.4")
        cli = subprocess.run([sys.executable, "-m", "tools.puzzle_production.catalog_analysis", "analyze",
                              "--input", str(definition), "--output", str(self.work / "o.json"), "--work-dir",
                              str(self.work / "w"), "--production-mode", "mono", "--method", "picross-difficulty-0.4"],
                             cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(cli.returncode, 2)

    def test_paired_case_below_l5_is_stored_projected_and_loaded(self):
        source = self.integrate("pz-paired", matrix=PAIRED, proof_profile="paired-lines-color")
        record = puzzle_record.load(self.root, "pz-paired", category_catalog=None)
        value = record["difficulty"]
        self.assertEqual(set(value), {"rating_revision", "logic_binding", "rating", "compact_analysis"})
        self.assertEqual(value["rating"]["format"], orientation.RATING_FORMAT)
        self.assertEqual(value["compact_analysis"]["metrics"]["pair_waves"], 1)
        self.assertFalse(value["compact_analysis"]["line_analysis_complete"])
        self.assertNotIn(b"trajectory", canonical_bytes(value))
        self.assertLess(value["rating"]["result"]["level"], 5)
        runtime = json.loads((self.root / "game/data/registry.json").read_bytes())
        projected = runtime["entries"][0]["difficulty"]
        self.assertEqual(projected, {"method": method.NEW, "level": "L" + str(value["rating"]["result"]["level"]),
                                     "assessment_type": "instrumented", "confidence": "medium",
                                     "plausible_range": [projected["level"]] * 2, "r4_required": True})
        registry.check_checkout(self.root)
        # Repeating the registration is not a second write.
        self.assertIn(core.integrate(source, self.root, apply=True)["status"], ("no-op", "already-registered"))

    def test_compact_form_rejects_tampering_and_stale_bindings(self):
        source = make(self.work / "input", identifier="pz-check")
        raw = (source / "definition.json").read_bytes()
        checked = orientation.analyze_single(source / "definition.json", self.work / "analysis", production_mode="mono")
        rating.validate(checked, active=False, definition_bytes=raw, production_mode="mono")
        envelope = current_rating.from_checked(checked)
        result = checked["rating"]["result"]
        cases = {
            "score": lambda v: v["rating"]["result"].update(score=[99, 1]),
            "level": lambda v: v["rating"]["result"].update(level=5),
            "metrics": lambda v: v["rating"]["result"]["metrics"].update(spans=result["metrics"]["spans"] + 1),
            "method": lambda v: v["rating"].update(method="picross-difficulty-0.4"),
            "hash": lambda v: v["rating"].update(method_hash="0" * 64),
            "bool": lambda v: v["rating"]["result"]["metrics"].update(pair_waves=False),
            "extra": lambda v: v["rating"]["result"].update(trajectory=[]),
            "status": lambda v: v["compact_analysis"].update(status="stalled"),
            "calibration": lambda v: v["rating"]["result"].update(calibration="calibrated"),
        }
        for name, change in cases.items():
            value = deepcopy(checked); change(value)
            value["rating"] = rehash(value["rating"], "rating_hash")
            value = rehash(value, "checked_hash")
            with self.subTest(name=name), self.assertRaises((InvalidInput, KeyError, TypeError)):
                rating.validate(value, active=False, definition_bytes=raw)
        with self.assertRaises(InvalidInput):
            rating.validate(checked, active=False, production_mode="color")
        changed = json.loads(raw); changed["revision"] = 2
        with self.assertRaises(InvalidInput):
            rating.validate(checked, active=False, definition_bytes=canonical_bytes(changed) + b"\n")
        for old in ("picross-checked-difficulty-v1", "picross-checked-difficulty-v2", "picross-checked-difficulty-v3"):
            with self.subTest(old=old), self.assertRaises(InvalidInput):
                rating.validate(rehash({**checked, "format": old}, "checked_hash"), active=False)
        old_envelope = rehash({**envelope, "method": legacy.METHOD_ID}, "record_hash")
        with self.assertRaises(InvalidInput):
            current_rating.validate(old_envelope)
        self.assertEqual(rating.project(envelope)["method"], method.NEW)

    def test_impossible_rehashed_metrics_fail_checked_and_record_reads(self):
        identifier = "pz-metrics"
        source = self.integrate(identifier)
        definition = source / "definition.json"
        checked = orientation.analyze_single(definition, self.work / "checked", production_mode="mono")
        raw = definition.read_bytes()
        rating.validate(checked, active=False, definition_bytes=raw)
        record = puzzle_record.load(self.root, identifier, category_catalog=None)
        record_path = self.root / puzzle_record.path(identifier)
        original = checked["compact_analysis"]["metrics"]
        self.assertEqual(original["max_line_family"], 0)
        self.assertEqual(original["pair_waves"], 0)

        narrow_metrics = {"max_line_family": 1, "narrow_waves": 1, "wave_count": 2, "spans": 2}
        cases = (
            ("strong waves", {"strong_waves": 2, "peak_strain": [0, 1], "wave_count": 2}),
            ("strong waves", {"max_line_family": 1, "strong_waves": 1}),
            ("narrow waves", {"narrow_waves": 1, "peak_strain": [1, 2]}),
            ("strain peak", {"peak_strain": [1, 2]}),
            ("strain peak", {"max_line_family": 1, "narrow_waves": 1, "peak_strain": [0, 1]}),
            ("strain peak", {**narrow_metrics, "peak_strain": [1, 100]}),
            ("wave count", {"wave_count": 10}),
            ("spans", {"spans": 10}),
            ("pair cost", {"pair_waves": 1, "max_pair_cost": 1, "strong_waves": 1, "wave_count": 2}),
        )
        for error, changes in cases:
            metrics = {**original, **changes}
            value = deepcopy(checked)
            result = value["rating"]["result"]
            result.update(metrics=metrics, **scores(metrics, result["structure"]))
            value["compact_analysis"].update(metrics=metrics, line_analysis_complete=metrics["pair_waves"] == 0)
            value["rating"] = rehash(value["rating"], "rating_hash")
            value = rehash(value, "checked_hash")
            with self.subTest(path="checked", changes=changes), self.assertRaisesRegex(InvalidInput, error):
                rating.validate(value, active=False, definition_bytes=raw)

            difficulty = {**record["difficulty"], "rating": value["rating"], "compact_analysis": value["compact_analysis"]}
            record_path.write_bytes(puzzle_record.encode({**record, "difficulty": difficulty}))
            with self.subTest(path="record", changes=changes), self.assertRaisesRegex(InvalidInput, error):
                puzzle_record.load(self.root, identifier, category_catalog=None)

        boundary = {**original, **narrow_metrics, "peak_strain": [9, 32]}
        self.assertEqual(orientation.metrics(boundary, checked["compact_analysis"]["structure"]), boundary)

    def test_registered_04_value_is_read_and_preserved_without_old_calculator(self):
        self.integrate("pz-old")
        record = register_legacy(self.root, "pz-old", level=3)
        loaded = puzzle_record.load(self.root, "pz-old", category_catalog=None)
        self.assertEqual(loaded["difficulty"], record["difficulty"])
        runtime = json.loads((self.root / "game/data/registry.json").read_bytes())
        self.assertEqual(runtime["entries"][0]["difficulty"]["method"], legacy.METHOD_ID)
        self.assertEqual(runtime["entries"][0]["difficulty"]["level"], "L3")
        registry.check_checkout(self.root)
        self.assertNotIn("sd2_rating", sys.modules)
        before = (self.root / puzzle_record.path("pz-old")).read_bytes()
        plan = metadata.plan(self.root, [{"op": "set_metadata", "id": "pz-old", "name": "Renamed"}])
        self.assertEqual(metadata.apply(self.root, plan)["status"], "updated")
        after = puzzle_record.decode((self.root / puzzle_record.path("pz-old")).read_bytes(), "pz-old")
        self.assertEqual(after["name"], "Renamed")
        self.assertEqual(canonical_bytes(after["difficulty"]), canonical_bytes(puzzle_record.decode(before, "pz-old")["difficulty"]))

    def test_catalog_preview_and_adoption_reject_invalid_bound_defaults(self):
        key = "pz-old"
        self.integrate(key)
        register_legacy(self.root, key)
        workspace = self.work / "preview"
        report = analysis.preview(self.root, workspace, "current-review", "a" * 40, ids=[key], method=method.NEW)
        default = self.root / method.PATH
        valid = default.read_bytes()
        record = json.loads(valid)
        default_record(self.root, method.LEGACY)
        cases = {
            "missing": None,
            "malformed": b"{}",
            "invalid-json": b"{",
            "wrong-method-hash": tx.content.encoded(rehash({**record, "method_hash": "0" * 64}, "record_hash")),
            "wrong-record-hash": tx.content.encoded({**record, "record_hash": "0" * 64}),
            "legacy": default.read_bytes(),
        }
        for label, raw in cases.items():
            with self.subTest(default=label):
                if raw is None:
                    default.unlink()
                else:
                    default.write_bytes(raw)
                before = fingerprints(self.root)
                output = self.work / "blocked-preview"
                with self.assertRaisesRegex(InvalidInput, "production difficulty default"):
                    analysis.preview(self.root, output, "current-review", "a" * 40, ids=[key], method=method.NEW)
                self.assertFalse(output.exists())

                # Model a preview from before this guard, with exactly these
                # default bytes bound and its verified rating inputs untouched.
                prior = deepcopy(report)
                prior["result"]["sources"][method.PATH] = io.checksum(raw)
                prior["result_hash"] = digest(prior["result"])
                (workspace / "report.json").write_bytes(tx.content.encoded(prior))
                (workspace / "report.md").write_bytes(analysis.markdown(prior).encode())
                for apply in (False, True):
                    with self.assertRaisesRegex(InvalidInput, "production difficulty default"):
                        analysis.adopt(self.root, workspace, apply=apply)
                self.assertEqual(fingerprints(self.root), before)

        (workspace / "report.json").write_bytes(tx.content.encoded(report))
        (workspace / "report.md").write_bytes(analysis.markdown(report).encode())
        default.write_bytes(tx.content.encoded(rehash({**record, "activation_hash": "1" * 64}, "record_hash")))
        before = fingerprints(self.root)
        with self.assertRaisesRegex(InvalidInput, "Checkout sources changed since preview"):
            analysis.adopt(self.root, workspace, apply=True)
        self.assertEqual(fingerprints(self.root), before)
        default.write_bytes(valid)
        self.assertEqual(analysis.adopt(self.root, workspace)["status"], "planned-adoption")
        self.assertEqual(analysis.adopt(self.root, workspace, apply=True)["status"], "adopted")
        installed = puzzle_record.load(self.root, key, category_catalog=None)
        self.assertEqual(installed["difficulty"]["rating"]["method"], method.NEW)
        before = fingerprints(self.root)
        self.assertEqual(analysis.adopt(self.root, workspace, apply=True)["status"], "no-op")
        self.assertEqual(fingerprints(self.root), before)

    def test_adoption_writer_refuses_inactive_default_and_can_recover_older_journal(self):
        key = "pz-old"
        self.integrate(key)
        register_legacy(self.root, key)
        workspace = self.work / "preview"
        analysis.preview(self.root, workspace, "current-review", "a" * 40, ids=[key])
        before = {name: raw for name, (raw, _) in fingerprints(self.root).items()}
        with self.assertRaisesRegex(RuntimeError, "Injected current catalog interruption"):
            analysis.adopt(self.root, workspace, apply=True, fail_step=4)
        lock = self.root / tx.LOCK
        journal = json.loads(lock.read_bytes())
        name = puzzle_record.path(key)
        self.assertEqual((self.root / name).read_bytes(), journal["new"][name].encode())
        self.assertEqual(registry.recover(self.root)["status"], "rolled-back")
        self.assertEqual({name: raw for name, (raw, _) in fingerprints(self.root).items()}, before)

        # A journal made by the previous writer can bind a closed 0.4
        # default. A fresh write must stop, while rollback still owns its delta.
        default_record(self.root, method.LEGACY)
        legacy_default = (self.root / method.PATH).read_bytes()
        journal["retained"][method.PATH] = io.checksum(legacy_default)
        report_name = next(n for n in journal["new"] if n.endswith("/report.json"))
        report = json.loads(journal["new"][report_name])
        report["result"]["sources"][method.PATH] = journal["retained"][method.PATH]
        report["result_hash"] = digest(report["result"])
        journal["new"][report_name] = tx.content.encoded(report).decode()
        journal["new"][report_name[:-4] + "md"] = analysis.markdown(report)
        before = fingerprints(self.root)
        with self.assertRaisesRegex(InvalidInput, "production difficulty default"):
            tx.execute(self.root, journal)
        self.assertEqual(fingerprints(self.root), before)
        lock.write_bytes(tx.content.encoded(journal))
        (self.root / name).write_bytes(journal["new"][name].encode())
        self.assertEqual(registry.recover(self.root)["status"], "rolled-back")
        self.assertEqual(registry.recover(self.root)["status"], "no-op")
        self.assertEqual({name: raw for name, (raw, _) in fingerprints(self.root).items()},
                         {name: raw for name, (raw, _) in before.items()})

    def test_04_reader_rejects_corruption_and_stale_bindings(self):
        self.integrate("pz-bad")
        path = self.root / puzzle_record.path("pz-bad")
        record = puzzle_record.decode(path.read_bytes(), "pz-bad")
        definition = (self.root / record["definition"]["file"]).read_bytes()
        good = legacy_difficulty(definition)
        puzzle_record.validate({**record, "difficulty": good}, "pz-bad", definition)
        cases = {
            "identity": lambda d: d["rating"].update(method_hash="0" * 64),
            "rating-hash": lambda d: d["rating"].update(rating_hash="0" * 64),
            "score": lambda d: d["rating"]["result"]["assessment"].update(score=[7, 1]),
            "bool": lambda d: d["compact_analysis"].update(wave_count=True),
            "extra": lambda d: d["compact_analysis"].update(extra=1),
            "geometry": lambda d: d["compact_analysis"]["structure"].update(geometric_slack=d["compact_analysis"]["structure"]["geometric_slack"] + 1),
            "status": lambda d: d["compact_analysis"].update(status="stalled", line_analysis_complete=False, deduction_complete=False),
            "binding": lambda d: d["logic_binding"].update(matrix_hash="0" * 64),
        }
        for name, change in cases.items():
            value = deepcopy(good); change(value)
            if name not in ("rating-hash",):
                value["rating"] = rehash(value["rating"], "rating_hash")
            with self.subTest(name=name), self.assertRaises((InvalidInput, KeyError, TypeError)):
                puzzle_record.validate({**record, "difficulty": value}, "pz-bad", definition)
        # A stored 0.4 value cannot be fed back as a new working rating.
        with self.assertRaises(InvalidInput):
            current_rating.validate_fields(good["rating"], good["compact_analysis"], "mono",
                                           {"id": "pz-bad", "runtime_revision": 1, "definition_sha256": record["definition"]["sha256"]},
                                           {**good["logic_binding"], "analysis_hash": good["compact_analysis"]["analysis_hash"]},
                                           definition_bytes=definition, active=False)


class ActivationTests(unittest.TestCase):
    def test_only_default_changes_and_repeat_is_noop(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            root = checkout(work / "repo")
            core.integrate(make(work / "a", identifier="pz-a"), root, apply=True)
            default_record(root, method.LEGACY)
            before = fingerprints(root)
            plan = method.plan(root, method.method_hash(method.NEW))
            self.assertEqual(method.adopt(root, plan)["status"], "activated")
            after = fingerprints(root)
            self.assertEqual({n for n in after if after[n] != before.get(n)}, {method.PATH})
            record = method.load(root)
            self.assertEqual((record["method"], record["revision"], record["activation_hash"]), (method.NEW, 2, plan["result_hash"]))
            self.assertEqual(method.adopt(root, plan)["status"], "no-op")
            self.assertEqual(after, fingerprints(root))
            with self.assertRaises(InvalidInput):
                method.plan(root, method.method_hash(method.NEW))
            registry.check_checkout(root)

    def test_activation_recovery_restores_and_repeats(self):
        with tempfile.TemporaryDirectory() as temp:
            root = checkout(Path(temp) / "repo")
            default_record(root, method.LEGACY)
            plan = method.plan(root, method.method_hash(method.NEW))
            before = fingerprints(root)
            with self.assertRaises(RuntimeError):
                method.adopt(root, plan, fail_step=2)
            self.assertEqual(registry.recover(root)["status"], "rolled-back")
            self.assertEqual({n: v[0] for n, v in fingerprints(root).items()}, {n: v[0] for n, v in before.items()})
            self.assertEqual(registry.recover(root)["status"], "no-op")


if __name__ == "__main__":
    unittest.main()
