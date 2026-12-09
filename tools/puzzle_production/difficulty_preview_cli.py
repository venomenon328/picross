"""Explicit preview analysis/checking; never changes the active method or catalogue."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .contract import Aborted, InvalidInput, InvalidProof
from .difficulty_preview_io import analyze_file, check_bundle
from .sd2_contract import AnalysisBudget


def _budget_arguments(parser, prefix=""):
    for name, kind, default in (("seconds", float, 120), ("max-lines", int, 100000),
                                ("max-rule-work", int, 20000000),
                                ("max-waves", int, 80000),
                                ("max-pair-work", int, 20000000),
                                ("max-pair-records", int, 250000)):
        parser.add_argument("--" + prefix + name, type=kind, default=default)


def _budget(args, prefix=""):
    return AnalysisBudget(**{name: getattr(args, prefix + name) for name in (
        "seconds", "max_lines", "max_rule_work", "max_waves", "max_pair_work",
        "max_pair_records")})


def _summary(rating):
    if rating is None:
        return None
    return {name: rating[name] for name in ("score", "display_score", "level",
            "components", "boundary_margin", "near_boundary", "sensitivity_levels",
            "calibration")}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("analyze", "check"):
        child = commands.add_parser(name)
        child.add_argument("--input", type=Path, required=True)
        _budget_arguments(child)
        if name == "analyze":
            child.add_argument("--input-kind", choices=("logic", "runtime"), default="logic")
            child.add_argument("--output-dir", type=Path, required=True)
            _budget_arguments(child, "verify-")
        else:
            child.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        budget = _budget(args)
        if args.command == "check":
            result = check_bundle(args.input, args.bundle, budget=budget)
            status = result["status"]
            result["rating"] = _summary(result["rating"])
        else:
            report = analyze_file(args.input, args.output_dir, kind=args.input_kind,
                                  budget=budget, verify_budget=_budget(args, "verify_"))
            status = report["result"]["status"]
            result = {"format": report["format"], "status": status,
                      "reason": report["result"]["reason"],
                      "result_hash": report["result_hash"],
                      "report": str(args.output_dir / "report.json"),
                      "rating": _summary(report["result"]["rating"])}
        code = 4 if status == "aborted" else 0
    except Exception as exc:
        status = ("invalid_input" if isinstance(exc, InvalidInput) else
                  "invalid_analysis" if isinstance(exc, InvalidProof) else
                  "aborted" if isinstance(exc, (Aborted, MemoryError)) else "technical_error")
        code = {"invalid_input": 2, "invalid_analysis": 3, "aborted": 4, "technical_error": 5}[status]
        result = {"format": "picross-difficulty-preview-error-v1", "status": status,
                  "rating": None, "error": type(exc).__name__, "message": str(exc)}
    except KeyboardInterrupt:
        code = 4
        result = {"format": "picross-difficulty-preview-error-v1", "status": "aborted",
                  "rating": None, "reason": "cancelled"}
    print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
