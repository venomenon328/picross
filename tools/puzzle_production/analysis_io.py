"""Shared runtime-input adapter, source binding, target check and R4 evidence check.

Never reads registries or production packages. The former SD 0.3 bundle
analyzer is retired; orientation v3 and SD2 bundles use these helpers.
"""
from __future__ import annotations

import hashlib
import re

from .contract import (InvalidInput, InvalidProof, digest, exact_keys, integer,
                       selected_profile, validate_logic, wire_grid)


def _bytes(path, limit):
    if path.is_symlink():
        raise InvalidInput("Analysis inputs and bundle members must not be symlinks")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise InvalidInput(f"File exceeds {limit} bytes")
    return raw


def _binding(raw):
    return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def runtime_logic(raw):
    """Extract hints only. No access to the solution, assets, registry or mode."""
    exact_keys(raw, {"schema", "id", "revision", "width", "height", "palette",
                     "solution", "rows", "columns", "reveal"})
    integer(raw["schema"], 2, 2, "runtime schema")
    width = integer(raw["width"], 1, 50, "runtime width")
    height = integer(raw["height"], 1, 50, "runtime height")
    integer(raw["revision"], 1, 1_000_000, "runtime revision")
    if not isinstance(raw["id"], str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", raw["id"]):
        raise InvalidInput("Invalid runtime identity")
    palette = raw["palette"]
    if not isinstance(palette, list) or not 1 <= len(palette) <= 8:
        raise InvalidInput("Expected 1..8 runtime foreground colors")
    ids = []
    for entry in palette:
        exact_keys(entry, {"id", "color", "symbol"})
        ids.append(integer(entry["id"], 1, len(palette), "runtime color ID"))
        if not isinstance(entry["color"], str) or not re.fullmatch(r"[0-9a-fA-F]{6}", entry["color"]):
            raise InvalidInput("Invalid runtime RGB")
        if not isinstance(entry["symbol"], str) or len(entry["symbol"]) != 1:
            raise InvalidInput("Invalid runtime symbol")
    if sorted(ids) != list(range(1, len(palette) + 1)):
        raise InvalidInput("Runtime IDs must be exactly 1..K")
    colors = [f"c{i}" for i in range(1, len(palette) + 1)]

    def clues(lines, count):
        if not isinstance(lines, list) or len(lines) != count:
            raise InvalidInput("Wrong runtime clue line count")
        result = []
        for line in lines:
            if not isinstance(line, list) or len(line) > 100:
                raise InvalidInput("Invalid runtime clue line")
            row = []
            for clue in line:
                exact_keys(clue, {"length", "color"})
                color = integer(clue["color"], 1, len(colors), "clue color")
                length = integer(clue["length"], 1, 100, "clue length")
                row.append({"length": length, "color": f"c{color}"})
            result.append(row)
        return result

    return validate_logic({"format": "picross-logic-v2", "width": width, "height": height,
        "colors": colors, "empty": "empty", "initial_domain": ["empty", *colors],
        "rules": {"id": "color-gap-v1", "same_color_gap": 1, "different_color_gap": 0},
        "row_clues": clues(raw["rows"], height), "column_clues": clues(raw["columns"], width)})


def source_logic(raw, kind):
    if kind == "runtime":
        return runtime_logic(raw)
    if kind != "logic":
        raise InvalidInput("Input kind must be logic or runtime")
    return validate_logic(raw)


def source_binding(raw_bytes, raw, puzzle, kind):
    return {**_binding(raw_bytes), "kind": kind, "engine_logic_hash": puzzle.logic_hash,
            "definition_id": raw["id"] if kind == "runtime" else None,
            "runtime_revision": raw["revision"] if kind == "runtime" else None,
            "production_mode": "unknown" if kind == "runtime" else
                               "mono" if puzzle.format == "picross-logic-v1" else "color"}


def check_target(raw, kind, puzzle, trace):
    if kind != "runtime":
        return "not_supplied"
    # Deliberately called after deduction, never from runtime_logic/analyze.
    matrix = raw["solution"]
    if not isinstance(matrix, list) or len(matrix) != puzzle.height:
        raise InvalidInput("Invalid runtime solution shape")
    masks = []
    for row in matrix:
        if not isinstance(row, list) or len(row) != puzzle.width:
            raise InvalidInput("Invalid runtime solution shape")
        masks.append([1 << integer(v, 0, len(puzzle.colors), "solution color") for v in row])
    from .verifier import _matches_clues
    for axis, count in (("row", puzzle.height), ("column", puzzle.width)):
        for i in range(count):
            clues, cells = puzzle.line(masks, axis, i)
            if not _matches_clues(cells, clues):
                raise InvalidInput("Runtime solution does not match the input clues")
    if any(not (mask & target) for row, targets in zip(trace["final_domains"], masks)
           for mask, target in zip(row, targets)):
        raise InvalidProof("Deduced domains exclude the separately checked target")
    return "matched_complete" if trace["status"] == "solved" else "compatible_partial"


def check_r4(puzzle, trace, proof, baseline, proof_binding, baseline_binding, budget):
    from .certification import LABEL, require_legacy
    from .verifier import verify
    if proof is None and baseline is None:
        return None
    if proof is None or baseline is None:
        raise InvalidInput("R4 requires both explicit proof and line baseline")
    if not isinstance(proof, dict) or not isinstance(baseline, dict):
        raise InvalidProof("R4 proof and baseline must be objects")
    require_legacy(puzzle, baseline)
    profile = "paired-lines-mono" if puzzle.format == "picross-logic-v1" else "paired-lines-color"
    if proof.get("format") != "picross-proof-v3" or proof.get("profile") != selected_profile(puzzle, profile):
        raise InvalidProof("R4 evidence requires the matching paired profile")
    base = verify(puzzle, baseline, budget)
    pair = verify(puzzle, proof, budget)
    needed = base["status"] == "stalled" and pair["certified"]
    if needed and trace["status"] != "stalled":
        raise InvalidProof("R4 necessity needs a completed, matching SD line fixpoint")
    if base["status"] in ("solved", "stalled") and trace["status"] in ("solved", "stalled"):
        if base["status"] != trace["status"] or digest(baseline["final_domains"]) != digest(
                wire_grid(trace["final_domains"], puzzle.colors)):
            raise InvalidProof("Independent line baseline and SD fixpoint disagree")
    return {"required": needed, "label": LABEL if needed else None,
            "necessity": "required" if needed else "not_required" if base["status"] == "solved" else "unproven",
            "proof": proof_binding, "baseline": baseline_binding,
            "proof_profile_hash": proof["profile_hash"], "baseline_profile_hash": baseline["profile_hash"],
            "proof_status": pair["status"], "baseline_status": base["status"],
            "proof_verified": True, "baseline_verified": True,
            "instrumentation": "separate_R4_evidence_not_synchronous_waves"}
