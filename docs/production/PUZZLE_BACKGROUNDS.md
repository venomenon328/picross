# Technical contract for context drawings

Document ID: `background-technical`
Status: `active`
Contract: 1.0 · document revision 22 · 2026-12-04 · REFACTOR-5C / [#1033](https://github.com/venomenon328/picross/issues/1033) (previously HG-INK / [#955](https://github.com/venomenon328/picross/issues/955))

For current production under PW-B, the check time from [Authoring step 4](authoring/PUZZLE_AUTHORING_STEP_4.md) applies. Every offered original is prepared with its HG31 profile. Original and saved output are reviewed before the choice. The selection/final order takes over the concrete finished file.

## Scope

| Area | Normative source |
| --- | --- |
| Style, content, transparency, composition and edges | [BACKGROUND](images/BACKGROUND.md) |
| Review verdicts and criterion classification | [Quality §9](PUZZLE_QUALITY.md#9-hintergrundzeichnungen) and H-07 |
| Current production order and selection | [Authoring step 4](authoring/PUZZLE_AUTHORING_STEP_4.md) |
| Manifest, decision, HP-W2 derivation | §§3–4 of this document |
| Current integration, sources and recovery | [RI](PUZZLE_INTEGRATION.md), [ZA-1](ZA1_ADAPTER.md), §10 below |
| Targeted editor transaction | [PE §13](../tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung) |
| Older closed package and transport forms | §§2, 5, 7; earlier editor forms only as an origin pointer in §14 |
| Image profiles, capability and runtime | HG31, §13, technical import limits in §14 |

New production follows only Authoring 0.8.0. The 0.6/0.7 package forms still consumed keep only their actually bound read semantics; they are no extra current production path. Earlier offline sheet sessions and UI orders are only historical origin per §7.3. Never carry closed fields and check limits over between generations.

The isolated player import reconciles `background` from the single records with runtime v9. For `selected`, it binds the PNG and an optional TXT file at the fixed background stem with their actual bytes and hashes in the import inventory; without a TXT file, the inventory holds `notice=null`. The production closure checks existing bytes and actual absence against the confirmed main state.

## Current result form

New jobs keep briefing, offers, selection, current review verdicts and real usage grounds only in the one current record per [PW-B](../tools/PW_B_CONTRACT.md). Pure background maintenance references active reveal and definition bytes safely and creates no copies or new raster proofs.

The current helper `python -m tools.puzzle_production.current_tools background --input ORIGINAL.png --output CURRENT.png` prepares a current PNG with the explicitly chosen HG31 profile. No manifest, prompt, generator/codec hash, derivation finding, decision dossier or null finding as a companion file. The current offered PNGs themselves are checked and presented; temporary preparation files end once the current result exists. none/standard create no image. The actual choice and quality verdicts stay in the record.

Offers stay reachable until the decision. Afterwards, remove replaced, rejected or unchosen images and helper files belonging only to them as soon as no current use remains. No archiving and no waiting for main. Material changes take over no old approval; purely administrative path changes of unchanged bytes need no new creative decision.

The HP-W2 v1/v2, package and sidecar forms below explicitly document older or temporary operation data. No current reader may require them again for a new current record or recreate them automatically as a production archive. Image profiles, current image quality and technical import and runtime guarantees stay.

### PW-FIND: current finding acceptances

Current extension [PW-FIND-A / #797](https://github.com/venomenon328/picross/issues/797): acceptances and handling are decided at the concrete current candidate per [Quality §6.1](PUZZLE_QUALITY.md#61-pw-find--befundentscheidungen-in-allen-phasen). An allowed acceptance and the actual original/profile choice may stand in the same order. The hard conditions of §3.4 and the creative choice of new bytes stay required. PW-B versions the technical forms explicitly; historical manifest and sheet forms stay unchanged and are not migrated.

## HG31: two closed image profiles

Profile contract from [#675](https://github.com/venomenon328/picross/issues/675), integrated since [PR #676](https://github.com/venomenon328/picross/pull/676). The two profiles are different closed technical forms. Existing sources keep their bound profile and its meaning; new production chooses the new profile explicitly. Only the image norm defines design and allowed composition correction.

The new complete HP-W2 profile is exactly:

```json
{
  "id": "picross-background-png2304x768-v1",
  "width": 2304,
  "height": 768,
  "format": "PNG",
  "mode": "RGBA",
  "fit": "exact",
  "anchor": "bottom-center",
  "upscale": true,
  "resample": "pillow-rgba-premultiplied-lanczos",
  "color_space": "sRGB",
  "transparent_rgb": "zero",
  "png_compress_level": 9,
  "png_optimize": false,
  "metadata": "sRGB-only"
}
```

**Profile binding.**
- H(profile) uses the existing canonicalization. The previous profile in §4.1 keeps its body and hash.
- v2 request/finding support exactly both profiles; decision v1 only widens its closed {id,sha256} value domain. v1 request/finding stay with the old profile only. Work manifest v1 stays unchanged.
- `describe(generation=2, profile_id=...)` or `describe --profile-id ...` chooses the profile explicitly; without it, the previous API default stays. New 3:1 production always names the new ID.
- Request, decision, finding and verify must bind the same complete profile and its hash. No automatic choice from random source sizes.
- For the new profile, exactly W=3H after orientation; otherwise rejection before publication. The whole source is scaled to 2304×768, without padding.
- Colour, alpha, encoder, resource and actual render identity stay bound per §4; changed render code needs new real bindings. Historical originals are never relabelled or resealed.

**Finished import.** `picross-prepared-background-png2304x768-v1` is exactly 2304×768 PNG RGBA8 with the existing colour, alpha and framing limits. `picross-prepared-background-png2304-v1` keeps its 2304×576 meaning and the allowed PNG colour types `0|2|3|4|6` with at most 8 bits per channel, including allowed tRNS and interlacing. The exactly validated PNG geometry determines the finished-import ID uniquely. Bytes stay unchanged. The profile choice needs no extra profile field in asset refs. [RI-ONE](PUZZLE_INTEGRATION_SINGLE_PATH.md) defines current stock fields and the runtime projection.

**Capability v2** holds exactly `format,runtime_format,profile_ids,enabled`: `format=picross-runtime-background-capability-v2`, `runtime_format=picross-runtime-registry-v8` as the identifier of the capability contract, a boolean enabled and exactly `profile_ids=[picross-background-png2304-v1,picross-background-png2304x768-v1]` in this order. v1 stays only the 4:1 promise of the old contract. 2304×768 together with v1 fails at writer, import and runtime limits. Unknown or contradictory forms fail. Support for both profiles has been integrated on main since [PR #676](https://github.com/venomenon328/picross/pull/676); the technical stop of #671 is over. [The HG31 closure](https://github.com/venomenon328/picross/issues/675#issuecomment-6919304397) records the actual introduction evidence and the explicitly waived pre-merge gates A01/A02. A waived proof never counts later as a passed check.

**Runtime geometry.** Both profiles use the same safe horizontal paper area and the bottom-centre anchor from §13.2. With r=4 or r=3: width=min(safe width, safe height·r), height=width/r. With enough space, 3:1 has the same width and one third more height; otherwise a full proportional fit. Category drawings stay unchanged. Opacity 0.48, mip filtering, passive input, capture hierarchy and visit publication stay. Geometry is bound from the freshly validated texture of the respective load visit; old asynchronous responses must not affect a new visit. Both profiles have eleven extra mip levels. Every integer-halved dimension and the full RGBA chain are checked: 7,077,844 and 9,437,176 bytes. The 64 MiB limit is not raised.

HG31-T01–T03 and HG31-A01 name the introduction evidence of #675 at the time; the package closure linked above documents their actual completion including the waivers. They open no new gate per image series. Synthetic end-to-end up to editor/RI, import and both PCKs, one-time byte-exact stock protection and real native/web/editor operation are separate statements. Headless, Node or HTTP success replaces no actually opened display. Review originals live only on a temporary separate review ref, the binary download checked before handover, kept until HG31-A01/package closure.

## 1. Scope and actual support state

Authoring holds the current production path and its mandatory source routing. HP-W2 provides the standalone API/CLI `describe/derive/verify` per §§3–4. It checks file and image derivation, not editorial quality or the human image choice. Synthetic tool runs are no real image production.

The runtime uses variant A per §13: the same passive base display behind raster and clues, a shared fit/anchor and the lower paper area. Functional layout and hit areas stay; no local fading, no blur, no opaque raster backing and no global zoom hiding. B1/C are discarded; B2 is no introduced option. A local PNG result proves no engine import, no mipmaps and no network download.

Earlier introduction packages and activation states are available at the [predecessor state](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_BACKGROUNDS.md). Open status entries there are no current orders or gates.

## 2. Versioned readiness

Current phases and data forms: [PW-B](../tools/PW_B_CONTRACT.md). The early background duties of the legacy sub-contract below do not apply to new 0.8 jobs. The historical four-order guide is replaced by the current authoring route.

### Phases for Authoring 0.7.0 / handoff v3

Scope: only historical Authoring 0.7.0 / handoff v3 data. New jobs follow the current phase route; existing originals are not relabelled. This closed legacy sub-contract stays. PB-H builds the phases up to and including `content_ready`; a new original with a final acceptance/export state is not built. HP-I1a may update the outer record up to `editorially_approved` after a fresh check and export v6. `catalog_ready`, `registered` and `integration_ready` stay false; no "exported" phase is introduced. The bound 0.6.0 content gates and the ZA-1 check on the written ZIP stay part of this historical generation.

| Phase | Required finding / allowed open decision |
| --- | --- |
| `brief_ready`, `reveal_review` | A background work manifest exists; the context may still be open. No claimed image choice. |
| `motif_review` | An actually approved reveal, motif template and three saved isolated background offers; a different count or early `none` only with owner evidence. |
| `motif_approved`, `raster_review` | The existing motif/parameter approval allows raster work. The background may still be `offered`, `rejected` or `pending` in correction. |
| **`raster_ready`** | All previous 0.6.0 content prerequisites met, including palette, origin, proof and difficulty; only background readiness and final acceptance may be missing. This is a technically complete raster selection template, not integration readiness. |
| `content_ready` | Additionally a valid background choice, rights/review verdicts and HP-W2 derivation, or a valid explicit `none`. Only the actual final acceptance/integration order may be open. |
| `editorially_approved` | All content prerequisites plus an actually bound final acceptance per §5. No integration executed yet. |
| `catalog_ready`, `registered` | The previous category, export and registration prerequisites plus supported background consumers. `registered` names the checked checkout; only a confirmed merge means integration on main. |

`blocked`, `rejected` and `superseded` keep their reason and affected revision. A rejected background does not make an unchanged valid raster proof wrong. The background states are kept separately (§3.4).

Handoff v3 adds to the previous ten gates only `background_choice` and `background_asset`, each `pending|pass|fail|blocked`. `background_choice=pass` needs an actual valid choice or `none`; `background_asset=pass` needs the matching derivation, settled usage grounds and the due isolated quality verdicts. For `none`, decision and HP-W2 null finding prove that the asset is dropped. A single `pass` replaces no file, rights statement or declaration. Work not yet due stays `pending`; a concrete access or format error is `blocked`, a confirmed defect `fail`.

## 3. Closed work and decision data

### 3.1 Shared types, paths and hashes

All new forms are UTF-8 JSON without BOM, duplicate keys, NaN/Infinity or silent type conversion. **All listed keys are mandatory and extra keys are errors**, also in sub-objects; `null` is allowed only where stated. A boolean is no integer. Lists are ordered unless a sort order is named. Empty lists replace no decision.

| Type | Exact meaning |
| --- | --- |
| `Text` | Non-empty string, at most 4096 Unicode characters, no NUL. Only whitespace is invalid. |
| `ID` | `[A-Za-z0-9][A-Za-z0-9_-]{0,63}`; unique within the job. |
| `PuzzleID` | Existing `pz-[a-z0-9][a-z0-9-]{0,59}`. |
| `Revision` | Existing `[A-Za-z0-9][A-Za-z0-9._-]{0,31}`; background, decision and package revision are different identifiers. |
| `SHA` / `Commit` | Exactly 64 or 40 lowercase hex characters. `SHA` binds actual file bytes unless `H(x)` is named explicitly. |
| `UTC` | Actual ISO 8601 time in UTC, `Z` or offset `+00:00`, at most 64 characters. No invented decision time. |
| `Path` | Relative POSIX file path, 1–240 characters, per `authoring_package.relative`: no absolute paths, backslashes, colons, empty/dot/parent segments, control characters, Windows device names or trailing dots/spaces per segment. |
| `Ref` | Exactly `{file: Path, sha256: SHA, bytes: Integer >= 0}`. The file must lie inside its explicitly named root directory. |
| `Root` | `.` for the explicitly chosen root itself, or a safe relative `Path` to a directory. This single dot exception does not apply to file paths. |
| `StoredRef` | Exactly `{storage:"package"\|"external",root:Root,ref:Ref}`. `package` relates `root` to the safely opened original ZIP, `external` to the explicitly passed outer transport root. Resolve `root` first, then `ref.file`. |
| `Human` | Exactly `{actor: Text, timestamp_utc: UTC, statement: Text, evidence: Ref}`. The evidence holds the statement actually made, not an approval granted by the tool. |
| `PackageBinding` | Exactly `{puzzle_id: PuzzleID, revision: Revision, original_zip_sha256: SHA, handoff_sha256: SHA, inventory_sha256: SHA}`. All values come from the same unchanged original package. |
| `History` | `null` or exactly `{commit:Commit,storage:"directory"\|"package",path:Path,root:Root}`: the exact earlier repository folder or ZIP path, then its inner work root. No branch name and no implicit "newest state". |

`C(x)` are the existing canonical JSON UTF-8 bytes with sorted keys, `ensure_ascii=False`, `separators=(',', ':')`, `allow_nan=False`, without LF. `H(x)=SHA256(C(x))`; newly written JSON files contain `C(x)` plus LF. Time measurements and absolute machine paths never belong in content identities.

**Path resolution.** Paths inside a manifest are only relative to the work root, **without** repeating its prefix. In a standalone call this is `source_root`; in transport, the root named explicitly by `BackgroundBinding.manifest`. Example: `root="background"`, `ref.file="work/bg01.json"` and an original `file="original/B-b01.png"` give the ZIP members `background/work/bg01.json` and `background/original/B-b01.png`. In the outer record, the outer transport root is the repository root; in local file transport, an explicitly passed root. For `storage=package`, `record.package` binds the ZIP; on final approval, the original ZIP is delivered explicitly and checked against `original_zip_sha256`. The handoff allows only `storage=package`; its inner references never point to later sidecars.

**Revisions and references.** Within a job, new file/image revisions get collision-free immutable paths, for example `work/bg01.json`, `original/B-b01.png` and `decisions/d01.json`. No new bytes at an old relative path. Decision and finding carry their `manifest`/`source`/`original` refs as unchanged identity references to the work root, not relative to their JSON parent folder; their identity is compared with the separately and explicitly located manifest file and candidate row. Own decision evidence and `previous_decision`/`carried_from` live under the root bound for that decision; needed predecessor manifests live under the work root. The finding binds its decision file by its unchanged `Ref`; its output lies only relative to the parent folder of the finding file.

For a new HP-W2 check, consumers may build their own temporary `source_root` from these explicit locations with the same relative paths and identical bytes. No entry is renamed and no inner hash rewritten. Overlapping references must be byte-identical; contradictory occupancy is an error. Only the outer `StoredRef.root`/`storage` may point anew to the actual location in transport. No reader tries several roots or loads URLs, Git or chat content automatically. No links, hardlinks, junctions/reparse points, non-regular files, casefold aliases, file/directory collisions or embedded ZIPs.

**Concrete late-selection case.** The unchanged `original.zip` contains `background/work/bg01.json` and `background/original/B-b01.png`; the outer transport root contains `sidecars/job01/decisions/d01.json` and `sidecars/job01/evidence/choice01.txt`. The outer binding locates the manifest with `storage="package", root="background"` and the decision with `storage="external", root="sidecars/job01"`; their `ref.file` stay `work/bg01.json` and `decisions/d01.json`.
1. Before `derive`/`verify`, the caller explicitly builds its own safe temporary `source_root`: manifest and needed manifest sources from `background/`, decision and its evidence from `sidecars/job01/`, each under unchanged relative paths.
2. It checks every ref against size and hash, rejects every non-byte-identical path collision and uses no global merge of whole directories.
3. The request contains the same two inner refs; the embedded manifest stays unchanged.
4. The new output folder with `derivation.json` and, if any, `background.png` travels as a pair. Its outer `StoredRef` names its actual root and finding path.

This explicit mapping supplies exactly the one source root of the HP-W2 API, with no side root, implicit fallback or rewrite of inner bytes and hashes. The final selection check and the derivation check must use the same checked mapping.

### 3.2 Work manifest `picross-background-work-v1`

The manifest describes an immutable template revision, not a choice. New content gets a new revision and file. It contains no own hash and no back reference to inventory, handoff, decision or derivation.

| Key | Type and semantics |
| --- | --- |
| `format` | Exactly `picross-background-work-v1`. |
| `puzzle_id`, `job_id`, `revision` | `PuzzleID`, `ID`, background `Revision`. The same background job can serve several raster package revisions. |
| `created_utc` | `UTC` of the actual recording. |
| `context` | Exactly `{summary: Text, protected_features: Text[], excluded_subjects: Text[], reveal: Ref\|null, reveal_approval: Ref\|null}`. Both reveal refs are null together or both present; with existing candidates, the concrete approved reveal must be bound. Arrays at most 64 entries. |
| `briefing` | `Text` for the concrete context order per the image norm; no hidden position parameters. |
| `candidate_policy` | Exactly `{count: Integer 0..20, exception: Human\|null}`. Default `3/null`; any other count needs an actual owner instruction. `0` only for an explicit waiver of candidate production. |
| `presentation` | Exactly `{status: "pending"\|"offered", evidence: Ref\|null}`. `offered` requires the evidence of the actually reachable isolated single images; `pending` has null. |
| `candidates` | List of 0–20 candidates per the table below. With `offered`, exactly `candidate_policy.count > 0`, unique IDs and original paths; three mere size variants of the same motif do not meet the default. |
| `test_only` | Boolean; synthetic examples/fixtures true, real production false. |

Each candidate contains exactly:

| Key | Type and semantics |
| --- | --- |
| `id`, `revision`, `description` | `ID`, image `Revision`, `Text` describing the content difference. The selection value `none` is reserved and no candidate ID. |
| `original` | `Ref` to the saved original bytes. A display, URL or prompt does not replace them. |
| `provenance` | Exactly `{author: Text\|null, source: Text, usage_basis: Text\|null, rights_status: "resolved"\|"unresolved", attribution: Text\|null, evidence: Ref[]}`. `resolved` needs actual known author and usage data and at least one piece of evidence; attribution null explicitly means no extra attribution is needed. With an unclear attribution need, `rights_status=unresolved` stays. |
| `generation` | Exactly `{tool: Text\|null, model: Text\|null, prompt: Ref\|null, parameters: Parameter[]\|null, seed: Text\|null, unknown: Unknown[]}`. Record actually known data; no invented model or seed. |
| `review` | `null` or exactly the four keys `Q-HG01`, `Q-HG02`, `Q-HG03`, `Q-HG04`, each a `Judgment` per below. |

`Parameter` is exactly `{name: Text, value: string|number|boolean|null}`; numbers are finite, parameter names unique, at most 64 entries. `Unknown` is exactly `{field,reason}` with `field` from `tool|model|prompt|parameters|seed` and `reason` from `not_exposed|not_recorded`. Exactly the null fields appear once in `unknown`; a known empty parameter list is `[]`, not unknown. Generation stays creative work in ChatGPT/Codex; this data promises no regeneration of the original and no automatic model API.

`Judgment` holds exactly `{result, reason, method, norm, actor, timestamp_utc, evidence}`:
- `result` is `erfüllt|Warnung|nicht erfüllt|nicht geprüft` (fulfilled/warning/not fulfilled/not checked); `reason` and `actor` are `Text`; `method: Text` names the isolated review method actually performed; the time is `UTC`; `evidence` is a list of `Ref`.
- `norm` is exactly `{file:Path,contract:"1.0",document_revision:Integer>0,commit:Commit,sha256:SHA}` of the quality rules actually read. `norm.file` has exactly two allowed values, `docs/production/PUZZLE_QUALITY.md` and `docs/PUZZLE_QUALITY.md`. New bindings on the current document tree use the first path; historical bindings keep their path and unchanged source bytes. The path names the norm at the bound `norm.commit`, not a path under the background work root.
- An actually performed verdict binds at least the original viewed; `nicht geprüft` may carry `[]` and names the gap. Its `method` then says explicitly something like "not performed" and claims no performed review.
- Technical alpha/file diagnosis and these isolated visual verdicts stay separate. Q-HG04 requires an actual look between the strokes; an alpha channel count proves nothing.

### 3.3 Actual decision `picross-background-decision-v1`

The decision is stored separately. Dropdown state, recommendation, file existence, saving and import are no human statement.

| Key | Type and semantics |
| --- | --- |
| `format` | Exactly `picross-background-decision-v1`. |
| `puzzle_id`, `job_id`, `revision`, `background_revision` | `PuzzleID`, `ID`, decision `Revision`, exactly the manifest revision. |
| `manifest` | `Ref` to exactly the presented immutable work manifest. |
| `outcome` | `selected\|none\|rejected`. `rejected` discards this selection template; concrete correction wishes are in the wording. |
| `candidate_id`, `original` | With `selected`, exactly one existing candidate ID and its identical `Ref`; otherwise both null. |
| `profile` | With `selected`, exactly `{id,sha256}`: `id` is one of the two explicitly chosen profiles from HG31, `sha256=H(full matching profile)`; otherwise null. New 3:1 production chooses `picross-background-png2304x768-v1`. The agreed deterministic derivation is already part of the selection scope. |
| `actor`, `timestamp_utc`, `statement`, `evidence` | The same four types and meanings as `Human`; an actual unambiguous statement on use, waiver or rejection. |
| `presented_package` | `PackageBinding\|null`. Mandatory if the selection was presented on an already sealed package; null only for work files presented independently before. |
| `previous_decision` | `Ref\|null` of the explicitly superseded previous decision. No automatic choice by file name or timestamp. |
| `carried_from` | `Ref\|null`. Only to traceably carry over the same actual statement for a purely administratively renewed manifest (§6); no new consent. |
| `accepted_deviations` | List of exactly `{criterion,reason}`; criterion from Q-HG02–04, `reason: Text`, unique. Only the deviations of the chosen candidate row named in §3.4; for none/rejected strictly `[]`. The acceptance must be contained in the actual wording or evidence; negative verdicts stay negative. |
| `test_only` | Boolean, identical to the manifest. |

`selected` requires `presentation=offered`, an actually presented original and its valid revision binding; it needs no second image confirmation. `none` requires an explicit deliberate waiver for this job; without a presented complete candidate set, `candidate_policy.exception` must also prove exactly this waiver of the initial candidates (the statement may be the same). Unsettled rights, defective files or still open decisions never become `none`. `rejected` grants neither a choice nor an integration order. The software checks bindings but authenticates no human actor.

Every non-null `previous_decision` and `carried_from` binds a complete decision recorded earlier for the same `puzzle_id`, `job_id` and `test_only`. The referenced decision must lie strictly earlier in the reference graph: no self-reference, no successor, no cycle, also not across several predecessors. Revision names are not sorted lexically for this. `carried_from` keeps the original human time, which is why equal actual UTC values are allowed; the provable predecessor binding, not an invented later timestamp, decides the order.

### 3.4 Effective state and reference graph

| Derived background state | Requirement |
| --- | --- |
| `pending` | A valid work manifest, no complete selection template yet and no decision in force. |
| `offered` | Validly presented files; the actual choice is open. |
| `rejected` | An active explicit rejection of the presented revision. |
| `selected` | An active valid selection of exactly one original; derivation and rights may still be pending. |
| `none` | An active, explicitly deliberate empty decision, with a proven candidate exception if needed. |
| Legacy | Derived only from a valid old contract without declared background data. No writable status for new work and no owner choice. |
| Error | A declared file is missing or defective, a binding contradicts, the version is unknown or data is incomplete. No legacy or empty fallback; block the affected step with the concrete cause. |

`selected` alone does not mean background readiness. Readiness comes from a valid choice, allowed current review verdicts, settled rights and a successfully checked derivation finding; for `none`, from decision and null finding.

**Verdicts and accepted deviations.** For an image, Q-HG01–Q-HG04 must actually exist. `nicht geprüft` blocks background readiness. `erfüllt` is regularly positive. `Warnung` and `nicht erfüllt` stay visible; only editorial details such as stroke weight, airiness or limited edge quality may be accepted explicitly with the same owner choice, which requires the matching entry in `accepted_deviations`; no further dialogue phase.

**Always mandatory:** the context and content limit [HG-01](images/BACKGROUND.md#hg-01-kontext), real transparency of all undrawn areas including free object interiors per [HG-04](images/BACKGROUND.md#hg-04-transparenz), the excluded technical composition manipulations per [HG-05](images/BACKGROUND.md#hg-05-ganze-leinwand), the edge completion [HG-06/H-07](images/BACKGROUND.md#hg-06-randabschluss), valid file, profile and approval bindings and settled rights. `accepted_deviations` must not legitimize these limits and does not make a technical error succeed. The image norm distinguishes allowed dense graphite areas from undrawn areas, including forbidden light base fills; the technical alpha finding alone proves neither the defect nor design suitability. Classification and the actual review follow Quality §6.1/9.1. An image choice may be recorded before technical resolution; `selected` alone means no readiness.

**Hash direction:** originals/evidence files → work manifest → decision → derivation finding; delivery PNG → derivation finding. The inventory binds the contained files, the handoff binds the inventory, the ZIP contains both. The outer final acceptance binds original ZIP/handoff/inventory and the concrete decision/derivation. Arrows here mean "is bound by the object on the right", not write order. No object hashes itself. Decision and derivation files that reference the already sealed package must not be inserted into that package afterwards. Earlier bound decisions may live in a new package as long as their `presented_package` binds only an earlier package.

## 4. HP-W2: standalone file and derivation interface

**Runs standalone with HP-W2.** The interface needs neither handoff v3, builder, sheet nor engine. It processes saved selected bytes or `none`, creates no candidates, chooses no image and grants no ZA-1 admission. Explicitly assembling the one source root from package and sidecar data stays the task of later callers; HP-W2 unpacks no ZIPs and resolves no `StoredRef` package bindings.

### 4.1 Fixed profile and computation

Request/finding v1 allow only the following complete profile; v2 allows both profiles per HG31. Extra or differing parameters are invalid. `profile_sha256=H(this object)`.

```json
{
  "id": "picross-background-png2304-v1",
  "width": 2304,
  "height": 576,
  "format": "PNG",
  "mode": "RGBA",
  "fit": "contain",
  "anchor": "bottom-center",
  "upscale": true,
  "resample": "pillow-rgba-premultiplied-lanczos",
  "color_space": "sRGB",
  "transparent_rgb": "zero",
  "png_compress_level": 9,
  "png_optimize": false,
  "metadata": "sRGB-only"
}
```

This profile body applies to `picross-background-png2304-v1`. Its `contain` behaviour stays for sources actually bound to it; it grants no design approval for new candidates. The new profile and its exact input dimension are under HG31. Original sizes may vary within the respective profile and resource limits.

**Decoding.** Decode the source completely as one PNG frame; supported modes with at most 8 bits per channel are `1|L|LA|P|RGB|RGBA`, including PNG transparency. Damaged or truncated data, animation, high bit depth and other formats are rejected. Apply EXIF orientation 1–8; convert ICC to sRGB with LittleCMS, perceptual intent 0, as in the existing RP-3 contract, keeping alpha separately. Invalid or unsuitable ICC and a differing untagged PNG gamma are errors; untagged RGB/grey counts explicitly as sRGB. Never change original bytes.

**Geometry.** For oriented size `W,H`: if `W*576 >= H*2304`, target size `w=2304, h=max(1,floor(H*2304/W))`; otherwise `h=576, w=max(1,floor(W*576/H))`. This is a proportional fit with unavoidable integer quantization, not a crop. Place it on a transparent RGBA canvas at `x=floor((2304-w)/2), y=576-h`: a shared bottom-centre anchor, remainder pixels on the right. These values computed from the profile are no individual input fields. The logical reference stays 3072×768; there is no second output asset.

**Resampling.** Pillow exactly 12.3.0: premultiply to `RGBa` before resizing, scale to `w,h` with `Resampling.LANCZOS` and convert back to `RGBA`; no unnecessary filtering for equal sizes. Set RGB to 0 for alpha 0. Copy the result into the zero canvas without multiplying alpha again. No cut-out, retouching, colour/brightness keying or mask creation. Write the PNG with the encoder values above, an sRGB tag with intent 0, without EXIF/ICC/text/time data. Upscaling creates no extra original detail and is named in the diagnosis.

Identical input bytes and identical profile, tool and codec states yield identical output bytes. There is no blanket byte identity between different codec builds; their actual state belongs in the binding. Another implementation must change the declared tool state and be checked freshly.

### 4.2 API, CLI and order

Module entry [`tools.puzzle_production.background_assets`](../../tools/puzzle_production/background_assets.py):

```text
python -m tools.puzzle_production.background_assets describe
python -m tools.puzzle_production.background_assets derive --request <request.json> --source-root <sources> --output-root <outputs>
python -m tools.puzzle_production.background_assets verify --request <request.json> --source-root <sources> --output-dir <finding-folder>
```

The [tool guide](../../tools/puzzle_production/README.md#hp-w2-background-derivation) describes local use with the bound Pillow version. New production uses the v2 generation defined below. The original v1 form stays unchanged:
- `describe(generation=1)` returns exactly `{profile,profile_sha256,tool,tool_sha256}`. `profile` is the object from §4.1, `tool_sha256=H(tool)`.
- `tool` is exactly `{id,commit,dirty,versions,modules}`: `id="picross-background-1"`, the actual `Commit`, a boolean `dirty`, `versions` exactly `{python,pillow,zlib,littlecms}` with actually determined non-empty version strings, and `modules` a unique list sorted by path of `{file: Path,sha256: SHA}` for all own decoding, profile, check and write modules actually used. No claimed match with the commit for differing work bytes.

`derive(request, source_root, output_root)` gets the same JSON object as the CLI. Roots must be explicit existing safe directories, must not overlap and must not point to an active game or catalog tree. The v1 order `picross-background-derive-request-v1` holds exactly:

| Key | Type / meaning |
| --- | --- |
| `format` | Exactly `picross-background-derive-request-v1`. |
| `manifest`, `decision` | `Ref`, fully reachable under `source_root`. |
| `source` | For `selected`, the exact original `Ref` from decision/manifest; for `none` null. `rejected` is no derivation input. |
| `profile` | The complete unchanged object from §4.1, also for `none`. |
| `expected_tool_sha256` | `SHA` from the `describe` state actually chosen; a difference is rejected before writing. |
| `output` | A safe relative new directory path under `output_root`. Never replace an existing foreign or sealed revision. |

Isolate API objects through the same strict serialization and validation. The request is bound with `H(request)`; its paths decide no runtime targets. Check all manifest, decision and original hashes and identities freshly; the chosen candidate row and its rights and review data must match. HP-W2 checks file and decision bindings, not its own creative quality or the legal validity of rights. Still unsettled rights prevent later readiness, not a derivation labelled as technical preparation.

### 4.3 Stable derivation finding

On success, only `derivation.json` and, for `selected`, `background.png` are created in the new output folder. `none` writes no null texture. `derivation.json` has format `picross-background-derivation-v1` and exactly:

| Key | Type / meaning |
| --- | --- |
| `format`, `request_sha256` | Format identifier and `H(request)`. |
| `request` | The complete unchanged order from §4.2, with all seven keys and their null/type rules. Its `H(request)` must equal the value above. No unbound third mandatory evidence. |
| `puzzle_id`, `job_id`, `background_revision` | The identical ID/revision binding from the manifest. |
| `manifest`, `decision` | Exact `Ref` of the checked inputs. |
| `outcome`, `candidate_id`, `source` | `selected\|none`; for selected the candidate ID and original `Ref`, for none both null. |
| `profile`, `profile_sha256` | The complete profile and its `H(profile)`. |
| `tool`, `tool_sha256` | The actual complete tool object from §4.2 and its `H(tool)`. |
| `output` | For selected exactly `{file:"background.png",sha256:SHA,bytes:Integer>0}` relative to the finding folder; for none null. |
| `diagnostics` | Exactly `{source: ImageDiagnostic\|null,output: ImageDiagnostic\|null,upscaled: boolean\|null}`. For none all three null; for selected fully measured. |
| `test_only` | Identical to manifest and decision. |

The repeated `manifest`, `decision`, `source` and `profile` must equal the matching request values exactly; `tool_sha256` must equal its `expected_tool_sha256`. `request.output` stays bound as the original output intent. In later transport, the explicitly passed finding folder decides the actual output location; it does not rewrite this original intent.

`ImageDiagnostic` is exactly `{format,mode,width,height,alpha}`. Sizes are positive integers of the oriented sRGB RGBA pixels; `format="PNG", mode="RGBA"` name this checked decoding or the actual output. `alpha` holds exactly `{min,max,transparent_pixels,partial_pixels,opaque_pixels}`: min/max 0–255, counts non-negative integers summing to `width*height`; transparent means alpha 0, partial 1–254, opaque 255. The output is exactly 2304×576. Source and output need at least one transparent and one visible pixel; fully opaque or fully invisible are technical errors, not `none`. An existing transparent corner proves no correct transparency between strokes; Q-HG04 stays required for that. No global quality, rights or approval `pass` in the finding.

**Consumer check.** A consumer reads original, output and metadata freshly, rebuilds the file, profile and tool bindings and the diagnostic values, and, where derivation evidence is needed, checks the reproduced output. A taken-over hash or success status alone is no such evidence. HP-W2 offers `verify(request, source_root, output_directory)` as a read-only API with the same result contract; the CLI also has `verify --request … --source-root … --output-dir …`. The full request is reachable from the finding and must equal the passed object exactly; the consumer needs no lost request file and never rebuilds fields by guessing. The CLI may use its own temporary request file with exactly this object. It writes nothing into inputs or output folders and returns `verified` on success. No solver or engine import belongs to this evidence.

For **read-only `verify`**, request, finding, the original `tool` and their hashes stay completely unchanged and are checked strictly. In the base route, the current `id`, the full `versions` map and the exact sorted set of module paths and byte hashes must match the producer state. Only `commit` and `dirty` name the unchanged origin of the producer run; they require no identical HEAD or dirty state in the later check checkout. Loaded module bytes must equal the current files; this complete current tool state and all input and finding bytes must not change during the check. Reproduce output and full finding with the **original tool object** freshly and compare them byte for byte. A matching hash list alone is no reproduction proof.

**HP-W2-COMPAT-1 / #645.** In addition to the equality route above, only read-only `verify` may check an explicitly qualified historical producer identity for `selected`.
- The closed set in `background_assets.py` binds, through `H(tool)`, the complete original tool object including commit, dirty, all nine module paths and hashes and the versions map. The first entry is `23971ee3834218f28977a346e09f716de6eb18fd6fc3acb8cab25a5ad8cab691` from commit `94f0fb35ab4f6623a1ddde6d0ca3b03590be0e57`, dirty=false; qualification and test plan are in the [package decision](https://github.com/venomenon328/picross/issues/645#issuecomment-6882921168). Before admission, the full bound sources were compared with this Git state; further identities need their own qualified evidence. Historical code is never run or loaded from Git or the network.
- The set alone accepts no result. The current ID and the full codec/Python versions map must still match exactly. Currently loaded and stored modules are bound completely before and after the run. The current safe reader checks all original request, source, decision and evidence bindings and reproduces, with the fixed profile, both the PNG and the full finding including the original tool object and diagnosis byte for byte. Any difference fails.
- `none` and unknown historical identities get no such extra route. No blanket module name exception, no persistent bridge evidence and no rewrite of existing bytes. The finalizer still checks the old record first; package and export readers and offline `verify-export` use the same central check without special approval.

`derive`, including its writing `reused` path, keeps the strict complete current `expected_tool_sha256` binding. Actually changed modules outside the explicitly qualified read-only route, and changed codecs or profiles, stay errors and need a separate new derivation; old request, finding and approval bytes are not rewritten. The v6 check report carries the current check state in `tool`; the unchanged producer binding stays in the original finding bound through `background.binding.derivation`. Offline checkable means without the original source checkout, network or an unnamed file root, but with this compatible complete module, codec and profile binding; no arbitrary future portability.

A new outer derivation replaces no old finding declared in the unchanged original handoff that still needs checking. An incompatible old finding blocks the input before mutation. Using it later needs an explicitly matching check state or a regular new package revision with its necessary bindings; no automatic resealing or rebinding of old final approvals. This claims no general reusability of older 0.7.0 pre-derivations; valid 0.6.0 legacy paths stay.

### 4.4 Resources, result, repetition and errors

**Limits.** Per request/manifest/decision/finding at most 2 MiB; source PNG at most 32 MiB, 8192 pixels per axis and 8,000,000 decoded pixels. At most 20 candidates, 64 parameters and 64 entries per other list; the reference graph at most 256 files / 96 MiB for the chosen subset HP-W2 actually needs. JSON depth at most 32. The limits apply before full decoding and then also to the bytes actually read. A cumulative cooperative time/check frame of 300 seconds from the first read; no guaranteed runtime and no claimed hard RSS limit. A memory, signal or time abort yields no positive partial finding. The unchanged ZIP/package limits also apply in the later PB-H package build, not as an engine budget.

**Response.** API and CLI return the same closed **transient** response, whose semantics are bound to request v1; no further persistent result file: `{status,derivation,output,error,remaining}`. `status` is `derived|none|reused|verified|invalid_input|conflict|aborted|technical_error`. On success, `derivation` is the `Ref` to the freshly checked finding and `output` the `Ref` to the PNG or null; both refer to the explicitly named output folder, with `error=null, remaining=null`. On errors, both refs are null; `error` is exactly `{code,message,path}` with `message: Text`, `path: Path|null`, and `remaining` an actual absolute remnant path or null. Error codes and statuses are mapped fixed:

| Status | Only allowed codes and meaning |
| --- | --- |
| `invalid_input` | `invalid_json` for syntax/encoding/duplicate keys; `invalid_request` for key/type/null/parameter or CLI syntax errors; `unsupported_format` for unknown declared format generations; `invalid_binding` for hashes/identities/decisions already contradictory on first read; `missing_file` for missing declared inputs; `unsafe_path` for disallowed paths/file types; `invalid_image` for unsupported or damaged image/colour profiles; `opaque_image`, `empty_image` for the two alpha limit violations; `resource_limit` for exceeded declared size/count/depth limits; `tool_mismatch` for a differing requested tool state. |
| `conflict` | `source_changed` for previously checked inputs changed during the same run; `target_conflict` for an existing foreign/differing/incomplete output, contradictory source occupancy or a held target lock. No automatic choice of another target. |
| `aborted` | `interrupted` for a handled signal/abort, `deadline_exceeded` for the cooperative time frame, `resource_exhausted` for actually exhausted memory. |
| `technical_error` | `io_error` for other actual I/O, permission or disk space errors; `internal_error` for an unexpected tool/codec error. |

`derived` names new selected output, `none` a new null finding; `reused` applies to the unchanged already complete file set of both outputs, `verified` only to a successful read-only check. A success status with an error code, or an error status with success refs, is invalid.

| Exit / status | Statement |
| --- | --- |
| 0 / `derived`, `none`, `reused`, `verified` | Complete successful file/derivation result; no content or integration approval. |
| 2 / `invalid_input`, `conflict` | Invalid, missing or unsupported inputs, a stale binding or a target conflict. No automatic repair or repetition. |
| 4 / `aborted` | Time, memory or signal; no success. |
| 5 / `technical_error` | Unexpected file/tool error; no rating of the motif. |

stdout holds exactly one JSON object, progress and diagnosis go to stderr. Syntax errors use exit 2; a hard kill guarantees no final output. On error, `describe` uses the same error response, on success its §4.2 object.

**Write safety.** Check sources before and after reading and before publication against path, file identity, size and hash. Write only in an own marked staging folder, check all written PNG/JSON bytes freshly, then publish the complete folder without replacing. A cooperative OS lock protects the same target root. The same request and tool state may yield `reused` for a fully identical file set after a fresh check: no byte or mtime change. An existing empty, incomplete, differing or foreign folder is a conflict, not a no-op. No silent tool update and no overwriting with similar pixels. On a handled error, remove own unpublished stages; keep foreign bytes and already complete publications and report the remnant path. After a hard kill, clean up own remnants only after an ownership/lock check per WORKSPACE. A possibly complete remnant is reused only after a full fresh check of the same request.

### 4.7 PW-PERF-C: new HP-W2 evidence generation v2

[Package decision](https://github.com/venomenon328/picross/issues/653#issuecomment-6892078406). New orders use `picross-background-derive-request-v2`, with exactly the seven v1 fields `format,manifest,decision,source,profile,expected_tool_sha256,output`. The allowed complete profiles are in HG31; canonical hashing and the PNG, resource and path limits stay unchanged.

The finding `picross-background-derivation-v2` has exactly the previous v1 finding fields plus `producer`. `producer` is exactly `{commit,dirty}`: the full actual Git HEAD SHA and a boolean for the actual working tree (including untracked files), determined at the start of the call before any own lock, staging or output writes. This origin belongs to the finding, not to H(tool). Later Git status changes, especially from own work files, are no change of render identity. The dirty status is determined without extra path exceptions; real input or target changes and render source changes are still rejected at their independent fresh file and byte limits.

v2 `tool` has exactly `id,versions,modules`, ID `picross-background-2`. `versions` has exactly `python,pillow,zlib,littlecms`; Pillow stays 12.3.0. `modules` is the sorted unique list of exactly two `{file,sha256}` rows: `tools/puzzle_production/background_render.py` and `tools/puzzle_production/image_normalization.py`. The first holds the strict PNG check, geometry, alpha handling, pixel findings and PNG encoding, the second the actual colour and EXIF normalization. No diagnosis, Git, CLI, I/O or orchestration modules in the image identity core. Loaded render sources and their physical file identities must match before and after the call; merely hashing current files is not enough. Profile, codecs and render sources change the identity; pure diagnosis or Git changes do not.

`describe`/`describe(generation=2)` returns profile and tool with hashes and `producer`; `describe --generation 1` / `describe(generation=1)` describes v1 explicitly. The request dispatches derive/verify without guessing the generation. v1 keeps its exact fields, nine modules, tool ID and previous reproduction rules. The qualified selected exception from #645 is not extended; it applies neither to none nor to production. Request, tool and finding generation must match.

Verify reproduces the image and the whole original finding including the original origin. An identical v2 reuse also keeps the original finding bytes; it checks sources, targets and the current implementation freshly, without overwriting. Foreign, missing or partial targets stay errors. Catalog, receipt, package, finalizer and offline readers dispatch both closed forms. Export v6, record and registry forms and historical original bytes do not change.

## 5. Package binding and ordinary final acceptance

Scope: historical package and approval generations whose actual contract uses `picross-editorial-approval-v2`. Current first integration per §10.

The handoff and inventory of a presented package stay unchanged. The later decision and derivation live outside; the outer record carries the current refs and the effective status checked from them. This also works when the original handoff still contains `raster_ready` with an open image choice. The new reader generation must output the original status and the outer current finding separately, instead of presenting the original as sealed complete after the fact.

The closed final form for 0.7.0 is **`picross-editorial-approval-v2`**. It contains exactly all fields of the previous v1 approval from [ZA-1](ZA1_ADAPTER.md), unchanged in type and semantics: `format,actor,timestamp_utc,statement,puzzle_id,revision,handoff_sha256,inventory_sha256,selection,test_only`. Only `format` becomes v2. `selection` stays exactly `{variant,matrix_hash,logic_hash,reveal}` with the previous candidate and canonical matrix/logic binding; `reveal` exactly `{file,sha256}`. These two fields are additionally mandatory:

| Field | Closed binding |
| --- | --- |
| `original_zip_sha256` | `SHA` of the unchanged actually selected original ZIP, in addition to handoff/inventory. |
| `background` | Exactly `{manifest:StoredRef,decision:StoredRef,derivation:StoredRef,outcome:"selected"\|"none",candidate_id:ID\|null,original:Ref\|null,output:Ref\|null,profile_sha256:SHA}`. The three StoredRefs locate unchanged files per §3.1. For selected, original/candidate/output are exactly the inner values from decision/finding with their explicitly determined roots; for none all three null. No second differing path resolution. |

An early selection stays usable. For a selection bundled later, the ordinary order 4 names the actually presented raster package, the isolated background file/revision or `none`, and the agreed profile. The AI computes hashes, records the actual statement in decision and final acceptance and may complete the agreed deterministic derivation. The final v2 approval is written only after its successful check with the actual output and finding hashes; actor and time stay the real earlier owner act. This binds its explicitly agreed mechanical derivation, not later creatively changed unknown bytes. **No resealing of the original package, no second confirmation prompt, no book acceptance.**

If an unambiguous final statement for the actually chosen raster or the image choice is missing, exactly this decision stays open. A selection with a correction wish approves no still unknown correction. Still missing derivation, rights or adapter capability may continue as technical work or blocker; an existing statement is never output as a successful integration. The v2 approval replaces no manual authorizations, palette exception, category/difficulty binding or integration authority.

Handoff, outer record and final approval belong to the same `puzzle_id` as manifest, decision and finding; all actually present `test_only` fields are identical. The outer record inherits this property immutably from its handoff, without inventing a new field. Real and synthetic production must neither be mixed nor redeclared into each other. For previously optional `test_only` fields, the existing default false applies; this effective value must match too. The package `revision` is deliberately independent of background, image and decision revision; equal revision strings are not required. The concrete selected package revision and original bytes are still fully bound through `PackageBinding`/final acceptance.

## 6. Correction, resume and pure background revision

Domain step-backs and evidence reuse: [Authoring step 3 §4.4](authoring/PUZZLE_AUTHORING_STEP_3.md#44-reparaturen-und-änderungen). Correction of running candidates before the choice: [step 4 §6.3.1](authoring/PUZZLE_AUTHORING_STEP_4.md#631-formatkorrektur-vor-der-bildwahl). Pure later background maintenance: the current §10/PE path.

Technical decision updates:

- A new choice of the same valid template creates a separate decision with an explicit `previous_decision`; dependent derivation and final binding use exactly this choice. Never overwrite old approvals.
- Pure administrative manifest correction: `carried_from` is allowed only with identical chosen original bytes, candidate ID/image revision, `context` and profile. The actual actor, UTC, wording and evidence stay byte-identical. Document the new manifest binding and the reason for the correction; check changed rights separately.
- The acyclic predecessor rule applies to `previous_decision` and `carried_from`; no self or successor reference. Material image changes cannot be carried over this way.
- An agreed deterministic derivation or byte-identical transport grants no new creative approval; check the file, profile and tool binding freshly. Another tool state gets its own derivation binding.
- A resume loads current originals, manifest, decision, rights, finding and approvals. Reachable valid bytes need no new upload; no silent version changes.

## 7. Transport forms without data loss

Unchanged fields are not reinvented: "base" below means the exact documented and executable contract at the commit base named in §1. The deltas given are complete; old generations keep their own closed field sets. Unknown declared formats and new fields in old wrappers are rejected, not removed or hidden as free text. PB-H supports §§7.1–7.2 and the **output** of sheet update v3 per §7.3. HP-I1a adds the outer update per §7.4. Earlier offline sheet sessions and MJ-A/MJ-B UI protocols have no current reader or writer promise here. New background changes follow §11.

### 7.1 Background binding and handoff v3

`BackgroundBinding` is exactly `{manifest:StoredRef,decision:StoredRef|null,derivation:StoredRef|null,history:History}`. This wrapper is no further file format. It holds no freely chosen success flags; state and readiness are computed per §3.4.
- The current decision and derivation match the manifest; a `carried_from` is checked completely per §6. Early phases may leave both null. A derivation without a decision is invalid. A later outer binding may only add open data or update an explicitly superseded decision.
- The `ref` values inside the StoredRefs must match the corresponding inner refs in decision, finding and embedded request. Different `storage`/`root` values locate the same bound bytes; they do not change their identity.
- Before the choice and for rejected, `derivation` is null. For selected/none it may be null until the successful HP-W2 run; readiness needs the valid matching finding.

**Handoff v3** contains exactly the previous handoff v2 fields per Authoring §6.2 and the closed `HANDOFF_KEYS`/phase contract in [authoring_build_contract.py](../../tools/puzzle_production/authoring_build_contract.py), with `format="picross-authoring-handoff-v3"`, `rulebook.version="0.7.0"`, the actually matching snapshot and the extra mandatory field `background: BackgroundBinding`.
- The existing optional fields and their null/type rules stay; no background extension under `editorial`. `state` and the two new gates follow §2.
- `gate_evidence` gets the same two keys, each `Path|null` relative to the original ZIP root like the previous gate evidence. With `pass`, `background_choice` points to exactly the bound decision file and `background_asset` to the derivation finding: each `StoredRef.root` plus `StoredRef.ref.file`, where root `.` adds no extra path part. Otherwise the value is null. Later outer findings are in `BackgroundBinding`; they never rewrite these original gates and evidence paths.
- Existing image, motif, candidate, pair, palette and difficulty fields keep their contract. In new sealed candidate handoffs, final acceptance and export stay open; these later statements live outside.

**History of discarded candidates.** Before the choice, all offered originals must really be saved and reachable. After the choice, current raster packages may contain only the chosen source, needed evidence and derivation. `history` is then mandatory for candidate files still declared in the manifest but only discarded: it names the earlier saved identical template revision. Missing active source, decision, rights/check evidence or derivation must never be replaced through it. The reader distinguishes the active required reference set from historical discarded alternatives; no empty or defective declared active file is declared historical. A local transport without a reachable saved earlier state keeps all offered files. PB-H receives this context only as the optional API parameter `history_repo` or `--history-repo <checkout>`. The reader reads the exact Git revision from `history` that already exists locally; no fetch, checkout, write access or guessing of a work root. This is no further build order field. A required omission without provable local context is an error; active sources or evidence can never be replaced by it.

### 7.2 Outer record v2, inventory and builder

Record v2 is the full previous PB-A record from [authoring_builder.record_for](../../tools/puzzle_production/authoring_builder.py), with `format="picross-authoring-record-v2"` and additionally `background: BackgroundBinding`. Existing fields stay: `puzzle_id,revision,state,category_id,build_request_sha256,repo_commit,document_revision,rulebook,package,handoff,inventory_sha256,final_editorial_approval,width,height,mode,used_colors,difficulty,verification,blockers,next_action,next_step,integration,source_commit,pr,reveal,motif,reveal_options,parameters`. Their types and null conditions follow PB-A unchanged; for 0.7.0, `final_editorial_approval` binds the v2 approval. `state` is the checked effective state per §2; the original handoff is not changed by it. `verification` may only report actually performed checks with their scope. The Git backup commit stays separate from the tool/source commit read.

Inventory **`picross-authoring-file-inventory-v1`** and work index **`picross-authoring-index-v1`** stay unchanged. File/SHA/byte entries are enough for new background files; the index still points only to the record path per ID/revision. Self-references stay excluded. The partial-copy contract `picross-authoring-derivation-v1` also stays unchanged; it is no background derivation and allows no resealing.

**Build request v2.** PB-H uses **`picross-authoring-build-request-v2`**: the same eight top-level keys and types as v1, but handoff v3/0.7.0 and new phase and reference checks.
- The closed `external` set stays unchanged; for 0.7.0, `approval.json` holds the final v2 approval.
- New background files come in through the existing `files` list. Their package paths keep the explicitly chosen work roots and all inner ref paths; finding and PNG keep their shared parent folder. No own normalizer and no renaming to fixed sidecar alias names.
- Early background decisions may be saved in early handoffs independently of the final ZA-1 gate. `approval.json` as final approval stays bound to fully checked content readiness.
- Later outer record maintenance binds sidecars per §3.1/5/7.1, changes no original package bytes and is no new `build` sealing; its safe writer is HP-I1a per §7.4. PB-H creates or dates no final approval and never rebinds existing statements to new bytes; it only reads an already matching `approval.json` v2.

At `raster_ready` and `content_ready`, the **written ZIP** is checked freshly and read-only through the existing package and target adapter checks. `raster_ready` requires all previous 0.6.0 content guarantees; only background readiness and final acceptance may be open. `content_ready` additionally requires a valid background choice, settled rights, concrete Q-HG verdicts and an asset or null finding freshly checked with HP-W2. The check raises no product status on its own and releases no new background input for old v5 exports or registration writers. A nested bound background `derivation.json` is allowed; the authoring partial copy in the root, ZIP nesting and resealing stay excluded. Path and file hashes and inner ref paths stay unchanged; only outer `StoredRef` roots locate transported bytes.

**`picross-authoring-build-result-v2`** keeps exactly the previous success wrapper `format,status,directory,indexed,record,sheet,files` and the previous error wrapper `format,status,message,remaining,next_action`; `record` is v2 and `sheet` v3. This changed nested semantics justifies the version increase. Old build orders/results v1 stay 0.6.0/PB-A; no blanket increase of the unchanged RP/proof/inventory/index formats.

### 7.3 Sheet update v3 output still produced

Scope: only the PB-H/0.7 output still produced by `authoring_builder.sheet_from_record`. New 0.8 work uses the current projection per [PW-B](../tools/PW_B_CONTRACT.md). The base keys of `picross-cheatsheet-update-v3` equal the v2 output unchanged (the keys are German data keys):

```text
format,Motiv,Rasterbreite,Rasterhöhe,Größenvorgabe,Rätselmodus,Farbanzahl,
Farbvorgabe,Verwendete Farben,Rätsel-ID,Paketrevision,Paketpfad,Abschlussbild,
Abschlussbild-Optionen,Rastervariante,Raster-Optionen,Motivvorlage,
Parameterkorridor,Inventar-SHA-256,Quellbranch / Commit,PR,Produktionsstatus,
Nächster Schritt
```

Their actual phase-dependent values follow the checked record and the [build core](../../tools/puzzle_production/authoring_builder.py), without creating a selection, approval or Git backup. v3 adds exactly:

| Key | Type / meaning |
| --- | --- |
| `Hintergrunddaten` | `BackgroundBinding\|null`; null only before a new background work is created or for an actually old input, never as `none`. |
| `Hintergrundstatus` | `pending\|offered\|rejected\|selected\|none\|legacy`, or null before mapping. Legacy only under the old input contract. Must match the actually checked binding; the sheet itself claims no byte check. |
| `Hintergrund-Optionen` | 0–20 entries, each exactly `{ID,Beschreibung,Datei,SHA-256,Bildrevision}`; types `ID,Text,Path,SHA,Revision`, matching the bound manifest. |
| `Hintergrundauswahl` | Candidate ID, `none` or null. `none` is reserved and no allowed candidate ID. This is form intent, not an invented actual decision. |

For a **produced update v3**, exactly these combinations are allowed:

| Status | Binding and options | Selection in the update |
| --- | --- | --- |
| null | `Hintergrunddaten=null`, options `[]`; new work not yet mapped. | null |
| `legacy` | `Hintergrunddaten=null`, options `[]`; derived from an actually valid old input. | null |
| `pending` | Binding present, decision/derivation null, manifest presentation pending; options `[]`. | null |
| `offered` | Binding present, decision/derivation null, manifest presentation offered; complete options. | null |
| `rejected` | Binding with a current rejected decision, derivation null; options per manifest presentation. | null |
| `selected` | Binding with a current selected decision, derivation matching or still null; complete options. | Exactly its candidate ID |
| `none` | Binding with a current none decision, derivation matching or still null; options per manifest presentation. | `none` |

"Complete options" is exactly the ordered projection of all candidates of the bound offered manifest: `ID=id`, `Beschreibung=description`, `Datei=original.file`, `SHA-256=original.sha256`, `Bildrevision=revision`. `Datei` is relative to the bound manifest work root; no other file root. With pending presentation always `[]`, even with candidates already partly saved. Saved discarded options can be reachable through `history` per §7.1; showing them claims no locally present bytes. A changed choice needs the actual originals reachable again, without downloading or regenerating them automatically.

The earlier session v5 / order v4, MJ-A multi-job and MJ-B adoption protocols are fully at the [fixed predecessor state §§7.3–7.6](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_BACKGROUNDS.md#73-sheet-update-v3-sitzung-v5-und-auftrag-v4). This historical description promises no current UI importer, session writer, adoption path or recovery reader. An old form intent is no current actual decision; the current selection follows Authoring.

### 7.4 HP-I1a: safe outer update

The finalizer consumes decisions, HP-W2 findings and, if any, final approval v2 that were actually recorded before. It creates no human actors, times or statements. A valid early selection stays usable; a choice declared only on the sealed package binds `presented_package`. `none` needs the actual statement, the HP-W2 null finding and, for an early waiver, the evidence for the differing candidate count. The outer manifest stays exactly the same sealed manifest identity; new material image work belongs in a regular new revision.

```text
python -m tools.puzzle_production.authoring_builder finalize-background --request <request.json> --source-root <new-files> --output-root <authoring-root> [--history-repo <checkout>]
```

API: `finalize_background(request, source_root, output_root, *, history_repo=None)`. For repository work, `output_root` is the checkout root; for local work, the existing authoring root. `history_repo` is used only read-only; no fetch or checkout. The closed order **`picross-authoring-finalize-request-v1`** holds exactly:

| Key | Type / meaning |
| --- | --- |
| `format` | Exactly `picross-authoring-finalize-request-v1`. |
| `record` | `Ref` relative to the target root to the expected existing record v2. Hash and byte count protect against a record changed in the meantime. The original identity comes from its fully checked record/ZIP. |
| `sidecar_root` | A new safe relative folder inside the same authoring revision, outside package, runtime and Git paths. All new outer files live under it; existing unchanged outer refs are read explicitly at the target. |
| `background` | The complete `BackgroundBinding={manifest,decision,derivation,history}`. Only added data or an explicitly proven successor decision are allowed; no other manifest or puzzle identity. |
| `authorizations` | Exactly `approval.json`, `manual-authorization.json`, `owner-override.json`, `palette-exception.json`, each `Ref\|null` relative to the target root. Null grants nothing and must not silently remove an already valid bound authorization. |
| `files` | An ordered unique list of `Ref` for exactly the new outer payload files; the same relative paths under `source_root` and `output_root`. Separate roots, no globs or renames. |

Original ZIP, byte-identical handoff copy, inventory, original gates, rulebook and logic proofs stay unchanged. Index v1 still points to the same record and is not written. Record v2 and sheet update v3 keep their closed wrappers; `verification` describes the actually fresh check, `state` its effective state, at most `raster_ready|content_ready|editorially_approved`. The integration blocker stays. A new unsaved update invents neither `source_commit` nor `pr`.

Inside the actual check report, `verification.authorizations` stores exactly the four checked request refs or null as the physical target root location for later updates. This adds no approval semantics and no record top-level field. Existing data is rechecked with its actual bytes. For earlier PB-H records without these check details, only their explicitly defined previous authorization locations apply; no search for matching files and no takeover of mere success flags. The unchanged read-only content report stays a check report; the extra writer locations belong to the stored record.

**Writer.** The writer uses the same authoring OS lock as `build`: `.git/authoring-builder.lock`, or locally `.authoring-builder.lock`. Build a completely new sidecar folder in an own marked stage, check sources, record expectation, references and written bytes freshly, then publish the whole folder without replacing. **Switch the record atomically last** to the checked after state. No index change or catalog journal.

For resume, the folder contains `operation.json` in format **`picross-authoring-finalization-v1`** with exactly `format,request_sha256,record,before,after,files`: `request_sha256=H(request)`, `record` a safe target root path, `before` and `after` each a `Ref` relative to the sidecar folder to the byte-exact `record.before.json`/`record.after.json`. `files` holds exactly the payload refs relative to the sidecar folder, without self-reference or the separately bound records. These three internal names are reserved against order payload. A supplied HP-W2 finding lives in an **own subfolder** with its exact previous file set; `sidecar_root` must not itself be a finding folder. This operational authoring data stays until the later regular closure and forms no permanent technical archive.

No new active references arise before the sidecar publication. Between the complete sidecar folder and the record switch, a clearly named complete unreferenced remnant may stay; the same request checks it freshly and continues. After the record commit, the same request recognizes the real byte/mtime no-op through the request/before/after binding, even though the record no longer has the old expected hash. Check times are not rewritten. Foreign or changed record or sidecar bytes are conflicts; no lock deletion, blanket directory deletion or automatic choice of another target.

**`picross-authoring-finalize-result-v1`** contains on success exactly `format,status,record,sheet,operation`: status `updated|reused`, the actual record and sheet update, `operation:Ref` relative to the target root. On error exactly `format,status,message,remaining,next_action`, status `invalid_input|conflict|aborted|technical_error`, the actual remnant path or null and no partial success results. Exit 0/2/4/5 means success, input/conflict, abort or technical error; stdout holds exactly one JSON object. No Git write operation, commit, branch switch, fetch or push; the intended read-only Git checks stay allowed.

## 8. Historical introduction

The completed HP-W1/W2, PB-H, HP-I, MJ and BA introduction states, writer and reader packages and the activation orders open at the time are bound at the [predecessor state §8](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_BACKGROUNDS.md#8-konkrete-einführung-und-reader-writermatrix). Their closed data forms stay in the explicitly named sections of this document or their domain contracts. A version string must not switch off existing proof, palette, rights and approval gates. No old export becomes the current input by renaming.

## 9. Retention and closure

Current saving during selection and the actual production closure follow [Authoring §§6–7](authoring/PUZZLE_AUTHORING.md#6-dateien-übergabe-und-wiederaufnahme) and [step 5 §9](authoring/PUZZLE_AUTHORING_STEP_5.md#9-produktionsabschluss-und-bereinigung). Active payload and rights stay; a completed production needs no permanent candidate archive. Never remove still open or newer work. Never rewrite historical approvals, and never rebuild a cleaned-up raster production for an image change.

Keep no generation, failed-attempt or correction log once the current result exists. Open current blockers stay in the record.

The earlier synthetic contract cases and complete form examples are available at the [predecessor state §9](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_BACKGROUNDS.md#9-aufbewahrung-abschluss-und-vertragsfälle); they are no executed production evidence or current orders.

## 10. HP-I1b1: first registration and compact production closure

Current first integration and recovery follow only [RI](PUZZLE_INTEGRATION.md) and [ZA-1](ZA1_ADAPTER.md). `picross-integration-input-v1` binds the actual current content, identity, live bytes, rights and explicit decision. No extra production archive, producer or rulebook allowlist.

Distinguish an imageless choice from a chosen asset per the current input. Missing or defective files replace no decision. Chosen images meet their explicitly bound HG31 profile contract. A historical background order or sheet status is not taken over as current input.

Current image, raster and metadata changes are own operations per [PE §13](../tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung). The image writer uses the immutable checked image plan and its journal and raises only the affected image revision. An identical repetition keeps bytes, revisions and mtimes.

## 11. HP-I1b2: standalone background change

A standalone background change uses the targeted image contract from [PE §13](../tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung) and the current sources per §10. Production and the actual image choice follow [Authoring step 4](authoring/PUZZLE_AUTHORING_STEP_4.md); saving and revision-exact closure follow [step 5 §9](authoring/PUZZLE_AUTHORING_STEP_5.md#9-produktionsabschluss-und-bereinigung). Keep unchanged raster, proof and difficulty bindings; never rebuild an earlier raster production.

The old HP-I1b2 requests, plans and journals are kept as origin at the [fixed predecessor state §11](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_BACKGROUNDS.md#11-hp-i1b2--eigenständiger-hintergrundwechsel). They justify no current reader, writer or recovery path. Current resume and recovery follow only the PE/RI contract actually used; old data is not relabelled.

## 12. HP-I1c: current raster/reveal binding

Current path: §10 and PE. Raster/reveal rebinding and background revision are different operations; keep independent valid bindings per those contracts.

## 13. HP-I2: runtime, display and visit

[VIS-A / #728](https://github.com/venomenon328/picross/issues/728) extends §§13.2–13.3 as approved target: visibility across the whole puzzle visit and limited asynchronous readiness before the first target capture. At visit start, the runtime sets a shared deadline of 750 ms. It allows several asynchronous frames for loading and expiring old requests and limits the extra delay to less than one second.

Contract before consuming code, 2026-11-10, [HP-I2-K01–K12 and test plan](https://github.com/venomenon328/picross/issues/561#issuecomment-6770077470), base `main@964cfe2422a45871961760e65dcd863fe68ee5e0`. Reader, import, on-demand loading and display form one shared path. This contract grants neither image/puzzle production nor merge approval; actual delivery, checks and independent acceptance are proven at the concrete product head in the PR. The existing work, export, source, receipt and transaction forms from §§3–12 stay closed and unchanged.

### 13.1 Runtime input and error limit

The historical background sub-contract was introduced with `picross-runtime-registry-v6`; runtime v7/v8 keep this background semantics with the later `standard` extension from §14. RI/PE hold the respective full registry form. Older v2–v5 forms keep their own field sets and mean legacy without a background field; new sources are not relabelled into these forms.

For v6, `status,image_revision,asset` must be complete and free of contradiction: legacy has both nulls, none a positive technical image revision and asset null, selected a positive technical image revision and exactly the ref to `art/backgrounds/<id>.png`. The ID, path, SHA, byte and revision limits from §§3.1 and 10 also apply in the Godot reader. Unknown or extra fields, wrong types, disallowed null combinations and alias paths are catalog errors. A missing or undecodable file with an otherwise valid selected entry is, in contrast, a diagnosable load error: the decoration is left out for the affected visit; stored status and logic/save data stay unchanged. No error is output as none/legacy or a category substitute.

The PNG refs bind the unchanged source bytes. The production/build check compares their real size and hashes before the engine import. The runtime loader reads the Texture2D imported or exported for it, not production or approval documents. Import parameters, the remapped resource, the size of the actually bound HG31 profile and mipmaps are checked separately. A source PNG hash is no hash of compressed engine bytes; raw PNG availability in the PCK is not assumed and not forced by an extra raw image copy.

### 13.2 Shared paper-bound area

In the puzzle view, selected replaces the category drawing with exactly the chosen complete canvas of its HG31 profile; none removes the drawing without a null texture. Legacy keeps the previous category pilot including its previous rules. Help, catalog and settings stay unchanged.

Work display, running completion presentation and stable completion in image or raster view belong to the same puzzle visit. A background drawing admitted for this visit stays visible, paper-bound, in all these states. Its visibility does not depend on the visibility of the editable work display. Completion, image/raster switching and mere reflow start neither a new visit nor a new image request.

This also applies when opening an already solved puzzle from the catalog. `none` stays without a drawing; `standard` and legacy keep their responsible selection and geometry rules. The completion state alone is no reason to hide. A failed `selected` still gets no category substitute.

The new canvas uses, for every puzzle, the same proportional fit into a shared area in the lower visible paper region, the same fold/edge distance and the bottom-centre anchor. No per-ID offsets, crops, masks or other position metadata. Variant A draws the same base display also behind raster and row/column clues. Zoom changes neither anchor, opacity nor image admission and starts no further load. The old RAND-P1 hiding rules apply only to its legacy drawings.

The layer lives in the real page/capture hierarchy, stays passive and gets no mouse, focus or scroll route. Raster, clues, tools, messages and the existing 44/55 px hit areas keep their geometry. No whole-image fading, B1/B2/C menu, clue font or contrast rework or hidden functional layout compensation belongs to this connection.

### 13.3 Visit, publication point and bounded resources

A visit starts with the actual preparation of a target puzzle and binds at least ID, active technical image revision and a monotonic visit/transition generation. Repeated `open_puzzle()` during preparation and settlement of the same target visit stays idempotent: no new generation and no second request. An actual return after leaving starts a new visit, also for the same ID. A new image state of the same ID is also a different binding; the same resource path must not install an old Godot cache entry as a new revision.

**Concrete connection points:** `game/book/content.gd` owns the monotonic visit token. `begin_background_visit()` increments it and calls `puzzle_background.begin_visit(entry, token)` with the current checked entry. `publish_background_visit()` calls `publish(token)`, `leave_background_visit()` calls `leave()`. The background component processes its bounded load results with `PROCESS_MODE_ALWAYS`, even when the content parent's processing is disabled during the transition; this grants no input route. Its visibility follows the whole puzzle visit per §13.2; hiding the editable work display does not hide the background.

`book.request_open()` starts the visit after a successful `activate()` and before `_begin()`. Before the first visible publication of the target page, a time-limited asynchronous preparation is allowed for `selected`. A valid result is taken over after a full binding check; an actual load error or the end of the documented preparation deadline leads to a diagnosed omission. Forced target stabilization follows the precedence rule defined below. The mere absence of the texture in the first preparation frame is no reason to omit.

The deadline is finite and applies to the whole current preparation attempt, including any still expiring stale request. Internal repetitions do not restart it. Successful provision, error, abort or supersession end the preparation immediately. No synchronous image decoding, blocking wait loop or unbounded extension. The previous source stays consistent until the prepared handover; no extra loading screen. The concrete deadline budget is named in the implementation and proven on the cold first target visit.

The publication decision happens exactly once before the first visible target capture. Preparation and settlement use the same visit. `content.open_puzzle()` must not fix a still preparing visit as omitted merely by being called. A missing visit binding is established regularly before publication; this path is subject to the same limited preparation.

Forced target stabilization per the book interruption contract takes precedence over further load readiness, especially on Escape during the information return and on resize, UI change or focus loss during preparation. An already published decision stays. Before publication, a completely ready and correctly bound image is used; otherwise it is omitted for this visit with its own stabilization diagnosis. No new waiting deadline and no later pop-in. This exception path is no regular opening path and must not bypass readiness on a normal cold open. An abort back to the source catalog, in contrast, leaves the target visit and invalidates its results.

`present_album()` ends the visit. `information_routes.present(settings/help)` ends it after the source capture and before the information target; its limited old page capture stays assigned to the existing transition. `information_routes.request_return()` starts a new visit for work/ending before `_begin()`. The actual movement durations per BOOK_INTEGRATION stay unchanged; required readiness belongs to preparation, not to movement time.

| Event / state | Binding effect |
| --- | --- |
| Preparing a target visit | Invalidate the old visit, create the new ID/revision/visit binding and request selected early. Standard/legacy/none need no new image request. For selected, account for the limited asynchronous readiness before the first target publication; input and abort follow the existing transition contract. |
| Result before publication | Provide only a fully valid texture matching the current complete binding. Never install wrong, stale or defective results. |
| First visible publication of the target page | Fix the same visit once before the first visible target capture: a valid texture fully provided within the preparation is visible; on an actual error, deadline end or forced target stabilization without readiness it is omitted with a diagnosis. Target capture and later direct display use this identical decision. |
| Settlement of the same target visit | Keep exactly the already fixed choice across work, completion presentation, stable image and completion raster; repeat neither request nor publication decision. |
| Late result | After a fixed omission, never show it. No visible pop-in; try again at the earliest at a new actual visit. |
| Leaving, information switch or abort that leaves the target visit | Invalidate the visit, release own texture/request references and discard later results. Release existing time-limited transition captures after their settlement/abort end. |

The fixed visit view and all visible transition captures must show the same decision. A→B→A, return, abort and revision change are handled through the complete binding, not by path or ID alone. A diagnosis distinguishes ready, omitted for time, omitted under forced stabilization and failed; it is no new persistent production status or player choice dialogue.

There is at most one current active request and one already running stale request. On further switches, only the newest target wish stays noted; no growing queue or history cache. Non-cancellable engine work may finish within limits, but its result is no longer publishable. No stock-wide preload/prefetch list. Own references and running operations are the observable limit; immediate return of all engine, GPU or allocator bytes is not claimed.

The native load adapter uses the stricter concrete limit **one running engine job plus only the metadata of the newest target wish**. If the running job becomes stale, no further one starts in parallel; only after it finishes may the currently noted wish begin, provided its visit is still before publication. This is no cache of finished textures.

The previous non-threaded web export profile stays. The load/omit path must work on demand with it, without a new COOP/COEP/hosting duty or unchecked thread requirement. Permanently omitting all selected images on the web is no working web support. Local on-demand loading does not change the shared initial PCK download and is no network streaming.

**Concrete web adapter.** Lossless import compression (mode 0) and mipmaps stay the same as native. `JavaScriptBridge` starts at most one ordinary blob worker, without `SharedArrayBuffer` or a COOP/COEP requirement. It receives only the bytes of the import remap (`.ctex`) bound in the player package, no paths or files from production sources. The adapter checks the firmly bound Godot `GST2`/version 1 container and the limits of its PNG/WebP mipmap blocks before processing. The worker decodes them asynchronously with `createImageBitmap` and `OffscreenCanvas` and returns a packed RGBA mipmap `ArrayBuffer`. The main thread takes over only the limited byte transfer and the `Texture2D` upload; no synchronous web `ResourceLoader` loading, image decoding or waiting for the worker. An external companion file `game/web/background_loader.js` must be provably contained in the web export.

The web adapter keeps the same complete visit binding and the same one-time publication decision. A stale worker is ended and its references released; no history cache and no growing queue. Missing browser APIs, invalid import containers or failed decoding lead to the diagnosed omission of this visit; that is no blanket web exclusion for selected. Reading the bound import bytes, the limited transfer and the upload of the texture of its bound HG31 profile with mipmaps stay real main-thread work; no guarantee for the whole frame duration is claimed. Cheap Node mechanism checks and the actual web PCK check source binding and delivery but replace no executed browser interaction. Without such a run, HP-I2 claims no browser acceptance either.

### 13.4 Profile import and player export in isolated copies

The active `background_assets` source namespace contains only its bound PNG/TXT files. The import reads `background` in the single record, compares the decision with the runtime row and checks the selected PNG and notice bytes. The technical `.png.import` files are created in the isolated build copy.

A shared import preparer works only in own isolated Godot/native/Windows/web copies. It receives the PNG2304 bytes and sets lossless texture compression (`compress/mode=0`), mipmaps (`mipmaps/generate=true`), no alpha border change or premultiplication (`process/fix_alpha_border=false`, `process/premult_alpha=false`), no size limit (`process/size_limit=0`) and no 3D profile detection (`detect_3d/compress_to=0`). Matching mipmap filtering belongs to the renderer. The preparer creates technical by-products only there. No individual retouching or size decision. A direct editor import in the writing content checkout is no new supported production path; the tool guide describes the isolated entry.

Regression copies take over no growing collection of real backgrounds; they use only small fixed synthetic selected/none/standard cases. Before a regular player export, restore the real active resources consistent with the current runtime catalog and remove synthetic files and their import remnants completely. Windows and web PCK carry only active selected textures, required notices and compact runtime data. Candidates, production originals, approval documents and check programs stay excluded. Export existing or format-required background TXT files; the allowed absence for compact sources described at the top stays.

Source bytes, import bytes, the respective PCK growth and decoded image/mipmap bytes are separate measurements of the same limited sample. No series guarantee or new hard size/runtime gate. An actual Windows/web export proves its delivery and the checked PCK, not a Windows start or executed browser interaction. Technical copies and by-products end after their check; needed review originals follow the time-limited package plan.

### 13.5 Capability and activation

Capability bytes are a source binding; changes make older plans bound to them stale. A flag change legitimizes no unknown sources or open journals. Keep existing recovery locks; never bypass them by reinterpreting or deleting a journal. The closed capability v1/v2 domains are under HG31. An existing invalid capability stays an error.

The technical capability is delivered; new production follows Authoring 0.8.0. The earlier HP-I2 introduction acceptance and activation states of the time are in the responsible issue/PR; no new pre-merge acceptance per image series. A real image decision and technical runtime/import evidence stay separate statements.

### 13.6 Development and content work

Technical further development checks its actual diff per the current package plan. Never derive a permanent book, screenshot or browser full suite from historical introduction evidence. Content production follows the isolated review and selection per Authoring; no candidate test import or extra personal book acceptance per puzzle.

## 14. Finished import and current editor route

### 14.1 Unchanged finished PNGs

The two closed finished-import IDs, their exact geometries and allowed colour types are only under [HG31](#hg31-two-closed-image-profiles). Both inputs require at most 32 MiB, a non-animated fully decodable PNG, already correct orientation, sRGB compatibility and at least one fully transparent and one visible pixel.

The reader checks framing and full decoding independently. Existing sRGB intents must be 0–3; an existing gamma must lie within 0.0001 of 0.45455. Existing chromaticity may differ per component by at most 0.00002 from `[0.3127,0.3290,0.6400,0.3300,0.3000,0.6000,0.1500,0.0600]`. An existing ICC profile must not be empty; the independent normalization must change neither pixel values, orientation nor original bytes. These checks match the current [`editor_image_input.validate_background`](../../tools/puzzle_production/editor_image_input.py).

Source bytes are imported without scaling, colour conversion or re-encoding. No HP-W2 derivation object and no new HP-W2 codec/module profile results. An invalid input fails; the import check does not repair it.

### 14.2 Isolated engine import

Import preparation follows only the settings from §13.4. In the actual import of the 4:1 form, greyscale with transparency (PNG type 0) and grey-alpha (type 4) are checked as LA8, RGB/palette/RGBA (types 2/3/6) as RGBA8. The 3:1 form requires RGBA8. The RGBA8 check of an HP-W2 derivation output stays under both profiles. The size of the bound profile, actual alpha and complete mipmaps stay mandatory. Source check, real Godot import and PCK decoding are separate evidence. No import sidecars in the active content checkout and no claimed browser or Windows GUI acceptance from a mere file check.

### 14.3 Current maintenance and historical origin

Selection, transaction, rights and counters follow [PE §13](../tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung). Current sources, runtime projection and integration/recovery inputs follow [RI-ONE](PUZZLE_INTEGRATION_SINGLE_PATH.md). The background states are owned by [PE §4.2](../tools/PUZZLE_EDITOR.md#42-drei-verständliche-hintergrundzustände) and RI-ONE; this section defines no second editor or registry norm.

The earlier PE-A2 source v5, adoption, editor request, journal, T8/K8/C8 and receipt forms are fully kept at the [fixed predecessor state §14](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_BACKGROUNDS.md#14-pe-a2--fertigimport-und-ausdrückliche-aktuelle-präferenz). That is origin evidence, no promise of a current reader, writer or recovery path. Never relabel old sources and approvals into current forms or rebuild them for a new integration.
