# Refactoring program: inventory and progress

Doc ID: `refactor`
Status: `active` while [#1018](https://github.com/venomenon328/picross/issues/1018) and its follow-up phase issues are open.
Scope: working data for the refactoring program. The program decisions RF-D1 to RF-D5 are in #1018. Not a norm for anything else, and it does not replace any current source.

## Regenerate

```sh
python tools/refactor_inventory.py                     # rewrites the three TSV files here
python tools/refactor_inventory.py --json <untracked>  # full edge data: who references what
```

The TSV files show the tree at the commit they were generated from. Regenerate them before you use them. The script reads only tracked files, uses only the stdlib and runs in about 5 s. It is removed when the program ends.

## Files

| File | Rows | Columns |
| --- | --- | --- |
| `code-inventory.tsv` | every tracked code file (py, gd, js/mjs/cjs, cs, sh, ps1, cmd, tscn, tres, gdshader, html, css, sql) outside `docs/` | `class`, `pkg_named` (named after a package ID), `lines`, inbound reference counts by source kind |
| `doc-inventory.tsv` | every tracked `.md` | `chars`, `tokens_est` (chars/3.5, German text), inbound doc links, readers in code/tests/CI, broken links |
| `route-costs.tsv` | development entry, each row of the [profile routing table](../PROJECT_PROFILE.md#source-routing-for-development), production entry and each phase in [Authoring §1.1](../production/authoring/PUZZLE_AUTHORING.md#11-pflichtquellen-nach-phase) | estimated mandatory-reading tokens. Issue bodies, Tool-README sections and operation references are not counted. |

### Code classes

Each file gets the first class that applies:

| Class | Meaning |
| --- | --- |
| `one-off` | Named by function: `*_delivery`, `*_evidence`, `*_probe`, `*_verify`, `*_capture`, `*_measurements`, or under `study/`, `full_view_study/`, `evidence/`. Candidate for Phase 2. Some of these files are still referenced by CI. |
| `test` | `test_*`, `*_test`, fixtures, `tests/`, `game/tests/`, `tools/web_tests/` |
| `entry` | Referenced from a workflow or a config/data file (json, cfg, godot, Dockerfile …) |
| `product` / `shared-lib` | Reachable from an `entry` over code references, test files excluded. `game/` and `server/` count as product. |
| `test-only` | Non-test code that only tests reach |
| `doc-cli` | Has a `__main__` and only docs refer to it |
| `unreferenced` | `.py`/`.gd` with no inbound reference at all |
| `unknown` | Anything else, such as static UI assets served by directory |

Edges come from Python AST imports, `-m` module names, dotted `tools.*`/`server.*` names, path tokens (`res://` resolves to `game/`; a bare basename counts only if it is unique), relative JS specifiers and GDScript `class_name` usage. Dynamic path construction is not detected. So `unreferenced` and `test-only` are review leads, not proof.

## Phase 0 findings (main `a8e6f56`)

Code:

| Class | Files | Lines |
| --- | ---: | ---: |
| test | 203 | 49,514 |
| shared-lib | 194 | 47,209 |
| product | 104 | 18,187 |
| entry | 89 | 16,173 |
| one-off | 57 | 10,921 |
| test-only / doc-cli / unknown / unreferenced | 11 | 1,129 |

Docs: 115 Markdown files, about 597k tokens in total. The biggest are legacy authoring 0.7.0 (45k), `tools/puzzle_production/README.md` (36k), `PUZZLE_BACKGROUNDS` (29k), `MOTIF_IDEAS` (18k), `PUZZLE_QUALITY` (17k), `PRODUCTION_WORKSPACE` (17k), `PW_REMOTE` (17k) and `CI_C_NATIVE_GROUPS` (16k).

Mandatory reading per route, routed docs only:

| Route | Tokens |
| --- | ---: |
| Development entry (AGENTS, WORKFLOW, PROFILE, CI v2) | 17k |
| Development routes | 18k–70k; the highest are backgrounds 70k, production tools 62k, sync 60k, PW 57k, difficulty 56k |
| Production entry (AGENTS, Authoring, image README) | 8k |
| Production phases 1–5 | 10k–16k, plus operation references such as the Tool README (36k) |

Broken anchors that `check_docs` does not detect:
- `PRODUCTION_WORKSPACE.md` → `PW_B_CONTRACT.md#pw-perf-c--…`
- `tools/production_workspace/README.md` → `PRODUCTION_WORKSPACE.md#pw2-c-active-productions-and-completion`
- `tools/puzzle_production/README.md` → `PUZZLE_EDITOR.md#71-…` and 4× `#pw-b-neue-produktion-080`

### RF0-C legacy candidates

These are for RF-D4. The decision for each item happens in Phase 2, after the owner approves it.

| Candidate | Current readers (outside Markdown) | Risk note |
| --- | --- | --- |
| `docs/legacy/` incl. authoring 0.7.0 (45k tokens) | `batch_runner.py`, `zs1_delivery.py`, authoring builder/workflow tests, `batch_fixtures.py` | Batch runner still reads it, so the legacy batch path must be decided first |
| `docs/evidence/kk/` | `ci_growth.py`, `ci_scope.py`, `kk_windows_probe.py` (+ tests) | Only diagnostic paths |
| `docs/history/` | `test_ci_lifecycle.py` | Pointer doc only |
| `examples/vs2`, `examples/rp3` | `vs2_delivery.py`, `vs2_windows_probe.py`; `test_repair.py` | rp3 is a test fixture, so move it rather than drop it |
| `game/study/`, `game/full_view_study/` | `zs1_delivery.py`; `export_presets.cfg` (exclusion), study cases | Not part of the product scene graph |
| Save schema 1 `user://p1/saves/` | `save_store.gd`, `ui/main.gd`, `web_tests/probe.gd` | Kept (owner decision, #1044 4C). The product no longer reads or writes `user://p1/saves` (`book/content.gd` uses guest/account spaces). Schema 1 remains the base snapshot format of `account_save_store.gd`, the revision check in `save_revision.gd`, the game tests and the study tool. |
| Chromium workflows (`ci-chromium`, `web-chromium`, `browser-chromium`) | `check_docs.py` REQUIRED, `ci_lifecycle.json`, several CI tests | `ci-chromium.yml` is a required file in `check_docs` |
| 57 `one-off` files | see TSV | Several are still wired into native groups or workflows (e.g. `vs2_delivery.py`, `zs2_evidence.py`, `native_delivery.py`) |
| `game/model/space_sync.gd` | none found | Verify there is no dynamic load before removing it |

### RF0-D performance baseline

Method: `tools/refactor_bench.py` (driver) plus `game/tests/refactor_bench.gd` (in-engine timing). Every run gets fresh `APPDATA`/`LOCALAPPDATA`/`XDG_*`/`TEMP` and a separate save root, so real saves and the real PW state are never touched. The game always runs on a temporary copy of the working-tree `game/`, never inside the checkout, because Godot's import rewrites `.import` files and adds `.uid` files. The result is the median of 5 runs, with min/max kept.

```sh
python tools/refactor_bench.py game --godot <Godot_v4.7.2 console exe> [--headless] --out game.json
<venv with tools/puzzle_production/requirements-image.txt> python tools/refactor_bench.py pw --out pw.json
```

Game metrics:

| Metric | What it measures |
| --- | --- |
| `engine_to_script_ms` | Engine start until the bench script runs |
| `catalog_definitions_ms` | Loading all registered definitions |
| `scene_ready_ms` / `first_frame_ms` | Book scene instantiated and ready / first drawn frame |
| `open_largest_ms` | Selecting and drawing the largest puzzle |
| `return_album_ms` | Back to the catalog |
| `album_idle`, `board_idle`, `board_hover` | Per-frame time (p50/p95/max), vsync off; hover moves the mouse over cells |
| `memory_static_mib`, `video_mem_mib`, `objects`, `nodes` | Footprint after the cycle |

PW metrics:

| Metric | What it measures |
| --- | --- |
| `ready_ms` | Headless PW process until authenticated ready |
| `jobs_sync_ms` | First (cold) sync against a local remote that holds the real HEAD tree plus one synthetic 0.8 job; the remote serves `blob:none` like GitHub |
| `sync_ok` | 1 if that sync succeeded |
| `jobs_cached_ms`, `job_detail_ms`, `job_assets_ms` | Listing, detail and image reads after a successful sync |
| `stop_ms` | Shutdown |

Python import cost is reported next to the PW metrics.

**Local Windows baseline**: product state = main `a8e6f56`; Godot 4.7.2 windowed; Intel Arc Pro B390, 16 threads, Windows 11; files in `baseline/`.

| Game | Median |
| --- | ---: |
| Engine start → script | 1.8 s |
| Definitions (98) | 76 ms |
| Scene ready / first frame | 2.2 s / 4.7 s |
| Open largest (44×48) | 681 ms |
| Back to catalog | 212 ms |
| Frame p50/p95: catalog idle | 2.3 / 3.7 ms |
| Frame p50/p95: board idle | 3.2 / 4.6 ms |
| Frame p50/p95: board hover | 3.8 / 5.4 ms |
| Static memory / video memory | 503 MiB / 191 MiB |

| PW | Median |
| --- | ---: |
| Ready | 1.0 s |
| Cold sync, real catalog + 1 job | 2.9 s (5 of 5 ok) |
| Cached listing / job detail / 3 images | 13 ms / 838 ms / 164 ms |
| Stop | 132 ms |
| Python import: PW server / authoring workflow / bare interpreter | 185 / 121 / 34 ms |

PW values are from the corrected benchmark (#1029): until then every run used a local clone as the PW remote without `uploadpack.allowFilter`. The PW's `blob:none` fetches therefore transferred the full ~300 MB tree, which caused the 25–30 s syncs and timeouts reported first. GitHub serves partial fetches, so this was a benchmark artifact. An in-process trace of a cold refresh shows 55 git calls and 2.9 s.

**CI baseline** (headless Linux, 4 vCPU, run [47377799598](https://github.com/venomenon328/picross/actions/runs/47377799598), `baseline/ci-linux-headless.json`): engine→script 0.9 s, first frame 3.8 s, open largest 205 ms, per-frame process time p50 ≈ 0.25 ms (**hover p95 ≈ 200 ms**), definitions 56 ms. Its PW numbers (sync 2.8 s) predate the benchmark fix. Rerun the workflow after merging the fix.

## Phase 1 progress (#1020)

| Route (chars/3.5, same method as Phase 0) | Phase 0 | After 1B |
| --- | ---: | ---: |
| Development entry: AGENTS, WORKFLOW, PROFILE (+ CI v2 in Phase 0) | 17.1k | 7.7k |
| Implementing/reviewing: entry + CI | 17.1k | 12.2k |

`check_docs` enforces the entry budgets at 4 chars/token for English (`ROUTE_BUDGETS`). Production routes are unchanged until Phase 5.

### Findings for later phases (not changed here)

- **PW reads**: each file read costs 2–4 git processes, and each missing blob gets its own `fetch --refetch` after a full cache `rglob`. A cold refresh with one job therefore runs 55 git calls (2.9 s on Windows). This is a moderate gain, not a defect; the earlier timeout finding was a benchmark artifact (see above).
- **Windows 8.3 TEMP**: the authoring builder's path check (`catalog_io.safe`) rejects short TEMP paths such as `TOBIAS~1`. Users with a non-ASCII account name get those paths. Phase 3 candidate.
- **Game startup**: about 2.5 s pass between scene ready and the first drawn frame, and static memory is about 500 MiB. Phase 4 candidates for profiling: shader/texture warm-up, atlas sizes.
- **Board hover CPU spikes**: headless, about 5 % of hover frames on the largest puzzle cost about 200 ms of process time. Phase 4: profile it; windowed wall time p95 stays at 5.4 ms, so check how the spikes show up when rendering.
- **Local `tools.ci` results**: 3 tests fail on this Windows machine on unmodified main (Node missing, workflow/storage bridge checks). These failures existed before this program.

### Phase 4A findings (#1044)

Attribution with temporary probes on a project copy (never inside the checkout), then an A/B run of `tools/refactor_bench.py` (local Windows, windowed, 5 runs, median): [main](phase4/4a-local-windows-main.json), [with the fix](phase4/4a-local-windows-help-fit.json).

| Metric | main | help token cache |
| --- | --- | --- |
| scene ready | 2236 ms | 1556 ms |
| first frame | 4665 ms | 3950 ms |
| startup total | 6550 ms | 5824 ms |
| open largest, hover p95, idle, memory | unchanged | unchanged |

- **Hover "process p95 ~200 ms" is a measurement artifact.** Headless, `Performance.TIME_PROCESS` stays at a stale value of about 175 ms. Measured directly, input handling is 0.06 ms p50 / 0.09 ms p95, and wall time per hover step is at most 14 ms. No change needed.
- **Startup:** about half of the book start went to the hidden help panel. The 18 teaching diagrams each searched all token sizes from 128 down with full glyph-ink rasterization, twice per diagram. This is now cached per token set and `Typography.geometry_key`, with identical results.
- **Remaining first-frame cost:**
  - about 1 s is autowrap shaping of the hidden help text (half of it in chapter 2);
  - about 0.7 s is the visible catalog;
  - about 0.2 s is the settings page.

  Removing the help part would mean building help content on first open, which moves the wait to the first help visit. That is an owner decision.

### Phase 4 closure (#1044)

- 4A merged (#1045): help diagram token size cache, about 0.7 s faster to the first frame.
- 4B skipped by owner decision: `ui/main.gd` is the base class that `book/content.gd` overrides heavily, and the native tests access its fields by name. The effort and risk outweigh a code-quality-only gain.
- 4C kept by owner decision: see the save schema 1 row above.
- Help text shaping at startup (about 1 s) stays as is by owner decision, so help is available immediately.

