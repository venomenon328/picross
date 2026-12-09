"""Temporary reader for already registered 0.4 ratings (SD2-Integration C-V01-01).

It validates the closed stored form, known identity, inner hashes, status and
current bindings. It opens no old method, freeze, reference or calibration file
and evaluates no old deduction or rating formula: structural integrity is not
a reproduced historical analysis. It is no importer for newly supplied old
results. Retire it with its tests when a separately authorized adoption has
removed the last registered 0.4 value.
"""
from fractions import Fraction as F

from .authoring_package import require, sha
from .catalog_orientation import boolean, rational, structure
from .contract import canonical_bytes, digest, exact_keys, integer
from .sd2_contract import REASONS

METHOD_ID = "picross-difficulty-0.4"
METHOD_HASH = "5508f0742aa858a6adc31aa621433e68298b915fb0fd6b8d9e74e576ba87caaf"
RATING_FORMAT = "picross-catalog-sd2-rating-v1"
RESULT_FORMAT = "picross-sd2-rating-v1"
SIGNALS = {"highest_family", "fluent", "context", "peak_search", "narrow_waves", "longest_narrow_run",
           "spans", "raw_workload", "workload_guard", "workload_ceiling"}
PAIRED_SIGNALS = {"r4_required": True, "line_profiles_are_prefix": True,
                  "search_and_workload": "fixed_anchor_not_full_pair_measurement"}
EXPLANATION = "Model estimate from synthetic references; no human calibration or time estimate. "


def _r4(value):
    if value is None: return
    from .certification import LABEL
    exact_keys(value, {"required", "label", "necessity", "proof", "baseline", "proof_profile_hash",
        "baseline_profile_hash", "proof_status", "baseline_status", "proof_verified", "baseline_verified", "instrumentation"})
    for k in ("required", "proof_verified", "baseline_verified"): boolean(value[k])
    require(value["proof_verified"] and value["baseline_verified"] and
            value["instrumentation"] == "separate_R4_evidence_not_synchronous_waves", "Unchecked R4")
    for k in ("proof", "baseline"):
        exact_keys(value[k], {"sha256", "bytes"}); sha(value[k]["sha256"])
        integer(value[k]["bytes"], 1, 64 * 1024 * 1024, "R4 file bytes")
    for k in ("proof_profile_hash", "baseline_profile_hash"): sha(value[k])
    for k in ("proof_status", "baseline_status"):
        require(value[k] in ("solved", "stalled", "contradiction", "aborted"), "Invalid R4 status")
    required = value["baseline_status"] == "stalled" and value["proof_status"] == "solved"
    require(value["required"] == required and value["label"] == (LABEL if required else None) and
            value["necessity"] == ("required" if required else "not_required" if value["baseline_status"] == "solved" else "unproven"),
            "Contradictory R4 necessity")


def compact(value):
    exact_keys(value, {"result_hash", "analysis_hash", "trace_hash", "profiles_hash", "status", "reason",
        "line_analysis_complete", "line_fixpoint_confirmed", "deduction_complete", "r4", "structure", "wave_count", "new_singletons"})
    for k in ("result_hash", "analysis_hash", "trace_hash", "profiles_hash"): sha(value[k])
    require(value["status"] in ("solved", "stalled", "contradiction", "aborted"), "Invalid 0.4 status")
    require(value["reason"] in REASONS if value["status"] == "aborted" else value["reason"] is None, "Invalid 0.4 reason")
    for k in ("line_analysis_complete", "line_fixpoint_confirmed", "deduction_complete"): boolean(value[k])
    _r4(value["r4"])
    require(value["line_analysis_complete"] == (value["status"] == "solved") and
            value["line_fixpoint_confirmed"] == (value["status"] in ("solved", "stalled")) and
            value["deduction_complete"] == (value["status"] == "solved" or bool(value["r4"] and value["r4"]["proof_status"] == "solved")),
            "Contradictory 0.4 completeness")
    require(not value["r4"] or not value["r4"]["required"] or value["status"] == "stalled", "R4 requires stalled 0.4 baseline")
    structure(value["structure"])
    integer(value["wave_count"], 0, 80000, "0.4 waves")
    integer(value["new_singletons"], 0, value["structure"]["cells"], "0.4 singletons")
    if value["status"] == "solved": require(value["new_singletons"] == value["structure"]["cells"], "Incomplete solved 0.4")
    if value["status"] == "stalled": require(value["new_singletons"] < value["structure"]["cells"], "Completed stalled 0.4")


