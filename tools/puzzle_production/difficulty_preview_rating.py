"""Exact orientation-v3 scores from a separately verified complete trajectory.

No catalogue access or adoption. The public file workflow verifies deductions
before calling rate(); measurement reconstructs every pre-state from the trace.
"""
from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
from pathlib import Path

from .analysis_contract import apply_changes
from .contract import InvalidInput, InvalidProof, digest, exact_keys
from .sd2_contract import AnalysisBudget
from .sd2_io import _bytes, _json
from .sd2_profiles import span_signals, state_signals, structure

METHOD_ID = "picross-difficulty-orientation-v3"
METHOD_HASH = "b44bbd70f4de89691f8dbd9857a479a87620915073b05f56a77686a017c14ef1"
THRESHOLDS = (F(19, 20), F(9, 5), F(3), F(19, 5))
ROOT = Path(__file__).parent
METHOD_FILE = "difficulty_preview_method.json"
# Includes the input adapter, actual deduction/checker dependencies and the
# measurement/score implementation. The definition has its own byte binding.
SOURCES = (
    "__init__.py", "contract.py", "analysis_contract.py", "analysis_io.py", "solver.py", "verifier.py", "paired_solver.py",
    "paired_verifier.py", "sd2_analysis.py", "sd2_contract.py", "sd2_rules.py",
    "sd2_verifier.py", "sd2_profiles.py", "sd2_io.py",
    "difficulty_preview_analysis.py", "difficulty_preview_trace.py",
    "difficulty_preview_verifier.py", "difficulty_preview_rating.py",
    "difficulty_preview_io.py", "difficulty_preview_cli.py",
)


def method():
    value = _json(_bytes(ROOT / METHOD_FILE, 16384))
    exact_keys(value, {"format", "id", "status", "thresholds", "parameters"})
    if (digest(value) != METHOD_HASH
            or value["format"] != "picross-difficulty-preview-method-v1"
            or value["id"] != METHOD_ID or value["status"] != "preview"
            or value["thresholds"] != [wire(bound) for bound in THRESHOLDS]):
        raise InvalidInput("Unknown preview method or thresholds")
    return value


def method_identity():
    definition = method()
    raw = _bytes(ROOT / METHOD_FILE, 16384)
    sources = {name: hashlib.sha256(_bytes(ROOT / name, 1024 * 1024)).hexdigest()
               for name in SOURCES}
    return {"id": METHOD_ID, "definition": definition,
            "definition_sha256": hashlib.sha256(raw).hexdigest(),
            "implementation": sources, "implementation_hash": digest(sources)}


def wire(value):
    value = F(value)
    return [value.numerator, value.denominator]


def decimal(value):
    # Display only; decisions always use the exact fraction, including values
    # immediately below a boundary which round to that boundary for display.
    value = F(value)
    with localcontext() as context:
        context.prec = 40
        return format(Decimal(value.numerator) / Decimal(value.denominator), ".6f")


def level(score, thresholds=THRESHOLDS):
    return 1 + sum(score >= bound for bound in thresholds)


