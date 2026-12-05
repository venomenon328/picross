# Regular fixed raster derivation · #596/C

Document ID: `fixed-raster`
Status: `active`
Scope: parameters, plan, reproducible bundle and replay of the fixed raster derivation. Current handoff and record generations and source selection are in [Authoring](authoring/PUZZLE_AUTHORING.md) and [PW-B](../tools/PW_B_CONTRACT.md). The introduction is bound in [#596/C](https://github.com/venomenon328/picross/issues/596#issuecomment-6823856141); historical manual authorizations stay their own contracts.

## Parameters and authority

`picross-raster-parameters-v1` has exactly `format,constraints,imports,derivation`.

**`constraints`** holds exactly `width,height,foreground_colors`, each with exactly `kind,target,minimum,maximum`.
- `kind` is `exact`, `approximate` or `open`. Open requires target null, otherwise a positive integer.
- Limits are null or positive integers, ordered and consistent with the target. Enter only explicitly approved limits; approximate invents no percentage tolerance. Exact requires equality.
- Start and end lie in 1..50 per axis. Actually used: mono exactly one, color two to eight foreground colours.

**`imports`** holds 1..8 canonically different entries with exactly `width,height,mode,foreground_colors,method,fit,actual_crop`. Method area/contour, fit exact/contain; `actual_crop` is four oriented image pixel coordinates as in RP-3, not a cell crop. All entries have the same mode. The selected import matches one entry completely. The editorial candidate budget follows [Authoring step 3](authoring/PUZZLE_AUTHORING_STEP_3.md); eight is only the technical limit of this parameter form.

**`derivation`** holds exactly `cell_edits` (bool), `empty_edge_crop` (unique list of left/top/right/bottom) and `protected_features` (at most 64 non-empty feature texts, each at most 4096 characters).
- An exact width already forbids left/right in the corridor, an exact height top/bottom.
- Before execution, all features are mapped into a full boolean cell mask, including protected empty cells. Whether this mapping is right stays an editorial judgment.

**Corridor v2** ([#1054](https://github.com/venomenon328/picross/issues/1054)). `picross-raster-parameters-v2` approves a size range with automatic content crop and trim; its form and semantics are in the [tool guide](../../tools/puzzle_production/README.md#raster-corridor-v2-automatic-crop-and-trim). Remote `fixed` and `repair` accept it: empty, unprotected outer lines on non-exact axes may be cropped, and a non-exact end size is checked only against its maximum. The fixed RP-3 plan form of this document keeps v1.

**Authority.** `approved_parameters` holds exactly this one corridor; the real motif approval carries the same corridor canonically in `parameters`. Proposals may use the same form but grant no authority. Old simple forms keep their contract. The view shows the full corridor without presenting open or approximate values as exact form inputs.

**Crop below an approximate minimum.** If a motif-faithful crop of only allowed, originally empty and unprotected outer lines falls below the approved minimum of an approximate axis:
1. Show the actual sizes and views before and after the crop with the violated limit, per [step 3 §4.5](authoring/PUZZLE_AUTHORING_STEP_3.md#45-geprüfte-raster-zur-menschlichen-auswahl), as `Sichtungsentwurf – nicht integrationsbereit`.
2. State concretely which lower or upper limit should change and which values stay.
3. Have the proposal approved explicitly and bind the updated corridor identically to parameters and motif approval before a valid fixed derivation relies on it.

A finding acceptance does not change this binding. The regular limits and the motif protection apply to every proposal.

## Closed plan

`picross-fixed-raster-plan-v1` has exactly `format,puzzle_id,revision,reference,motif,parameters,import_hash,protected_mask,edits,crop,budgets,certification,rationale`.

- **Identity and sources.** ID and revision follow Authoring. `reference` is exactly `{bundle,variant,manifest_sha256,matrix_hash,logic_hash}`; bundle is a safe relative path from the source root. Only direct RP-3 manifests v1/v2 are allowed, no RP-5 or derivation chains. `motif` is exactly `{file,sha256,approval}`, approval exactly `{file,sha256}`, both paths from the source root. The import must use this unchanged original. `import_hash` is the canonical SHA-256 of the full selected import object, never a list index.
- **Mask, edits, crop.** The mask is exactly height × width bool. Edits are at most 2500 unique objects `{x,y,before,after}` with zero-based original coordinates, real previous values and different new values from unchanged palette IDs or empty. Protected cells cannot change. Crop is `[left,top,right,bottom]`, half-open in the original cell grid; the full area means no crop. All edits lie in the kept rectangle. Every removed cell must already be empty and unprotected in the untouched original, and only approved outer sides may go. No inner deletion, scaling, mirroring, recolouring or hidden edit.
- **Budgets.** Exactly `max_changes,solve_seconds,solve_lines,verify_seconds,verify_lines`: 0..2500 changes, times finite >0 up to 120 seconds, lines 1..1000000. Solve applies to the full final certificate; verify limits the source rebuild and the separate independent final check each, not every cell. A tighter surrounding checker also limits both cumulatively. Repeats or new names do not reset the domain effort.
- **Certification** is null for lines, or the existing exact paired profile configuration. A paired import requires the same configuration; no downgrade.
- **Rationale** is non-empty text up to 4096 characters naming the concrete motif error or empty space.

Solved inputs may be improved this way too; leave good candidates unchanged. A completely unchanged plan is rejected as a no-op without a new bundle. Material changes outside the approval need a decision.

## Result and current handover

Fixed changes and the protection mask are checked before the concrete operation. The final check requires the actual final size and colour count to stay within the bound approved `picross-raster-parameters-v1` corridor; a diagnostic crop outside it fails the final check. Every cell or size change, even a pure empty edge crop, requires a new raster revision, newly created clues, a full fresh deduction proof with independent check and final matrix comparison, and a newly bound difficulty from a fresh rating of the final raster.

The existing derivation helper may need its bound plans and sources temporarily during the running operation; they are no permanent prerequisite of the current result. Never publish or rebuild unsuccessful rasters or proofs, repair plans or normalization/generator/tool hash chains.

The current handover per [PW-B](../tools/PW_B_CONTRACT.md) consists of the final definition, matrix, clues and palette, the current proof with independent check and final matrix comparison, a matching current difficulty, the raster preview and bound current review verdicts. Motif and parameter conformity and real approvals stay mandatory. Changed logic needs new current evidence; unchanged images need no new creative decision.

`python -m tools.puzzle_production.current_tools raster --input DEFINITION --mode mono|color --output-dir NEW` uses the existing solver, verifier and analysis algorithms, checks the written proof again in a fresh process and keeps only current payload files. The paired profile is chosen explicitly with `--profile paired`. With stalled, difficulty stays null and the result is a review draft. Integration consumes only the current RI-ONE input, never an import or repair replay or an old package.

The earlier closed plan, record, manifest and replay forms stay documented at the [main anchor before PROD-SLIM](https://github.com/venomenon328/picross/blob/d389fbad01dd01860ed949a4e1e8e0b52c21362a/docs/production/FIXED_RASTER.md); their continued existence then is no new admission of results.
