"""Independent complete line/tier replay; never imports the preview generator."""
from __future__ import annotations

from .contract import Aborted, Clue, InvalidProof, canonical_bytes, digest, exact_keys, validate_logic
from .difficulty_preview_trace import REASONS, header, pair_event, pair_groups, pair_wave
from .paired_verifier import justified_pair
from .sd2_contract import AnalysisBudget, BYTE_LIMIT, apply_changes
from .sd2_verifier import expected_wave as expected_line_wave


def justified_cost(clues, domains, budget):
    """Independent interval-set census of locally ambiguous clue blocks."""
    blocks = [(c.length, c.color) if isinstance(c, Clue) else (c, 2) for c in clues]
    separators = [int(a[1] == b[1]) for a, b in zip(blocks, blocks[1:])]
    ambiguous = 0
    for index, (length, color) in enumerate(blocks):
        prefix = sum(b[0] for b in blocks[:index]) + sum(separators[:index])
        suffix = sum(b[0] for b in blocks[index + 1:]) + sum(separators[index:])
        live = set()
        for start in range(prefix, len(domains) - suffix - length + 1):
            budget.work()
            cells = frozenset(range(start, start + length))
            left, right = min(cells) - 1, max(cells) + 1
            if not all(domains[position] & color for position in cells):
                continue
            if any(domains[position] == color for position in (left, right) if position in range(len(domains))):
                continue
            required = []
            if index and separators[index - 1]:
                required.append(left)
            if index < len(separators) and separators[index]:
                required.append(right)
            if any(position not in range(len(domains)) or not domains[position] & 1 for position in required):
                continue
            live.add(cells)
        ambiguous += len(live) > 1
    return sum(domain.bit_count() > 1 for domain in domains) + 2 * ambiguous


def expected_pair_wave(puzzle, grid, budget):
    # Neither a claimed cost nor a claimed winning pair narrows this search.
    for cost, candidates in pair_groups(puzzle, grid, budget, justified_cost):
        productive = []
        for axis, first, second in candidates:
            support = justified_pair(puzzle, grid, axis, first, second, budget)
            event = pair_event(grid, axis, first, second, support)
            if event["changes"]:
                productive.append(event)
        budget.check()
        if productive:
            return pair_wave(grid, cost, productive)
    return None


def expected_wave(puzzle, grid, budget):
    line = expected_line_wave(puzzle, grid, budget)
    return line if line is not None else expected_pair_wave(puzzle, grid, budget)


def verify_trace(puzzle, trace, budget=None):
    puzzle = validate_logic(puzzle.to_wire())
    budget = budget if budget is not None else AnalysisBudget()
    obj = exact_keys(trace, {"format", "method", "logic_hash", "status", "reason", "waves", "final_domains"}, InvalidProof)
    if len(canonical_bytes(obj)) > BYTE_LIMIT:
        raise InvalidProof("Preview trace exceeds its byte limit")
    for key, value in header(puzzle).items():
        if digest(obj[key]) != digest(value):
            raise InvalidProof(f"Wrong preview trace binding: {key}")
    if not isinstance(obj["waves"], list) or len(obj["waves"]) > puzzle.max_proof_steps:
        raise InvalidProof("Invalid preview wave count")
    grid = puzzle.unknown_grid()
    for index, wave in enumerate(obj["waves"]):
        if index >= budget.max_waves:
            raise Aborted("wave_limit")
        expected = expected_wave(puzzle, grid, budget)
        if expected is None or any(c["after"] == 0 for c in expected["changes"]):
            raise InvalidProof("Progress claimed beyond a fixpoint or contradiction")
        if digest(wave) != digest(expected):
            raise InvalidProof("Wrong family/cost, missing cheaper progress or incomplete simultaneous tier")
        grid = apply_changes(grid, expected["changes"])
    if digest(obj["final_domains"]) != digest(grid):
        raise InvalidProof("Preview final domains differ from checked wave replay")
    status = obj["status"]
    if status == "aborted":
        if obj["reason"] not in REASONS:
            raise InvalidProof("Invalid preview abort reason")
    else:
        if status not in ("solved", "stalled", "contradiction") or obj["reason"] is not None:
            raise InvalidProof("Invalid preview status/reason")
        expected = expected_wave(puzzle, grid, budget)
        if status == "contradiction":
            if expected is None or not any(c["after"] == 0 for c in expected["changes"]):
                raise InvalidProof("No independently confirmed contradiction")
        else:
            if expected is not None:
                raise InvalidProof("Claimed fixpoint still permits line or paired progress")
            solved = all(d.bit_count() == 1 for row in grid for d in row)
            if solved != (status == "solved"):
                raise InvalidProof("Preview completeness and status disagree")
    budget.check()
    complete = status == "solved"
    return {"trace_verified": True, "status": status, "deduction_complete": complete,
            "line_analysis_complete": complete and all(w["family"] != "R4" for w in obj["waves"])}
