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
| `route-costs.tsv` | development entry, each row of the [profile routing table](../PROJECT_PROFILE.md#pflichtquellen-nach-entwicklungsauftrag), production entry and each phase in [Authoring §1.1](../production/authoring/PUZZLE_AUTHORING.md#11-pflichtquellen-nach-phase) | estimated mandatory-reading tokens. Issue bodies, Tool-README sections and operation references are not counted. |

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
- `tools/production_workspace/README.md` → `PRODUCTION_WORKSPACE.md#pw2-c--aktive-lieferungen…`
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
| Save schema 1 `user://p1/saves/` | `save_store.gd`, `ui/main.gd`, `web_tests/probe.gd` | Player data. Needs an explicit migration decision. |
| Chromium workflows (`ci-chromium`, `web-chromium`, `browser-chromium`) | `check_docs.py` REQUIRED, `ci_lifecycle.json`, several CI tests | `ci-chromium.yml` is a required file in `check_docs` |
| 57 `one-off` files | see TSV | Several are still wired into native groups or workflows (e.g. `vs2_delivery.py`, `zs2_evidence.py`, `native_delivery.py`) |
| `game/model/space_sync.gd` | none found | Verify there is no dynamic load before removing it |

### RF0-D performance baseline

Open. See #1018 for the measurement method and the environment decision.
