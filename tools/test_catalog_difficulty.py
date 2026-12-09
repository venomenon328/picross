"""Runtime difficulty projection: current methods, strict failures, no L5 rule for v2."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.puzzle_production.catalog_difficulty import LEGACY, ORIENTATION, validate_projection
from tools.puzzle_production.contract import InvalidInput


def projection(method=ORIENTATION, level="L3", paired=False):
    return {"method": method, "level": level, "assessment_type": "instrumented", "confidence": "medium",
            "plausible_range": [level, level], "r4_required": paired}


class DifficultyTests(unittest.TestCase):
    def test_current_methods_and_null(self):
        self.assertIsNone(validate_projection(None))
        for method in (ORIENTATION, LEGACY):
            for level in ("L1", "L2", "L3", "L4", "L5"):
                self.assertEqual(validate_projection(projection(method, level))["level"], level)

    def test_orientation_pairs_below_l5_but_legacy_meaning_is_kept(self):
        self.assertTrue(validate_projection(projection(ORIENTATION, "L2", True))["r4_required"])
        self.assertTrue(validate_projection(projection(LEGACY, "L5", True))["r4_required"])
        with self.assertRaises(InvalidInput):
            validate_projection(projection(LEGACY, "L4", True))

    def test_invalid_present_metadata_fails(self):
        for field, values in {
            "method": [None, "unknown", "picross-difficulty-0.3", "picross-difficulty-0.1", 1],
            "level": ["L0", "L6", None], "assessment_type": ["editorial_estimate", True],
            "confidence": ["high", "low", None], "plausible_range": [None, ["L1", "L5"], ["L3"]],
            "r4_required": [1, None],
        }.items():
            for value in values:
                raw = projection(); raw[field] = value
                with self.subTest(field=field, value=value), self.assertRaises(InvalidInput):
                    validate_projection(raw)
        extra = deepcopy(projection()); extra["score"] = [1, 1]
        for raw in (extra, {}, {"level": "L2"}):
            with self.assertRaises(InvalidInput): validate_projection(raw)
        with self.assertRaises(InvalidInput): validate_projection(projection(), version=4)


if __name__ == "__main__":
    unittest.main()
