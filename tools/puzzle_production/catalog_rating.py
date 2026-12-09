"""Shared catalog difficulty helpers, method dispatch and source binding.

Only explicit analysis/import replays evidence. All other functions validate
data and arithmetic, not deductions. Hashes are provenance, never signatures.
"""
from copy import deepcopy
import hashlib
import json

from .authoring_package import ID, require, sha
from .contract import canonical_bytes, digest, exact_keys, integer
from . import catalog_orientation as orientation, catalog_legacy as legacy

LIMIT = 96 * 1024
FIELDS = {"current_source", "logic_binding", "rating", "compact_analysis"}
CHECKED = orientation.CHECKED


def bytes_json(raw, limit=LIMIT):
    require(isinstance(raw, bytes) and len(raw) <= limit, "Difficulty file exceeds resource limit")
    def unique_pairs(pairs):
        result = {}
        for key, item in pairs:
            require(key not in result, "Duplicate difficulty JSON key: " + key)
            result[key] = item
        return result
    def constant(value):
        raise ValueError("Nonfinite difficulty JSON: " + value)
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs, parse_constant=constant)
    canonical_bytes(value)  # also rejects overflowed floats
    return value


def encoded(value):
    raw = canonical_bytes(value) + b"\n"
    require(len(raw) <= LIMIT, "Difficulty file exceeds 96 KiB")
    return raw


def read_file(path, limit=LIMIT):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, "Difficulty file exceeds resource limit")
    return raw


def hashed(value, field):
    return {**value, field: digest(value)}


def check_hash(value, field):
    require(sha(value[field]) == digest({k: v for k, v in value.items() if k != field}),
            "Wrong difficulty " + field)


def identity(value):
    require(isinstance(value, str) and ID.fullmatch(value), "Invalid difficulty puzzle ID")
    return value


def source(value):
    exact_keys(value, {"id", "runtime_revision", "definition_sha256"})
    identity(value["id"])
    integer(value["runtime_revision"], 1, 1000000, "rating runtime revision")
    sha(value["definition_sha256"])
    return value


def binding(value):
    exact_keys(value, {"analysis_hash", "matrix_hash"})
    for v in value.values(): sha(v)
    return value


def mode(value):
    require(value in ("mono", "color"), "Explicit production mode must be mono or color")
    return value


def method(value):
    if value.get("format") == "picross-current-difficulty-v1": return value["method"]
    require(value.get("format") == orientation.CHECKED, "Unknown catalog difficulty format")
    return orientation.METHOD_ID


def definition(raw, *, method=orientation.METHOD_ID):
    """Parse a runtime definition and derive its method-specific logic binding."""
    from .analysis_io import runtime_logic, check_target
    data = bytes_json(raw, 2 * 1024 * 1024)
    puzzle = runtime_logic(data)
    identity(data["id"])
    # Pure matrix/clue consistency; unknown domains supply no deduction claims.
    check_target(data, "runtime", puzzle, {"status": "stalled", "final_domains": puzzle.unknown_grid()})
    if method == orientation.METHOD_ID:
        normalized = puzzle.to_wire()
    else:
        require(method == legacy.METHOD_ID, "Unsupported difficulty method")
        from .sd2_contract import analysis_input
        normalized = analysis_input(puzzle)
    return (data, puzzle,
            {"id": data["id"], "runtime_revision": data["revision"],
             "definition_sha256": hashlib.sha256(raw).hexdigest()},
            {"analysis_hash": digest(normalized), "matrix_hash": digest(data["solution"])})


def boolean(value):
    require(type(value) is bool, "Expected difficulty boolean")


def validate(value, *, active=True, definition_bytes=None, production_mode=None):
    if isinstance(value, dict) and value.get("format") == "picross-current-difficulty-v1":
        from .current_rating import validate as current
        return current(value, definition_bytes=definition_bytes, production_mode=production_mode, active=active)
    require(not active, "Expected current assessment envelope")
    # Older checked generations (v1-v3) cannot authorize a new write.
    require(isinstance(value, dict) and value.get("format") == orientation.CHECKED, "Unknown or obsolete catalog difficulty format")
    return orientation.validate_checked(value, definition_bytes=definition_bytes, production_mode=production_mode)


def project(value):
    return project_rating(value["rating"])


def embedded_method(rating):
    method = rating["method"]
    return method.get("id") if isinstance(method, dict) else method


def project_rating(rating):
    method = embedded_method(rating)
    if method == orientation.METHOD_ID:
        return orientation.project(rating)
    require(method == legacy.METHOD_ID, "Unsupported difficulty method")
    return legacy.project(rating)


def import_bundle(input_path, bundle, *, budget=None):
    return orientation.import_bundle(input_path, bundle, budget=budget)


def rebind_checked(value, raw, *, production_mode):
    validate(value, active=False)
    require(value.get("production_mode") == mode(production_mode), "Rebind changes or lacks production mode; new analysis required")
    _, _, current, logic = definition(raw, method=method(value))
    require(value["current_source"]["id"] == current["id"] and value["logic_binding"] == logic, "Rebind changes logic or target matrix")
    new = deepcopy(value)
    new["current_source"] = current
    field = "record_hash" if new["format"] == "picross-current-difficulty-v1" else "checked_hash"
    new.pop(field)
    return validate(hashed(new,field),active=False,definition_bytes=raw)


def active_record(checked, previous=None, *, report=None, kind="analysis"):
    from . import current_rating
    if previous is None and checked.get('format') == current_rating.FORMAT:
        from .current_qualification import delivery_rating
        qualified = delivery_rating(checked)
        if qualified is not None:
            return qualified
    value = checked if checked.get("format") == current_rating.FORMAT else current_rating.from_checked(checked)
    return current_rating.active(value,previous)
