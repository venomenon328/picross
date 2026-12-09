"""Bound, independently checked preview bundles; no catalogue writes or adoption."""
from __future__ import annotations

import time

from .analysis_io import check_target, source_binding, source_logic
from .contract import (InvalidInput, InvalidProof, LOGIC_BYTE_LIMIT, digest,
                       exact_keys)
from .sd2_contract import AnalysisBudget, BYTE_LIMIT
from .sd2_io import (_binding, _bytes, _check_operation, _json, _safe_path,
                     _write)

REPORT = "picross-difficulty-preview-report-v1"
CHECK = "picross-difficulty-preview-check-v1"
MEMBERS = {"input.json", "logic.json", "trace.json"}


def _result(puzzle, trace, method, budget):
    from .difficulty_preview_rating import rate
    rating = rate(puzzle, trace, budget=budget)
    if (trace["status"] == "solved") != isinstance(rating, dict):
        raise InvalidProof("Only complete verified deduction may receive a preview rating")
    if trace["status"] != "solved" and rating is not None:
        raise InvalidProof("Incomplete deduction must have a null rating")
    return {"method": method, "status": trace["status"], "reason": trace["reason"],
            "trace_hash": digest(trace), "rating": rating}


def _read_bound(path, binding, limit=BYTE_LIMIT):
    raw = _bytes(path, limit)
    if digest(binding) != digest(_binding(raw)):
        raise InvalidProof(f"Wrong file binding: {path.name}")
    return raw


def analyze_file(input_path, output, *, kind="logic", budget=None,
                 verify_budget=None):
    """Analyze one explicit source into a new directory and check stored bytes.

    The solution in a runtime definition is used only for the final target check.
    A failed or interrupted verification leaves no completed report or rating.
    """
    from .difficulty_preview_analysis import analyze
    from .difficulty_preview_rating import method_identity
    from .difficulty_preview_verifier import verify_trace

    budget = budget if budget is not None else AnalysisBudget()
    verify_budget = verify_budget if verify_budget is not None else AnalysisBudget()
    if output.exists() or output.is_symlink():
        raise InvalidInput("Preview output must be a new directory")
    _safe_path(output)
    started = time.monotonic()
    method = method_identity()
    source_bytes = _bytes(input_path, LOGIC_BYTE_LIMIT)
    raw = _json(source_bytes)
    puzzle = source_logic(raw, kind)
    output.mkdir(parents=True, exist_ok=False)
    with (output / "input.json").open("xb") as stream:
        stream.write(source_bytes)
    files = {"input.json": _binding(source_bytes)}
    files["logic.json"] = _write(output / "logic.json", puzzle.to_wire())
    trace = analyze(puzzle, budget=budget)
    files["trace.json"] = _write(output / "trace.json", trace)
    stored = _json(_read_bound(output / "trace.json", files["trace.json"]))
    checked = verify_trace(puzzle, stored, budget=verify_budget)
    target = check_target(raw, kind, puzzle, stored)
    result = _result(puzzle, stored, method, verify_budget)
    for name in MEMBERS:
        _read_bound(output / name, files[name],
                    LOGIC_BYTE_LIMIT if name != "trace.json" else BYTE_LIMIT)
    if _bytes(input_path, LOGIC_BYTE_LIMIT) != source_bytes:
        raise InvalidProof("Source changed during preview analysis")
    if digest(method_identity()) != digest(method):
        raise InvalidProof("Preview implementation changed during analysis")
    verify_budget.check()
    report = {"format": REPORT, "result": result, "result_hash": digest(result),
              "source": source_binding(source_bytes, raw, puzzle, kind), "files": files,
              "verification": checked, "target_check": target,
              "operation": {"analysis_limits": budget.limits(),
                            "verification_limits": verify_budget.limits(),
                            "analysis_usage": budget.usage(),
                            "verification_usage": verify_budget.usage(),
                            "elapsed_seconds": time.monotonic() - started}}
    binding = _write(output / "report.json", report)
    _read_bound(output / "report.json", binding)
    return report


def check_bundle(input_path, directory, budget=None):
    """Independently replay a bundle, including exact rating and method identity."""
    from .difficulty_preview_rating import method_identity
    from .difficulty_preview_verifier import verify_trace

    budget = budget if budget is not None else AnalysisBudget()
    report_bytes = _bytes(directory / "report.json", BYTE_LIMIT)
    report = exact_keys(_json(report_bytes), {
        "format", "result", "result_hash", "source", "files", "verification",
        "target_check", "operation"}, InvalidProof)
    if report["format"] != REPORT or report["result_hash"] != digest(report["result"]):
        raise InvalidProof("Wrong preview report format or result hash")
    exact_keys(report["result"], {"method", "status", "reason", "trace_hash", "rating"}, InvalidProof)
    if not isinstance(report["source"], dict):
        raise InvalidProof("Preview source must be an object")
    method = method_identity()
    if digest(report["result"]["method"]) != digest(method):
        raise InvalidProof("Preview method or implementation binding changed")
    _check_operation(report["operation"])
    files = exact_keys(report["files"], MEMBERS, InvalidProof)
    _safe_path(directory)
    if {p.name for p in directory.iterdir()} != MEMBERS | {"report.json"}:
        raise InvalidProof("Unexpected or missing preview bundle members")
    data = {name: _read_bound(directory / name, files[name],
                             LOGIC_BYTE_LIMIT if name != "trace.json" else BYTE_LIMIT)
            for name in MEMBERS}
    source_bytes = _bytes(input_path, LOGIC_BYTE_LIMIT)
    if source_bytes != data["input.json"]:
        raise InvalidProof("Source bytes changed")
    raw = _json(source_bytes)
    kind = report["source"].get("kind")
    puzzle = source_logic(raw, kind)
    if digest(report["source"]) != digest(source_binding(source_bytes, raw, puzzle, kind)):
        raise InvalidProof("Wrong preview source identity")
    if digest(_json(data["logic.json"])) != digest(puzzle.to_wire()):
        raise InvalidProof("Wrong normalized preview logic")
    trace = _json(data["trace.json"])
    checked = verify_trace(puzzle, trace, budget=budget)
    target = check_target(raw, kind, puzzle, trace)
    result = _result(puzzle, trace, method, budget)
    if digest(result) != digest(report["result"]):
        raise InvalidProof("Preview rating or result does not match the checked trace")
    if digest(checked) != digest(report["verification"]) or target != report["target_check"]:
        raise InvalidProof("Conflicting preview verification or target binding")
    for name in MEMBERS:
        if _bytes(directory / name, BYTE_LIMIT) != data[name]:
            raise InvalidProof("Preview bundle changed during checking")
    if (_bytes(directory / "report.json", BYTE_LIMIT) != report_bytes
            or _bytes(input_path, LOGIC_BYTE_LIMIT) != source_bytes
            or digest(method_identity()) != digest(method)):
        raise InvalidProof("Preview source, report or implementation changed during checking")
    budget.check()
    return {"format": CHECK, "status": trace["status"], "reason": trace["reason"],
            "result_hash": report["result_hash"], "rating": result["rating"],
            "file_bindings_verified": True, "report_verified": True,
            "operational_measurements_verified": False}
