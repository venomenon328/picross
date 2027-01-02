# Puzzle production: tools and commands

Scope: how to operate the production tools. Closed data forms, limits and authority are owned by the linked contracts; this guide only repeats what you need to run a command correctly. Run everything from the repository root. Image commands need the [isolated image environment](#rp-3-image-environment).

Production, including all helpers, retries and recovery: “publish in PW” means bound publication or the owner's authorized handoff. Never launch, probe or control PW (installed, Python, CMD, browser or focus), access user app state, credentials, registry or markers, or trigger setup, updates, helpers, MSI or restart, even with opt-in. Use the bound production tools and originals. If access fails, diagnose that operation or report the blocker.

See the [call paths and test boundaries](../production_workspace/README.md#produktionswege-und-startbefugnis).

## Four-step inspection

In ChatGPT use [Four-step wire](../../docs/tools/PW_REMOTE.md#four-step-wire) for the authenticated `inspect` request and verified Actions delivery. Request `detail` with the actual candidate and revision and carry the returned display and view hashes into the decision. No direct release access is needed by the chat.

For local inspection of a bound regular v5 offer, verify the record hash at the selected work ref. Call `tools.production_offer.inspect_saved(raw, expected_sha256, read, action)` with a bounded reader for the worktree and one action. Local inspection of a published record requires authenticated access to its pinned asset repository. Use `{"design":{"palette":[...]}}` for the direct input, `{"sheet":{}}` for the screening source, `{"status":{}}` for the shortlist and budget or `{"detail":{"candidate":"ID","revision":1}}` for an actual revision. Keep the returned view hashes and proof with the judgment. Use the [bound operation matrix](../../docs/tools/PW_REMOTE.md#four-step-wire) for writes. The synthetic examples below exercise separate test entry points. Never transfer their decisions into a production order.

| Task | Section | Governing contract |
| --- | --- | --- |
| New puzzle, resume, correction | [PW-B](#pw-b-current-production) | [Authoring](../../docs/production/authoring/PUZZLE_AUTHORING.md), [PW-B](../../docs/tools/PW_B_CONTRACT.md) |
| Integrate a final input | [RI-ONE](#ri-one-current-integration) | [ZA-1](../../docs/production/ZA1_ADAPTER.md), [RI-ONE](../../docs/production/PUZZLE_INTEGRATION_SINGLE_PATH.md), [RI](../../docs/production/PUZZLE_INTEGRATION.md) |
| Edit registered puzzles | [Editor](#editing-registered-puzzles) | [PE §13](../../docs/tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung) |
| Raster import and final proof | [RP-3](#rp-3-image-import-and-raster-candidates) | [Production](../../docs/production/PUZZLE_PRODUCTION.md) |
| Fixed correction, repair | [Fixed raster](#fixed-raster-derivation-596c), [RP-5](#rp-5-motif-protected-repair) | [FIXED_RASTER](../../docs/production/FIXED_RASTER.md), [RP-5 contract](../../examples/rp5/README.md) |
| Background derivation | [HP-W2](#hp-w2-background-derivation) | [PUZZLE_BACKGROUNDS](../../docs/production/PUZZLE_BACKGROUNDS.md) |
| Difficulty and rebind | [Orientation v3](#orientation-v3-analysis), [SD2-C](#sd2-c-catalog-analysis-and-adoption) | [SD2 integration](../../docs/difficulty/SD2_INTEGRATION.md) |
| Image type and presentation | — | [Image norms](../../docs/production/images/README.md), [Quality](../../docs/production/PUZZLE_QUALITY.md) |

For current PW productions, the independent proof check runs before the raster offer. Background offers contain the original and the profile-bound PNG saved and reviewed in step 4. An external call with `--input` checks the whole input directory. The bound remote integration uses the candidates' results and confirms source and target bytes.

## RI-ONE: current integration

The current input is a directory with `manifest.json` (`picross-integration-input-v1`) and its final referenced files. [ZA-1](../../docs/production/ZA1_ADAPTER.md) alone defines field forms, quality evidence, rights and decisions; [RI-ONE](../../docs/production/PUZZLE_INTEGRATION_SINGLE_PATH.md) the inventory authority; [RI](../../docs/production/PUZZLE_INTEGRATION.md) the writer.

```text
python -m tools.puzzle_production.target_adapter inspect --input FINAL_INPUT
python -m tools.puzzle_production.target_adapter export --input FINAL_INPUT --output-dir NEW_EXPORT
python -m tools.puzzle_production.target_adapter verify-export --input NEW_EXPORT
python -m tools.puzzle_production.target_adapter plan --input FINAL_INPUT --checkout CHECKOUT
python -m tools.puzzle_production.target_adapter register --input FINAL_INPUT --checkout CHECKOUT
python -m tools.puzzle_production.target_adapter recover-registration --checkout CHECKOUT
python -m tools.puzzle_production.target_adapter check-registry --checkout CHECKOUT
python -m tools.puzzle_production.target_adapter sync-runtime --checkout CHECKOUT
```

- **Read-only:** `inspect`, `verify-export` and `plan` read and check.
- **Writing commands:**
  - `export` writes a new checked copy outside the checkout.
  - `register` checks everything itself and writes only within an explicitly authorized integration order. The two separate diagnostic calls before it are no extra routine duty.
  - `sync-runtime` writes the projection from the current valid sources.
- `prepare-integration` in the authoring builder uses the same export core.
- An identical repeat is a no-op. An occupied ID with other data is a conflict and belongs to targeted editor maintenance.
- Old authoring ZIPs, export/receipt generations and earlier journals are not alternative current integration inputs. Each new command call checks its own inputs; an earlier diagnostic success grants no write authority.
- Budgets, diagnostics and recovery follow the contracts, with no extra compatibility promise for retired writers.
- **Serial integration:** [BA-B plan v2](../../docs/tools/PRODUCTION_BATCH.md#8-ba-b-autorisierte-serielle-einzelintegration). Each job uses this RI-ONE core with a complete current input. The earlier BA-B export/receipt generation is retired; the local 0.6/0.7 batch BA-A was removed in #1025.
- **After a confirmed authorized main integration**, the production actor runs the [v2 production completion](../../docs/production/authoring/PUZZLE_AUTHORING_STEP_5.md#9-produktionsabschluss-und-bereinigung) with `python -m tools.work_publish retire ID --expected WORK_COMMIT`. The publisher reads back branch, release and tag absence. On partial failure, repeat in the same checkout with the same work SHA.

## Editing registered puzzles

[`editor_cli`](editor_cli.py) is the shared CLI for name, category, images and raster. Its request form and targeted check boundary belong to [PE §13](../../docs/tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung). The editor assumes current RI-ONE sources and runs no inventory migration.

```text
python -m tools.puzzle_production.editor_cli list --target-root CHECKOUT
python -m tools.puzzle_production.editor_cli detail --target-root CHECKOUT --id PUZZLE_ID
python -m tools.puzzle_production.editor_cli plan --target-root CHECKOUT --request INPUT/request.json --output PLAN.json
python -m tools.puzzle_production.editor_cli apply --target-root CHECKOUT --plan PLAN.json
python -m tools.puzzle_production.editor_cli recover --target-root CHECKOUT
```

`INPUT` and the new plan file live outside the content checkout. Example: a pure rename of an ID read from `list`:

```json
{
  "format": "picross-editor-request-v2",
  "id": "pz-beispiel",
  "metadata": {"name": "Neuer Motivname"},
  "text": null,
  "profile": null,
  "reveal": null,
  "background": null,
  "imports": {}
}
```

- **Image imports:** `imports` maps the upload keys used to new relative PNG/SVG files under `INPUT`. Reveal uses `{"upload": "reveal"}`; an own background `{"status": "selected", "upload": "background"}`. All states and import limits are in PE. The current request has no actor, origin or confirmation fields.
- **Raster:** raster text and check profile go in the same request. Only an actual logic change creates a new proof, rating and raster revision.
- **Plan, then apply:**
  - `plan` prepares the bound write bytes and changes no content. Review the preview and file list before `apply`.
  - `apply` checks the plan hash and the current old bytes, uses the prepared image/raster bytes, and writes under the shared lock with the runtime last.
  - Stale inputs need a fresh plan. Foreign bytes survive conflicts and recovery.
- **Saves:** handled only by the player per [PE §9.3](../../docs/tools/PUZZLE_EDITOR.md#93-sicherer-automatischer-save-neustart), never by the editor.
- **Thin adapters:** `images_cli` and `raster_cli` are thin adapters of this path (see `--help`). They revive no A2/A3 requests, migrations or old journals. `catalog_reveal` also forwards to the current image CLI. The former A1/A2/A3 and AT image-update guides are in the [historical README](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/tools/puzzle_production/README.md). Visual reveal rules: [REVEAL_TRANSPARENCY](../../docs/production/REVEAL_TRANSPARENCY.md).

**Names and categories** via [`metadata_cli`](metadata_cli.py), with the operation list from [PE §13.2](../../docs/tools/PUZZLE_EDITOR.md#132-geschlossener-änderungsplan-und-kleines-journal):

```text
python -m tools.puzzle_production.metadata_cli view --target-root CHECKOUT
python -m tools.puzzle_production.metadata_cli plan --target-root CHECKOUT --operations OPERATIONS.json --output PLAN.json
python -m tools.puzzle_production.metadata_cli apply --target-root CHECKOUT --plan PLAN.json
python -m tools.puzzle_production.metadata_cli recover --target-root CHECKOUT
```

```json
[
  {"op": "set_metadata", "id": "pz-beispiel", "name": "Neuer Motivname", "category_id": "voegel"}
]
```

`plan` creates the current targeted editor plan. The separate API `catalog_metadata.view/plan/apply` ([PE §7](../../docs/tools/PUZZLE_EDITOR.md#7-metadatenpflege)) stays available; `metadata_cli apply` also accepts its metadata plan v2 with the current shared catalog journal. Not supported: the former v4/v7 migration and its journals. Name/category maintenance never changes definitions, images, raster revisions, ratings or added data.

**Added metadata (KU-B):** `catalog_added` validates time and origin in the record field `added`. Registration, maintenance, rating adoption and recovery use the shared inventory access. Runtime projection and player read compatibility: [RI-ONE §2.1](../../docs/production/PUZZLE_INTEGRATION_SINGLE_PATH.md#21-closed-current-runtime-projection). The separate historical backfill runs explicitly and without analysis:

```text
python -m tools.puzzle_production.catalog_added_history plan --root . --run RUN --base FULL_MAIN_SHA --repository venomenon328/picross --output PLAN.json
python -m tools.puzzle_production.catalog_added_history adopt --root . --plan PLAN.json
python -m tools.puzzle_production.catalog_added_history adopt --root . --plan PLAN.json --apply
```

- **Reads:** only `plan` reads git and, optionally, uniquely bound merged PR histories. Already checked direct first-registration evidence can be passed as a JSON list with `--direct-evidence`.
- **Applying:** `adopt` without `--apply` only reads. Both check the full source bindings, and an identical adoption is a byte/mtime no-op.
- **Follow-up plans:** existing metadata survives them. New IDs or changed sources need a new plan, and foreign bytes block recovery before any mutation.
- **Contract:** [KU-B](../../docs/game/CATALOG_SORTING.md).


## PW-B: current production

New jobs follow the [four-step authoring route](../../docs/production/authoring/RASTER_OFFERS.md) and the closed [PW-B contract](../../docs/tools/PW_B_CONTRACT.md):
- **Storage:** one record plus needed payload files and one shared reference index. No handoff, inventory, ZIP, rulebook snapshot, generator/prompt/repair archive, workspace snapshot or pointer per job. UI and follow-up orders derive from the record and its file/content bindings.
- **Findings (v3 form):** use the closed [v3 form](../../docs/tools/PW_B_CONTRACT.md#pw-find-approved-extension-of-the-decision-data). In the existing builder request, start the current record with `findings=[]` and `instructions={}`.
  - Bind every new observation to its content with `finding_decisions.identity(job, target)`.
  - `declare(row, expected=…, action=…, treatment=…, actor=…, timestamp_utc=…, statement=…)` applies the declaration actually sent. The default treatment visible in the order is stored verbatim.
  - On contradictory treatment, clarify the concrete declaration before continuing.
- **Corrections:** reassess against the actual immediate source record, then call `carry(previous, job, source_id, successor_id, continuing=…)`. `continuing` names the earlier texts still relevant for the successor, even if a finding disappeared. With further blockers, save the actual review state with the declarations already in effect.
- **Upgrading an older current state:** `current_authoring.upgrade(job, observations=…, backgrounds=…, job_blockers=…)`.
  - Negative collective verdicts need concrete newly bound single findings; background originals need their actual profile.
  - Explain earlier assumptions only with an evidenced single mapping, and check job-wide old blockers explicitly.
  - After resume, builder and finalizer, save with the regular publisher and the expected work commit.

**Builder:** `authoring_builder build --request REQUEST --source-root SOURCES --output-root WORK --publish-to CHECKOUT` processes `picross-authoring-current-request-v1`.
- The actor builds the request from actual results and declarations; there is no manual JSON editing in the user flow.
- `finalize-background` processes the same current continuation order.
- An identical resume only completes its own open operation; its journal disappears afterwards.
- The finalizer may derive two projections from one fully checked shared package/record/source context. Only a closed delta of the already independently checked state, background and approval fields is allowed; other presentation, image or offer sources need a full check. Sidecar before record, byte comparison, foreign-data protection, resume and no-op stay binding. Findings are never reused across calls, targets or locks.

**Publisher access.** Before fetching originals, running the finalizer or a large checkout, preflight the planned publisher access from the trusted tool state:

```text
python -m tools.work_publish preflight ID --for publish --repository venomenon328/picross --expected new --auth env
```

- **Running jobs:** for a running job, the expected work SHA replaces `new`. `--for resume` or `--for retire` with the same SHA pre-checks that access.
- **What the preflight proves:** the JSON report lists git refs and release/asset metadata. Only the real publication or completion with remote readback proves write access.
- **Releases:** a fresh own mutable release generation can continue without access to repository settings; new releases need immutability clearly disabled.

**Local workspace ([PW-LOCAL](../../docs/tools/PRODUCTION_GIT_WORKSPACE.md)):**
- **Setup:** For direct PW orders use [PW-LOCAL with --first](../../docs/tools/PRODUCTION_GIT_WORKSPACE.md#entry-and-resume) before generation. On resume, pass the current work SHA and `--originals`.
- **Resuming:** a saved older job worktree is updated in place at the same path. After an interruption, use the bound entry again; with an open publisher journal, continue the reported order.
- **Commands:** run all domain commands from the printed tool state with explicit data paths. `--integration content/BRANCH` provides the own product worktree.

**Saving the local result:**
- **Command:** `python -B -m tools.work_publish publish ID --workspace JOB --expected new --auth env`, or with the expected work SHA.
- **Authentication:** use the same explicit auth source for preflight and publish.
  - `env` uses `GH_TOKEN` or `GITHUB_TOKEN`; on conflict choose `--auth GH_TOKEN` or `--auth GITHUB_TOKEN`.
  - `--auth gh` uses the active github.com login.
- **Resume, originals, completion:** per [PW-B](../../docs/tools/PW_B_CONTRACT.md#build-selection-and-safe-update).

**Integration hand-off:**
- **Derive the input:** `prepare-integration --repository WORK_CHECKOUT --record RECORD --output-dir NEW` derives the current RI-ONE input. In the managed PW job worktree, the hand-off binds the work commit and record hash.
- **Plan and register:** for this delivery, call `target_adapter plan` and `register` with `--input NEW --pw-worktree WORK_CHECKOUT --checkout TARGET`. The plan checks path occupation, and first registration creates both catalog profiles.
- **Background-only maintenance:** creates the current shared editor request instead of a first registration.
- **Product data:** integration gets a clean branch from current main with only the selected final product data. Completion and retirement need no work archives in the product commit.
- **Alternatives:** offered alternatives stay reachable until the actual choice; afterwards, remove dispensable variants without archiving.
- **Remote execution** (preflight, raster offer, product PR, CI readback, retirement): the [bound CLI/Actions entry](../../docs/tools/PW_REMOTE.md). For a qualified, already published step-5 job on an advanced main, locally: `python -B -m tools.production_remote execute --auth gh --root PRIVATE` ([request form and continuation](../../docs/tools/PW_REMOTE.md#continuing-a-published-step-5-delivery-on-current-main)).

### Current image and raster helpers

These use the existing algorithms in the isolated Pillow environment and create no new game mechanics or solver rules.

- `python -m tools.puzzle_production.current_tools image --input IMAGE --design DESIGN --puzzle-id ID --name NAME --output-dir NEW [--corridor PARAMETERS]` writes, per actual candidate, only definition, current proof, preview and, for a complete result, current difficulty. No original/normalization/generator/tool-hash/comparison archives.
  - With an approved `picross-raster-parameters-v2` corridor (`--corridor`), the design `crop` is replaced by the motif's [content box](#raster-corridor-v2-automatic-crop-and-trim) and `trim` by the corridor's non-exact axes. The result reports the effective `crop` and `trim`; the definition has the trimmed size.
- `python -m tools.puzzle_production.current_tools sweep --input MOTIF --corridor PARAMETERS --template TEMPLATE --puzzle-id ID --name NAME --output-dir NEW [--count 3] [--prefix sw1] [--profile line|paired]` is the [raster sweep](#raster-sweep-1054) inside an approved v2 corridor. It writes one result directory per added candidate like `image`, plus `sweep.json` (ranking and counts) and `sweep.png` (motif and chosen rasters with grid, a local review aid only).
- `python -m tools.puzzle_production.current_tools raster --input DEFINITION --mode mono|color --output-dir NEW` checks a current raster independently of how it was made.
  - The full written proof is checked in a fresh verifier process and compared with the final matrix. When stalled, difficulty stays null; there is no qualified offer and no false success.
  - The paired profile only runs with explicit `--profile paired`. The method defaults to the current 0.4.
  - No new algorithms, no automatic profile or budget increase, no catalog analysis.
- `python -m tools.puzzle_production.current_tools background --input ORIGINAL.png --output CURRENT.png` prepares only the current image bytes for the explicitly chosen HG31 profile, with no derivation/tool/codec file. `none`/`standard` need no image run and no null finding. Check and present offers yourself.

**Temporary data:**
- **Lifetime:** temporary analysis, search, mask or repair data may exist during an operation and ends with its current result. Only the current budget use continues in the record.
- **What stays:** the current proof, real rights, motif/parameter conformity, image review and actual decisions stay. Existing active product images are referenced, not copied per job.
- **Old bundle forms:** the old PB-A/PB-H/HP-W2 bundle forms below are historical or temporary operation paths, not retention or admission conditions for new jobs. No automatic restoration of removed production records and no general WIP migration.

## RP-3: image import and raster candidates


### RP-3 image environment

Pillow **exactly 12.3.0**, only for image commands and tests. CI installs [requirements-image.txt](requirements-image.txt) in a temporary venv. Locally (Windows: `.venv/rp3/Scripts/python.exe`; no global install):

```sh
python3 -m venv .venv/rp3
.venv/rp3/bin/python -m pip install --only-binary=:all: -r tools/puzzle_production/requirements-image.txt
.venv/rp3/bin/python -m tools.puzzle_production import-image --input examples/rp3/source.png --design examples/rp3/design.json --output-dir artifacts/rp3-import
.venv/rp3/bin/python -m tools.puzzle_production export-p1 --bundle artifacts/rp3-import --variant area-128 --reveal examples/rp3/reveal.svg --name Fliegenpilz --output-dir artifacts/rp3-export
.venv/rp3/bin/python -m unittest discover -s tests/puzzle_production -p 'test_*.py' -v
```

Every output target must be new. [Example source](../../examples/rp3/README.md). The core solver commands work without Pillow. Reveal catalog profiles additionally need resvg_py 0.5.0 (see [Reveal catalog profiles](#reveal-catalog-profiles)).

### Design, normalization and raster methods

**Design.** `picross-image-design-v1` has exactly the keys of the [example design](../../examples/rp3/design.json).
- **IDs:** `source_id`, variant IDs and color IDs match `[a-z][a-z0-9_-]{0,31}`; `empty` is reserved.
- **Texts:** origin, usage basis and brief are 1..4096 characters each.
- **Working mode:** `working_mode` is explicitly `faithful` or `free`; record interventions in the brief.
- **Size and palette:** target width/height 1..100, rectangles and 1D included. The palette has 1..8 unique foreground IDs with `#rrggbb`; mono requires exactly `ink`. The background/empty RGB differs from every foreground color, white included. The palette is sorted by ID.

**Input images:**
- **Limits:** PNG/JPEG, 32 MiB encoded, 8 million decoded pixels, at most 8192 per source axis, one frame.
- **Rejected:** damaged or truncated files, animation, other formats, high-depth modes and unprofiled CMYK.
- **Supported:** 1/L/LA/P/RGB/RGBA and profiled CMYK.
- **Normalization:**
  - EXIF 1..8 is applied, mirroring included. ICC converts to sRGB with LittleCMS, perceptual intent 0; invalid or unsuitable ICC is rejected.
  - Untagged RGB/gray counts as sRGB; a deviating PNG gamma without sRGB tag/ICC is rejected. Alpha stays separate.
  - The normalized PNG is RGBA without EXIF/ICC/text. Metadata records source mode/size, orientation, treatment and the original ICC hash.

**Crop and fit:**
- `crop=[left,top,right,bottom]` uses oriented source pixels and must lie fully inside the image.
- `fit=exact` requires equal aspect ratios. `contain` deliberately chooses centered blank space over stretching: target rectangle by integer ratio, at least one cell per axis, leftover pixels right/bottom. Very narrow ratios can therefore be quantized by one target cell.
- RGBA is composited onto the chosen background, then reduced to cell resolution with Pillow BOX; alpha is averaged separately with BOX. Below `alpha_below` (1..255) a cell stays empty.
- Computation is in encoded sRGB; no claimed linear or perceptually optimal abstraction.

**Variants (at most eight):**
- **`area`:** in mono, luminance `< threshold` (0..255). In color, nearest RGB by squared Euclidean distance to the palette including empty; ties go to empty, then the lexicographic ID. In color the threshold has no effect but is still stored explicitly.
- **`contour`:** FIND_EDGES on cell luminance, inner values `> threshold`, and the outermost row/column always empty (Pillow would otherwise keep source values there). Selected contour cells become mono `ink` or the nearest color. 1D contours are therefore empty; `area` still works.
- **Final values** are only IDs, no intermediate colors. Clues derive from complete length/color runs.

### Raster corridor v2: automatic crop and trim

[#1054](https://github.com/venomenon328/picross/issues/1054). `picross-raster-parameters-v2` approves a size range instead of up to eight exact v1 imports:

```json
{"format": "picross-raster-parameters-v2",
 "constraints": {"width": {"kind": "approximate", "target": 20, "minimum": 18, "maximum": 22},
                 "height": {"kind": "open", "target": null, "minimum": 12, "maximum": 30},
                 "foreground_colors": {"kind": "exact", "target": 1, "minimum": null, "maximum": null}},
 "mode": "mono", "methods": ["area"], "source_crop": null,
 "derivation": {"cell_edits": true, "protected_features": ["Henkelöffnung"]}}
```

- **Constraints** have the v1 form. The foreground color constraint must admit the mode (mono 1, color 2..8). `methods` is a non-empty subset of `area`/`contour`. `source_crop` is `null` (whole motif) or a pixel rectangle that limits the content search.
- **Content box:** `images.content_box` is the smallest source rectangle with every pixel whose alpha reaches `alpha_below` and whose color, composited on the background, differs from it by more than 16 in one channel. It is derived from the motif bytes alone.
- **Import coverage:** a design is covered when mode and method match, its width and height satisfy the constraints *including* the minimum, its palette size satisfies the color constraint, its `crop` is the content box and its `trim` lists exactly the non-exact axes. `fit` is free; `contain` plus trimming gives tight rasters for any aspect ratio.
- **Trim:** the optional design key `trim` (`["width"]`, `["height"]` or both, in that order) removes empty outer columns/rows after rasterizing, only in the current path. `rasterize` itself never trims, so v1 designs and RP-3 bundles replay byte for byte; `import-image` refuses `trim`.
- **End raster:** exact axes must match. A non-exact axis keeps only its maximum: the minimum binds the import, so trimming may go below it without a new approval. The frame rule therefore always holds on trimmed axes; an empty edge on an exact axis stays an H-01 finding.
- **Derivations:** `fixed` may crop empty, unprotected outer lines on non-exact axes; no crop permission list exists in v2. Fixed RP-3 plans (`fixed_raster`) keep v1.
- **Remote step 3:** with a v2 option the worker derives `crop` and `trim` itself; the request design's values for both are ignored, and the result reports the effective ones.

### Synthetic direct rasters

[Internal origin contract](../../docs/tools/PW_B_CONTRACT.md#internal-raster-origin-v1); since [PW-RASTER-B](../../docs/tools/PW_B_CONTRACT.md#activated-raster-flow-pw-raster-b) also the regular step 3 of records with `raster_flow`. Use the same isolated image environment as the sweep.

1. Open a synthetic or activated `motif_approved`/`raster_review` job with `current_authoring.Checked(job, read)`. Call `raster_inputs.design_context(checked.job, option, palette)` with the approved alternative index and the trusted foreground roles in sorted ID order. Give the designer this result and the selected reveal bytes only. CLI: `python -m tools.puzzle_production.current_tools design-context --record RECORD --palette PALETTE.json [--option N]` adds the reveal path and protected features.
2. Call `raster_inputs.direct(checked, option, palette, drafts)`. Supply one or two objects with exactly `id,reveal,context,palette,cells,protected`. Copy reveal identity, context digest and palette from the design context. The digest covers the stable origin context, exact input record and roles. Use distinct free candidate IDs. Supply 1–50 rectangular rows of 1–50 integer IDs and the feature anchors specified in PW-B. CLI: `current_tools direct --record RECORD --root CHECKOUT --palette PALETTE.json --drafts DRAFTS.json --output-dir NEW` writes one folder per certified draft with its files and `origin.json`, plus `direct.json`.
3. Results follow input order. Each names `started`: true once the draft passed its input checks. A candidate timeout or analysis abort produces one `error` row without payload. Other drafts continue independently. Source rechecks still fail the entire call. Each success gives `id,origin,files`. Measure the returned definition, proof, difficulty and preview bytes under fresh own paths, add the origin to that raster row and use the normal builder against the same predecessor. For a sweep or correction use `raster_inputs.origin(job, row, kind, option, palette, protected, parent=...)` on its generated refs; activated sweep rows use `raster_inputs.flow_palette(definition)` and `protected=[]`. Use the immediate source with its bound origin, option, palette and protection. For size changes include the checked crop diagnosis and shift protected coordinates by its offset. For sweep duplicate lookup compare `matrix_key(definition)` against current keys in the existing candidate callback.
4. **Screening (activated):** render the original reveal and every open raster with `current_tools screening-sheet --reveal REVEAL --raster ID DEFINITION … --output NEW.png`, compare, then call `raster_inputs.screen(draft, verdicts, actor=..., timestamp_utc=...)` with one `candidate,definition_sha256,preview_sha256,outcome` per revision before the builder. `screening_state` reads `Geeignet`, `Korrekturbedarf`, `Verwerfen`, `fehlt` or `veraltet`. After an approved context change call `raster_inputs.rebind(job, read_definition)`.
5. For budget calculations call `charge(used, action, limits=job_limits)` once per admitted sweep row, started valid direct or fixed attempt, or executed RP-5 search (`sweep`, `direct`, `fixed`, `rp5`). Include failed attempts. RP-5 also consumes one round, with `reserve=True` required for round five; `check_round` requires a hypothesis from round three in activated jobs. `screen` costs nothing and `image` consumes one image correction. Carry the returned counters forward in the record.

### Synthetic first offer from PNG originals

[PW-RASTER-B2c](https://github.com/venomenon328/picross/issues/1479#issuecomment-8093326809)
uses [B2a intake](../../docs/tools/PW_IMPORT.md#synthetic-image-intake-b2a)
and the [v2 record](../../docs/tools/PW_B_CONTRACT.md#synthetic-first-offer-record-pw-rasterv2).
Use only isolated Python fixtures with the image environment above and a
confirmed local builder mirror. No CLI, live dispatch or publication.

Each trusted order has the six fields in this example. Keep the UUID and input
for retry. Take `pin` from the last successful builder response and `raw` from
the corresponding record. The example assumes an 8×8 mono corridor with one
protected feature named "tip".

```python
from uuid import uuid4
from tools import production_offer as step

def order(data, pin, published=None):
    return dict(request_id=str(uuid4()), puzzle_id=job_id, test_only=True,
                raster_flow="pw-raster/v2", input=data,
                source=dict(main_commit=source_commit, record_sha256=pin,
                            published_sha256=published))

palette = [dict(id="ink", rgb="#202020")]
ctx = step.local(order({"design": {"palette": palette}}, pin), raw, root, synthetic=True)
drafts = [dict(id=key, label=key, cells=cells,
               protected=[dict(feature="tip", x=0, y=0, value=1)])
          for key, cells in (("d1", matrix1), ("d2", matrix2))]
data = {"direct": dict(context=ctx["context"], reveal_sha256=ctx["reveal"]["sha256"],
                       palette=palette, drafts=drafts)}
trusted = order(data, pin)
result = step.local(trusted, raw, root, synthetic=True)

# Equivalent remote call on a separate fixture at the same predecessor.
trusted_remote = order(data, pin, published_pin)
wire = step.request(trusted_remote, synthetic=True)
other = step.worker(trusted_remote, wire, published_raw, mirror,
                    transport=fixture_get, synthetic=True)
```

The worker compares the entire canonical request with its independent order.
Use the separate SHA-256 of the published v3 bytes and a synthetic transport
with the signature of `work_assets.get` serving release metadata and originals.
Each mutation builds and reopens locally. For the next worker call bind a new
synthetic published representation of that result. On interruption repeat
the identical call with the original inputs and mirror. Never infer a new pin
from an interrupted save.

| Single input key | Value and effect |
| --- | --- |
| design | Only `palette` in role order. Give the designer only the returned reveal identity, original bytes, corridor including protected features, palette and context digest. |
| direct | As above, one or two fresh IDs per call. Check the full corridor and every anchor. Each started certification attempt costs one even on duplicate or failure. Add missing templates through B2a before sweeping. |
| sweep | `slot` A or B, `candidate` motif ID, its `revision,binding,motif_sha256`, [sweep template](../../docs/tools/PW_REMOTE.md#step-3-on-the-published-candidate) under `template` and `count` 1–8 within remaining attempts. Use two qualified, visually distinct abstractions. Repeat with the same assessed originals. Each pass skips known hits of that exact source revision before solving. Each retained row costs one attempt. Without a certified hit keep at most the best stalled fallback. IDs start at `sweep_a-1` and `sweep_b-1` and skip occupied names. Both generation routes use the line profile. |
| sheet | Empty object. Inspect the returned PNG bytes in `sheet` and retain `sheet_sha256`. |
| screening | `sheet_sha256,actor,timestamp_utc,verdicts`. For each inspected candidate supply `candidate,revision,definition_sha256,preview_sha256` from the card, next `screening_revision` (current + 1) and explicit `outcome` (Geeignet, Korrekturbedarf or Verwerfen). |
| shortlist | Explicit list of IDs, for example `["d1","d2","sweep_a-1","sweep_a-2","sweep_b-1","sweep_b-2"]`. No automatic substitution, consent or choice. |
| assign | The explicit source change below. Available even on a ready offer. |
| status | Empty object. Reopen the pinned report even with no candidates or after consent. |
| accept_subset | Exactly the displayed `shortlist`, its `subset_binding` and `declaration`. |
| raise_budget | Integers `previous` (current raster limit), `limit` (higher, at most 1,000,000) and `declaration`. Only the raster limit changes. |

Mutations return builder status, `record_sha256` and a fresh report. Generation
adds per-draft results or sweep diagnostics. The report (also on `sheet`)
includes candidate cards by ID with actual origin, dimensions, mode, colors,
rating, certification and screening, the explicit shortlist, conflict-free
IDs in `valid`, cumulative use, state and selection. Read `offer` for eligible
groups, rejection reasons, conflicts, missing counts, remaining attempts and
readiness. Compare `used` with `limits` and follow `actions` for available
mutations. At a shortfall use another direct input or sweep in the remaining
budget. On sweep status `none`, inspect `reason`, `duplicates`, `filtered` and
`uncertified` and stop. Screen new rows on a fresh sheet and submit the
shortlist explicitly. Cross-source duplicates conflict on that list.

At exhaustion with no ready offer, check `decision_needed`. Use existing
alternatives or send one expressly authorized owner decision. Never accept
the filtered `valid` portion of a conflicting list. Example for the same
confirmed predecessor and the two alternative synthetic orders (execute
only the commissioned one locally or through the worker above).

```python
report = step.local(order({"status": {}}, pin), raw, root, synthetic=True)
owner = dict(actor="Synthetic owner", timestamp_utc="2026-12-26T10:00:00Z")
if "accept_subset" in report["actions"]:
    accept = order({"accept_subset": dict(shortlist=report["shortlist"],
                    subset_binding=report["offer"]["subset_binding"],
                    declaration=dict(owner, statement="Accept the displayed subset"))}, pin)
if "raise_budget" in report["actions"]:
    old = report["limits"]["raster_candidates"]
    extend = order({"raise_budget": dict(previous=old, limit=old + 1,
                    declaration=dict(owner, statement=f"Authorize {old + 1} attempts"))}, pin)
```

Acceptance returns `subset_accepted=true`, `ready=true`, `complete=false`
inside `offer`. An extension restores remaining attempts and invalidates the
old binding. Read ready offers with `status` or `sheet`. Both outcomes stay
at `reveal_review` without raster choice or detail approval.

#### Private first offer (PW-INTERN-A)

[Scope](https://github.com/venomenon328/picross/issues/1518#issuecomment-8280523662).
Only isolated synthetic v5 mirrors can call
`tools.production_internal.run(order, predecessor, root, synthetic=True, originals=png, transport=None, response=None)`.
No CLI, live dispatch, PW intake, publication, detail approval or selection.
The active [execution](../../docs/production/authoring/RASTER_OFFERS.md#execution) stays unchanged.

1. Keep the trusted continuation's `request_id,puzzle_id,test_only,raster_flow,source`
   fixed throughout this continuation. Use a fresh operation UUID for the
   continuation. Pin the saved direct predecessor with the chosen reveal,
   mandate, protected features, single corridor and two distinct certified
   direct drafts. For a synthetic published predecessor supply both SHA-256
   pins, published bytes and a fixture reader as above. The mirror must
   contain the matching local record and originals.
2. The remaining fields are `images` (two [B2a](../../docs/tools/PW_IMPORT.md#synthetic-image-intake-b2a)
   motif rows with explicit A/B slots), cumulative `image_corrections`,
   `templates` (A and B sweep designs) and `extra` (normally empty, up to 20
   additional pre-screen batches of `slot,count`, 1–8 each). Supply PNG bytes
   by asset ID as `originals`. Use visually distinct designs and actual
   Q-M judgments on each original and its target/minimum rendering.
3. The builder saves the pair and each sweep separately. The first batches
   request two per slot within the remaining budget. Resume with the same
   order and predecessor. After admission the saved originals suffice.
   The current record owns all data and costs. Its private receipt binds
   the order, last response and pending batches. Repeat an interrupted
   input exactly so the sealed journal can finish. A changed pin, generation,
   original or operation stops the call. A private SHA never confirms publication.
4. Read `need`. Send `response={"at": report["record_sha256"], "input": data}`
   for the requested operation only. Use the single-key inputs above.
   For `screening` inspect the returned sheet and judge pending IDs. For
   `shortlist` explicitly list the chosen eligible IDs, recommendation first.
   Missing sweep groups refill automatically within budget and require new
   judgments. For `direct` provide fresh independent designs under the original
   reveal and context. If no direct payload was produced, `direct_failure`
   distinguishes invalid inputs (no charge) from duplicates (one charge per
   started attempt). Keep the displayed list and use the new report's
   `need` and `record_sha256` for the next explicit response. A technical
   stop returns `blocked` with the cause and current record pin in `halt`.
5. Check `used,limits` and `offer.missing,offer.remaining`. Only
   `accept_subset` allows explicit consent to the displayed nonempty exhausted
   list. `exhausted` permits no choice. Only `ready` returns a recommendation.
   Keep the full offer and an accepted subset distinct via `offer.complete`.
   No budget extension, raster choice or context operation is exposed here.

#### Local internal offer (PW-INTERN-B)

[Package decision](https://github.com/venomenon328/picross/issues/1518#issuecomment-8294438165).
Isolated mirror only. The active [execution](../../docs/production/authoring/RASTER_OFFERS.md#execution)
is unchanged. From the repository root with Git, Python and Pillow, run

```sh
python -B -m unittest tools.test_production_remote.RemoteTests.test_internal_local tools.test_production_remote.RemoteTests.test_internal_shortfall tools.test_production_remote.RemoteTests.test_internal_exhausted tools.test_production_remote.RemoteTests.test_internal_restart tools.test_production_remote.RemoteTests.test_internal_reservation
```

The fixture creates a local bare remote, a clean trusted test catalog, a
private root and an external asset role with synthetic REST and real PNG
bytes. On an unchosen regular v5 mirror it uses the existing v2 step3
`commission` and `direct` operations. Verify each published successor.
Use only the chosen reveal for the two independent direct designs.

- Within this host call `tools.production_internal_local.execute(root, request, originals=png, response=None, retry=None)`.
  Keep one root for all operations. The exact request contains `job, main,
  expected, record_sha256, request_id, raster_flow, images, templates,
  image_corrections, extra`. Use the puzzle ID, trusted main SHA, published
  direct work SHA and published record SHA-256, fresh UUIDv4 and
  `pw-raster/v2`. Supply the last four fields and PNG byte map as in A.
  Include rights, distinct A/B identities, Q-M01–03 judgments, the checked
  target/minimum preview digest and each sweep design. Supply no record.
- Keep this request unchanged. The local request worktree shares Git objects
  and a job lock. Its builder retains originals, decisions and cumulative
  usage. The private receipt binds each response and its prior pin. After
  template installation omit `originals` or repeat the exact bytes.
  Reservation claims the UUID before the job predecessor. After interruption
  resume the same request. Only a proven UUID loser with a free predecessor
  can start again with a fresh UUID.
- For `status=private` follow A's `need` and response form. Use the private
  `record_sha256` for `at`. The published predecessor hash stays in
  `published_sha256`. Screen the actual returned sheet. The actor supplies
  missing direct designs and the explicit recommendation-first list.
  Automatic sweeps replenish A/B. Exhaustion with no eligible candidate
  leaves no choice. Only explicit consent to the displayed nonempty subset
  permits partial publication.
- On `need=technical-stop` inspect `reason`, resolve the cause and repeat
  the stopped input with its latest `retry` digest. If the reply is lost,
  repeat the exact call including its original retry value (or none).
  This returns the stop, the next stop with a new digest, the still-current
  private result or the confirmed publication. A consumed retry cannot
  advance a pending publication. For an interrupted builder or
  publisher retain the same root, intent, journals and input. Reopen the
  same request after a lost response. On a conflict or unresolved lease
  establish the outcome before proceeding. Never reset budgets, replace
  a generation or delete an uncertain upload.
- Only `status=published` confirms the new `work` SHA and `published_sha256`
  after independent ref, release, original and offer checks. Inspect
  `candidates, valid, recommendation, used, limits`. Detail, choice and
  context remain separate. No app, inbox, model call or dispatch is involved.

C still needs a verified native, request-bound ChatGPT-to-worker transfer
of new PNG bytes, retention and cleanup, worker checkpoint and independent
reader. B adds no remote wire or production command.

#### Synthetic detail and context boundary

[PW-RASTER-B2i](https://github.com/venomenon328/picross/issues/1479#issuecomment-8131522272)
extends the B1 first-offer shape only for the isolated calls above. Nothing
here enables live intake or changes the active five-step reader.

1. For a complete or exhausted valid shortlist, send `detail={candidate,revision}`.
   Read the card and diagnostics. Open the returned original reveal, template
   if present, small, preview, grid and cells_clues PNGs. Read the definition,
   proof and difficulty. Check both axes at 24 and 14 px in normal, dim and
   crossed states. Missing material blocks the inspection. Report general UI
   defects separately. Follow [quality](../../docs/production/PUZZLE_QUALITY.md).
   A previously inspected, unchanged draft remains addressable even when
   blocked or no longer listed, including after its verified template leaves
   the current pair. An empty `display.members` allows only
   separate finding decisions on the fresh pin, with assessment and choice
   null. It grants no selection or subset consent.
2. Send `decide={candidate,revision,display,assessment,decisions,choice}`.
   Copy the entire display. Use null for an omitted assessment or choice.
   The assessment contains `inspected=true`, the exact returned `views`,
   `pairs` mapping every returned ID pair to the actual visual observation,
   the seven PW-FIND criterion summaries in `review` and an `observations`
   list of concrete [finding fields](finding_decisions.py) without target,
   content or decision. These are explicit synthetic reviewer declarations.
   The worker regenerates the bound views. It cannot infer a visual verdict.
   On the first assessment of a correction, PW-FIND carries uniquely covered
   effective decisions from its immediate source. Include optional
   `assessment.continuing` with still relevant source treatment texts, even
   for findings that disappeared. Read them back in `instructions`.
   Reassessing the same revision keeps the original declaration for a
   uniquely matching observation and updates its dependent bindings.
   Loss of coverage or withdrawal removes dependent acceptances through
   the correction chain. Independent decisions and continuing texts remain.
3. For each decision send `id,expected,action,treatment,actor,timestamp_utc,statement`.
   Use the finding binding including target and content, with action
   `accept` or `revoke`. Check `applied` and `errors` separately. A separate
   save advances the selection revision on change and expires subset consent.
   For a diagnosed frame or negative pair before listing use the separate
   `exception={candidate,revision,definition_sha256,criterion,evidence,declaration}`
   with the exact criterion and UTF-8 evidence text.
4. Only for an actual owner choice, include `choice={candidate,revision,
   display_sha256,accept_subset,declaration}` in decide. Use contract.digest
   on display. Set accept_subset to the displayed subset binding for combined
   consent, otherwise null. A declaration has actor, timestamp_utc and
   statement. The same call may contain the assessment and finding decisions.
5. The terminal synthetic record adds a raster decision and `offer.handover`
   (original display, consent and final selection digest). The row's inspection
   binds views, pairs, basis and revocation timestamps. Only the chosen chain
   and dependencies of charged repair pins remain. The original B2h history
   still binds earlier IDs and stamps through the immutable approval digest.
   An empty historical context must have a live operation pin before choice.
   Its approved entry survives retirement of the last profile using it.
   Retry the exact interrupted order with its original predecessor and pins.
   Call `status={}` with the saved pin for the read-only background_review
   context. No human motif choice or background is created.

#### Synthetic corridor and palette changes

Use one [isolated order](#synthetic-first-offer-from-png-originals) at a time,
including for a ready offer. See [retention and charges](../../docs/tools/PW_B_CONTRACT.md#owner-amendments-and-palette-replay).
For `parameters` supply `source=report["parameter_source"]`, the complete
new v2 option as `approved`, and the actual owner's `declaration` with
actor, timestamp_utc and statement. Supply `amendments={}` unless changing
a fixed field or protected_features. For each such change supply its exact
values, e.g. `{"mode":{"before":"mono","after":"color"}}`. Change the
foreground constraint in the same option. An unchanged corridor is rejected.
Reopen and reassess templates against the new previews before using them.

For a palette comparison take the exact immediate definition and the
[fixed protection fields](#synthetic-fixed-correction) including protected
empty areas. Use the [target format](../../docs/tools/PW_B_CONTRACT.md#palette-corrections).
For example, on an eligible mono source with the mask and mapping already
prepared and the current record in `raw`:

```python
from tools.puzzle_production import editor_cli
from tools.puzzle_production.raster_offers import mask_hash

source = report["palette_sources"]["d1"]
plan = dict(source=source, output="umber", label="Umber", profile="line",
            rationale="Darken the wing against paper", expected_palette=definition["palette"],
            cells=cells, feature_cells=features, mask_sha256=mask_hash(source, cells, features),
            target=dict(colors=["#552211"], mapping=[1], cells=[], matrix=None), plan_sha256=None)
trusted = order({"palette": plan}, pin)
comparison = step.local(trusted, raw, root, synthetic=True)["palette"]
html = editor_cli.palette_paper(comparison)
```

Inspect the actual views, warnings, negative pairs, hints and protected RGB.
Preview is read-only. Only on a separate explicit apply order set
`plan["plan_sha256"] = comparison["plan_hash"]` and call again with the same
UUID, pins and otherwise identical inputs. On a worker regenerate the wire
from that trusted order. For incompatible targets obtain the separate
parameter decision first and plan again. Inspect `palette.outcome` and the
current cards. Use fresh screening and an explicit shortlist, or the fixed
follow-up operations below on a complete offer. Incompatible historical
rows cannot be screened. Never infer consent from a comparison.

#### Synthetic diagnosis and profile check

Use the [same isolated order](#synthetic-first-offer-from-png-originals) locally or on a hydrated worker mirror. Take `source` unchanged from the current `fixed_sources`, including for direct and sweep rows. See [evidence and replay](../../docs/tools/PW_B_CONTRACT.md#synthetic-first-offer-record-pw-rasterv2).

```python
source = report["fixed_sources"]["d1"]
query = order({"diagnosis": dict(source=source, uniqueness=False, max_nodes=0)}, pin)
check = order({"profile_check": dict(source=source, profile="paired",
                                     rationale="Resolve the open wing crossings without moving cells")}, pin)
```

- Diagnosis needs the current proof. Read zero-based `open_domains` as x, y and remaining values, with crossing `rows` and `columns`. Request `uniqueness=True` and 0–100000 nodes only for an open question. Inspect the search status, reason, statistics, witnesses and differences separately. Even `unique` grants no certification.
- Use `line` for missing evidence and `paired` on a visually viable line fixpoint before editing for logic. Read `profile_check.outcome` (updated, reused or aborted) and the actual reason. Retry interruptions with the identical order and original pins. After an update refresh the source and inspect the new screening revision explicitly.
- Both operations can address a ready offer and cost zero. Candidate cards show `proof_status`, `profile`, `reason`, `technical` blockers and `certified`. Check `fixed_sources` for structurally bound IDs and `offer.eligible` for currently qualified IDs. A stalled or aborted draft remains internal even with Geeignet.

#### Synthetic fixed correction

Use the same isolated local or worker order with one `fixed` object.
Take `source` verbatim from `status["fixed_sources"][candidate]`. It binds
`candidate,revision,definition_sha256,matrix_sha256,proof_sha256,origin_sha256,parameters_sha256,reveal_sha256,template`.
The proof hash can be null. The template is null for direct ancestry or the
exact assessed `id,revision,binding,sha256` for sweep ancestry. Use the actual
definition and commissioned changes. Stop for a decision on material changes
or a change of mandate, corridor or palette.

Example for an 8×8 draft with an empty left edge and protected tip at (1,0).

```python
from tools.puzzle_production.raster_offers import mask_hash

source = report["fixed_sources"]["d1"]
cells = [[False]*8 for _ in range(8)]
cells[0][1] = True
features = [dict(feature="tip", cells=[[1, 0]])]
plan = dict(source=source, output="trim", label="Closer framing", profile="line",
            rationale="Remove the empty column beside the tip",
            cells=cells, feature_cells=features, mask_sha256=mask_hash(source, cells, features),
            protection=declaration, edits=[], max_changes=0, crop=[1, 0, 8, 8])
trusted = order({"fixed": plan}, pin)
```

Use [fixed geometry](../../docs/production/FIXED_RASTER.md#closed-plan)
and the [v2 end limits](#raster-corridor-v2-automatic-crop-and-trim).
Map every feature in corridor order, including all anchors and inherited
coordinates. Protect empty cells too. Supply the actual `protection`
(`actor,timestamp_utc,statement`) for a crop with features, otherwise optional.
Use `line` or `paired`. Each started attempt costs one raster, including
duplicates and aborts. Inspect `fixed.started`, `outcome` and the candidate,
duplicate ID or reason. A stalled result is a draft. An unchanged full
rectangle without edits costs zero.

On a complete offer use `fixed_screening={source,screening}` with the **new**
source and the usual sheet input for this successor alone. Then submit
`fixed_shortlist={source,shortlist}` with the explicit replacement in the same
group. The old offer stays intact until that change. An accepted subset has
no remaining budget. To authorize further work on that basis use
`fixed_budget={source,raise_budget}` with the existing budget declaration and
limit fields. This expires consent. Review any later shortfall anew.
Retry interruptions with the identical order and original pins.

#### Synthetic protected repair

Use the [same isolated order](#synthetic-first-offer-from-png-originals) with
`synthetic=True`, a current unresolved proof and an approved cell-edit
corridor. Inspect the diagnosis and consider a paired check first. Use the
actual feature map and a visually viable source. Stop for a material change
or a change of mandate. This example assumes the same protected tip as above.

```python
source = report["fixed_sources"]["d1"]
cells = [[False]*8 for _ in range(8)]
cells[0][1] = True
features = [dict(feature="tip", cells=[[1, 0]])]
config = dict(max_changes=2, max_candidates=64, max_steps=512,
              search_seconds=60, search_lines=100000, final_seconds=120,
              final_lines=100000, seed=7, order="seeded-frontier-v1",
              operators=["single-cell"])
plan = dict(source=source, output="wing", label="Wing", profile="line",
            hypothesis="Closing the gap at the left wing resolves the open crossings",
            rationale="Preserve the empty space around the tip and vary the inner edge",
            cells=cells, feature_cells=features, mask_sha256=mask_hash(source, cells, features),
            region=[[2, 1], [3, 1]], config=config, extra_changes_reason=None)
trusted = order({"repair": plan}, pin)
```

Use `line` or `paired`. Retain the paired profile once bound. An optional
`region` lists distinct unprotected zero-based source coordinates. Omit it
to search all open mask positions. Bind every feature and inherited cell
including protected empties. A hypothesis, rationale and real search and
final budgets are mandatory. Round one allows 2 changed positions, 64
evaluations and 512 proposals. Later ceilings are 128 and 1024 with a concrete
`extra_changes_reason` above two edits. After two rounds reassess the motif.
Rounds 3–5 need a new hypothesis and round 5 also needs `reserve=True`.
Respect the job limits. Output and request renaming cannot buy another run.

Read `repair.outcome`, `reason`, `selected` (search hit), `candidates`,
`proposals`, and measured `search` and `final` use. Timings are cooperative.
Each admitted execution consumes one raster and one round, including
`budget_exhausted`, `duplicate` and `aborted`. Only `found` has a new
`candidate`. Check the changed view afresh and use the explicit fixed
screening and same-group shortlist operations above. On a miss inspect the
remaining limits and change the region or basis with a new justification,
or request a specific fixed edit. For a final limit failure reassess resources.
Use the [record retry rules](../../docs/tools/PW_B_CONTRACT.md#synthetic-first-offer-record-pw-rasterv2).

#### Change internal templates

[PW-RASTER-B2d](https://github.com/venomenon328/picross/issues/1479#issuecomment-8096865334)
uses the same pinned fixture and corridor. Read `status` for `templates` by ID
(reference and blocker), ordered `pair`, `selection_revision`, `source_actions`,
`image_corrections_remaining` and `image_blocker`. Each reference contains
`id,revision,binding,sha256`. Only a previous slot may be null.

1. Add PNGs through the synthetic B2a motif order with `images`. Use
   `slot=null` to leave a template available. A or B still fills an empty
   slot. Keep distinct IDs and unused paths. Report actual cumulative
   `image_corrections` on the order if any rounds were used.
2. To correct, also give `correction` (the immediate basis reference),
   the increased cumulative count including failed rounds, and exactly one
   new unassigned image labelled `Korrektur von <id> · <description>`.
   A ready offer accepts the corrected image as an alternative. For failed
   rounds use the same fields with `images=[]`. Both outcomes keep the pair
   and shortlist. Use a separate assignment to switch sources. A complete offer stays ready.
   The new budget invalidates subset consent. Reopen with `status` and
   obtain a fresh declaration on the new `subset_binding` before accepting.
   For a fresh assessment without editing, send only `reassess` with
   `previous` (reference), `review,findings,preview_sha256,binding`.
   Bind the next revision over the updated judgments and findings.
   Report an open finding or revocation with its actual evidence. The
   retained template then blocks dependent sweeps until a new qualified
   assessment. Generate fresh sweeps and screenings for that revision.
3. Inspect the actual abstractions and their target/minimum previews.
   The AI describes the design differences in `assessment`. Use two qualified
   originals with distinct hashes. For example, after adding C to replace A,

   ```python
   change = dict(previous=report["pair"],
                 pair=[report["templates"]["C"]["reference"], report["pair"][1]],
                 assessment=dict(actor="Synthetic AI", timestamp_utc="2026-12-26T10:00:00Z",
                                 statement="Wider body versus a deep wing cutout"))
   trusted = order({"assign": change}, pin)
   ```

   Use the local or worker call above. Alternatively supply `assignment=change`
   in the trusted motif order, alone or with unassigned images. For new
   originals give their exact revision-one references. Use `local={}` for
   input without files or the bound delivery. Supply the synthetic release
   reader as `transport` for published inputs. Retry with the identical order,
   delivery and files. Change sources on a ready offer only by explicit
   assignment or reassessment of an assigned source.
4. Check conflicts on the retained shortlist. Sweep the new slot, inspect and
   screen fresh results, then list the desired IDs explicitly. Returning to a
   prior pair cannot restore subset consent. A changed assessment also
   invalidates the dependent sweeps even when the PNG bytes stay identical.

### Raster sweep (#1054)

`raster_sweep.run` replaces sequential single imports inside one approved v2 corridor; #1105 added `majority`, cleaned variants and the contact sheet. It is deterministic: the same motif bytes, corridor, template, count and prefix give the same candidates.

1. **Imports:** for each method and each admissible width, the height follows the content-box aspect ratio (floor and ceiling, and vice versa per height); exact axes stay fixed. If the ratio lies outside the range, the nearest height per width is used. Mono `area` uses the Otsu threshold of the composited content box ±32 (middle of a flat optimum); color uses `majority` (below); `contour` uses 32 and 64. At most 240 imports, evenly subsampled.
2. **Cleaned variants:** with `derivation.cell_edits: true`, each raw raster also yields `clean` levels 1 and 2. A level merges every same-value area of at most that many cells into its most frequent 4-neighbor value: foreground anywhere, empty only as an inner hole (not touching the raster edge). Smallest areas first, ties prefer foreground, then the smaller ID. Trimming follows the cleanup.
3. **Cheap filters:** color count against mode and constraint, exact duplicate matrices, the frame rule (only exact axes can fail) and negative palette pairs (color).
4. **Screening:** the line solver with 5 s and 50000 line evaluations per raster, 300 s in total; `solved`, `stalled` and `aborted` stay ranked, others are filtered.
5. **Rank:** solved before stalled before aborted, then motif fidelity minus 0.005 per cell of distance to the target size, then size, method, threshold and level. Fidelity is the share of agreeing non-empty subpixels against the same import at 4× resolution, so padding never counts.
6. **Offer order and certification:** sizes in the order of their best solved row; per size its best row of each level. The first `count` (1–8, standard 6) go through `current_tools.raster` (fresh verifier process, SD2 difficulty). A solved row that fails certification is removed and counted as `uncertified`. Without any solved row, the best stalled one is added as a draft for `profile_check`/`repair`; it is no offer. Record duplicates are skipped. No cell search: RP-5 stays an explicit actor operation.
7. **Contact sheet:** `render_sheet` draws the motif and each raster with a five-cell grid and a caption (ID, size, variant, color count, single-cell foreground areas). Locally it is `sweep.png`; remotely the delivery role `sweep-sheet`.

**Step-2 motif preview (#1105).** `raster_sweep.motif_preview` (local: `current_tools motif-preview --input --corridor --output`; remote: delivery role `motif-raster`) rasterizes the motif inside a v2 corridor at the target (else maximum) width and the smaller minimum width. Background: white when the motif has transparency, else the most frequent border color. Palette: mono `ink`, color the most frequent clearly distinct motif colors (at most the corridor target or maximum, up to 8). Method as in the sweep, without cleanup or certification. Per size it reports single cells and `fine_share`: the share of motif foreground removed by a one-cell morphological opening at 8 px per cell, i.e. detail thinner than one cell. A high share argues for a simpler motif or a larger corridor.

**`majority` method (#1105).** Each source pixel is one class: empty below `alpha_below`, otherwise mono `ink` below the luminance threshold, or the RGB-nearest of background (empty) and palette. A cell takes the class with the largest area share (BOX); ties go to empty, then palette order. Unlike `area`, whose mean color at a two-color edge often lies nearest to a third palette color, it never assigns a color the cell does not contain. A v2 corridor that approves `area` also covers `majority`. `area` and `contour` keep their exact replay.

### Identity, evidence and the P1 boundary

- **Candidate (`picross-image-candidate-v1`):**
  - Carries revision 1, source ID, normalized file SHA-256, the full design/variant, tool `rp3-image-1`, the Pillow, JPEG, LittleCMS and zlib versions actually used, the matrix and the normalized logic hash.
  - Its SHA-256 uses the canonical JSON bytes of the core without the `id` field; timings are excluded. Equal normalization, parameters and versions give the same candidate.
  - Different codec builds may compress identical pixels differently and then get different candidate IDs. Existing bundles keep their actual producer bytes and versions.
- **Replay:**
  - Needs the same tool and Pillow version, plus **exact** RGBA pixel and normalization metadata equality with the freshly decoded original, recomputed matrix and clues, and exact comparison raster pixels.
  - A single deviating normalization pixel is rejected; JPEG/ICC rounding is not tolerated. No cross-platform byte identity is promised.
- **Manifest (`picross-image-manifest-v1`):**
  - Binds original bytes, normalized PNG, design, candidate, logic, the actual proof, result, cell PNG, HTML and brief by file hash. All candidates stay comparable, also at a fixpoint or abort.
  - Solver and independent verifier get only the existing v1/v2 logic input, without matrix, image or motif. `--seconds` 120 and `--max-lines` 100000 apply separately per solver/verifier and variant; there is no overall image time limit and no OS process/RSS limit claim.
  - `import-image` returns `produced`/0 once the bundle is created, even if single candidates are **not** certified.
- **`export-p1`:**
  - Reconstructs original → normalization → matrix → clues, checks all bound files and independently replays the **written** proof. Result flags or exit codes are not enough.
  - Only `solved`/certified with singleton final domains equal to the intended matrix may be exported.
  - Changed raster, clues or color semantics bind other logic, so an old proof fails. Pure RGB/asset changes may keep the logic but need current origin, identity and asset binding and a separate motif check.
- **First P1 adapter `rp3-p1-square-mono-1`** (historical demo):
  - **Accepted input:** only square mono with at least one filled cell, fixed neutral ID **F-04**, revision 1..1000000, and a name of 1..128 characters set only at completion.
  - **Mapping:** color IDs map deterministically to 1..N and empty to 0; no domain bitmasks in the P1 raster. Schema 2 with exactly derived clues, and `res://art/f04.svg` as bound reveal.
  - **SVG:** a local bounded shape/gradient resource with square numeric size, at least two image pixels per cell and at most 8192; no external references, execution or entities.
  - **Rejected:** PNG reveals and rectangle or color exports. No automatic overwrite or registration, no public import UI and no second game logic.
  - **Export record:** `picross-p1-export-v1` binds production manifest, candidate, logic/proof, definition/revision, color mapping and reveal file hash. New content goes through ZA-1 with explicit approval, category and registration.

## PW palette correction

Use the current [PW workspace](../../docs/tools/PRODUCTION_GIT_WORKSPACE.md) after resume, with fresh `origin/main`. Check [the step 3 operation matrix](../../docs/tools/PW_REMOTE.md#step-3-on-the-published-candidate) and [the target form](../../docs/tools/PW_B_CONTRACT.md#palette-corrections). Use one private scratch directory per call. Example for an existing two-color candidate with a verified boolean protection mask `cells` and approved feature coordinates `features`. Supply the job worktree `root`, temporary parent `tmp`, job ID `key` and source ID `candidate`.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import production_remote_raster as ops
from tools.puzzle_production import catalog_io as io, current_authoring as pw, editor_cli

job = pw.validate(io.json_bytes(io.read(root, pw.path(key), pw.LIMIT), pw.LIMIT))
row = next(r for r in job["rasters"] if r["id"] == candidate)
definition = io.json_bytes(ops.bound_bytes(root, row["definition"]), 2*pw.LIMIT)
source = ops.source_binding(job, row, definition)
mask = dict(before_sha256=source["definition_sha256"], motif_sha256=source["motif_sha256"], cells=cells)
change = dict(source=source, output="fix-1", label="Schließe mit klarerer Lasche",
              profile="paired", rationale="Farben besser trennen", cells=cells, feature_cells=features,
              mask_sha256=io.checksum(pw.encoded(mask)), expected_palette=definition["palette"],
              target=dict(colors=["#882211", "#214a80"], mapping=[1, 2], cells=[], matrix=None),
              plan_sha256=None)

def run(change):
    with TemporaryDirectory(dir=tmp) as scratch:
        return ops.execute({"palette": change}, job, root, Path(scratch))

preview = run(change)["palette"]
html = editor_cli.palette_paper(preview)
```

Show the self-contained HTML and the assessment before applying. To add a third color, append its RGB and assign e.g. `cells=[dict(row=1,column=5,id=3)]` on a permitted cell. To merge that third ID back into 1 use two colors and `mapping=[1,2,1]`. Rebuild the preview on any change. Only on authority, call `run(dict(change, plan_sha256=preview["plan_hash"]))`. Read back the job and use the normal PW publisher with the expected predecessor. Never run on an already registered ID. Activated records use the same command; after a colour corridor decision, a historical source may remain for palette derivation but cannot be screened or selected. Screen and assess the new candidate independently and choose it anew; keep its origin chain. On response loss check the saved successor before repeating any work.

## Fixed raster derivation (#596/C)

For current PW candidates the chat uses [PW-REMOTE](../../docs/tools/PW_REMOTE.md#step-3-on-the-published-candidate). The [contract](../../docs/production/FIXED_RASTER.md) defines the closed parameter/plan/record/manifest forms and limits.
- **`fixed`:** checks original coordinates, previous values, mask and allowed outer sides.
- **`repair`:** uses the RP-5 search core directly on the bound raster.
- **Hand-off:** both pass the final definition to the current check and rating helper.

```text
python -m tools.puzzle_production.fixed_raster derive --root ROOT --plan PLAN --output OUT
python -m tools.puzzle_production.fixed_raster inspect --root ROOT --bundle BUNDLE
```

`source_type=fixed`, no manual override. The current authoring generation is in [PW-B](../../docs/tools/PW_B_CONTRACT.md). For active difficulty, additionally run `catalog_analysis` with explicit method 0.4.

## RP-5: motif-protected repair

The versioned contract, status/exit codes and schema/hash/resource limits are in the [RP-5 contract](../../examples/rp5/README.md). It uses the same isolated image environment. P1 export and the game are unchanged, and `export-p1` rejects the repair manifest.

```text
python -m tools.puzzle_production.repair search --reference CURRENT_IMPORT_BUNDLE --plan REPAIR_PLAN.json --output-dir NEW_REPAIR_BUNDLE
python -m tools.puzzle_production.repair verify --reference CURRENT_IMPORT_BUNDLE --bundle REPAIR_BUNDLE --report NEW_REPORT.json
```

- **Outputs:** all output paths are new.
- **Readers:** the explicitly used old operation reader rebuilds its candidates temporarily; current authoring readers check only the current result. An original abort is never upgraded to a logical approval.
- **What remains:** current results keep no before/after, plan or protection-mask copy after the operation. CI checks the method with synthetic inputs; the old RP5 corpus, its search plans and the replay job are not needed.

**ZA-1 manual authorizations** (fixed manual edits without search; their field forms are in [ZA-1](../../docs/production/ZA1_ADAPTER.md#creative-tools-and-domain-quality)). All of them belong to the working check, not to the catalog input, and none replaces RP-5 or its search/evidence contract:

| Version | Adds |
| --- | --- |
| v1 | Fixed manual mono removals |
| v2 | Fixed manual insertions in stored mono raster imports and a border-rule exception bound to the final choice. Both RP-3 bundles, all fixed edits and the final proof are checked fresh; original ZIP, handoff and inventory stay unchanged. |
| v3 | Already sealed fixed color corrections with later human motif/parameter acceptance: a bounded chain of stored edits with exact protection masks, with all RP-3/RP-5 origin and proof bindings checked fresh |
| v4 | Fixed manual color corrections from an already approved motif template; parameters are checked on the original import, then the exact fixed cell chain and all independent proofs |
| v5 | Approved fixed color corrections from an independently confirmed original `stalled` direct import; the original source and the full fixpoint are checked fresh, and every corrected child stage needs a full certificate |

Owner binding, masks, all content gates (border rule included) and the real final approval stay mandatory; later versions do not loosen earlier ones. CLI and export formats are unchanged.

## Paired-line profile and difficulty 0.2 (Paarlinienprofil, #139 B/C)

The [paired-lines contract](../../docs/production/PAIRED_LINES.md) adds explicitly chosen `paired-lines-mono`/`paired-lines-color` v1 and `picross-proof-v3`. Exact relations between any two parallel lines are evaluated after the full line fixpoint; the separate verifier derives them itself. Default calls, `full-line-*`, old proof bytes and diagnosis A keep their contract.

```sh
python -m tools.puzzle_production solve --input tests/puzzle_production/fixtures/unique-stalled.json --profile paired-lines-mono --output-dir artifacts/paired-example
python -m tools.puzzle_production verify --input tests/puzzle_production/fixtures/unique-stalled.json --proof artifacts/paired-example/proof.json
python -m tools.puzzle_production assess --input tests/puzzle_production/fixtures/unique-stalled.json --proof artifacts/paired-example/proof.json --baseline artifacts/paired-example/baseline-proof.json --report artifacts/paired-assessment.json
```

- **`solve` with a paired profile:**
  - Also writes `baseline-proof.json` and `assessment.json`, checks both proofs independently, and reports the shared work as `certification_line_evaluations`/`certification_seconds`.
  - `--max-pair-work` (20,000,000) and `--max-pair-records` (250,000) bound the inner work and the simultaneously stored structure entries, in the independent verifier too.
  - Used work is never reset and incomplete projections are never applied; running out of resources is `aborted`, not a strong fixpoint.
- **`import-image`:** takes the same explicit `--profile` and pair budgets, and writes manifest v2 with `certification` plus baseline and assessment per variant. Repairs bind this configuration in [plan v2](../../examples/rp5/README.md).
- **Binding and admission:** the creative handoff binding and all phase gates are in [PW-B](../../docs/tools/PW_B_CONTRACT.md) and [Authoring step 3](../../docs/production/authoring/PUZZLE_AUTHORING_STEP_3.md). Old import/repair manifests and authoring 0.4.x do not legitimize paired proofs. Historical handoff v2 and export v4/v5 envelopes keep their meaning ([contract](../../docs/production/PAIRED_LINES.md#concrete-production-bindings-and-historical-wrappers)) and are no current integration input.
- **`assess`:**
  - Checks the given stored proofs fresh. Optional `--diagnosis A_DIR` adds the unchanged A file check, without claiming an exhaustive search as independently proven.
  - The report separates `multiple`, `reported_unique_without_complete_deduction`, `diagnosis_incomplete`, `line_logic_solved`, `paired_lines_solved` and complete deduction without a necessity proof.
  - Difficulty 0.2 reports R4/L5 only with a checked line baseline `stalled` and a complete paired proof of the same logic. Scope, time and editorial approval stay separate statements; this is no full R0–R3 analyzer.
- **Monochrome pixel templates:** their creative acceptance keeps the actual motif and parameter decisions and independent RP-3 evidence. Historical authorization v6 and export v3/v4 bindings are in the [original ZA-1 contract](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/ZA1_ADAPTER.md). Current catalog integration uses only the RI-ONE input, with no admission via old export numbers or `--manual-authorization`.


## HP-W2: background derivation

[`background_assets`](background_assets.py) provides the local API/CLI for the work, decision, order and finding forms of [PUZZLE_BACKGROUNDS §§3–4](../../docs/production/PUZZLE_BACKGROUNDS.md) ([package decision HP-W2](https://github.com/venomenon328/picross/issues/560#issuecomment-6748799473)).
- **Inputs:** stored selected PNG bytes or an actual explicit empty decision.
- **What it does not do:** it creates no candidates and makes no choice. Unclear rights and pending visual verdicts stay open even after technical success.
- **Not a registration:** this creative tool registers no background in the game. New production follows [PW-B](#pw-b-current-production), integration [RI-ONE](#ri-one-current-integration), and inventory changes the [editor](#editing-registered-puzzles).

Use `python` from the [image environment](#rp-3-image-environment) (**Pillow exactly 12.3.0**):

```text
python -m tools.puzzle_production.background_assets describe
python -m tools.puzzle_production.background_assets describe --profile-id picross-background-png2304x768-v1
python -m tools.puzzle_production.background_assets derive --request REQUEST.json --source-root SOURCES --output-root OUTPUTS
python -m tools.puzzle_production.background_assets verify --request REQUEST.json --source-root SOURCES --output-dir FINDING_DIR
```

**`describe`.** API: `describe()`, `derive(request, source_root, output_root)` and `verify(request, source_root, output_directory)`.
- It returns the full fixed profile, its canonical hash, the actual tool/codec state with hash, and the separate git origin `producer={commit,dirty}`.
- **`dirty` (v2):** describes the working tree, untracked files included, at call start before own writes. Later own lock/staging files change no image authority; sources, render state and targets are checked fresh. Provenance semantics: [Backgrounds §4.7](../../docs/production/PUZZLE_BACKGROUNDS.md#47-pw-perf-c-new-hp-w2-evidence-generation-v2).
- **Generation 1:** `describe --generation 1` describes the old nine-module identity.
- **Tool hash:** use the returned values for a new order; a deviating `expected_tool_sha256` is rejected before any write.

**Request v2 (`picross-background-derive-request-v2`):**
- **Bindings:** binds the `picross-background-work-v1` manifest, the `picross-background-decision-v1` decision and, for `selected`, the exact original by path, bytes and file hash. `profile` is the full profile from `describe`; `output` is a new relative directory name under the output root.
- **Roots:** both roots must already exist, be explicitly chosen, safe and separate; active game and catalog targets are excluded. All needed sources and evidence live under exactly one `source_root` with unchanged relative paths.
- **Out of scope:** no ZIP extraction, `StoredRef` package resolution or fetching of missing files.
- **Profiles:** new work uses tool `picross-background-2`; the git `producer` stays separate from the image core (`background_render.py`, `image_normalization.py`). All consumers check v1 and v2 generation-exactly. No resealing of old originals.

**`derive`:**
- **Input checks:** checks the full forms and the actually needed references fresh, and decodes only the chosen original.
- **Size and fit:** the explicitly chosen [HG31 profile](../../docs/production/PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles) sets output size and fit. New 3:1 single compositions use `picross-background-png2304x768-v1` (2304×768 RGBA8, exact full scaling); the old profile keeps its proportional contain fit. Shared bottom-center anchor, premultiplied Lanczos and unchanged originals; no individual crop, mask or position parameters.
- **Outputs:** the new output folder gets only `derivation.json` and, for `selected`, `background.png`.
- **Empty decisions:** a valid `none` produces only the finding; an early waiver of candidate production additionally needs the actual owner evidence. Missing, open, rejected or faulty inputs are never reported as an empty decision.
- **Reuse:** an exact repeat is taken as `reused` only after a fresh check and keeps bytes and mtimes. Foreign, empty or incomplete target folders are conflicts. `derive`, `reused` included, always needs the **full current** `expected_tool_sha256`.

**`verify`:**
- **What it checks:** reads the actual finding folder, inputs and result again, reproduces the output, and changes no sources or results.
- **Request source:** the full original request is in `derivation.json.request`; without the original request file, the CLI may use exactly that object from its own temp file. Transported result folders stay checkable while the required unchanged sources are reachable.
- **Generations:** both check complete original findings; in v2, `producer` stays outside the image identity.
- **v1 specifics:**
  - Original request, finding and tool hashes are checked strictly. Only `id`, the full `versions` and the exact module path/byte hash set must equal the current tool.
  - The original `commit`/`dirty` remain producer origin; a later pure content commit does not invalidate equal executable bytes.
  - Output and full finding are reproduced with the original tool object; loaded/stored modules and inputs must stay unchanged.
- **HP-W2-COMPAT-1** ([#645](https://github.com/venomenon328/picross/issues/645#issuecomment-6882921168)), only for `selected`:
  - Adds the closed set of qualified historical producer identities in `background_assets._SELECTED_PRODUCERS`. Its hash binds the full original tool object: commit, dirty, all module hashes and versions.
  - First entry: `23971ee3834218f28977a346e09f716de6eb18fd6fc3acb8cab25a5ad8cab691` from `94f0fb35ab4f6623a1ddde6d0ca3b03590be0e57` (dirty=false), qualified by matching the nine original modules with git and an actual byte-exact reproduction. More identities need their own qualification.
  - No module-name exception and no execution of historical sources. Current safe readers reproduce the PNG and the full original finding, diagnostics included, with the full current module/codec binding checked before and after; ID and the whole version map must match exactly.
  - `none`, unknown old tools, changed codecs or profiles, and deviating reproductions stay errors.
- **Who reaches it:** finalizer (old record first), export and offline `verify-export` reach the same central check. No extra persistent evidence; old findings and approvals are never rewritten.

**Results and exit codes:**
- **Output:** `derive` and `verify` return exactly `{status,derivation,output,error,remaining}`; refs in successful answers are relative to the finding folder. Stdout holds exactly one JSON object, diagnostics go to stderr.
- **Exit codes:** 0 with `derived|none|reused|verified` means technical success only; 2 invalid inputs or conflicts; 4 abort; 5 technical error.
- **Errors:** `error` names the concrete cause and `remaining` an actually remaining own path, or null.
- **Full contract:** resources, error codes, lock and publication are in Backgrounds §4.4.

**HG31 profile choice.** New single compositions are exactly 3:1: bind the full profile and hash from `describe --profile-id picross-background-png2304x768-v1` in request v2 and the decision; `verify` checks the same binding. The old profile stays unchanged. The finished import recognizes 2304×768 or 2304×576 from validated PNG bytes and takes them over unchanged. A v1 capability allows only the old profile. No candidate integration before a checked main merge, and no new WIP migration.

### HP-I2: background import in game builds

Runtime contract: [Backgrounds §13](../../docs/production/PUZZLE_BACKGROUNDS.md#13-hp-i2-runtime-display-and-visit) (reader v6, paper-bound presentation A, bounded on-demand loading in the regular book; [package decision](https://github.com/venomenon328/picross/issues/561#issuecomment-6770077470)).
- **Capability:** `game/data/background-capability.json` may only be true with this working, technically accepted path. The one-time independent renderer/design acceptance is at the concrete product head, not a personal book acceptance per produced file. The historical activation check from #560 is no new default or operations order.
- **Generations:** 0.6/0.7 package forms keep only their named read generation.

The regular builders run the shared import preparation automatically in their own temporary Godot copies:

```sh
python tools/build_main_player.py --cache-dir ENGINE_CACHE --output-dir WINDOWS_OUTPUT
python tools/build_web_player.py --cache-dir ENGINE_CACHE --output-dir WEB_OUTPUT
```

- **Scope:** native check/export paths use the same helper in their isolated game copy. There is no public import CLI and no editor import in the writing content checkout.
- **Active sources:** no `.png.import` files in the active `game/art/backgrounds/` namespace, and its source/writer/journal guards never open for technical by-products. Active files stay the bound PNGs and notices; `none` has no null texture. Selected source files stay byte-identical and bound to the compact source/runtime ref.

| Internal helper (`tools/background_import.py`) | Effect and limit |
| --- | --- |
| `source_inventory(root)` | Checks the actual compact content authority, runtime projection, selected PNG2304/notice bytes and the closed active namespace. No solver or production replay. |
| `prepare_import(project, inventory=None)` | Checks the isolated copy and its exact binding, and writes only its own import sidecars before Godot. Without an inventory, only technical copies without `selected` are allowed. |
| `verify_import(project, inventory)` | After Godot, checks the actual sidecars, profile values, import remap and `.ctex` headers, and separate import bytes/hashes. Decoded pixels and full mipmaps need the separate actual PCK probe. |
| `restore_sources(root, project, inventory=None)` | Before a regular export, restores the actual active background resources matching the real catalog, and removes synthetic files and own import leftovers from the isolated copy. |

- **Import settings:** the bound HG31 profile sets size and pixel mode. The import uses lossless compression (`compress/mode=0`), generated mipmaps (`mipmaps/generate=true`), no alpha border fix or premultiplication, no size limit and no 3D detection; the renderer uses matching mipmap filtering.
- **Web:** native and web use the same source and profile, and the non-threaded web configuration stays. The web export contains `web/background_loader.js` for the bound worker path (§13.3), with no new hosting/COOP/COEP duty.
- **What the evidence says:**
  - Source PNG hash and engine import hash are different bindings. The PCK must contain the actually imported selected texture with mipmaps and the needed notice; no extra raw PNG copy is assumed.
  - No candidate set, original production ZIP, approval document or check program goes into the player export. Small fixed synthetic regressions add no real production corpus.
  - A real Windows/web export and PCK audit prove delivery, not a Windows start or browser run. HP-I2-T01/T02 bound the one-time native interaction to their head; the independent HP-I2-A01 acceptance stays open until actually declared.
- **Capability changes:** before changing the capability, check the target state and open journals. Changed capability bytes make bound plans stale and allow no old recovery on incompatible data; flag changes are no workaround, and historical export `false` fields stay. Existing puzzles are not migrated; legacy-only stays runtime v5.

### Reveal catalog profiles

After the original choice, integration planning creates both profiles per [reveal technique](../../docs/production/REVEAL_TRANSPARENCY.md). The private environment needs Pillow 12.3.0 and resvg_py 0.5.0. An identical registered input keeps image bytes and file times. The tool binding contains resvg_py and the embedded resvg version; the reached state binds the current reveal source and both PNGs, and resume rechecks the full delivery. Older sealed jobs need their matching tool state. Changes to the chosen original belong in the editor.

## Difficulty

Current production method: **`picross-difficulty-orientation-v3`**, the sole calculation method (active method file `content/difficulty-method.json`; a missing or invalid file is an error). Contracts: [orientation v3](../../docs/difficulty/DIFFICULTY_PREVIEW.md), [SD2 integration](../../docs/difficulty/SD2_INTEGRATION.md), [SD catalog](../../docs/difficulty/SD_CATALOG.md). Nothing here runs automatically on export, registry check, build or game start, and real analysis never runs in CI. Choose all work and output paths explicitly, outside `game/` and `content/difficulty/`; new outputs must not exist yet.

### Orientation v3 analysis

The [orientation-v3 contract](../../docs/difficulty/DIFFICULTY_PREVIEW.md) defines the deterministic D/S/W model. The standalone CLI analyzes one explicit logic v1/v2 or schema-2 runtime definition into a new external work directory; it writes no catalogue data:

```sh
python -m tools.puzzle_production.difficulty_preview_cli analyze --input INPUT.json --input-kind runtime --output-dir WORK/preview
python -m tools.puzzle_production.difficulty_preview_cli check --input INPUT.json --bundle WORK/preview
```

`python -m tools.puzzle_production analyze-difficulty` and `check-analysis` are aliases of these two commands. Without `--input-kind runtime`, the input is clue-only logic. The four-file bundle preserves input bytes, normalized logic, complete trace and independently checked report. The report includes exact scores, D/S/W components, per-wave measurements, boundary markers and separate D/S/W sensitivity scenarios. CLI output is a compact summary; no player-time estimate is produced.

Both commands accept `--seconds 120 --max-lines 100000 --max-rule-work 20000000 --max-waves 80000 --max-pair-work 20000000 --max-pair-records 250000`. `analyze` has all six corresponding `--verify-*` flags independently. The unchanged SD2 budget caps apply. Exit 0 confirms a checked `solved`, `stalled` or `contradiction` result; only solved is rated. Exit 2 means invalid input, 3 invalid analysis, 4 resource/cancellation abort and 5 technical error. A verified aborted prefix stays unrated; an interrupted verifier writes no completed report. Source and method drift or an existing output directory are errors.

### SD2-C: catalog analysis and adoption

**A single puzzle (new production):**
- **Steps:** after the final deduction check and before the editorial final approval:
  1. `candidate` (uses the validated ZA-1 color mapping; its provisional reveal is no approval)
  2. `analyze` (or `import` for an existing work directory)
  3. `rebind` to the final definition

  The checked rating is bound in the final RI-ONE input. The standalone intake reads this input; the bound PW hand-off additionally uses the current job worktree. Raster changes use the editor.
- **Production mode:** pass it explicitly from the checked design; schema 2 alone cannot tell mono from single-color color. The wrapper checks the mode against the foreground colors actually used ([ZA-1](../../docs/production/ZA1_ADAPTER.md#input-and-limits)) and binds it to the analyzed definition bytes in `catalog-context.json`.

```sh
python -m tools.puzzle_production.catalog_analysis candidate --design DESIGN.json --matrix MATRIX_ARRAY.json --logic LOGIC.json --puzzle-id PZ_ID --runtime-revision 1 --output WORK/provisional.json
python -m tools.puzzle_production.catalog_analysis analyze --input WORK/provisional.json --production-mode mono|color --work-dir WORK/full-bundle --output WORK/checked.json
python -m tools.puzzle_production.catalog_analysis import --input RUNTIME_OR_PROVISIONAL.json --bundle WORK/full-bundle --output CHECKED.json
python -m tools.puzzle_production.catalog_analysis rebind --input FINAL_DEFINITION.json --production-mode mono|color --rating WORK/checked.json --output WORK/final-checked.json
```

- **Work directory:** contains exactly `catalog-context.json` (`picross-difficulty-context-v3`) and the unchanged four-file orientation bundle in `analysis/`. Active rating sources hold no full traces; the work directory stays the full external analysis evidence.
- **Checked result:** `picross-checked-difficulty-v4` ([fields](../../docs/difficulty/SD2_INTEGRATION.md#checked-arbeitsinput-und-registrierte-bewertung)). Only a completely verified `solved` analysis produces one; `stalled`/`contradiction` exit 2 as unrated, a budget abort exits 4. Older checked versions and old envelopes are rejected as old work inputs.
- **Method:** `--method` accepts only `picross-difficulty-orientation-v3` (the default). Verified paired waves are part of the Orientation trajectory and set `r4_required` without forcing L5; there are no separate R4 proof options.
- **Rebind:**
  - Needs identical ID, production mode, canonical logic and target matrix, and keeps the original `rating.source`.
  - A metadata rebind keeps the original analysis evidence when logic, matrix and mode stay the same. Original authoring ratings and approvals are never replaced.
- **Budgets:** for `analyze`, `preview` and `import`: `--seconds` 120, `--max-lines` 100000, `--max-rule-work` 20000000, `--max-waves` 80000, `--max-pair-work` 20000000, `--max-pair-records` 250000. Analysis and preview have the same `--verify-*` limits separately. Set them in advance; budgets change no method limit.
- **Exit codes:** a valid report, `unrated` included, exits 0 for `preview`; invalid data 2; a budget abort not finished as a report 4. The status/reason in the report is authoritative, not the process status alone.

**Existing puzzles: preview and adoption.** Selection and adoption are separate. Run these on an explicitly chosen checkout; a run on the real inventory needs its own order.

```sh
python -m tools.puzzle_production.catalog_analysis preview --checkout CHECKOUT --id PZ_ID --id OTHER_ID --source-commit FULL_SHA --run-id RUN --work-dir WORK/preview
python -m tools.puzzle_production.catalog_analysis preview-checked --checkout CHECKOUT --id PZ_ID --checked PZ_ID CHECKED.json --work-dir WORK/preview --run-id RUN --source-commit FULL_SHA
python -m tools.puzzle_production.catalog_analysis plan-adoption --checkout CHECKOUT --work-dir WORK/preview
python -m tools.puzzle_production.catalog_analysis adopt --checkout CHECKOUT --work-dir WORK/preview
```

- **Preview:**
  - `--id` may repeat, and `--all` explicitly selects everything for an ordered full run. `preview-checked` consumes already checked results via repeated `--checked`.
  - Missing or incomplete cases stay visible with their old value, status/reason and binding; no ID is dropped. JSON and Markdown name old and new method, level, the compact V3 assessment, open cases and observed old/new distributions.
  - `source-commit` is named provenance; file and output hashes secure the adoption without git or package replay in the analyzer.
- **Adoption:**
  - Only `adopt` writes the active ratings in the field `difficulty` of the affected records `content/puzzles/<id>.json`, the runtime projection and both permanent reports (`content/difficulty/reports/<run-id>/report.json` and `report.md`, `picross-puzzle-difficulty-report-v1`).
  - For a full selection, every ID must have a fully verified rating before adoption. Production evidence, definitions, raster revisions, categories and saves stay.
  - `plan-adoption` and `adopt` check the expected adoption state including the report bindings before a no-op, and stop without mutation on deviating sources. An identical adoption is a byte/mtime no-op.
- **Recovery:**
  - The shared lock protects registration, editor, sync and adoption.
  - After an interruption: `python -m tools.puzzle_production.target_adapter recover-registration --checkout CHECKOUT`. Recovery checks all bound bytes before mutating and restores the valid projection from the start of the interrupted transaction.
  - On foreign changes, files, lock and journal stay until the conflict is resolved. Journal forms: [SD catalog](../../docs/difficulty/SD_CATALOG.md#aktuelle-katalogjournale); earlier journal generations are no recovery inputs.

**Method activation** binds the V2 default and activates V3. Its plan changes only the default record. An exact repeat on the same bound catalog is a no-op.

```sh
python -m tools.puzzle_production.catalog_method plan --checkout CHECKOUT --target-method-hash b44bbd70f4de89691f8dbd9857a479a87620915073b05f56a77686a017c14ef1 --output ACTIVATION.json
python -m tools.puzzle_production.catalog_method adopt --checkout CHECKOUT --plan ACTIVATION.json
```

The plan binds the full sources, the expected previous revision and the target definition hash. `adopt` changes only `content/difficulty-method.json` through the shared journal. After an interruption, run `content_registry recover` first; foreign bytes stay with an open journal. Exit codes: 0 success, 2 contract error, 4 abort.

### SD2-A: shared deductions

[SD2-A](../../docs/difficulty/SD2_ANALYZER.md) is the analyzer and independent checker (E0–E3) whose deductions orientation v3 reuses. Its standalone CLI writes raw profiles only, never a rating:

```sh
python -m tools.puzzle_production.sd2_cli analyze --input tests/puzzle_production/fixtures/sd-runtime.json --input-kind runtime --output-dir artifacts/sd2-example
python -m tools.puzzle_production.sd2_cli check --input tests/puzzle_production/fixtures/sd-runtime.json --bundle artifacts/sd2-example
```

- **Bundle:** `input.json`, `logic.json`, `trace.json`, `report.json` and, optionally, the two explicit `--r4-proof`/`--r4-baseline` files. The checker only reads, checks the whole trace and rebuilds all profiles; no registry is read. `method`, `level`, `confidence` and `estimated_minutes` stay null.
- **Exit codes:** 0 checked status, 2 invalid input, 3 invalid analysis, 4 abort, 5 technical error.

### Retired: SD-A/SD-B 0.3 and SD2-B 0.4 rating

The 0.3 and 0.4 calculators, freezes, calibration/reference files, `sd2_rating_cli`, the `--method picross-difficulty-0.3` path and their tests were removed in [#1138](https://github.com/venomenon328/picross/issues/1138). Their contracts ([0.3](../../docs/difficulty/SD_CALIBRATION.md), [0.4](../../docs/difficulty/SD2_CALIBRATION.md)) remain as history for the meaning of stored values.

## Solver core (deduction)

Python **3.11+**, standard library only, no network or model calls, no P1 dependency. On Windows use a real Python interpreter, not a Store alias. Domain contract: [Puzzle production](../../docs/production/PUZZLE_PRODUCTION.md).

```sh
python3 -m tools.puzzle_production solve --input tests/puzzle_production/fixtures/deductive.json --output-dir artifacts/rp1-example
python3 -m tools.puzzle_production verify --input tests/puzzle_production/fixtures/deductive.json --proof artifacts/rp1-example/proof.json
python3 -m tools.puzzle_production solve --input tests/puzzle_production/fixtures/color-four.json --output-dir artifacts/rp2-four
python3 -m tools.puzzle_production diagnose --input tests/puzzle_production/fixtures/unique-stalled.json --output-dir artifacts/uniqueness-1
python3 -m tools.puzzle_production check-diagnosis --input tests/puzzle_production/fixtures/unique-stalled.json --bundle artifacts/uniqueness-1
python3 -m unittest discover -s tests/puzzle_production -p 'test_*.py' -v
python3 -m tools.puzzle_production.benchmark --output-dir artifacts/puzzle-production
```

- **Commands:**
  - The output must be a new path without `proof.json`/`result.json`; repeats use a new path so an old certificate never appears as a new result.
  - `solve` serializes the still unchecked proof and checks the stored file with the independent verifier. `verify` checks a proof in a fresh process; `--report FILE` also stores the check result. Every CLI prints one JSON result on stdout.
- **Flags:** `proof_verified` means the checked trace and the claimed status; `certified` is true only for `solved`. A correctly checked abort trace stays `aborted`, with no certificate.
- **API:** `validate_logic`, then `solve`, then a separate `verify`; `solve(Puzzle, Budget, order)` alone returns an **unchecked** proof.

| Status / exit | Meaning |
| --- | --- |
| `solved` / 0 | Complete valid raster and independently checked proof; `certified=true` |
| `stalled` / 0 | Incomplete, independently confirmed fixpoint; no uniqueness verdict |
| `contradiction` / 0 | Independently confirmed impossible line after the proven restrictions (also for well-formed overfull lines) |
| `invalid_input` / 2 | Invalid or unsupported logic format or parameter; also argparse errors |
| `invalid_proof` / 3 | Manipulated, mismatching or malformed proof |
| `aborted` / 4 | Time/work limit, cancel signal or `MemoryError`; no certificate |
| `technical_error` / 5 | File or internal runtime error; no logical verdict |

SIGKILL and hard OS aborts cannot guarantee a JSON result; the benchmark counts them as unsuccessful. Use results only from successfully finished calls.

### Data contract (Datenvertrag)

- **General:**
  - All objects are UTF-8 JSON. Rejected: unknown keys, duplicate keys, NaN/Infinity, numeric overflow to non-finite values, boolean dimensions and hidden start assumptions.
  - Dimensions are 1..100 (rectangles and 1D included).
  - Clue lists are ordered; empty lines use `[]`. Each block has a positive length 1..100, at most 100 clues per line, and `color="ink"` in the old mono format. Formally overfull lists stay well-formed but logically contradictory inputs.
- **`picross-logic-v1` (mono).** Minimal example:

```json
{"format":"picross-logic-v1","width":1,"height":1,"colors":["ink"],"empty":"empty",
 "rules":{"id":"mono-gap-v1","same_color_gap":1},"initial_domain":["empty","ink"],
 "row_clues":[[{"length":1,"color":"ink"}]],"column_clues":[[{"length":1,"color":"ink"}]]}
```

- **`initial_domain`:** a broadcast domain for **every** cell, not a pre-filled matrix. Empty value and stable foreground ID stay separate. Domains are serialized as ordered arrays (`["empty","ink"]`, `["empty"]`, `["ink"]`). Internally RP-1 uses bitsets 1/2/3 and RP-2 extends them by colors, without channel splitting. No motifs, images, solution matrix, presets or asset metadata belong in the logic input.
- **Hashing:**
  - Canonical bytes are `json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')`, **without** BOM or final newline, as 64 lower-case hex SHA-256. Stored files add a final LF, and file hashes such as `proof_sha256` cover the actually stored bytes.
  - The logic hash covers the fully validated logic object normalized by `Puzzle.to_wire()`, rules and start domain included. Timings, evaluation order and OS data are no logic identity.
- **Profiles:**
  - `{"id":"full-line-mono","version":1,"start":"unknown","deduction":"all-line-supported-values","search":false}`, SHA-256 `e49e4cd74c4c4c02e08170ce670a40f48b82490a6bea52c3c764143d7a0af4b0`.
  - Color: `{"id":"full-line-color",...}` with the same other fields, SHA-256 `f63ee6c88e6baa9f6a22f386ae532482d7ffb7b9a2237867f0d7cd9960ab608f`.
  - No selectable weaker or other certification profile.
- **`picross-logic-v2` (color):**
  - The same nine top-level fields as v1, with **1..8 foreground colors plus empty**. Color IDs are unique, 1..32 ASCII characters matching `[a-z][a-z0-9_-]{0,31}`; `empty` is reserved. No RGB or image fields.
  - `initial_domain` must be exactly `["empty", *colors]` in input order. After validation, the palette is sorted lexicographically; clues keep their order and bind their semantic ID. Another order of the same palette gives the same logic hash; other IDs, rules or clues do not.
  - Rules are exactly `{"id":"color-gap-v1","same_color_gap":1,"different_color_gap":0}`: equal neighbor colors need empty between them, different colors may touch. Internally, empty is bit 0 and color *i* of the normalized palette is bit *i+1*. Partial start domains stay forbidden.
- **Compatibility:** the original mono formats, `mono-gap-v1` and `full-line-mono` v1 keep their meaning and hash bytes. An unchanged [reference proof](../../tests/puzzle_production/fixtures/rp1-proof.json) made before RP-2 (`main@b18a234`) is actually re-read.
- **Proofs:**
  - `picross-proof-v1` has exactly `format`, `logic_hash`, `profile`, `profile_hash`, `steps`, `status`, `final_domains`, `contradiction`, `reason`. `picross-proof-v2` has the same fields and step rules with colored domains.
  - Logic v2 requires proof v2 and the color profile; v1 requires proof v1 and the mono profile. No silent profile switch.
  - A step has `axis` (`row`/`column`), a 0-based `index` and `changes`. A change has a 0-based `offset` and `before`/`after` domains and covers all independently forced restrictions of that line in the rebuilt state, in ascending order. Lines without progress create no step, and the verifier allows different valid line orders. A single excluded color counts as progress and re-runs the crossing line.
  - `final_domains` is the full domain matrix after replay, not a target image. `contradiction` is a line reference or `null`. `reason` is `time_limit`, `work_limit` or `cancelled` only on abort, otherwise `null`. A CLI `MemoryError` gives an abort report, not a claimed proof.
- **`picross-result-v1`:** status, `certified`, `proof_verified`, the logic/profile binding (actual profile included), step and line counts and separate times; errors carry `error`/`message`. Extra technical fields are no proof preconditions, and a successful process run is distinct from full certification.

### Line methods and resources (Ressourcen)

- **Solver:**
  - Forward/backward reachability of a cell automaton over gap and block-progress states, cost O(n·(sum of block lengths + block count + 1)). Overfull lines are detected first.
  - The queue re-runs affected crossing lines; domain exclusions only, no probing or backtracking.
  - `--order rows-first|columns-first|reverse` sets the deterministic order.
- **Verifier:**
  - A separately implemented DAG with nodes (complete block count, used cells) and edges for whole block intervals with the mandatory separator for equal neighbor colors, or one empty cell. Different colors need no separator.
  - Interval compatibility uses its own prefix sums per color. Cost at most O(n²·(block count + 1)), memory O(n·(block count + 1)), no full assignment lists. It imports no solver routine; shared are data types, schema, domains, budget and hashes.
  - Complete final rasters are also checked by direct length/color run extraction, fixpoints line by line, and contradictions by the named impossible line.
- **CLI limits:**
  - **2 MiB** logic file (200 lines × 100 clues with maximal IDs fit) and **8 MiB mono / 64 MiB color** proof file.
  - At most width·height·foreground-colors proof steps: every step removes at least one value, and every cell keeps at least one of its K+1 values. Mono: width·height; eight colors on 100×100: 80000. The conservative canonical proof size stays under 64 MiB; the limit test computes this.
  - `--seconds` (120) and `--max-lines` (100000, at most 1000000) apply cooperatively to all solver and verifier work; `--max-lines 0` demonstrates a controlled abort. No OS RSS limit.
- **Benchmark budgets (RP1/RP2-A05):**
  - Per reference case: 120 s including solve, serialization, fresh check and process start, and 512 MiB measured peak RSS on Linux per isolated process (`getrusage(RUSAGE_SELF).ru_maxrss`).
  - Each worker also sets `RLIMIT_AS=1024 MiB` (a virtual memory limit, **not** an RSS measurement). Missing RSS measurement (Windows) gives `accepted=false`.
  - References: 40×40/100×100 nested bars; 100×100 with twenty 1-blocks per line (`C(81,20)` assignments per line, stays a checked fixpoint); color `color-woven-40`/`-100` and `color-sparse-100` (`C(100,20)` per line). They claim no motif or pilot quality.
- **Benchmark output:** `picross-benchmark-v2` binds head, base, actual checkout, profile/profile hash and inputs per case; mono and color references are not equated. `RP1_SOURCE_HEAD`/`RP1_BASE_COMMIT` stay the runner's technical environment names.
- **CI:** Package CI selects `production.solver/images/adapter/catalog` via the package plan; the [selection contract](../../docs/ci/CI_A_SELECTION.md) and `tools/production_contract.py` bind tests and integrations. The domain tests live outside the `tools` discovery. [puzzle-production.yml](../../.github/workflows/puzzle-production.yml) is a manual/reusable diagnostic workflow without PR/push triggers. Concrete puzzles are checked during their production and integration, never as a growing CI corpus or puzzle-specific unit tests.

### Uniqueness diagnosis (#139/A)

API: `diagnosis.diagnose(Puzzle, DiagnosisBudget)` returns independently checked witness objects in memory; `diagnosis.diagnose_file(input_path, output_dir, DiagnosisBudget)` writes the file-bound bundle. `diagnosis_verifier.verify_witness` checks full matrices by its own run extraction without a solver import. No target raster is accepted; the input is strict logic v1/v2.

| Diagnosis / exit | Precondition |
| --- | --- |
| `unique` / 0 | Exactly one independently checked solution; search space exhausted |
| `multiple` / 0 | Two different independently checked solutions; further search ends |
| `no_solution` / 0 | Search space exhausted, no solution |
| `unknown` / 4 | Incomplete investigation, also after exactly one found solution |
| `invalid_input` / 2 | Invalid logic, budget or existing output target (also argparse errors) |
| `invalid_diagnosis` / 3 | Checker: damaged, mismatching or invalid evidence |
| `technical_error` / 5 | File or internal error; no negative logical verdict |

- **JSON output:** every result sets `certified=false`; errors use `picross-uniqueness-error-v1` (`status`, `error`, `message`).
- **Method (`domain-dfs-line-support` v1):**
  - Starts with the full domain per cell. The cell automaton removes only values without support in a valid line assignment, so every real solution of the branch survives.
  - After full line propagation it picks the first cell with the smallest multi-valued domain (ties: row, column), with values ascending (empty, then sorted palette). The branches are disjoint and cover the parent space; depth is at most width·height.
  - Iterative DFS with a reversible change path. Final matrices are checked directly against all clues. Exhaustion proves uniqueness or unsolvability; two different checked matrices prove ambiguity. Worst case is exponential, and success within budget is no promise.
- **Budgets:**
  - `--seconds` 120, `--max-lines` 100000 and `--max-nodes` 100000; counter limits 0..1000000. A node is the root or an entered child before propagation.
  - Witness checks use the same line budget, and branches get no new budgets. The CLI deadline starts before input reading and includes writing, re-reading and the necessary witness check.
  - `node_limit`, `work_limit`, `time_limit`, `cancelled` and `memory_limit` give `unknown`. A witness aborted during its check does not count as a solution.
- **Files:**
  - The output target must be new; an existing empty folder is rejected too. It holds `input.json` (exact copy), zero to two `solution-1.json`/`solution-2.json` and `diagnosis.json`.
  - Limits: logic 2 MiB, witnesses 512 KiB, reports 64 KiB.
  - Errors may leave an input copy but never a successful report.
- **Formats:**
  - `picross-solution-witness-v1`: exactly `format`, normalized `logic_hash` and `matrix` (empty/palette IDs).
  - `picross-uniqueness-v1`: exactly `format`, `tool` (`picross-uniqueness` v1), `method` (ID/version, `branch_order`/`value_order`, `search=true`), `logic_hash`, `status`, `search_complete`, `reason`, `certified`, `budgets`, `statistics` (`nodes`, `line_evaluations`, `witness_line_evaluations`, `elapsed_seconds`), and `input` plus `witnesses` as `file`/`sha256`/`bytes` (in the memory API, `witnesses` holds objects and `input` is absent).
  - `search_complete=true` only for `unique`/`no_solution` with `exhausted`; `multiple` ends with `two_solutions`.
- **`check-diagnosis`:**
  - Checks report consistency, exact input bytes, referenced file bindings, and full, valid and distinct witnesses; fixed file names, symlinks rejected. It reports `picross-uniqueness-check-v1` with `file_bindings_verified`, `witnesses_verified`, `reported_status`, `logic_hash`, `search_replayed=false` and `certified=false`.
  - `confirmed_status` is `multiple` only with two witnesses, otherwise `null`: no independent confirmation of an exhaustive search. Hash bindings are no signatures, and the checker has its own budget.
- **Scope:** a uniqueness verdict replaces no production manifest, deduction proof or editorial approval. A verified line fixpoint stays `stalled` even if the search says `unique`.


## P-B1 palette diagnosis and P-B2 gates

The creative raster check computes the current palette fresh: RP-3 before the solver, RP-5 before a rating, fixed manual paths before the final proof. Negative drafts stay visible as diagnosis and do not become approvable; a draft without a matrix has only a provisional palette. Exact palette gate, review, exception and binding forms per generation: [PW-B · palette exception](../../docs/tools/PW_B_CONTRACT.md#palette-exception); criteria and editorial meaning: [Quality](../../docs/production/PUZZLE_QUALITY.md). A positive technical distance never replaces image review; a documented exception never replaces an independent final proof. The current integration checks the final palette per [ZA-1](../../docs/production/ZA1_ADAPTER.md). F05 stays metrically negative with a historically documented visual reference acceptance, without a production exception.

P-B1 is a voluntary diagnosis, not a certificate. Rule `picross-palette-separation-1`, norm source `docs/PUZZLE_QUALITY.md`, contract 1.0, document revision 4, source commit `45b8fe697364bf73f4277c8b76f92d5c00400919`, §8.4. This fixed norm binding names the computation, not the tool head.

```sh
python -m tools.puzzle_production check-palette --candidate BUNDLE/area-candidate.json
python -m tools.puzzle_production check-palette --candidate BUNDLE/area-candidate.json --report NEW_EXTERNAL_FILE.json
python -m tools.puzzle_production check-palette --candidate BUNDLE/area-candidate.json --verify STORED_REPORT.json
```

- **Options:** `--report` and `--verify` are mutually exclusive. `--seconds` is the cumulative cooperative budget (default 120, finite, non-negative; 0 aborts).
- **Pure core:** `palette_quality.assess(matrix, palette, identity, budget=None)` needs only the stdlib.
  - `identity` is exactly `id` (1..128 characters, no control characters), `revision` (1..1000000), `source_id` (ASCII ID grammar) and `normalized_sha256` (64 lower-case hex characters).
  - The matrix is 1..100 per axis, rectangular, with cells `empty` or a declared foreground ID. The palette has 1..8 unique IDs with `#rrggbb`; equal RGB under different IDs gives S=0 in the pure core (the RP-3 design reader rejects duplicate RGB separately).
  - Zero used colors is invalid; unused entries are only reported.
- **CLI reader:** validates the closed candidate format, design, variant, producer versions, source hash, matrix and the freshly derived logic hash, and rebuilds the candidate ID; it trusts no success flag. It rebuilds neither original image nor proof: source ID, origin/rights and normalization hash are bound statements, not verified derivation or rights approval.

**Format `picross-palette-assessment-v1`.** All fields are mandatory; extra fields are invalid.

| Field | Content |
| --- | --- |
| `format`, `rule_id`, `norm` | Format ID, the rule ID above; `norm` exactly `file,contract,document_revision,commit` of the norm binding above |
| `candidate` | Exact `identity` as above |
| `matrix` | Exactly `width,height,order,sha256`; `order=row-major`, hash over the canonical object `{width,height,order,cells}` with the full matrix as `cells` (row lists) |
| `palette_sha256` | Hash of the full ID-sorted list `{id,rgb}` (RGB lower case); unused entries stay bound |
| `source_fingerprint` | Hash over `{rule_id,norm,candidate,matrix,palette_sha256}` of this report |
| `used` | ID-sorted list, each exactly `id,rgb,cells,q`; q is three quantized integers per §8.4 |
| `unused_ids`, `empty_cells`, `pair_count` | Sorted unused IDs, separate empty count, full count of unordered pairs (at most 28) |
| `pairs` | All pairs lexicographically by IDs; each exactly `ids,rgb,q,S,D,status,rule_id`. S is an exact integer, D a decimal string with six digits (half-even, display only). Status `negative` if S<10000000000, else `borderline` if S<22500000000, else `positive` |
| `worst_pair` | Full pair object with the smallest S (ties by IDs); null for one color |
| `negative_pairs`, `warning_pairs` | Full lists of pair objects with status `negative` or `borderline`. Fix: clearer palette, fewer colors or a new motif-true variant; respect existing approvals |
| `status`, `complete` | `negative` if any pair is negative, else `positive`; `complete=true` only after full evaluation. One color: positive, 0 pairs |

- **Hashing:** hashes use the canonical JSON UTF-8 bytes/SHA-256 (no LF); files are canonical JSON plus LF. The report is no certificate, `content_ready`, visual verdict or exception record; a technical `positive` does not replace Q-R04/Q-H01/Q-H02.
- **Verification:** `verify_assessment(report, matrix, palette, identity, budget=None)` rebuilds bindings, usage, q, all pairs and the overall status independently of stored claims; missing, extra or wrong fields are errors. Another matrix, ID, RGB, usage, origin, revision or norm binding is stale. This is an integrity check, not a signature.
- **Output:**
  - Stdout holds one compact JSON: the full report on success or successful `--verify` (exit 0 also for `negative`).
  - Errors give only `picross-palette-error-v1` with `status,message`: `invalid_input`/2 (also stale or manipulated reports, unsafe targets), `aborted`/4 (budget, signal, memory), `error`/5. Errors and aborts never produce a report or a positive partial result.
- **Report target:**
  - Needs an existing regular parent folder and a new simple `.json` file name. No overwrite (not even in a race), no links or reparse points.
  - Not allowed inside a git checkout, the candidate folder, or a package folder recognized by `handoff.json`, `inventory.json`, `manifest.json` or `package.zip`.
  - Report paths from foreign JSON are never opened. The CLI rechecks the report before output, and the optional file is created exclusively and read back fresh.

## Read generations 0.6 and 0.7: PB-A and PB-H builders

These builders keep only their named read/build generations for 0.6/0.7 work and set no new production default; new production uses [PW-B](#pw-b-current-production). The 0.7 reference rulebook text is a test fixture (`tests/puzzle_production/fixtures/legacy/rulebook-0.7.0-preview.txt`) and stays usable with its actual file hash; stored older snapshots keep their original bytes and source commits.

```sh
python -m tools.puzzle_production.authoring_builder build --request REQUEST.json --source-root SOURCES --output-root WORK [--publish-to CHECKOUT] [--history-repo LOCAL_CHECKOUT]
```

API: `authoring_builder.build(request, source_root, output_root, publish_to=None, history_repo=None)` (`history_repo` keyword only). The builder creates no image, solver, rating or approval decisions, raises no phase, sets no gate to `pass`, and does no git writes, `editorially_approved` transition or runtime/index git action.

**PB-A (0.6.0, `picross-authoring-build-request-v1`, [decision #489/PB-A](https://github.com/venomenon328/picross/issues/489#issuecomment-6745424504)):**
- **Request:** exactly `format,handoff,document_revision,files,target,category_id,reveal_options,external`.
  - `handoff` is the **unsealed** authoring v2 record with `inventory=null`, ID, new revision, the actual read `repo_commit`, rulebook 0.6.0 with its snapshot file hash, and the phase. `document_revision` is a positive integer matching the snapshot; the source commit is provenance, not a claimed backup commit.
  - `target` is `local` or `repository` (only with `--publish-to`), and the category may stay null.
  - `files` holds only explicit `{path,source,sha256,bytes}` objects; there is no folder search.
  - Unknown request fields and declared technical formats are errors; editorial additions stay under `editorial` in the handoff.
- **Reveal options:** `reveal_options` lists the images still offered with exactly `ID,Beschreibung,Datei,SHA-256` (authoring §7), each with an origin. After the choice the list is empty and `handoff.reveal` binds the file and decision. Discarded variants are referenced in `editorial` (commit/path/hash/decision), not copied.
- **External files:** `external` maps explicit outer files to `{source,sha256,bytes}`, allowed for `approval.json`, `manual-authorization.json`, `owner-override.json` and `palette-exception.json`. These bytes are kept separately, and existing authorizations must match the actually produced original bindings.
- **Phases:**
  - `brief_ready` needs brief and rulebook; `reveal_review` adds all offered reveal originals with origin; `motif_review` an approved reveal plus motif file and origin; `raster_review` a motif approval plus existing candidate/bundle bindings.
  - `content_ready` needs the full ZA-1 input (image approvals, parameters, RP-3/RP-5, proofs, origin, reports, difficulty and, where needed, palette review). Only there is the **written ZIP** inspected fresh with ZA-1, and only the missing separate final approval may remain as a content blocker. Missing decisions stay open.
- **Inventory and integrity:**
  - Inventory v1 excludes itself and the handoff. All sources, all manifest-bound files included, are checked before and after reading against size, SHA-256 and file identity.
  - File hashes stay separate from canonical logic/contract hashes. Safe paths, Windows aliases, the link/reparse ban, the ZA-1 file/ZIP/count limits and 300 seconds apply. Already sealed inputs are rejected.
- **Determinism and publication:**
  - Stable JSON bytes, member order and ZIP metadata: the same request gives the same bytes.
  - A temp revision is built first; a fresh safe extraction checks CRC, the exact file set, hashes and the byte-identical outer handoff copy.
  - Outputs: `package.zip,handoff.json,record.json` plus explicit outer evidence. The record binds phase, check, open approvals, package/inventory, blockers and next step. Sheet v2 is derived from it only, on stdout. Unsaved local work carries a backup blocker and `Quellbranch / Commit=null`.
  - Targets: local `OUTPUT_ROOT/ID/REVISION`, repository only `CHECKOUT/content/authoring/ID/REVISION` (same filesystem). A cooperative OS file lock guards index and tree. Complete revisions are published without replacement.
  - An identical repeat checks all bytes and keeps mtimes; another request or other bytes under the same revision are conflicts. Later outer record maintenance is never replaced.
- **Index:**
  - Index v1 is read first, compared fresh under the lock, and replaced atomically only after full revision publication; foreign changes are a conflict, never a silent retry.
  - Revision and index are no joint transaction: an abort in between leaves at most a complete unindexed revision, which the same unchanged request can check and index again.
  - Own unpublished stages are removed on handled errors; after a hard kill, marked own stages are removed only after a lock/ownership check per [WORKSPACE](../../docs/dev-rules/WORKSPACE.md). The cooperative lock does not block arbitrary foreign OS writes; comparison checks detect them at the boundaries.
- **Exit codes:** 0 `built`/`reused`; 2 input, collision or file error; 4 abort. No partial publication is reported as success.

**PB-H (0.7.0, `picross-authoring-build-request-v2`, [#489/PB-H](https://github.com/venomenon328/picross/issues/489#issuecomment-6751071312)):**
- **Request:** the same eight keys as v1.
  - `handoff` is an unsealed `picross-authoring-handoff-v3` with rulebook 0.7.0, `inventory=null`, all twelve `gates`/`gate_evidence`, and additionally `background={manifest,decision,derivation,history}`. The new gates are `background_choice` and `background_asset`.
  - The outer file set stays `approval.json`, `manual-authorization.json`, `owner-override.json`, `palette-exception.json`, and existing final approval is v2. Unknown fields and formats are errors.

| Build phase | Due check |
| --- | --- |
| `brief_ready`, `reveal_review` | Early image/file bindings plus the actual work manifest; an open brief stays open |
| `motif_review` | Approved reveal, motif template and three actually saved background offers; another count or an early `none` needs the bound owner declaration |
| `motif_approved`, `raster_review` | Motif/parameter approval and existing candidate bindings; an open, presented or rejected background choice does not stop independent authorized raster work |
| `raster_ready` | Full 0.6.0 content check on the written ZIP: fresh palette/norm/review, proof/paired baseline, origin, parameters, border rule and difficulty; only background readiness and final approval may be missing |
| `content_ready` | Additionally a valid choice with cleared rights, concrete Q-HG verdicts and a freshly checked HP-W2 derivation, or an actually declared `none` with null finding; only the final approval may stay open |

- **Inputs not built:** new originals with `editorially_approved`, `catalog_ready` or `registered`, and already sealed inputs. `final_editorial` and `target_export` stay open in the original handoff; existing separate evidence is only read.
- **`background_package` reference resolution:**
  - Resolves typed refs with separate package, manifest, decision, finding and history roots. Inner paths, bytes and hashes stay unchanged; only outer `StoredRef={storage,root,ref}` locates them. `norm.file` and tool module paths bind source/norm state, not package payloads.
  - No automatic file search, root guessing or network fetch. Safe paths, Windows/casefold aliases, file/folder conflicts and links are checked on the full reference set.
  - A nested bound HP-W2 `derivation.json` is allowed; an authoring partial copy in the root, ZIP nesting and resealing are not.
- **History:**
  - Before the choice, the package contains all offered originals and evidence. After the choice it may omit only discarded candidate files when `history` proves the earlier identical manifest revision and all affected bytes.
  - This uses only the explicitly passed local git repo `--history-repo`/`history_repo`: it reads the named existing commit, with no fetch, checkout or git write. Without reachable history, keep all files; a requested omission is otherwise an error.
  - Active source, decision, rights/visual evidence and derivation are never replaceable by history, and the history context is no request field.
- **Derivation evidence:** a declared derivation finding is checked fresh with HP-W2 `verify` against the actual sources, original request, profile, output and tool/codec binding, staged under an own safe temp root with unchanged inner paths. Only the chosen candidate is derived or reproduced. A missing or stale derivation stays open; a wrongly declared binding is rejected. No silent re-derive or tool switch, and technical success invents no usage rights or visual acceptance.
- **Read-only API:**
  - `authoring_package.open_package(path, allow_background=True, history_repo=..., external_root=...)`, then `authoring_inspection.inspect_authoring(package, ..., allow_background=True)`.
  - Optional `approval_path` names an existing `picross-editorial-approval-v2`; pass `external_root` only for actual outer background evidence.
  - The result `picross-authoring-content-inspection-v1` separates `original_state` from a freshly computed `effective_state`, lists open gates and always sets `integration_ready=false`. No earlier phase or stored success flag replaces a new content check.
- **Final approval v2:** must exactly bind the unchanged original ZIP, handoff, inventory, raster choice, manifest, actual decision, original, derivation, profile, output and `test_only`. It is never created, re-dated or adapted to new bytes. The current integration takes the full RI-ONE input, never an old package export.
- **Result:**
  - `picross-authoring-build-result-v2` has the same keys as v1: record v2 plus a sheet-v3 projection derived from that record and a freshly checked manifest. Inventory v1 and index v1 are unchanged.
  - Open choice, actual `none`, technical raster readiness and missing integration stay separate in record, blockers and projection. Update v3 adds `Hintergrunddaten`, `Hintergrundstatus`, `Hintergrund-Optionen` and `Hintergrundauswahl` per the background contract.
  - Determinism, lock, no-op, collisions, publication before the atomic index switch, and honest remaining paths follow PB-A above. A successful build writes no git commit and claims no backup state.

## Retired and historical paths

These are replaced and are no current writer, recovery or replay duty. Their forms and commands are in the [historical README](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/tools/puzzle_production/README.md) unless linked otherwise:

| Path | Replaced by |
| --- | --- |
| HP-I1a outer final approval and export v6, HP-I1b1 first background registration, HP-I1b2 background switch, HP-I1c raster update/reveal adoption, PW-PERF-B bounded first registration, PW-PERF-E targeted completion, historical productions and completion | [RI-ONE](#ri-one-current-integration), [editor](#editing-registered-puzzles), [Authoring step 5](../../docs/production/authoring/PUZZLE_AUTHORING_STEP_5.md) |
| KAT-1/ZA-1 exports, RI-A/B/C, RI-REPLAY, RI-V9, KE recovery forms; RI-C phase limits in the [historical transaction contract](https://github.com/venomenon328/picross/blob/62401382f58adc2e3d303b19c1ecb1f1dc8a5040/docs/SD_CATALOG.md#ri-c--phasengrenzen-für-erstregistrierung-v6) | [RI-ONE](#ri-one-current-integration) |
| MJ-A/MJ-B offline sheet ([MJ-A](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/tools/puzzle_production/README.md#mj-a-reguläre-jobs-im-offline-sheet), [MJ-B](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/tools/puzzle_production/README.md#mj-b-eigener-hintergrundwechsel-im-offline-sheet)) | [PW-B](#pw-b-current-production), [editor](#editing-registered-puzzles) |
| P-B2 export v5/CLI admission ([historical](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/tools/puzzle_production/README.md#p-b2-automatische-frühdiagnose-und-finale-palettengates)), old `target_adapter inspect` options for authoring ZIPs | [P-B1/P-B2](#p-b1-palette-diagnosis-and-p-b2-gates), [RI-ONE](#ri-one-current-integration) |
| AT image update plan/adopt ([historical](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/tools/puzzle_production/README.md#at-noch-zu-implementierender-bildupdateweg)); AT acceptance: [owner approval](../../docs/history/AT_B_OWNER_APPROVAL.md) | [Editor](#editing-registered-puzzles) |
| PW-A read-only git/image view | [Production workspace](../production_workspace/README.md), PW-B |
| Local 0.6/0.7 batch BA-A | Removed (#1025) |
| Verification maps RP1/RP2/RP3/RP5, SD2-A/B/C/D verification and adoption reports | [Historical docs tree](https://github.com/venomenon328/picross/tree/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs) |

For new production use [PW-B](../../docs/tools/PW_B_CONTRACT.md) v5. Supply the researched draft via `current.notes.suggest` in steps 1 and 2, save manual edits via PW and inspect the exact text and sources before final approval. Use the existing [ZA-1](../../docs/production/ZA1_ADAPTER.md) commands. On stale input refresh the job and obtain a new decision.
