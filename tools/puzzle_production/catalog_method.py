"""Explicit, snapshot-bound production default; importing this module activates nothing."""
import argparse
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from pathlib import Path

from .authoring_package import require, sha, relative
from .contract import Aborted, InvalidInput, canonical_bytes, digest, exact_keys, integer
from . import catalog_io as io
from . import operation_diagnostics as diagnostic
from .difficulty_preview_rating import METHOD_ID as NEW

# Sole calculation method. Its definition bytes stay fixed; the default record
# establishes the productive role (SD2-Integration C-V01-01/C-V01-04).
METHODS = (NEW,)
# Closed identity of the predecessor default. Reading it never loads an old
# calculator or freeze resource; it is accepted only as an activation predecessor.
LEGACY = "picross-difficulty-0.4"
LEGACY_HASH = "5508f0742aa858a6adc31aa621433e68298b915fb0fd6b8d9e74e576ba87caaf"
PREDECESSOR = "picross-difficulty-orientation-v2"
PREDECESSOR_HASH = "3760676f6f73b5e48ca7ae6f8ff3b0e579722279da029f86d6416fe0040f1f06"
PATH = "content/difficulty-method.json"
FORMAT = "picross-difficulty-default-v1"
IMAGE_PLAN = "picross-puzzle-method-plan-v1"
LIMIT = 4096
PLAN_LIMIT = 16 * 1024 * 1024
_batch = ContextVar("catalog_method_read_batch", default=None)


@contextmanager
def _read_batch():
    if _batch.get() is not None:
        yield
        return
    data_token = io._operation_data.set({"json": {}, "json_bytes": 0}) if io._operation_data.get() is None else None
    token = _batch.set({})
    try:
        yield
    finally:
        _batch.reset(token)
        if data_token is not None: io._operation_data.reset(data_token)


def bound_validation(function):
    """Share one read-only data view for nested pure validation."""
    @wraps(function)
    def wrapped(*args, **kwargs):
        with _read_batch():
            return function(*args, **kwargs)
    return wrapped


@diagnostic.measured("Method definition", "method_validations")
def method_hash(method):
    """Hash of the sole supported calculation method; any other method fails."""
    require(method == NEW, "Unsupported difficulty method")
    from .difficulty_preview_rating import METHOD_HASH, method as definition
    # Reopen the fixed definition on every use: no path/mtime/success cache.
    require(digest(definition()) == METHOD_HASH, "Unknown or changed difficulty method definition")
    return METHOD_HASH


def stored_hash(method):
    """Closed identity of a method whose stored values may still be read."""
    if method == LEGACY:
        return LEGACY_HASH
    return method_hash(method)


def validate(value, *, predecessor=False):
    """Validate the productive default or the exact predecessor method identity."""
    from . import catalog_rating as rating
    exact_keys(value, {"format", "revision", "method", "method_hash", "previous_record_hash", "activation_hash", "record_hash"})
    require(value["format"] == FORMAT and len(canonical_bytes(value)) + 1 <= LIMIT, "Invalid production default format/size")
    integer(value["revision"], 1, 1000000, "default revision")
    require(value["method"] == NEW or predecessor and value["method"] == PREDECESSOR, "Unsupported production default method")
    require(sha(value["method_hash"]) == (PREDECESSOR_HASH if value["method"] == PREDECESSOR else method_hash(NEW)), "Wrong production default method")
    if value["revision"] == 1:
        require(value["previous_record_hash"] is None, "First default has a predecessor")
    else:
        sha(value["previous_record_hash"])
    sha(value["activation_hash"])
    rating.check_hash(value, "record_hash")
    return value


def from_bytes(raw, *, predecessor=False):
    if raw is None: return None
    return validate(io.json_bytes(raw, LIMIT), predecessor=predecessor)


def load(root, *, predecessor=False):
    directory = io.safe(root, "content")
    for entry in directory.iterdir():
        require(entry.name.casefold() != "difficulty-method.json" or entry.name == "difficulty-method.json",
                "Aliased production default source")
    return from_bytes(io.read(root, PATH, LIMIT, missing=True), predecessor=predecessor)


def current(record, *, predecessor=False):
    """The active default. A missing or non-v3 record is an error, never a fallback."""
    require(record is not None, "Missing production difficulty default")
    validate(record, predecessor=predecessor)
    return {"method": record["method"], "method_hash": record["method_hash"],
            "record_hash": record["record_hash"], "revision": record["revision"]}


