# PW: production assistant

**Generation boundary.** [Four-step cards](../production/authoring/RASTER_OFFERS.md) apply only to `pw-raster/v2`. The five-step operations below retain their original meanings. The PW reader verifies v5 originals and qualification before displaying v2 offers. New regular PW orders bind v2 only at receipt activation or [direct start](PRODUCTION_GIT_WORKSPACE.md#entry-and-resume) before image generation. Local copy grants no authority. Resume with the original flow and limits. Stop on a mismatched client or worker and resume with the pinned generation.

In the selection, the assistant shows the bound offers. For background offers, the image shows the prepared PNG file. Missing prerequisites and concrete findings are shown at the candidate. The combined final decision uses the revision on display.

UI labels are quoted in German as they appear in the app.

## Scope and sources

- **Status:** active contract for the interface, local Git and image access, and the view projection.
- **Normal production:** only the [authoring source route](../production/authoring/PUZZLE_AUTHORING.md#11-pflichtquellen-nach-phase). This overall contract is not general mandatory reading for production.
- **Closed authoring and projection forms:** [PW-B](PW_B_CONTRACT.md).
- For the writing actor, [PW-LOCAL](PRODUCTION_GIT_WORKSPACE.md) sets up the shared Git base, and the [remote entry](PW_REMOTE.md) orchestrates the same domain core. The app uses its own read cache.
- **Current view and delivery:** [PRODUCTION_CURRENT_VIEW](PRODUCTION_CURRENT_VIEW.md).
- **Installer and update channel:** [PW distribution](https://github.com/venomenon328/picross-pw/releases) and the [update contract](PRODUCTION_UPDATES.md). The actual migration state is in [#931](https://github.com/venomenon328/picross/issues/931).
- **Approved decoupling:** [PW-ISOLATION](PRODUCTION_ISOLATION.md) describes the A transport for two roles and the later operating targets for write areas and app distribution. The current operating path stays authoritative until the respective package is done.
- **Image design and profiles:** [image norms](../production/images/README.md) and [background technique](../production/PUZZLE_BACKGROUNDS.md).

Under „Einstellungen für Google Drive“ the user saves the root folder ID and the synchronized Windows path. The normal [intake order](PW_IMPORT.md) uses the selected production, the structured builder, its own PW-LOCAL store and the Windows environment token taken over at start. FINAL shows the chosen source before execution and keeps it when continuing. The published view stays read-only. The [step 5 writer PW-FINAL](https://github.com/venomenon328/picross/issues/907) is its own subsequent scope.

## 1. Order, precedence and limits

The owner confirmed a local production assistant, started by launcher or script, with automatic Git and file access, visible original images, a reduced interface and five consecutive production steps. Manual image/ZIP and routine JSON imports are no longer a regular transport. One-time repository setup is allowed.

**Later clarification:** existing WIP states need not stay readable. There is no migration order, no import of old sessions and no old production mode to maintain in parallel; no compatibility matrix and no new legacy-data regressions are prerequisites. Reusing proven current data forms is allowed but promises nothing for old jobs. This order deletes no existing WIP files. Already integrated content, saves, IDs, rights and compact historical evidence are not a WIP compatibility burden and stay unchanged.

The current data forms and the protection of already bound mono previews are in the [PW-B contract](PW_B_CONTRACT.md#raster-preview-and-binding). The separate [puzzle editor](PUZZLE_EDITOR.md) edits existing game content; the assistant creates no competing content writers.

## 2. Production phases in the interface

[Authoring §1.1](../production/authoring/PUZZLE_AUTHORING.md#11-pflichtquellen-nach-phase) owns the phase route and decisions. The interface shows exactly the phase that is due and its actual readiness. [PW-B](PW_B_CONTRACT.md#phases-and-authority) defines technical phase conditions, null values and state transitions. A click or a copied order is not an image, raster or final approval.

The five areas are final images, motif template, raster offers, background, and completion/integration. Background tasks appear only in step 4; an internally needed `pending` is not a user blocker before that. A decision that is already valid is not requested again; an open background choice and the final order may travel together under PW2-B.

## 3. Interface and data authority

For repeatable usability checks, see the [PW task and function matrix](PW_UX_TASKS.md).
For the planned redesign, see the [decision and recovery matrix](PW_FLOW.md). Its targets do not change the active workflow.

The normal entry shows running productions, their state in plain words and the next due action. A selected job has a compact five-step display, the current work area and one primary action. The main interface is not an equal-ranked collection of all prompt cards, search filters and schema fields.

**Briefing and controls.** Across both supported flows, keep field errors, findings, candidate differences, approval effects and the collapsible order preview visible or accessible. Omit standing instructions, dispatch advice and repeated option summaries. Explain edge trimming on demand. Show the separate attachment reminder only when a reference is selected.

- Place „DE / EN · Texte“ to the right of the title with a gap. Wrap the action to its own line when needed and keep long titles readable. Omit „Motiv beschreiben“. Start „Motiv“ at one line and „Motivhinweise“ at two. Grow both on typing, paste and reopening. Label the file control „Referenzbild“.
- Wherever raster wishes are editable, keep both groups expanded side by side and wrap by group on narrow screens. Group „Breite“, „Höhe“, „Maßvorgabe“ and separately „Farbmodus“, „Farbzahl“, „Farbvorgabe“. Avoid repeated units. Default each precision independently to „Ungefähr“ and allow „Exakt“.
- Use labelled spin controls for both axes and the foreground count. Support typing, visible step buttons and Up/Down keys. Either direction from empty starts at the valid minimum. Allow Delete and Backspace to clear. Preserve empty values through blur and draft reload. Scrolling never changes a value. Show invalid input at its field without silent substitution. Equivalent valid inputs yield the same order and approval requirements.

<a id="pw-ux-b"></a>
**Importing an idea.** „Motividee einfügen“ beside „+ Neues Motiv“ reads the clipboard only on request. If reading is unavailable or denied, offer manual paste and cancellation. Apply the same [PLAN-WEB row contract](PLAN_WEB.md#pw-ux-b) to both paths. Ignore late replies after navigation, edits or a newer request. Validate the entire row before switching. Failure or cancellation leaves the selection, inputs and drafts intact.

Use the normal draft switch and storage rules. Create one fresh, editable local draft with its own UUID. Map name and hint to „Motiv“ and „Motivhinweise“, carry over both axes and mode, and use the default precisions where applicable. Leave foreground count and reference empty. Keep personal executor and directory preferences. Import never starts, binds, synchronizes or publishes a production.

**Production areas.**

- **Start:** motif and an optional reference image. Further design wishes on request. Raster size, mode and colour count may be given early as constraints but are not mandatory for final image generation.
  - The optional motif hints field reaches the first order unchanged. A stored filename or hash cannot provide file bytes. Reopening requires a fresh pick and byte check. Attach the original separately in chat.
  - The foreground count may be empty or 2–8. Allow 1 only with open mode and exact colour precision. Mono hides and excludes both count and colour precision. Returning to colour offers the previous valid number and precision for explicit restoration in that form only. Discarding a brief, accepting an editorial suggestion into the form or discarding editorial input allows one local undo including evidence and justification. Editing, saving, leaving the binding or restarting invalidates it. Undo never dispatches an order.
  - The optional raster preferences distinguish width and height in cells, the precision of the filled axes, mode, and the foreground colour count with its own precision. The colour count can be set even when the mode is open.
  - Wishes are recorded in the motif briefing of the production order and can be made concrete during final image selection for the motif order.
  - Each axis independently accepts an empty value or 1–50 cells. Open axes are decided to fit the motif and never replaced by 0, a square side or an old cancelled value. Each axis has its own explicit cancel choice. Early partial sizes belong in the published motif briefing; concrete rasters have two sizes.
  - Once the parameter corridor is proposed, changes go through correction. Limits and the always coloured final illustration follow [Authoring §2.1](../production/authoring/PUZZLE_AUTHORING_STEP_2.md).
- **Motif/raster phase:** configuration, protected features, real image comparisons and clearly labelled raster options. Size, colours and difficulty are result data, not technical inputs to copy.
- **Background phase:** optional context wish, three isolated image cards, original large view and a clear choice or correction. No engine view.
- **Completion:** the chosen raster, final image and background, plus the final acceptance or integration authority that is actually still missing, in one compact overview.

**Candidate identity ([PW-CANDIDATES-A](https://github.com/venomenon328/picross/issues/1152#pw-candidates-a)).** Show each actual candidate ID visibly alongside its description on image/raster cards, large views and accessible descriptions, correction/rating selectors, choice/status summaries, completion comparisons and copied orders. Equal descriptions must remain distinguishable without opening technical details. New corrections show their immediate source per [PW-B](PW_B_CONTRACT.md#candidate-corrections-and-visible-identity); use existing ID/label data, no second naming scheme. Technical before/crop views remain labelled views of their candidate, never new selectable candidates.

Revisions, checksums, package paths and commits come from the sources and stay expandable/copyable, never mandatory editable fields. When sources are missing, use actions such as „Veröffentlichung fehlt“ or „Neuere Ergebnisse laden“, never "enter a 64-digit hash". A defect stays visible; the interface never guesses values.

System/light/dark theme, keyboard focus, labelled controls and sensible window resizing are part of the tool; it need not copy the Godot book interface. Image views keep the aspect ratio, offer zoom and a large view, and a neutral check background for transparent images. Never use unmarked converted images as approval originals.

Git holds the production data. Browser and application settings hold only setup, view and intentions not yet sent. There is no second independently editable production database. An imported success status or a checked file checksum is not a fresh logic check, rights clearance or human acceptance.

**Reopening.** The detail view shows the actually published raster wishes and the corridor handed down as approved separately. The only source is the current record under PW-B; a status word proves no human approval. Single wishes that map unambiguously prefill the raster fields; other forms and multiple options stay fully readable. Missing structured single values say nothing about free wishes in the motif briefing. Full parameter originals and the published motif briefing are collapsed on first opening a binding; summary, source status and errors stay visible above them. The current briefing is in the checked record. Missing or contradictory originals are errors.

**Published states.** Each puzzle ID has exactly one main entry and a separate version/source choice per the [current view handover](PRODUCTION_CURRENT_VIEW.md).
- In configured remote mode, only the chosen remote sources lead, even with local lead or divergence. The valid tip of the assigned production branch takes precedence over main; actually open main-only work stays reachable. Normal continuation needs no version or source choice.
- IDs with the same title stay distinguishable. Saved motif texts and their discarding stay secondary local inputs, not running productions. Without an active selection, an explained empty state starts; old texts never open automatically.
- Passive search preserves the active view. Failed or pending updates block fresh dispatch from stale work. Switching productions preserves unsent fields, choices, findings, expanded sections and scroll in this tab without a dialog. A result load with edits still asks first. Closing the tab can lose unsaved work.
- Match the production ID, generation, revision, source and ref, commit, record, offers, candidate roles, findings and original bindings. After handle rotation verify the new detail before restoring anything. On change, compare earlier entries separately. Confirm transfer or discard explicitly. Changed offers require fresh choices. Never replay a confirmation, removal or order.
- Show the target or its loading state within 100 ms. An unchanged warm view with images is usable within 250 ms without fetching details or images. Keep six recent details (enough for repeated three-way comparisons) and at most 48 decoded-verified image blobs totalling 64 MiB (several multi-card views or one maximum-size original). Active URLs live until the view closes. Eviction leaves inputs intact. Ignore late replies and offer retry at the target.

## 4. Source, synchronization and snapshot

### 4.1 One-time setup

The launcher receives exactly one existing local project checkout and a separate own state/cache folder.
- The primary entry is the per-user Windows x64 MSI built from the app image with `Picross-Start.exe`, a private Python/Pillow/Tcl/Tk runtime and all needed unchanged readers from one build commit. No global Python or Node and no runtime download.
- Git with `--no-lazy-fetch` stays an external prerequisite. Reuse the existing login and report errors early in German. Native setup and status, opening the browser and an orderly stop are included.
- The CMD stays a developer fallback with a trusted program checkout.
- The full [P4 decision](https://github.com/venomenon328/picross/issues/588#issuecomment-6825638437) and the [build and delivery binding](../../tools/production_workspace/WINDOWS_BUILD.md) are authoritative.
- The state folder is never in `content/`, `game/` or a foreign worktree. [WORKSPACE](../dev-rules/WORKSPACE.md) applies; personal paths are never committed.

**Branch scheme.** New PW productions use `content/pw/<puzzle_id>`, for example `content/pw/pz-eule`. A production keeps its branch; its revisions stay in the existing store. The puzzle ID is `pz-` followed by lowercase letters and digits with optional hyphens.
- The default selection is `main` and `content/pw/*`; explicitly smaller subsets are allowed. Other production branches are neither synchronized nor searched.
- On a production branch, the assistant reads only index entries of the puzzle ID bound in the branch name.
- The valid catalog at the bound `main` decides the permanent hiding of already registered IDs before work branches are scanned and main records are read (PW2-C). For this catalog binding, main is read even with a narrower work ref selection.
- The production actor publishes new PW handovers on the matching branch and closes it after confirmed integration per Authoring step 5 §9.

The unchanged old default setup `main` + `content/*` is narrowed once in the own state to the new filter. Other old selections are rejected with a clear request to set up again, never silently widened. The new reader uses `git-cache-pw-v1` and its synchronization status; an existing old cache stays untouched and is not searched. If needed, the user picks a job or source state, never single image paths. Git revision and production revision are different identifiers.

### 4.2 Read-only towards the project

The service reads **committed objects**, never unchecked mixed working bytes. A dirty user checkout may be connected; its changes stay untouched and are never shown as published state. A local commit is readable in an explicitly set up local diagnosis mode, which implies no remote reachability. An existing local mode is not switched to remote automatically. In remote mode, local refs stay available for P2 and targeted diagnosis without deciding the active selection.

One-time setup offers „Nur lokale Gitstände“ or „Mit konfiguriertem Remote aktualisieren“. With the second, the chosen refs are fetched into an own Git cache at start and through a clearly labelled refresh action.
- The browser opens before that work. A single background operation reports progress and also reports a failed end. Status and existing image views stay reachable meanwhile. Refresh never starts a second parallel search.
- This is cache maintenance only. Apart from the separately confirmed local ref cleanup in §4.4, there is no write operation in the user checkout: no pull, checkout, reset, stash, add, commit or merge. The only push is the conditional remote removal in §4.4.
- No automatic authentication change. Use the existing Git login; never put a GitHub token into HTML, browser storage, prompt or log.

Remote and allowed refs come from the deliberately confirmed setup, never from a production package. There is no freely parameterizable Git or shell API. Commands are argument lists without shell evaluation; submodules, hooks, external filters and arbitrary remote helpers are never run as part of the read path. Cache maintenance must not delete foreign Git refs. On offline, authentication or catalog errors, PW shows the last successfully bound list state as stale; on restart its saved commits apply. Without a bound state, PW shows the load error.

### 4.3 Consistency

Before display, resolve every ref to a full commit SHA. Index, current record, derived view and images of that view are read only from this snapshot or from historical commits explicitly bound in it. Never mix `main` from a moment ago with an image from a later head.

Identical ID/revision bindings from different refs may be merged. Different bytes under the same ID/revision are a conflict, never a reason to guess by file name, timestamp or the largest revision string. Different offered raster revisions stay offers; a newer revision is never chosen or approved automatically.

A ref change while viewing leaves the active view unchanged. The interface reports a newer state and loads it fully on request. After a job or revision change, old image responses must not overwrite a new card. Historical image references are resolved from reachable Git objects when needed; missing objects are errors, not a request for a single image upload. There is no general archive browser for old WIP.

The own cache fetches only the chosen branch tips, with shallow history and without image blobs. Explicitly bound historical commits and needed blobs are fetched selectively. Unchanged index and projection findings are reused, bound to the commit, in a bounded process cache. Status requests read only the last finished list state and start no new Git search.

### 4.4 P2: explicitly confirmed production removal

[P2/K07](https://github.com/venomenon328/picross/issues/588#issuecomment-6808562897) allows exactly one user-initiated exception: removing the complete selected remote production branch `refs/heads/content/pw/<puzzle_id>`. No single revision is deleted, and no content files, worktrees or main integration are removed. Production, publication and approvals stay with the actor.

**Preview.**
- The preview resolves job and current list snapshot on the server. Only a conflict-free remote source with an exact ID/branch binding is allowed.
- In production, only the deliberately configured GitHub remote `venomenon328/picross` over HTTPS or a normal GitHub SSH URL is enabled. Purely local sources and other remotes stay readable, but their removal is locked. Local bare remotes are allowed only through a controlled test adapter in isolated checks; neither setup nor HTTP API has a switch for that.
- The preview names repository, source type, exact ref, fresh remote SHA, all visible revisions of the branch, local SHA and worktrees, PR findings and states present on main. Effective fetch and push targets are checked; hidden push targets, multiple targets, URL rewrites and redirects are rejected. GitHub repository identity and public visibility are verified read-only.
- The paginated pull request query uses `head=owner:branch` and `state=all`. Unverifiable or open PRs lock the removal; closed unmerged PRs warn; merged PRs and existing main states explain the kept integration.
- All linked worktrees and the exact local branch ref are checked. A checked-out target branch or a differing local SHA locks the whole action. Dirty trees of other branches stay untouched and do not block.
- The preview changes no active view or source file.

**Confirmation.** It requires the exact branch name typed by hand and a single-use, short-lived session plan bound to job, snapshot, target and preview findings. These checks are repeated freshly before the push. Refresh and transactions run serially; the plain status request stays reachable.

**Legacy Git records.** Git receives, without a shell, exactly one delete refspec and an explicit `--force-with-lease=<full ref>:<expected SHA>`. Hooks are disabled; only an existing non-interactive login is used. No new credentials in browser, state or log. Success then requires the actually verified absence of the exact remote ref. Push, timeout and permission errors, unknown outcome and a failed cache synchronization stay separate results. Only verified success updates the remote views. Main sources stay readable with the PW2-C ID filter, local ref remnants stay checkable for P2, errors of open productions stay visible, and on cache errors the last bound list state is marked stale.

**v2 records.**
- With the configured HTTPS or SSH Git login, PW creates a conditional order ref under `work-prod-control/remove/` at the confirmed main commit. Job, work SHA and the PR findings visible at confirmation bind the order.
- A successful work ref check triggers the [Actions job](../../.github/workflows/work-removal.yml) on main. Its execution job uses the built-in repository token with `contents: write` and `pull-requests: read`, runs only code of the confirmed main state and authenticates its PR checks with that token.
- Under the job claim, and for legacy also under the catalog lock, it rechecks main, work ref, open and closed PRs, record, index delta, release ID, tag and the related asset IDs. After the targeted release teardown, it acknowledges at the order ref.
- PW uses the existing Git/SSH login for Git and the optional REST access below for public repository and PR queries. Worker authentication takes effect with the workflow on main and needs no new MSI for PW installations with v2 removal.
- PW waits up to four minutes, repeats its preview and checks anonymously that the public release ID and tag name are absent, so an HTTP 404 that depends on token access cannot confirm a removal. After confirmed absence, the client removes the work ref, the bound tag if present and the acknowledgement together in one atomic lease push and checks the result.
- On rejection, an expired order or an unknown outcome, refresh the sources and preview and confirm the same job again. The work ref stays until the last push. An already torn-down release and an acknowledgement for the same state are resumable. The client also conditionally cleans up its temporary order on a controlled abort. The later local ref removal is confirmed separately.

**Local ref.** An identical local branch ref that still exists can only afterwards be previewed separately and removed with explicit confirmation. The option starts switched off. A fresh worktree/SHA/remote check and a conditional `update-ref -d` prevent removing a ref that changed in the meantime. Never delete a checkout, worktree, image, ZIP, folder or other ref. Unsafe remnants stay.

**API.** It only adds `/api/removal/preview` and `/api/removal/confirm` as POSTs with strict small UTF-8 JSON (at most 2048 bytes). The preview takes either opaque job/snapshot IDs or the server-issued acknowledgement for the local follow-up action; confirmation takes only opaque plan/job/snapshot IDs and the confirmation text. All other API calls keep their body ban. Session, host, origin and CSP stay binding. No general Git writer and no free URL, ref or path API.

**Evidence.** Small Git and endpoint regressions run only in the selected `tools` module. Real isolated remote transactions and the Windows/browser operation check are one-time P2-T01–T03 evidence; only synthetic test refs may be omitted for them. The undelivered P2 browser/PNG/A01 gates were lifted by the [owner decision](https://github.com/venomenon328/picross/pull/590#issuecomment-6809311950). P3 packaging and its new evidence stay separate.

### Optional REST access on Windows

At start, the Windows EXE takes over an existing `GH_TOKEN`, otherwise `GITHUB_TOKEN`. If both are empty in its process environment, it reads these user variables from the current Windows user profile; this also applies to a restart by the separate update helper. Without a token, public queries stay anonymous. A changed value applies after a full exit and restart.

The value stays in process memory only. The assistant removes both variables from its process environment before starting the browser, Git or the update helper. The token is sent as a bearer header only on the fixed HTTPS REST GETs to `api.github.com` for original metadata, repository and PR data and the [update catalog](PRODUCTION_UPDATES.md). API redirects are rejected. Browser and asset downloads run without the token. Browser, prompts, logs and saved work state never contain the value.

Rate limits, login or access errors and technical fetch failures are shown as such. An authenticated 404 can also mean missing access. Proven missing sources or differing original bindings stay source errors. If a PR or release finding is not confirmed, removal stays locked.

### 4.5 P3: instance, origin and orderly stop

**Instance.** `config.json`, the explicit ref/remote choice and existing PW caches are kept. New launcher files live separately in `.launcher/`. An OS file lock secures each user and canonical state atomically; on Windows, short-lived instance keys get a protected DACL for the own user and SYSTEM. File PID or port values alone allow neither takeover nor process termination.

**Control path.** The versioned control path `/control/v1` offers only challenge-authenticated identification, open and stop, with a signed response and its own instance and build binding. No free paths, target URLs or programs. The matching bound browser address is returned only after authentication; secrets never appear in logs, prompts or persistent options. The existing browser session, host, origin, CSP and P2 confirmation protection stays.

**Start order.**
- Readiness and any permitted initial browser opening precede the Git search.
- For an installed Windows GUI start with an existing update opt-in, per [APP-B2-S / update contract §7](PRODUCTION_UPDATES.md#7-app-b2--client-übergabe-und-abschluss), opening the browser and the initial Git search first wait for the concurrent update decision. The native window stays usable; „Ohne Update fortfahren“ discards the attempt and releases the one-time work start. A second start does not override this gate. Without update approval, the previous path starts.
- From P3 on, the loopback address is saved and reused per state. If the port is taken, there is no silent port change: retry or explicitly choose a new port, with a note that browser options and drafts are separate. Earlier random-port browser data stays unchanged; no migration is claimed. Stop a historical CMD without a protocol normally first.
- Production branches and the data checkout never deliver executable code. Before readiness, PW checks the needed readers, UI/Tcl/Tk, real Pillow decoding and the complete unchanged resources of both supported rating methods. Missing or damaged internal method resources are reported in German as a program package error. Resource and path binding follow [WINDOWS_BUILD](../../tools/production_workspace/WINDOWS_BUILD.md); the data checkout delivers neither executable code nor method originals for this. This start check validates method identities; it does not analyse or rate any puzzle again.

**Stop.** Closing the window and „Assistent beenden“ lock new work, wait for own requests and workers and release port and lock only after they end. A started P2 transaction including its result check runs to the end unchanged; an unknown outcome stays unknown, with no automatic retry. No blanket killing of Python or Git. Minimizing or closing the tab does not stop. Crash remnants are replaced after the OS lock is actually released, never assumed safe based on a PID.

**Updates and installation.**
- After a full stop, a newer MSI replaces all installed program files together. The [APP-A release channel](PRODUCTION_UPDATES.md) plans product versions from the published release authority; until it is activated, there are no new automatic publications.
- [release.json](../../tools/production_workspace/release.json) stays the 0.1.0 start anchor and stable source of package identity and pins, independent of authoring, game version and the old package label 588-P3.
- Fixed upgrade identity, new ProductCodes per version, no same-version install and no downgrade.
- Installation runs without elevation into the own per-user program directory, with a start menu entry and an optional desktop link. Configuration, refs and remote, cache, `.launcher` files and port, browser profile and the external checkout survive update, uninstall and reinstall. Uninstall removes only own program files, links and the application entry; old portable folders stay untouched.
- A Git refresh is not an app update. A Windows liveness marker per user and product applies regardless of `--state`, already during setup and until after the drain. Before touching files, the MSI checks this marker, the older default state lock and payload files in use via Restart Manager. If running, foreign or unclear: abort with a clear message and retry after a normal stop; no kill, no automatic stop/restart and no forced reboot. New launcher starts are rejected while the Windows MSI runs.
- The separate build has an isolated follow-up trigger on successful main CI and a diagnostic `workflow_dispatch`; it is not part of Package CI. APP-B2 adds the opt-in updater per the update contract; there is no permanent service. Without a certificate order, the app image and installer are unsigned; licences and possible SmartScreen warnings are part of the delivery.

## 5. Directly derived current view

New jobs have exactly one current record under [PW-B](PW_B_CONTRACT.md). The shared index points to it; no persisted workspace.json or current-view.json is needed. List, images, offer IDs, actual selection, briefing, parameters and follow-up order are derived from it at the same pinned Git state. Operation stays unchanged. For pure background maintenance, a current raster preview is rendered from the active definition for the request only, without a new production file or image copy.

## 6. Closed view contract

The current raster tile and the large view use the same PNG derivation from definition and checked mode per [PW-B](PW_B_CONTRACT.md#raster-preview-and-binding). The offer heading in both views comes from the bound label.

The reader compares the whole derived view with the canonical current record and the actual active file and content bindings. Foreign offers, swapped images and a stale selection fail. A technical detail check is no new creative decision and runs no solver in the HTTP read path. The closed persistent contract and its limits are only in [PW-B](PW_B_CONTRACT.md); the existing transient presentation wrapper stays for the UI. Historical workspace and pointer forms are recognized explicitly as old forms and never silently labelled as current data.

## 7. Local delivery and protection limits

A small Python application serves trusted UI files and a tightly limited JSON and image interface. The checkout directory is never exposed through a generic file server.
- Bind loopback only and check host and origin against the address actually started. A random session secret protects all data and refresh access. No permissive CORS. A foreign browser origin may neither read content nor trigger refreshes. Secrets never go into logs or copied orders.
- UI and API come from the same trusted program state. Viewed production branches deliver only data, never executable UI, Python or JavaScript code. HTML from a package is never executed, SVG never embedded as an active page; text is rendered as text. CSP is limited to own UI and API resources and locally created image blob URLs, with no blanket permission for arbitrary network targets.
- HTTP endpoints accept server-issued snapshot, job and asset IDs and the tightly limited removal confirmations from §4.4; never arbitrary file paths, shell commands, URLs or archive paths. The server resolves only resources released by validated projections. Check Git objects by type and size; never follow symlinks, submodules or links out of the production tree. Normalize paths in ZIPs fully; reject parent paths, absolute paths, drives, aliases, duplicate or Windows-colliding names, file type conflicts and special files.

The current [authoring package limits](../../tools/puzzle_production/authoring_package.py) stay authoritative: ZIP at most 128 MiB, a single file at most 64 MiB, 2048 files and at most 512 MiB unpacked in total. Check CRC, the number of bytes actually read and SHA-256. Read only needed members; never unpack nested archives recursively. Reuse proven existing guards without accidentally calling solver, export or writer. Check PNG/JPEG by bytes and actual decoding, and keep the image resource limits of the existing production tools. Deliver images unchanged; any display with an artificial check background is a view, not a new original.

Read the index and job list cheaply first; load packages and original images on demand. Metadata may show before the full image check, but with a matching status; never report "fully checked" early. Proven missing originals stay visible as source errors. Internal load errors on detail or image requests get a fixed message about the program state without internal paths, credentials or tracebacks. Bind cache entries to Git blob, package or file hash and reader state, bound their size and check them correctly after restart or change. No full stock unpacking, no permanent candidate archive and no storing of all images in browser storage. Slow or cancelled loads leave other jobs usable.

## 8. Order transport and authority in the full assistant

**Order content.** PW-B creates one short, verifiable order per action, with repository, a pinned reachable source commit, one canonical record path as entry and the actual selection IDs.
- Follow-up orders do not copy parameters, briefings, hashes, package or projection paths or general rules reachable from there. A short binding reference to AGENTS and Authoring 0.8.0 is enough; it activates the phase-specific source route including the assigned image type norms, not full reading of all manuals. Since [#1054](https://github.com/venomenon328/picross/issues/1054), the header also names the phase's operator card (`docs/production/cards/SCHRITT_<n>.md`) as entry, and the image intake order names the card at its bound rule commit. Only new intent, approval, change or cancellation and personal authority are added. This applies to all phases, corrections, resumes and later image orders.
- New inputs of the order type stay in the shortened prompt. General mono/colour rules, image requirements, publication commands, check and completion procedures belong only in the mandatory sources; even fitting rules are not appended as precautionary hints.
- A new first order, by contrast, contains motif, hints, reference and early wishes.
- The receiver resolves full definitions and images from these sources. A relative package path alone proves no access. Cloud steps must never receive a localhost address or a merely local Windows file as a reachable source; publish unsaved new images first.

**Atelier.** Compare three originals at equal scale within their frames. Keep the candidate ID, current step and source visible. Choosing a ready reveal leads directly to the action and has a keyboard return. Show the effect from the order projection before activation. In reveal review, continuing sends the chosen ID, changed grid wishes and additional motif wishes to step 2. Resuming stays at step 1 with the grid change alone. When resuming with either executor, the choice, finding edits and additional motif wishes stay local. A bound receipt takes priority over changed preferences.

**Phase of an order.** For a correction, the role of the concrete work basis decides the phase: reveal 1, motif 2, raster including review draft 3, background 4. The same mapping drives order header, execution preference, preview and image intake; the global job state does not replace it on a step back. The normal correction order names the exact basis and desired change and commissions one new successor under [Authoring](../production/authoring/PUZZLE_AUTHORING.md#gemeinsame-bildkorrektur), without a second create-candidate confirmation. It declares no selection of future bytes. A resume stays in the open phase; only continuing or a new selection may commission the next step.

**Switching back to local execution.** The actor reads the commissioned work ref and opens its confirmed state through [PW-LOCAL](PRODUCTION_GIT_WORKSPACE.md). Pulling a saved predecessor runs in the same job path. On a reported local conflict, the data stays and the follow-up order waits for clarification.

**Local first copy.** Preview and ordinary Codex copy project the same validated form offline, even before status loads. Enter the clipboard write call in under 100 ms from the click, without backend access, Git reads, source refresh, ID reservation or a binding check. On rejection select that text for manual copy. Keep source errors separate. New drafts, including imported ideas, carry a persistent UUID and local start marker. The UUID gives a stable proposed ID. Only receipt activation or [direct start](PRODUCTION_GIT_WORKSPACE.md#entry-and-resume) checks availability and binds the order. A pre-existing draft without that marker needs its original assignment. An uncertain start blocks an alternative first order for that draft across tabs until the original outcome is resolved. Reopening an active order selects the saved receipt. To commission another motif, explicitly create a new draft.

**Executor choice.** „Auftrag ausführen mit“ sits right at the copy action and preview for all five steps and order types; the phase in the order header decides. A raster diagnosis with continuation runs the order for step 3 and keeps the follow-up intent for step 4. `pw-options` remembers the executor choice per order phase and browser origin. Without a valid setting, Codex applies in steps 1, 2 and 4 and ChatGPT in 3 and 5. A change updates preview and copy action and keeps unsent intentions and the merge scope.

**Executor routes.**
- Codex orders point to [PW-LOCAL](PRODUCTION_GIT_WORKSPACE.md). Only there is the optional Codex work root visible, and it is passed when not empty. Preparing and rating published backgrounds is also commissioned locally.
- ChatGPT image offers and corrections use the bound [image intake](PW_IMPORT.md). Raster work, background preparation after a confirmed import, and first integration and Git completion use [PW-REMOTE](PW_REMOTE.md).
- Later background revisions use their own stock path per Authoring step 5 §9.
- Regular orders read the current rules from main and the existing production state from the fixed record link. With the ChatGPT image intake enabled, AGENTS, the routed authoring and image sources and PW-IMPORT come from the bound rule base `source.main_commit` instead; the existing record stays reachable at `source.work_head`. The full technical source and private intake binding and unpublished inputs stay in the short image order per [IMPORT-03](PW_IMPORT.md#import-03--setup-and-the-actual-order); general intake procedures are in that source.

**Re-rating an image.** „Bild neu bewerten“ targets only a still open reveal or motif offer of the current phase. The selection offers only these targets; earlier chosen images are no new rating targets. Codex reviews the unchanged existing bytes locally and saves the rating; ChatGPT uses the existing intake assessment. Both orders bind the chosen image and the allowed new finding decisions to that image. Noted creative wishes stay in the view with a visible note. With open inputs, the switch to the published successor is explicit. Re-rating creates no new image bytes, no selection, final acceptance or integration authority.

**Early phases and diagnosis.** Regular early-phase orders end at the published selection template per authoring and require no product PR. Diagnosis orders carry the concrete crop/frame explanation with its bindings and the desired end; their general check procedures are only in step 3.

**ChatGPT orders.**
- They are meant for a fresh chat with the fixed record or the new motif briefing and the attached reference. On interruption, continue from the last confirmed published state and name missing originals or capabilities.
- „Auftrag starten und kopieren“ binds the decisions on display and activates the limited intake in the puzzle subfolder. The order appears at once under „Offene Produktionen“. Per production ID, the main area shows the bound briefing or the chosen Git state and exactly one current order area, where „Auftrag kopieren“ copies the already bound text, also after a restart. A saved motif text alone stays a draft. Takeover status and the production Git phase are shown separately.
- After a finished cleanup, PW also loads a proven successor of the import on the same production branch. With unclear ancestry, the acknowledgement stays visible. The main area links the confirmed import or the comparison with the current work state on GitHub.
- A lost cancellation or retry reply replaces waiting with one unknown outcome. Re-read status for the original production and request. A missing row alone proves nothing. Cancellation requires a new generation for that ID. A contradictory receipt cannot authorize a fresh start or acknowledge publication.
- Passive viewing and copying again grant no extra authority. New templates or settings change no saved order, not even a text version saved by an earlier program state. The source check before publication stays in force per PW-IMPORT. Before an image intake is activated there is no executable producer text; afterwards preview and copy show the same bound text. A preview before start is not an extra duty.

**Prefilled values and cancellations.** Prefilled source values are no new intent or approval. The follow-up order separates the published context from changes, explicitly cancelled raster wishes and new or additional wishes for the motif template. Merely clearing a field or choosing „Offen“ does not cancel an existing wish; each axis, and mode and colour count, has its own labelled cancel choice, which takes precedence over the affected input fields while the other axis stays in force. A changed approved corridor goes through the existing correction path for a new decision. The deliberately requested regular approval in step 3 stays.

**Selection and approval.**
- A selection in the assistant is first an intention. For the bound image intake, „Auftrag starten und kopieren“ under „Fortsetzen“ confirms the selection on display. With ChatGPT, „Arbeit wieder aufnehmen“ binds the open intake or the current reveal or motif offer per [PW-IMPORT](PW_IMPORT.md). On the other order paths, sending declares the approval or commissions the integration.
- A new source state or changed relevant image bytes invalidate stale selection intentions specifically. No automatic model call, no model API, no approval writer in the helper service and no automatic series approval.
- A candidate choice that was actually sent and bound to current original bytes already authorizes the tightly limited publisher cleanup of the own discarded alternatives. Do not request another confirmation round in the assistant, the follow-up order or the production chat for that; checking and safe publication follow [PW-B](PW_B_CONTRACT.md). If only the automatic asset teardown fails, the valid image, motif, raster or background choice stays; report the technical remnant separately. The separately confirmed removal of a full production per §4.4 is not affected.
- For motif approval, the explicit motif choice is enough when the current record holds exactly one complete parameter proposal. With several complete proposals, a separate choice is needed. The view maps target, precision, limits, allowed crop sides (v1) or methods and automatic trimming (v2) and protected features to each option. A motif approval with a v2 corridor asks for raster candidates from the raster sweep. The image intake order for the motif asks for exactly one complete v2 corridor proposal. The copied order binds the motif ID and the respective entry in `parameters.proposed` in the pinned record, where the production actor reads and checks the full original.

**Data updates and personal parameters.** The read-only interface may take over current repository data automatically but must never silently overwrite unsent human inputs. Personal work root and merge stay separate, explicitly shown order parameters, not rights derived from a production record. The assistant requests no extra cleanup of local work data; an earlier saved cleanup option has no effect. Production completion follows Authoring step 5 §9. For a new job, its motif briefing must be in the copied first order; repository data that does not exist yet is never claimed to exist.

**Publication and merge.** The commissioned production actors use `tools.work_publish` per PW-B for original assets and Git metadata at the due transitions. Merge authority follows the actual order. After confirmed main integration, the actor runs the bound production completion in Authoring step 5 §9 directly; the next list state taken over hides the integrated ID. The short step 5 order also works in a fresh chat. Technical original delivery, PR/CI continuation and resume follow the [remote contract](PW_REMOTE.md#draft-pr-and-package-ci-through-the-connector).

## PW-FIND: findings at the candidate

For v3 productions, the workshop shows eligibility directly at the image. „Korrigieren“ on a card takes over that variant and focuses the change field. [Quality §6.1](../production/PUZZLE_QUALITY.md#61-pw-find--befundentscheidungen-in-allen-phasen) owns the acceptance semantics; [PW-B](PW_B_CONTRACT.md#pw-find-approved-extension-of-the-decision-data) owns data and check binding.

**Display.**
- In all phases, concrete findings sit directly at the respective reveal, motif, raster or background card. The final overview uses the chosen parts and needs no artificial fifth candidate type. Extra findings about how the parts work together sit at the concretely bound final combination; changing an affected part requires their re-rating without cancelling unchanged single acceptances.
- A finding shows code, short description and state. Make the longer explanation reachable by tooltip or expansion, also by keyboard. Acceptable findings get a labelled checkbox and „Umgang mit diesem Befund“. For a prerequisite that cannot be accepted and has no allowed exception path, name the concrete missing check or needed correction instead. Supported technical exceptions may use this finding control and must fully meet their prescribed current exception and binding path. Order-wide source and transport errors stay visible separately and are never offered as editorially acceptable.
- The same criteria at several candidates and several concrete findings of the same criterion keep their own inputs. Valid takeovers show the checkbox and the previous text prefilled with a short origin mark. For a first acceptance without text, insert „Unverändert beibehalten“ visibly before sending; a placeholder alone is no transferred text. Keep individual taken-over inputs. The effective eligibility is shown again immediately on acceptance or withdrawal; other candidates stay unchanged.

The „Nächste Aktion“ choice stays:

| Action | Meaning of the candidate choice |
| --- | --- |
| „Fortsetzen“ | Use the existing candidate, including the allowed acceptances declared in the same order, for the due next step. No extra acceptance or selection round. |
| „Korrigieren“ | Use the candidate, even with open blockers, as the basis of the described change. Carry the handling instructions; no creative choice of future bytes. |

Checkbox, texts and selection stay local intentions until the start-and-copy action for the image intake, or until the other order is sent. The UI distinguishes noted from published decisions. The order carries new acceptances and withdrawals with candidate and finding mapping, handling, the concrete choice or correction basis and the next action. Already published valid decisions are read from the same fixed source; never copy the full history or general rules into prompts again.

A passive search keeps the current bound view and inputs. An explicit job or source change never silently transfers unsent intentions to new content. A sent withdrawal follows the domain candidate scope. The interface writes no production data and claims no new state after copying. After publication, the same acceptances and handling texts must be visible again from the record. A checkmark adds no final acceptance, integration or merge authority. The package holds the actual operation check for cards, explanation and focus, texts and action effect; a DOM imitation alone proves no browser operation.

## PW2-B: final overview and bound order

**Overview and scope.** The normal background decision first shows the actually chosen raster, its reveal and the noted background file, or `none`. The primary final order declares this concrete choice, final acceptance and integration together. It names the chosen scope: commit, push and draft PR without merge, or PR with conditional squash merge and subsequent production completion. For conditions and procedure it points to Authoring step 5 §§8–9. The regular order path uses the puzzle ID in the production plan. `content_ready`, a real outer final approval, finalizer, export/plan/register and confirmed main stay separate technical facts.

**Local execution.** For a published, qualified work state, local execution is also possible from the final overview. The access choice applies to Git and GitHub together. The labelled execute button confirms the combination and scope on display. A PR order ends at the verified draft. The combined order checks the actual package CI, lifts the draft status and integrates by squash with a bound head.

**Integration log.**
- The integration log at the end of the puzzle area is collapsed by default and shows the steps in time order. After registration, it stays reachable under „Abschlussnachbereitung“ as long as completion work is actually still open (including separate intake cleanup or acknowledgement). FINAL adds the authoritative step. `done` alone is not an open production; `draft` without main integration is.
- The image view keeps its source state on normal refresh. When the selected production ends for good, the first active entry of the bound list is selected, otherwise the first open completion remnant, otherwise the empty state. An already known completion cannot be reopened by an old snapshot or an earlier selection. No automatic switch to a newly found snapshot, no extra acknowledgement or deletion. Integration, open retirement and confirmed completion have separate displays.

**Stored operations.** `final-operations-v1.json` keeps open or paused orders with their bindings. Per ID, the newest 48 events stay. After draft or completion, scope, result, confirmed PR/main reference and history are enough; the newest 16 results stay until pushed out by further completions. The history serves operation, not as a list of open productions; record and read-backs are authoritative. The global „Git-Quelle“ line names only the Git/refresh state and the available load time; concrete errors are in the existing error display, puzzle-specific completion details only at the respective operation. On restart, only an order saved explicitly with `automatic=true` continues after access and binding checks. Older orders and conflict stops need „Fortsetzen“ with their original declaration.

**Safe continuation and renewed decision (PW-FINAL-ROBUSTNESS).** Before first registration PW checks the selected category against the catalog of the pinned Main. A missing category can be explicitly selected in the local final overview; the final and integration decisions then bind the new category and editorial subject, while the selected originals and earlier decisions remain unchanged. The owner selected Mythen & Fantasie for the exact published generation `1e652bc45d3418fedb5f1e4c6e2a738be5f0f61c` of `pz-tibetische-gebetsfahnen` (20 December 2026); the picker presents that decision on this generation only. An existing paused unpublished final order on that exact generation offers „Fortsetzen · Mythen & Fantasie“ directly, even if the category picker is not accessible. Clicking this action explicitly authorizes only the category amendment and renews the final and integration bindings, preserving the original background and finding declarations, text, creative selections and execution scope. The persisted amendment uses the same verified replacement path. It writes the category permanently only in the normal atomic completion; displaying the action changes no remote record.

On a publisher basis change, including the last pre-push check of an atomic completion or recovery pair, the installed FINAL writer reads Main again and confirms a fast-forward before scheduling the normal recovery step. A Work/Product mismatch is a separate ref-generation conflict and does not authorize a retry on another generation. An unpublished preparation is rebound only with the original Work record, absent Product ref/PR and provably owned private state. A confirmed publication is recovered from its bound pair; conflicting Work, unknown publication, changed originals or a stale installed writer still stop. No category is inferred from a title. In a paused unpublished order, „Schlussauftrag neu erteilen“ restores the bound background and finding choices as editable selections; the explicit fresh order is persisted beside the old order until rebind has been completed and verified. Only then is the new order installed, retaining the event/diagnosis history. Never use renewed decision to replace an already published pair. Older paused orders need „Fortsetzen“ after the verified PW update; no older order gains new authority automatically.

**Diagnosis.** [PW-FINAL-DIAG-A](https://github.com/venomenon328/picross/issues/1013) binds each new halt to the sub-phase actually entered. The log shows code, cause, last confirmation and open action. The copyable details contain UTC, app and build binding, error class, internal call site and known public Git, PR and CI identifiers; unknown values appear as „unbekannt“. Error messages of external processes, headers, paths and response bodies stay private. The state keeps the newest eight diagnoses per open order. Old halts keep their earlier message text. The detail history ends with completion.

**Operation timing.** [PW-FINAL-PERF-A](https://github.com/venomenon328/picross/issues/1149#pw-final-perf-a) extends the existing bounded log/details with monotonic phase durations and Git, REST and original-download counts. Separate start/resume to confirmed publication and product PR from actual CI waiting, merge and retirement; distinguish local preparation/registration from transport and do not add overlapping inclusive times. Record bytes and cache reuse only when measured, and name the concrete operation on timeout. Keep the existing app/build/job binding and privacy limits; missing measurements remain unknown. Each measured writer turn logs elapsed seconds. Nested entries show calls and inclusive seconds. Git counts publisher commands, REST counts opening attempts and GraphQL is separate. Download bytes count completed original bodies only. Git wire bytes and omitted counters are unknown. The PR timestamp is server UTC when supplied. Elapsed time since acceptance uses the local monotonic clock and is unknown across process restart. CI pauses measure time between waiting turns. Consecutive CI timing samples replace each other. No new telemetry service or unbounded history.

**Repeated CI rounds.** The [warm-store contract](PRODUCTION_GIT_WORKSPACE.md#warm-store-finalization) permits reuse of exactly bound immutable delivery checks and avoids unchanged receipt work. It does not replace fresh CI/protection observations or the write gates. The polling and missing-evidence budgets below remain unchanged.

**CI waiting.** If whole mandatory jobs or the docs job's steps are missing in a successful, uniquely bound attempt, PW rechecks the same generation at most three times, 15 seconds apart. The same budget applies while GitHub still computes mergeability and the test merge SHA or the commit original is still missing; the SHA becoming visible alone starts no new budget. Only the test merge with exact parents and the complete checkout evidence allow the next write action. Contradictions, red CI and unclear write responses halt the order. Regular running CI has no time limit. After a halt, „Fortsetzen“ starts with a fresh source check in the original execution scope.

**Access and merge options.**
- The browser option `pw-options.auth` stores only `gh` or `env` when selected. It applies to new orders in the same browser profile and loopback origin. The default is the active GitHub CLI login. The environment token is taken over at program start.
- Without a valid saved merge value, the conditional merge is on; an explicitly saved `false` stays. The single scope control lives at the final action. Preview, copy and local execution use that scope. A bound operation retains its own scope and login. Missing access stops execution.
- Correction, re-rating and resume create neither a new final acceptance nor a new merge approval. Resume takes over no noted selection or new finding declaration. Existing matching final acceptances are not declared again; a registered state only gets its still open Git/PR completion.
- [Authoring step 5 §8](../production/authoring/PUZZLE_AUTHORING_STEP_5.md#8-abgenommenes-ergebnis-ins-spiel-integrieren) governs the independent puzzle proof, the full PR diff self-review, the ban on routine second-review or Copilot requests, and the actual merge gates. These permanent rules are read through the mandatory sources; the interface describes the same chosen scope without adding a review gate. The order contains the fixed record source, new intentions and the execution reference, with an optional work root for Codex.

**Detail response.** The internal detail response derives metadata, current record data and the composition from exactly the selected current files. No copies of old offer records or inventories. Missing roles or decisions stay visibly open. `facts.originals.record` holds the canonical record; there is no second handoff as its own authority.

**Raster view.** Images and relevant parameters come before the order; actionable problems stay visible. The raster view shows qualified offers and review drafts side by side. A negative H-01 edge finding names the affected edges and shows a valid technical frame exception with its own evidence. For a bound outer crop (v1 corridors only; v2 trims empty outer lines at import), both originals can be enlarged; the view names sizes, cell counts and the proposed change of the approximate lower bound. The copied order can declare this concrete change and the intended raster choice together. The current selection stays open until the production actor checks again. Technical diagnosis orders are bound to the current source and final revision. **Activated orders ([PW-RASTER-B](https://github.com/venomenon328/picross/issues/1397#pw-raster-b)).** New orders create records with `raster_flow` and the limits 20/5/4; older orders and productions keep their bound limits and flow. For an activated record in step 3 the view places the selected original reveal and the exact raster previews of both routes side by side, names source and short AI screening on each card and reports the rows per source against the 6+2 target. Only a certified raster with a current `Geeignet` is offered and choosable; missing, stale, negative or technically open states block the offer and the choice also through the API, the reader and resume. The step 3 order texts ask for 6+2 and the screening. There is no extra form and no external AI integration. The collapsed, copyable detail area at the bottom contains original JSON, hashes, revisions, commit, import and diagnosis bindings. Briefing and full parameters stay reachable. The existing snapshot, image load, source switch, P2 and origin security stays. The CMD fallback is regenerated from the same sources. New originals from the browser check serve only PW2-B-T01/A01 in the delivery PR, not a permanent gallery.

**Concurrency.** A click during a running production saves the valid, freshly bound final order. Different jobs can progress at the same time. The writer rechecks sources and login before execution. A confirmed main fast-forward before ready or merge leads, after the poll pause, through the bound recovery to a new delivery, PR and CI check. Stop closes admission of new write sections. The read-back of an already sent merge call still belongs to the running section.

## PW2-C: active productions and completion

[PW-DONE / #721](https://github.com/venomenon328/picross/issues/721) binds the list filter to the registered IDs from the valid current runtime v9 and the flat inventory of `content/puzzles/` at the list's main commit. In remote mode, the chosen remote main decides. PW determines the IDs once per bound state. Already registered `content/pw/<id>` branches are skipped before the scan; on main, PW skips matching index entries before reading their records. This applies to every production phase, revision and background work of the same ID. Later catalog, image and raster maintenance goes through the puzzle editor.

Open IDs and their errors stay visible. A missing or invalid main catalog makes the refresh fail. The passive search keeps the active view and its inputs. After a successful refresh, the user takes over the new list state explicitly.

Completion still checks the actual integration of the chosen delivery. After confirmed authorized main integration, the actor runs the existing tightly bound retirement path per [Authoring step 5 §9](../production/authoring/PUZZLE_AUTHORING_STEP_5.md#9-produktionsabschluss-und-bereinigung). Only the verified teardown of the own work ref, release and tag closes the work generation. With a remnant, the same expected work commit is used to resume.

## 9. Origin of the interfaces

PW-A/PW-A2 introduced projector, read service and launcher; PW-B the current production path. Their package limits at the time are kept in the [bound predecessor](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PRODUCTION_WORKSPACE.md). They define no introduction or personal acceptance that is open again today. The guide is in [tools/production_workspace](../../tools/production_workspace/README.md).

## Sources

For normal production, only the operational routing at the top and in Authoring §1.1 applies. The following list maps development and origin sources and imposes no extra general full-reading duty:

[Workflow](../dev-rules/WORKFLOW.md), [project profile](../PROJECT_PROFILE.md), [Authoring](../production/authoring/PUZZLE_AUTHORING.md), [image style](../production/images/README.md), [background contract](../production/PUZZLE_BACKGROUNDS.md), [quality](../production/PUZZLE_QUALITY.md), [production tools](../../tools/puzzle_production/README.md), [CI](../ci/CI_WORKFLOW_V2.md).

Technical references: [Git object access](https://git-scm.com/docs/git-cat-file), [Python HTTP security limits](https://docs.python.org/3/library/http.server.html#security-considerations), [CSP and local connections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/connect-src). A plain `python -m http.server` does not meet the access and authority limits defined here.

## PW-PERF-B: limited first registration check

The current integration input and source and recovery limits are only in [RI-ONE](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md). The assistant shows bound delivery states; it derives no write or merge approval from them.

## PW-PERF-C: call-bound check and background v2

Call-bound finalization and source check: [PW-B](PW_B_CONTRACT.md#pw-perf-c-current-check). Image derivation and profile forms: [background §4](../production/PUZZLE_BACKGROUNDS.md#4-hp-w2-standalone-file-and-derivation-interface).

## Catalog profiles for final images

The registered delivery binds the original, the reveal source and both catalog profiles. The private Windows runtime ships the SVG renderer. A checking program start with `--catalog-svg-self-test` rasterizes a small partly transparent SVG without a user checkout.

## Deutscher Motivtext

Im laufenden Auftrag den vollständigen Entwurf lesen, Quellen aufklappen und unter Bearbeiten Text, Art, Quellen und gegebenenfalls Ausnahmegrund ändern. Einen abweichenden Rücklauf mit der eigenen Fassung vergleichen. Die gewünschte Fassung im Arbeitsbranch speichern. Auch unfertige Texte lassen sich sichern. Vor dem Schließen die Bestätigung abwarten. Bei Abbruch denselben Empfang fortsetzen, bei einem fremden Stand neu laden und vergleichen.

Compare unsaved German text and evidence at their original binding. Explicitly transfer them into the current form after checking them, or discard them. Cancelling leaves the current form and the original intact.

Vor der Endabnahme Bild, Namen, Kategorie, Text und alle Belege nach den [Redaktionsregeln](MOTIF_INFO.md) prüfen. Ein Kopierauftrag enthält die Zustimmung ebenso wie die lokale Schlussaktion. Fehlende Belege oder offene Vorschläge zuerst bearbeiten. Nach jeder Änderung neu entscheiden. Registrierte Texte im PE korrigieren. PW ruft keine Quellen ab.

## Paired texts in the five production steps

**DE / EN · Texte** opens on the selected identity, from a local brief through registration. German editorial work keeps its own writer and review above. A name in a brief has no authority over a working title. For a locked title prepare a correction bound to the displayed ID, commit and record. Confirm publication on the original receipt before treating a change as current. An open order or obsolete source prevents writes on that source. Review the current German copy again before either final action. Registered work is read-only. English is optional throughout.

#### PW start isolation

Approved target ([#1505](https://github.com/venomenon328/picross/issues/1505)). Codex and ChatGPT production orders, including corrections, resume, completion and their subprocesses, must never start PW, open its browser view, control a user instance or initiate an [app update](PRODUCTION_UPDATES.md#7-app-b2--client-übergabe-und-abschluss). This applies on failure and retry too. Shared library imports grant no launch authority. Automated checks use synthetic data, private state and their own processes. Only dedicated isolated start tests may exercise launch paths.

- Either `--headless` or `--no-browser` suppresses browser opening for the lifetime of a new instance. When the state is occupied, authenticate and identify only. Succeed for a matching ready instance without sending open, requesting a URL, changing focus, refreshing Git or starting an update. Preserve rejection of mismatched or stopping instances. Explicit `--stop` still takes precedence.
- An ordinary interactive second start may request opening from a matching browser-enabled instance. It cannot bypass the update decision. A manual GUI start with `--no-browser` retains its existing update policy. Headless runs stay outside GUI updates.
- Keep a bounded local record for every launcher and updater start, including second invocations, handoffs, failures and restarts. Record time, invocation type, outcome and the observed initiating process where available. Mark missing provenance unknown. Distinguish requests from observed launches. Exclude raw arguments, paths, URLs, credentials and production content. No telemetry or further action on logging failure.

### Private state and identity

Session-authenticated POST `/api/private-texts` takes exactly `action,key,expected,view,data`. The current view binds job ID, snapshot and commit. The profile stores one `private-texts/<uuid>.json` outside Git per handle, up to 512 KiB. Format `pw-private-text/v1` binds key, nullable production ID and commit, name and info fields, pending transfer or null, generation and canonical SHA-256 digest. The local service serializes edits, compares the prior digest (null for creation), atomically replaces and reads back. A damaged item stays in place and is isolated in the index. Reopen after an uncertain result. On a conflict compare both copies before saving.

- `list`, `open` and `find` read the archive, local handle or current job. W7 is a random local UUID, independent of title. No translation job before binding. For first inbox work, acknowledgement of the verified published result records the draft, request, ID and confirmed head under `text_receipts` in the private inbox state. On the direct Codex route retain the opaque order code on its own line in the returned brief. It contains no copy. Compare this evidence with the actual current record. Missing or ambiguous evidence cannot silently migrate W7.
- `save` binds the first confirmed ID only after comparing both German fields and explicitly confirming the assignment. A successor with changed source requires comparison and confirmation again. Missing sources retain their previous suggestion. Each field keeps German text and version, English text and origin. PW has no implicit access to a PE target. Its initial basis is unknown. `prompt` and `reply` use the [single-field exchange](I18N_EDIT.md#paired-motif-exchange).
- `export` freezes selected saved suggestions in the original before download. `download` repeats that exact pending transfer even after production ends. `received` requires the full PE confirmation, `abort` a deliberate cancellation. Neither deletes export copies. The archive outlives receipt, branch and completion cleanup. `delete` requires a preview, explicit handle confirmation, current revision and no pending transfer. Only the owner removes download copies separately.

No English draft, response, evidence or transfer is part of a production order, production clipboard, diagnosis, record, Git operation or completion cleanup. Uncommitted form values live only in their tab. Keep the dialog open until saving is confirmed.

## Single step 2 order

Approved [v2 target](../production/authoring/RASTER_OFFERS.md#internal-step-2), pending activation. PW issues the complete order once and presents the resulting raster offer. No intermediate template order, copy, import, approval or routine resume action is required. Progress may be visible. Keep internal drafts separate from selectable results. Present the six candidates together with the recommendation first, previews, IDs, origin, dimensions, mode, colour count and difficulty. Show a genuine blocker or exhausted budget with its available actions. Verify both execution paths with PW closed after commissioning.
