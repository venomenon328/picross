"""Synthetic full-trajectory oracles; no catalogue inputs or adopted ratings."""
from copy import deepcopy
from itertools import product
import unittest
from unittest.mock import patch

from tools.puzzle_production.contract import Aborted, Clue, InvalidProof, Puzzle, validate_logic
from tools.puzzle_production.difficulty_preview_analysis import analyze, local_cost
from tools.puzzle_production.difficulty_preview_trace import pair_event, pair_groups, pair_wave
from tools.puzzle_production.difficulty_preview_verifier import (
    expected_pair_wave, justified_cost, verify_trace,
)
from tools.puzzle_production.paired_solver import pair_support
from tools.puzzle_production.paired_verifier import justified_pair
from tools.puzzle_production.sd2_contract import AnalysisBudget, apply_changes
from tools.puzzle_production.sd2_profiles import state_signals
from test_paired import COLOR, MONO, wire


def pre_pair(puzzle, trace):
    grid = puzzle.unknown_grid()
    for index, wave in enumerate(trace["waves"]):
        if wave["family"] == "R4":
            return index, grid, wave
        grid = apply_changes(grid, wave["changes"])
    raise AssertionError("Synthetic case must require a pair")


class PreviewAnalysisTests(unittest.TestCase):
    def test_complete_mono_color_and_independent_checker(self):
        for matrix, colors in ((MONO, ("ink",)), (COLOR, ("blue", "red"))):
            puzzle = validate_logic(wire(matrix, colors))
            trace = analyze(puzzle)
            self.assertEqual(trace, analyze(puzzle))
            self.assertEqual(trace["status"], "solved")
            self.assertTrue(any(w["family"] == "R4" for w in trace["waves"]))
            with patch("tools.puzzle_production.difficulty_preview_analysis.next_wave", side_effect=AssertionError), \
                 patch("tools.puzzle_production.sd2_analysis.next_wave", side_effect=AssertionError), \
                 patch("tools.puzzle_production.paired_solver.pair_support", side_effect=AssertionError), \
                 patch("tools.puzzle_production.solver.line_support", side_effect=AssertionError):
                checked = verify_trace(puzzle, trace)
            self.assertTrue(checked["deduction_complete"])
            self.assertFalse(checked["line_analysis_complete"])
            masks = {color: 1 << (i + 1) for i, color in enumerate(puzzle.colors)} | {"empty": 1}
            self.assertEqual(trace["final_domains"], [[masks[v] for v in row] for row in matrix])

    def test_cheaper_and_all_winning_candidates_are_independently_replayed(self):
        puzzle = validate_logic(wire(COLOR, ("blue", "red")))
        _, grid, wave = pre_pair(puzzle, analyze(puzzle))
        groups = list(pair_groups(puzzle, grid, AnalysisBudget(), local_cost))
        self.assertEqual([(cost, len(group)) for cost, group in groups[:2]], [(8, 1), (10, 3)])
        self.assertEqual(wave["cost"], 10)
        with patch("tools.puzzle_production.difficulty_preview_verifier.justified_pair", wraps=justified_pair) as calls:
            self.assertEqual(expected_pair_wave(puzzle, grid, AnalysisBudget()), wave)
        visited = [call.args[2:5] for call in calls.call_args_list]
        self.assertEqual(visited, [pair for cost, group in groups if cost <= wave["cost"] for pair in group])
        self.assertEqual(len(wave["pairs"]), 1)

    def test_valid_but_expensive_pair_and_missing_redundant_tie_are_rejected(self):
        puzzle = validate_logic(wire(MONO))
        original = analyze(puzzle)
        index, grid, wave = pre_pair(puzzle, original)
        self.assertEqual(wave["cost"], 8)
        self.assertEqual(len(wave["pairs"]), 4)
        # A more expensive row pair really solves the same state. It still
        # cannot replace the cheapest productive group in this method.
        alternative = pair_event(grid, "row", 2, 3,
                                 pair_support(puzzle, grid, "row", 2, 3, AnalysisBudget()))
        higher = pair_wave(grid, 14, [alternative])
        self.assertEqual(higher["changes"], wave["changes"])
        bad = deepcopy(original)
        bad["waves"][index] = higher
        with self.assertRaisesRegex(InvalidProof, "missing cheaper"):
            verify_trace(puzzle, bad)
        # Every productive tied pair is required even if its omission would
        # leave the aggregate cells unchanged.
        reduced = pair_wave(grid, wave["cost"], wave["pairs"][:-1])
        self.assertEqual(reduced["changes"], wave["changes"])
        bad = deepcopy(original)
        bad["waves"][index] = reduced
        with self.assertRaisesRegex(InvalidProof, "incomplete simultaneous"):
            verify_trace(puzzle, bad)

    def test_local_cost_hand_cases_and_independent_state_census(self):
        cases = [((1, 1), [3] * 5, 9),
                 ((1, 1), [3] * 3, 3),
                 ((Clue(1, 2), Clue(1, 4)), [7, 7], 2),
                 ((Clue(1, 2), Clue(1, 4)), [7, 7, 7], 7),
                 ((Clue(1, 2), Clue(1, 4)), [2, 7, 5], 4)]
        for clues, domains, expected in cases:
            for routine in (local_cost, justified_cost):
                self.assertEqual(routine(clues, domains, AnalysisBudget()), expected)
        # Candidate ambiguity agrees with the existing raw state census at
        # every real pre-state, including colored partial exclusions.
        puzzle = validate_logic(wire(COLOR, ("blue", "red")))
        trace = analyze(puzzle)
        grid = puzzle.unknown_grid()
        for wave in trace["waves"]:
            state = state_signals(puzzle, grid, AnalysisBudget())
            total = 0
            for axis, count in (("row", puzzle.height), ("column", puzzle.width)):
                for index in range(count):
                    clues, domains = puzzle.line(grid, axis, index)
                    if any(d.bit_count() > 1 for d in domains):
                        cost = local_cost(clues, domains, AnalysisBudget())
                        self.assertEqual(cost, justified_cost(clues, domains, AnalysisBudget()))
                        total += cost
            self.assertEqual(total, 2 * state["open_cells"] + 2 * state["undetermined_blocks"])
            grid = apply_changes(grid, wave["changes"])

    def test_symmetries_and_palette_rename_preserve_tier_and_progress(self):
        for matrix, colors in ((MONO, ("ink",)), (COLOR, ("blue", "red"))):
            variants = [(matrix, colors), (matrix[::-1], colors),
                        ([row[::-1] for row in matrix], colors), (list(map(list, zip(*matrix))), colors)]
            if len(colors) == 2:
                variants.append(([[{"empty": "empty", "blue": "z", "red": "a"}[v] for v in row]
                                  for row in matrix], ("a", "z")))
            signature = None
            for cells, palette in variants:
                puzzle = validate_logic(wire(cells, palette))
                trace = analyze(puzzle)
                verify_trace(puzzle, trace)
                current = [(wave["family"], wave.get("cost"), len(wave.get("pairs", [])),
                            len(wave["changes"]),
                            sum(change["after"].bit_count() == 1 for change in wave["changes"]))
                           for wave in trace["waves"]]
                if signature is None:
                    signature = current
                self.assertEqual(current, signature)

    def test_partial_pair_budget_never_publishes_partial_tier(self):
        puzzle = validate_logic(wire(MONO))
        complete = analyze(puzzle)
        for limits, reason in (({"max_pair_work": 0}, "pair_work_limit"),
                               ({"max_pair_records": 0}, "pair_memory_limit"),
                               ({"max_waves": 1}, "wave_limit")):
            trace = analyze(puzzle, AnalysisBudget(**limits))
            self.assertEqual(trace["status"], "aborted")
            self.assertEqual(trace["reason"], reason)
            self.assertEqual(trace["waves"], complete["waves"][:1])
            self.assertFalse(verify_trace(puzzle, trace)["deduction_complete"])
        for options in ({"max_pair_work": 0}, {"max_pair_records": 0}, {"max_waves": 1}):
            with self.assertRaises(Aborted):
                verify_trace(puzzle, complete, AnalysisBudget(**options))
        for options, reason in (({"seconds": 0}, "time_limit"), ({"max_lines": 0}, "work_limit"),
                                ({"max_rule_work": 0}, "rule_work_limit"),
                                ({"cancelled": lambda: True}, "cancelled")):
            trace = analyze(puzzle, AnalysisBudget(**options))
            self.assertEqual(trace["reason"], reason)
            verify_trace(puzzle, trace)
        with patch("tools.puzzle_production.difficulty_preview_analysis.BYTE_LIMIT", 1):
            self.assertEqual(analyze(puzzle)["reason"], "trace_byte_limit")
        with patch("tools.puzzle_production.difficulty_preview_analysis.next_pair_wave", side_effect=MemoryError):
            self.assertEqual(analyze(puzzle)["reason"], "memory_limit")
        # Also interrupt after an actually productive member of the winning
        # tier, rather than merely before the first pair evaluation.
        calls = []

        def interrupted(*args):
            calls.append(args[2:5])
            if len(calls) == 2:
                raise Aborted("pair_work_limit")
            support = pair_support(*args)
            self.assertTrue(pair_event(args[1], *args[2:5], support)["changes"])
            return support

        with patch("tools.puzzle_production.difficulty_preview_analysis.pair_support", side_effect=interrupted):
            stopped = analyze(puzzle)
        self.assertEqual(len(calls), 2)
        self.assertEqual(stopped["waves"], complete["waves"][:1])
        self.assertEqual(stopped["status"], "aborted")
        verify_trace(puzzle, stopped)

    def test_complete_prefix_fixpoints_contradictions_and_tampering(self):
        ambiguous = Puzzle(2, 2, ((1,),) * 2, ((1,),) * 2)
        trace = analyze(ambiguous)
        self.assertEqual(trace["status"], "stalled")
        self.assertFalse(verify_trace(ambiguous, trace)["deduction_complete"])
        for impossible in (Puzzle(1, 1, ((1,),), ((),)),
                           Puzzle(4, 4, ((1,),) * 4, ((1, 1),) * 4)):
            broken = analyze(impossible)
            self.assertEqual(broken["status"], "contradiction")
            self.assertEqual(verify_trace(impossible, broken)["status"], "contradiction")
        puzzle = validate_logic(wire(MONO))
        original = analyze(puzzle)
        mutations = [lambda t: t.update(method="old"), lambda t: t.update(logic_hash="0" * 64),
                     lambda t: t["waves"][0].update(family="E3"),
                     lambda t: t["waves"][1].update(cost=True),
                     lambda t: t["waves"][1]["pairs"][0]["changes"].pop(),
                     lambda t: t["waves"][1]["changes"][0].update(after=True),
                     lambda t: t.update(status="stalled"), lambda t: t.update(reason="cancelled"),
                     lambda t: t["final_domains"][0].__setitem__(0, 0), lambda t: t.update(extra=1)]
        for mutate in mutations:
            bad = deepcopy(original)
            mutate(bad)
            with self.assertRaises(InvalidProof):
                verify_trace(puzzle, bad)
        # A real line fixpoint cannot masquerade as a full pair fixpoint.
        bad = deepcopy(original)
        bad["waves"].pop()
        bad.update(status="stalled", final_domains=apply_changes(puzzle.unknown_grid(), bad["waves"][0]["changes"]))
        with self.assertRaisesRegex(InvalidProof, "paired progress"):
            verify_trace(puzzle, bad)

    def test_tiny_unknown_start_traces_preserve_each_ground_truth(self):
        for cells in product(("empty", "ink"), repeat=6):
            matrix = [list(cells[:3]), list(cells[3:])]
            puzzle = validate_logic(wire(matrix))
            trace = analyze(puzzle)
            verify_trace(puzzle, trace)
            self.assertNotEqual(trace["status"], "contradiction")
            self.assertTrue(all(domain & (1 if cell == "empty" else 2)
                                for domain, cell in zip((d for row in trace["final_domains"] for d in row), cells)))


if __name__ == "__main__":
    unittest.main()
