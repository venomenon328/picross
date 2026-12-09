"""Pure wire helpers for the orientation preview; no deduction implementation."""
from __future__ import annotations

from collections import defaultdict
from itertools import combinations

from .contract import digest

from .difficulty_preview_rating import METHOD_ID as METHOD
TRACE = "picross-difficulty-preview-trace-v1"
REASONS = ("time_limit", "work_limit", "rule_work_limit", "wave_limit",
           "trace_byte_limit", "cancelled", "memory_limit", "pair_work_limit",
           "pair_memory_limit")


def header(puzzle):
    return {"format": TRACE, "method": METHOD, "logic_hash": digest(puzzle.to_wire())}


def pair_groups(puzzle, grid, budget, line_cost):
    """Group all open-line pairs; the caller owns the cost derivation."""
    groups = defaultdict(list)
    for axis, count in (("row", puzzle.height), ("column", puzzle.width)):
        costs = {}
        for index in range(count):
            budget.check()
            clues, domains = puzzle.line(grid, axis, index)
            if any(d.bit_count() > 1 for d in domains):
                costs[index] = line_cost(clues, domains, budget)
        for first, second in combinations(costs, 2):
            groups[costs[first] + costs[second]].append((axis, first, second))
    for cost in sorted(groups):
        yield cost, groups[cost]


def pair_event(grid, axis, first, second, supports):
    changes = []
    for index, support in zip((first, second), supports):
        for offset, permitted in enumerate(support):
            row, column = (index, offset) if axis == "row" else (offset, index)
            before = grid[row][column]
            after = before & permitted
            if after != before:
                changes.append({"row": row, "column": column, "before": before, "after": after})
    changes.sort(key=lambda c: (c["row"], c["column"]))
    return {"axis": axis, "first": first, "second": second, "changes": changes}


def pair_wave(grid, cost, pairs):
    """Intersect every productive projection on the same immutable pre-state."""
    intersection = {}
    for pair in pairs:
        for change in pair["changes"]:
            position = (change["row"], change["column"])
            intersection[position] = intersection.get(position, change["before"]) & change["after"]
    changes = [{"row": row, "column": column, "before": grid[row][column], "after": after}
               for (row, column), after in sorted(intersection.items())]
    return {"family": "R4", "cost": cost, "pairs": pairs, "changes": changes}
