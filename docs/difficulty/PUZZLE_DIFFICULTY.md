# Difficulty: common rules and method routing

<a id="schwierigkeit-gemeinsame-grundregeln-und-methodenrouting"></a>

Document ID: `SD`. This contract owns rating meaning, deduction boundaries, versioning and order scope. **Productive use of orientation v2 and retirement of older calculators are approved targets; implementation is pending.** Existing stored values retain their own method identity until an expressly authorized adoption.

<a id="pflichtquellen-nach-aufgabe"></a>
## Required sources by task

| Task | Defining source |
| --- | --- |
| Fixed orientation-v2 trajectory, score and diagnostic scenarios | [Orientation v2](DIFFICULTY_PREVIEW.md) |
| Productive selection, closed forms, temporary 0.4 reader and runtime projection | [SD2-Integration](SD2_INTEGRATION.md) |
| Authoritative stored values, comparison and adoption | [SD-Catalog](SD_CATALOG.md) |
| Shared E0–E3 deductions and independent checking | [SD2 analyzer](SD2_ANALYZER.md) |
| Certification and paired-line proof | [Production](../production/PUZZLE_PRODUCTION.md), [paired lines](../production/PAIRED_LINES.md) |
| First integration or targeted maintenance | [RI](../production/PUZZLE_INTEGRATION.md), [PE §13](../tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung) |

The actual default is the valid [`content/difficulty-method.json`](../../content/difficulty-method.json), currently still 0.4 before the pending implementation. The approved target has one calculation method, orientation v2. Reading a stored old value does not make its old calculator a supported option.

<a id="sd-d01--ziel-und-bedeutung-der-skala"></a>
## SD-D01 · Meaning of the scale

A complete assessment gives a justified reproducible level from 1 to 5. It describes modeled solving demand, not player performance, elapsed CPU time or a promised human solving duration. It changes no mistakes, undo, stars or progression. Reasoning demand, search effort and workload remain distinguishable.

The model must permit all levels, including high difficulty through line reasoning alone; the real catalog need not contain every level. Quotas, forced distributions and automatic rescaling are prohibited. The method owns its exact mapping; [catalog presentation](../game/CATALOG_PRESENTATION.md) owns names, colors and display.

<a id="sd-d02--versionierung-und-gezielte-ablösung"></a>
## SD-D02 · Versioning and deliberate retirement

A method fixes its deduction rules, measurements, aggregation, boundaries and exact configuration/source binding before catalog use. A semantic change needs a distinct method identity and disclosed comparison; another hash under the same fixed identity does not authorize retuning. The productive-role switch does not change the fixed orientation definition.

Retire old calculation and selection paths according to SD2-Integration. Existing 0.4 values retain their meaning, hashes and source history through the minimal stored-data reader. They are never renamed as orientation v2, freshly instrumented or recomputed merely because a tool was updated. Historical Git sources preserve old methods without requiring old production/export/recovery generations or shipped old calculators.

<a id="sd-d03--zertifizierung-und-bewertung-getrennt-prüfen"></a>
## SD-D03 · Certification and rating are separate

Valid deduction and its difficulty assessment require separate checks. The certification solver/verifier contract remains authoritative for admissible production. The player runs no solver and computes no difficulty at runtime.

The rating analyzer starts with wholly unknown domains and uses only clues, dimensions and actual color/gap rules as premises. Target matrix, motif knowledge, assumed symmetry, prefilled cells, uniqueness assumptions, search branches and hypothetical trial play are forbidden premises. The target may be checked after deduction against the result.

The rating trace has its own versioned contract. Deliberately weaker rating deductions do not relax complete exclusion requirements in a certification proof. A correct conclusion and its assignment to a simple technique are distinct facts. Solver flags or matching final cells alone prove neither technique necessity nor level.

<a id="sd-d04--nachgewiesener-technikbedarf"></a>
## SD-D04 · Verified technique use

