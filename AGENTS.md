# Agent entry for picross

Two routes. Pick the one that matches the actual order. When a route says to read a source, read the named section (or the whole file if no section is given); links elsewhere are pointers, not mandatory reading. A missing required source blocks only the work that depends on it. Dated delivery reports are history, not orders.

## Puzzle production

Applies to new puzzles, image and raster corrections, and resuming a production.

1. Read this section, the [shared rules card](docs/production/cards/GEMEINSAM.md) and the operator card of the phase: [step 1](docs/production/cards/SCHRITT_1.md), [2](docs/production/cards/SCHRITT_2.md), [3](docs/production/cards/SCHRITT_3.md), [4](docs/production/cards/SCHRITT_4.md) or [5](docs/production/cards/SCHRITT_5.md), plus the image norm the card names.
2. Read a long rule document only when the card names its trigger, and then only the named section.

Do not also read the development sections below, WORKFLOW, PROJECT_PROFILE, the full PW contract or technical manuals. Authority, source binding, quality gates, backup and completion stay binding as defined in the [authoring contract](docs/production/authoring/PUZZLE_AUTHORING.md). Give no model, reasoning or self-implementation recommendation and do no research for one. The production completion format replaces the development handoff JSON.

Separately ordered tool, rule, game or CI development is development work and follows the next section.

## Development

1. Read [WORKFLOW](docs/dev-rules/WORKFLOW.md) and the [project profile](docs/PROJECT_PROFILE.md). Then read what the profile's [routing table](docs/PROJECT_PROFILE.md#source-routing-for-development) lists for the change.
2. Read the full current issue or package body and later relevant decisions, if they exist. For review or rework, also read the actual diff, the PR and the named review state.
3. When implementing or reviewing, read [CI](docs/ci/CI_WORKFLOW_V2.md) for the package plan and modules.

Only when the case applies:
- **Sheet order** (it references [HANDOFF](docs/dev-rules/HANDOFF.md)): read HANDOFF in full; its result JSON replaces the compact handover.
- **Execution or model decision for implementation that is still pending:** read [MODEL_SELECTION](docs/dev-rules/MODEL_SELECTION.md). Never recommend in retrospect.
- **Publishing commits:** [GIT_PUBLICATION](docs/tools/GIT_PUBLICATION.md). In ChatGPT, prefer the GitHub connector for sources, issues, PRs and CI. A verified direct connector commit on a new branch needs no local checkout and no `gh` login.
- **Local storage or cleanup:** [WORKSPACE](docs/dev-rules/WORKSPACE.md). Work root, ownership, backup and the actual order decide; full access is no cleanup authority.

Use the commissioned work branch, otherwise current `main`. New ideas need no existing issue. Memory never replaces reading a source. Authority, self-review, independent acceptance and conditional approvals follow only the actual order and WORKFLOW. Setup alone confirms no product or technical decision. Origin of the local rules package: [DEV_RULES_ADOPTION](docs/project/DEV_RULES_ADOPTION.md). Changing central rules or other projects is not part of any order here.
