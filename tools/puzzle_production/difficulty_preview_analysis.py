"""Unknown-start orientation analysis, including synchronous cheapest pair tiers."""
from __future__ import annotations

from .contract import Aborted, Clue, canonical_bytes, validate_logic
from .difficulty_preview_trace import header, pair_event, pair_groups, pair_wave
from .paired_solver import pair_support
from .sd2_analysis import next_wave as line_wave
from .sd2_contract import AnalysisBudget, BYTE_LIMIT, apply_changes


def local_cost(clues, domains, budget):
    """u + 2b for one line, using local SD2 L(i), before any pair deduction."""
    blocks = [(c.length, c.color) if isinstance(c, Clue) else (c, 2) for c in clues]
    gaps = [int(a[1] == b[1]) for a, b in zip(blocks, blocks[1:])]
    ambiguous = 0
    left = 0
    for index, (length, color) in enumerate(blocks):
        right = len(domains) - sum(b[0] for b in blocks[index:]) - sum(gaps[index:])
        choices = 0
        for start in range(left, right + 1):
            budget.work()
            end = start + length
            if any(not domains[p] & color for p in range(start, end)):
                continue
            if (start and domains[start - 1] == color) or (end < len(domains) and domains[end] == color):
                continue
            if index and gaps[index - 1] and (start == 0 or not domains[start - 1] & 1):
                continue
            if index < len(gaps) and gaps[index] and (end == len(domains) or not domains[end] & 1):
                continue
            choices += 1
        ambiguous += choices > 1
        left += length + (gaps[index] if index < len(gaps) else 0)
    return sum(d.bit_count() > 1 for d in domains) + 2 * ambiguous


def next_pair_wave(puzzle, grid, budget):
    for cost, group in pair_groups(puzzle, grid, budget, local_cost):
        productive = []
        for axis, first, second in group:
            supports = pair_support(puzzle, grid, axis, first, second, budget)
            event = pair_event(grid, axis, first, second, supports)
            if event["changes"]:
                productive.append(event)
        budget.check()
        if productive:
            return pair_wave(grid, cost, productive)
    return None


def next_wave(puzzle, grid, budget):
    wave = line_wave(puzzle, grid, budget)
    return wave if wave is not None else next_pair_wave(puzzle, grid, budget)


def analyze(puzzle, budget=None):
    """Return an untrusted full trace. A separate checker must approve it."""
    puzzle = validate_logic(puzzle.to_wire())
    budget = budget if budget is not None else AnalysisBudget()
    grid = puzzle.unknown_grid()
    waves = []
    trace = {**header(puzzle), "waves": waves, "status": "aborted", "reason": None,
             "final_domains": grid}
    byte_count = len(canonical_bytes(trace)) + 1024
    try:
        while True:
            wave = next_wave(puzzle, grid, budget)
            if wave is None:
                trace["status"] = "solved" if all(d.bit_count() == 1 for row in grid for d in row) else "stalled"
                break
            if any(c["after"] == 0 for c in wave["changes"]):
                trace["status"] = "contradiction"
                break
            wave_bytes = len(canonical_bytes(wave)) + 1
            if byte_count + wave_bytes > BYTE_LIMIT:
                raise Aborted("trace_byte_limit")
            if len(waves) >= budget.max_waves:
                raise Aborted("wave_limit")
            updated = apply_changes(grid, wave["changes"])
            budget.check()
            # A resource limit never publishes a partially evaluated cost tier.
            waves.append(wave)
            grid = updated
            byte_count += wave_bytes
    except (Aborted, MemoryError, KeyboardInterrupt) as exc:
        reason = ("memory_limit" if isinstance(exc, MemoryError) else
                  "cancelled" if isinstance(exc, KeyboardInterrupt) else str(exc))
        trace.update(status="aborted", reason=reason)
    trace["final_domains"] = grid
    return trace