The method owns its finite rule families and priority. A hidden full-line solve cannot be labeled a simple rule. Exhaust weaker families to a fixpoint before applying a stronger one; after productive stronger deduction, restart weakly. Necessity is relative to that defined rule set, not every possible human strategy. Highest technique and repeated demanding phases remain distinct.

Orientation v2 integrates independently verified paired-line waves after the complete E0–E3 fixpoint, using its complete cheaper-tier and winning-tie checks. Its paired deductions do **not** automatically imply L5. Any separately required certification baseline/pair proof retains the production contract's meaning and is not substituted by the difficulty trace.

The former separate-R4-evidence and automatic-L5 rules belong only to old stored 0.3/0.4 semantics, documented in their historical sources. Do not copy that level rule or its blanket high-difficulty explanation into the new method. A solved line-only case needs no routine pair/search execution solely for difficulty.

<a id="sd-d05--synchrone-bewertungswellen"></a>
## SD-D05 · Synchronous waves

A wave derives all applicable effects of the considered strength from one unchanged pre-state, then intersects them together. Count a cell change or identical exclusion once even when several deductions justify it. Deductions within a wave cannot consume each other's effects. Rule order, merging and completion are deterministic.

Source order, threads, platform and dictionary order must not alter scalar results. The analyzer fixes output order, contradiction precedence and atomic abort boundaries. Rating waves do not change certification proof bytes or verification. CPU duration, FIFO calls, arbitrary proof-step counts and repetition of obvious steps are not a difficulty scale.

<a id="sd-d06--messwerte-und-engstellen"></a>
## SD-D06 · Measurements and bottlenecks

Explain technique demand, available progress, information gain, trajectory, bottlenecks and workload separately. The analyzer defines every numerator, denominator, zero case and state boundary; the fixed scoring contract defines every effective coefficient and threshold. A sequential chosen move alone cannot prove that alternatives were absent: measure available progress on the common pre-state.

Partial color-domain losses are progress without being newly solved cells. Distinguish event sums from distinct positions. Neither color count nor raw exclusions receive a blanket surcharge. Different neighboring colors may touch; equal colors require their gap.

<a id="sd-d07--begrenzter-einfluss-der-größe"></a>
## SD-D07 · Explicit bounded workload

Orientation v2 exposes demand D, search S and workload W under its fixed rational formula. Workload remains bounded and contributes even to fluent puzzles. Do not reintroduce the old one-neighbor-level cap or the old guarantee that every large fluent case stays L1: those are 0.3/0.4 rules, not common requirements of the new method. Do not combine old formulas or protection rules with orientation v2.

Geometry, clue count and fragmentation have the precise independent meanings in the method contract. Size and total work are not evidence of high logical technique. A later boundary change requires its own semantic/version decision; it is not part of productive integration.

<a id="sd-d08--unabhängige-referenzen-und-feste-grenzen"></a>
## SD-D08 · Independent checks and fixed boundaries

Use independently justified synthetic anchors for technique, bottlenecks, monochrome/color behavior, geometry, small difficult cases, large fluent cases and exact boundaries. They are not a copy of the production catalog. New catalog entries change neither parameters nor other ratings. Quantiles, equal distributions and relative ranks cannot silently set boundaries.

An explicitly ordered real-catalog comparison checks plausibility. Report anomalies without silently fitting coefficients or manufacturing desired levels. Synthetic anchors do not establish human calibration. Orientation v2 remains `uncalibrated_orientation`; its `confidence=medium` projection is an existing instrumented-model category, not statistical confidence, and estimated minutes remain null. Sensitivity scenarios diagnose chosen weights. Optional human playtesting is no additional mandatory gate unless the package actually orders it.

<a id="sd-d09--analyseinput-und-bindungen"></a>
## SD-D09 · Inputs and identity

Catalog analysis uses current durable definitions without reconstructing old images, ZIPs, proofs or production runs. The adapter verifies its input and separates the target matrix from deduction. A separately required certification proof keeps its own bound evidence.

Canonical analysis input contains dimensions, ordered clues, color/empty semantics, gap rules and unknown start domains. Map runtime color IDs deterministically. Distinguish definition ID, runtime revision, actual definition-byte hash, normalized analysis hash, matrix hash, production mode and method/implementation identity; do not claim a new analysis hash equals an old production hash.

