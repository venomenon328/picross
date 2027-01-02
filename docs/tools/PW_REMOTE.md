# Remote execution for raster offers and first integration

**Target for new orders, pending activation.** Follow the [production route](PW_FLOW.md#production-route). Keep the bound local Codex operations and PW/Git completion. No new ChatGPT production dispatch, internal template upload to a worker or corresponding reader is required. Existing remote operations below still describe current and outstanding work. Shared wire names, original verification, CI and recovery remain relevant.

**Generation boundary.** [Four-step cards](../production/authoring/RASTER_OFFERS.md) apply only to `pw-raster/v2`. The five-step operations below retain their original meanings. The PW reader verifies v5 originals and qualification before displaying v2 offers. New regular PW orders bind v2 only at receipt activation or [direct start](PRODUCTION_GIT_WORKSPACE.md#entry-and-resume) before image generation. Local copy grants no authority. Resume with the original flow and limits. Stop on a mismatched client or worker and resume with the pinned generation.

A local first packet is never a remote request. Use the matching v2 worker only on the confirmed successor with its original limits, record hash and work SHA.

For external v4 jobs, routing, worker, delivery, checkpoint, continuation and confirmed removal read the origin from the bound record. The work credential stays with the game repository. The worker gets the separate asset app token only in its private process context. Rollout, the stop for new jobs and responsibility on interruption are in the [B operating plan](PRODUCTION_ISOLATION.md#b-ausrollen-und-neuanlagen-anhalten).

PW-REMOTE-A uses the [portable workspace](PRODUCTION_GIT_WORKSPACE.md), the [publisher](PW_B_CONTRACT.md) and exactly one [Actions worker](../../.github/workflows/pw-remote.yml) bound to main. The production actor translates the short order and the actual choices into the closed call. The result names the saved work state and the next step.

The worker holds the qualified input and the catalog profiles for plan and registration in one call. For separate local execution, the adapter binds the same selection through the [job worktree](PRODUCTION_GIT_WORKSPACE.md#entry-and-resume).

The approved target of the asset/write-area split is in [PW-ISOLATION](PRODUCTION_ISOLATION.md). The v4/v5 asset role covers release, tag and original bytes; work ref, product ref, PR and CI are bound to the game repository. Historical evidence uses, among others, pw-remote-delivery-v3, pw-remote-continuation-v4 and pw-remote-timeout-v2. New workers deliver pw-remote-delivery-v4, pw-remote-continuation-v5 or v6 and pw-remote-timeout-v3 with a separate execution binding. The existing request binding covers the full record hash.

[PW-IMPORT](PW_IMPORT.md) describes the bound path for new native originals in the automatically bound puzzle folder. After a background import, the resume uses the published record for prepare, original delivery and assessment. The remote operations here keep using actually published job and file bindings. After a confirmed import, step 3 in particular, and step 4 preparation and original review, can continue on the same domain core; an upload confirmation alone is not enough.

## Four-step wire

Use the pinned `pw-remote-v2` envelope and exact published record SHA-256. The operations here are transport names. Only the explicit marker in both the record and request selects this matrix. For the first two rows, `input` contains exactly `raster_flow="pw-raster/v2"`, a fresh UUIDv4 `request_id` and `action` with one key. Keep the entire request unchanged on retry. Inspect the confirmed successor before starting another operation.

| Visible task | Transport | Action |
| --- | --- | --- |
| 1 → 2 and 2 | `step3` | `commission` with `choice` (ID, mandate and actual reveal decision) and authorized `values`, then direct, assign, sweep, screening, shortlist, accept_subset, raise_budget, diagnosis, fixed, fixed_screening, fixed_shortlist, fixed_budget, profile_check, repair, palette, parameters, exception or decide |
| 3 and final decisions | `step4` | `context` with one of prepare, assessment, edit, suggest or decide. Actual final and integration decisions remain separate. |
| 4 after approval | `step5` | Exact `input={"raster_flow":"pw-raster/v2","action":"integrate"}` with the approved predecessor. Keep the issue field and the existing publication, product and PR checks. No merge authority. |

- Read [Call and bindings](#call-and-bindings) through the request fields. Read [Draft PR and Package CI](#draft-pr-and-package-ci-through-the-connector) only when handling the integration delivery.
- In ChatGPT use `operation="inspect"` on the confirmed work SHA and published record hash. For a sweep use `input={"items":[{"role":"sweep-sheet","candidate":"sweep_b-1"}]}`. For a corrected raster use its actual ID. The sheet follows the correction chain to its original template, including older assignments. Direct designs have no template.
- Before a decision request one revision alone, for example `input={"items":[{"role":"detail","candidate":"ruby","revision":2}]}`. Verify and open the [Actions originals](#reviewing-originals-in-chatgpt). Read `ruby--detail.json` and check `published_sha256` against the request. Match each manifest `part` to `views` and inspect definition, preview, proof, difficulty, reveal, template when present, grid, small and cells_clues. The report includes diagnostics, palette pairs, review, findings and instructions. Preserve the entire display including its local record hash. After any change request fresh evidence.
- For a raster choice, send `decide` with `candidate,revision,display,assessment,decisions,choice`. Bind the exact display from detail. Include `inspected,review,pairs,views,observations` in the assessment. For approval bind the same candidate and revision, owner declaration, `display_sha256` and `accept_subset` (exact subset binding or null). On rejection send null choice. There is no separate v2 select operation.
- For [palette corrections](PW_B_CONTRACT.md#palette-corrections) use the candidate's `palette_sources` entry, new output ID, label, rationale, profile, cells, mask_sha256, feature_cells, expected_palette and target. Preview with `plan_sha256=null`. Inspect the result, then submit that same plan and request ID on the same predecessor with the returned `plan_hash` as `plan_sha256`. Recheck the changed revision via `fixed_screening` and `fixed_shortlist`. Preserve its origin and cumulative costs.
- For a late category first publish and confirm the explicit background decision. With the new pins send `context.decide` with `{"background":null,"category_id":"tiere","decisions":[],"finding_decisions":[]}`, substituting the owner's actual catalog ID. Confirm the new subject and generation, unchanged text, evidence and selection before final consent on that successor.
- For `context.decide` send `background,decisions,finding_decisions`. Use a qualified ID, `none` or `standard`, or null for a previously bound choice. Record only actual declarations in order (background, final including German text consent, integration). Keep each scope distinct. Read back editorial approval before step5.

Use [image intake](PW_IMPORT.md#four-step-originals) for new originals. Read existing originals with `inspect` and explicit roles and IDs. For output delivery bind planned IDs, including `sweep_a-N` and `sweep_b-N`. Verify returned files against the successor. A screening sheet uses the selected reveal and sorted candidate IDs. Use [tool inspection](../../tools/puzzle_production/README.md#four-step-inspection) for revision-specific checks.

## Reviewing originals in ChatGPT

If the calling chat lacks the checked image bytes, it submits a bound `inspect` request itself before trying further binary downloads. This also applies to a fresh chat; the short production order is enough.

**What to request.** `input.items` holds exactly one entry per needed role, for example `{"role":"motif","candidate":"motif-a"}`. Take candidates, profile and references from the freshly read record.
- **Backgrounds:** before the choice, request the roles `background` and `prepared` with the same ID for each background offer. With `prepared:null`, the read worker renders exactly that drawing with HP-W2. For the regular template, first prepare with `step4` and open the saved output bytes directly in the result delivery. `none` and `standard` need no such request.
- **Four-step raster offers:** use [the revision-specific detail request](#four-step-wire) for a choice. The worker renders the clue panels with the same pinned editor as the standalone view.
- **Five-step preview (#1105):** `motif-raster` with the motif ID renders that motif at the corridor's target (else maximum) width and, when smaller, its minimum width, using the approved v2 corridor, else the first proposed one. Captions give size, colors, single cells and the share of motif area thinner than one cell. No certification, no record change; use it to judge whether the motif is too detailed for the raster size before approval.
- **Five-step raster production:** open the needed `reveal` and `motif`. After the step 3 publish, read the new work commit and record, then request `definition`, `preview`, `cells-clues`, `proof` and an existing `difficulty` for the concrete offer. After a sweep, `sweep-sheet` shows all its rasters in one image. For an [activated record](PW_B_CONTRACT.md#activated-raster-flow-pw-raster-b), `screening-sheet` on any raster ID shows the selected original reveal beside every open raster of both routes. With crop evidence, `crop-before`, `crop-preview` and `crop-protection` are also available.
- **Cells/clues view:** shows the full solution and both clue axes on game paper: 24-pixel cells at the top, 14 pixels at the bottom. From left to right, normal, dimmed and crossed-out clues are drawn with the current game font and outline. Both `cells-clues` and `detail` load the bound Godot editor and drawing resources.
- **Product check:** read the full bound PR diff and fetch the needed delivery originals with `inspect-product`, `product`, `pr` and the roles `product-definition`, `product-reveal` or `product-background` at the confirmed integration commit.

The normal request ref flow below starts the main worker. Its read job needs no catalog lease. It checks the current record, the concrete release generation and the selected originals and uploads an Actions artifact with one day of retention. Only after downloading it again, checking the full archive and checking the sources again does a separate job acknowledge the ref with the expected SHA. The Actions step durations and the reported original counts, byte counts and preparation times are separate measurements.

The actor runs these steps in the same chat:

1. Read the successful push trigger for the full request ref and its commit, and the successful worker on the current main. Check the concrete run and attempt IDs. Read the artifact list of the worker run and assign the artifact named `pw-<operation>-<request digest>-<run>-<attempt>` uniquely. Read the REST metadata again by ID. If the single endpoint is blocked in the connector, check the same ID, including `workflow_run`, in the freshly read artifact list of this worker run.
2. Load the ZIP once through the connector into the Python environment. It contains the role bytes, exact Git record bytes in the contents originals, the canonical request commit, the required commits, run/attempt and release bindings and both reader files. Read the Git blobs of `production_remote_delivery.py` and `production_remote_reader.py` independently under `tools/` at the confirmed tool commit. Use the [shared bootstrap](#opening-originals-and-the-reader) with mode `originals`. `--artifact` and `--collection` come from independent read-backs after completion. `read-live` opens no files. Take the named `--fresh NAME VALUE` from current connector responses, then run with `--output NEW_DIRECTORY`. With complete current read-backs, a single reader call is also possible.

   `main`, `work`, `tag` and, if present, `product` are the current ref SHAs; `record` is the blob at the work commit. `request` is the trigger head, `trigger` is `id:run_attempt:head_sha:status:conclusion`, `repository` the numeric repo ID and `ack=absent` the confirmed absence of the request ref. For `release`, use the fields id, target_commitish, tag_name, body, draft, prerelease, immutable. For each requested `asset-ID`, read the fields id, name, size, digest, label, state of the release asset. For `inspect-product`, read the matching PR with number, state, body and, for head and base, ref, sha and repo.{full_name,id}. Pass these three object kinds as canonical JSON (sorted keys, UTF-8, compact separators).
3. Open the PNGs there with the image decoder and review original and derivation against their image norms. Bind the hashes and actual verdicts to the files viewed. Handle new findings with the PW-FIND procedure. Before the follow-up operation, recheck main, work ref, record, release and asset stock and, if present, product ref and PR. The follow-up order binds this state.
4. On a lost response, first reread the existing runs and attempts and the named artifact. For an expired or faulty result, redeliver once, targeted, on a fresh binding. If the identical ref still exists, only repeat a failed read delivery after rechecking the sources. For a published result, fetch the proven successor with a read-only inspect. No new writer run and no budget use. If the error persists, report the concrete run, status and next actor. On a final lack of access or an unchanged repeated error, stop and name the saved state; no further endpoint attempts without a concrete new lead. An open publish or retirement stays with its proven owner. Report download, review, decision, publication, PR/CI, merge and teardown with their actual state.

The main worker determines registered IDs from runtime v9, categories and record names at the same Git commit. For a first integration, the product branch takes exactly the new puzzle record, the chosen resources and the extended runtime. The confirmed main result binds the record before retirement.

## Call and bindings

**Commit roles.** The request keeps its canonical envelope. `origin` is its only parent and the original value of `main` and `tools`. `execution` is the worker's actual clean main checkout. `basis` is the main commit checked for a phase. The product parent comes from the product commit read back. The current main ref may advance afterwards.

**Status mapping.** `request-status` maps the public `PW-Execution` evidence to the jobs of the concrete worker attempt. The checker reads commit parents and full Git trees, including side histories and changes reverted in between. It accepts the closed editorial planning paths and disjoint, valid foreign deliveries with a consistent runtime projection. A changed tool, rule, method or own source path requires clarification against the named commit, also for requests made before a tool change. On an unclear mutation, journal and claim stay with the owner.

**New original delivery.** Read the reader blob independently at the worker head `execution`. On the second reader call, pass the current main as `--fresh main SHA` and the value `fresh` from the checked phase `inspect-stage` as `--fresh compatibility VALUE`; it belongs to the same request, run and attempt. The other ref, release and asset read-backs are still required. For `inspect-product`, also pass `product-parent` from the first and only parent of the product commit. For a continuation, use the value of the original writer's publication phase. The PR/CI continuation still binds the current product parent and the current test merge base.

**Step 5 candidate.** Before the step 5 double push, the trusted worker logs the two prepared commit SHAs with request, base and attempt binding as `PW-Step5-Candidate`. After a lost response, the actual refs, commit parents, record and release originals confirm the published pair; the annotation proves the preparation. The rereading worker reports its own execution binding and, if main advanced, the original `product_parent` separately. `recover-step5` can also check the confirmed pair from the candidate annotation when the result line is missing. Continuation v6 carries this recovery evidence or the Actions originals of a newer attempt that only reran follow-up jobs; in that case, the writer actually run stays bound to its earlier attempt, while delivery and CI gate still check the current attempt.

**Record binding.** The actor reads the published record at the expected work SHA and checks its original references, choices, spent budgets and the order. The whole record, including release generation, asset IDs, decisions, byte counts and original hashes, is bound by `record_sha256` to the unchanged Git blob payload bytes. The worker rereads these bytes before the bootstrap.

**Submitting.** The actor passes UTF-8 JSON on stdin to the [CLI](../../tools/production_remote.py). With `submit --auth gh` it creates a request ref. The connector can do the same operation with Git Data:
1. Create the envelope. With an executable tool checkout, use the [validated envelope](#request-status-and-diagnosis-before-ref-publication) from the trusted bound tools. Without one (the ChatGPT Python sandbox has no checkout and no Git network), compute the same envelope with the standard library; it is byte-identical to `prepare_request`. The content check then happens at the worker's request gate before any write, and a rejected request uses no budget. Before every upload, check the data for scope, secrets and size.

   ```python
   import hashlib, json
   def envelope(req, mode="execute"):  # mode: "preflight" or "execute"; "continue" requires "execute"
       body = json.dumps({"mode": mode, "request": req}, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False)
       if len(body.encode("utf-8")) > 60000:
           raise ValueError("Oversized request envelope")
       ref = ("refs/heads/work-prod-control/remote/" + req["job"] + "/"
              + hashlib.sha256(body.encode("utf-8")).hexdigest())
       return ref, "PW remote request v1\n\n" + body  # ref and exact commit message
   ```
2. With `create_commit`, create exactly one commit with the freshly read main as its only parent and an **identical tree**. Read the commit independently and compare the full message, parent and tree.
3. Conditionally create the free ref `work-prod-control/remote/<job>/<object digest>` on exactly this SHA with `create_branch` and read it back. An identical repetition checks an existing order. No workflow file from a puzzle branch is used.

The push triggers the existing working ref publication check, whose successful event starts the worker on main. The worker checks repository, trigger path, unchanged tree, parent, message, digest and actual refs. The caller reads both run IDs and the result text. The worker removes only its own confirmed request ref with the expected SHA; a failed run leaves it reachable for the next call. An own authorized machine can run the same core from clean main with `python -B -m tools.production_remote execute --auth gh --root PRIVATE`, where PRIVATE is the same existing [PW-LOCAL root](PRODUCTION_GIT_WORKSPACE.md#entry-and-resume) for all local requests. The CLI defaults to the current directory. Pass the root explicitly from the trusted checkout. Never use the installed app state.

Local execute shares verified Git objects and pinned tools. It keeps scratch, detached job and integration worktrees, claims and publisher state separate per request. A job lock in the common store serializes writers of that job. Preflight and status do not prepare these worktrees. Actions keeps its own runner lifetime. Installed FINAL keeps its own preparation path.

A v1 request has exactly the fields `format=pw-remote-v1`, `repository=venomenon328/picross`, `operation`, `job`, `expected` (full work commit SHA), `record_sha256`, `tools`, `main` and `input`, plus the extra fields below. `tools` and `main` name the main commit freshly read back at start. Each follow-up operation binds its actual inputs again.

| Operation | Extra fields | Content of `input` and result |
| --- | --- | --- |
| `inspect`, `inspect-product` | for product check `product`, `pr` | Explicit `items` from the current record as in the original download above. Delivers the originals with origin and expiry. |
| `step3` | – | `motif_sha256`, the full existing image design under `design` with one named candidate, plus `profile=line\|paired` and `label`. The chosen motif file goes through the image and raster helpers, proof and independent verifier. The builder adds candidate and counter; the publisher saves the results for review. |
| `step5` | `issue` (in v2 JSON null or an actually assigned positive issue ID, in v1 an existing ID) | `background` holds the actually chosen ID, `none`, `standard`, or JSON null for reuse. `decisions` holds only actually declared, still needed PW-B decisions for background/final/integration with scope, content binding, actor, UTC time and statement. Record already accepted: `{"background":null,"decisions":[]}`. |
| `step4` | – | `prepare` lists the IDs of all intended background offers; the worker saves each canonical PNG output. After the original download, `assessment` records the actual review per candidate. |
| `continue` (v2) | – | Binds `expected` and `record_sha256` to the completion. `kind=publication\|ci`, `trigger` and `worker` (both IDs or both null) deliver a new read ZIP for the same generation. |
| `status` | `product` (commit), `pr` (number) | Empty object. Current product PR and actual PR run with head, base, test merge, run, attempt and check states. Missing, pending or approval-requiring runs need a later status call. |
| `retire` | `product`, `pr` | Empty object. Separate process with the work SHA published after completion and the current main. It checks the merged assigned PR, the integration of its merge commit and the delivered generation before retirement. |

**Further step 3 and step 4 inputs.**
- An already declared but not yet saved motif or parameter choice can be recorded by `step3` before the design with `input.choice`. It holds `candidate`, `motif_sha256`, `approved` and the actual `declaration` (actor, UTC time, statement, and `crop_protection` if any).
- To continue a review, `input.assessment` takes exactly `candidate`, `definition_sha256`, `preview_sha256`, `review`, `observations` and `ready`. The builder checks offer readiness. A review uses no further raster attempt.
- The finalizer can compute the content binding of an actually submitted decision itself from the bound bytes, current review verdicts and accepted findings. Bindings supplied with it must match.
- `step4` with `input.assessment.observations` records current concrete PW-FIND observations on the derivation. Unchanged combined statements stay authoritative.

A v2 Step 5 input may also include `category_id` only if the bound production record has no category. It is an explicit user decision, not inferred data. The finalizer retains earlier image/raster/background choices, updates the editorial subject and requires fresh final and integration bindings for the resulting record. The selected ID must exist in the actual catalog at registration; the local PW also validates it on admission against the pinned Main catalog. A category already bound in the record cannot be overwritten by this option. Older requests without a category cannot register a missing-category record; a renewed explicitly authorized final order is required.

**Step 5 order.** Finalizer, preparation/export, read-only plan, fresh registration and the check of the full staged product diff run in this order. The product commit contains the selected delivery and its build-free [branch plan](../ci/CI_WORKFLOW_V2.md#package-plan). Bind it to the request repository and product branch, including recovery on a fresh basis. The asset repository does not enter the key. Keep original checkpoint paths and hashes. Historical singleton reads require the original product parent with a known old generator and the exact bound plan bytes. The offline reader uses the archived originals, including both pinned contents for such a historical read. A missing current plan blocks continuation. Completion compares exactly this commit and the same input. The publisher pushes the completed work record and `content/integrate-<job>` in one atomic push with two expected ref values. The v2 worker confirms the published generation. The actor takes over the draft PR and its PR CI as follows.

### Draft PR and Package CI through the connector

The normal v2 path uses the bound Actions ZIP and the offline reader in the same chat. Before step 5, check repository name and numeric ID and the capabilities for Git Data, PR, Actions original download and Python 3.11+. The download must make the ZIP bytes available in the same Python environment. Report missing capabilities and the last saved state concretely. A regular first integration uses `format=pw-remote-v2`, `operation=step5` and `issue:null`; an actually assigned issue ID may be passed. Creating the product PR and the approved merge are up to the calling actor.

#### Opening originals and the reader

1. Reread the successful push and main worker for the original step 5 request. After a confirmed double push, the read job `continuation` delivers the artifact `pw-continue-JOB-REQUEST_SHA-RUN-ATTEMPT`; exactly this name must appear in the current successful run. Confirm artifact ID, name, length, digest, timestamps and `workflow_run` separately through the single request or the freshly read artifact list of the run. Read the actual run again after it finished. `REQUEST_SHA` is the original step 5 request commit SHA, also for a redelivered continuation.
2. Open the ZIP directly as a file in the Python environment through the connector's GitHub artifact download. With an independent `github_fetch_file`, read the Git blob of `tools/production_remote_reader.py` at the current tool SHA from the checked main. The run supplies the ZIP member file to check; Python must check exactly its Git blob ID before running it.
3. Use the following short standard-library sequence in the Python workspace. `archive`, `digest` and `blob` come from the separate reads. For step 5, use `mode=continuation` and an empty `delivery_blob`; for original deliveries, `mode=originals`. The independent artifact length is `bytes`. Run the CLI call with the other arguments in the same workspace. The bootstrap unpacks no file paths and runs only the Git-checked reader.

```sh
python -I - "$archive" "$bytes" "$digest" "$common_blob" "$mode" "$delivery_blob" --tools "$execution" \
  --artifact ID NAME BYTES DIGEST CREATED EXPIRES RUN HEAD REPO_ID HEAD_REPO_ID BRANCH EXPIRED \
  --collection RUN ATTEMPT HEAD BRANCH PATH REPO_ID STATUS CONCLUSION <<'PY'
from hashlib import file_digest, sha1
from pathlib import Path
import sys, types
from zipfile import ZipFile

path, size, digest, common, mode, delivery, *options = sys.argv[1:]
if mode not in ("originals", "continuation"):
    raise SystemExit("Unknown reader mode")
pins = {"production_remote_reader": common}
if mode == "originals":
    pins["production_remote_delivery"] = delivery
archive = Path(path)
if archive.stat().st_size != int(size) or int(size) <= 0 or (mode == "continuation" and int(size) > 17 * 1024**2):
    raise SystemExit("Different ZIP length")
with archive.open("rb") as stream:
    if "sha256:" + file_digest(stream, "sha256").hexdigest() != digest:
        raise SystemExit("Different artifact digest")
    stream.seek(0)
    with ZipFile(stream) as bundle:
        code = {}
        for name, blob in pins.items():
            rows = [r for r in bundle.infolist() if r.orig_filename == name + ".py"]
            if len(rows) != 1 or not 0 < rows[0].file_size <= 131072:
                raise SystemExit("Expected one bounded reader")
            raw = bundle.read(rows[0])
            if sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() != blob:
                raise SystemExit("Different trusted Git blob")
            code[name] = compile(raw, name + ".py", "exec")
for name, program in code.items():
    module = types.ModuleType(name)
    sys.modules[name] = module
    exec(program, module.__dict__)
args = ["--archive", path, *options]
if mode == "originals":
    module.originals_cli([*args, "--reader-blob", delivery, "--common-blob", common])
else:
    module.continuation([*args, "--reader-blob", common])
PY
```

`--artifact` takes the original artifact ID, `name`, `size_in_bytes`, `digest`, `created_at`, `expires_at` and the run fields `id`, `head_sha`, `repository_id`, `head_repository_id`, `head_branch` and `expired`. For `--collection`, use the independently freshly read run fields `id`, `run_attempt`, `head_sha`, `head_branch`, `path`, `repository.id`, `status`, `conclusion`. `EXPIRED` is `true` or `false`.

The first run prints `read-live` with the sources and IDs needed. Then read the following values directly through the connector and add one `--fresh NAME VALUE` parameter each. Write `null`, `true` and `false` in lowercase and numbers in decimal. The reader must establish equality.

| Name | Freshly read value |
| --- | --- |
| `repository` | Numeric ID from the repository object. |
| `main`, `work`, `head` | SHAs of the refs `main`, `content/pw/JOB` and `content/integrate-JOB`. |
| `request-commit`, `trigger`, `worker` | `head_sha` of the original push and, per run, `id:run_attempt:status:conclusion` from `actions/runs/ID`. |
| `tag`, `release` | Commit of the tag `work-prod-JOB` and `id:target_commitish:draft:prerelease:immutable:tag_name:body` from `releases/ID`. |
| `assets` | All pages of `releases/ID/assets`. Per asset `id:name:size:label:state`; sort the full strings lexicographically and join them with commas. Without assets `empty`. |
| `workflow-file` | Blob SHA of `.github/workflows/ci-modular.yml` at the current main. The collector binds the active workflow to the original worker preflight. |
| `slot`, `pr` | Through `pulls?head=OWNER%3Acontent%2Fintegrate-JOB&state=all&per_page=2`, read the empty slot as `empty` or the unique PR number. For a bound PR, also `number:state:draft:mergeable:mergeable_state:merge_commit_sha:base.sha:head.sha:REQUESTDIGEST` directly from the single PR, including its full ownership marker and the expected head/base repositories and refs. |
| `ci` | Only for CI. All pages of `actions/runs?event=pull_request&branch=content%2Fintegrate-JOB&head_sha=HEAD&per_page=100&page=N`. Look for `.github/workflows/ci-modular.yml` and the bound workflow ID. Pass the newest matching `run_number` with its currently read attempt as `workflow_id:id:run_attempt:status:conclusion`, or `missing` without a match. |

The strict attempt reader reports missing jobs, or completely missing docs steps, of a successfully finished bound attempt separately. If the PR explicitly reports mergeability as still unknown, the local final controller also waits for the test merge SHA or the still missing original (404 when reading that commit). A checkout step alone does not confirm the test merge. An existing differing checkout, a foreign job binding or duplicate jobs block continuation. The local final controller uses the limited recheck budget from [PW2-B](PRODUCTION_WORKSPACE.md#pw2-b-final-overview-and-bound-order).

The archive contains only `manifest.json`, `originals.json` and the Git-checked reader. The collector takes over complete required REST originals, all bound job and asset pages, the unchanged Git record bytes and exactly two original lines from the bound worker job. It requests the time-limited log download with the read-only Actions token and loads the bytes separately, without a token, from GitHub's log storage. The same download applies to the first delivery and to older bound step 5 runs. On a transport error, the collector reports job ID, download stage and error class. The reader compares the full delivery paths with completion and checks ZIP length, SHA-256, member names, manifest, execution revision, attempt and expiry. Actions keeps the ZIP for one day; the manifest deadline ends one minute before the second-precise Actions deadline. The payload never has to pass through a chat message or a hand-made JSON wrapper.

#### Draft, CI and resume

**Draft PR.** On `pr-ready`, use the `draft_pr` data unchanged for the draft `content/integrate-JOB → main`; `issue` as an API parameter is dropped. Then read back PR slot, PR head, base, owner and draft status separately and freshly. On a lost response, first reread the same slot: an open matching PR yields `pr-bound`; several, closed or foreign matches block. A confirmed slot and a valid current reader need no further product PR or status worker. The full product diff, the required original reviews and the bound final acceptance stay prerequisites.

**CI delivery.** Once GitHub has run the PR CI, deliver the still needed originals once, targeted, through `operation=continue` with `input.kind=ci`.
- The call form is the normal request commit with an unchanged main tree and the expected new request ref. Before collecting, establish the draft/ready state to check as soon as its approvals exist.
- The read path starts through the existing push trigger, runs without a catalog lease and acknowledges only its own request ref after the download back and the archive check. It publishes no work or products.
- `expected` and `record_sha256` bind the **completion** here; `main` and `tools` bind the freshly read main. `input` holds exactly `kind`, `trigger` and `worker`. For `trigger` and `worker`, give the original step 5 run IDs if known, otherwise both `null`. The automatic search uses the shared ownership digest from the published commits; on an ambiguous result, use the independently proven IDs.
- For a lost or expired first delivery, use `kind=publication`. A matching published E state can also continue this way if the originally bound step 5 main still fits. If main advanced and the product parent no longer fits, check the bound recovery path and report the needed rework.

**Merge gate.** `checks-passed` requires successful `docs`, `verify (source)` and `ci-required`, a skipped `review-attachment`, the exact successful `PR N / HEAD / BASE / TESTMERGE` line and the actual test merge parents. Missing, pending, approval-requiring and red runs keep their status. Before an authorized merge, reconfirm main, PR, head, base, test merge, new run or attempt, freedom from conflicts and branch protection directly through the connector. Check protection on the `branches/main` object and the rules reachable for the actor per [step 5 §8](../production/authoring/PUZZLE_AUTHORING_STEP_5.md#8-abgenommenes-ergebnis-ins-spiel-integrieren). `status` stays a diagnosis for older bound orders and gives no stricter CI approval. Historical v1 orders keep the direct original CLI input `python production_remote_reader.py originals.json`. Before a call without confirmed completion, the existing [recovery path](#lost-responses-and-resume) applies.

**Product PR evidence.** In the product PR, document the selection, final acceptance, originals, full diff, own self-review and the actual CI run. After confirmed main, close the matching generation with `retire` and document the result in the product PR.

## Call access and operation

For the conditional creation, the caller needs contents write access to the concrete repository. The worker uses Contents and Pull requests for writing, Actions and Issues for reading. Git, REST and the original reader get the same chosen run identity. The read-only diagnosis distinguishes from an actually confirmed mutation. Credentials belong only in the run context. A configured app access uses the repository installation through `PW_REMOTE_APP_ID` and `PW_REMOTE_APP_PRIVATE_KEY`; the worker limits the short-lived installation token to the current repository and the named operations. Provisioning is part of the operator's order.

For existing v1 orders, worker PR creation including `pr-access-required` stays available after a confirmed double push. Without an app, Actions uses its repository token. A v1 PR event may need an approval; the actor can continue from the bound completion with the connector route and read the actual PR run. See [GitHub token behavior](https://docs.github.com/en/actions/concepts/security/github_token) and [trigger rules](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow).

The isolated test mode `PICROSS_PW_REMOTE_TEST=1` binds only `venomenon328/picross-remote-test`, its numeric repository ID, the original Git anchor and the synthetic job `pz-remote-t02`. The publisher checks `test_only`; registration requires the committed synthetic catalog marker. The [package decision](https://github.com/venomenon328/picross/issues/859#issuecomment-7131900027) separates the isolated evidence from the productive operating approval.

### Step 3 on the published candidate

| Action | Before C | Call in `step3.input` | Use (raster attempts, repair rounds) and newly due check |
| --- | --- | --- | --- |
| Motif choice, import, original download, review | A/B | `choice`, `design`, separate `inspect` operation, `assessment` | Import 1/0. Check own definition, proof, difficulty and views. Review 0/0. |
| Raster sweep in a v2 corridor ([#1054](https://github.com/venomenon328/picross/issues/1054)) | approved v2 corridor | `sweep` | n/0 for the n rows actually added (at most `count`). Screened imports do not count. Check each added candidate like an import. |
| Open domains, cross lines, solution witnesses if needed | proof available | `diagnosis` | 0/0. Bind the definition and proof read. Search only on explicit request for an open case. |
| Profile check | local raster helper | `profile_check` | 0/0. Definition, revision and design verdicts stay bound. Check changed proof, difficulty and Q-H03. |
| Fixed correction, empty edge crop | local fixed derivation, crop reader | `fixed` | 1/0 per actual derivation attempt. Full unchanged crop without edit 0/0. After a cell or size change, new revision and raster check. |
| Palette on an unregistered regular raster | [local step 3](../../tools/puzzle_production/README.md#pw-palette-correction) | `palette` | Preview and unchanged result 0/0. Fixed attempt 1/0 including duplicates. New ID, technical checks, inspection and choice. |
| RP-5 | search core with import bundle | `repair` | 1/1 for the search actually run, including no find or abort. Record a new usable state only on a find. |
| Adjust corridor, motif protection or budget | builder | `parameters`, `budget` | 0/0. Bind the actual statement. Update only the affected technical facts. |
| Technical exception, finding acceptance, choice | PW-B and PW-FIND | `exception`, `findings`, `select` | 0/0. Bind the concrete evidence or accepted findings to the candidate. The declared choice leads directly to `background_review`. |

None of these operations uses an image correction. Invalid inputs fail before anything is recorded. The confirmed work SHA and the request digest identify the resume after a lost response.

`pw-remote-v1` covers the single operations; the [D extensions](#pw-remote-d) below use `pw-remote-v2`. `input` holds exactly one operation name with one object. Its `source` holds `candidate,revision,definition_sha256,matrix_sha256,proof_sha256,motif_sha256,parameters_sha256`. File hashes refer to the unchanged bytes. The matrix hash binds the canonical JSON of the numeric `solution`, the parameter hash the full list `parameters.approved` (SHA-256 without the final LF, like `contract.digest`). A missing proof has the value null. The outer record hash additionally binds release generation, asset IDs, findings and decisions.

| Object | Mandatory fields besides `source` |
| --- | --- |
| `diagnosis` | `uniqueness` (bool), `max_nodes` (0–100000). The response holds open domains with original coordinates, rows/columns, profile and end reason. With a requested search, resources, checked witnesses and, for two solutions, their difference positions are added. |
| `profile_check` | `profile` (line or paired), `rationale`. A complete certification is reused. The current runtime format uses v2 clues also for one foreground colour. The concrete paired proof names its matching wire profile. |
| `fixed` | `output,label,profile,rationale,cells,mask_sha256,edits,crop,max_changes`. The mask is a full boolean matrix; its hash covers the canonical file bytes including LF of `{before_sha256,motif_sha256,cells}`. `edits` uses numeric IDs and 0 for empty; `crop` is the half-open original rectangle. Example of one edit: `{"x":4,"y":0,"before":0,"after":1}`. |
| `palette` | Same fields as fixed through `mask_sha256`, plus `expected_palette,target,plan_sha256`. Use the same optional `feature_cells`. See [PW-B](PW_B_CONTRACT.md#palette-corrections). |
| `repair` | The same fields up to and including `mask_sha256`, plus `config,extra_changes_reason`. The config object holds the [RP-5 search parameters](../../examples/rp5/README.md). Leave free only regions allowed by the hypothesis. A higher cell budget in a later round needs a concrete prior reason, otherwise `extra_changes_reason` is null. |
| `exception` | `criterion,evidence,declaration`. For a diagnosed edge finding use `frame`, for a concrete negative colour pair e.g. `palette:1:2`. The worker saves the declared evidence bytes and binds the definition. |
| `findings`, `select` | `finding_decisions` holds, per handled finding, `id,expected,action,treatment,actor,timestamp_utc,statement`. `expected` is its current PW-FIND binding hash. The choice also holds `declaration`. For an acceptance already in force, the empty list is enough. |

**Correction successors ([PW-CANDIDATES-A](https://github.com/venomenon328/picross/issues/1152#pw-candidates-a)).**
For `fixed`, `palette` and a successful `repair` find, `output` is a fresh candidate ID
with unused payload paths, and `label` names the immediate `source.candidate`
per [PW-B](PW_B_CONTRACT.md#candidate-corrections-and-visible-identity). The worker
adds the prefix when given only the description. Keep the
source and its unchanged files/evidence until actual choice. No `replace` flag,
in-place overwrite, extra creation confirmation or automatic successor selection.
The 20-row limit and cumulative operation budgets remain; capacity is a concrete
blocker, never authority to silently remove the source.

`fixed` and `palette` may reopen an already selected raster: `operation=production`,
source is exactly `selected.raster`, and state is `background_review`,
`content_ready` or `editorially_approved`. Preflight and execution check the
same complete current source binding. With a valid newly published successor,
set `selected.raster` and `selected.background` to null and state to
`raster_review`; remove dependent raster/background/final/integration decisions,
background offers and composition findings. Preserve selected reveal/motif,
approved parameters, the source raster and valid unchanged evidence.
The successor remains unchosen. A publishable draft with open proof may reopen
the choice, but is no qualified offer; apply step 3's existing diagnostic rules.
Invalid input, technical failure, no-op or duplicate without a new candidate
must not reopen it. `registered` and background maintenance are excluded.
Profile check, diagnosis, budget, repair and selection still require an open choice.

For an incompatible target, first obtain a real corridor decision. Only for a return from a selected raster, include its full `source` in the separate `parameters` request alongside `previous,motif_sha256,approved,declaration`. This explicitly reopens step 3 under the same phase and source restrictions, requires changed parameters and must retain the correction basis. Then read the new record and build a fresh preview. No implicit corridor change in `palette`. Activated rasters retain the predecessor's numeric roles and anchors, with a bound palette transformation and a fresh screening. A colour-changed corridor may leave historical sources for correction, excluded from screening sheets and selection; retain the selected origin chain when compacting.

Submit `palette` with null `plan_sha256` for a read-only `diagnosed` response. Show the returned `palette` comparison, including warnings. On authority to proceed, copy its `plan_hash` into `plan_sha256` on the same input and predecessor. Only this second request can include v2 result delivery. Request `preview` and `cells-clues` for the successor. Retry a lost response with the identical full request, including the original expected work commit.

**Raster sweep (`sweep`, #1054).** Fields instead of `source`: `motif_sha256,template,profile,count,prefix`.
- `template` holds exactly `source_id,origin,rights,briefing,working_mode,background,alpha_below,palette` of an image design (mono: only `ink`). Size, crop, fit, trim and variants come from the single approved `picross-raster-parameters-v2` option; a record with v1 or several v2 options is refused.
- `count` is 1–8 (standard 6) and is capped by the remaining `raster_candidates` budget and the record maximum of 20 rasters. `prefix` matches `[a-z][a-z0-9_]{0,23}`; the added IDs are `<prefix>-1`, `<prefix>-2`, … in offer order, with the automatic label `B × H · Monochrom|Farbig · Sweep N · originalgetreu|bereinigt 1|bereinigt 2`. An `assessment` may replace that label with an optional `label`.
- The worker rasterizes every admissible import (color: `majority`, [#1105](https://github.com/venomenon328/picross/issues/1105)) and, with `derivation.cell_edits`, adds cleaned variants of each. It filters color count, frame, exact duplicate matrices and negative palette pairs, screens the rest with the line solver (5 s, 50000 lines each, 300 s in total) and ranks solved before stalled, then by motif fidelity. It certifies per size the best faithful and cleaned rows with the regular budgets. A solved row that fails the independent certification is dropped, so every added row from a solved import carries a verified proof. Without any solved import, the best stalled draft is added for `profile_check` or `repair` only; it is never an offer. Without any admissible import the response is `no-op` and nothing is published.
- The response holds `sweep` (crop, trim, threshold, screened/filtered/solved/uncertified counts and the top ranking) and `rasters` (with `clean`, `specks` = single-cell foreground areas, `colors`). With `pw-remote-v2`, `delivery` may name planned IDs `<prefix>-1..count`; candidates the sweep did not produce are reported as missing.
- **Five-step contact sheet:** the role `sweep-sheet` on any produced ID delivers one PNG with the selected motif and every raster of that prefix (five-cell grid, caption with ID, size, variant, color count and single cells). Use it instead of a `preview` per candidate for the visual comparison.

**Direct drafts and screening ([PW-RASTER-B](https://github.com/venomenon328/picross/issues/1397#pw-raster-b)).** Only for an [activated record](PW_B_CONTRACT.md#activated-raster-flow-pw-raster-b); others refuse both inputs, and an activated record refuses the single `design` import.
- `direct` holds `reveal_sha256,option,palette,profile,drafts`. `reveal_sha256` binds the selected reveal original that was the only image input; neither the motif template nor sweep images or matrices may be used. `option` is the approved zero-based corridor, `palette` the foreground roles `id,rgb` in sorted ID order (mono only `ink`). `drafts` holds one or two objects `id,label,cells,protected`: a free candidate ID, a visible label, rectangular rows of cell IDs (0 empty, 1..N in palette order) and one anchor `feature,x,y,value` per approved protected feature. The worker binds reveal identity and context itself, checks the full corridor including minima, frame, colours, anchors and duplicates across both routes, and certifies each draft independently with proof, rating and exact preview. Each draft that passes its input checks is charged once, also as duplicate or without certification; the response names `started` and the error per draft. Without any started draft the response is `no-op`. With `pw-remote-v2`, `delivery` may name the planned draft IDs; drafts without a result are reported as missing.
- `screening` holds `verdicts,actor,timestamp_utc`. Each verdict names `candidate,definition_sha256,preview_sha256,outcome` with `Geeignet`, `Korrekturbedarf` or `Verwerfen` for the published revision, typically after one `screening-sheet`. No essay, no delivery, no budget. Only a current `Geeignet` with all technical gates becomes an offer; `select` refuses any other state.
- **First round:** `sweep` with count 6 and one `direct` request with two drafts; together at most eight rows, the sweep count is capped accordingly. Shortfalls are reported, never filled.
- **Repair rounds:** `repair` may carry `hypothesis` (required from round 3) and `reserve: true` (required for round 5). Every successful `fixed` or `repair` successor gets a correction origin and needs its own screening.

**Parameters and budget.**
- `parameters` uses the fields `previous,motif_sha256,approved,declaration` instead of `source`. `previous` binds the old parameter list. The new statement binds the actually approved full corridor and, if any, `crop_protection` (definition hash → mask file hash).
- The worker checks earlier crops against the new corridor and motif protection. Compatible crops keep their original evidence. The builder removes incompatible ones from the current selection, and the response names their IDs in `retired_crops`. Attempts already used still count.
- For changed limits, `budget` uses `previous,limits,declaration` with the digest of the old limits. Every statement holds `actor,timestamp_utc,statement`.

**Protection masks.**
- For a saved raster without an earlier mask file, RP-5 and fixed cell edits can use the existing feature approval directly: in `feature_cells`, give each approved feature text as `feature` with its protected original coordinates `cells:[[x,y],…]`, and check the actually correct mask against the motif. An already bound mask must match byte for byte.
- For a crop on protected motifs, the PW-B binding of the protection file in the actual motif decision also applies.
- For RP-5, the search region is set by the unprotected cells. `region:[[x,y],…]` can narrow it before the search to single unprotected original coordinates, for example an open flap.
- An actual corridor change and a raster derivation need two bound requests. With an unchanged corridor, the new protection binding can go with the fixed derivation through v2. Before the choice, read back the new qualification and current source at the confirmed work ref.

**Worker response and budgets.** The response names request digest, predecessor, work commit, record hash and measured seconds. For fixed correction, profile check or RP-5, it adds candidate, proof status and certification, or for no find the search end reason and use. The number of alternatives actually present may be below the cumulative attempt counter. After publication, open the views through `inspect`. For RP-5, the solver runs and the independent verification of the final proofs share the reserved final budget; the R4 rechecks for the current SD2 rating also use the same remaining lines, paired work and monotonic deadline. The standalone SD2 analysis and its trace check keep their own budgets. A controlled abort saves the concrete end reason and the use on the previous draft. For fixed correction and profile check, the worker uses by default 120 seconds and 100000 line evaluations for the solver, and the same limits for the checker.

### Background choice and finding acceptances in step 5

Before the choice, the actor requests preparation of all offered IDs in step 4, then opens the saved originals and outputs in the result delivery. A read-only `inspect` is required when no valid delivery exists. Per candidate, `input.assessment` holds `candidate`, `original_sha256`, `profile`, `sha256` of the output, the full verdicts in `review` and the concrete `observations`. After publication, step 5 needs only the bound choice with the actual final statements. `none` and `standard` need no derivation evidence.

With `input.finding_decisions`, the same order can accept open findings of the selection or its combination. Each entry names `target`, finding `id`, the expected PW-FIND binding hash `expected`, `action=accept`, `treatment`, `actor`, `timestamp_utc` and `statement`. Final and integration decisions bind the state including finding acceptances, review verdicts and output hash.

## PW-REMOTE-D

The existing single delivery with `pw-remote-v1` and `inspect-product` stays available. `pw-remote-v2` applies to `inspect`, `step3`, `step4` and `step5`. Request envelope, canonical digest and expected request ref stay the same. All fields and roles are closed.

- A `step3.input.fixed` may also contain `protection` with the fields `actor`, `timestamp_utc` and `statement`. The actual statement applies to the cells bound in the same fixed plan and its `mask_sha256`. `feature_cells` maps all approved protected features to the protected coordinates. The published parameter corridor and budget limits apply unchanged. The addition requires a new mask binding for exactly this source and keeps existing crop approvals. The builder saves the binding and the derived variant together. An unchanged crop without a cell edit stays a no-op; a mask binding still needed then requires its own parameter decision.
- Except for the [single detail request](#four-step-wire), in v2 `inspect.input.items` names every pair of `candidate` and `role` explicitly. For example, three offered backgrounds can be requested in one ZIP with `background` and `prepared` each. Each role is resolved from the same pinned record and its own candidate revision. File names have the form `<candidate>--<role>.<suffix>`. The consumer checks path, original reference, media type, length and digest per pair, also for roles of the same name.
- A v2 write request may contain the field `delivery` with the same list of role pairs. For fixed, import and RP-5, at least one raster role must name the declared result ID; for a profile check, the result ID is the checked candidate. For `step4.input.prepare`, only the named background IDs and the roles `background` and `prepared` are available. The delivery job reads the actually published immediate next generation in the same run. The v2 manifest part `missing` names requested proof, difficulty or crop roles for which the record has no evidence. If fetching a bound original aborts, the delivery stays open. Duplicates, plain no-finds and no-ops deliver no invented variant; if needed, review the existing candidate afterwards.

The v2 result ZIP delivers both Git commit objects and the exact record bytes at input and successor, machine-readably in the same archive.
- For the [original download](#reviewing-originals-in-chatgpt), confirm the successor and record blob independently at the current job ref. The consumer checks the only parent, the `PW-Remote` request digest, both record hashes, job and release generation and the original trigger, worker, attempt and artifact data.
- For locally failed or expired downloads, first read back the actual job ref, the publication and the expected request ref. With a confirmed publication, compare the single parent and the PW-Remote ownership digest at the successor with the original request. Use the valid artifact of the existing attempt first; only when redelivery is needed, submit a read-only inspect for the same roles at the confirmed successor.
- With a still open identical request, its bound recovery stays reserved for the owner. No automatic writer restart. The original request ref is removed only after a successful download back and a renewed binding check by the responsible ack operation. For a targeted inspect, check its own delivery result first.

Cells/clues views use the official editor archive pin from `p1_preflight`. The Actions key binds cache format, repository ID, system, architecture, release and archive SHA-256. Each run checks the regular file and the digest before unpacking. On damaged cache content, the local entry is isolated and the official download repeated. Editor and import of the isolated project are shared per run across several views. Definitions and views live outside the import scan. The renderer gets no write identity. Cache state, archive bytes and times for check, download, unpacking, import and views appear in the staging result.

## Lost responses and resume

On a regular switch to the local writer, the follow-up order binds the currently confirmed work SHA. [PW-LOCAL](PRODUCTION_GIT_WORKSPACE.md) checks and materializes its saved successor in the own job worktree. The domain operation and running remote requests keep their original revision and original binding.

Before a success message and the product PR creation, the remote entry checks the actual asset stock of the bound release generation. If it reports open remnant IDs from the predecessor, the owner continues the same order in the original private operation folder. Unbound IDs need separate clarification; the fresh call deletes nothing for that.

For the same order, the request ID stays stable. After a lost ref or PR response, the actor first checks the bound successor commit, its parents, the product ref and the PR mapping. The separate time fields are seconds for actually measured sections. Unobserved queue, CI and waiting times stay open; the duration of an API call measures only that call.

**Controlled timeout after the domain computation in the main worker.** If the publication deadline ends before the mutation starts, the worker keeps the request ref and saves the checked draft for one day as an Actions artifact in `venomenon328/picross`. People with read access to the Actions artifacts can read this data. The backup contains the local record, new or changed referenced original bytes and, for step 5, the checked files of the prepared product commit. The next worker gets already published originals from the bound release generation. Private journals, ownership proofs, Git configuration and credentials stay in the worker.

After the lease is released and within the retention period, **rerun the failed jobs of the same PW remote run**. The new worker checks request commit and digest, the earlier execution binding and product parent, predecessor, affected release generation, origin and SHA-256 of the artifact and the single payload items. From these it builds its own local publication state, so the original step and its decisions are reused. If the backup is missing, expired or its bindings differ, the resume ends with a need for clarification. An unclear mutation outcome or a hard runner loss justifies no transferable lease and no promise to restore unpublished bytes.

When the earlier execution step was demonstrably skipped, the current worker can proceed under the existing work, product, release and claim checks. A failed execution with a valid checkpoint uses the bound worker and retained bytes. A proven early stop of an original choice or parameters request can use the [bounded recovery envelope](#b-proven-unpublished-continuation). Other failed executions without a checkpoint stay open for clarification by the original owner. A confirmed publication uses the read-only path above.

**Own private operation folder.** It holds the publish intent and, if any, the PW-LOCAL journal and the ownership proof for the job claim, for legacy also for the extra catalog lease. Continue with the unchanged request and the original `--root`, never the generated `pw-...` subdirectory. The full request digest identifies the owner. An older request with its own verified `picross-production` store continues there unchanged. On a missing or conflicting binding stop and resolve ownership. Do not move, combine or delete stores.
- For a v2 successor that is already pushed but whose publisher completion is pending, pass the unchanged request on stdin to `python -B -m tools.production_remote recover --auth gh --root PRIVATE`, using the originally bound clean tool revision and the original private root.
- For step 5 v2, continue the same unchanged request with `execute` in the own private folder instead.
- Each entry requires the matching journal. Own lease recovery requires an ownership proof that matches the order and the remote ref.
- The resume confirms the existing work commit, cleans up its bound predecessor remnants and updates the journal. Domain computation, counters and work commit stay. For a still missing delivery, read the confirmed successor per the [original download](#reviewing-originals-in-chatgpt).

After a runner loss, a new process can find confirmed results again from Git and bound originals. A foreign writer may publish during preflight, domain computation and read delivery. The own publisher waits under competition within the shared acquisition deadline. The result reader rechecks the asset stock of the bound release ID, the immediate successor and the original bytes. If the currently held lease carries the same job/predecessor binding in the public commit text, the own publisher is still open. An owner change in between at another job does not affect delivery. Open predecessor remnants or unbound IDs block delivery. An own incomplete transaction still needs the original private work root or separate clarification. An expired clock transfers no lease. After confirmed completion, remove the own work data no longer needed as the order says. No recovery download is created.

### Request status and diagnosis before ref publication

With an executable tool checkout, the input check runs from the trusted bound tools for both the CLI and the connector path. It needs no image packages or credentials. Without a checkout, use the standard-library envelope from [Call and bindings](#call-and-bindings); the worker runs the same check at its request gate, and the worker log names a rejected input:

`python -S -B -m tools.production_remote prepare-request < request.json`

Add `--diagnose-only` for preflight mode. The result contains the canonical envelope, full ref, commit message, envelope digest, domain request digest, only parent, and tool, work and record binding. Read the tree belonging to parent and main independently. Preparation checks all approved parameter alternatives with the same domain validator as a parameter change. On an input error, first correct the named input and use only actual approvals. The worker validates the same content again.

For a published or acknowledged request:

`python -B -m tools.production_remote request-status --auth gh --ref refs/heads/work-prod-control/remote/JOB/DIGEST --commit SHA`

**Reading the status.**
- The diagnosis separates a proven failure at the request gate from failures in read/render preparation, upload or verification, using the steps of the bound Actions attempt. Without enough step evidence, the phase stays unknown.
- An artifact find (`found`) is not a read approval. `available` requires a successful current attempt, proven verification and acknowledgement, the removed request ref, confirmed current sources and, for a result delivery, a settled publisher. The original reader still checks the archive and all fresh bindings on its own.
- With a running attempt, wait. For a failed delivery of a confirmed successor, a purely read-only inspect is an option after a source check. Unclear artifact metadata or source bindings and unproven acknowledgements allow no recommendation for a new request. Verification and acknowledgement steps are reported separately as confirmed, pending, failed or unproven; a request ref that still exists stays open. The diagnosis path opens no ZIP and writes no refs.

Optional `--trigger ID` and `--worker ID` help the search. In Python, the matching entries are `production_remote.prepare_request(req, mode)`, `production_remote_status.request_status(ref, commit)` and `production_remote_status.diagnose_request(req, mode, commit=..., observation=...)`. Remote reads run in the selected `work_publish.publisher_auth` context and need read rights for Contents, Actions and check run annotations and, for external results, the bound asset access. The diagnosis query delivers its result once.

The status reads the historical origin from the original parent and its identical tree, also when main moved on. It checks the current input form, exact ref, trigger (ref and commit) and worker (main workflow). The worker title finds candidates; the worker proves the mapping to the concrete trigger and its attempt under `PW-Invocation:` in the job log and in the check run annotation. The closed message contains only repository ID, request ref and commit, trigger and worker run/attempt and the actual execution SHA, and is printed before the execution check. An old run without this binding stays visible as an unconfirmed candidate. A rerun makes old attempts unusable as current proof of success.

Ref, run, publication, publisher remnant and original delivery are separate findings. With a matching immediate successor, first read the proven successor or the current artifact with the original reader. With proven predecessor remnants or an open own claim, the original owner continues the bound transaction from their private work root. With unknown access, a differing generation or incomplete Actions data, clarify the actual state before any new operation. The status reads no original archive. A missing match can mean delayed visibility. When main advanced, the checked phases and the current compatibility finding are in the worker status; a proven conflict stops the affected phase.

**Before a confirmed commit or ref response.** Record the sections confirmed at the caller one by one: `preparation`, `ref_check`, `commit_create`, `commit_readback`, `ref_create`, `ref_readback`. On an abort after prepared data was output, only the actually confirmed phase is saved. The Git object and ref checks from the flow above also apply here.

`python -B -m tools.production_remote request-diagnose --auth gh < request.json`

Use the original validated request and the same mode option. `--commit SHA` is optional and requires an actually confirmed commit SHA. The diagnosis determines the exact ref, reads main and work ref and checks attributable Actions evidence. It compares an existing ref with the expected envelope and the actual commit content. A missing ref leaves unreferenced objects and earlier run results open.

With `--observation FILE`, pass a redacted actual caller observation as UTF-8 JSON. The closed fields are:

| Field | Content |
| --- | --- |
| `class` | `platform_blocked` only for an explicitly reported external block, otherwise `input_schema`, `provider`, `transport` or `unknown` |
| `last_confirmed_phase`, `operation` | Last proven section and affected operation or possible section |
| `message`, `observed_at` | Actual message without secrets and known time |
| `http_status`, `error_code`, `request_id` | Existing error and request identifiers |
| `unpublished_approvals` | Only actually declared, not yet saved approval scope names, e.g. `["motif","parameters"]` |

Unknown values are `null`. Never pass a raw dump, credentials or private journals. The observation comes from the caller, for example from the connector response; the Python CLI has no access to internal platform telemetry. On an explicit external block, stop the affected operation and clarify access normally with the provider. No new write attempt to get around it, no other write channel and no change to the checks. Once access is clarified, reread the actual record, sources, approvals, refs and existing runs and use the bound production path. Technical diagnosis and preparation use no budget. With an unclear outcome, the counters proven in the record read back and the saved phase state apply.

## Approved publication failure handling

[PW-PUBLISH / #1051](https://github.com/venomenon328/picross/issues/1051) owns scope, acceptance and delivery evidence. Failed or superseded requests stay in place.

### A: bound diagnosis

Use the shared [publication diagnostic projection](GIT_PUBLICATION.md#publication-diagnostics). The remote worker attaches it to the actual request commit and domain digest, execution and concrete worker run/attempt through the existing invocation/execution evidence. Envelope ref digest and domain request digest remain distinct.

The read-only `request-status` accepts a diagnosis only from that confirmed job and attempt. Missing, contradictory, foreign or obsolete evidence supplies no current failure cause. Old runs without the structured evidence remain readable with their actual limitations. A publication-phase marker proves only phase entry.

Package A adds this transport and status visibility. It does not change claim/journal handling, automatic retries, checkpoint eligibility, source checks or request removal. It cannot retroactively recover the precise reason of an old generic push refusal.

A failed Git publication in the bound worker or inspection acknowledgment emits `PW-Publication-Failure: ` with a closed `pw-remote-publication-failure/v1` envelope, the last actually emitted execution phase binding, and the shared projection. Status exposes `publication_diagnostic.state=reported` only for the unique current bound failed job/step, with the unique final execution phase observed before the marker and the exact request ref, commit, domain digest, execution and run/attempt. The request operation, mode and phase must permit the reported mutation. In particular, Step 3/4 publish one Work ref, Step 5 and recovery publish a bound Work/Product pair with their respective expected generations, and acknowledgment removes only the original request ref. Missing markers are `not_reported`; contradictory, malformed, obsolete or unbound evidence is `unverified`, without a reason. The diagnostic is evidence about the failed operation, not about the effect of the whole request. Neither it nor a new ref observation relaxes checkpoint or ownership requirements.

### B: proven unpublished continuation

Recovery can save an original `step3.input.choice` or `step3.input.parameters` after a positively established stop before domain execution and before external mutation. The normal domain validator receives the unchanged request, including the candidate, corridor, protection bindings and original actor, time and statement. Candidate budgets and the existing raster inventory stay bound.

| Evidence | Path |
| --- | --- |
| Immediate successor and settled publisher | Read the bound result. For a qualified published step 5 pair, use `recover-step5` when needed. |
| Checked, unexpired timeout checkpoint | Rerun its original bound worker. The checkpoint reader restores the verified bytes and actual consumption. |
| Every original attempt accounted for, with a proven pre-computation stop and matching live sources | Use a separate recovery envelope for choice or parameters. |
| Open owned publisher, job claim or predecessor asset cleanup | Continue from the original private publisher state. |
| Incomplete history, unclear effects, changed sources, or lost result bytes | Stop and establish the missing evidence. |

`prepare-recovery --auth gh --ref ORIGINAL_REF --commit ORIGINAL_SHA` returns the Git Data inputs for this envelope. `submit-recovery` takes the same arguments and uses the existing expected-new request-ref path. The canonical envelope adds one field `recovery` to the ordinary execute envelope. The whole canonical body has the existing 60,000-byte limit. The `recovery` object has exactly `format` (`pw-step3-recovery/v1`), `ref` (the canonical execute ref of the original request), `commit` (the original full SHA) and `main` (the full current Main SHA). The technical commit has the new Main parent and its unchanged tree. The embedded domain request is byte-canonical to the original request including its historical `main` and `tools`. The usual envelope digest names the new ref. The original domain digest owns the Work successor.

The trusted current worker verifies both canonical commits, their trees and parents and the live original ref. The reviewed PUBLISH-B transition is the single Main edge introducing the recovery implementation and touching only its declared implementation, tests, plan and normative files. The B2 exception below applies only after that transition. All other commits go through the full ordinary compatibility check, including side histories and reverted changes. The worker's actual executable revision is fixed throughout the attempt. The `pw-remote-execution/v2` phase proof carries the original proof fields and the closed `recovery` object. Original attempts retain their v1 proof and actual tools revision.

Terminal preparation evidence is a single `PW-Preparation-Stopped:` notice in the failed worker execution step. It carries exactly `format=pw-remote-preparation-stop/v2`, `job=worker`, `state=before-computation`, `reason=main-admission-ended`, `stage`, `binding` (the execution proof at the stopped compatible basis), and `envelope_digest` (the last component of the executing request ref). The JSON limit is 4,096 bytes. Stage `preflight` follows a verified request and means execution preflight ended before workspace access. Stage `workspace` follows a verified request and completed preflight and requires a newly created private workspace. Both notices follow the unwind of that preparation scope. The previous v1 marker binds only a workspace stop of an original request. Domain execution, checkpoint restoration and publication have separate phase evidence. The failed step and its terminal process result must agree with the preparation notice.

The legacy class is restricted to the analyzed tool/workflow commit `8eb6c7dd24418dbf14a585583c82ad647a3ebf6a`. It checks the original attempt and job metadata, the GitHub-hosted Ubuntu runner and setup, invocation and compatible preparation phase proofs, the exact executable step and its observed terminal output. Under that immutable workflow the fresh runner cannot have a private earlier workspace. The known ref-check failure arises in preparation before the domain call or publisher. A later bound attempt can also be classified at that revision's predecessor gate when the preceding stopped attempt was positively established. Other tool revisions and incomplete or expired originals need separate evidence.

The reader enumerates live request refs and the paginated push and worker indexes in the job namespace. This includes earlier technical requests whose refs have been removed. Canonical request commits identify technical successors of the same original. The reader binds each relevant push, worker, attempt and job. Running, inconsistent or unresolved predecessors block fresh admission and read-only status. A retained draft is tied to its technical ref, commit, worker and attempt. The executing worker's exact active invocation uses its own same-run prior-attempt checkpoint gate. A bound v2 checkpoint and its publication diagnosis use the technical envelope and the checked recovery transition. It refreshes exact record bytes, Work, Product and PR slot, release/tag and asset generation and claim before the declaration and before the existing publisher handoff. The publisher binds the checked release and Product slot again under its normal guards. Two concurrent technical requests keep the same expected Work parent and domain identity. A worker can read an already confirmed immediate successor or stop on a changed generation. Only a technical request's own bound success can acknowledge that technical ref. The historical ref stays in place. The read-only status projects `continuable`, `checkpoint-required`, `published`, `original-owner-required` or `unresolved` from the checked state.

### B2: editorial motif changes

A content edit to `docs/production/MOTIF_IDEAS.md` counts as `planning` when both sides are regular `100644` blobs. The local image inbox applies the same exception to its rule check. Adding, revising or removing an idea, including the current motif, preserves the order, approvals, work and budget. Check every other path independently, including bound sources and production rules.

For an original request crossing PUBLISH-B (`56285441895c8a9476f314c44eeff012c203dd74`), status and worker may also accept one single-parent update before or at the recovery envelope's Main. It must carry issue [#1051](https://github.com/venomenon328/picross/issues/1051#issuecomment-7706968249), package `PW-PUBLISH-B2` and exactly the paths in `B2_PATHS` in [the recovery reader](../../tools/production_remote_resume.py). The three tools must match B before the update and the bound Main and execution after it. All attempt, declaration and source checks still apply.

## Continuing a published step 5 delivery on current main

For a qualified, published `registered` job, the operation `recover-step5` applies. The actor reads both refs, the SHA-256 of the exact record bytes and the PR slot. The commit of the original step 5 request is the `head_sha` of the push trigger. An older red worker conclusion after the double push is allowed. Finish an open publisher from its original private journal first.

```json
{
  "format": "pw-step5-recovery-v1",
  "operation": "recover-step5",
  "repository": "venomenon328/picross",
  "job": "pz-beispiel",
  "expected": "<current work head>",
  "record_sha256": "<SHA-256 of its record bytes>",
  "main": "<freshly read integration base>",
  "tools": "<cleanly checked-out current main SHA>",
  "issue": null,
  "input": {
    "origin_request": "<original step 5 request commit>",
    "product": "<previous product head>",
    "pr": null
  }
}
```

- `issue` matches the original order. With an occupied slot, `input.pr` holds the actual number. Before publication, the writer binds the open PR by its branches, repository IDs, the expected product head and the ownership marker. Until the PR head synchronizes, GitHub may report its earlier base SHA; the separately read main ref and the new product parent decide the new integration. For CI, the reader still checks the current PR base and the test merge.
- Locally, pass the request on stdin to `python -B -m tools.production_remote execute --auth gh --root PRIVATE`. In Actions, submit the same request through the existing request ref or `submit`. The tools come from the currently bound main.
- The resume's product commit carries the original PR ownership marker and, in format `pair-v2`, the full recovery request with its digest. Its work commit is unique for this product commit. Writer and reader compute the new tree from the bound predecessor tree and the approved record bytes; only the completion SHA changes. Parent, message, fixed Git identity and UTC commit time of the product decide the work SHA. In continuation original v3, the reader gets the entries of the directories on the record path and need not load other content for that.
- For an older recovery pair without `pair-v2`, the original of the worker at that time binds the actually published SHAs. The writer checks that request commit, the decision and budget data and the same closed tree change. If this older format lacks the independent pair evidence, the state is kept for clarification. The first recovery of an original step 5 publication still uses its request and parents. New pairs stay checkable after the worker logs expire and after a lost push response.
- On `pr-ready`, occupy the free slot as a draft through the existing actor; on a lost response, reread the slot first. On `pr-bound`, keep the same number. The read-only `continue` request with `kind=ci` confirms the current PR head, main, test merge and attempt. If the base changes again, run the same steps with current refs and the same `origin_request`. `integrated` holds the integration state read back and, for a confirmed PR merge, its SHA. Retirement requires the bound merge and its existing authority.

## Local step 5 execution

The workshop uses finalizer, registration and pair publication in its own PW-LOCAL store. The unchanged main tree and its only parent bind the local origin order in the Git commit titled `PW local final v1`. Its body holds canonical JSON with `request` and `execution` (scope, actor, timestamp_utc). Recovery checks this form in addition to the existing remote invocation. The local controller binds the actual refs, completion, PR and CI at every transition. After confirmed integration, only retirement can still be open.

For v5 keep [PW-B](PW_B_CONTRACT.md) info unchanged in steps 3 and 4. In step 5 retain the actual editorial consent sentence at the end of the final statement. The request binds the entire current record. After any edit discard stale decisions and prepare a fresh order. Resume confirmed publication with the original context and info digest. Do not overwrite later editorial work.
