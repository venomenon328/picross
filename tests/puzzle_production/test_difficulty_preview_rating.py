"""Synthetic score properties; no real puzzle or catalogue is a test fixture."""
from copy import deepcopy
from fractions import Fraction as F
import unittest

from tools.puzzle_production.contract import InvalidProof, validate_logic
from tools.puzzle_production.difficulty_preview_rating import decimal, level, rate, rate_profile, scores


def wave(family, cells, singletons, *, q=(1, 4), gd=(1, 4), h=32, pair=None):
    return {"family": family, "new_singletons": singletons, "open_cells": cells,
            "open_lines": 16, "productive_lines": 4, "undetermined_blocks": h,
            "offer": list(q), "domain_gain": list(gd), "fill_spans": 1,
            "empty_spans": 0, "pair_cost": pair}


def profile(*, h=32, q=(1, 4), gd=(1, 4), family="E1", pair=None):
    return {"structure": {"width": 10, "height": 10, "cells": 100, "total_clues": 40},
            "waves": [wave(family, 100, 25, q=q, gd=gd, h=h, pair=pair),
                      wave("E0", 75, 75, q=(1, 1), gd=(1, 1), h=0)]}


def value(result, component):
    return F(*result["components"][component])


class PreviewRatingTests(unittest.TestCase):
    def test_exact_hand_anchors_and_unmodified_technique(self):
        # q=g=1/4 -> raw strain=9/16. H=0/32/96 gives load=1/2,3/4,7/8.
        for h, expected in ((0, F(9, 32)), (32, F(27, 64)), (96, F(63, 128))):
            result = rate_profile(profile(h=h))
            self.assertEqual(F(*result["metrics"]["peak_strain"]), expected)
            self.assertEqual(value(result, "search"), F(3, 4) * expected + F(1, 52))
            self.assertEqual(value(result, "demand"), F(1, 4))
        for family, expected in (("E0", 0), ("E1", F(1, 4)), ("E2", F(3, 2)), ("E3", F(9, 4))):
            result = rate_profile(profile(family=family))
            self.assertEqual(value(result, "demand"), expected)

    def test_search_monotonicity_and_no_increase_over_v1(self):
        results = [rate_profile(profile(h=h)) for h in (0, 8, 32, 96, 10000)]
        scores = [value(r, "search") for r in results]
        self.assertEqual(scores, sorted(set(scores)))
        old_search = F(3, 4) * F(9, 16) + F(1, 20)
        self.assertTrue(all(s < old_search for s in scores))
        original = scores[2]
        self.assertLess(value(rate_profile(profile(q=(1, 2))), "search"), original)
        self.assertLess(value(rate_profile(profile(gd=(1, 2))), "search"), original)

    def test_recurrence_distinguishes_short_and_long_sequences(self):
        # Pure reducer inputs isolate repetition; E0 completes the rest.
        for count, expected in ((0, F()), (4, F(1, 16)), (12, F(1, 8)), (48, F(1, 5))):
            candidate = profile()
            candidate["waves"] = [wave("E1", 100, 0, gd=(1, 10)) for _ in range(count)]
            candidate["waves"].append(wave("E0", 100, 100, q=(1, 1), gd=(1, 1), h=0))
            result = rate_profile(candidate)
            self.assertEqual(result["metrics"]["narrow_waves"], count)
            self.assertEqual(value(result, "search_recurrence"), expected)

    def test_trivial_or_high_gain_waves_need_no_search(self):
        for candidate in (profile(family="E0"), profile(q=(1, 1))):
            self.assertEqual(value(rate_profile(candidate), "search"), 0)
        candidate = profile()
        candidate["waves"] = [wave("E1", 100, 100, gd=(1, 1))]
        self.assertEqual(value(rate_profile(candidate), "search"), 0)

    def test_search_uses_remaining_state_not_completed_area(self):
        small = profile()
        large = deepcopy(small)
        large["structure"].update(width=50, height=50, cells=2500, total_clues=500)
        large["waves"].insert(0, wave("E0", 2500, 2400, q=(1, 1), gd=(24, 25), h=500))
        a, b = rate_profile(small), rate_profile(large)
        self.assertEqual(value(a, "search"), value(b, "search"))
        self.assertEqual(value(a, "demand"), value(b, "demand"))
        self.assertGreater(value(b, "workload"), value(a, "workload"))

    def test_workload_retains_clues_geometry_and_fragmentation(self):
        shape = {"width": 50, "height": 50, "cells": 2500, "total_clues": 100}
        full = wave("E0", 2500, 2500, q=(1, 1), gd=(1, 1), h=0)
        full["fill_spans"] = 50
        result = rate_profile({"structure": shape, "waves": [full]})
        self.assertEqual(result["level"], 1)
        self.assertEqual(value(result, "clue_workload"), F(33, 130))
        self.assertEqual(value(result, "geometry_workload"), F(6, 29))
        self.assertEqual(value(result, "fragmentation_workload"), 0)
        mosaic = deepcopy(full)
        mosaic["fill_spans"] = 2500
        result = rate_profile({"structure": {**shape, "total_clues": 5000}, "waves": [mosaic]})
        self.assertEqual(result["level"], 2)
        self.assertLess(value(result, "workload"), F(3, 2))

    def test_local_pair_is_not_automatically_level_five(self):
        candidate = profile(family="R4", pair=8)
        candidate["waves"][0].update(new_singletons=100, domain_gain=[1, 1])
        candidate["waves"] = candidate["waves"][:1]
        result = rate_profile(candidate)
        self.assertEqual(value(result, "demand"), 2)
        self.assertEqual(result["level"], 3)
        harder = deepcopy(candidate)
        harder["waves"][0]["pair_cost"] = 40
        self.assertEqual(value(rate_profile(harder), "demand"), F(5, 2))

    def test_thresholds_use_exact_fractions_and_all_components_have_sensitivity(self):
        for higher, bound in enumerate((F(19, 20), F(9, 5), F(3), F(19, 5)), 2):
            below, above = bound - F(1, 10**30), bound + F(1, 10**30)
            with self.subTest(bound=bound):
                self.assertEqual(decimal(below), decimal(bound))
                self.assertEqual(level(below), higher - 1)
                self.assertEqual(level(bound), higher)
                self.assertEqual(level(above), higher)
        result = rate_profile(profile(family="E2"))
        self.assertEqual(set(result["sensitivity"]), {"baseline", "demand_minus20", "demand_plus20",
                         "search_minus20", "search_plus20", "workload_minus20", "workload_plus20"})
        base = F(*result["score"])
        self.assertEqual(F(*result["sensitivity"]["demand_minus20"]["score"]),
                         base - value(result, "demand") / 5)
        self.assertEqual(result["calibration"], "uncalibrated_orientation")
        self.assertIsNone(result["estimated_minutes"])

    def test_boundary_margin_and_sensitivity_use_v3_bounds(self):
        shape = profile()["structure"]
        metrics = {"max_line_family": 1, "pair_waves": 0, "max_pair_cost": 0,
                   "strong_waves": 0, "narrow_waves": 0, "spans": 0, "peak_strain": [14, 15]}
        result = scores(metrics, shape)
        self.assertEqual((result["score"], result["level"], result["boundary_margin"]), ([19, 20], 2, [0, 1]))
        self.assertEqual(result["sensitivity"]["demand_minus20"]["level"], 1)
        self.assertEqual(result["sensitivity"]["demand_plus20"]["level"], 2)
        self.assertEqual(result["sensitivity_levels"], [1, 2])

        result = scores({**metrics, "peak_strain": [4, 5]}, shape)
        self.assertEqual(result["boundary_margin"], [1, 10])
        self.assertTrue(result["near_boundary"])
        self.assertFalse(scores({**metrics, "peak_strain": [79, 100]}, shape)["near_boundary"])

    def test_incomplete_trajectories_never_receive_a_grade(self):
        candidate = profile()
        candidate["waves"].pop()
        with self.assertRaises(InvalidProof):
            rate_profile(candidate)
        for status in ("aborted", "stalled", "contradiction"):
            self.assertIsNone(rate(None, {"status": status}))

    def test_actual_mono_and_color_trajectory_symmetries(self):
        from tools.puzzle_production.difficulty_preview_analysis import analyze
        from tools.puzzle_production.difficulty_preview_verifier import verify_trace

        def logic(matrix, colors):
            def clues(cells):
                result = []
                previous = 0
                for color in cells:
                    if color:
                        if color == previous:
                            result[-1]["length"] += 1
                        else:
                            result.append({"length": 1, "color": colors[color-1]})
                    previous = color
                return result
            return validate_logic({"format": "picross-logic-v2", "width": len(matrix[0]),
                "height": len(matrix), "colors": colors, "empty": "empty",
                "initial_domain": ["empty", *colors],
                "rules": {"id": "color-gap-v1", "same_color_gap": 1, "different_color_gap": 0},
                "row_clues": [clues(row) for row in matrix],
                "column_clues": [clues(row) for row in zip(*matrix)]})

        for matrix, colors in (([[0, 1, 1], [1, 1, 1], [0, 1, 0]], ["black"]),
                               ([[1, 2, 0, 2], [1, 1, 2, 2], [0, 1, 2, 0]], ["red", "blue"])):
            baseline = None
            for transformed in (matrix, list(reversed(matrix)), [list(reversed(row)) for row in matrix],
                                [list(row) for row in zip(*matrix)]):
                for palette in (colors, ["ink" + str(i) for i in range(len(colors))]):
                    puzzle = logic(transformed, palette)
                    trace = analyze(puzzle)
                    self.assertTrue(verify_trace(puzzle, trace)["deduction_complete"])
                    rating = rate(puzzle, trace)
                    scalar = (rating["score"], rating["components"], rating["metrics"])
                    if baseline is None:
                        baseline = scalar
                    self.assertEqual(scalar, baseline)


if __name__ == "__main__":
    unittest.main()
