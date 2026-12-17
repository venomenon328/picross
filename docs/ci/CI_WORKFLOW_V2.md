# CI: package plans, modules and test lifecycle

Scope: Picross Package CI. Covers the package plan, module selection, build obligation, test lifecycle, artifacts and reviewer delivery. Authority and procedure live in [WORKFLOW](../dev-rules/WORKFLOW.md); module internals live in the routed group contracts ([native](CI_C_NATIVE_GROUPS.md), [selection](CI_A_SELECTION.md), [browser](CI_B_BROWSER_GROUPS.md), [toolchain](TOOLCHAIN.md)). Origin: [#517](https://github.com/venomenon328/picross/issues/517).

## Core

[Package CI](../../.github/workflows/ci-modular.yml) runs for PRs and `main`. Its stable checks are `docs` and `ci-required`.

- `docs` validates the current package plan, small plan/result regressions, document integrity (`tools/check_docs.py`), Python static checks (`ruff check` with `ruff.toml`, pinned in `tools/requirements-lint.txt`) and the metadata check for new generated archive classes. No full `unittest discover`.
- `ci-required` needs a real successful core. The verification jobs build the regular Windows x64 player when required and run exactly the requested modules.
  - Each module runs as its own `verify` matrix part on a separate runner. Each part reads the same original plan and freshly checks its membership plus head, base and test merge; parts never take over each other's results. The Windows build is its own part unless `native.export` already delivers it.
  - Originals of the selected modules are verified independently inside the producing job.
  - Missing, skipped, aborted or failed parts are no success. Without modules and without a build obligation, an explicit `source` part checks the binding.
- Windows download: EXE, console helper, PCK, guide and licenses in one flat ZIP; no technical tree. A Linux export is never a claimed Windows start.
- `main` runs only this core. It inherits no modules from the package just merged. Build exceptions apply on `main` too.

### Build-free changes

The selection binds the full event diff, including deletions and both sides of renames. A diff that only combines the following classes triggers no player build:

- **Docs:** Markdown in the doc areas, HTML sheets and their doc resources, and the package plan.
- **Production data** per [`content_path`](../../tools/ci_paths.py): authoring storage, registered puzzle content, generated runtime data and images, and pure data cleanup. This includes `content/puzzles/pz-<id>.json` and `game/art/backgrounds/pz-<id>.png`/`.txt`, where `<id>` matches `pz-[a-z0-9][a-z0-9-]{0,59}`.
- **Planning data**, file mode `100644` (or `000000` for the absent side):
  - `tools/plan_web/{chapters,candidates,puzzles}.json`
  - `tools/plan_web/idea-resolution-requests/<UUIDv4>.json` (canonical lower case; the data module checks creation and deletion)
- **Server:** regular `server/**` files, alone or with build-free docs and plan files.

Not build-free: capability files, loaders, shaders, `.import` files, code, shared game graphics, tool or CI changes, unknown paths and irregular file modes. If the diff cannot be classified safely, the exception does not apply.

The run plan records `player.required` and its reason. Without a build obligation, no player is created or uploaded and no engine archive is restored. Choosing a tool module or `production.*` alone does not force a player. An explicitly requested `native.*`, `preflight` or `delivery` needs the toolchain and does build; that is an extra technical order, not a per-puzzle duty. A manual Package CI dispatch is an explicit build order.

## Package plan

Use the [selection worksheet](CI_SELECTION_GUIDE.md) before writing or approving a plan. Map each changed guarantee to the smallest available check, combine risks across the diff and explain remaining gaps. Derive the player obligation independently. Prefer fixed fixtures or the affected delta and its dependencies. For each whole-stock pass identify the claim that a smaller input would miss. Keep current mandatory checks until their contracts change.

Each PR adds one `.ci/plans/<key>.json`. Use a fresh branch and [plan_path](../../tools/ci_plan.py) with the head repository and branch. Keep it through rework. See [derivation, limits and maintenance](CI_A_SELECTION.md#branch-plans).

For `pull_request`, selection, each matrix part and the growth check bind three full commit IDs from the original event.

| Commit | Binding |
| --- | --- |
| B | `pull_request.base.sha` |
| H | `pull_request.head.sha`, source of the package decision |
| M | `GITHUB_SHA`, the checked-out test merge. HEAD must equal M and its original parent list must be exactly [B, H] in that order. |

Read original Git objects without replacements. Read the commit headers directly so grafts and shallow history cannot change the parent check. The raw B to M diff determines test and core declarations, module obligations, build exceptions and production eligibility. Growth compares the B and M trees and separately checks outgoing commits from B to H. Reports distinguish `source_head` (H) and `tested_checkout` (M).

The expected path must be absent at B and added as a regular `100644` blob in B → M. H and M must have identical bytes. Hash the whole H blob including line endings. Reject every other plan change except [explicit maintenance](CI_A_SELECTION.md#plan-maintenance). Identical payloads at different paths are allowed. The inert legacy `.ci/package.json` supplies no selection. A regular plan-only change stays build-free. Each matrix part verifies the core selection digest, including `plan_path`, `plan_sha256`, H/B/M, run and attempt. Push and dispatch set `plan_path=null` and ignore archived selections and evidence.

**Older PRs** must take up current main as authorized, move their own decision to the new path, restore `.ci/package.json` to B and get fresh CI and review. Update PE/PW before new publication. Keep historical originals intact.

- A missing plan, an unknown or duplicate module, or a missing test lifecycle decision is an error. Nothing falls back to "run everything".
- The plan binds issue, package, module selection, purpose, deliberately omitted coverage, test and core changes, and optional retention. New packages set `evidence.mode` to `none`.
- Every changed `test_*.py`, `*_test.py` or `game/tests/*` file needs a `test_changes` row: `core`, `change-scoped`, `temporary` or `remove`, with a reason.
- Changes to core paths (`ci_modular.py`, `ci-modular.yml`, `build_main_player.py`, `ci_paths.py`, `ci_plan.py`, `ci_production_plan.py`, `test_ci_modular.py`) need `core_change` text.

### Modules

| Module | Scope |
| --- | --- |
| `sync.server` | Account/snapshot service: real image, isolated Compose/PostgreSQL, HTTP boundary with synthetic accounts (auth and tenant separation, invite/recovery, progress structure, concurrent writers, lost responses and sequence repeats, reset, conflicts, quotas, restart, real backup/restore into a second empty DB). SQLite or internal calls do not replace it. |
| `tools` | Full Python tool diagnosis with optional product-head preview. Rejected together with a group it already contains; allowed with `tools.plan_web.data`. |
| `tools.plan_web.data` | Full bound PLAN-WEB report from the real sources of `tested_checkout` (`kind=preview`, expected commit and kind checked), checked by the existing manifest/output readers, plus static resolution orders and small synthetic regressions. Bad or missing files, invalid data or references, and reader errors fail. A bare exit code, `basis`, mock data or old results do not count. No fixed real motif or puzzle counts. No operational data writes. Python and Git only. |
| `tools.plan_web.generator` | Report generator and rendering (Python, Node, POSIX) |
| `tools.plan_web.writes` | Write service and atomic proposal resolution (synthetic GitHub, SQLite, threads, loopback) |
| `tools.pw.remote` | PW remote and original readers (synthetic API, local git remotes) |
| `tools.pw.workspace` | Workspace, inbox, removal, deliveries, launcher, GitHub HTTP, authoring sheet |
| `tools.pw.publication` | Work and FINAL publication (local git, worktree and lease cases) |
| `tools.editor` | Puzzle editor (synthetic images, loopback) |
| `tools.updates` | Installers, launcher smoke, signed update and release inputs |
| `tools.production` | Top-level production, catalog and JS tool tests |
| `tools.ci` | CI selection, offline harness/readers, storage bridge, git publication regressions |
| `preflight` | Bound toolchain/smoke/export check |
| `native.core`, `.history`, `.catalog`, `.completion`, `.adapters`, `.graphics`, `.export` | Independent groups of the current native harness ([contract](CI_C_NATIVE_GROUPS.md)) |
| `production.solver`, `.images`, `.adapter`, `.catalog` | Existing synthetic domain groups and their integrations |
| `delivery` | Regular web build and isolated local SSH/HTTP reference; no live deployment |

**Plan rules for specific modules and changes**
- **Planning data:** packages with editorial changes to official ideas, chapters, assessments or resolution orders select `tools.plan_web.data`. Pure resolution deliveries also select it; it checks the changed order files (modes, form, main references) in the bound test merge. The inbox receipt and revision are checked only at actual resolution by the separate [resolution workflow](../../.github/workflows/plan-web-resolve.yml), which needs neither a player nor a report build. Data semantics: [PLAN-WEB](../tools/PLAN_WEB.md#daten-und-referenzen).
- **Python tool runner:** [`tools/ci_tools.py`](../../tools/ci_tools.py) maps every discoverable test file to exactly one group and loads only the selected suites. It checks unique test IDs, file membership and loader errors, then compares started cases with logged results. Empty runs or missing results fail. Declared Windows-only exceptions appear in the Linux log with test ID and reason; any other skip or missing dependency fails.
- **Dependencies:** Pillow and cryptography are installed per part. Only `tools.updates` and `tools` need cryptography. The data, generator and write parts need neither.
- **Server:** `sync.server` is change-scoped and is not built into `tools`, browser diagnosis or the `main` core.
- **Chromium:** the old [diagnostic workflow](../../.github/workflows/ci-chromium.yml) runs only on explicit manual dispatch. Its result is `Diagnostic result`, not `ci-required`. No module, `tools` or shared path starts a browser.
- **Manual dispatch:** Package CI runs exactly the modules given, none by default. A selection alone does not prove sufficient coverage; that decision belongs to the spec and the review.
- **Git publication:** `tools.ci` and `tools` hold the offline regressions for [GIT_PUBLICATION](../tools/GIT_PUBLICATION.md). The object check before the first upload belongs to each publisher.


### Production plan

A pure first RI delivery of exactly one regular `pz-<id>` on `content/integrate-<id>` uses the closed plan `production-ci-plan/v1`, created by the [shared generator](../../tools/ci_production_plan.py) (used by Codex locally and by the ChatGPT worker v2):
- It sets `puzzle_id` (no `issue`), `package=Integration-<id>`, a purpose and omitted coverage, and `modules=[]`, `test_changes=[]`, `core_change=null`, `evidence={mode:none,purpose:null,expires:null}`.
- CI reads the plan from H, previous values from B and new values from M, including the merged registry, record, definition and category catalog. The full B to M diff (both rename sides, file modes) must be exactly the regular set of new delivery files for that ID, one new branch plan and the existing runtime projection. The runtime gains only the new ID's row.
- New files: the record, the definition, reveal with notice and both UI profiles; with `selected` also the background PNG and its notice. `none` and `standard` need only the record decision.
- Mixed diffs, more IDs, revisions of existing puzzles and cleanup need a `development-ci-plan/v1`.

## Test lifecycle

- The core is only source/plan integrity, the agreed deliverable product and an honest result gate. Even core checks may be re-cut by benefit, cost and risk.
- Modules are chosen per package and versioned with the change. A plan inherited from a finished package never stays valid silently. Shared changes need a reasoned selection, not automatically every module. Selected modules run fully; unselected ones are reported as not requested.
- Before adding a check, answer: which defect does it find, at which cheapest level, what already covers it, what are its permanent costs, and does it belong in the core, change-scoped, manual or one-off at introduction?
- No test family, historical number, image duty or unique assertion is protected as such. A product guarantee (for example, safe saving) stays binding, but it requires no particular test chain forever. Document deliberate gaps, damage potential and alternatives briefly; a 1:1 replacement oracle of equal cost is not required.
- Temporary checks end at their named completion, review point or date: remove them, replace them more cheaply, offer them on demand, or keep them as a small permanent regression with a concrete reason. New heavy core load is justified in the package and confirmed in review.

## Runtime and artifacts

- **Runtime:** soft target 600 s, measured from before the first checkout through setup and verification to upload. Exceeding it warns and continues. Verification time, module time and bytes are measured separately; queue time and the total come from Actions. There is no maximum runtime or artifact size as a project gate. Hang protection and platform limits are separate technical limits, not performance targets.
- **Results:** keep measured runtime, waiting, parallelism, produced bytes and uploaded bytes apart, and claim only measured effects. Passed, not requested, missing, aborted and failed stay distinguishable. Source, base, test merge and run/attempt bind every statement. The standard `main` follow-up does not repeat a feature check.
- **Default:** technical originals stay in the run's own temp folder, are checked by the readers and then removed. The compact result goes to the Actions log and summary. No permanent collection, no second technical download package.
- **Not test data:** active product resources, usage rights, real user data and compact approvals ([inventory](../history/README.md)).
- **Player package:** product and runtime files only. Reports, profiles, exports and image series never go into the player or user package.
- **Screenshots and videos:** may be temporary review inputs. Keep permanent image references only for a regression in use, at most the last accepted state per reference. No growing gallery and no automatic films. Review reference changes on content; never declare faulty output the new truth.
- **Evidence modes:** `evidence.mode=review` delivers current, bounded originals and logs to a named reviewer; `failure` only on a failed run. Both need a purpose and a date. Retention is at most 7 days and never longer than the chosen deadline; the Windows player keeps 14 days. Expired artifacts are not claimed as available. A later need is requested again. A personal acceptance after expiry needs its candidate secured some other way or rebuilt.

### Review files

For `review`/`failure`, the plan names exactly the run files per matrix part under `evidence.files`, for example `{"tools": ["tools.log"]}`. Names are relative paths inside the part's temp work folder. Missing originals, patterns and indirect paths are errors.

- **`native.graphics`:** HS PNGs are selected by file name. `web-review.zip` exports the bound product head with the regular web toolchain in a temp checkout; the archive holds local serving instructions and the export manifest. No browser is started.
- **`tools.plan_web.data`:** `plan-web-preview.zip` is bound to `source_head` and manifest-checked. For identical commits, one checked ZIP serves both purposes.
- **Manual dispatch:** with `review_attachment` (a full PW-B file reference), the dispatch takes exactly that current job file as a 7-day review artifact after reading and verifying its bytes. It needs neither a player nor a matrix.
- Before upload, the run logs path, size, SHA-256, product head and deadline for each file.

### Delivery to an independent reviewer

- **Plan:** the test plan names which originals each scenario needs, who must open them and until when. The implementer provides exactly those before the review, for example the named original PNGs plus a small map of resolution and UI scale to the product head.
- **Channels:** run-produced originals go out as a time-limited Actions artifact through the plan's exact file selection. A locally produced original is attached directly to the message for the reviewer (for example, dragged into a GitHub PR comment). For a time-boxed review, use a channel with verifiable deletion or expiry; removing a link does not prove the bytes are deleted.
- **PR record:** product head, recipient, scenario, file name, bytes, SHA-256, access and expiry.
- **Reviewer:** downloads in their own system (for example `gh run download RUN -n NAME`), compares length and SHA-256, and opens the file with the intended decoder. A preview or log is not enough. Missing access is reported and keeps the gate open.
- Evidence stays outside git. Technical retention ends after 7 days at the latest.

## Local work root and sheet

- **Work root:** the Codex root stored in the [development sheet](../workflow/Entwicklungsworkflow_Cheat-Sheet.html) goes into the order. Own checkouts, worktrees, downloads and temp data stay below it; an unavailable path is a conflict to report, not permission to use another one.
- **Cleanup:** the sheet orders no extra final cleanup, and old stored cleanup values are ignored. In-run cleanup and separately ordered cleanup follow [WORKSPACE](../dev-rules/WORKSPACE.md). Foreign checkouts and unsaved changes stay.
- **Sheet:** an offline file with projects, browser persistence, theme choice, backup export, checked JSON import and an active conditional-merge option. Settings depend on browser and origin. A JSON import never changes merge approval or the work root.
- **Merge:** a merge starts the `main` core, not a game deployment. Release effects: [profile](../PROJECT_PROFILE.md#merge-and-operations).
