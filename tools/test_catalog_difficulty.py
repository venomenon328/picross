"""Runtime difficulty projection: sole V3 method and strict projection."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.puzzle_production.catalog_difficulty import ORIENTATION, validate_historical_projection, validate_projection
from tools.puzzle_production.contract import InvalidInput


def projection(method=ORIENTATION, level="L3", paired=False):
    return {"method": method, "level": level, "assessment_type": "instrumented", "confidence": "medium",
            "plausible_range": [level, level], "r4_required": paired}


class DifficultyTests(unittest.TestCase):
    def test_current_method_and_null(self):
        self.assertIsNone(validate_projection(None))
        for level in ("L1", "L2", "L3", "L4", "L5"):
            self.assertEqual(validate_projection(projection(level=level, paired=True))["level"], level)

    def test_historical_reader_validates_04_without_relabeling(self):
        legacy = "picross-difficulty-0.4"
        for raw in (projection(legacy), projection(legacy, "L5", True), projection(paired=True)):
            self.assertEqual(validate_historical_projection(raw), raw)
        for raw in (projection(legacy, "L4", True), projection(legacy, paired=1),
                    {**projection(legacy), "plausible_range": ["L2", "L4"]},
                    {**projection(legacy), "score": [1, 1]}, projection("picross-difficulty-orientation-v2"),
                    projection("unknown"), None):
            with self.subTest(raw=raw), self.assertRaises(InvalidInput):
                validate_historical_projection(raw)

    def test_invalid_present_metadata_fails(self):
        for field, values in {
            "method": [None, "unknown", "picross-difficulty-0.4", "picross-difficulty-orientation-v2", 1],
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
