# Difficulty: productive method, stored ratings and integration

<a id="difficulty-datenformen-reader-und-produktionsstandard"></a>

Document ID: `SD2-INTEGRATION`. This contract owns method selection, closed rating forms, the temporary legacy reader and runtime projection. **Implemented by DIFFICULTY-PRODUCTION-A.** The default file selects orientation v2; stored 0.4 values remain readable through the temporary reader. The [delivered predecessor](https://github.com/venomenon328/picross/blob/18976399661259740e1c7fc734d6035da112487a/docs/difficulty/SD2_INTEGRATION.md) records the existing interfaces, not an additional target obligation.

<a id="zuständigkeiten"></a>
## Ownership

| Concern | Defining source |
| --- | --- |
| Fixed orientation-v2 trajectory, measurements, coefficients and limits | [Orientation v2](DIFFICULTY_PREVIEW.md) |
| Common meaning, deduction and order boundaries | [SD](PUZZLE_DIFFICULTY.md) |
| Authoritative stored values, adoption and catalog journal | [SD-Catalog](SD_CATALOG.md) |
| First integration and its recovery | [RI](../production/PUZZLE_INTEGRATION.md), [RI-ONE](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md) |
| Targeted raster, image and metadata maintenance | [PE §13](../tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung) |
| Player loading, saves and visible rating | [P1](../game/PROTOTYPE_P1.md), [catalog presentation](../game/CATALOG_PRESENTATION.md) |
| Frozen resources and app delivery | [Updates](../tools/PRODUCTION_UPDATES.md), [Windows build](../../tools/production_workspace/WINDOWS_BUILD.md) |

The implementation package [DIFFICULTY-PRODUCTION-A / #1138](https://github.com/venomenon328/picross/issues/1138) records its actual head, checks and remaining gates. It activated the default record only; it recalculated and adopted no catalog rating.

Implementation map: [`catalog_orientation.py`](../../tools/puzzle_production/catalog_orientation.py) (compact forms, Checked input, bundle import), [`catalog_legacy.py`](../../tools/puzzle_production/catalog_legacy.py) (temporary 0.4 reader), [`catalog_method.py`](../../tools/puzzle_production/catalog_method.py) (default record and activation), [`current_rating.py`](../../tools/puzzle_production/current_rating.py) (current envelope) and [`catalog_difficulty.gd`](../../game/model/catalog_difficulty.gd) (player reader).

<a id="c-v01-01--methoden-und-tatsächliche-readergrenze"></a>
## C-V01-01 · One calculation method and a bounded legacy reader

`picross-difficulty-orientation-v2` is the sole method for every new calculation: standalone CLI, PW local/remote work, PE raster changes, new production/integration and explicitly ordered catalog analysis. There is no selectable old method, implicit 0.3 fallback or alternative old formula after implementation. An explicitly supplied unsupported method fails clearly.

The [fixed definition](../../tools/puzzle_production/difficulty_preview_method.json) retains its bytes and canonical SHA-256 `3760676f6f73b5e48ca7ae6f8ff3b0e579722279da029f86d6416fe0040f1f06`. Its `status=preview` and existing wire names are frozen format metadata; the default record and this contract establish the productive role. Do not edit that metadata to change its role, relabel old values or tune coefficients. Source extraction may change implementation hashes, which must then bind the actual complete dependency set. This does not authorize a semantic method change.

| Operation | Accepted difficulty source |
| --- | --- |
| New calculation, registration, changed logic/matrix/mode or new rating adoption | A freshly verified orientation-v2 result bound to the actual input and implementation |
| Read an already registered current puzzle | Its valid stored orientation-v2 value, or the limited existing 0.4 value below |
| Metadata/image maintenance with unchanged logic, matrix, ID and mode | Preserve the stored valid value and its original identity; rebind only the current source as permitted by the owning writer |
| Read, start, build, sync or recovery | No new difficulty calculation or activation |

The current inventory at the [bound baseline](https://github.com/venomenon328/picross/tree/18976399661259740e1c7fc734d6035da112487a/content/puzzles) contains 147 records, all using `picross-difficulty-0.4`, `picross-catalog-sd2-rating-v1` and method hash `5508f0742aa858a6adc31aa621433e68298b915fb0fd6b8d9e74e576ba87caaf`. This identity inventory is not a new analysis or a full validation. Recheck the actual implementation base before retirement; an unexpected live dependency is reported, not silently deleted or converted.

The temporary 0.4 reader is limited to already registered current data, unchanged-value maintenance and the existing writer's own recovery. It validates known identity, exact field sets, types and bounds, canonical inner hashes, stored status/completeness and current definition/matrix/ID/mode bindings. It reads no physical old freeze/source/reference files and runs no old deduction or rating formula. Structural integrity is not a freshly reproduced historical analysis proof; a newly rehashed arbitrary legacy result is not an authorized import.

The old 0.1/0.2/0.3 calculation, selection and historical work/report-reader families are not required by this inventory. Old Checked inputs, bundles and activation/adoption plans cannot authorize new writes. Missing or invalid mandatory ratings remain errors: no `entry.production`, estimated-value or L5 fallback. Remove the 0.4 reader once a separately authorized adoption has removed the last active dependency, including relevant current recovery state. Historical Git sources remain available without shipping old calculators.

<a id="c-v01-02--geschlossene-rating--und-arbeitsformen"></a>
## C-V01-02 · Closed production forms

Unknown or duplicate keys, nonfinite numbers, wrong types including booleans in integer fields, unknown method identities and mismatched hashes fail. Define and test the closed reader's dimension/budget-derived counter bounds and relationships, allowed families, paired-wave/cost consistency and reduced-rational canonicalization with the implementation. These structural rules do not change the fixed scoring semantics. Existing size limits remain; never enlarge a record to store a full trace.

<a id="gemeinsame-bindungen"></a>
### Shared bindings

| Object | Exact fields and meaning |
| --- | --- |
| `current_source` | `id,runtime_revision,definition_sha256`; revision 1…1000000, SHA-256 of actual current definition bytes |
| `logic_binding` | `analysis_hash,matrix_hash`; for orientation v2, `analysis_hash` is the canonical hash of `puzzle.to_wire()`, identical to its trace `logic_hash`; matrix binding remains separate |
| `production_mode` | Explicit `mono` or `color`, checked against [ZA-1](../production/ZA1_ADAPTER.md#input-and-limits); never inferred merely from palette size |
| Original `rating.source` | `sha256,bytes,kind,engine_logic_hash,definition_id,runtime_revision,production_mode`, retaining the original runtime-input semantics and the 2 MiB input bound |
| Registered `difficulty` | `rating_revision,logic_binding,rating,compact_analysis`; positive rating revision at most 1000000, within the unchanged 128 KiB puzzle-record limit |

The orientation logic hash is not the former `picross-sd2-input-v1` hash. Metadata rebind preserves the original rating input, method, result hashes and rating revision when the value is unchanged. Changed logic, matrix or mode requires the new method and the corresponding content checks; a historical source may differ only where the current writer's explicit rebind rule permits it.

<a id="checked-arbeitsinput-und-registrierte-bewertung"></a>
### Checked input and registered value

The outer `picross-current-difficulty-v1` integration contract and the record envelope remain. Add an explicit orientation-v2 method branch; never reinterpret an old tagged inner form. Fresh analyzed/imported working values have a new closed Checked version, with the existing source, logic, explicit mode, rating, compact-analysis, report, verification and tool bindings. Naming that technical form does not reopen the method or product decision.

The implemented Checked form is `picross-checked-difficulty-v4` with exactly `format,production_mode,current_source,logic_binding,rating,compact_analysis,analysis_report_hash,verification_hash,tool,checked_hash`. `production_mode` is `mono` or `color` and must match the used colors. `logic_binding` is `matrix_hash,analysis_hash`; its `analysis_hash` equals `compact_analysis.analysis_hash`, the canonical SHA-256 of the normalized analysis input. `analysis_report_hash` and `verification_hash` bind the checked report and the independent verification result. `tool` is `id=picross-catalog-difficulty`, `version=3` and `modules` with the SHA-256 of `catalog_orientation.py`, `catalog_rating.py` and `catalog_method.py`. `checked_hash` canonically binds all other fields. Only the bundle import creates it; Checked v1–v3 and old envelopes are rejected as old work inputs.

The producer independently checks the complete trajectory, the supplied target and the actual method/source bindings before producing a fresh successful integration input. The reader of an already stored value performs bounded structural and arithmetic checks, not deduction. `stalled`, `contradiction`, `aborted` or verification failure cannot register or adopt a new rating and cannot replace a valid current value. Report the reason and actual completed scope.

<a id="eingebettete-bewertung-und-kompakte-analyse"></a>
### Compact orientation rating

`picross-catalog-orientation-rating-v1` has exactly `format,method,method_hash,analysis_result_hash,source,result,rating_hash`. `method` is `picross-difficulty-orientation-v2`; `method_hash` is the fixed definition hash above; `analysis_result_hash` binds the independently checked full analysis result. `rating_hash` canonically binds all other fields. Original source semantics remain separate from current source binding.

`result` uses `picross-orientation-rating-summary-v1` with exactly `format,method,score,display_score,level,components,boundary_margin,near_boundary,sensitivity,sensitivity_levels,metrics,structure,calibration,estimated_minutes`. These are the corresponding verified orientation-rating fields, without `trajectory`. Their types, exact rational semantics, six-place display strings and nested field sets remain those of [orientation v2](DIFFICULTY_PREVIEW.md#wire-forms-and-limits); `calibration=uncalibrated_orientation` and `estimated_minutes=null`. Check the scalar calculation, levels, boundaries and diagnostic scenarios from the compact metrics and structure, without replaying deductions.

Orientation `compact_analysis` has exactly `result_hash,analysis_hash,trace_hash,status,reason,line_analysis_complete,deduction_complete,metrics,structure`. It binds the same full result and logic as the rating, retains the checked trace hash, and agrees exactly with the rating's compact metrics and structure. `rating.analysis_result_hash` equals `compact_analysis.result_hash`; this is the hash of the full externally verified result, which cannot be reconstructed from the compact summary. Fresh import checks the original bundle and exact summary projection. Definition-byte and implementation hashes stay in that checked report; stored ratings create no historical source-replay duty. An admitted current rating requires `status=solved`, `reason=null` and `deduction_complete=true`. `line_analysis_complete` is true exactly when the solved trajectory uses no R4 wave. Full traces, trajectories and verifier originals remain in external work bundles; none belong in the record or runtime.

The legacy 0.4 reader retains only its already stored tagged form and necessary closed structural rules from the [bound data contract](https://github.com/venomenon328/picross/blob/18976399661259740e1c7fc734d6035da112487a/docs/difficulty/SD2_INTEGRATION.md#eingebettete-bewertung-und-kompakte-analyse). It must not import or reproduce the old formula. Preserve stored source, result, profile and matrix hashes without claiming that their original deduction has been rerun.

<a id="expliziter-bundleimport"></a>
### Explicit bundle import

Only explicit analysis/import performs a fresh independent complete trace verification. Keep the existing closed four-file orientation bundle intact. A separately versioned outer context carries explicit production mode and matching source/method identity; no context file is inserted into the closed analysis bundle. Bind and recheck all actual input bytes before completing the Checked result.

Implemented layout: the import directory contains exactly `catalog-context.json` and `analysis/`, the unchanged four-file orientation bundle. The context `picross-difficulty-context-v3` has exactly `format,production_mode,source,method,method_hash,context_hash`, with the current source binding, orientation v2 and its definition hash. A result that is not `solved` is reported as unrated (exit 2) or aborted (exit 4) and produces no Checked value.

A method identity or an old success report alone is insufficient. Bundles with obsolete implementation hashes after extraction/refactoring are not automatically current integration inputs. Reject them as stale; recomputation needs an explicit analysis/production order. The target matrix stays outside deduction premises. Existing solver certification remains separate and retains its own proof rules.

<a id="c-v01-03--auswahlbericht-und-runtime"></a>
## C-V01-03 · Selection reports and runtime

<a id="aktueller-auswahlbericht-und-historische-strukturreader"></a>
### Current selection report

Extend the current `picross-puzzle-difficulty-report-v1` method branch to orientation v2. Keep its explicit sorted unique ID selection, source commit, current source snapshot, predecessor rating/record hashes, revisions, other-field hash and operation identity. Its closed common field sets and 16 MiB / 10000-ID limits remain those of the [current report envelope](https://github.com/venomenon328/picross/blob/18976399661259740e1c7fc734d6035da112487a/docs/difficulty/SD2_INTEGRATION.md#aktueller-auswahlbericht-und-historische-strukturreader), with orientation-v2 assessment fields defined by the compact summary above. Do not retain obsolete report generations merely to keep old analyzers callable.

Each report has one target method, orientation v2. `old` preserves the stored method/projection; `proposed` is the new projection only for a completely verified rated case, otherwise null with a visible reason. Counts of L1…L5 and unrated values are descriptive, never calibration. Missing, stale, invalid or resource-limited cases remain visible with any valid previous value. Preview writes only external working data; [SD-Catalog](SD_CATALOG.md) owns explicit adoption and source freshness.

<a id="difficultyprojektion"></a>
### Difficulty projection

The runtime projection remains null or exactly `method,level,assessment_type,confidence,plausible_range,r4_required`:

| Field | Orientation-v2 value |
| --- | --- |
| `method` | `picross-difficulty-orientation-v2` |
| `level` | `L1`…`L5`, from the exact integer rating level |
| `assessment_type` | `instrumented` |
| `confidence` | `medium`, the existing uncalibrated instrumented-model category, not measured empirical confidence |
| `plausible_range` | `[level,level]`, the fixed model result; not the sensitivity scenarios |
| `r4_required` | `metrics.pair_waves > 0` from the fully verified trajectory |

For orientation v2, paired deductions do not force L5. Explain the method as instrumented orientation without empirical human calibration; do not use the legacy blanket R4 phrase implying especially high difficulty, or turn the sensitivity range into statistical confidence. Preserve the meaning and display of existing 0.4 projections. Scores, trajectory details and solution clues remain outside runtime.

The current runtime-v9 writer and player reader must explicitly accept the new method while retaining the necessary existing 0.4 projection. This package changes no save schema, save slot, runtime puzzle revision, stars or progression. A null projection means “Nicht eingestuft”, never zero or L5. Unsupported identities fail rather than being interpreted as another method.

<a id="c-v01-04--explizite-aktivierung"></a>
## C-V01-04 · Explicit productive activation

The implementation changes [`content/difficulty-method.json`](../../content/difficulty-method.json) to orientation v2 in the same coherent package as its consumers and retirement. This is a decided target, not a write performed by this specification. Preserve `picross-difficulty-default-v1` with exactly `format,revision,method,method_hash,previous_record_hash,activation_hash,record_hash`, the 4096-byte bound and revision 1…1000000. Bind the actual prior record, its hash and revision, the fixed target method hash and the validated activation result.

Missing or invalid required default data is an error after this switch, never a fallback to 0.3 or 0.4. There is one supported calculation choice. The one-time transition may read the old default's closed identity without loading its calculation resources. Remove obsolete selectable activation paths; do not retain a general old-method switcher for recovery.

The activation plan binds the fresh current categories, runtime and default source bytes. Its target is orientation v2; stale plans, changed predecessors and mismatched results fail. The existing journal, lock, phase comparison and independent readback protections remain. The sole activation data change is the default record: existing puzzle records, ratings, definitions and runtime bytes remain unchanged. Exact repetition is a no-op; arbitrary higher revisions or an equal method string do not prove the same operation.

<a id="c-v01-05--getrennte-aktuelle-schreibwege"></a>
## C-V01-05 · Separate current writers

[SD-Catalog](SD_CATALOG.md#aktuelle-katalogjournale) owns the catalog journal for ratings, dates, defaults, metadata and sync. It neither creates puzzle IDs nor writes definitions/images. First integration uses RI; targeted maintenance uses the small PE plan/journal. Preserve their current lock, transaction, recovery, foreign-change and no-op boundaries. A catalog analysis snapshot does not broaden PE detail/metadata reads to the whole stock.

No old registration, export, package, receipt or journal generation is restored. The minimal old-value reader is not a new import, migration or hidden writer. Review any actually pending current recovery state before deleting a dependency; resume must preserve its own bound values without running an old calculator.

<a id="c-v01-06--cli-produktion-und-prüfung"></a>
## C-V01-06 · CLI, production and retirement

Every calculation entry uses the same fixed orientation-v2 implementation and independent verifier. An omitted method option chooses that method; an old explicit option fails. Local and remote production, raster repair/candidate flows, PE and catalog commands may not retain private old defaults. Reuse an already complete, matching current result where the production contract permits it. Planning/adoption never silently recalculates.

Remove obsolete old analyzers, formulas, calibration/reference resources, method manifests, dispatch branches, importers, CLI help and method-specific tests from the active repository and PW/PE payload. Keep only the small current 0.4 data reader and reusable deduction/input/verification code required by orientation v2 or the independent certification solver. Inspect real dependencies: filenames such as `sd2_*` or `analysis_*` alone are not a deletion rule. Update actual source binding, test inventory and documentation routing together; preserve the fixed orientation semantics.

Package the complete new method and all resources actually read by the frozen program. Fingerprint, physical resources, Analysis/PYZ inventories and MSI inspection must agree. Missing, changed or unexpected method resources remain errors; do not ignore the new JSON or weaken unknown-input guards. Installed PW/PE must use their own verified program bytes, not code from the data checkout. The issue's synthetic tests and bound Windows diagnostics evidence this boundary; a Python import or successful source check does not.

Preserve separate analysis/verification budgets, deterministic results and explicit failure reporting. Exit 0 means success/plan/no-op, 2 a data/contract/stale error, and 4 abort/resource exhaustion where supported by the owning command. No catalog reevaluation, rating adoption, threshold retuning, automatic analysis at startup or new release-channel activation is authorized by this package specification.
