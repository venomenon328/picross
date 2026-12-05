# Origin of the local rules

Scope: origin, versioning and maintenance of the rules package in `docs/dev-rules/`.

- `docs/dev-rules/` is an explicitly commissioned **local fork**, not an unchanged upstream copy. It was set up on 2026-09-22 from `venomenon328/dev-rules` `rules/` at `a662d3c2c1ba004de5bb65fbd16f8091c4abcce4` (0.1.0-rc.2, [#1](https://github.com/venomenon328/picross/issues/1); full earlier record: [fixed commit](https://github.com/venomenon328/picross/blob/f3626f28899a48fa4d783716925f7425a3eb1784/docs/DEV_RULES_ADOPTION.md)).
- Local changes since then: [#517](https://github.com/venomenon328/picross/issues/517), [#521](https://github.com/venomenon328/picross/issues/521), [#525](https://github.com/venomenon328/picross/issues/525), [#529](https://github.com/venomenon328/picross/issues/529), [#824](https://github.com/venomenon328/picross/issues/824), [#987](https://github.com/venomenon328/picross/issues/987), and the English consolidation in [#1020](https://github.com/venomenon328/picross/issues/1020). The fork links project sources directly; it is no longer kept portable.
- Project values and routing: [PROJECT_PROFILE](../PROJECT_PROFILE.md). Picross CI: [CI](../ci/CI_WORKFLOW_V2.md).
- **Versioning.** Changes happen deliberately in the commissioned PR and are recorded in [VERSION](../dev-rules/VERSION) and [CHANGELOG](../dev-rules/CHANGELOG.md). Nothing reloads rules automatically at agent start. A later upstream sync must be reconciled with the local changes, never overwritten blindly.
- **Scope of changes.** Changing `venomenon328/dev-rules` or other projects needs its own order.
- **Which rules apply.** A commissioned branch's rules apply to its work; `main` carries a new version only after the actual merge.
- **External settings.** The sheet is an operator aid and activates no rules or authority. The owner applies the [ChatGPT project settings](CHATGPT_PROJECT_INSTRUCTIONS.md) separately, replacing older general rule texts. Settings outside the repository are neither checked nor changed by it.
