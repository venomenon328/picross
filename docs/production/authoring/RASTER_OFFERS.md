# Four-step authoring

Approved target for [#1479](https://github.com/venomenon328/picross/issues/1479). This owns the new flow and decisions. [Authoring 0.8.0](PUZZLE_AUTHORING.md) remains active until rollout. Keep each existing job on its original route through completion.

## Decisions

1. **Completion image.** The owner chooses the exact reveal and commissions step 2. State which parameters are open. This authorizes the AI to set those values within the brief.
2. **Abstraction and raster offers.** Apply the procedure below. The owner chooses a raster with its displayed parameters and abstraction. Finish its checks before confirming selection.
3. **Context drawings.** Use the confirmed raster. Keep the existing background choices and quality gates.
4. **Completion and integration.** Preserve final acceptance, integration authority, proof, publication and closure requirements.

## Produce the first offer

Bind one common [v2 corridor](PUZZLE_AUTHORING_STEP_2.md#21-konfiguration-nach-bildfreigabe) and protected features to the chosen reveal. Resolve conflicting instructions before production. Changes outside fixed instructions or the authorized corridor need an explicit decision.

| Source | Required results | Inputs and method |
| --- | ---: | --- |
| Direct | 2 | AI draws cell matrices from the reveal, corridor, roles and protected features alone. Exclude template and sweep inputs. |
| Template A | 2 | Sweep a qualified internal abstraction of the reveal. |
| Template B | 2 | Sweep a different abstraction. Vary meaningful shapes, negative space, internal detail or colour grouping. |

1. Keep [template design](../images/MOTIF.md), target/minimum previews and [Q-M01–03](../PUZZLE_QUALITY.md#32-motivvorlage) per used template. AI checks replace the separate template choice. Never fabricate a human approval.
2. Generate and shortlist within cumulative budgets. Allow extra templates and attempts. Keep the two source templates of the shortlist identifiable. Bind each raster to its actual source revision, reveal and corridor. Direct results require no template. Corrections retain their source group.
3. Apply [technical gates](PUZZLE_AUTHORING_STEP_3.md#42-harte-kriterien), current difficulty and [AI screening](../PUZZLE_QUALITY.md#33-tatsächliches-raster) to every offer. Require an independently verified complete proof and current `Geeignet`. Discard duplicates across groups, including renamed or renumbered matrices. Prefer visibly distinct alternatives.
4. Fill missing slots within budget. At exhaustion report each shortfall, cause, remaining options and valid subset. Only an explicit owner decision may accept that subset or authorize further work with the needed budget. Never substitute groups or relax quality. With zero results selection stays blocked.
5. Present the six results or accepted subset together in PW with stable IDs, source, actual dimensions, mode, colour count, difficulty and recommendation. Bind subset consent to the displayed set. The owner may combine it with a choice.
6. For the chosen revision alone complete Q-R01–04 and Q-H01–03 on the actual views and proof before `select`. Report unresolved failures and keep selection open. Preserve existing finding and exception rules.

## Changes and resume

Apply [dependency checks](PUZZLE_AUTHORING_STEP_3.md#44-reparaturen-und-änderungen) to the affected revisions. Preserve independent evidence and cumulative use. Keep the correction source until choice. A changed candidate needs fresh screening and actual choice. The table governs initial offers only. Retain the selected source chain while needed under [current-state retention](PUZZLE_AUTHORING.md#62-auswahl-und-wiederaufnahme).

## Required reading at rollout

Use [writing rules](../../README.md#writing-rules) for all four steps. Route by job version, step and operation. Read shared rules once, then one short card with inputs, ordered actions, stop conditions and output. Link only the needed design rules and exact sections for the chosen execution path. Load correction, exception and recovery sections only on their named triggers.

Keep each rule in one place. Align cards, quality timing (including H-04), PW data and prompts, local and remote calls and pinned readers together. Remove obsolete instructions from the new route. Keep legacy instructions reachable only where applicable. A normal order must require no issue history or full technical manual.
