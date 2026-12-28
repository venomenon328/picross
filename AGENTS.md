# Agent entry for picross

Follow the order. Read named sections, otherwise the whole routed file. Other links are optional. Missing sources block dependent work only. Historical reports grant no authority.

## Puzzle production

For new puzzles, corrections and resume read this section, [shared rules](docs/production/cards/GEMEINSAM.md), one card in `docs/production/cards/` and its image norm. Use the first order and unchanged record marker.

- `pw-raster/v2` uses `V2_1.md` through `V2_4.md` ([routing](docs/production/authoring/RASTER_OFFERS.md)).
- Unmarked and `pw-raster/v1` use `SCHRITT_1.md` through `SCHRITT_5.md`.

Read only triggered reference sections. [Authoring](docs/production/authoring/PUZZLE_AUTHORING.md) governs authority, bindings, quality, backup and completion. Skip the development route and handoff JSON. No model, reasoning or execution recommendations or research.

Tool, rule, game and CI development follow the next section.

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
