# PW-B: current production state

**Generation boundary.** [Four-step cards](../production/authoring/RASTER_OFFERS.md) apply only to `pw-raster/v2`. The five-step operations below retain their original meanings. The PW reader verifies v5 originals and qualification before displaying v2 offers. New regular PW orders bind v2 only at receipt activation or [direct start](PRODUCTION_GIT_WORKSPACE.md#entry-and-resume) before image generation. Local copy grants no authority. Resume with the original flow and limits. Stop on a mismatched client or worker and resume with the pinned generation.

Document ID: `authoring-current`
Status: `active`
Updated: 2026-11-17 · [PROD-SLIM / #700](https://github.com/venomenon328/picross/issues/700)

**Asset origin (v4).** The approved target for separate asset origin and write areas is in [PW-ISOLATION](PRODUCTION_ISOLATION.md); package A adds the closed v4 forms from its §4.4. An external draft takes repository, numeric ID and anchor from the bound role; the published record adds the concrete release ID. Hydration keeps repository identity and anchor. The rolled-out writer creates regular production drafts as v5 with `current_authoring.new_draft()` before image files are added. Builder, preflight and publisher check the same versioned origin policy. The isolated fixture path stays v3 and test-only. The controlled fallback and the separate operational introduction are in the [B rollout](PRODUCTION_ISOLATION.md#b-ausrollen-und-neuanlagen-anhalten).

**Qualification.** The builder stores `qualification` in format `picross-candidate-qualification-v1` in the current structured production record. It takes over bound findings of its saved predecessor and measures due sizes and raster results on the originals. A build order supplies the candidates; facts sent along with it are no check source. The separate publisher and the resume use the results saved in the current record after comparing job, inventory and original bytes; published states also need the work ref, release and asset bindings. The record keeps review verdict and actual decision separate.

[PW-IMPORT](PW_IMPORT.md) governs the bound intake of new originals through a synchronized local folder. It uses the builder request defined here and the same current metadata authority. The envelope binds the record hash of the published predecessor; after byte-bound hydration, the writer translates it into the local builder CAS.

## Phases and authority

Authoring 0.8.0 uses exactly one current record per job. The five steps stay final images → motif template → raster offers → context → integration. Creative rules and due decisions are in [Authoring](../production/authoring/PUZZLE_AUTHORING.md), single verdicts in [Quality](../production/PUZZLE_QUALITY.md). A technical check creates no human statement. There is no new personal acceptance loop.

## Closed current form

`content/authoring/<puzzle_id>/current/record.json` is the only current metadata authority. Publication format `picross-authoring-current-v2`, exactly:

`format,work_release,puzzle_id,revision,source_commit,operation,target,title,category_id,state,brief,parameters,assets,rasters,selected,decisions,budgets,blockers,test_only,integration`.

- `work_release` binds the numeric release ID (`id`) and the full cleaned tag target commit (`anchor`), also for an empty offer.
- `revision=current`; Git binds each published state. No package chain.
- ID: `pz-[a-z0-9][a-z0-9-]{0,59}`. `source_commit`: full 40-digit lowercase Git SHA for the current source mapping. No snapshot or historical producer access.
- `operation`: production/background. `target` is null for production; for pure background maintenance it is exactly definition/reveal as active refs and mode=mono|color. Unchanged active rasters need no new proof or difficulty for this. The raster view uses the bound definition and the mode of the active target. Later background maintenance of registered IDs uses the shared editor path.
- `budgets`: exactly limits/used, each with raster_candidates/repair_rounds/image_corrections as whole counters 0–1,000,000. Used stays monotonic; raising a limit needs a real budget decision. Only the current budget use, no attempt list or internal history.
- `title`: 1–128 characters; `brief`: 1–16384; other texts 1–4096; no NUL. `category_id` per the category contract, null while the mapping is open.
- `parameters`: exactly `proposed,approved`, each a list of at most eight valid existing raster parameter objects: the simple legacy form, `picross-raster-parameters-v1` or, for new production, `picross-raster-parameters-v2` ([#1054](https://github.com/venomenon328/picross/issues/1054), [form](../../tools/puzzle_production/README.md#raster-corridor-v2-automatic-crop-and-trim)). With v2 a raster matches when exact axes are equal and the other axes stay at most at their maximum; the minimum binds only the import.
  - Early proposals with exactly one foreground colour may leave the mode open; fixing the parameters then yields mono. Explicit color plus 1 is a contradiction.
  - Approved needs the explicit mode and an actual motif/parameter decision.
  - Several objects are complete alternatives: a raster must satisfy at least one whole matching option. Its explicit checked mode must belong to such an option; without a checked mode, a unique mode is needed. Fields of different options must never be mixed.
- `assets`: at most 100 objects `id,role,label,file,rights,review`. Unique ID per `[A-Za-z0-9][A-Za-z0-9_-]{0,63}`; role reveal/motif/background/input; label 1–512 characters; file is a ref. `rights`: null while clarification is open, otherwise exactly `author,usage_basis,source,changes` with actual information. `review`: criterion ID → verdict.
- `rasters`: at most 20 objects `id,label,definition,proof,difficulty,preview,review,exceptions`.
  - Definition and preview are refs. Proof and difficulty stay explicitly null for unchecked review drafts; qualified offers need all four refs to current payload; no import or repair tree.
  - Definition and proof must use the same final runtime colour semantics. Preview and label follow the view contract below. Difficulty is the existing checked finding.
  - `exceptions` is the current RI-ONE list of concrete frame/palette exceptions with statement and evidence.
- Verdict: exactly `result,accepted,reason,method,actor,timestamp_utc`; result erfüllt/Warnung/nicht erfüllt/nicht geprüft (fulfilled/warning/not fulfilled/not checked), accepted bool. Negative and unchecked findings stay distinguishable. Acceptance needs the concrete real decision; hard criteria cannot be cured editorially.
- `selected`: exactly `reveal,motif,raster,background`, each an ID or null; background also none/standard. Null means open. Every set selection needs a valid decision of the same scope already before compaction; the unchanged active reveal reference of a background job needs no new image choice. Offers stay reachable until the decision; afterwards only chosen files and still needed inputs stay.
- The local final action captures missing statements for background, final and integration. Valid existing statements and finding handlings keep their content binding. The local operation order `pw-local-final-v1` also binds the structured scope `draft` or `integrate`, actor and UTC time to the concrete step 5 request; the origin commit contains this order for independent read-back.
- `decisions`: at most eight objects `scope,binding,actor,timestamp_utc,statement`, with exactly one still valid real statement per scope. Scope reveal/motif/raster/background/final/integration/budget; binding is H of the current semantic selection scope per `current_authoring.binding`. UTC explicitly Z/+00:00; a check time not handed down stays null in the verdict. No separate copied statement, prompt or correction file. An actual content change invalidates dependent decisions; a pure path or label change of the same bytes keeps creative choices. Final acceptance and integration also bind the current briefing, title/category, rights, review verdicts and technical exceptions.
- `blockers`: at most 64 concrete current texts. `test_only`: bool, immutable scope. `integration`: null or `commit,result` of the actually reached current delivery per RI-ONE; no historical receipt file.

**Active repository reference:** exactly `file,sha256,bytes`: a safe repository-relative POSIX path, 64 lowercase hex characters and the positive actual byte count. Own product resources in the pinned Git tree are allowed. An own work file under `content/authoring/<id>/` has the same three measurement fields and exactly one extra object `asset` with `repository,job,release_id,asset_id`; repository is venomenon328/picross, job the same puzzle ID, and both numeric IDs are positive. The reader checks membership in the own work release, byte count and SHA-256 before domain decoding. No links, hardlinks, reparse points, traversal, Windows device, case or file/folder aliases.

**Limits:** record at most 1 MiB, definition 2 MiB, proof 64 MiB, image 32 MiB, other JSON payload 8 MiB, at most 512 MiB / 2048 active files in total. Depth at most 32; unique keys and finite numbers. No ZIP, rulebook, generator/codec/tool hash archive or inventory as a new mandatory file.

### Internal raster origin v1

[PW-RASTER-A](https://github.com/venomenon328/picross/issues/1397#pw-raster-a) permits an optional `origin` on structured synthetic production rasters in step 3 only. Rows without it keep their prior meaning. Outside an [activated record](#activated-raster-flow-pw-raster-b) these drafts cannot be offered or selected. Their checked detail cards expose the origin. No visual verdict is implied.

| Field | Contract |
| --- | --- |
| format, kind | `pw-raster-origin/v1`, one of `direct`, `sweep`, `correction` |
| option, reveal, context | Zero-based approved v2 alternative, selected reveal identity (id, sha256, bytes), SHA-256 of the canonical job ID, source commit, title, brief, selected rights, reveal and motif decisions and option in that order |
| palette | 1–8 distinct foreground roles `id,rgb` in image design ID order. Cell IDs 1..N follow that role order, 0 is empty. Match definition RGB by numeric ID regardless of entry order. Mono requires ink. |
| protected | One `feature,x,y,value` per approved protected feature in order. Zero-based integer coordinates and required cell ID, including empty. Checks these anchors only. Visual fidelity still needs the later comparison. |
| parent | Null except for a correction, which binds its retained immediate source by `id,definition_sha256` |
| binding | Digest of the candidate ID, preceding origin fields as an object, and the ordered definition, preview, proof and difficulty hashes |

Use canonical JSON arrays for ordered digest inputs. Keep the origin immutable per ID. The builder checks predecessor identity for corrections. A correction requires a retained source with a bound origin, the same option and the same color roles. Check actual cell changes against `derivation.cell_edits`. Size changes require a verified [crop diagnosis](#pw-find-approved-extension-of-the-decision-data) for that source definition and option. Only permitted empty unprotected edges may be removed. Translate every retained feature anchor by the crop offset and preserve its value. A new revision needs its own result and ID. Check both routes together for duplicate dimensions, palette and cells, independent of numbering. Direct axes must satisfy the full corridor including minima. Require every color used, valid contrast, frame, current rights and full technical evidence. At most two direct rows and eight initial rows across both sources. Existing job budgets stay unchanged. See the [internal helper](../../tools/puzzle_production/README.md#synthetic-direct-rasters).

### Isolated first-offer check (PW-RASTER-A2)

[Package decision](https://github.com/venomenon328/picross/issues/1479#issuecomment-8071142898).
Use [raster_offers](../../tools/puzzle_production/raster_offers.py) in memory.
The [synthetic record](#synthetic-first-offer-record-pw-rasterv2) shares this evaluator.

Call `evaluate(job, read, *, templates, origins, screenings, pair, shortlist, decision=None)`.
Use stable local originals via `read(path, byte_limit) -> bytes`. The inputs below
are Python arguments. Never persist the side mappings in a PW-B record.

| Argument | Required input |
| --- | --- |
| job | Local structured v3 production fields at `reveal_review`, no flow marker or blockers. Only the reveal is selected, with its decision. Supply one v2 corridor in `parameters.approved` including protected features, cumulative budgets, motif assets, plain raster rows, findings and instructions. No motif decision, historical bases or crop diagnoses. |
| templates | Motif ID maps to `revision` (1 to 1,000,000) and `binding` from `template_binding(job, asset, revision)` at assessment of Q-M01 through Q-M03. The asset carries rights and judgments. The binding covers the original, review, reveal decision and common context. |
| origins | Raster ID maps to `origin(job, row, kind, palette, protected, source)` at generation. Use the roles and anchors above. Direct takes `None`, sweep takes `(template_id, template_binding)` and may omit anchors with `[]`. Correction takes `(immediate_raster_id, origin_binding)` and retains roles, size and protection. Keep each basis. |
| screenings | Raster ID maps to existing screening evidence. At inspection use `raster_inputs.screening_binding(job, dict(row, origin=origins[row['id']]))`. Reassess changed dependencies. Visual difference and actual inspection remain actor judgments. |
| pair, shortlist | Two ordered motif IDs (A, B, each nullable) and an explicit list of raster IDs. Only these template slots participate. Identical template bytes count in the first slot only. |
| decision | Absent or a PW-B human statement with `scope=accept-subset` and the returned `subset_binding`. Bind the exact ID set, revisions, sources and budget. |

Invalid common inputs stop the call. Inspect `eligible` (ID to direct/A/B),
`rejected` and `template_errors` (ID to reason) separately from shortlist
`conflicts`. Repeated IDs and duplicate matrices get no automatic winner.
`missing` reports unfilled slots by group. Only two per group yield `complete`.
At zero `remaining` raster attempts a valid nonempty shortfall can return a
`subset_binding`. Only matching explicit consent sets `subset_accepted`.
Neither result selects a raster, changes budgets or replaces the detail review.

### Synthetic first-offer record (pw-raster/v2)

[PW-RASTER-B1](https://github.com/venomenon328/picross/issues/1479#issuecomment-8075859570)
binds the [four-step target](https://github.com/venomenon328/picross/blob/112aa5331ca841b432e4460c39939768896bba99/docs/production/authoring/RASTER_OFFERS.md)
only through first-offer readiness. Use structured v3 production records with
`test_only=true`, immutable `raster_flow="pw-raster/v2"`, no info or background,
and `state=reveal_review`. Only the synthetic Python entry accepts these records.
The regular builder, worktree, publisher and view stay closed. Never change a
job's flow. Regular v5 jobs use the [four-step route](../production/authoring/RASTER_OFFERS.md).

The only extra top-level field is `offer`. Its complete shape follows.
Revision counters are integers through 1,000,000. Start at one unless stated.

| Field | Rule |
| --- | --- |
| commission | Null before reveal choice. Then exactly `step=2,revision,fixed,open`. The fixed object and the open list of distinct field names partition width, height, foreground_colors, mode, methods, source_crop, cell_edits and protected_features. Fixed values equal their complete initial v2 values. Later owner amendments are separate. The actual reveal decision binds this mandate, reveal identity and rights, job, source, title and brief. Increment revision on a changed mandate or binding and obtain the new decision. |
| context_revision | Advance once at commission and on each change of the common design context including the reveal statement or configured corridor. |
| pair, shortlist | Ordered list of two nullable template IDs and an explicit list of up to 20 raster IDs. Never infer either. |
| selection_revision | Advance once when the context revision, pair, budget, shortlist multiset or a listed origin, screening, review, exception or finding changes, or consent is withdrawn. Include the current template stamp of each shortlisted sweep and its corrections. See `_selection` for canonical inputs. |
| decision | Null or an actual A2 accept-subset statement on the previously displayed shortfall with its returned binding. A new statement requires an unblocked, exhausted, eligible nonempty subset. A retained stale statement grants nothing. |

A valid Inbox correction of the selected reveal before registration returns
to this open offer. Advance both revisions once, clear commission, pair,
shortlist, subset decision and dependent raster and context evidence.
Keep all reveal originals, independent findings, editorial text and budget
authority. Rebind the text subject to the open choice. When earlier searches
have consumed repair rounds, set optional `offer.retired_rounds` to the
cumulative count at reopening (1–5). Only later searches keep active pins.
Count both toward the same limits. A fresh choice advances both revisions again.

Start with unchosen originals and empty parameters, slots and shortlist.
Choose a previously assessed reveal. Only reveal and budget scopes exist in
`decisions`. The mandate authorizes the AI to fill the named open values.
`parameters.proposed` stays empty. For this flow alone `parameters.approved`
is the single configured v2 corridor in a one-element list, including protected
features. It carries no separate human parameter or motif approval.

- Each motif asset adds `template={revision,binding}`. For v2, template_binding
  covers the original, rights, Q-M summaries and every concrete finding on
  this template including its decision, independent of list order. Null binding
  means pending. Advance revision on replacement or reassessment, including
  withdrawal and renewed acceptance even with unchanged summaries.
  Keep every candidate ID and immediate correction basis until choice.
  Changed raster originals need
  new IDs. Charge every new raster against cumulative attempts. No counter or
  limit decreases. A limit increase requires the job-bound budget decision.
  In v2 the cumulative raster budget also bounds retained raster count.
  Above 20 attempts keep the matching decision in the record. The shortlist,
  qualification inventory, record size and original file limits stay unchanged.
- Each raster adds A2 `origin` (kind, source ID or null, reveal, context,
  option zero, palette, protected, binding), `screening_revision` and optional
  v1 `screening`. Start at zero without screening or one with screening.
  Increment before replacing or dropping screening. Compute screening_binding
  with that revision and origin. Corrections cite a retained predecessor row.
  Only corrections require the additional origin field `fixed` below.
  No legacy correction basis, per-row repair summary or legacy crop diagnosis. Every frame exception
  needs explicit candidate ID, actual final revision and definition hash.
- Use `current_authoring.build(request, source_root, root, synthetic=True)`
  in an isolated fixture checkout. Preserve the exact expected record hash
  and retry an interrupted journal with its identical request. Only a successful
  build returns `record_sha256` and `offer`. Keep that digest outside the record
  as the trusted read pin. No readiness flag or A2 side map is persisted.
- Call `raster_offers.reopen(raw, expected, read)` with that pin and stable
  originals. For synthetic published v3 bytes also pass the independently
  bound `published_sha256` and supply a synthetic work_assets transport.
  Validate release and asset refs, read and measure the originals, then use
  work_publish.local_record to strip transport identity. The canonical local
  record must match the builder pin. Never derive the expected pin from an
  untrusted request or incomplete save.
- Both paths use fresh Checked facts over the local originals. After transition
  checks, project template stamps, origins and screenings by ID, strip origin
  and screening from the transient A2 rows and reuse the checked batch in the
  same evaluator. The result adds `blockers` and `ready` to A2. Only a complete
  or accepted subset result without job blockers is ready. This grants no
  selection, detail approval, phase transition or publication.

**Diagnostic evidence.** Direct and sweep generation may retain independently checked line fixpoints without difficulty. A verified partial trace remains aborted. The [isolated operations](../../tools/puzzle_production/README.md#synthetic-diagnosis-and-profile-check) bind the exact current fixed source. Diagnosis is read-only. A changed proof on an existing ID requires the commissioned `profile_check={source,profile,rationale}` on that row. Its digest names fresh proof and optional difficulty paths. Only these refs, the resulting origin binding and dependent checks change. Clear Q-H03 and any screening, advancing its revision on removal. Apply the usual selection revision rule. Preserve visual findings, exceptions, shortlist, geometry and counters.

For a fixed child still citing earlier evidence, keep only the necessary predecessor proof refs in the parent's optional `basis_proofs` (one or two entries, null for a missing proof). Rebuild the old origin binding from the same definition, preview, origin fields and that evidence without difficulty. Verify the originals and replay the unchanged fixed plan including its original profile and mask. Across evidence changes, sibling plans must protect the same cells and feature mapping. Historical pins authorize no new operation.

**Fixed successors.** Persist only the immediate [fixed input](../../tools/puzzle_production/README.md#synthetic-fixed-correction)
in `origin.fixed`. Include it in the origin binding alongside the existing
fields and evidence hashes. The mask digest covers the canonical LF-terminated
object `{source,cells,feature_cells}`. Keep this binding identical for the same
source. A crop with features needs the explicit protection statement in this
plan. The mandate and actual order govern, without a motif choice.

Only the isolated order writer can introduce a correction. Checked resolves
the parent's structural origin independently of its certification and screening,
including the currently qualified template revision for a sweep. Replay the
permitted rectangle and original-coordinate edits on the retained definition,
preserve all roles and protected cells, translate anchors and compare the entire
new definition at revision +1. Direct import minima apply only at import.
Reassessed or unassigned templates can leave retained rows ineligible.
Verify current evidence and screening independently for each successor.

[B2a](https://github.com/venomenon328/picross/issues/1479#issuecomment-8089792934)
adds [isolated image intake](PW_IMPORT.md#synthetic-image-intake-b2a).
On the confirmed unchosen record, use `raster_offers.reveal_binding(job, id, commission)`
for the actual declaration before filling open values. Save the choice and
corridor together. A first internal template has revision one. Check the
target and any smaller minimum on the same `motif_raster` sheet and supply
its SHA-256 with the assessment. The writer regenerates that sheet from the
verified original. Only the B1 stamp persists. Assess design differences
visually. Missing evidence blocks intake without changing earlier evidence.

The builder and `reopen` return `sources` mapping usable routes to candidate
IDs. Expect an empty map before commission, then `direct` and optionally
`A` and `B`. The first assigned slot in A/B order wins for identical bytes.
No raster exists at this boundary. The state remains `reveal_review` with
`ready=false`.

**Protected search (B2g).** The isolated [repair order](../../tools/puzzle_production/README.md#synthetic-protected-repair)
works on an independently verified stalled or partial aborted source. Bind
the latest order, canonical digest, bounded repeat fingerprints and actual
result in optional `offer.repair`. Each of at most five pins retains its
source, protection identity, order digest, candidate, proposal and edit limits
and whether extra edits were justified. Recheck these limits by charged
position, counting misses. Bind the latest order and every retained successful
order to their respective pins. Match successful pins one-to-one to children
in charge order. Replay the bound proof and template revision independently
of live source eligibility.
Only current group members and fresh source tokens authorize new operations.
Each started search advances selection revision and costs one raster and one
round even without a payload. Reconfirm any shortfall against the new display.
Preserve the shortlist and earlier rows.

A solved, distinct, changed result needs fresh independent certification,
rating and preview within a separate final budget. Replay its source-relative
edits in `origin.fixed` with the commissioned `search`, full rectangle and
existing protection checks. Keep necessary historical basis proofs. Reading
checks the edits and evidence without rerunning the time-limited frontier.
Only the ordered search writer may add that derivation or charge the round.

Under the writer lock an independent pending seal binds order and staged
journal even for zero files. Retry with identical pins and UUID after journal,
payload or record installation to restore those bytes and charges. The receipt
binds the outcome to the saved record. A hard exit before the durable journal
leaves no committed attempt or success. Retrying there starts fresh search.
The synthetic path grants no production authority or implicit screening.

#### Owner amendments and palette replay

[PW-RASTER-B2h](https://github.com/venomenon328/picross/issues/1479#issuecomment-8119379650)
uses the [isolated writer](../../tools/puzzle_production/README.md#synthetic-corridor-and-palette-changes).
The original commission and reveal decision stay immutable. After configuration
only a separate owner order may change the corridor. The optional offer fields
`amendment,approval,history` appear together. The amendment holds the current
order digest (header without transport), previous mandate reference, declaration
and explicit before/after values for every changed fixed or protection field.
Approval binds this statement, the complete current option and retained contexts.
Advance context and selection once, clear shortlist, subset decision and screenings,
advance removed screening revisions and require current Q-M evidence again.
No budget change.

History maps old context hashes to revision, approval digest (initially null),
corridor and the IDs originally made there. Keep only contexts referenced by
rows, profile checks or search pins. New sweep origins include the assessed
template reference as `stamp`. Replay each origin and its immediate operation
in its own context. Separately check present dimensions, permissions, features,
template original, current slot and assessment before allowing new work.
After amendment source tokens add `context_sha256`. Palette tokens also bind
the original context as `basis_sha256`. An incompatible color count or mode
can leave a palette source without a fixed source. Neither grants a choice.

A palette successor stores its closed palette input in `origin.fixed` instead
of edits and crop. Bind the order header and the measured comparison there.
The external preview hash also covers the independent published pin. The
writer verifies both under lock. Preserve numeric protection and the full
rectangle. Recompute final roles, revision, clues, proof, rating when solved,
preview and pair findings. Require explicit candidate ID, revision, definition
and evidence on palette exceptions. No approval or screening transfers.
Preview and no-op cost zero. Each started change costs one raster even on
duplicate or abort. Neither operation consumes repair or image budget.
The pending seal, exact retry and receipt rules above apply to both operations,
including zero payloads.

### First identity

For new PW drafts use `pz-u` followed by all 32 lower-case hex digits of the canonical draft UUIDv4 in order. This proposal is independent of the title. The ID in the verified Git record preserves the correlation. Never allocate a substitute on conflict. Prior mappings keep their actual IDs. A direct W7 code belongs on one line of the brief. Inbox W7 uses the verified receipt. Keep private text, credentials, local paths and the start packet out of Git.

### Activated raster flow (PW-RASTER-B)

[PW-RASTER-B](https://github.com/venomenon328/picross/issues/1397#pw-raster-b) introduced the internal origin for orders created under that version. Their PW wrote `raster_flow: "pw-raster/v1"` into the first record of a new order together with the limits 20/5/4 (raster attempts, repair rounds, image corrections). The value is immutable: it cannot be added to an existing record or removed. Records without it keep every rule above, including the internal-only meaning of an origin.

- **Origins:** every raster row of an activated record carries an origin. Sweep rows use the definition's roles (`ink` for mono, else `c1`…`c8` in definition ID order) and may declare no anchors (`protected: []`); their corrections inherit that list. Direct drafts keep the full anchors. A sweep or correction draft may lack proof or difficulty; it stays visible but is never offered. Direct drafts still need complete evidence.
- **Re-seal:** a profile check may refresh the evidence hashes of unchanged cells, and an approved corridor or motif-decision change re-seals every origin to the new context. Kind, option, palette, anchors, parent and reveal never change. Rows that no longer fit the option are retired with their dependent corrections; their attempts stay counted. For a colour corridor change, retain incompatible originals as historical correction bases, never offers.
- **Screening:** an optional `screening` object `format,outcome,binding,actor,timestamp_utc` with format `pw-raster-screening/v1` and outcome `Geeignet`, `Korrekturbedarf` or `Verwerfen`. `binding` is the digest of candidate ID, definition and preview hashes, origin palette, reveal identity, context and option. A missing or differently bound screening reads as `fehlt` or `veraltet`. Rebinding permanently marks the existing screening `invalidated: true` so returning to an earlier decision cannot revive it; only a fresh screening replaces it. Only a current `Geeignet` together with all existing technical gates (certified proof, difficulty, corridor, frame, colour pairs, findings) makes a row choosable and offered, also for selection, readers and resume. Screenings cost no budget and never select.
- **First round:** sweep and direct rows together stay within eight; at most two direct rows. A started direct attempt counts once, also as duplicate or without certification; input that fails before certification counts nothing.
- **Repair rounds:** rounds 3 and 4 need a `hypothesis` text, which enters the plan hash; round 5 additionally needs `reserve: true`. Round two search ceilings stay binding. Non-activated records refuse both fields.

### Palette corrections

For v2 use [Four-step wire](PW_REMOTE.md#four-step-wire) and the palette rules below. For earlier regular structured, unregistered production rasters use [step 3](PW_REMOTE.md#step-3-on-the-published-candidate). Check the ID against current main even if a production branch remains. A registered ID uses PE. Regular [activated records](#activated-raster-flow-pw-raster-b) use the same operation. Internal origins on non-activated records remain refused. No migration.

- `expected_palette` is the complete original definition array, including numeric IDs, symbols and RGB. Check the role of each ID against the approved motif. `target` has exactly `colors,mapping,cells,matrix`. Supply 1–8 opaque sRGB strings `#rrggbb` in final ID order. Keep 0 empty. Use every foreground ID. The complete result must match one approved structured corridor.
- Supply either the whole rectangular numeric matrix with null mapping and cells, or null matrix and one destination per original ID in numeric order (explicit 0 clears). Apply the mapping simultaneously, then the explicit one-based `row,column,id` cells. Preserve the numeric role of every protected cell, including empty. Cell changes require permission. Review the actual colors of protected features separately.
- The preview digest binds `pw-palette/v1`, main, the resumed job, change with null plan hash and both measured views in order. Compare IDs, symbols, RGB, usage, affected cells, hints and all [color pairs](../production/PUZZLE_QUALITY.md#84-verbindliche-berechnung-und-randwerte). No existing save is affected. A preview grants no approval.
- A changed raster, including RGB alone, gets the next production revision and fresh files. Keep the original and siblings until choice. Start with empty judgments and exceptions. Missing proof, rating or a negative pair without its own valid exception blocks selection. Inspect the new motif, paper and small clues. Obtain new judgments, choice and dependent decisions before step 5. Existing diagnosis and compaction rules apply; activated choices retain the immediate origin chain.
- Activated successors use `kind: correction` and an immutable `palette_change` inside the origin: previous roles, explicit target transformation, boolean protection mask and its hash, feature coordinates or pinned mask, and the actual approved target corridor. The reader recreates the target definition from the predecessor, compares its palette and cells and verifies numeric protection and permissions. Missing/negative technical evidence remains diagnostic, and a fresh current `Geeignet` is required. Ordinary non-palette corrections keep their original role-preserving contract.
- When an explicit colour corridor decision makes a source incompatible, seal its unchanged origin with `correction_basis` (the exact previously approved corridor). The builder checks it against the actual predecessor. It remains available for palette derivation, cannot be screened or chosen while outside the corridor, and is verified against its historical corridor. When a later approval fits it again, it returns to the current candidates, with stale screening. New successors are checked against the new approval. No budget resets.

### Raster preview and binding

An executed RP-5 round may save its current end reason at the source raster under `last_repair`. The object holds exactly `plan,definition_sha256,outcome,reason,candidates,proposals`. The plan hash binds reference, profile, mask hash and search settings. The job counters stay cumulative. For a combined cell fix and crop, `crop_diagnosis.edits` holds the concrete before and after values in the original rectangle; the reader checks them against the original raster and the same protection mask.

- Current display and new preview PNGs draw every cell without smoothing at 12×12 pixels. EMPTY is transparent. In mono, occupied cells are opaque black (#000000); in color, they keep their actual RGB values. Tile and large view use the same view rendered from the bound definition and the checked mode.
- The explicit checked mode must match the whole approved parameter object and the actual number of distinct occupied cell values. The mode limit for production and first integration is in [ZA-1](../production/ZA1_ADAPTER.md#input-and-limits).
- The reader checks file binding, decoded PNG size and all RGBA pixels. An already bound mono original may contain exactly the earlier colour-faithful 12×12 display. In an update, this version may only be taken over from the predecessor for the same offer ID and the same definition and preview hashes; the view still renders neutrally. New previews must follow the current display rule.
- The author labels new mono offers with size, mode and motif features per [step 3](../production/authoring/PUZZLE_AUTHORING_STEP_3.md#45-geprüfte-raster-zur-menschlichen-auswahl). The interface takes over the bound label. An old label can be corrected editorially through the current authoring update. When the preview PNG is replaced, the record binds the newly measured bytes; definition, proof, difficulty and unchanged semantic decisions can be reused.

### Candidate corrections and visible identity

Scope and acceptance criteria are in [PW-CANDIDATES-A](https://github.com/venomenon328/picross/issues/1152#pw-candidates-a).

- Keep existing IDs stable. Every new correction gets a free ID within the
  existing 64-character limit and unused payload paths; changed bytes must never
  overwrite the source ID/path. The current source stays available unchanged
  beside the successor until a real choice. Existing record/attempt limits apply;
  at capacity report the concrete limit, never delete the source to make room.
- Use the existing `label` for `Korrektur von <immediate-source-id> · <description>`.
  Keep the full immediate source ID, also for a correction of a correction.
  A short source-derived new ID is useful where it fits; a free short ID plus the
  full source label works at the length limit. No new parent field, recursive
  lineage, retrospective renaming or historical reconstruction.
- Show the actual `id` and descriptive `label`/projected `caption` together in
  PW. The source reference is current editorial context, not a retention duty.
  After actual choice, ordinary compaction removes discarded own alternatives.
- A valid new correction of an already selected basis reopens that role, never
  preselects the successor. Reveal invalidates dependent motif/raster/background
  choices, motif invalidates raster/background, and background invalidates only
  final/integration. Each also invalidates its own choice and dependent final/
  integration decisions. Keep unrelated choices and unchanged evidence; drop
  dependent offers/parameters only where the existing role contract requires it.
  The selected-raster case is limited by the [remote operation contract](PW_REMOTE.md#step-3-on-the-published-candidate).
- Source findings/instructions after actually bound declarations stay unchanged.
  Evaluate the successor separately; only valid immediate PW-FIND continuation
  may carry a finding decision. A technical failure or a no-op without a new
  candidate does not reopen a choice or delete its source.

## States and current check

| State | Requires |
| --- | --- |
| brief_ready / reveal_review | A valid briefing and existing offers. |
| motif_review | Additionally a chosen approved reveal and a motif offer. |
| motif_approved / raster_review | Additionally a real motif and parameter approval. |
| raster_ready | In the v2 form above, for every offered raster: size, palette, clues, a complete independent proof with final matrix comparison, a bound difficulty, due review verdicts and matching parameters. Background work is no blocker before this. |
| background_review | A real qualified raster choice. |
| content_ready | Additionally a valid background selected/none/standard, rights and image verdicts including H-07. |
| editorially_approved | A real final acceptance and integration order at the current selection scope. |
| registered | Additionally a freshly confirmed actual registration state. |

Blocked work stays in its real phase with concrete blockers; no invented phase success.

The check starts from current results, not from how they were produced. No replay of import, normalization, repair or image derivation as admission. Actually check the current proof independently. Image quality, transparency and edge completion, motif fidelity, parameters and real usage and integration authority stay required. No result flag replaces the respective check.

## Build, selection and safe update

The bound PW-LOCAL entry can pull the own older worktree to the explicitly commissioned published successor. The successor supplies the unchanged domain findings, choices and budgets. The technical draft comparison covers the full content including decisions and original references.

**Builder request** `picross-authoring-current-request-v1`: exactly `format,record,expected,files`. `record` is the form above; `expected` is null for a new job, or the SHA-256 of the expected record bytes; `files` holds only new needed payload files as `path,source,sha256,bytes` relative to an explicit source_root. Reference existing active files; never copy them. API/CLI stay authoring_builder.build or `build --request --source-root --output-root --publish-to`. The current path needs publish-to; no user maintains JSON in the interface. The production actor creates the request from the current results and actual statements.

Builder and finalizer work on the local work state. The locally measurable form v1 has the same content fields and file bindings without transport identity.

**Preflight.** Before an original download, finalizer or a large checkout, the actor can check the planned operation from a firmly bound trusted tool state. This command needs only Git, GitHub access and the tool state:

```text
python -m tools.work_publish preflight <id> --for publish --repository venomenon328/picross --expected <new-or-work-commit> --auth env
```

The Python API `work_publish.preflight(root, operation, job, expected, repository=..., auth=...)` takes an existing directory as `root`, `publish`, `resume` or `retire` as operation, and `expected=None` for a first publication.
- The JSON report contains Git/REST base, work SHA, release/tag binding and the check status per capability. Git ref access and release/asset access are reported separately. Write rights and access to original bytes stay open until the respective operation. Product PR and its CI have their own access.
- The preflight only reads and is not stored in the record.
- A new external publication checks the ID in the main catalog and authoring tree, and work and product refs, PR slots, control refs and tags or releases at both origins. These limits are checked again under the job claim, for legacy also under the catalog lease.
- On an interrupted first publication, the private journal binds the original draft, origin and a unique release name; a read-back confirms release ID, tag anchor and original bytes. With unclear ownership, keep the same writer and its journal and clarify the outcome before any further mutation.

**Operations** run in the own checkout:

```text
python -m tools.work_publish publish <id> --expected new
python -m tools.work_publish resume <id> --expected <work-commit>
python -m tools.work_publish publish <id> --expected <work-commit>
python -m tools.work_publish retire <id> --expected <expected-work-commit>
```

The [PW-LOCAL entry](PRODUCTION_GIT_WORKSPACE.md) binds the job worktree to the expected commit; resume loads the bound originals into the same folder. For publication, the publisher needs a full Git base.

**Authentication.** Preflight and execution use the same chosen auth source. `--auth env` reads `GH_TOKEN` or `GITHUB_TOKEN` and stops on contradictory values; the explicit `--auth` values of the same names pick exactly one variable if needed. `--auth gh` uses the active login for `github.com`. A missing chosen access stops. REST, Git HTTPS and the bound original download use the chosen token. The read-only Windows assistant still keeps the token from its children.

**Release immutability.**
- For an existing own release generation, the publisher rereads the concrete release ID freshly and binds it to job, tag and anchor. `immutable:false` allows updating it even without the Administration read right or with the setting enabled for new releases. Immutable, unclear or foreign generations and a missing already bound generation stop the flow.
- A new release requires immutability to be clearly disabled. On a settings 404, the same token confirms access through the read-only [Actions settings endpoint](https://docs.github.com/en/rest/actions/permissions#get-github-actions-permissions-for-a-repository) with Administration(read) for exactly this repository. 401, 403, an ambiguous 404 and invalid responses leave the creation open ([GitHub settings contract](https://docs.github.com/en/rest/repos/repos#check-if-immutable-releases-are-enabled-for-a-repository)).
- On a 404 for an external release, the publisher checks, with the already bound asset token, repository name, numeric ID, public visibility per metadata and the full release inventory for tag and release ID. An unconfirmed access or a contradictory inventory stays a reason to stop. The independent anonymous download of public original bytes stays unchanged.

**Claims and locks.** Release and ref bindings are checked again before the actual publication. The external publisher binds the remote job claim to the work repository ID and job ID. For legacy, `work-prod-control/catalog` also serializes work changes and signed app publications; these writers check the catalog budget of the installed app clients, and the existing reserve for three app releases with seven assets each stays. External writers check the exact legacy release name authenticated, and its tag. The private form `pw-job-claim-v1` binds ownership and operation; the existing catalog form stays `pw-catalog-claim-v2`. A confirmed claim allows the matching mutation with read-back. For resume, the private evidence and the freshly checked remote state count. The [writer inventory and transition rule](PRODUCTION_ISOLATION.md#5-schreibbereiche-nach-dem-assetumstieg) apply to the CLI, installed PW and Actions.

**Work release.** A job owns the prerelease `work-prod-<id>` with make_latest=false and a tag at the cleaned main commit. New originals are uploaded one by one and read back by release/asset ID, name binding, size and hash. The work ref contains only record and index delta; the expected remote SHA binds the publication. Only after that are replaced originals dropped. Active selections have no technical seven-day limit. Rollout and production approval require an actually available v2 reader and confirmed original access.

**Automatic cleanup of discarded alternatives.** A candidate choice declared with the image intake start action or in the sent order, and bound to the current record, already covers the subsequent automatic cleanup of the no longer referenced, clearly own work release assets. After confirmed record/ref publication, `work_publish publish` runs this limited asset reconciliation without another human deletion approval. Own still referenced, chosen or foreign assets must never be removed by it; asset/release identity, ownership, SHA binding, conflict protection and read-back stay binding. On an API, permission or platform block, report the saved work commit and the own asset IDs still to remove as a technical remnant and use the identical publisher/resume path. Request neither a new candidate choice nor a second consent to the normal cleanup; never bypass technical safety limits. This choice is no approval to delete a whole work release or production branch, for the final `retire` operation or for a merge.

Nested `writer_wait.observe` sections inherit the status callback and run outer and inner source checks. On proven competition, the local final controller releases the write slot between attempts. The acquisition deadline limits a single attempt and leaves the bound execution authority in place.

## Publication and views

The Windows assistant can authenticate the public REST query of original metadata with its [Windows user variable](PRODUCTION_WORKSPACE.md#optional-rest-access-on-windows); its public original download stays anonymous. In the publisher, the original download uses the chosen REST context and, if GitHub supplies one, a signed download URL. Release and asset ID, name, size and SHA-256 stay binding. The [remote entry](PW_REMOTE.md) binds the full record and the same readers to the order. A full remote closure from ChatGPT with product PR and CI is a separate operational proof.

A fresh chat can open the selected originals of this record, the HG31 derivation and raster views through the [bound Actions download](PW_REMOTE.md#reviewing-originals-in-chatgpt).

The shared index holds only `puzzle_id,revision,record` references per index v1; current records use revision=current. No workspace.json or current-view.json per current job: list, images, offers and follow-up order are derived directly from the record and checked against the same pinned Git state. The read service has no domain writer. The work ref `content/pw/<id>` saves the current selection; unreachable sources stay errors. The explicit start of an [image order](PW_IMPORT.md) binds the selection on display; its native first creation may be delivered as a byte-bound input asset. Opening and copying again grant no decision. The existing UI and safe remote selection stay. Selection IDs and content bindings prevent mix-ups.

## Handover and closure

The selected final data is exported through the same current RI-ONE input per [ZA-1](../production/ZA1_ADAPTER.md). Integration happens on a clean branch from current main. Take over only the chosen final product data and the active metadata actually needed; never merge the work branch with alternatives and logs into main.
- Completion and every registered read-back compare the actual delivery, including current reveal and background notices and the full selected rating, even if the integration commit contains no work files.
- Retirement checks the confirmed main result and the own selected current work bytes at the work ref; the work files never need to have been in main. After a confirmed main result, the actor runs `retire` directly with the expected published work commit. The publisher reads back the absence of the own work ref, the bound release and the tag. An aborted closure uses the same work commit in the same checkout. Changed generations and unclear mappings stop the cleanup.

The active PW list hides every ID registered in the valid bound main catalog before checking its work data ([PW2-C](PRODUCTION_WORKSPACE.md#pw2-c-active-productions-and-completion)). Higher revisions, earlier phases and `operation=background` stay hidden too. The list filter grants no authority to write.

## Historical forms

The earlier closed package, snapshot and projection forms are documented at the [main anchor before PROD-SLIM](https://github.com/venomenon328/picross/blob/d389fbad01dd01860ed949a4e1e8e0b52c21362a/docs/tools/PW_B_CONTRACT.md). Recognizing them allows no new normal archive production and requires no WIP migration. The current form is no renaming of old originals.

## Palette exception

Current verdicts and concrete technical exceptions sit directly at the current raster. The closed exception form matches the RI-ONE input per ZA-1; negative findings stay negative. Deviations accepted explicitly by the editor stay separate as result and accepted. Unchecked is never allowed. Q-HG01 and H-07 stay mandatory; background deviations can be accepted editorially only for Q-HG02–04. No original ZIP, inventory or handoff binding.

## PW-PERF-C: current check

Current file and content checks and shared publication guards replace no quality or actual decision. Historical derivation findings are no admission condition for current results.

## PW-PERF-D: rule sources and snapshot generation

For current jobs, the current source commit is enough. No new rulebook snapshot and no access to earlier producer bytes. Old snapshot forms stay recognizable only as explicitly historical data; they are no normal writer path.

## PW-FIND: approved extension of the decision data

The v3 decision data also applies in v4. Format and view follow the bound job origin: regular new productions use draft, current and presentation v5; with the new-job policy reset, new jobs start with v3. Existing v2/v3 bytes stay valid. Builder request and measured file refs keep their form.

**Fields.**
- Extra mandatory fields are `findings` (list) and `instructions` (current candidate ID → handling texts still in force).
- A finding contains `target,content,id,criterion,rule,properties,context,effect,extent,result,description,method,actor,timestamp_utc,decision`. `target` names a candidate ID or `@selection` for the chosen final combination; `content` is the current semantic identity. A criterion summary verdict reflects the worst single verdict; its `accepted` stays false in v3.
- `decision` is null or contains `binding,action,treatment,actor,timestamp_utc,statement,source`. The binding covers all observation fields. The actions are `accept` and `revoke`. A takeover names its immediate origin in `source` with `target,binding`.
- `blockers` holds only order-wide objects with `scope` (source, transport or job) and `message`; candidate findings are in `findings`.
- Background assets also bind `profile` and `prepared` (null until the derivation, then `original_sha256,profile,file` with the result ref). Technical raster exceptions also bind `definition_sha256`.
- Before the choice, one qualified raster candidate is enough for `raster_ready`.

The [decision helper](../../tools/puzzle_production/finding_decisions.py) defines identities, allowed sub-rules and the checked update. The table maps the data to the domain decision.

| Information | Binding and meaning |
| --- | --- |
| Concrete finding | Own stable ID, candidate or chosen final combination and the relevant content identity, criterion/sub-rule, affected properties, context, effect and the actual verdict with check reason/method. Several findings per criterion are possible. |
| Acceptance/withdrawal | Exactly this finding at this reference object, the actual statement, actor and the time handed down. Never derived from a foreign statement or an abbreviation in free text. |
| Handling | Own user text; a visibly declared default handling only for an empty first acceptance. Finding reason and handling never overwrite each other. |
| Continuation | Immediate correction basis, valid earlier decision and traceable coverage of the new finding. Compact current origin instead of a full candidate or decision archive. |
| Readiness | Derived per candidate from current prerequisites, findings and allowed effective acceptances; no blanket bypass set by the producer. |

[Quality §6.1](../production/PUZZLE_QUALITY.md#61-pw-find--befundentscheidungen-in-allen-phasen) alone defines domain coverage, equality limits and the effect of a withdrawal. The candidate binding must not be invalidated by an independent change of the rest of the offer set. Material changes still invalidate the affected creative choices and technical evidence. A continued acceptance is no automatic selection of the successor.

**Mixed candidate states.** Checker, projection and prompt generator support mixed candidate states. The detail projection checks readiness per candidate; it shows qualified rasters as raster offers and hard blocks as review drafts. A negative H-01 edge finding includes the occupancy of all edges measured from the final matrix, the affected axis, candidate, final revision and definition hash. New technical `frame` exceptions also hold `candidate_id,revision` at the existing `definition_sha256` and their own statement evidence. Existing entries in the previous format stay readable in their original bindings. The reader and the [integration input](../production/ZA1_ADAPTER.md) check the technical exception. The negative edge finding stays visible even with valid exception evidence.

**Crop diagnosis.** A v3 raster may optionally contain `crop_diagnosis` in format `picross-raster-crop-diagnosis-v1`.
- The closed binding holds `before,preview,protection,rectangle,parameters_sha256`. The three refs measure the original definition, its real PNG preview and the protection file. The latter holds `before_sha256,motif_sha256,cells` with a full boolean cell matrix.
- With approved protected features, the actual motif decision binds the protection file in `crop_protection` as a mapping from the hash of the before definition to the hash of the protection file. An existing mapping must match.
- The rectangle holds cell coordinates `[left,top,right,bottom]` with exclusive right and bottom ends. The checked crop keeps all cells, colour meanings and the reveal binding inside the rectangle. The allowed sides and the approved complete parameter alternative also apply to the diagnosis.
- The detail projection shows the bound originals before and after the crop, the actual sizes, the removed sides and cell counts and the concrete proposal to change the approximate lower limit; other parameter values stay valid. Missing or differing originals block this draft.
- After an explicit new approval, the crop reference and the motif decision must point to the approved alternative. The final reader requires current clues, a complete independent deduction with final matrix comparison, difficulty and all other mandatory checks. The proposed alternative changes no selection or phase. The originals live in the one current record and follow its compaction. The optional field is not added to existing v2/v3 records automatically.

The global phase status describes the actual progress and replaces no check of the selected candidate. A blocked draft can also be addressed as a correction basis; that never sets selected to an unqualified creative choice. After an actual choice, the existing rules on compaction and removal of variants no longer needed apply.

A sent order may declare acceptance/handling, choice and next action together. Builder and finalizer check and bind the valid combination without an extra human acceptance round. With missing prerequisites, publish no half-valid selection or phase advance. Already validly declared acceptances may stay saved in the actual review state; another blocker requires no new statement of the same unchanged acceptance. Expected record, safe publication, repetition and read-back stay in force.

All still relevant instructions must stay available after compaction and at the transition to the [integration input](../production/ZA1_ADAPTER.md#pw-find-decisions-up-to-integration). An old global blocker text must not block an accepted finding again. The read service runs no solver and no new domain writer. No second browser stock, prompt archive, rulebook snapshot or historical inheritance tree; retirement and needed product evidence stay.

## Catalog profiles for final images

Integration input v1 and authoring record v2 carry the chosen original. The automatic derivation belongs to the first integration. Completion compares the current reveal source and both actual profile bytes against the integration commit.

Registration and completion bind the actually checked profile bytes to reveal source, PNG size, path and digest. With confirmed byte identity at the delivered product commit, this evidence meets the technical profile check in step 5; an extra thumbnail acceptance is not needed.

The remote execution binding keeps request origin, worker checkout and the checked phase base outside the authoring record. The operation digest in the work commit stays stable across a compatible base change ([PW-REMOTE](PW_REMOTE.md)).

### Confirmed completion after independent main progress

The [step 5 recovery request](PW_REMOTE.md#continuing-a-published-step-5-delivery-on-current-main) may update only `integration.commit` in the published record. It checks the full delivery comparison at the old and the new product commit. Release generation, decisions, technical findings and used budgets come from the confirmed predecessor.

## German motif information in v5

The external `picross-authoring-draft-v5` and `picross-authoring-current-v5` add exactly `info` to v4. Its format is `pw-motif-info/v1`. `subject` contains id, source (original source_commit), name, category_id and image (null until selected, then id, bytes and sha256). `generation` starts at zero and advances by one per manual save. `draft` and `proposal` initially hold null. Each populated value has text, kind (fact, mixed, fiction), sources (title, locator, claim per entry) and exception (reason or null). See [editorial checklist](MOTIF_INFO.md#editorial-checklist).

Use `from tools.puzzle_production import current_authoring as current`. Set `job['info'] = current.notes.suggest(job, draft)` on first offer and after choosing the reveal. Recheck changed subjects. A differing return stages a proposal alongside the saved version. Use `job = current.notes.edit(job, draft)` for the owner's resolved version or unfinished work. Build against the exact predecessor. Never synthesize approval. Visual choices and budgets survive. The final and integration bindings cover all of info. The final statement ends with “Ich habe Motivbezug, Text und Belege geprüft und gebe diese Fassung frei.” only after actual approval. Any unresolved proposal or invalid draft blocks it.

Preserve prior published formats and background jobs. Rebind open orders to the changed pinned rules with the owner before further publication. Never migrate a published generation in place.