def measure(puzzle, trace, budget=None):
    """Measure checked waves; never accept trace-supplied metrics as evidence."""
    budget = budget if budget is not None else AnalysisBudget()
    if trace.get("method") != METHOD_ID or trace.get("logic_hash") != digest(puzzle.to_wire()):
        raise InvalidProof("Preview measurement has a different method or logic")
    grid = puzzle.unknown_grid()
    measured = []
    for wave in trace["waves"]:
        budget.check()
        state = state_signals(puzzle, grid, budget)
        if not state["open_cells"] or not state["open_lines"]:
            raise InvalidProof("A productive wave needs an open pre-state")
        if wave["family"] == "R4":
            members = {(pair["axis"], index) for pair in wave["pairs"]
                       for index in (pair["first"], pair["second"])}
        else:
            members = {(line["axis"], line["index"]) for line in wave["lines"]}
        productive = sum(any(d.bit_count() > 1 for d in puzzle.line(grid, axis, index)[1])
                         for axis, index in members)
        changes = wave["changes"]
        new_singletons = sum(c["after"].bit_count() == 1 for c in changes)
        gain = sum((F(c["before"].bit_count() - c["after"].bit_count(),
                       c["before"].bit_count() - 1) for c in changes), F()) / state["open_cells"]
        spans = span_signals(changes)
        measured.append({"family": wave["family"], "new_singletons": new_singletons,
                         "open_cells": state["open_cells"], "open_lines": state["open_lines"],
                         "productive_lines": productive,
                         "undetermined_blocks": state["undetermined_blocks"],
                         "offer": wire(F(productive, state["open_lines"])),
                         "domain_gain": wire(gain), "fill_spans": spans["fill_spans"],
                         "empty_spans": spans["empty_spans"],
                         "pair_cost": wave.get("cost") if wave["family"] == "R4" else None})
        grid = apply_changes(grid, changes)
    if grid != trace["final_domains"]:
        raise InvalidProof("Preview measurement final grid differs")
    budget.check()
    return {"structure": structure(puzzle), "waves": measured}


def _parameter(params, name):
    value = params[name]
    return F(*value) if isinstance(value, list) else F(value)


def technique_cost(family, cost=None, definition=None):
    """Technique cost of one productive family; R4 also uses its selected pair cost."""
    params = (definition or method())["parameters"]
    p = lambda name: _parameter(params, name)
    if family == "R4":
        if type(cost) is not int or cost <= 0:
            raise InvalidProof("Invalid reconstructed pair cost")
        return p("pair_base") + p("pair_context_weight") * max(F(), cost - p("pair_neutral_cost")) / (cost + p("pair_neutral_cost"))
    if family in ("E0", "E1", "E2", "E3"):
        return p("technique_e" + family[1])
    raise InvalidProof("Unknown preview wave family")


def scores(metrics, shape, definition=None):
    """Exact score, components, boundary and sensitivity from aggregate measurements.

    The technique cost rises with the line family and the pair cost, so the
    maximum used technique follows from max_line_family and max_pair_cost.
    """
    definition = definition or method()
    params = definition["parameters"]
    p = lambda name: _parameter(params, name)
    technique = technique_cost("E" + str(metrics["max_line_family"]), definition=definition)
    if metrics["pair_waves"]:
        technique = max(technique, technique_cost("R4", metrics["max_pair_cost"], definition))
    strong, narrow, spans = metrics["strong_waves"], metrics["narrow_waves"], metrics["spans"]
    peak = F(*metrics["peak_strain"])
    repetition = p("repetition_weight") * max(F(), strong - p("repetition_neutral")) / (strong + p("repetition_offset"))
    demand = technique + repetition
    search_peak = p("search_peak_weight") * peak
    search_recurrence = p("search_recurrence_weight") * narrow / (narrow + p("search_recurrence_offset"))
    search = search_peak + search_recurrence
    clues, cells, axis = shape["total_clues"], shape["cells"], max(shape["width"], shape["height"])
    wb = p("clue_weight") * max(F(), clues - p("clue_neutral")) / (clues + p("clue_offset"))
    wg = p("geometry_weight") * max(max(F(), cells - p("area_neutral")) / (cells + p("area_offset")),
                                   max(F(), axis - p("axis_neutral")) / (axis + p("axis_offset")))
    wf = p("fragmentation_weight") * max(F(), spans - axis) / (spans + p("fragmentation_offset"))
    workload = wb + wg + wf
    score = demand + search + workload
    thresholds = tuple(F(*bound) for bound in definition["thresholds"])
    margin = min(abs(score - bound) for bound in thresholds)
    components = {"technique": technique, "repetition": repetition, "demand": demand,
                  "search_peak": search_peak, "search_recurrence": search_recurrence, "search": search,
                  "clue_workload": wb, "geometry_workload": wg, "fragmentation_workload": wf,
                  "workload": workload}
    scenarios = {"baseline": score}
    for name in ("demand", "search", "workload"):
        for direction, sign in (("minus20", -1), ("plus20", 1)):
            scenarios[name + "_" + direction] = score + sign * p("sensitivity_change") * components[name]
    sensitivity = {name: {"score": wire(value), "display_score": decimal(value), "level": level(value, thresholds)}
                   for name, value in scenarios.items()}
    return {"score": wire(score), "display_score": decimal(score), "level": level(score, thresholds),
            "components": {name: wire(value) for name, value in components.items()},
            "boundary_margin": wire(margin), "near_boundary": margin <= p("boundary_warning"),
            "sensitivity": sensitivity,
            "sensitivity_levels": [min(row["level"] for row in sensitivity.values()),
                                   max(row["level"] for row in sensitivity.values())]}


