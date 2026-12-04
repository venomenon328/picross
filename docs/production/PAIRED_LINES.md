# Paired-line profile and difficulty 0.2 (#139 B/C)

Document ID: `paired-lines`
Status: `active`
Scope: paired-line deduction, independent proof and R4 assessment. The historical production wrappers in this document apply only to their named generation. New handovers follow [ZA-1](ZA1_ADAPTER.md), current rating methods [SD2](../difficulty/PUZZLE_DIFFICULTY_V2.md).

## Rule and independent check

`paired-lines-mono` and `paired-lines-color`, each version 1, start unknown.
1. First a full single-line iteration.
2. Then all unordered row pairs, then column pairs, in lexicographic order. After a change, the line iteration and the pair sequence start over. Non-adjacent pairs are included.
3. For each crossing, all value pairs supported in the full crossing line are computed. The projection of all compatible assignment pairs of the chosen lines is the new domain. An empty relation means contradiction.

Every complete solution stays contained. No target matrix or uniqueness assumption, tentative raster continuation or diagnostic search serves as a premise.

The solver couples cell automata. The checker independently builds whole block intervals with mandatory separators and synchronizes their labelled intervals. It rebuilds crossing relations and projections without importing the solver. Full assignment lists serve only small test oracles. `stalled` requires all single and paired lines without progress; running out of budget is `aborted`. A complete raster is additionally checked by run extraction.

## Wire format and compatibility

Logic v1/v2 and their hashes stay unchanged. The new profiles differ from `full-line-*` by ID and `deduction=all-paired-line-supported-values`. Version, `start=unknown`, `search=false` and canonical hashing stay the same. The previous default calls and proofs v1/v2 stay.

`picross-proof-v3` keeps the nine top-level fields of old proofs.
- Steps have `kind=line|pair`, `axis`, `indices` (one index, or two ascending indices) and `changes`.
- Changes have `row`, `column`, `before`, `after`, ordered by row and column, and cover exactly all forced changes.
- Contradiction references have `kind`, `axis`, `indices`. No extra helper relations are allowed.
- The checker confirms profile, exact changes, previous state and completion itself.

The choice is made explicitly by profile ID. New production manifests `picross-image-manifest-v2` and repair plan, history and manifest v2 carry it in `certification={profile,max_pair_work,max_pair_records}`. Old manifest versions allow only their previous line profiles. The candidate and matrix contract stays the same: the profile choice changes no image bytes. New evidence also carries its own `*-baseline-proof.json` and `*-assessment.json`; all files are bound in the respective inventory. Repairs use the same configuration cumulatively across all candidates; the fresh final run gets its own budget set beforehand.

## Resources

Defaults set before execution: 20,000,000 elementary pair work operations and at most 250,000 relation/DP entries held at once, per budget. Allowed parameters: 0..100,000,000 work, 0..1,000,000 entries.
- Every examined transition, interval compatibility and product edge is counted inside the loops. Every newly stored graph, DP or relation entry is checked against the memory budget before allocation.
- Freed temporary tables return only memory, never work. Reports name work and peak entries.
- The limit is a traceable structural measure, not a claimed OS or RSS limit. The conservative defaults especially bound hard 100-cell pair products; they guarantee no solution of every allowed input.

Time and line budgets still apply; there is no new CI cap. Verification has its own limited work or explicitly shares the cumulative call budget. New abort reasons: `pair_work_limit`, `pair_memory_limit`. No incomplete relation is applied. Proof v3 uses the existing 8 MiB mono / 64 MiB colour limits and at most W·H·K informative steps. The assessment is at most 64 KiB.

## Difficulty and approval

`assess` creates the limited R4 report described below, not a full R0–R3 analyzer. The standalone rating methods, active default selection and calibration are kept in [SD2](../difficulty/PUZZLE_DIFFICULTY_V2.md) and the readable [0.3 contract](../difficulty/PUZZLE_DIFFICULTY.md). Profiles, proofs and historical ratings are not reinterpreted by a later method.

`picross-difficulty-0.2` adds exactly R4. Only a separately independently checked `full-line-* / stalled` plus a complete checked pair proof of the same logic proves necessity: L5, „linienübergreifend / besonders hoher logischer Anspruch“. An aborted baseline run or the mere use of a pair step is not enough. Line cases keep R0–R3/L1–L5; no later reinterpretation of 0.1. The instrumentation proves only R4 necessity, not a full R0–R3 analyzer and no human calibration. Scope and time stay separate.