def assessment(value, evidence, paired):
    """Closed stored assessment shape and arithmetic identities, not the old formula."""
    exact_keys(value, {"contributions", "score", "level", "without_workload", "level_without_workload", "boundaries", "signals"})
    for k in ("level", "level_without_workload"): integer(value[k], 1, 5, k)
    exact_keys(value["contributions"], {"demand", "search", "workload"})
    parts = {k: rational(v) for k, v in value["contributions"].items()}
    score, without = rational(value["score"]), rational(value["without_workload"])
    require(score == sum(parts.values()) and without == parts["demand"] + parts["search"] and
            value["level_without_workload"] <= value["level"], "Inconsistent stored 0.4 assessment")
    b = exact_keys(value["boundaries"], {"lower", "upper", "distance_lower", "distance_upper", "nearest_distance"})
    bounds = {k: (rational(v) if v is not None else None) for k, v in b.items()}
    require((bounds["lower"] is None or bounds["lower"] <= score) and (bounds["upper"] is None or score < bounds["upper"]) and
            bounds["distance_lower"] == (None if bounds["lower"] is None else score - bounds["lower"]) and
            bounds["distance_upper"] == (None if bounds["upper"] is None else bounds["upper"] - score) and
            bounds["nearest_distance"] == min((d for d in (bounds["distance_lower"], bounds["distance_upper"]) if d is not None), default=None),
            "Inconsistent stored 0.4 boundaries")
    s = value["signals"]
    if paired:
        require(s == PAIRED_SIGNALS and value["level"] == 5, "Invalid stored 0.4 R4 assessment")
        return
    exact_keys(s, SIGNALS)
    require(s["highest_family"] in ("E0", "E1", "E2", "E3"), "Invalid 0.4 highest family")
    boolean(s["fluent"])
    for k in ("context", "peak_search", "raw_workload"): rational(s[k])
    for k in ("narrow_waves", "longest_narrow_run"): integer(s[k], 0, evidence["wave_count"], k)
    require((s["narrow_waves"] == s["longest_narrow_run"] == 0) or 1 <= s["longest_narrow_run"] <= s["narrow_waves"],
            "Invalid 0.4 narrow runs")
    integer(s["spans"], 0, 8000000, "0.4 spans")
    integer(s["workload_ceiling"], 1, 5, "0.4 workload ceiling")
    require(s["workload_guard"] in ("fluent", "upper_boundary", "none") and (not s["fluent"] or s["highest_family"] in ("E0", "E1")),
            "Invalid 0.4 signals")


def rating(value, evidence, identifier):
    from .catalog_rating import check_hash
    from .catalog_orientation import source
    exact_keys(value, {"format", "method", "method_hash", "analysis_result_hash", "source", "result", "rating_hash"})
    require(value["format"] == RATING_FORMAT and value["method"] == METHOD_ID and value["method_hash"] == METHOD_HASH and
            len(canonical_bytes(value)) + 1 <= 65536, "Invalid stored 0.4 rating identity")
    check_hash(value, "rating_hash")
    require(sha(value["analysis_result_hash"]) == evidence["result_hash"], "Wrong 0.4 analysis result binding")
    source(value["source"], identifier)
    r = exact_keys(value["result"], {"format", "method", "method_hash", "analysis_result_hash", "status", "reason", "profile_scope",
        "assessment", "confidence", "estimated_minutes", "explanation"})
    paired = bool(evidence["r4"] and evidence["r4"]["required"])
    rated = evidence["status"] == "solved" or paired
    # Registered values are complete; open historical cases are not current data.
    require(rated, "Complete current assessment required")
    expected = {"format": RESULT_FORMAT, "method": METHOD_ID, "method_hash": METHOD_HASH,
        "analysis_result_hash": evidence["result_hash"], "status": "rated", "reason": "required_r4" if paired else "complete_line",
        "profile_scope": "line_prefix" if paired else "complete_line", "assessment": r["assessment"],
        "confidence": "medium", "estimated_minutes": None, "explanation": EXPLANATION + (
            "Required R4 uses a fixed anchor; line profiles are prefixes, not complete pair measurements." if paired else
            "Demand, search and bounded workload use independently checked line profiles.")}
    require(digest(r) == digest(expected), "Invalid stored 0.4 rating result")
    assessment(r["assessment"], evidence, paired)


def check_definition(analysis, rating_value, puzzle):
    from .sd2_profiles import structure as expected_structure
    require(rating_value["source"]["engine_logic_hash"] == puzzle.logic_hash, "Stale 0.4 input logic")
    require(analysis["structure"] == expected_structure(puzzle), "Assessment geometry differs")
    if analysis["r4"]:
        from .contract import selected_profile
        r4 = analysis["r4"]
        require(r4["proof_profile_hash"] == digest(selected_profile(puzzle, "paired-lines-color")) and
                r4["baseline_profile_hash"] == digest(puzzle.profile), "Assessment R4 profile differs")


def project(value):
    r = value["result"]
    level = "L" + str(r["assessment"]["level"])
    return {"method": METHOD_ID, "level": level, "assessment_type": "instrumented", "confidence": "medium",
            "plausible_range": [level, level], "r4_required": r["profile_scope"] == "line_prefix"}
