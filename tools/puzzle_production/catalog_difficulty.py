"""Spoiler-free six-field runtime projection of a stored assessment; never a new assessment."""
from .authoring_package import require
from .difficulty_preview_rating import METHOD_ID as ORIENTATION

LEVELS = ("L1", "L2", "L3", "L4", "L5")


def validate_projection(value, *, version=5):
    """Exactly the six-field runtime contract of the current registry."""
    from .contract import exact_keys
    require(type(version) is int and version == 5, "Unsupported runtime difficulty version")
    if value is None: return None
    exact_keys(value, {"method", "level", "assessment_type", "confidence", "plausible_range", "r4_required"})
    require(value["method"] == ORIENTATION and type(value["r4_required"]) is bool and value["level"] in LEVELS and
            value["assessment_type"] == "instrumented" and value["confidence"] == "medium" and
            value["plausible_range"] == [value["level"], value["level"]], "Invalid runtime difficulty")
    return value
