# Project profile: picross

Repository `venomenon328/picross`, target branch `main` (a commissioned work branch takes precedence). This file holds the project's stable facts, source routing, checks and operations. Procedure and authority: [WORKFLOW](dev-rules/WORKFLOW.md). Order, acceptance and delivery status: the current issue or PR; this profile is no delivery log.

## Product bindings

| Area | Current contract |
| --- | --- |
| Game | [game/](../game/README.md): Godot (standard build), typed GDScript; exact engine: [TOOLCHAIN](ci/TOOLCHAIN.md) |
| Native platform | Windows x64. Mouse is the mandatory input path; Escape cancels a gesture. |
| Web | [WEB_HOSTING](operations/WEB_HOSTING.md): same game rules, its own browser persistence and hosting limits |
| Presentation | [BOOK_INTEGRATION](game/BOOK_INTEGRATION.md) plus the routed UI and input contracts |
| Product requirements, regular sizes | [PRODUCT_DEFINITION](project/PRODUCT_DEFINITION.md). The development binding is not a final publication policy. |
| Campaign, hints, stars, progress | [CAMPAIGN](game/CAMPAIGN.md) is the decided target. Implementation and rollout are evidenced per package. |
| Planning website | [PLAN-WEB](tools/PLAN_WEB.md) (report, rendering, public static delivery); [writes](tools/PLAN_WEB_WRITES.md) (bookmarks and raw ideas on a separate data branch); [comments](tools/PLAN_WEB_COMMENTS.md). Status: [#974](https://github.com/venomenon328/picross/issues/974). |
| Runtime content | Only current registered data. Content authority and runtime projection: [RI-ONE](production/PUZZLE_INTEGRATION_SINGLE_PATH.md). |
| App and save identity | `picross · P1`, space `precampaign-v1`, save v3 and journal v5 for guest and account. Schema 1 under `user://p1/saves/` is the legacy path. Validation and resume: [P1](game/PROTOTYPE_P1.md). |
| Accounts and save sync (optional) | [SYNC](game/SAVE_SYNC.md) and [server operations](../server/save_sync/README.md). Progress follows SYNC-P04; history, color and view stay local. The B2 client uses a fixed operator config. Guest storage stays separate. Status: [#821](https://github.com/venomenon328/picross/issues/821). |
| Production work | One current job under `content/authoring/` plus its payload. Completion: [Authoring step 5 §9](production/authoring/PUZZLE_AUTHORING_STEP_5.md#9-produktionsabschluss-und-bereinigung). |
| New creative production | Phase image rules and the current version/revision: [Authoring](production/authoring/PUZZLE_AUTHORING.md). Technical form: [PW-B](tools/PW_B_CONTRACT.md). |
| Image and raster integration, maintenance | [RI-ONE](production/PUZZLE_INTEGRATION_SINGLE_PATH.md), [ZA-1](production/ZA1_ADAPTER.md), [puzzle editor](tools/PUZZLE_EDITOR.md) |
| Background profiles | Only [PUZZLE_BACKGROUNDS](production/PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles); no automatic conversion of active images |
| Difficulty | Fixed [orientation v3](difficulty/DIFFICULTY_PREVIEW.md) is the sole productive method; compact forms are in [SD2 integration](difficulty/SD2_INTEGRATION.md). The default file records the activation. |

- Active resources, usage rights, real user data and compact approval or integration bindings are product data.
- Test fixtures are separate. Never test on real saves, and do not grow the catalog into a test corpus.
- Historical production originals keep their identity. Old WIP is not a blanket compatibility target and is never migrated automatically.

## Source routing for development

Always: `AGENTS.md`, [WORKFLOW](dev-rules/WORKFLOW.md), this profile, and the full current issue or package. When implementing or reviewing, add [CI](ci/CI_WORKFLOW_V2.md). For a review, also read the diff, the named head/base and the actual original evidence.

Then read only what the change touches. Read a listed document in full unless a section is given.

| Change touches | Also read |
| --- | --- |
| Product, rules, content, progression, UX/UI, input, platform, architecture | [PRODUCT_DEFINITION](project/PRODUCT_DEFINITION.md) |
| Campaign, chapters, unlocks, hints, stars, best results | [CAMPAIGN](game/CAMPAIGN.md); with storage or sync also the save and account rows below |
| Theme, album, motif reveal, UX/UI, input/scoring | [DESIGN_CONCEPT](project/DESIGN_CONCEPT.md) |
| Game technology, P1 contracts, save/recovery | [P1](game/PROTOTYPE_P1.md), decisions in [#5](https://github.com/venomenon328/picross/issues/5), [TOOLCHAIN](ci/TOOLCHAIN.md), [game guide](../game/README.md) |
| Accounts, snapshot service, sync, account profiles | [SYNC](game/SAVE_SYNC.md), [P1](game/PROTOTYPE_P1.md), [WEB_HOSTING](operations/WEB_HOSTING.md), package in [#821](https://github.com/venomenon328/picross/issues/821); client revision reset: [PE §9.3](tools/PUZZLE_EDITOR.md#93-sicherer-automatischer-save-neustart) |
| Book presentation, page and info switching, player help | [BOOK_INTEGRATION](game/BOOK_INTEGRATION.md) |
| Native window sizes, display modes, display preferences | [DISPLAY_SETTINGS](game/DISPLAY_SETTINGS.md), [P1](game/PROTOTYPE_P1.md); web boundary: [WEB_HOSTING](operations/WEB_HOSTING.md) |
| Cell gestures, cursor counter, grid/window limits | [CELL_DRAG](game/CELL_DRAG.md), [CLUE_TYPOGRAPHY](game/CLUE_TYPOGRAPHY.md) |
| Clue navigation, overlay, cursor lines, clue states | [CLUE_INTERACTION](game/CLUE_INTERACTION.md), [CLUE_TYPOGRAPHY](game/CLUE_TYPOGRAPHY.md), [CLUE_STATUS](game/CLUE_STATUS.md), as touched |
| Drawing language, preview, cell animation | [UI_DRAWING_STYLE](game/UI_DRAWING_STYLE.md) and affected ZS contracts |
| UI font, small frames, dropdowns, pictograms | [HAND_DRAWN_UI](game/HAND_DRAWN_UI.md), [UI_DRAWING_STYLE](game/UI_DRAWING_STYLE.md), [Z2 resources](game/Z2_SELECTION.md) |
| Large image-based page titles, info navigation | [VIEW_TITLE_ART](game/VIEW_TITLE_ART.md), [BOOK_INTEGRATION](game/BOOK_INTEGRATION.md), [HAND_DRAWN_UI](game/HAND_DRAWN_UI.md) |
| Sprite creation, cell rendering, cache/invalidation | [CELL_RENDERING](game/CELL_RENDERING.md) |
| Sidebar, zoom normalization | [SIDEBAR](game/SIDEBAR.md) and current P1/save contracts |
| Catalog, metadata, sorting | [CATALOG_PRESENTATION](game/CATALOG_PRESENTATION.md), [CATALOG_SORTING](game/CATALOG_SORTING.md), [CATEGORIES](game/CATEGORIES.md) |
| Puzzle editor, name/category maintenance | [PUZZLE_EDITOR](tools/PUZZLE_EDITOR.md), [CATEGORIES](game/CATEGORIES.md), package in [#576](https://github.com/venomenon328/picross/issues/576) |
| Completion images, image revisions, catalog preview | [REVEAL_TRANSPARENCY](production/REVEAL_TRANSPARENCY.md), [image norms](production/images/README.md) and the sources routed there |
| Per-puzzle background drawings | [PUZZLE_BACKGROUNDS](production/PUZZLE_BACKGROUNDS.md), [Authoring](production/authoring/PUZZLE_AUTHORING.md), [PUZZLE_QUALITY](production/PUZZLE_QUALITY.md), [image norms](production/images/README.md); keep the specified target and the actual support apart |
| Production rulebook, editorial quality contracts | [Authoring](production/authoring/PUZZLE_AUTHORING.md), [PUZZLE_QUALITY](production/PUZZLE_QUALITY.md), [image norms](production/images/README.md) |
| Production assistant (PW), local git/image access, launcher, 5-step flow | [PRODUCTION_WORKSPACE](tools/PRODUCTION_WORKSPACE.md); authoring data or projection: [PW-B](tools/PW_B_CONTRACT.md); shared git base, worktrees, sparse checkout: [PW-LOCAL](tools/PRODUCTION_GIT_WORKSPACE.md); bound file intake: [PW-IMPORT](tools/PW_IMPORT.md); remote steps: [PW_REMOTE](tools/PW_REMOTE.md) |
| Production isolation, asset origin, separate app distribution | [PW-ISOLATION](tools/PRODUCTION_ISOLATION.md) (approved target) and the affected production/update contracts |
| Production tools, import, repair, assets, proofs | [PUZZLE_PRODUCTION](production/PUZZLE_PRODUCTION.md), [tool guide](../tools/puzzle_production/README.md) (sections for the commands used), affected versioned manifests |
| Batch processing, checkpoints, resuming prepared jobs | [PRODUCTION_BATCH](tools/PRODUCTION_BATCH.md) |
| Integration code, registration budgets, publication guards/recovery | [PUZZLE_INTEGRATION](production/PUZZLE_INTEGRATION.md), [ZA1_ADAPTER](production/ZA1_ADAPTER.md) |
| Difficulty analysis, calibration, rating | [Common SD rules](difficulty/PUZZLE_DIFFICULTY.md), fixed [orientation v3](difficulty/DIFFICULTY_PREVIEW.md), [productive integration](difficulty/SD2_INTEGRATION.md), [stored data/adoption](difficulty/SD_CATALOG.md); shared [E0–E3 deductions](difficulty/SD2_ANALYZER.md) and [PAIRED_LINES](production/PAIRED_LINES.md) as touched. Retired 0.3/0.4 calculators survive only in Git history, not as a second calculation target. |
| CI, test programs, artifacts, new tests | The affected [native](ci/CI_C_NATIVE_GROUPS.md), [selection](ci/CI_A_SELECTION.md) or [browser](ci/CI_B_BROWSER_GROUPS.md) group contract |
| Git publication (ChatGPT connector or local publishers) | [GIT_PUBLICATION](tools/GIT_PUBLICATION.md); changes to the ChatGPT entry: [project settings](project/CHATGPT_PROJECT_INSTRUCTIONS.md), [production project settings](project/CHATGPT_PRODUCTION_PROJECT_INSTRUCTIONS.md) |
| Web build, browser persistence, hosting | [WEB_HOSTING](operations/WEB_HOSTING.md) |
| Installers and update protocol (PW, PE, game) | [PRODUCTION_UPDATES](tools/PRODUCTION_UPDATES.md), [PE app](tools/PUZZLE_EDITOR.md#14-pe-app-a--feste-windows-produkt--und-releasebindung), [WINDOWS_BUILD](../tools/production_workspace/WINDOWS_BUILD.md), [WINDOWS_GAME_APP](operations/WINDOWS_GAME_APP.md) |
| Product milestones, retrospective versions and release notes | [Product versions](releases/README.md) |
| Editing docs, doc structure | [docs index](README.md) |
| Cleaning up inventory, historical CI rework | [history](history/README.md) and only the affected originals |
| Sheet orders (handoff JSON) | [HANDOFF](dev-rules/HANDOFF.md) |
| A still-pending execution or model decision | [MODEL_SELECTION](dev-rules/MODEL_SELECTION.md) |

## Checks and environments

- The checks `docs` and `ci-required`, build-free change classes, modules and artifact handling are defined only in [CI](ci/CI_WORKFLOW_V2.md). The PR adds its own [branch plan](ci/CI_WORKFLOW_V2.md#package-plan) with the concrete selection.
- Local core (Python 3.11+, stdlib only):
  ```sh
  python -m unittest discover -s tools -p 'test_ci_modular.py' -v
  python tools/check_docs.py
  ```
- Python static checks: `python -m ruff check` (rules in `ruff.toml`, version in `tools/requirements-lint.txt`); the `docs` CI job enforces it. Unused imports (F401) stay allowed because modules re-export names. Frozen rating-method files are excluded; never edit them for lint, since their bytes are hashed.
- `check_docs` checks UTF-8/LF, the final newline, trailing whitespace, required files, the rules version, local inline links and Markdown anchors. It does not check external URLs, reference links or game behavior.
- Image commands use the isolated Pillow environment from the tool guide.
- Native checks follow the [group harness](ci/CI_C_NATIVE_GROUPS.md). Actual Windows starts and personal acceptances are evidenced separately.
- No global engine install, and never use real save profiles for tests.

## Merge and operations

- Standard is a squash merge with fitting explicit or conditional user approval per WORKFLOW. The current review/check binding and agreed pre-merge acceptances remain preconditions; a sheet default is no approval.
- A merge starts Package CI on `main`; it does not deploy the game.
- Separately approved app release workflows may publish after a successful `main` CI when the payload changed; protocol, flags and release authority are in [PRODUCTION_UPDATES](tools/PRODUCTION_UPDATES.md). Check the actual operational status in the issue or release. These docs activate no channels or secrets.
- Extra game releases, tags and manual hosting need their own order.
- **PW rule pinning:** open PW production orders are bound to `main`. A merge that changes `AGENTS.md`, `docs/production/**`, `docs/tools/PW_B_CONTRACT.md` or `docs/tools/PW_IMPORT.md` makes those orders refuse publication until they are re-bound (`inbox_writer.py`). A regular content edit to the existing `docs/production/MOTIF_IDEAS.md` is planning and does not invalidate orders. Check every other changed path as usual. Coordinate rule changes with the owner.
- The owner applies the ChatGPT [project settings](project/CHATGPT_PROJECT_INSTRUCTIONS.md) and [production project settings](project/CHATGPT_PRODUCTION_PROJECT_INSTRUCTIONS.md) manually. A git merge changes neither external project settings nor the central `venomenon328/dev-rules` repository.
