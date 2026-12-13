"""Spoiler-free six-field runtime projection of a stored assessment; never a new assessment."""
from .authoring_package import require
from .difficulty_preview_rating import METHOD_ID as ORIENTATION

LEVELS = ("L1", "L2", "L3", "L4", "L5")
_HISTORICAL_04 = "picross-difficulty-0.4"


def validate_projection(value, *, version=5):
    """Exactly the six-field runtime contract of the current registry."""
    require(type(version) is int and version == 5, "Unsupported runtime difficulty version")
    if value is None: return None
    return _validate_projection(value, (ORIENTATION,))


def validate_historical_projection(value):
    """Read the stored v9 projection from a bound PW Git history."""
    return _validate_projection(value, (ORIENTATION, _HISTORICAL_04))


def _validate_projection(value, methods):
    from .contract import exact_keys
    exact_keys(value, {"method", "level", "assessment_type", "confidence", "plausible_range", "r4_required"})
    require(value["method"] in methods and type(value["r4_required"]) is bool and value["level"] in LEVELS and
            value["assessment_type"] == "instrumented" and value["confidence"] == "medium" and
            value["plausible_range"] == [value["level"], value["level"]], "Invalid runtime difficulty")
    require(value["method"] != _HISTORICAL_04 or not value["r4_required"] or value["level"] == "L5",
            "Invalid 0.4 runtime difficulty")
    return value