def source_hashes(snapshot, plan_format=None):
    from . import catalog_transaction as tx
    require(plan_format in (None,IMAGE_PLAN), "Use a current activation plan")
    return tx.image_snapshot(snapshot)["sources"]


def validate_plan(value):
    from .catalog_rating import check_hash
    exact_keys(value, {"format", "expected", "target", "sources", "result_hash"})
    require(value["format"] == IMAGE_PLAN and len(canonical_bytes(value)) + 1 <= PLAN_LIMIT, "Invalid activation plan format/size")
    exact_keys(value["expected"], {"method", "method_hash", "record_hash", "revision"})
    exact_keys(value["target"], {"method", "method_hash"})
    # The only supported transition is the closed orientation-v2 predecessor to orientation v3.
    require(value["expected"]["method"] == PREDECESSOR and value["expected"]["method_hash"] == PREDECESSOR_HASH and
            value["target"]["method"] == NEW and value["target"]["method_hash"] == method_hash(NEW),
            "Activation must move the orientation-v2 predecessor to orientation v3")
    sha(value["expected"]["record_hash"])
    integer(value["expected"]["revision"], 1, 999999, "expected default revision")
    sources = value["sources"]
    require(isinstance(sources, dict) and PATH in sources and len(sources) <= 110005, "Invalid activation sources")
    for name, checksum in sources.items():
        relative(name)
        if checksum is not None: sha(checksum)
    check_hash(value, "result_hash")
    return value


def plan(root, target_hash):
    from . import catalog_transaction as tx, catalog_rating as rating
    target = NEW
    require(sha(target_hash) == method_hash(target), "Wrong target method hash")
    snapshot = tx.capture(root)
    before = current(from_bytes(snapshot["texts"][PATH], predecessor=True), predecessor=True)
    require(before["method"] == PREDECESSOR, "Default is already orientation v3 or unexpected")
    return validate_plan(rating.hashed({"format": IMAGE_PLAN, "expected": before,
        "target": {"method": target, "method_hash": target_hash}, "sources": source_hashes(snapshot)}, "result_hash"))


def record_for(plan, previous):
    from .catalog_rating import hashed
    return validate(hashed({"format": FORMAT, "revision": previous["revision"] + 1,
        **plan["target"], "previous_record_hash": previous["record_hash"],
        "activation_hash": plan["result_hash"]}, "record_hash"))


def adopt(root, value, *, apply=True, fail_step=None):
    from . import catalog_transaction as tx
    value = validate_plan(value)
    snapshot = tx.capture(root)
    previous = from_bytes(snapshot["texts"][PATH], predecessor=True)
    sources = source_hashes(snapshot, value["format"])
    if previous and previous["activation_hash"] == value["result_hash"]:
        require(all(previous[k] == v for k, v in value["target"].items()) and
                previous["previous_record_hash"] == value["expected"]["record_hash"] and
                previous["revision"] == value["expected"]["revision"] + 1 and
                snapshot["texts"][PATH] == canonical_bytes(previous) + b"\n", "Foreign activation result")
        sources[PATH] = value["sources"][PATH]
        require(sources == value["sources"], "Checkout changed since activation")
        return {"status": "no-op", "method": previous["method"]}
    require(current(previous, predecessor=True) == value["expected"] and sources == value["sources"], "Stale activation plan")
    record = record_for(value, previous)
    journal = tx.record_journal(snapshot["texts"],{PATH:canonical_bytes(record)+b"\n"},operation="method-activation")
    if apply: tx.execute(root, journal, fail_step=fail_step)
    return {"status": "activated" if apply else "planned-activation", "method": record["method"], "record_hash": record["record_hash"]}


def main(argv=None):
    import json
    from .catalog_analysis import write_new, work_directory, safe_external
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--checkout", type=Path, required=True)
    p.add_argument("--target-method-hash", required=True)
    p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("adopt")
    p.add_argument("--checkout", type=Path, required=True)
    p.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        root = io.external(args.checkout)
        if args.command == "plan":
            result = plan(root, args.target_method_hash)
            write_new(work_directory(args.output, root), canonical_bytes(result) + b"\n")
        else:
            path = safe_external(args.plan)
            raw = io.read(path.parent, path.name, PLAN_LIMIT)
            result = adopt(root, io.json_bytes(raw, PLAN_LIMIT))
        print(json.dumps(result, sort_keys=True))
        return 0
    except (InvalidInput, Aborted, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}))
        return 4 if isinstance(exc, Aborted) else 2


if __name__ == "__main__":
    raise SystemExit(main())