**Historical generations.**
- Historical Authoring 0.5.0 inputs allowed these profiles explicitly. Old 0.4.x snapshots and difficulty 0.1 legitimize no pair proof.
- The ZA-1 contract of the time checked baseline and assessment file freshly, bound the profile in export/inspection format v4 and kept all origin, mask, approval, category and product limits.
- Manual derivations bind their new profile choice explicitly in the plan; old authorizations and originals are not rewritten. No solver in the game.
- A reference already checked with the paired profile must not fall back into an old repair or derivation contract; intermediate stages carry the explicit pair binding forward.

Later authoring generations use the same profile, proof and budget rules. Their outer wrappers are defined in [PW-B](../tools/PW_B_CONTRACT.md) and [ZA-1](ZA1_ADAPTER.md). The 0.5.0/0.6.0 and v4 bindings below are generation-bound compatibility forms, not a current source route.

### Concrete production bindings and historical wrappers

The profile and proof rules stay active. The handoff v2 and export v4 details below describe their historical original generations and promise no current export reader or writer. Current creative forms are in [PW-B](../tools/PW_B_CONTRACT.md); today's integration consumes only the current [ZA-1 input](ZA1_ADAPTER.md).

- **Configuration:** exactly three keys, for example `{"profile":"paired-lines-color","max_pair_work":20000000,"max_pair_records":250000}`.
- **File names:** for image imports, the baseline is `<variant>-baseline-proof.json` and the assessment `<variant>-assessment.json`. In the repair bundle, they sit next to every candidate proof and the fresh final proof with the same name prefix. The full file inventories and the repair ID bind these extra bytes.
- **Assessment:** `picross-deduction-assessment-v1` carries logic and profile hash, the actual SHA-256 of both proof files, both status and check flags, outcome, R4 necessity, L5/label, confidence, the limited instrumentation scope and no estimated solving time. A fresh inspection rebuilds the content; originally negative check flags are never upgraded later into a production approval.
- **Handoff v2** adds `candidate.certification`. `difficulty` binds method 0.2, `profile_hash`, `evidence` as the path of exactly this assessment and, with R4 necessary, also `logical_demand` with the label above. The matching historical rulebook snapshot must itself state its actual version 0.5.0 or 0.6.0; a renamed handoff version alone is not enough. The existing approval and inventory bindings stay mandatory.

| Derivation with the new paired profile | New technical contract |
| --- | --- |
| Fixed manual mono removal | `picross-manual-edit-plan-v2` with `certification`, `picross-manual-candidate-v2`; proof/baseline/assessment in the bundle |
| Fixed edited mono import | `picross-fixed-mono-import-plan-v2` with `certification`, import manifest v2 |
| Editorial colour raster redraw | `picross-editorial-raster-redraw-v2` and `picross-editorial-raster-redraw-plan-v2` with `certification` in the plan |
| Fixed colour correction | `picross-editorial-fixed-cell-derivation-v2` and `picross-editorial-fixed-cell-plan-v2` with `certification` in the plan |

The external human authorization v1–v4 stays assigned to its path. A new plan needs new actual bindings; this contract grants no authority to change old originals. The ZA-1 contract of the time delivered `picross-target-inspection-v4` and `picross-target-export-v4` with `deduction={profile,profile_hash,assessment}` and, if any, the previous manual authorization; its registration checked these exports freshly offline.

The separate CLI call `assess` creates `picross-quality-report-v1`: diagnosis A file check, checked deduction, baseline, scope, difficulty and editorial review stay separate fields. An A message `unique` is marked as reported; its checker confirms no exhaustive search. Neither a uniqueness message nor mere profile use creates R4 or a final approval.

## Test mapping

Fixed synthetic mono and colour cases B-T01/B-T02, transposes, non-adjacent pairs, partial domains, colour contact and spacing, and small complete oracles. Negative tests for too strong, missing or stale changes, wrong bindings, contradiction/fixpoint/completion, resource and file limits and missing approvals. End-to-end runs for import, repair, manual derivations, ZA-1 and registration use only artificial packages. Old proofs and diagnosis forms keep their supported read semantics; superseded export wrappers stay historical references with their original bytes. The current package selects the regressions actually needed per [CI_WORKFLOW_V2](../ci/CI_WORKFLOW_V2.md), without historical production replays. Results, head/base/test merge and the separate self-review are in the matching PR; check the current package status in #139.
