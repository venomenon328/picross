# One current integration path for new puzzles

Final product commits are published with `python -m tools.publish_git BRANCH --expected SHA`; for new branches use `--expected new`. Work assets and resume follow the [PW-B contract](../tools/PW_B_CONTRACT.md).

A delivery derived from the qualified PW record and an input read in on its own use the same registration writer. The local bound plan checks the intended profile paths. In the first registration, the writer renders the two profile byte sets once; the remote worker shares the profile bytes within its plan/register call. Register reads the target freshly and checks the source bytes again.

## Scope and sources

- **Status:** active domain contract for exactly one current integration path and one current content authority.
- **Approval:** [RI-ONE / issue #660](https://github.com/venomenon328/picross/issues/660). The contract grants no merge order.
- **Closed data and transaction forms:** [RI](PUZZLE_INTEGRATION.md); input manifest and commands in [ZA-1](ZA1_ADAPTER.md).
- **Production closure:** [Authoring step 5](authoring/PUZZLE_AUTHORING_STEP_5.md).
- **Historical introduction:** the original norm from document head `f6cad26aaa98127676eae0eae4e58927a4712497` in [PR #662](https://github.com/venomenon328/picross/pull/662), with later main additions. The one-time stock transfer and its evidence are in §§6 and 8.

## 1. Goal and package limit

For new puzzles there is exactly one current integration, its identical repetition, its current recovery and its closure. Assistant, CLI and batch use the same domain core. Read-only planning and authorized writing are operating modes; mono/colour and background selected/none/standard are data variants. A shared command name in front of several old writers does not meet the goal.

The approved scope covers together:
- the current input and export/takeover;
- the leading single record and the current sources it needs directly;
- first registration, repetition, current recovery and closure;
- the one-time transfer of integrated stock data and its direct readers;
- the matching production orders, norm texts and targeted tests.

Standalone editor, raster and image changes keep their domain meaning and use the same current content authority. A new player, changed game mechanics, new solver or difficulty algorithms, editor UX, a database, a cache platform, a general CI reorganization and release/deployment are not part of the package. Creative tools may use different procedures as long as they deliver the same final integration input.

## 2. Current content as the only stock authority

A registered ID has exactly one leading record under `content/puzzles/<id>.json`. `puzzle_record` reads and validates the closed formats `picross-puzzle-record-v1` and `picross-puzzle-record-v2`. The file name must match the ID. The writer sorts object keys, indents by two spaces and writes UTF-8 with a final LF. The limit is 128 KiB. Unknown, duplicate and missing fields and non-canonical bytes are rejected.

| Field | Origin and binding |
| --- | --- |
| `format,id,save_slot,visible,mode` | Stable ID and save slot, boolean visibility and explicit mode mono/color. The runtime key follows from the ID. |
| `name,category_id` | One editorial name and one ID from `content/categories.json`. |
| `definition` | Ref with exactly `file,bytes,sha256`. The definition contains size, palette, raster, clues and raster revision. |
| `added` | `added_at,provenance` per catalog sorting. A date proven unknown also stays. |
| `reveal` | `image_revision,asset,catalog`. The catalog binds generator, natural size and two checked profiles. The source hash comes from the asset ref. |
| `background` | `status,image_revision,asset`. Only selected carries a PNG ref; none and standard carry null. |
| `difficulty` | `rating_revision,logic_binding,rating,compact_analysis`. Method and the independent original rating input come from the embedded rating. The matrix binding stays stored. The Orientation v3 compact analysis and logic binding carry the same normalized logic hash. |
| `info` (v2 only, required) | Exactly `player,internal`, one paired entry from [transfer v1](../tools/MOTIF_INFO.md#exchange-v1). Both bindings must reconstruct byte-for-byte in canonical transfer encoding from that ID, the historical context, German text and evidence. |

New production requires a complete v2 pair at first registration and in its closed CI plan. Legacy records can receive [reviewed stock intake](../tools/MOTIF_INFO.md#registered-stock). Keep every other field and the 128 KiB total limit. Validate the historical category ID and label like a category, the image as a reveal ref (32 MiB maximum) and its revision as an integer from 1 to 1,000,000. A later name, category ID or label, reveal reference or revision difference retains both sections but suspends the text pending explicit review and correction. Visibility and ordering are independent. Other maintenance and recovery preserve the format and approval. Repeated registration compares its own inputs and leaves later notes intact.

Registry v9 excludes this block. Only [language projections](../tools/I18N_MODEL.md#offline-previews) carry the current player copy. Keep evidence, desk state and approvals outside game resources.

All asset refs have the form `file,bytes,sha256` with a repository-relative path. Rights and required notices stay with the active files. The definition fields for player name and reveal keep their player meaning. The separate active difficulty method controls new ratings.

List and collision checks compare the sorted runtime rows with the file names in the flat record directory or the bound Git tree. Single operations read the affected record and check its projection. The explicit full check checks all sources and compares the fully rebuilt runtime byte for byte. Limits: 10,000 puzzles, 256 categories and 16 MiB for the runtime. The one-time migration and its comparison follow [CAT-CONS-A](https://github.com/venomenon328/picross/issues/895).

### 2.1 Closed current runtime projection

`game/data/registry.json` is the canonical UTF-8/LF projection for the player. Current Python writers create only `picross-runtime-registry-v9`. All objects have exactly the named fields; the player gets no free production texts, approvals or extra origin fields.

| Object/field | Closed form and meaning |
| --- | --- |
| Root | `format,categories,entries`; `format=picross-runtime-registry-v9`. |
| `categories` | Category objects `id,name,order` per the [category contract](../game/CATEGORIES.md), ascending by `order`. |
| Runtime entry | `id,key,save_slot,definition,reveal,visible,category_id,difficulty,added_at,background,name,catalog_reveal`. |
| Identity and paths | Current ID, key, save slot, definition and effective reveal; resource paths relative to `game/`, without a leading `game/`. PNG/SVG reveal stays allowed. |
| `catalog_reveal` | Source hash, natural size and two bound profiles per the [reveal technique](REVEAL_TRANSPARENCY.md). |
| `visible` | Boolean; invisible entries also need a valid category. |
| `name,category_id` | Current metadata; name 1…128 characters and not only whitespace. Never derived from historical production. |
| `difficulty` | Minimal domain projection per [SD catalog](../difficulty/SD_CATALOG.md) and [SD2 integration](../difficulty/SD2_INTEGRATION.md), including the null value defined there. |
| `added_at` | A valid UTC time or null per [catalog sorting](../game/CATALOG_SORTING.md). |
| `background` | Exactly `status,image_revision,asset`. Current Python sources use `selected`, `none` or `standard` and a positive revision 1…1,000,000. |
| Background asset | Only for `selected` a ref `file,bytes,sha256` with `file=art/backgrounds/<id>.png`; null for `none` and `standard`. Image limits and capability belong only to the [background contract](PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles). |
| Limits | At most 256 categories, 10,000 entries and 16 MiB file bytes; duplicate keys, identities and invalid references are errors. |

`mode` stays explicit in the single record and the integration input and is no extra runtime field. The loader distinguishes an invalid catalog from a valid empty one; unknown mappings never silently remove puzzles.

### 2.2 Player read compatibility

The Godot loader still reads the exact runtime generations v2 to v8 on their original image path with an 8 MiB file limit. v8 may also read a historical background `legacy` with `image_revision=null,asset=null`. That is existing read compatibility; current Python sources create no new `legacy` decision. `standard` is allowed only from v8 on. The earlier field sets are in the [bound category contract](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/CATEGORIES.md) and the [PE runtime contract of the time](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_EDITOR.md#85-runtime-v8-projektionseinführung-und-folgegenerationen). These player readers reactivate no old Python writers, integration inputs, migration functions or journal generations.

## 3. One current integration input

The input carries the selected final payload, the current quality evidence it needs and the actual approval:
1. the full final definition including matrix, clues and palette, the explicit current mode and the desired current identity and path/save-slot mapping;
2. the chosen reveal, background preference and the chosen asset if any, each with the current usage grounds it needs;
3. name, a valid category and a matching current difficulty;
4. a complete logic proof checkable on the final raster and the concrete human content and integration decision.

Original authoring ZIP, candidate tree, repair history, rulebook snapshot, producer commit, old tool/codec/module hashes and the original export path are not mandatory parts. Current work material may contain this information for its work; the integrator neither needs nor creates production origin authority from it.

There is exactly one current field structure. Missing or invalid payload leads to a concrete domain error. A format identifier may name the current structure but never controls a list of earlier generations. No origin allowlist, no admission process for foreign puzzles and no `trusted`/`skip_checks` substitute for the actual content check.

Checked are: current definition/clue/colour consistency, logic proof, image data, relevant display rules, current category and rating, and the approval actually given. A valid complete deduction proof may be verified on the final raster; an extra identical uniqueness search is not needed just to confirm origin. Neither import, repair nor an earlier image derivation is replayed for this. An unchanged raster or image choice needs no new creative acceptance.

The five production steps deliver this current input. The integrator need not understand the earlier phase or package history. Old productive export and parser variants are superseded; no parallel compatibility layer restores their admission rules.

## 4. One core, a bounded transaction, current repetition

The core handles only the current structure of the target stock. It checks shared indexes, the affected ID and its actual input and write data. Other puzzle archives, old original ZIPs and unrelated historical image or production sources are no dependencies. No preceding full scan, cache build or hidden background replay.

A read-only plan changes no files. The authorized takeover rechecks the current inputs and targets it actually consumes; an earlier plan result is no foreign write approval. Unchanged data used several times may be shared within the bound call. No permanent trust cache results.

Current ID/key/slot/path collisions, a lock against competing cooperative writers, atomic publication, journal before mutation, read-back and controlled rollback stay. The runtime is published last. The existing separate finite publication and recovery budgets stay unless the package closes a concretely justified change. No historical generation choice and no fallback to a general old writer.

A journal holds only the before and after state this current transaction needs and its own write inventory. It is temporary recovery material, not a permanent integration log, and is removed after full completion. Recovery handles only transactions of this current core. Old journal generations are not interpreted as current recovery inputs. Unclear or foreign data is never deleted because of a supposedly old version.

Idempotence compares the **current domain result**. Identical payload of the same ID is a write-free no-op, regardless of the producer or integration path at the time. Differing current data of an occupied ID is a conflict and needs its own revision order. After a later real revision, an old integration input need not succeed again or recognize the old origin.

## 5. Completion and production closure

Completion confirms the actual registration of the current chosen delivery. The closure compares its current content with the confirmed main state and removes only the explicitly matching work data that is no longer needed. In the running job or PR, the actually checked main commit may be named; that creates no permanent mandatory binding in the game catalog.

No new historical integration receipt with original export, source commit, integration commit or package tree is created. Later readers need only the current payload from §2. Old work files that no longer exist are no content defect. New or open work on the same ID, foreign data and needed rights information stay.

The PW list hides a registered ID permanently, based on the reconciled runtime rows and record names in the bound main tree. Later maintenance uses the existing editor/revision path. Completion and retirement still check the domain result. After confirmed authorized integration, the production actor runs the bound v2 closure and reads back the absence of the own branch, work release and tag. Open remnants are reported with the expected work SHA. The procedure is in [Authoring step 5 §9](authoring/PUZZLE_AUTHORING_STEP_5.md#9-produktionsabschluss-und-bereinigung).

## 6. One-time stock transfer

**Status: historical introduction order, no running migration function.** The fixed start cohort was completed on `main@62401382f58adc2e3d303b19c1ecb1f1dc8a5040`; the transfer covered the 62 entries of that stock. What mattered was keeping all effective values and live bytes, runtime, save identities, puzzle revisions and rights, and the targeted before/after comparison.

The full original order is in the [bound introduction specification](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_INTEGRATION_SINGLE_PATH.md#6-einmalige-bestandsüberführung) and [issue #660](https://github.com/venomenon328/picross/issues/660). There is no permanently installed legacy importer, no automatic migration at editor start and no parallel stock authority. New or open work and Git history are not rewritten by this contract.

## 7. Affected consumers and superseded norms

These consumers share the current content authority:

| Area | Required follow-up |
| --- | --- |
| `target_adapter`, `background_export`, finalizer/builder | One current final input and export; no old/new integrator behind a flag |
| `content_registry`, `catalog_integration` | Current content authority; no package or receipt generation as a stock duty |
| `catalog_transaction`, `catalog_publication`, `registration_*` | Exactly the current first registration and recovery; shared writers of other operations keep working |
| `editor_change`, image/raster/rating/date readers | Current state binding without original production packages |
| `current_delivery`, PW completion and retirement | Result-based closure without a historical permanent receipt |
| PW projector, presentation, delivery and list readers, batch | The same input and core and the current closure; no hidden substitute route |

RI, ZA-1, SD catalog, PW/PW-B, Authoring step 5, the background, reveal and editor contracts, the batch contract and the tool guide refer to this one integration path. Running work uses exactly one current metadata record per [PW-B](../tools/PW_B_CONTRACT.md); views and the temporary RI-ONE input are derived from it. Product branches take over no work archives. Completion checks the actual chosen product bytes on the integration commit; retirement removes the saved own work state after a confirmed main result, without requiring its earlier import into main. Historical integration descriptions and delivery reports are not current mandatory sources and must not relabel existing decisions after the fact.

Within the RI-ONE scope, these are dropped from the norms: support for old production, export, registration and recovery generations, replay for producer or version admission, reproduction of an integration origin, and permanent original-export, source or main-commit receipts. Still relevant: domain content quality, real decisions, current usage rights, functional data integrity and the general authority from WORKFLOW. The user's order stays authoritative.

## 8. Start, acceptance and evidence

The one-time production cohort, RI-ONE-S01, K01–K08, T01–T03 and the independent product review RI-ONE-A01 are bound in [issue #660](https://github.com/venomenon328/picross/issues/660) and the delivery evidence assigned there. The earlier document CI of #662 replaces no product or migration evidence.

Small current checks cover mono and colour inputs with background variants, identical repetition, relevant content and ID conflicts, an interrupted current write and the affected stock and consumer comparison. Test corpora of earlier integration generations are no current admission check. The concrete module selection follows the current CI contract and the scope of the change.

The one-time effort comparison uses the same current inputs and environment; fewer branches or test cases alone are no measured time improvement. No new general benchmark or audit platform results.

When a published completion is resumed, the registration core takes over the confirmed own delivery bytes including the single record and both UI profiles. The projection comes from the current target catalog. Delivery comparison and diff check bind the new commit mapping ([recovery operation](../tools/PW_REMOTE.md#continuing-a-published-step-5-delivery-on-current-main)).

### Machine delivery check in the final order

The shared step 5 writer records the SHA-256 values of the registered input, derivation, record and runtime bytes from the registration transaction. Before completion, it compares the full commit diff including package plan, Git modes, its own runtime row and all foreign catalog parts. For the local final order, this check and the PR and CI gates bound in step 5 apply.

Before the first double push, the local writer saves the bound final order, the unpublished product commit and the completion in the private job Git directory. When continuing, it checks both remote refs. Rebinding to an advanced main requires the unchanged work predecessor, a free product branch and a free PR slot. An already published pair is confirmed by its commits and the registered delivery.

The product PR gets the delivery report with final acceptance, execution scope, diff check and the observed CI state. Before a commissioned squash, the writer rereads branch, effective rules, PR and mandatory checks. After integration, it documents the confirmed main commit and the observed remnant of work ref, release and tag. After a lost response, the writer checks its own existing comment on the bound PR.
