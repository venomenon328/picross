# Docs: map and writing rules

Scope: where each kind of rule lives, and how AI-facing docs are written. Start at [AGENTS](../AGENTS.md); it routes production and development work. This page replaces no specification.

## Map

| Path | Owns |
| --- | --- |
| [PROJECT_PROFILE.md](PROJECT_PROFILE.md) | Stable project facts and the development source routing |
| [dev-rules/](dev-rules/WORKFLOW.md) | Local rules fork: workflow, authority, workspace, handover, model choice |
| [project/](project/PRODUCT_DEFINITION.md) | Product requirements, design direction, ChatGPT settings, rules origin |
| [game/](game/PROTOTYPE_P1.md) | Game behavior: book/UI, categories, input, display, rendering; [CAMPAIGN](game/CAMPAIGN.md) with [data](game/CAMPAIGN_DATA.md) and [map](game/CAMPAIGN_MAP.md), [SAVE_SYNC](game/SAVE_SYNC.md). Spec and delivered state are distinct. |
| [production/authoring/](production/authoring/PUZZLE_AUTHORING.md) | Production core, five-step jobs and the [v2 route](production/authoring/RASTER_OFFERS.md): flow, choices, handovers |
| [production/images/](production/images/README.md) | Design norm per image type; no second flow description |
| [production/](production/PUZZLE_PRODUCTION.md) | Technical production, quality, image profiles, raster derivation, integration |
| [tools/](tools/PRODUCTION_WORKSPACE.md) | PW, batch, puzzle editor, [PW and PE usability](tools/PW_PE_UX.md), [offline translation model](tools/I18N_MODEL.md), updates, [PW-IMPORT](tools/PW_IMPORT.md), [PLAN-WEB](tools/PLAN_WEB.md) with [chapter overview](tools/PLAN_WEB_CHAPTERS.md), [writes](tools/PLAN_WEB_WRITES.md) and [comments](tools/PLAN_WEB_COMMENTS.md), [git publication](tools/GIT_PUBLICATION.md) |
| [difficulty/](difficulty/PUZZLE_DIFFICULTY.md) | Fixed [orientation v3](difficulty/DIFFICULTY_PREVIEW.md), its [productive integration](difficulty/SD2_INTEGRATION.md), separate [catalog adoption](difficulty/SD_CATALOG.md) |
| [ci/](ci/CI_WORKFLOW_V2.md) | Package plans, modules, toolchain, group contracts |
| [releases/](releases/README.md) | Product version policy, paired German release notes for PG, PW and PE, and [offline version planner](releases/Versionsplaner.html) |
| [operations/](operations/WEB_HOSTING.md) | Web build, persistence, manual deployment, [Windows game installer](operations/WINDOWS_GAME_APP.md) |
| [workflow/](workflow/Entwicklungsworkflow_Cheat-Sheet.html) | Offline development sheet (operator aid) |
| [design/](design/README.md), [font-inputs/](font-inputs/delight_coffee.zip) | Required originals, approvals, usage rights, resource origin |
| [history/](history/README.md) | Pointers to removed sources and still-needed historical approvals; no current route |
| [refactor/](refactor/README.md) | Working data of the refactoring program (#1018) |

## Writing rules

- **One source per rule.** Other docs link to the owning section and describe only their own use or interface. Flow, design, quality, technical form and presentation are separate owners. For example, Authoring step 4 owns the background phase, `images/BACKGROUND.md` its style, and `PUZZLE_BACKGROUNDS.md` profile and derivation.
- **Replace, don't append.** When a rule changes, rewrite it in place. No chains of prepended additions that override earlier paragraphs.
- **Current rules only.** Delivery chronicles, package histories and superseded wording belong in git history and issues. Link a fixed commit or the real issue/PR as evidence; a dated report proves only its own state.
- **Keep statements apart.** Proposal, decided requirement, implementation, successful check and acceptance are distinct. Name current formats and still-supported legacy formats explicitly; a historical spec proves no reader still exists.
- **English** for AI-facing rules (RF-D3, #1018). Game content, puzzle names and UI text stay German. Existing German docs are translated when they are rewritten.
- **Token-lean.**
  - Start with scope and ownership in one or two sentences.
  - Prefer tables for same-kind fields or criteria, numbered lists for sequences and bullets for independent rules.
  - Give exact field sets, types, limits and null rules for structured forms, and mark examples as examples.
  - Never hide contracts in footnotes, screenshots or HTML aids.
- **Stable anchors.** Rule sections use stable IDs or unique headings. When a heading another doc links to changes, update the links or keep a compatibility `<a id="…">`. `check_docs` validates anchors.
- **Moves.** A file move updates links and real file readers together. Bound snapshots, originals, approvals, method data and usage rights keep their bytes and are not relabeled to new paths or revisions.
- **Pinned production docs.** Changes to `AGENTS.md`, `docs/production/**`, `PW_B_CONTRACT.md` or `PW_IMPORT.md` affect open PW orders except for regular edits to the existing `docs/production/MOTIF_IDEAS.md` ([profile](PROJECT_PROFILE.md#merge-and-operations)); `authoring_rulebook.py` and `production_git_workspace.py` bind some paths in code.
- Image production norm words are defined in the [image index](production/images/README.md#img-02-normwörter).
