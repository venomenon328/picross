"""Compact orientation-v2 catalog ratings (SD2-Integration C-V01-02).

Only explicit analysis/import verifies the complete trajectory. Ordinary reads
check bounded structure, the exact scalar formula from compact aggregates and
the current definition bindings; they never replay deductions.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import time

from .authoring_package import require, sha, file_hash, file_table
from .contract import Aborted, InvalidInput, canonical_bytes, digest, exact_keys, integer
from .difficulty_preview_rating import METHOD_HASH, METHOD_ID, scores

RATING_FORMAT = "picross-catalog-orientation-rating-v1"
SUMMARY = "picross-orientation-rating-summary-v1"
CHECKED = "picross-checked-difficulty-v4"
CONTEXT = "picross-difficulty-context-v3"
TOOL = "picross-catalog-difficulty"
TOOL_VERSION = 3
MODULES = ("catalog_orientation.py", "catalog_rating.py", "catalog_method.py")
BUNDLE = "analysis"
METRICS = {"strong_waves", "narrow_waves", "pair_waves", "max_pair_cost", "max_line_family",
           "spans", "peak_strain", "wave_count"}
SUMMARY_FIELDS = {"format", "method", "score", "display_score", "level", "components", "boundary_margin",
                  "near_boundary", "sensitivity", "sensitivity_levels", "metrics", "structure",
                  "calibration", "estimated_minutes"}


class Unrated(InvalidInput):
    """A verified stalled or contradictory analysis: visible, never rated."""


COMPACT_FIELDS = {"result_hash", "analysis_hash", "trace_hash", "status", "reason", "line_analysis_complete",
                  "deduction_complete", "metrics", "structure"}


def boolean(value):
    require(type(value) is bool, "Expected difficulty boolean")
    return value


def rational(value, *, maximum=10**100):
    require(isinstance(value, list) and len(value) == 2, "Expected rational")
    integer(value[0], 0, maximum, "numerator")
    integer(value[1], 1, 10**100, "denominator")
    number = F(*value)
    require([number.numerator, number.denominator] == value, "Noncanonical rational")
    return number


def structure(value):
    """Closed SD2 structural profile, shared by orientation v2 and stored 0.4 values."""
    exact_keys(value, {"width", "height", "cells", "colors", "total_clues", "total_clue_length",
        "clue_length_histogram", "short_blocks", "adjacent_color_changes", "mandatory_gaps", "geometric_slack"})
    for k in ("width", "height"): integer(value[k], 1, 50, k)
    integer(value["colors"], 1, 8, "colors")
    integer(value["cells"], 1, 2500, "cells")
    require(value["cells"] == value["width"] * value["height"], "Wrong structural area")
    for k in ("total_clues", "total_clue_length", "short_blocks", "adjacent_color_changes", "mandatory_gaps", "geometric_slack"):
        integer(value[k], 0, 5000, k)
    hist = value["clue_length_histogram"]
    require(isinstance(hist, dict) and len(hist) <= 50, "Invalid clue histogram")
    for k, v in hist.items():
        require(isinstance(k, str) and k in {str(i) for i in range(1, 51)}, "Invalid histogram length")
        integer(v, 1, 5000, "histogram count")
    require(sum(hist.values()) == value["total_clues"] and
            sum(int(k) * v for k, v in hist.items()) == value["total_clue_length"] and
            sum(v for k, v in hist.items() if int(k) <= 2) == value["short_blocks"], "Wrong clue histogram totals")
    return value


def metrics(value, shape):
    """Aggregate bounds and relationships derived from dimensions and the wave budget."""
    exact_keys(value, METRICS)
    cells, colors = shape["cells"], shape["colors"]
    # Each productive wave removes at least one of the initial colors plus empty,
    # and each cell retains one value (the verifier's max_proof_steps bound).
    waves = integer(value["wave_count"], 1, cells * colors, "wave count")
    pairs = integer(value["pair_waves"], 0, waves - 1, "pair waves")
    family = integer(value["max_line_family"], 0, 3, "highest line family")

    # Every R4 wave is strong, and the only strong line families are E2 and E3.
    if family >= 2:
        integer(value["strong_waves"], pairs + 1, waves, "strong waves")
    else:
        integer(value["strong_waves"], pairs, pairs, "strong waves")

    non_e0_limit = waves if family else pairs
    narrow = integer(value["narrow_waves"], 0, non_e0_limit, "narrow waves")
    peak = rational(value["peak_strain"])
    # E0 contributes no strain. For a narrow wave, offer and gain are at most
    # 1/4 and search load is at least 1/2, so strain is at least 9/32.
    require(peak < 1 and (non_e0_limit > 0 or peak == 0) and (narrow == 0 or peak >= F(9, 32)),
            "Invalid strain peak")

    if pairs:
        # c = u + 2b, with both lines open and at most one block per cell.
        pair_cells = 2 * max(shape["width"], shape["height"])
        max_cost = pair_cells + 2 * min(pair_cells, shape["total_clues"])
        integer(value["max_pair_cost"], 2, max_cost, "pair cost")
    else:
        integer(value["max_pair_cost"], 0, 0, "pair cost")

    # New singletons contribute at least one span per wave and at most one per
    # cell overall. Waves without new singletons consume partial-domain removals.
    min_spans = max(1, waves - cells * (colors - 1))
    integer(value["spans"], min_spans, cells, "spans")
    return value


def summary(value):
    """The compact rating result. Its scalar fields are recomputed exactly."""
    exact_keys(value, SUMMARY_FIELDS)
    require(value["format"] == SUMMARY and value["method"] == METHOD_ID, "Invalid orientation summary")
    shape = structure(value["structure"])
    metrics(value["metrics"], shape)
    require(value["calibration"] == "uncalibrated_orientation" and value["estimated_minutes"] is None,
            "Orientation v2 is uncalibrated and has no time estimate")
    expected = scores(value["metrics"], shape)
    require(digest({k: value[k] for k in expected}) == digest(expected), "Inconsistent orientation score")
    return value


def compact(value):
    exact_keys(value, COMPACT_FIELDS)
    for k in ("result_hash", "analysis_hash", "trace_hash"): sha(value[k])
    boolean(value["line_analysis_complete"]); boolean(value["deduction_complete"])
    # Only a completely verified solved trajectory has a rating to store.
    require(value["status"] == "solved" and value["reason"] is None and value["deduction_complete"],
            "Complete solved orientation analysis required")
    shape = structure(value["structure"])
    metrics(value["metrics"], shape)
    require(value["line_analysis_complete"] == (value["metrics"]["pair_waves"] == 0), "Contradictory line completeness")
    return value


def source(value, identifier):
    s = exact_keys(value, {"sha256", "bytes", "kind", "engine_logic_hash", "definition_id", "runtime_revision", "production_mode"})
    sha(s["sha256"]); sha(s["engine_logic_hash"])
    integer(s["bytes"], 1, 2 * 1024 * 1024, "rating input bytes")
    integer(s["runtime_revision"], 1, 1000000, "original revision")
    require(s["kind"] == "runtime" and s["definition_id"] == identifier and s["production_mode"] == "unknown",
            "Wrong orientation rating source")
    return s


def rating(value, evidence, identifier):
    from .catalog_rating import check_hash
    exact_keys(value, {"format", "method", "method_hash", "analysis_result_hash", "source", "result", "rating_hash"})
    require(value["format"] == RATING_FORMAT and value["method"] == METHOD_ID and value["method_hash"] == METHOD_HASH and
            len(canonical_bytes(value)) + 1 <= 65536, "Invalid orientation rating/method")
    check_hash(value, "rating_hash")
    require(sha(value["analysis_result_hash"]) == evidence["result_hash"], "Wrong orientation result binding")
    source(value["source"], identifier)
    summary(value["result"])
    require(value["result"]["metrics"] == evidence["metrics"] and value["result"]["structure"] == evidence["structure"],
            "Orientation rating and compact analysis differ")
    return value


def project(value):
    r = value["result"]
    level = "L" + str(r["level"])
    return {"method": METHOD_ID, "level": level, "assessment_type": "instrumented", "confidence": "medium",
            "plausible_range": [level, level], "r4_required": r["metrics"]["pair_waves"] > 0}


def check_definition(compact_value, rating_value, production_mode, puzzle, data):
    """Bind compact data to the actual current definition without deduction."""
    from .raster_parameters import require_color_count, used_foreground
    from .sd2_profiles import structure as expected_structure
    require(compact_value["analysis_hash"] == digest(puzzle.to_wire()), "Stale orientation logic binding")
    require(rating_value["source"]["engine_logic_hash"] == puzzle.logic_hash, "Stale orientation input logic")
    require(compact_value["structure"] == expected_structure(puzzle), "Orientation geometry differs")
    require_color_count(production_mode, len(used_foreground(data["solution"])))


def tool_identity():
    return {"id": TOOL, "version": TOOL_VERSION,
            "modules": {n: hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest() for n in MODULES}}


def tool(value):
    exact_keys(value, {"id", "version", "modules"})
    require(value["id"] == TOOL and value["version"] == TOOL_VERSION, "Unknown catalog rating tool")
    exact_keys(value["modules"], set(MODULES))
    for v in value["modules"].values(): sha(v)


def validate_checked(value, *, definition_bytes=None, production_mode=None):
    """Fresh analyzed working value; only import_bundle creates it."""
    from . import catalog_rating as common
    from .raster_parameters import require_color_count
    exact_keys(value, {"format", "production_mode", "current_source", "logic_binding", "rating", "compact_analysis",
                       "analysis_report_hash", "verification_hash", "tool", "checked_hash"})
    require(value["format"] == CHECKED, "Wrong orientation checked format")
    common.encoded(value)
    common.mode(value["production_mode"])
    if production_mode is not None:
        require(value["production_mode"] == common.mode(production_mode), "Stale difficulty production mode; new analysis required")
    common.source(value["current_source"]); common.binding(value["logic_binding"])
    compact(value["compact_analysis"])
    require(value["compact_analysis"]["analysis_hash"] == value["logic_binding"]["analysis_hash"], "Wrong orientation logic binding")
    rating(value["rating"], value["compact_analysis"], value["current_source"]["id"])
    require_color_count(value["production_mode"], value["compact_analysis"]["structure"]["colors"])
    for key in ("analysis_report_hash", "verification_hash"): sha(value[key])
    tool(value["tool"])
    common.check_hash(value, "checked_hash")
    if definition_bytes is not None:
        data, puzzle, current, binding = common.definition(definition_bytes, method=METHOD_ID)
        require(current == value["current_source"] and binding == value["logic_binding"], "Stale orientation source/matrix binding")
        check_definition(value["compact_analysis"], value["rating"], value["production_mode"], puzzle, data)
    return value


def from_report(report, verification, analysis_hash):
    """Exact compact projection of an independently checked complete report."""
    from .catalog_rating import hashed
    result = report["result"]
    full = result["rating"]
    if result["status"] != "solved" or not isinstance(full, dict) or not verification["deduction_complete"]:
        raise (Aborted if result["status"] == "aborted" else Unrated)(
            "No complete orientation rating: " + (result["reason"] or result["status"]))
    shape = {k: full[k] for k in SUMMARY_FIELDS - {"format"}}
    summary_value = {"format": SUMMARY, **shape}
    compacted = {"result_hash": report["result_hash"], "analysis_hash": analysis_hash,
                 "trace_hash": result["trace_hash"], "status": result["status"], "reason": result["reason"],
                 "line_analysis_complete": verification["line_analysis_complete"],
                 "deduction_complete": verification["deduction_complete"],
                 "metrics": full["metrics"], "structure": full["structure"]}
    embedded = hashed({"format": RATING_FORMAT, "method": METHOD_ID, "method_hash": METHOD_HASH,
                       "analysis_result_hash": report["result_hash"], "source": report["source"],
                       "result": summary_value}, "rating_hash")
    return embedded, compacted


def import_bundle(input_path, bundle, *, budget=None):
    """Independently replay one complete bundle and project it exactly."""
    from . import catalog_rating as common, catalog_method
    from .catalog_analysis import safe_external
    from .difficulty_preview_io import check_bundle
    from .sd2_contract import AnalysisBudget
    input_path, bundle = safe_external(input_path), safe_external(bundle)
    require(bundle.is_dir() and {p.name for p in bundle.iterdir()} == {"catalog-context.json", BUNDLE},
            "Invalid orientation bundle members")

    def snapshot():
        return {"source": file_hash(input_path), "bundle": {n: file_hash(p) for n, p in file_table(bundle, time.monotonic() + 300).items()}}
    before = snapshot()
    raw = common.read_file(input_path, 2 * 1024 * 1024)
    _, puzzle, current, binding = common.definition(raw, method=METHOD_ID)
    context = common.bytes_json(common.read_file(bundle / "catalog-context.json"))
    exact_keys(context, {"format", "production_mode", "source", "method", "method_hash", "context_hash"})
    require(context["format"] == CONTEXT and context["source"] == current and context["method"] == METHOD_ID and
            context["method_hash"] == catalog_method.method_hash(METHOD_ID), "Wrong orientation context")
    common.check_hash(context, "context_hash"); common.mode(context["production_mode"])
    checked = check_bundle(input_path, bundle / BUNDLE, budget if budget is not None else AnalysisBudget())
    report_raw = common.read_file(bundle / BUNDLE / "report.json", 64 * 1024 * 1024)
    report = common.bytes_json(report_raw, 64 * 1024 * 1024)
    embedded, compacted = from_report(report, report["verification"], digest(puzzle.to_wire()))
    value = common.hashed({"format": CHECKED, "production_mode": context["production_mode"], "current_source": current,
        "logic_binding": binding, "rating": embedded, "compact_analysis": compacted,
        "analysis_report_hash": digest({k: v for k, v in report.items() if k != "operation"}),
        "verification_hash": digest(checked), "tool": tool_identity()}, "checked_hash")
    require(checked["result_hash"] == report["result_hash"] and checked["rating"] == report["result"]["rating"],
            "Checked report differs")
    validate_checked(value, definition_bytes=raw)
    require(before == snapshot(), "Orientation bundle changed during checked import")
    return value


def analyze_single(input_path, output, *, production_mode, budget=None, verify_budget=None):
    """Analyze, independently check and import one runtime definition."""
    from . import catalog_rating as common, catalog_method
    from .catalog_analysis import safe_external, work_directory, write_new
    from .difficulty_preview_io import analyze_file
    from .raster_parameters import require_color_count, used_foreground
    from .sd2_contract import AnalysisBudget
    input_path = safe_external(input_path)
    output = work_directory(output)
    production_mode = common.mode(production_mode)
    method_hash = catalog_method.method_hash(METHOD_ID)
    data, _, current, _ = common.definition(common.read_file(input_path, 2 * 1024 * 1024), method=METHOD_ID)
    require_color_count(production_mode, len(used_foreground(data["solution"])))
    require(not output.exists(), "Analysis output already exists")
    output.mkdir(parents=True)
    limits = verify_budget.limits() if verify_budget is not None else {}
    report = analyze_file(input_path, output / BUNDLE, kind="runtime",
                          budget=budget if budget is not None else AnalysisBudget(),
                          verify_budget=AnalysisBudget(**limits))
    write_new(output / "catalog-context.json", common.encoded(common.hashed({
        "format": CONTEXT, "production_mode": production_mode, "source": current,
        "method": METHOD_ID, "method_hash": method_hash}, "context_hash")))
    if report["result"]["status"] != "solved":
        reason = report["result"]["reason"] or report["result"]["status"]
        raise (Aborted if report["result"]["status"] == "aborted" else Unrated)("No complete orientation rating: " + reason)
    return import_bundle(input_path, output, budget=AnalysisBudget(**limits))
