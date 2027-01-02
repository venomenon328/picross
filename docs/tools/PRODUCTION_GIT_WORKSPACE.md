# PW-LOCAL: shared local Git workspace

Document ID: `production-git-workspace`
Status: tool contract PW-LOCAL-A
Decision: 2026-11-23 · [#859 / PW-LOCAL-A](https://github.com/venomenon328/picross/issues/859#pw-local-a)
Scope: local object store, production worktrees, sparse materialization and their connection to safe publication.

Roles are defined in [PW-ISOLATION](PRODUCTION_ISOLATION.md); its [rollout and fallback](PRODUCTION_ISOLATION.md#b-ausrollen-und-neuanlagen-anhalten) also apply to resumed jobs. The shared Git base and the protection rules below apply to both the local and the remote path.

- **Authentication:** the main machine uses `--auth env` for the CLI, image intake and the local final writer. If `gh` is chosen explicitly for CLI or FINAL, that source applies to both roles. Git and REST check the concrete target. With v4, tag and release come from the external role.
- **Where state lives:** the work record and the Git base live in the game repository, as do work and integration refs. With v4, qualification, hydration and resume check the asset anchor and the bound release generation.
- **Candidate findings:** the builder saves new candidate findings in the current record of the job worktree. Separate publication and resume use them. For a first integration, the actor passes exactly this job worktree as `--pw-worktree` to plan and register; the separate integration worktree is the target. The command order is in [Authoring step 5](../production/authoring/PUZZLE_AUTHORING_STEP_5.md#8-abgenommenes-ergebnis-ins-spiel-integrieren).
- **Resume:** read the work ref and the expected commit, compare release generation and originals, and use the candidate results bound there. A path change with byte-identical content needs no new image decision.
- **Import writer:** the local import writer from [PW-IMPORT](PW_IMPORT.md) uses this workspace in the private app state under `import-writer`. Its synchronized file intake stays outside the Git store and the worktrees, so the existing PW read cache does not become a full write checkout.

## Entry and resume

**Direct PW first order.** Use only the commissioned packet and your own trusted workspace. Require owner confirmation of exclusive direct execution for this UUID, including no active intake, unresolved cancellation or competing producer. Git alone cannot show private work. Never inspect the user app. Before changing transports finish or validly revoke the existing operation. On doubt stop for owner handoff.

1. Save only the JSON after `Startdaten` privately as PACKET. Check it against the actual order. Use the original attachment as FILE when specified. For legacy assignments also supply `--legacy ORIGINAL` with the independently confirmed JSON fields `draft_id,puzzle_id,binding` including the original limits and marker only if present. Never infer a missing assignment. Resolve incompatible prior orders with the owner.
2. Before generating, from a clean trusted current main checkout run the command below. Substitute the current full SHA for both SHA arguments. Omit `--reference FILE` without an attachment. Use the same explicit auth throughout.

```text
python -B -m tools.production_git_workspace ID --root ROOT --tools SHA --main SHA --expected new --auth env --first PACKET --exclusive UUID --reference FILE
```

3. The entry validates the brief and attachment, runs publisher preflight and prepares the managed workspace. Its private Git-directory receipt pins ID, main, generation, limits, brief and reference. On `resumed` inspect owned progress before proceeding. No second generation on ambiguous progress. Use the returned first brief unchanged, `current_authoring.new_draft`, then the regular builder and publisher with expected new. A successful preflight grants no write right. Publication rechecks the draft, origins, namespace, claims and expected refs. On lost response use the original journal and readback. For existing publication resume by confirmed SHA with originals.
4. Keep UI, installed writer, CLI and worker on a compatible rule and tool version. A missing option, incompatible worker or changed rule pin stops the affected start. Preserve the actual ID, original generation, limits, usage, decisions and originals through owner handoff. Never fall back to an older writer.

For a published raster draft, a new chat can run the [bound step 3 operations](PW_REMOTE.md#step-3-on-the-published-candidate) on the same job. Before every follow-up operation, read back the current work ref, record and original bindings. The worker uses the existing PW-LOCAL publisher.

For Codex, use the configured work root itself as `--root` across jobs, chats and operations. If omitted from the order, reuse the actor's existing private root. Do not append a job, date or request ID. Keep the tool checkout separate. [Local execute](PW_REMOTE.md#call-and-bindings) uses this same Git database with private request worktrees.

During local execute, only the matching private request may reuse its pinned predecessor originals. Each call checks access, refs, release generation and asset metadata again. Read the bound file safely and verify length and SHA-256. Stop on conflicting bytes or metadata. A missing file can use verified bytes of the same physical asset from another path in that record or from this call's definition check. Otherwise download it. A new request starts without those private files.

The publisher applies the same checks to unchanged predecessor references. New or unconfirmed uploads still require independent binary readback, including on retry. No separate persistent cache or change to installed FINAL or Actions.

The actor starts in the trusted tool checkout and binds full commit SHAs. The read-only preflight from [PW-B](PW_B_CONTRACT.md) checks the transport chosen for a planned publication early.

```text
python -B -m tools.production_git_workspace ID --root ROOT --tools TOOL_SHA --main MAIN_SHA --expected new
python -B -m tools.production_git_workspace ID --root ROOT --tools TOOL_SHA --main MAIN_SHA --expected JOB_SHA --originals
```

The first call requires a free work ref. The second checks `content/pw/ID` and loads its originals, which are bound by size, hash and ownership.

**Externally advanced successor.** A commissioned successor that was written elsewhere is pulled into its own detached job worktree. Before pulling, the helper checks the actual ref, the linear job-related Git history, index, sparse profile, release generation and original bindings. It takes over record and index data that are fully evidenced at the target commit. A technically normalized local draft may only be replaced by data that was demonstrably published. Original bytes that already match stay in use. With `--originals`, missing active originals are checked and added before the local comparison.

**Conflicts.** On a foreign binding, divergence, an occupied path or unsaved changes, existing data stays as it is. Check the reported path or open operation and bind the actual remote state again. A stale order is replaced by a fresh order. An interrupted local pull continues in the same job path with the currently confirmed SHA.

**Access.** For private originals, the actor can choose the same read access for Git and REST with `--auth env` or an explicit token source; a local Git credential helper also works. Pure computation needs Git, Python and the tool dependencies. For a single ChatGPT session, the actor can use a fresh temporary work root.

**Running follow-up programs.** The result names `tools`, `tool_commit`, `job`, `data_commit`, `main`, `store` and `temporary`.
- Run follow-up programs with Python `-B` from `tools`. Set `PYTHONDONTWRITEBYTECODE=1` for children, and set `TMPDIR` (on Windows also `TMP` and `TEMP`) to `temporary`.
- Pass the job path explicitly as `--repository`, `--publish-to` or `work_publish --workspace`.
- After a publish, continue with the SHA read back and `--originals`.
- After an interrupted publish, first repeat the same publisher call in the existing job folder with the original expected SHA. The persisted journal binds draft, index and candidate commit; the publisher compares the remote ref, the local detached HEAD, the Git index and both metadata files.

If the candidate of a normal local publication is already confirmed at the commissioned remote ref, the bound PW-LOCAL entry may also update its own journal. For a remote or inbox publication, the original order applies.

**Step 5 integration.**
1. `--integration content/BRANCH` adds a separate product worktree on the freshly checked main base. For an integration branch that is already published, also pass its actual SHA as `--integration-head`. Reopening after registration extends the profile in the same folder. New target paths that already exist must be byte-identical and bound as regular files in this commit and in the index.
2. After finalizer and export, have the adapter plan and register freshly with `--pw-worktree JOB --checkout INTEGRATION`.
3. Stage the individually checked paths from `changes` with `git add --sparse -- PATH ...` and review the full diff.
4. For a regular single-puzzle first integration, open the worktree on `content/integrate-<id>` and run `python <checked tool checkout>/tools/ci_production_plan.py <id>` there. Verify the GitHub push URL of `origin` identifies the product repository. Stage the printed [branch plan path](../ci/CI_WORKFLOW_V2.md#package-plan) together with the delivery paths and commit the product state. The plan uses the puzzle ID; an explicitly assigned issue may appear in the product PR.
5. Completion receives, in the job worktree, the SHA of this clean integration worktree and the same checked input. Product PR, merge approval and retirement follow the job's order.

The [remote entry](PW_REMOTE.md) uses these workspaces for bound raster production and first integration; its operational acceptance requires the isolated remote end-to-end run. For review or resume without an own Git store, use the [bound original download](PW_REMOTE.md#reviewing-originals-in-chatgpt).

## 1. Shared base and stable work locations

- Use one shared Git database per repository and actual local work root. Linked worktrees share its object store. No production step creates a new clone or a freshly fully materialized tree.
- Direct PW-LOCAL keeps one stable job worktree per puzzle across its phases, corrections and resumes. Different puzzles have separate work bytes and indexes. The published work ref stays `content/pw/<puzzle_id>`; local HEAD/ref binding and the confirmed remote SHA are mapped explicitly.
- The integration branch gets its own clean worktree of the same database, from freshly bound main. When work continues, the assigned existing integration branch or PR is respected. An additional review worktree, if needed, also uses the shared database. Production and integration data stay separate.
- A repeated setup call finds its own store and matching job worktree again. Repository identity, canonical work root, ownership, puzzle ID, Git mapping and expected data state must match. Unknown or differing paths are not overwritten. Missing permissions, occupied paths and an unavailable work root are reported concretely; never fall back to another full clone.
- [WORKSPACE](../dev-rules/WORKSPACE.md) decides work root, ownership and deletion authority. Local ownership and management data hold only technical bindings and the necessary recovery state, not a second production file. Personal absolute paths are never committed.

## 2. Tool state and data state

The program entry comes from an explicitly bound, trusted development state. A small shared sparse worktree for tools is allowed. An older valid production branch need not contain the new helper and is not reset to main to make it available.

Tool revision, the expected published work commit and the main base of an integration are separate bindings. Commands receive the data worktree explicitly; its working directory must not accidentally decide which program state runs. The read-only [production assistant](PRODUCTION_WORKSPACE.md) keeps its protection: no executable programs from viewed production data.

The shared store lives under `picross-production` in the respective root. The helper checks the ownership marker, repository, Git mapping, role and revision. Domain commands are in the [tool guide](../../tools/puzzle_production/README.md).

## 3. Sparse checkout

Create new worktrees without materializing the tree, then set the required sparse profile. A temporary full checkout followed by thinning does not meet this contract. Sparse settings and index state belong to their worktree and must not reconfigure other jobs. A `.git` file is a regular worktree binding; resolve Git paths with the Git commands meant for that.

The profile provides the actual dependencies:
- current mandatory sources and the tool and method resources needed;
- work index, categories, runtime projection and current job files;
- the concretely bound active repository references;
- for integration, also shared registration and runtime metadata, capability data and the product targets actually affected.

Add needed files selectively from the pinned Git state. The rest of the puzzle and image stock is not checked out as a precaution. A missing path is a concrete dependency finding, never a silent fallback to a full checkout. Package checks and the synthetic end-to-end run prove the actual dependency closure; an assumed directory list is not enough.

**Not materialized does not mean absent from the repository.** Before creating, replacing, deleting or registering, check the target against the bound Git tree and index. A hidden versioned file must neither count as a free target path nor vanish from the next commit through incomplete staging. The cross-check and selective materialization may happen in the workspace helper or equivalently in the affected readers.

Profile changes must not remove unknown, unsaved or still needed originals, including ignored files. Bound original bytes, decisions and spent budgets stay unchanged. Pure local path or materialization changes trigger no new creative choice. The current record under [PW-B](PW_B_CONTRACT.md) stays the only domain authority.

## 4. Publisher and resume

The shared Git base, which starts out complete, may provide the publication objects for all worktrees. No worktree needs its own complete Git database. Sparse checkout affects the materialized work files, not the verifiability of the stored Git objects.

Changes to `work_publish`, `publish_git` and their order-related helpers are in the approved scope, and existing technical implementation assumptions may be replaced. The functional guarantees from [Git publication](GIT_PUBLICATION.md) and PW-B stay binding: check outgoing objects before the first upload, keep the allowed file classes and cleaned provenance, bind the expected remote SHA atomically, assign own assets and read back actual remote success. PW-LOCAL-A needs no general extra shallow or partial clone mode.

A successful publish must be safely resumable in the same job workspace. Local draft, published record, HEAD and index are compared explicitly. A legitimate local draft may differ from the published transport metadata; an unknown change must not pass as harmless because of that.

The same operation must also be resumable after a confirmed remote success with a lost response, or after an abort between the local ref, index and record updates. Already confirmed results and the current local recovery state are checked instead of being blindly recreated. Never rescue data with a new checkout, blind pull, hard reset, automatic stash or blanket clean. Unassignable differences stay as a concrete conflict.

Locking:
- Job and integration worktrees of the same Git base use the canonical job lock. The store serializes only shared Git management changes.
- In a full checkout, sorted job locks and the shared builder lock also protect the multi-job index and commonly referenced files.
- Local hydration rechecks the bound sources before taking them over.
- Remotely, the job claim protects publication, for legacy also the catalog lease. Ownership proof, acquisition order, deadline and resume are in the [writer inventory](PRODUCTION_ISOLATION.md#5-schreibbereiche-nach-dem-assetumstieg).

### Abort an unpublished local update

From the trusted tools checkout, bind the job worktree and its full published predecessor SHA:

```text
python -B -m tools.work_publish abort-publish ID --workspace JOB --expected WORK_SHA --check
python -B -m tools.work_publish abort-publish ID --workspace JOB --expected WORK_SHA
```

The first command reports whether the update can be aborted. The second repeats the checks and removes only the pending local publication journal. Both hold the job writer lock. They require a journal with a null target and false confirmation, detached HEAD and Git index at the predecessor, and the bound local draft, authoring index and original bytes. The work ref and release tag must still match the published predecessor. The complete paginated release inventory must match the predecessor's assets and their expected metadata. A private claim, asset journal or active remote claim blocks the abort.

The draft, original files, candidate checks and last successful publication receipt stay available for editing and for a new publication against the same work SHA. First publications, journals with a candidate, and ambiguous or partially published updates require their original recovery path.

## 5. Integration, existing work and lifecycle

[Authoring integration](../production/authoring/PUZZLE_AUTHORING_STEP_5.md) takes only selected final product data into the clean integration worktree. The work branch with its alternatives is still never merged into main. Completion and retirement check the delivery actually bound; the local store grants no integration, merge or deletion authority.

The read-only PW app keeps its separate shallow/partial cache. That cache is not a full writer database, and PW-LOCAL-A gives the app no new write surface.

Pre-existing full checkouts, foreign worktrees and unsaved changes are not migrated, changed or deleted automatically. A current, remotely saved job may continue in the new own workspace; that does not claim any backup of unpublished local legacy changes. Stop when the expected workspace is occupied or the mapping is unclear.

Permanent reuse does not replace a retention decision. Without a separate deletion order, do no later checkout cleanup and no blanket prune or old-folder action. Small own test data of a run still follows WORKSPACE. The shared database, active worktrees and the required recovery state are kept.

For a confirmed step 5 double push, the actor can [redeliver the originals read-only](PW_REMOTE.md#draft-pr-and-package-ci-through-the-connector) to continue PR and CI. Interrupted publisher transactions keep using their bound ownership proof.

## 6. Evidence and sources

PW-LOCAL-A proves the shared object store through the canonical `git-common-dir`, the stable job path across repeated phase changes, and the sparse effect on deliberately omitted versioned data. Measure shared Git objects, materialized work files and active payload separately; never derive a fixed physical GB saving from a logical folder size. Windows path and lock behavior needs an actual Windows run. Scenarios, modules, actor and lifecycle are in the [test plan](https://github.com/venomenon328/picross/issues/859#prüfplan).

Technical references: [Git worktree](https://git-scm.com/docs/git-worktree), [Git sparse-checkout](https://git-scm.com/docs/git-sparse-checkout). The approved product and authority limits are decided by this repository.

On a remote worker, the tool tree belongs to the actual workflow revision and the integration tree to the checked publication base. A fresh projection uses the qualified delivery bytes of the same operation ([PW-REMOTE](PW_REMOTE.md)).

A checked remote execution supplies the Main compatibility callback during preflight and workspace preparation. Each changed Main observation goes through complete ancestry and source checks, including before and after the pinned object fetch and at the final Work and Product checks. The worker can retry preparation within one 300-second deadline and at most eight observed advances, with the same tools revision and exact Work and Product expectations. A pending private workspace publisher uses its original exact ref checks. Local PW-LOCAL, Inbox and FINAL use exact Main checks throughout.


### Workspace for published step 5 deliveries

`recover-step5` uses the private store, the bound job tree and the detached integration tree `recovery-<job>`. The projection is built with a private Git index on the expected base. Before the double push, the operation state binds the request, both predecessors and the prepared target SHAs. The [call](PW_REMOTE.md#continuing-a-published-step-5-delivery-on-current-main) applies to local and Actions execution.

## Local final order

For completion, the installed workshop uses the same store under `import-writer` as the original intake. The job worktree and the separate integration worktree share objects and their job's lock. The app loads originals as data; executable final code comes from the installation.

- If a local lock is confirmed or a remote claim is held, the local final controller releases its write slot immediately and rechecks the bound order no earlier than 15 seconds later. 300 seconds bound one acquisition round including Git I/O. A timeout without a confirmed foreign holder is its own error case. The same nonce and read-back rules apply to an interrupted acquisition and to retirement.
- A valid final order is bound to the current selection and authority and saved even when the service write slot is occupied. The workshop serializes writers of the same job; other bound jobs can progress at the same time. An acquisition message ends the wait for exactly that lock. Its local path never appears in the log.

### Warm-store finalization

Contract [PW-FINAL-PERF-A](https://github.com/venomenon328/picross/issues/1149#pw-final-perf-a); delivery and performance evidence stay in the issue/PR.

Routine local FINAL reuses this populated full store and the bound originals. Fetch only missing required objects after verifying the local object closure; a commit object's presence alone is insufficient. Keep the owned reachability bindings needed for reuse, without importing an arbitrary checkout or changing the separate reader cache.

An immutable delivery check may be reused only for its exact source/input, asset generation, main/work/product and trusted validation-version binding. Invalidate affected results when their inputs change. Prefer bounded operation-scoped reuse. Mutable remote refs, ownership, PR state, CI run/attempt/test merge and protection requirements remain separate fresh observations at the relevant write gates. Registration still checks and plans freshly before applying per [RI](../production/PUZZLE_INTEGRATION.md#one-current-input-and-core).

The installed writer checks commit types and traverses reachable history, trees and blobs with lazy fetch and replacements disabled. Fetch named gaps and verify again before use. The walk stops at the store-private `refs/pw-closure/verified`. Only this check sets that anchor, and only to a commit whose complete closure it has just verified. The ref keeps that closure from pruning, so later checks walk only the delta. A dangling anchor is ignored, and it is removed before a gap fetch. Damage inside an already verified closure is outside this check, as for Git's own ref connectivity. Main tracking and the detached job keep their anchors. A private local `refs/pw-final/<job>` keeps the confirmed product reachable. The installed writer needs no CLI toolbox checkout. Local originals require the same published reference, fresh release metadata, size and digest. New uploads still pass through the public reader.

A writer turn reuses immutable record bytes by job and full commit. For polling, one process-local proof per active job binds the validator, installed build, store, complete request and execution, origin, base, work, product, PR, access selection and asset signature. Check tag, release and original inventory again on reuse and before ready or merge. Reset on explicit admission, restart, halt or completion. Only a confirmed identical pending report skips actor and comment reads. Recheck PR, CI, protection, refs and generation for each active gate.

Refs checked at the same control point come from one `ls-remote` advertisement ([PW-FINAL-PERF-B](https://github.com/venomenon328/picross/issues/1149#issuecomment-7952539675)): for example main, work, product, job lease and a work tag in the same repository. Each ref keeps the verdict of its own read. An advertised name equal to the ref or ending in `/` plus the ref belongs to it, because `ls-remote` patterns match name endings. Exactly one equal name with a full SHA gives its commit, no row gives none, and anything else is an ambiguous binding. The typed main, work and product errors and the per-ref readback diagnosis stay as before. An external asset tag is read separately from its asset repository. An observation is reused only within one uninterrupted synchronous section, with no write, saved transition, wait, lock or claim change in between. The push, claim, release, tag, PR, ready, merge, retirement and deletion gates read freshly, bundled where possible. Expected-state, lease and lost-response readbacks stay separate reads after the write. There is no ref cache across writer steps or processes. Independent read-only local queries at one site share one Git process where the semantics stay the same, for example one `rev-parse` with several arguments or one `cat-file --batch` for committed delivery blobs. Outgoing-object checks, `merge-base` gates, coupled ref expectations and fresh registration planning are unchanged.

During local FINAL, opening a direct authenticated REST GET may retry once after 200 ms for HTTP 502/503/504 without Retry-After, connection reset or timeout. Both attempts share the original monotonic opening budget (normally 15 s, 10 s for asset metadata, capped by acquisition). Keep body reads, redirects, GraphQL and mutations single-shot. Authentication, access, invalid sources, redirects and generation conflicts retain their concrete handling. A generic network error is no retry permission. Uncertain writes use the existing ownership, expected-state and independent readback path, never a blind repeat. Existing atomic publication, locks, stop, recovery and original-byte protections remain binding.

The [FINAL timing projection](PRODUCTION_WORKSPACE.md#pw2-b-final-overview-and-bound-order) separates local work, transport, CI waiting, merge and retirement. Cold initialization and old temporary-pack cleanup are outside this first performance package.
