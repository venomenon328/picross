# PW-IMPORT: bound intake for production files

**Generation boundary.** [Four-step cards](../production/authoring/RASTER_OFFERS.md) apply only to `pw-raster/v2`. The five-step operations below retain their original meanings. The PW reader verifies v5 originals and qualification before displaying v2 offers. New regular PW orders bind v2 only at receipt activation or [direct start](PRODUCTION_GIT_WORKSPACE.md#entry-and-resume) before image generation. Local copy grants no authority. Resume with the original flow and limits. Stop on a mismatched client or worker and resume with the pinned generation.

Document ID: `pw-import`
Status: `approved-specification`
Scope: transport and local takeover of new creative production files. Implementation and test plan: [PW-IMPORT / #910](https://github.com/venomenon328/picross/issues/910), package `PW-IMPORT-A`.

For every activated order, the local receiver uses the current builder and the PW-LOCAL publisher with the Windows environment token chosen at start. The browser shows the published record. The actual delivery and the fulfilment of the start prerequisites are in the issue/PR. Step-by-step production closure stays with [PW-FINAL / #907](https://github.com/venomenon328/picross/issues/907).

UI labels are quoted in German as they appear in the app.

## Four-step originals

For a published v2 job the owner chooses the executor and opens the image order in PW. The producer uses only that handoff, even on retry. Codex receives a private local path bound to that request. Create only that directory as needed, write the declared originals there, then the manifest last. Never send this path to a cloud actor. ChatGPT uses the saved Drive binding. Both use the same validation, writer, readback and cleanup. Finish or cancel the open receipt before changing transport. These rules replace the Drive setup and upload instructions for a local receipt.

Keep the existing inbox envelope, filename, declared paths, hashes and source pins. Start with a v5 reveal draft and the order limits. Resume after a published commission for internal templates or after a confirmed raster for context originals. Return the exact local draft without qualification. The writer derives the image delta again and compares every field. Do not supply choices or acceptance decisions. For v2 motif and background intake preserve the record brief. Apply the bound wishes to the new images, with the background correction request in `correction.change`.

- For motif deliveries add `request.intake` containing `images` with asset, findings, slot, preview_sha256 and binding per row. Use [template assessment](#synthetic-image-intake-b2a) data only. Bind the immediate correction and cumulative image_corrections when requested, or send reassess alone for the named retained original.
- For background deliveries use `request.intake` with images, policy, correction and rounds as checked by [context intake](../../tools/production_offer_context.py). The inner file reference names `<id>.png`, the target is `content/authoring/<job>/data/context/<id>.png`. Keep the inbox source filename. For a correction send one image, `policy=null`, `correction={basis,change,continuing}` and one or two rounds within the remaining budget. Supply only the description in `images[].label`. The writer adds the source prefix. Prepare all published offer IDs and assess each unjudged output before offering a choice.

## IMPORT-01 · Purpose and responsibilities

ChatGPT creates and corrects native image originals, actually reviews them and supplies the domain information. The connected Google Drive connector transports original bytes and a small machine-readable delivery into a private folder. Native file references are passed to the connector programmatically. No Base64 image payload in the model context, and no reconstruction or re-encoding as transport. Drive for desktop provides this folder on Windows. The installed PW app receives the files automatically, checks the bound delivery and publishes it with the shared [builder/publisher](PW_B_CONTRACT.md#build-selection-and-safe-update).

The data path ends only at the independently read-back work commit with its release assets. A Drive upload confirmation only means „bereitgestellt“ (provided). The canonical current production record stays the only domain authority. A local intake file, a manifest or a transport receipt is no second editable production.

No regular manual file, ZIP or JSON handover. No model API call from PW, own upload service, public Drive link or new Drive API login. The app uses the set-up local folder and embeds no Drive connector; the publisher's existing Git/REST access is used. Missing capabilities or permissions stay concrete prerequisites; the transport studies grant no extra rights.

## IMPORT-02 · Supported phases

The first vertical slice covers all three creative image roles of new productions started after the CAT-CONS cutover and currently supported.

| Production phase | Delivery content and effect |
| --- | --- |
| Step 1 · final images | New single originals, briefing, origin/rights and actual review findings; creation or bound correction of the reveal offer. No selection of future images yet. |
| Step 2 · motif template | The chosen reveal stays bound; new motif originals, protected features and complete parameter proposals. An explicitly declared reveal choice may be taken over; motif and parameter approval are never derived from the file intake. |
| Step 3 · raster offers | The existing [remote/domain core](PW_REMOTE.md) stays responsible for computation, proof, difficulty and original delivery. Corrected creative input files use the bound step 2 delivery. PW-IMPORT introduces no second raster procedure and no arbitrary import of foreign raster or proof files. |
| Step 4 · background | Native context originals and corrections, required profile data and actually performed review verdicts. Existing preparation and checks are reused; an existing raster choice stays bound. After publication, preparation and rating go through the existing remote path. |
| Step 5 · completion | PW-FINAL takes over published, qualified inputs and the actual final decision. If the review finds a creative correction need, the new delivery runs in its affected phase; afterwards only affected decisions and evidence are renewed. |

**Step 4 facts.** Intake of the original, HP-W2 preparation and review of the actual output are different facts. After publication, the ChatGPT actor can use the existing `step4 prepare` and original delivery operations and then bind its rating to exactly those bytes. A merely imported original is never output as prepared or selectable. The rating then uses the existing remote assessment on the actually prepared state; it sends no second delivery against the already used intake binding.

The order may already contain the technical continuation after a confirmed import. The same actor then continues when the result is reachable, without another routine confirmation. If the local app is off or synchronization stays open, the result is „Übernahme ausstehend“ (takeover pending) with the actual resume point. No invented automatic chat continuation.

Later maintenance of already registered IDs stays with the puzzle editor and its revision contract. The transport is reusable, but `PW-IMPORT-A` adds no extra writer for registered reveals, backgrounds or catalog data. No migration of old WIP states.

## IMPORT-03 · Setup and the actual order

**Setup.** In the settings, the user saves the private Drive root folder and its local intake directory. The cloud folder ID is a non-secret order binding; the Windows path stays local setup and is never output as a cloud source. The app Git cache and the own full Git base live outside the synchronized intake. No personal paths or credentials are stored in the repository.

**Activation and the puzzle folder.**
- „Auftrag starten und kopieren“ in the production area activates exactly one intake. For a first start, confirm any direct work is resolved. PW checks the same UUID-derived ID and generation as direct start, publisher access and the free namespace, then stores the mapping and receipt together. A mapped draft instead requires the original binding. On an uncertain reply read the saved receipt before retrying. Never regenerate its prompt. Every new order binds a direct child folder with this ID.
- ChatGPT searches through the Drive connector, fully paginated, for all direct matches with exactly this name and `trashed=false`, including non-folders of the same name. The actor checks name, type and parent ID of each match. It reuses one clearly matching folder; if none exists, it creates it once and reads back ID and parent binding. After a lost response, it resolves the mapping again before another create attempt. Before the upload, it checks again and uses the actual child ID. A non-folder of the same name or several matches block the delivery.
- PW waits for the synchronized child directory. A changed setting applies to newly started orders; flat deliveries begun before the update finish in the originally bound intake.
- The action states clearly that matching results are checked automatically and published as work state. On the server, it binds repository, job, phase, concrete intent, expected work state, allowed content change and the actually declared selection and finding decisions. One-time folder setup, passive preview and mere copying have no domain write or approval effect. The app must not hide this difference behind an unchanged copy button label.

**What the start declares.** The actual start action may at the same time declare a candidate decision that is already chosen and shown. It grants no selection of future bytes and no final acceptance, integration, merge or retirement authority.
- „Arbeit wieder aufnehmen“ uses the open bound order. Without an open order, PW binds a still open reveal or motif offer at the current record in the same puzzle folder. Existing valid statements stay in force.
- A new preselection for the next phase requires „Fortsetzen / Entscheidung senden“ with a variant qualified for it.
- Noted selections and finding changes stay in the interface on resume. The supplier must not claim extra statements or authority extensions.

**One intake per job.** Each job has at most one active intake order; other jobs may wait independently.
- Cancelling or replacing an intake invalidates the old order ID but keeps unsaved files. A restart keeps the active bound intake.
- In the production selection, the current Git state and its intake appear together. The main area holds preview, copy and, if needed, the safe continuation. „Automatische Übernahme abbrechen“ invalidates the binding after confirmation; external chats, originals, Git states and motif texts stay.
- Before switching to Codex, clarify originals, correction use and the current source. A confirmed publication loads the matching remote state if the selection is unchanged; with open inputs, the switch is explicit. A completed receipt goes away after the mapping; a cleanup remnant stays separately resumable. Changes to the matching production base are rechecked before publication.

An intake order takes over at most one effective delivery; its ID is then used up. Another inbox correction or a pure rating update needs a newly activated order at the current published state. The receiver never binds an old order automatically to a later work head. The already commissioned remote continuation after step 4 uses its own existing expectation and resume contract.

**The copied ChatGPT order.**
- It names image role, action and end state. It points to AGENTS and this contract, especially IMPORT-02/03/04/07, at the fully bound `source.main_commit`; the routed authoring and image sources apply from the same rule base.
- An existing job gets a fixed HTTPS link to its canonical record at `source.work_head`; for a new job, the bound new briefing and the bound limits are in the order instead.
- The full `source` binding, request ID, job, role/intent, required target, Drive root folder ID and canonical child name stay. New selection and finding statements and reference identities are carried in full; existing domain data, decisions and budgets are read from the record. Only meaningless optional empty values are left out of the readable projection; the internal order and the mandatory fields of the delivery envelope stay complete.
- The general procedures are in this contract, not repeated in the prompt.

Only a new activation creates and saves the text. Display, copy and restart use the same saved string, even after a template change or changed settings; this also applies to a text version saved earlier. The source check before publication stays in force: changed main rules can block such an order. A new order needed then is activated deliberately at the current state, never rebound automatically.

**New inputs and the reference image.**
- The receiver binds new motif hints, raster wishes per axis, explicitly cancelled requirements, motif template wishes, correction text and context wish to the chosen image role and action.
- For a new job, the fully bound briefing is taken over unchanged. For existing jobs except [v2 motif and background](#four-step-originals), the previous briefing stays unchanged; only a non-empty bound addition is appended with exactly two LF characters (`\n\n`). An empty addition does not change the briefing.
- The normal order path binds name, byte count and SHA-256 of the chosen PNG/JPEG reference. The user attaches the file natively in ChatGPT when sending. Before generating, the actor opens the actual attachment, checks all three values and documents the required origin. A missing or ambiguous attachment blocks the dependent generation.
- In the first reveal delivery, exactly this reference is allowed and required as an extra `input` asset. Follow-up orders use the active published sources.

## IMPORT-04 · Closed delivery envelope

A delivery consists of exactly one manifest and the new payload files it references. The existing builder request is embedded, never reinvented. The manifest is UTF-8 JSON without duplicate keys or non-finite numbers; unknown fields and unsupported versions are rejected.

Format `picross-production-inbox-v1`, with exactly these fields:

| Field | Type and meaning |
| --- | --- |
| `format` | Exactly `picross-production-inbox-v1`. |
| `delivery_id` | Lowercase canonical UUIDv4; immutable identity of exactly this delivery. |
| `request_id` | Lowercase canonical UUIDv4 of the locally active order. No authority of its own. |
| `repository` | Exactly the confirmed production repository `venomenon328/picross`; diagnosis adapters stay outside the shipped app. |
| `puzzle_id` | Closed current PW-B ID, already bound by the order, also for a new job. |
| `phase` | Exactly `reveal`, `motif` or `background`. |
| `source` | Exactly `main_commit,work_head,record_sha256`: full lowercase 40-digit commit SHAs and a 64-digit SHA-256. `work_head` and `record_sha256` are null together only for a new job, otherwise both are set. |
| `request` | The full `picross-authoring-current-request-v1` request per PW-B with `format,record,expected,files` plus `intake` exactly for [v2 motif and background](#four-step-originals) deliveries. Use the local draft of the bound predecessor. For a new order, first create the empty structured draft with `current_authoring.new_draft()` and then add the originals. The regular first creation binds the external v5 production draft with the v4 asset role; inbox delta and writer check the same first-draft binding. `expected` equals `source.record_sha256`. |

`source.main_commit` binds the rule and catalog base read; work head and record hash bind the job being edited. All values must match the saved local order; a matching UUID alone is not enough. The receiver checks the actual record delta against phase, intent, new inputs and declared decisions. No arbitrary fields, authority or foreign IDs may be smuggled in by replacing a whole record.

**Limits and files.**
- The manifest is at most 2 MiB; the embedded record stays at most 1 MiB. Other file, count, depth and decoding limits stay as defined in PW-B.
- `files` names only new required payload bytes. Already published files are referenced with their existing binding and fetched selectively. New PNG originals are byte-identical generator output; technical derivations stay explicitly their own files bound to the input.
- Manifest name: `<delivery_id>.json`. New local source file names: `<delivery_id>--<sequence>.<type>`, with a consecutive positive decimal number without leading zeros. The type is `png`, `jpg`, `jpeg`, `svg`, `json` or `txt` and must be allowed for the concrete role in the current PW-B contract. `source` in the file entry is exactly this plain file name; the target `path` stays the checked own PW-B file binding.
- Never resolve names by a similar file name or the newest timestamp. Duplicate names, case or Windows aliases and contradictory delivery IDs are errors. Subdirectories, archives, links and special files are not followed as payload of this envelope.

**Upload order and conflicts.** The producer uploads the payload files first and the finally created manifest last; after that publication, the delivery is not changed. A corrected delivery gets a new `delivery_id` and must still match the active order. The receiver must not rely on the order of the Windows intake. If several different deliveries exist for the same order, the takeover stops as a conflict; it never guesses the first, newest or last fully synchronized variant. An invalid delivery is only superseded by an explicitly replaced, freshly bound intake order; a technically identical repetition keeps its delivery ID.

The intake ID is kept in the bounded current operation state, not through mandatory fields or permanent histories in the production record. A machine-readable validator for this envelope and the mapping to the existing builder belong to the implementation; the executable envelope check is in [inbox_contract.py](../../tools/production_workspace/inbox_contract.py).

## IMPORT-05 · Intake, integrity and publication

1. At start and while orders are active, look for matching manifests. File system events are a hint; a bounded rescan must also cover missed events and a PW that was switched off. The manifest itself may be only partly synchronized: an incomplete or changing JSON read does not use up the order, and after a new complete read it is checked again. Fully read contradictory content stays a concrete error.
2. Missing, locked, offline-unreadable or still incomplete files show „Wartet auf vollständige Dateien“. Actual reading may hydrate normal Drive streaming files; opening them manually or pinning them offline beforehand is no prerequisite.
3. Only fully read bytes are checked, with size and SHA-256 of every file entry and the actual file format and decoder. Differing complete content stays blocked; no comparison by metadata or size only. Waiting budgets end in a resumable status, never with data loss.
4. Create an own stable work copy outside the synchronization. Checking and publishing must use exactly the same bytes. A source change during reading, copying or publication must yield neither mixed snapshots nor an unnoticed second version. This also applies to the manifest bytes and their saved delivery hash; never reread a changed manifest later for the same mutation.
5. Before every write, check the saved order, a fresh remote and catalog source, the expected work head, record hash, release generation and allowed changes. Foreign progress on the same job stops with a concrete conflict. Independent main progress requires a fresh domain comparison; no blanket new image approval for identical content and no automatic rewrite of the expected job base.
6. Use the existing builder, qualification core, [PW-LOCAL](PRODUCTION_GIT_WORKSPACE.md) and `tools.work_publish`. Only own needed original assets and the current record and index are published; original bytes stay outside Git history. Pre-upload object checks, shared locks, atomic expected-head binding and separate read-backs stay binding. When write access is taken, PW shows the waiting step; after release, the installed writer rechecks the activated order. On timeout, intake copy, draft and the step reached stay for the same order.
7. Success requires the read-back work commit, the current record and release assets bound by bytes and identity. PW takes over the published view with a visible refresh note; existing unsent inputs are never silently transferred to new sources.

The local writer runs only installed trusted tool modules. Production record, delivery manifest and data checkout supply no code, shell parameters, free download or Git targets, or deletion paths. Session, origin, path and product identity limits still apply. The Git/REST identity is chosen deliberately before the operation; no new token storage in browser, manifest, record or log. Public read access alone proves no write capability.

## IMPORT-06 · Quality and decisions

Transport check, technical qualification, actual review and human decision stay separate. The shared builder computes the required technical facts on the originals; success claims sent along are no check source. The actor supplies only actually performed review verdicts with a concrete candidate and byte binding. Unknown findings stay unknown.

The blocking core requirements and allowed detail acceptances for reveal images are in [Quality §3.1](../production/PUZZLE_QUALITY.md#31-abschlussbildphase) and the matching [image type norms](../production/images/README.md). [Step 1 §2.4](../production/authoring/PUZZLE_AUTHORING_STEP_1.md#24-abschlussbildauswahl-und-abstraktionsfreigabe) and the shared image correction govern the further correction needed: an offer of three is never filled up with deficient candidates. The import applies these rules without a second quality table. Raster previews are not measured against reveal style rules.

**Correction budget.**
- For `offer`, the producer reports the actual cumulative use in `budgets.used.image_corrections`. The allowed range runs from the published previous value (null for a new job) up to and including the bound limit. This applies to reveal, motif and background offers and their additions.
- For `correction`, the same counter rises by the actual rounds (at least one, up to the limit). Append exactly one successor of the bound basis, with a new ID, unused payload paths and changed original bytes. Preserve the source and unrelated candidates, bytes, findings and instructions after applying the actually declared finding decisions. Only the successor receives new review evidence and permitted immediate PW-FIND carry-over. Reopen a selected basis only with the valid new delivery, following [PW-B](PW_B_CONTRACT.md#candidate-corrections-and-visible-identity); no selection of future bytes. The number of rounds is independent of the number of files.
- `assessment` leaves bytes and use unchanged.
- A new job takes `limits` and, if present, `raster_flow` unchanged from the binding into its first record ([PW-B](PW_B_CONTRACT.md#activated-raster-flow-pw-raster-b)).
- All limits, other counters and budget decisions stay unchanged in all three intents. The receiver checks the value range; the producer reports the actual use including unsuccessful internal rounds.

An offer that can be saved under the phase contract with one valid original stays an open selection even with the budget used up; further corrections then need an extra valid authority. If no deliverable new original remains after an unsuccessful round, the producer reports the state as open or blocked. An intake still requires commissioned originals where the intent needs new bytes.

Unqualified intermediate states may be saved per the current phase contract and stay visible as such. They do not count as finished offers and trigger no automatic phase progress. Submitted graphics with check tables are illustrations, not machine check results. Alpha channel range, edge pixels or byte equality alone replace no visual check. The transport changes no alpha or colour data to seemingly fix a finding.

The domain quality norm stays [PUZZLE_QUALITY](../production/PUZZLE_QUALITY.md) with the [image type norms](../production/images/README.md). The shared qualification core checks free and visible PNG areas; the sighted actor judges the drawn execution on the original.

## IMPORT-07 · Resume and bounded cleanup

A newly activated order at the confirmed successor opens the own import worktree through [PW-LOCAL](PRODUCTION_GIT_WORKSPACE.md). The saved predecessor state is pulled there and the needed originals are loaded. If a concretely bound unpublished build was confirmed stale and revoked, its work and intake bytes stay; for unsaved work bytes, a separate sparse worktree of the same writer is available.

Before mutations, save the current operation state: order and delivery hash, bound inputs, publication intent and expected and observed ref and asset bindings. No second production history. After a lost response, first read back selectively; take over a confirmed own publication, never blindly upload again or create another job.

If the receiver finds a foreign successor commit for a saved build, it checks the local worktree, the publication journal and the remote record. With a confirmed unpublished build, the order can be revoked and bound anew at the fresh state; the earlier worktree and the bound intake copies stay. With an unclear publication outcome, the resume with read-back stays required.

An identical repetition of the same delivery at most continues its open step. Different bytes under the same delivery ID are a conflict. Used or revoked orders must not publish again, even after the receipt is removed. The small current receipt may stay only as long as display, read-back confirmation or resume need it.

Only after confirmed GitHub publication may the unchanged intake files and the manifest belonging to exactly this delivery be removed automatically. This bound cleanup belongs to the deliberately started order; no extra routine confirmation. Before removing, check identity, path and bytes again. Files changed afterwards, foreign files and whole intake folders stay. An error keeps the sources still needed.

Publication success and cleanup remnant are separate. A local deletion proves no immediate cloud deletion or trash emptying. Delayed Drive synchronization is not compensated by a second cloud API or precautionary repeat uploads. After a restart, open own publication or cleanup remnants stay reachable.

The existing authorized removal of discarded work release alternatives stays with the publisher. Removing a whole production, release/tag retirement and general workspace cleanup are never derived from the intake order. App stop and update wait for a safe boundary or leave a concretely resumable own state.

### Synthetic image intake (B2a)

Only isolated Python tests call `inbox_writer.build_offer(..., synthetic=True)`
with a trusted `test_only=true` [v2 order](PW_B_CONTRACT.md#synthetic-first-offer-record-pw-rasterv2).
Bind request UUID, puzzle, flow, phase and source (main commit, local record
SHA-256 and separate published SHA-256 where applicable) outside the delivery.
Start with null pins, reveal phase, title, category ID, brief, limits and
images. Then use motif phase with either the pre-existing choice (ID, mandate
and bound decision) or additional images. Each trusted image entry carries
the asset and its findings. Templates also specify slot, preview SHA-256 and
template binding over the assessment including its concrete findings.

Supply local filenames by ID and only the commissioned open values, or
send the existing envelope with one extra synthetic field `order_sha256`
(canonical digest of that trusted order). Use `inbox_contract.offer_request`
with explicit synthetic mode to derive the request. The receiver reconstructs
it independently, checks new PNGs and rejects any other delta before writing.
No live order, upload, publication or UI path accepts this extension.

Resume from the confirmed predecessor bytes and matching local builder
mirror. For remote continuation, supply the published bytes and synthetic
release reader as well as both independent pins. Reopen and verify hydrated
originals before deriving the next request. An upload alone grants nothing.
Keep the original order, pins, predecessor and files for identical journal
retry. Stop on foreign progress.

## IMPORT-08 · Delivery scope and shared further development

`PW-IMPORT-A` covers order binding, producer contract, local intake, builder/publisher connection, display, errors and resume, and the actual Windows packaging. A folder watcher or an isolated JSON parser alone does not meet the package. Needed writers and resources belong in the checked frozen/MSI payload; code from a user checkout does not replace them.

PW-IMPORT provides only the writer and operation building blocks needed in common. PW-FINAL reuses them and adds its bounded completion controller. No two Git stores, competing locks or publishers maintained in parallel. The existing read-only view stays bound to published snapshots.

Mandatory sources and active descriptions are adjusted with the implementation to the state actually supported: PRODUCTION_WORKSPACE, PW_B_CONTRACT, PRODUCTION_GIT_WORKSPACE, PW_REMOTE, affected authoring and quality sections, the Windows payload and update contract and the tool guide. Test needs, concrete introduction evidence and open gates are only in the issue/package.

The local receiver checks at most 1024 directory entries and 32 possible manifests per pass. Beyond that, the delivery stops for clarification.

Concurrently authorized inbox and FINAL orders of different jobs can progress independently up to the confirmed checkpoint. Stop and update wait for active writers and their read-backs ([coordinated writer switch](PRODUCTION_ISOLATION.md#c-ausrollen-und-zurücknehmen)).

For v5 use [PW-B](PW_B_CONTRACT.md) suggestions in the first reveal and motif offers. Send the actual selected image binding in step 2. Other phases preserve the component. Do not copy approval into an offer. Manual saves use the inbox phase `info` without Drive. The local order retains the edit and exact work head, main and record hash through restart. Resume readback after an unknown result. On a conflicting predecessor reload and compare before saving again. Never replay a stale delivery onto another head.

## Internal templates in v2

Approved [step 2 target](../production/authoring/RASTER_OFFERS.md#internal-step-2), pending coordinated activation. The current Four-step originals route remains in effect until then.

After activation the production actor handles internal templates without a PW inbox, receipt or app writer. Codex uses the bound production workspace. ChatGPT transfers the originals to the worker under the same mandate. Both paths verify job, predecessor, generation, mandate, exact files and assessments before derivation. Preserve the existing publication checks and original retention. Never use user app state or launch PW. Resolve outstanding receipts before switching paths. Other image phases and five-step jobs keep their existing routes.
