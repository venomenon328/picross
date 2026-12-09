"""Synthetic registered 0.4 values for the temporary stored-value reader.

The values are structurally consistent and bound to the synthetic definition,
but they are written directly: no old calculator exists or is invoked. Remove
this module with catalog_legacy.py (SD2-Integration C-V01-01).
"""
from fractions import Fraction as F
import hashlib

from tools.puzzle_production import catalog_legacy as legacy, catalog_rating as rating, puzzle_record
from tools.puzzle_production.analysis_io import source_binding
from tools.puzzle_production.contract import digest
from tools.puzzle_production.sd2_contract import analysis_input
from tools.puzzle_production.sd2_profiles import structure


def difficulty(definition_bytes, *, level=2, rating_revision=1):
    data, puzzle, _, _ = rating.definition(definition_bytes, method=legacy.METHOD_ID)
    result_hash = hashlib.sha256(b"synthetic-0.4-result" + definition_bytes).hexdigest()
    shape = structure(puzzle)
    compact = {"result_hash": result_hash, "analysis_hash": digest(analysis_input(puzzle)),
               "trace_hash": hashlib.sha256(b"trace").hexdigest(), "profiles_hash": hashlib.sha256(b"profiles").hexdigest(),
               "status": "solved", "reason": None, "line_analysis_complete": True, "line_fixpoint_confirmed": True,
               "deduction_complete": True, "r4": None, "structure": shape, "wave_count": 2,
               "new_singletons": shape["cells"]}
    lower, upper = [level - 1, 1] if level > 1 else None, [level, 1] if level < 5 else None
    s = F(4 * level - 3, 4)
    wire = lambda f: [f.numerator, f.denominator]
    d_lower = wire(s - (level - 1)) if lower else None
    d_upper = wire(level - s) if upper else None
    nearest = min((F(*d) for d in (d_lower, d_upper) if d), default=None)
    assessment = {"contributions": {"demand": wire(s - F(1, 4)), "search": [1, 4], "workload": [0, 1]},
                  "score": wire(s), "level": level, "without_workload": wire(s), "level_without_workload": level,
                  "boundaries": {"lower": lower, "upper": upper, "distance_lower": d_lower, "distance_upper": d_upper,
                                 "nearest_distance": wire(nearest) if nearest is not None else None},
                  "signals": {"highest_family": "E1", "fluent": False, "context": [0, 1], "peak_search": [1, 4],
                              "narrow_waves": 0, "longest_narrow_run": 0, "spans": 3, "raw_workload": [0, 1],
                              "workload_guard": "none", "workload_ceiling": 5}}
    result = {"format": legacy.RESULT_FORMAT, "method": legacy.METHOD_ID, "method_hash": legacy.METHOD_HASH,
              "analysis_result_hash": result_hash, "status": "rated", "reason": "complete_line",
              "profile_scope": "complete_line", "assessment": assessment, "confidence": "medium",
              "estimated_minutes": None, "explanation": legacy.EXPLANATION +
              "Demand, search and bounded workload use independently checked line profiles."}
    embedded = rating.hashed({"format": legacy.RATING_FORMAT, "method": legacy.METHOD_ID,
                              "method_hash": legacy.METHOD_HASH, "analysis_result_hash": result_hash,
                              "source": source_binding(definition_bytes, data, puzzle, "runtime"),
                              "result": result}, "rating_hash")
    return {"rating_revision": rating_revision, "logic_binding": {"matrix_hash": digest(data["solution"])},
            "rating": embedded, "compact_analysis": compact}


def register_legacy(root, identifier, *, level=2):
    """Replace one registered synthetic value by a stored 0.4 value and resync runtime."""
    from tools.puzzle_production import content_registry
    path = root / puzzle_record.path(identifier)
    record = puzzle_record.decode(path.read_bytes(), identifier)
    definition = (root / record["definition"]["file"]).read_bytes()
    record["difficulty"] = difficulty(definition, level=level, rating_revision=record["difficulty"]["rating_revision"])
    path.write_bytes(puzzle_record.encode(record))
    content_registry.sync_runtime(root)
    return record