Current integration requires no historical producer/tool checkout. Rebind requires unchanged logic, matrix, ID and mode. Changed clues, cell values, dimensions or mode require the specified new analysis and content checks.

<a id="sd-d10--kanonische-bewertungsquelle-und-runtimeprojektion"></a>
## SD-D10 · Stored authority and runtime

SD-Catalog alone owns the active source, source priority and adoption transaction. Calculation result, adoption decision and active stored value remain separate. Runtime gets only the small spoiler-free projection: no raw metrics, solution hints, motif reasons, proofs or production documents.

Unknown methods are not interpreted as known ones. Allowed null projections mean “Nicht eingestuft”, never 0 or 5; a missing/invalid mandatory record rating is an error. Reassessment alone changes no definition, ID, slot, puzzle revision, image, category, added date, historical approval or save.

<a id="sd-d11--expliziter-wiederholbarer-ablauf"></a>
## SD-D11 · Explicit repeatable operations

Single-input, selected-ID and whole-catalog calculations use the same fixed method. Selection, input state and budgets are explicit before a run. Analysis/preview writes no active value and reports old/new values, reasons, boundaries and blockers. The present integration package orders no real-catalog recalculation.

Adoption requires the actual owner's order and unchanged checked inputs/predecessors. Stored rating and runtime projection must agree; preserve foreign changes. A combined analysis/adoption authorization needs no invented confirmation per puzzle. Without adoption authority the result remains a report. Scheduling, CI, startup and tool changes create no implicit reassessment permission.

<a id="sd-d12--neue-rätsel-und-spätere-änderungen"></a>
## SD-D12 · New puzzles and later maintenance

After complete deduction checking and before final editorial approval/integration, the final raster needs a matching assessment under the active productive method. Reuse an already complete matching working result where permitted. Current payload and bindings, not the earlier production history, authorize integration.

Reclassification requires no new image/raster production or motif approval. Title, category, reveal and background maintenance alone does not trigger a logic analysis. RI owns first integration, PE owns targeted content changes, and [Authoring](../production/authoring/PUZZLE_AUTHORING.md) owns production steps. A new method does not rewrite existing historical documents.

<a id="sd-d13--unvollständige-und-veraltete-ergebnisse"></a>
## SD-D13 · Incomplete and stale results

Abort, resource exhaustion, invalid input, technical error and incomplete independent deduction verification are not levels. Report status, reason and actual completed scope, never substitute L5. An unsuccessful new attempt cannot replace a still-valid current rating. A stale input binding cannot be presented as current. Kept old values are not successful results of the new method.

<a id="sd-d14--prüfung-und-abnahme"></a>
## SD-D14 · Checks and acceptance

Permanent regression tests use fixed independent synthetic inputs. Do not turn the real catalog, copied snapshots, growing puzzle lists or automatic stock replays into CI or calibration. A new production puzzle adds no test corpus. Explicit content analysis remains separate.

Check rule correctness, weaker fixpoints, simultaneous effects, exact levels/boundaries, partial color domains, aborts and affected integration bindings. Identical input/method yields identical results; rotation, reflection, transposition and pure color-ID renaming preserve scalar assessment. Retain the current method's meaningful arithmetic/verifier tests and the small actual legacy-reader tests; retire superseded formula/freeze tests with their calculators. Technical evidence and review bind actual heads/bases under [CI](../ci/CI_WORKFLOW_V2.md) and [WORKFLOW](../dev-rules/WORKFLOW.md).

<a id="sd-d15--historische-lieferung"></a>
## SD-D15 · Historical delivery

The [delivered predecessor](https://github.com/venomenon328/picross/blob/18976399661259740e1c7fc734d6035da112487a/docs/difficulty/PUZZLE_DIFFICULTY.md) and older Git history retain the former methods and their acceptance records. They are not additional active calculation requirements. Shared deduction definitions remain authoritative only where the current method explicitly reuses them.