def rate_profile(profile):
    """Pure score reducer. Its input is reconstructed, not a trusted wire form."""
    definition = method()
    params = definition["parameters"]
    p = lambda name: _parameter(params, name)
    shape, waves = profile["structure"], profile["waves"]
    if not waves or sum(w["new_singletons"] for w in waves) != shape["cells"]:
        raise InvalidProof("Only a complete productive trajectory can be rated")
    peak = F()
    strong = narrow = pairs = spans = max_pair_cost = max_line_family = 0
    trajectory = []
    for wave in waves:
        family = wave["family"]
        q, gd = F(*wave["offer"]), F(*wave["domain_gain"])
        gz = F(wave["new_singletons"], wave["open_cells"])
        gain = p("singleton_gain_weight") * gz + p("domain_gain_weight") * gd
        h = wave["undetermined_blocks"]
        if type(h) is not int or h < 0 or not all(0 <= v <= 1 for v in (q, gd, gz, gain)):
            raise InvalidProof("Invalid reconstructed preview signals")
        load = p("search_load_floor") + (1 - p("search_load_floor")) * h / (h + p("search_load_offset"))
        strain = (1 - q) * (1 - gain) * load if family != "E0" else F()
        is_narrow = family != "E0" and q <= p("narrow_offer") and gain <= p("narrow_gain")
        t = technique_cost(family, wave["pair_cost"] if family == "R4" else None, definition)
        if family == "R4":
            pairs += 1
            max_pair_cost = max(max_pair_cost, wave["pair_cost"])
        else:
            max_line_family = max(max_line_family, int(family[1]))
        peak = max(peak, strain)
        strong += family in ("E2", "E3", "R4")
        narrow += is_narrow
        spans += wave["fill_spans"] + wave["empty_spans"]
        trajectory.append({**wave, "singleton_gain": wire(gz), "effective_gain": wire(gain),
                           "search_load": wire(load), "strain": wire(strain),
                           "technique_cost": wire(t), "narrow": bool(is_narrow)})
    metrics = {"strong_waves": strong, "narrow_waves": narrow, "pair_waves": pairs,
               "max_pair_cost": max_pair_cost, "max_line_family": max_line_family,
               "spans": spans, "peak_strain": wire(peak), "wave_count": len(waves)}
    scored = scores(metrics, shape, definition)
    if F(*scored["components"]["technique"]) != max(F(*row["technique_cost"]) for row in trajectory):
        raise InvalidProof("Technique maximum differs from its aggregate")
    return {"format": "picross-difficulty-preview-rating-v1", "method": METHOD_ID, **scored,
            "metrics": metrics, "structure": shape, "trajectory": trajectory,
            "calibration": "uncalibrated_orientation", "estimated_minutes": None}


def rate(puzzle, trace, budget=None):
    """Rate a verified solved trace; incomplete results deliberately have no grade."""
    if trace.get("status") != "solved":
        return None
    return rate_profile(measure(puzzle, trace, budget))
