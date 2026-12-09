"""Synthetic preview boundaries: reproducible, fail-closed and read-only inputs."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.puzzle_production.analysis_io import runtime_logic
from tools.puzzle_production.contract import (InvalidInput, InvalidProof, Puzzle,
                                              canonical_bytes, digest)
from tools.puzzle_production.difficulty_preview_analysis import analyze
from tools.puzzle_production.difficulty_preview_io import analyze_file, check_bundle
from tools.puzzle_production.sd2_contract import AnalysisBudget
from tools.puzzle_production.sd2_io import _binding


def runtime():
    # Three touching blocks of alternating colors, all positions forced.
    return {"schema": 2, "id": "synthetic-preview", "revision": 1,
            "width": 3, "height": 1,
            "palette": [{"id": 1, "color": "000000", "symbol": "A"},
                        {"id": 2, "color": "ff0000", "symbol": "B"}],
            "solution": [[1, 2, 1]],
            "rows": [[{"length": 1, "color": color} for color in (1, 2, 1)]],
            "columns": [[{"length": 1, "color": color}] for color in (1, 2, 1)],
            "reveal": None}


def write(path, value):
    path.write_bytes(canonical_bytes(value) + b"\n")


def read(path):
    return json.loads(path.read_bytes())


class PreviewFileTests(unittest.TestCase):
    def test_runtime_roundtrip_is_reproducible_and_preserves_input_neighbors(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "definition.json"
            write(source, runtime())
            sentinel = root / "difficulty-method.json"
            sentinel.write_bytes(b"existing active method\n")
            before = {source: source.read_bytes(), sentinel: sentinel.read_bytes()}
            report = analyze_file(source, root / "first", kind="runtime")
            checked = check_bundle(source, root / "first")
            again = analyze_file(source, root / "second", kind="runtime")
            self.assertEqual(report["result"], again["result"])
            self.assertEqual(report["result_hash"], again["result_hash"])
            self.assertEqual(checked["rating"], report["result"]["rating"])
            self.assertEqual(report["target_check"], "matched_complete")
            self.assertEqual(report["result"]["status"], "solved")
            self.assertIsInstance(checked["rating"], dict)
            self.assertTrue(checked["report_verified"])
            self.assertFalse(checked["operational_measurements_verified"])
            self.assertEqual(before, {path: path.read_bytes() for path in before})
            with self.assertRaises(InvalidInput):
                analyze_file(source, root / "first", kind="runtime")

    def test_incomplete_and_aborted_analysis_never_receive_a_rating(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "logic.json"
            # Two diagonal solutions; exhaustive line/pair reasoning must stall.
            write(source, Puzzle(2, 2, ((1,),) * 2, ((1,),) * 2).to_wire())
            stalled = analyze_file(source, root / "stalled")
            aborted = analyze_file(source, root / "aborted", budget=AnalysisBudget(max_lines=0))
            self.assertEqual(stalled["result"]["status"], "stalled")
            self.assertEqual(aborted["result"]["status"], "aborted")
            for name, report in (("stalled", stalled), ("aborted", aborted)):
                self.assertIsNone(report["result"]["rating"])
                self.assertIsNone(check_bundle(source, root / name)["rating"])
                bad = deepcopy(report)
                bad["result"]["rating"] = {"level": 5}
                bad["result_hash"] = digest(bad["result"])
                write(root / name / "report.json", bad)
                with self.assertRaises(InvalidProof):
                    check_bundle(source, root / name)

    def test_rehashed_rating_method_and_trace_tampering_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, output = root / "definition.json", root / "out"
            write(source, runtime())
            report = analyze_file(source, output, kind="runtime")
            mutations = (
                lambda r: r["result"]["rating"].update(extra="fabricated"),
                lambda r: r["result"]["method"].update(extra="unbound implementation"),
                lambda r: r["result"].update(status="stalled"),
                lambda r: r["source"].update(runtime_revision=99),
                lambda r: r.update(target_check="not_supplied"),
                lambda r: r["verification"].update(extra="unchecked"),
                lambda r: r["operation"]["analysis_usage"].update(lines=1000001),
                lambda r: r["files"].update({"../foreign": {}}),
            )
            for mutate in mutations:
                bad = deepcopy(report)
                mutate(bad)
                bad["result_hash"] = digest(bad["result"])
                write(output / "report.json", bad)
                with self.assertRaises((InvalidInput, InvalidProof)):
                    check_bundle(source, output)
            trace = read(output / "trace.json")
            trace["waves"][0]["changes"][0]["after"] = 1
            write(output / "trace.json", trace)
            bad = deepcopy(report)
            bad["files"]["trace.json"] = _binding((output / "trace.json").read_bytes())
            bad["result"]["trace_hash"] = digest(trace)
            bad["result_hash"] = digest(bad["result"])
            write(output / "report.json", bad)
            with self.assertRaises(InvalidProof):
                check_bundle(source, output)

    def test_source_bytes_bundle_members_and_link_paths_are_bound(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, output = root / "source.json", root / "out"
            write(source, Puzzle(1, 1, ((1,),), ((1,),)).to_wire())
            original = source.read_bytes()
            analyze_file(source, output)
            source.write_bytes(original + b" ")
            with self.assertRaisesRegex(InvalidProof, "Source bytes"):
                check_bundle(source, output)
            source.write_bytes(original)
            extra = output / "rating.json"
            extra.write_bytes(b"{}\n")
            with self.assertRaisesRegex(InvalidProof, "members"):
                check_bundle(source, output)
            extra.unlink()
            with patch("pathlib.Path.is_symlink", return_value=True):
                with self.assertRaises(InvalidInput):
                    analyze_file(source, root / "link")
            malformed = root / "duplicate.json"
            malformed.write_bytes(b'{"format":"picross-logic-v1","format":"unexpected"}')
            with self.assertRaises(InvalidInput):
                analyze_file(malformed, root / "bad-json")

    def test_target_is_separate_and_changed_source_cannot_complete_report(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, output = root / "source.json", root / "out"
            raw = runtime()
            puzzle = runtime_logic(raw)
            raw["solution"] = {"not": "a matrix"}
            write(source, raw)
            with self.assertRaises(InvalidInput):
                analyze_file(source, output, kind="runtime")
            self.assertEqual(read(output / "trace.json"), analyze(puzzle))
            self.assertFalse((output / "report.json").exists())
            write(source, runtime())

            def replacing_source(*args, **kwargs):
                trace = analyze(*args, **kwargs)
                source.write_bytes(source.read_bytes() + b" ")
                return trace

            with patch("tools.puzzle_production.difficulty_preview_analysis.analyze",
                       side_effect=replacing_source):
                with self.assertRaisesRegex(InvalidProof, "Source changed"):
                    analyze_file(source, root / "changed", kind="runtime")
            self.assertFalse((root / "changed" / "report.json").exists())

    def test_cli_separate_budgets_and_new_output_guard(self):
        def cli(*args):
            return subprocess.run([sys.executable, "-m",
                                   "tools.puzzle_production.difficulty_preview_cli",
                                   *map(str, args)], capture_output=True, text=True, timeout=30)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, output = root / "source.json", root / "out"
            write(source, Puzzle(1, 1, ((1,),), ((1,),)).to_wire())
            run = cli("analyze", "--input", source, "--output-dir", output)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            check = cli("check", "--input", source, "--bundle", output)
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
            self.assertTrue(json.loads(check.stdout)["report_verified"])
            repeated = cli("analyze", "--input", source, "--output-dir", output)
            self.assertEqual(repeated.returncode, 2, repeated.stdout + repeated.stderr)
            aborted = cli("analyze", "--input", source, "--output-dir", root / "aborted",
                          "--max-lines", 0)
            self.assertEqual(aborted.returncode, 4, aborted.stdout + aborted.stderr)
            self.assertIsNone(json.loads(aborted.stdout)["rating"])
            failed_check = cli("analyze", "--input", source, "--output-dir", root / "unchecked",
                               "--verify-seconds", 0)
            self.assertEqual(failed_check.returncode, 4, failed_check.stdout + failed_check.stderr)
            self.assertFalse((root / "unchecked" / "report.json").exists())
            self.assertIsNone(json.loads(failed_check.stdout)["rating"])
