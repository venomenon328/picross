"""Spoiler-free six-field runtime projection of a stored assessment; never a new assessment."""
from .authoring_package import require

LEVELS = ("L1", "L2", "L3", "L4", "L5")
from .difficulty_preview_rating import METHOD_ID as ORIENTATION
LEGACY = "picross-difficulty-0.4"
# Orientation v3 is the sole new method. 0.4 remains readable only while
# registered values exist (SD2-Integration C-V01-01/C-V01-03).
METHODS = (ORIENTATION, LEGACY)


def validate_projection(value, *, version=5):
    """Exactly the six-field runtime contract of the current registry."""
    from .contract import exact_keys
    require(type(version) is int and version == 5, "Unsupported runtime difficulty version")
    if value is None: return None
    exact_keys(value, {"method", "level", "assessment_type", "confidence", "plausible_range", "r4_required"})
    require(value["method"] in METHODS and type(value["r4_required"]) is bool and value["level"] in LEVELS and
            value["assessment_type"] == "instrumented" and value["confidence"] == "medium" and
            value["plausible_range"] == [value["level"], value["level"]], "Invalid runtime difficulty")
    # Stored 0.4 values keep their meaning: necessary R4 implies L5. Orientation
    # v3 integrates verified paired steps without forcing the highest level.
    require(value["method"] != LEGACY or not value["r4_required"] or value["level"] == "L5",
            "Invalid 0.4 projection")
    return value
