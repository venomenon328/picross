# Difficulty orientation v2

Scope: the fixed deterministic method `picross-difficulty-orientation-v2`. This contract owns its trajectory, measurements and score. Its productive use as the sole calculation method is approved; the integration and retirement implementation is pending under [SD2-Integration](SD2_INTEGRATION.md). [Catalogue reassessment and adoption](SD_CATALOG.md) are separate operations. The existing analyzer delivery is [#1132](https://github.com/venomenon328/picross/issues/1132).

## Status and identity

The delivered analyzer provides explicit single-input analysis and checking. It has not yet been wired as the productive default or into current rating readers. The approved next implementation uses this same fixed method throughout production, PW, PE and catalog tools, with the compact forms and bounded old-value reader defined by SD2-Integration. This specification activates nothing and writes no puzzle ratings. A real catalogue comparison, any later semantic boundary change and adoption remain separately commissioned.

The [method definition](../../tools/puzzle_production/difficulty_preview_method.json) fixes the current thresholds and all coefficients. Its canonical SHA-256 is pinned in the scorer. Reports bind both its actual bytes and the implementation source hashes; checking requires the same definition and implementation. A semantic revision needs a new method identity and a disclosed comparison. Productive activation preserves these definition bytes, including historical `preview` metadata and wire names; it does not retune the formula. V2 supersedes earlier calculation methods. Remove obsolete calculators/resources in the integration package while preserving existing stored 0.4 ratings and reusable deductions according to SD2-Integration.

All scores and decisions use reduced rational arithmetic. Decimal strings are display only. The method is a designed orientation model, not an empirically validated human scale, estimated solving time or confidence interval. There is no AI, CPU-time term, global color-count penalty or desired distribution of levels.

## Deterministic trajectory

Start with unknown domains and the input's existing monochrome or color-gap rules. Use the unchanged [SD2 E0–E3 deductions](SD2_ANALYZER.md), weakest productive family first. Each wave evaluates all lines against the same pre-state, intersects their effects simultaneously and restarts at E0.

At a complete E0–E3 fixpoint:

1. Enumerate all unordered pairs of open rows and all unordered pairs of open columns.
2. Assign cost `c = u + 2b`: `u` is the number of nonsingleton cells in the two lines; `b` counts their clue blocks with more than one locally valid SD2 `L(i)` start.
3. Process cost groups in ascending order using the existing [paired-line deductions](../production/PAIRED_LINES.md). Exhaust every candidate in a group on the same pre-state.
4. In the first productive group, intersect the projections of **all** productive pairs simultaneously. Record one R4 wave and restart E0. No costlier pair contributes to that wave.

The independent checker derives line deductions with the existing SD2 checker and pair projections with the existing paired checker. It independently derives local pair costs, exhausts every cheaper group and checks every member of the winning group. A claimed cost or pair list never narrows its search. Pure grouping and serialization helpers may be shared; generator deduction functions are not imported by the checker.

An incomplete cost group is discarded on resource exhaustion. A contradiction retains the last valid grid and is independently regenerated at that state. `solved` requires a complete checked fixpoint with every cell a singleton. `stalled`, `contradiction` and `aborted` have **no rating**. The runtime solution matrix is consulted only after deduction, to validate the resulting domains against the separately supplied target.

## Measurements

All measurements are reconstructed from the checked trajectory; stored metric claims are not trusted. For each productive wave, measure its pre-state:

| Symbol | Meaning |
| --- | --- |
| `q` | Productive open lines / all open lines. In a pair wave, count distinct involved lines in the selected productive pairs once. |
| `gZ` | Newly determined singleton cells / previously open cells. |
| `gD` | `sum((before_domain_size - after_domain_size)/(before_domain_size - 1)) / open_cells`. |
| `g` | Effective gain: `(3gZ + gD)/4`. Partial color exclusions therefore contribute less than fully determined cells. |
| `H` | Clue blocks with more than one locally valid SD2 start, across both axes in the current pre-state (`state.undetermined_blocks`). |
| `B` | Total row and column clue blocks in the original puzzle. |
| `N`, `L` | Raster cell count and longest axis. |
| `F` | Sum of SD2 fill and empty span proxies over the complete trajectory, including R4 waves. |

`H` describes remaining clue ambiguity; it excludes already uniquely placeable blocks on still-open lines. It is a proxy for search burden, not a count of human decisions. `F` is an orientation-neutral section proxy, not measured clicks. More colors can change deductions, clue structure and partial-domain progress; their count is not added independently.

## Score

The score is `D + S + W`. The technique and workload coefficients retain the exploratory V1 choices. Only the search load and its recurrence saturation change.

### Reasoning demand D

| Family | Technique cost |
| --- | --- |
| E0 | 0 |
| E1 | 1/4 |
| E2 | 3/2 |
| E3 | 9/4 |
| R4 with selected cost `c` | `2 + (3/4) max(0,c-8)/(c+8)` |

Let `T` be the maximum used technique cost and `k` the number of productive E2, E3 and R4 waves. Then:

`D = T + (1/2) max(0,k-1)/(k+3)`.

The most demanding step remains visible; repeated demanding phases add less than half a point. One small paired step does not automatically imply L5.

### Search effort S

For every non-E0 wave:

`a(H) = 1/2 + (1/2) H/(H+32)`

`s = (1-q)(1-g) a(H)`.

Let `P = max(s)`, with empty maximum zero, and let `n` count non-E0 waves with `q <= 1/4` and `g <= 1/4`. Then:

`S = (3/4) P + (1/4) n/(n+12)`.

The limited load factor reduces the weight of a small remaining search task without removing its technique cost or search peak. The offset 32 makes `a(32)=3/4`; this is an explicit modeling choice, not a measured human constant. Recurrence now reaches half its maximum after twelve narrow waves instead of four. The hard quarter thresholds remain a discontinuity in this descriptive count.

| Anchor | Value |
| --- | --- |
| `a(0)`, `a(8)`, `a(32)`, `a(96)` | `1/2`, `3/5`, `3/4`, `7/8` |
| Recurrence at `n=4`, `12`, `48` | `1/16`, `1/8`, `1/5` |

For an unchanged trajectory, V2 has `S <= S_V1`: it lowers small or short search burdens more strongly; large, sustained burdens approach the former value. It never raises a score relative to V1. V2 does not change the solving trajectory or fit parameters to individual catalogue puzzles.

### Workload W

`WB = (11/10) max(0,B-40)/(B+160)`

`WG = (1/4) max(max(0,N-100)/(N+400), max(0,L-10)/(L+20))`

`WF = (3/20) max(0,F-L)/(F+80)`

`W = WB + WG + WF`.

Clue count is the main workload term. Geometry combines its two correlated signals by maximum. Fragmentation has a smaller complementary weight. Workload remains below 1.5 points and also applies to fluent puzzles. This preserves the numerical distinction between easy puzzles of different detail and extent.

### Levels and diagnostic scenarios

The provisional boundaries remain **1, 2, 3 and 4**. Equality belongs to the higher level; all comparisons use exact scores. Mark the nearest boundary when the distance is at most 1/10. A rounded decimal cannot change the level.

Report baseline plus six independent sensitivity scenarios: D, S and W individually at minus/plus 20%, with all other terms unchanged. They do not change the official preview score or fit a coefficient. Their minimum/maximum levels describe sensitivity to chosen model weights, not a statistical confidence interval. Changing boundaries can alter labels; it cannot change the score ordering.

## Wire forms and limits

Inputs are the existing `picross-logic-v1/v2` clue-only forms or explicit schema-2 runtime definitions, under their existing limits. The bundle directory has exactly `input.json`, `logic.json`, `trace.json`, `report.json`. Input bytes are preserved; normalized logic excludes the target matrix. Paths reject symbolic links/reparse points, outputs must be new, JSON rejects duplicate keys and nonfinite numbers. Input limit is 2 MiB; trace/report limit is 64 MiB each.

| Form | Exact fields |
| --- | --- |
| `picross-difficulty-preview-trace-v1` | `format,method,logic_hash,status,reason,waves,final_domains` |
| Line wave | Existing SD2 `family,lines,changes` |
| R4 wave | `family,cost,pairs,changes`; `family=R4` |
| Pair | `axis,first,second,changes`; ordered distinct indices on one axis |
| Cell change | `row,column,before,after`; integer bitmask domains |
| `picross-difficulty-preview-report-v1` | `format,result,result_hash,source,files,verification,target_check,operation` |
| Result | `method,status,reason,trace_hash,rating` |
| Method identity | `id,definition,definition_sha256,implementation,implementation_hash` |
| Verification | `trace_verified,status,deduction_complete,line_analysis_complete` |
| `picross-difficulty-preview-rating-v1` | `format,method,score,display_score,level,components,boundary_margin,near_boundary,sensitivity,sensitivity_levels,metrics,structure,trajectory,calibration,estimated_minutes` |

`logic_hash` binds canonical `puzzle.to_wire()`. `status` is `solved`, `stalled`, `contradiction` or `aborted`; `reason` is null except for supported abort reasons in the [trace module](../../tools/puzzle_production/difficulty_preview_trace.py). `rating` is null unless solved. `line_analysis_complete` means solved without R4. `source` and operation limits/usage retain the [SD2 standalone forms](SD2_ANALYZER.md); elapsed operational values are checked structurally, never claimed to be reproduced hardware measurements.

Rating fractions are `[numerator,denominator]`, decimal strings have six places, `level` is 1–5, and `calibration=uncalibrated_orientation`, `estimated_minutes=null`. Components have exactly `technique,repetition,demand,search_peak,search_recurrence,search,clue_workload,geometry_workload,fragmentation_workload,workload`. Each sensitivity scenario has `score,display_score,level`.

Metrics have `strong_waves,narrow_waves,pair_waves,max_pair_cost,max_line_family,spans,peak_strain,wave_count`. `structure` is the existing SD2 structural profile. Each trajectory item has `family,new_singletons,open_cells,open_lines,productive_lines,undetermined_blocks,offer,domain_gain,fill_spans,empty_spans,pair_cost,singleton_gain,effective_gain,search_load,strain,technique_cost,narrow`. Counts are nonnegative integers; `pair_cost` is positive for R4, otherwise null. E0 strain is zero. Checking reproduces the complete rating object exactly, including nested fields and nulls.

Analysis and verification have separate existing SD2 budgets. A verified aborted prefix can be reported, always unrated. If verification itself aborts, no completed report is written. Source, stored bundle and method bindings are checked again before completion.

## Operation and later comparison

Commands and default budgets are in the [tool guide](../../tools/puzzle_production/README.md#orientation-v2-preview-analysis). A later catalogue run must bind its explicit selection, source commit, original record and definition bytes, and per-input verified reports. Keep open or aborted cases visible with their previous value and reason. Such output remains external working data until a separate adoption implementation and approval.

Permanent tests are synthetic: exact arithmetic and hand anchors, remaining-state effects, gain/color behavior, line/pair completeness, cheaper and tied groups, symmetry, budgets, source/target separation and rehashed tampering. Retain the fixed v2 arithmetic and independent-verifier tests; retire obsolete old formula/freeze tests with their calculators. The limited old-value reader has its own small structural/binding tests and retirement condition in SD2-Integration. No real catalogue puzzle is added to CI or used to calibrate these constants.

The research supports inspecting technique, trajectory and work separately, without establishing these coefficients: [Batenburg and Kosters, 2012](https://liacs.leidenuniv.nl/~kosterswa/nonodec2012.pdf) and [Roucairol and Cazenave, 2024](https://www.lamsade.dauphine.fr/~cazenave/papers/Nonogram2024.pdf). These are methodological context, not empirical validation of this score.
