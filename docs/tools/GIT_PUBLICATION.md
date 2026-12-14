# Verified git publication

Scope: how work, integration and review sources reach GitHub. Authority and branch choice: [WORKFLOW §5](../dev-rules/WORKFLOW.md#5-implement). Every path checks outgoing objects **before the first upload** ([REPO-SLIM-B, B-K07](https://github.com/venomenon328/picross/issues/717#issuecomment-6996094828)), binds the expected ref state and reads the result back. PR CI only diagnoses after an upload; it never replaces the pre-check.

| Situation | Verified path |
| --- | --- |
| ChatGPT, new development branch, no local checkout | [Direct connector](#direct-connector-without-a-local-checkout) |
| ChatGPT, own existing normal development branch | [Fast-forward continuation](#fast-forward-continuation-of-own-development-branches) |
| ChatGPT with an existing full local checkout | Optional [connector publisher](#optional-local-connector-publisher) |
| New work branch via git | `python -m tools.publish_git BRANCH --expected new` |
| Existing work branch via git | `python -m tools.publish_git BRANCH --expected SHA` |
| Single API commit on an existing work branch | `python -m tools.publish_git BRANCH --expected SHA --api` (git/`gh` access) |
| PW production worktrees and resume | [PW-LOCAL](PRODUCTION_GIT_WORKSPACE.md) |
| PE maintenance (own stock, one commit on fresh main) | [PE §16](PUZZLE_EDITOR.md#16-pe-pflege-b--eigener-bestand-und-veröffentlichen): Git Data API like the direct connector, with locally computed blob and tree hashes that must match exactly |

- **Local publishers:** they share the [object check](../../tools/publish_git.py) and the [file classification](../../tools/ci_growth.py), which defines the forbidden file classes for every path. They check all outgoing commits including side lines and need a full local git database; it may be shared by several worktrees.
- **Direct connector:** checks its **single new commit** against full remote trees, diffs and an explicit parent binding. No local checkout is required.
- Review originals follow the [delivery contract](../ci/CI_WORKFLOW_V2.md#delivery-to-an-independent-reviewer).

## Direct connector without a local checkout

This is the preferred ChatGPT path for a new own branch covered by the order (`feat/`, `fix/`, `chore/`, `docs/`). It creates exactly **one commit whose only parent is the freshly read `main`**. If local tools are missing, check the connector's actual Git Data capabilities before calling a commit impossible.

1. **Before the first upload.**
   - Read the `main` ref, its commit and the full base tree through the connector.
   - Check that the new branch name, including colliding ref prefixes, is absent.
   - Check every outgoing path and byte against the ordered scope, existing file and blob IDs and modes, secrets, and the forbidden classes from `ci_growth.py`.
   - A change that cannot be verified is a concrete blocker, never a license for unchecked uploads.
2. **Blobs and tree.**
   - Create only the checked changes via `create_blob` and compare every resulting blob SHA with the original bytes through a real readback.
   - Build the tree with `create_tree` on the bound base tree plus exactly these changes. Read the full tree back and compare every changed and unchanged path with mode, type and blob SHA.
   - Binary data needs an exact byte/hash path, not just a link or file name.
3. **Commit and diff.**
   - Run `create_commit` with exactly one parent (the `main` SHA) and the checked tree.
   - Read the commit back independently and check parent, tree and message.
   - Check the full GitHub comparison against `main` for exactly the ordered diff and unchanged other files. Missing diff data never counts as a successful full comparison.
4. **Create the branch conditionally.**
   - Re-read `main` and the branch's absence just before the ref mutation.
   - Create the branch only with `create_branch` on the checked commit SHA, never overwriting an existing ref.
   - Read the remote ref back separately and report only the expected SHA as published. If `main` moved, redo the checks on the fresh base.
5. **PR and gates.** Open a draft PR on the verified head and evaluate the full diff, the real CI and review gates and merge authority per WORKFLOW. Unreferenced git objects are no published branch change.

## Fast-forward continuation of own development branches

[GIT-FF #987](https://github.com/venomenon328/picross/issues/987) allows this limited alternative to exact atomic head binding. The PR stays on its actual branch.

**Scope.**
- Only for normal development branches (`feat/`, `fix/`, `chore/`, `docs/`) that clearly belong to the order and its worker, with no known or planned concurrent worker. The branch name alone proves neither ownership nor permission.
- Excluded: target branches, foreign or shared branches, production, review, integration and data refs, coupled publications and sensitive external data mutations. Their atomic contracts (notably PW and PLAN-WEB data) stay unchanged.

**What the guarantee covers.** The [REST ref update](https://docs.github.com/en/rest/git/refs#update-a-reference) with `force=false` refuses non-fast-forward updates on the server, and this must hold for the connector call used. It prevents dropping commits but is not an exact compare-and-swap:
- A ref that moved to an ancestor already contained in the candidate could still fast-forward.
- Domain concurrency, ref re-creation and external data states are not secured atomically.
- Use `expected_sha` where offered, but never claim it is atomic without evidence.

1. **Bind and pre-check.**
   - Read the current PR, branch ref (H), target ref (B), merge base, commits and full trees. Check the order, branch ownership, absence of known concurrent work and existing foreign changes.
   - Derive the full candidate tree from these sources, and check every outgoing path, mode, blob ID and changed byte against scope, secrets and the forbidden classes before the first upload.
   - When merging B, also check B's commits added since the previous base, including side lines; never import unchecked history.
2. **Exactly one new commit.**
   - Parents: for rework, H is the only parent; for integrating the target, H is first and the freshly bound B second.
   - For conflict resolution, justify each overlap, keep all unaffected changes from both sides, and keep the PR's package plan against B. No rebase or force publication through this exception.
   - Create only checked blobs and tree, read the originals back exactly, and compare the full tree including unchanged paths.
   - Read the commit back independently: parent order, tree and message. Check the comparisons H → candidate and B → candidate, and with two parents the actual parent differences, against the checked tree, the ordered PR diff and the intended resolution. Missing diff data, unknown history or unverifiable bytes block.
3. **Fast-forward without force.**
   - Right before the mutation, re-read H, B, the PR mapping and the head. On any deviation, do not mutate; re-check on the fresh base.
   - Publish only the checked candidate on the same branch with `force=false` and, where available, `expected_sha=H`. No forced update, and no automatic retry onto another head.
4. **Readback and gates.**
   - Read the target ref back separately, also after a lost response. Only the exact candidate SHA confirms publication. On another SHA, a refusal or an unexpected state, do not mutate further; inspect the actual state.
   - Bind PR head, target base, full PR diff, conflict freedom and fresh CI and review gates to the published state. An old green run is not enough, and no extra merge approval is invented.

- **All other ref updates** keep provably atomic head binding within the same mutation, or use the local publisher with a real lease. A missing permitted path blocks only that operation; it justifies neither an unsafe update nor a substitute branch.
- **Older open PRs:** the owner may explicitly allow the newer publication rule for an older development PR's transport; all other sources stay bound to its actual head. The [ChatGPT project settings](../project/CHATGPT_PROJECT_INSTRUCTIONS.md) must match in the real project settings, because a git merge does not change them.

## Optional local connector publisher

For an existing full local checkout, [`publish_connector.py`](../../tools/publish_connector.py) stays available. It expects local git objects and exactly one local commit directly on the `main` freshly read through the connector, and needs neither GitHub network nor a `gh` login. Without a local git base, use the direct connector path instead; a missing checkout is no general commit blocker. Issue and PR metadata are reachable independently of both commit paths.

**Connector requirements.**
- The connector must read full ref and commit metadata, create blobs, trees and commits, and create a ref **only if it is absent** (`POST /git/refs` with the checked candidate SHA).
- The plain REST ref update has only a target SHA and a fast-forward/force option. A prior SHA comparison or an `expected_sha` field without proven atomic semantics never replaces an exact lease.
- The local `--api` path keeps the server-side `expectedHeadOid` binding of its commit mutation.
- Continue a running PR on its branch. Without a permitted write capability, source, issue, PR and CI access stay separately usable.

**Manifest flow.** Python commands run in the local checkout. JSON files and the manifest stay in your own workspace, never in git or the PR log, because the manifest holds source bytes. Responses must come from the named connector GETs; with `github_fetch`, decode the JSON payload from `structuredContent.content`. Tool errors, missing fields or deviations end the operation.

1. **Prepare.**
   - `python -m tools.publish_connector reads BRANCH` lists the read URLs. Store the `main` and `branch_refs` responses under those keys in `observation.json`.
   - `python -m tools.publish_connector prepare BRANCH --head SOURCE_SHA --input observation.json` builds the manifest before any object is sent: fixed `head` and `main` SHAs, the full structural diff, and base64 bytes from the checked blobs. The ref must be absent.
   - Paths GitHub cannot represent identically abort the tree comparison.
2. **Create objects.**
   - Pass the `blobs` values unchanged to `create_blob`; every returned SHA must equal its manifest key.
   - Call `create_tree` with `tree` unchanged. Only if its SHA equals `commit.tree_sha`, pass `commit` unchanged to `create_commit`. The tree hash binds all paths, types, modes and bytes, including the unchanged parts.
   - GitHub may produce another commit SHA than the local template because of author and committer metadata.
3. **Authorize the ref.**
   - Read the created commit via `GET /git/commits/SHA`, and re-read `main` and `branch_refs` via the manifest URLs.
   - Put both responses, `blobs` (expected → returned SHA), `tree_sha`, `created_commit_sha` and the raw `commit` into `candidate.json`.
   - `python -m tools.publish_connector authorize-ref BRANCH --head SOURCE_SHA --main MAIN_SHA --input candidate.json` re-checks objects, exact main, free ref, blob SHAs, full tree, single parent and message. Pass its output unchanged to `create_branch`; GitHub must refuse a ref that has been taken meanwhile. On conflict, attempt no ref change.
4. **Verify.**
   - Read the target ref via the `branch` URL. `readback.json` holds `request` (the `authorize-ref` output) and `ref` (the raw response).
   - `python -m tools.publish_connector verify-ref BRANCH --input readback.json` confirms only the authorized SHA. Run this exact readback first, also after a lost create response, and treat only a match as success. On another SHA, keep existing work and inspect the actual ref.
   - A draft PR uses the verified remote SHA as head.

## Coupled publications (PW)

- **Request closure** ([PW_REMOTE](PW_REMOTE.md#c-controlled-request-closure)):
  - Under the existing PW Jobguard and any required catalog guard, check the exact target request and the absent receipt ref. Verify the one outgoing receipt commit, its complete unchanged target tree, its sole parent, and the closed public commit text before upload.
  - Use one atomic Git push with an empty expected receipt lease and a deletion lease on the exact target SHA. Read each ref independently after the attempt, including after a lost response. Only the exact receipt together with confirmed target absence establishes closure. An ambiguous output retains the original guard owner and never retries the deletion automatically.
  - Record the verified candidate in the original worker's private persistent store before entering the push. A replacement worker in that run uses independent readbacks before settling the exact private leases.
- **Remote completion** ([PW_REMOTE](PW_REMOTE.md)):
  - The publisher checks both outgoing histories before upload.
  - One atomic push updates the expected work ref and creates the free product ref, and both SHAs are read back separately before the product PR is used.
  - On `main` progress, the remote writer checks compatibility before a new integration. The request and worker attempt are identified by the execution binding.
- **Continuing a confirmed completion** ([recovery request](PW_REMOTE.md#continuing-a-published-step-5-delivery-on-current-main)):
  - The publisher binds both existing refs, checks both histories, and pushes atomically with an explicit lease on the old work and product heads. After a lost response it reads both refs back.
  - The `main` SHA is the checked only product parent; nothing locks `main` against further changes.
  - The local final action uses the same pair publication. The app checks the origin order's data commit against the bound main tree, and re-reads the PR after creation, draft release and the expected squash merge.

## Publication diagnostics

**Package A contract:** [PW-PUBLISH-A / #1051](https://github.com/venomenon328/picross/issues/1051#pw-publish-a). This section defines the diagnostic result, not a new publication or recovery permission. The supported publication paths and their guards above stay binding.

A new publisher failure carries one closed, versioned and size-bounded public projection. Derive context from the trusted call; classify external process text privately into fixed codes and explanations.

| Fact | Required distinction |
| --- | --- |
| Context | Bound repository and the actual operation step, such as job-claim acquisition, work publication, pair publication or claim release |
| Refs | Complete affected ref set; expected absent versus expected SHA; intended target SHA versus deletion. Preserve both bindings of an atomic push without inventing which ref caused its rejection. |
| Readback | Per ref: confirmed SHA, confirmed absence, not read or unreadable. A snapshot is an observation at its read time, not proof of the whole earlier transaction. |
| Failure | Proven generation conflict, authentication/access failure, another positively recognized rejection, or unconfirmed transport outcome. Keep ambiguous and unknown causes unknown. |
| Evidence | Planned call, begun call, received response and independently confirmed state remain separate. Only validated bounded public provider identifiers may accompany the fixed classification. |

Never expose raw or merely shortened stderr, headers, credentials, Git configuration, private paths, journals or ownership proofs. Unknown, multiline or invalidly encoded provider text stays private too. Missing evidence is not reconstructed from a generic error, a missing success print or today's ref state.

Additional diagnostic reads are bounded and read-only; their failure must not mask the original failure or change its handling. In A, preserve existing exception/catch behavior, retry and waiting paths, claims, journals, checkpoints, mutations and budgets. In particular, a generic ref refusal must not become a `RefConflict` merely to improve its label. Diagnostic metadata grants no write permission. Remote attempt binding and the later recovery target belong to [PW-REMOTE](PW_REMOTE.md#approved-publication-failure-handling).

The Git push path uses `pw-publication-diagnostic/v1` from `tools/publication_diagnostic.py`. Ref observations reuse the existing independent reads. `before` records the check before dispatch and `after` keeps the first readback after dispatch. The optional `follow_up` list holds up to two subsequent observations in order, even when they confirm the target after a failed initial readback. A failed subsequent confirmation can also establish `readback_unconfirmed` after an initially correct readback. These fields require no additional Git calls. `dispatch=begun` establishes entry into the Git process call, not receipt by the server; `response=success|failure` is the process response, not independent publication confirmation. `none` means no process response established. The exact ref operations, expected and intended SHAs (null for absence/deletion), observations and fixed failure codes form the only public data. Unknown or invalid provider bytes yield no invented reason. No provider identifier is projected in this version. The separate API-commit transport is unchanged.

## Checks

- `python -m unittest tools.test_publish_connector -v` checks the offline flow with synthetic git history.
- A real connector run (direct or with a manifest) must evidence its GitHub mutations, base and tree binding and separate ref readback. The direct path was proven in [#850 / PR #852](https://github.com/venomenon328/picross/pull/852).
- A local test or a successful issue write alone proves no commit upload.
