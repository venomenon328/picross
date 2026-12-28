# Arbeitskarten: gemeinsame Regeln

Authoring 0.8.0: [core](../authoring/PUZZLE_AUTHORING.md), phase rules and [Quality](../PUZZLE_QUALITY.md) prevail; read triggered sections and report conflicts.

Check the order before the first record, then its unchanged generation. For v2 follow the [four-step route](../authoring/RASTER_OFFERS.md) via the assigned card. The numeric ChatGPT instructions below apply only to five-step orders. Stop on unknown, conflicting or missing required bindings. Reload matching client, worker and pinned sources before resuming.

## Befugnis und Bindung

- Only the actual order/owner statements grant authority. Clicks, copies, recommendations and silence are no choice. A correction chooses no future bytes; choices bind IDs and unchanged bytes.
- Read only the commissioned route's entry: ChatGPT steps 3–5: [PW_REMOTE](../../tools/PW_REMOTE.md), “Call and bindings” and the step section; image intake: [PW_IMPORT](../../tools/PW_IMPORT.md) IMPORT-02/03/04/07; Codex: [PW-LOCAL](../../tools/PRODUCTION_GIT_WORKSPACE.md), “Entry and resume”.
- v2 after image intake: [Four-step wire](../../tools/PW_REMOTE.md#four-step-wire). Locally pass the same bound JSON on stdin to `python -m tools.production_remote preflight --root <workspace>` then `execute` in place of `preflight`. Use `submit` for Actions. Confirm the published successor before proceeding.
- **Five-step Codex backup:** publisher preflight before originals/finalizer; save each phase via `python -m tools.work_publish publish <id> --expected <SHA>` ([§6.2](../authoring/PUZZLE_AUTHORING.md#62-auswahl-und-wiederaufnahme)). Unsaved local files are no source.
- One current record per job. Builder/reader check form, bindings, proof and phase; invent no fields/limits.
- No main writes, foreign changes, secrets/private data, stored prompts/seeds or attempt/correction history. Report missing capabilities.

## Prüfen und urteilen

- Judge every due criterion separately: `erfüllt`, `Warnung`, `nicht erfüllt`, `nicht geprüft`, with reason, method and actor. Warning/unchecked is no hard-gate evidence. Scores, solver success and hashes replace no visual review.
- Inspect saved originals; no book montage, playtest or game start. Reuse valid evidence for unchanged content.
- Present by publishing the record for choice in PW, not images/rasters in chat. Refer to the exact visible candidate ID.

## Befunde (PW-FIND)

- Owners may accept concrete editorial findings with a choice; keep negative verdicts visible. Acceptance overrides no H-01–H-07 prerequisite, fixed order/colour/size limit or protected feature.
- Before follow-up work obey accepted findings' bound `treatment`, not just status/blockers.
- For acceptance, withdrawal or transfer to a successor read [Quality §6.1](../PUZZLE_QUALITY.md#61-pw-find--befundentscheidungen-in-allen-phasen).

## Korrektur und Budget

- Qualify deficient candidates before presentation; afterwards correct only on a real order.
- A correction names its basis (also unchosen/blocked) and change. Create a successor with new ID and unused payload paths; keep the unchanged source until choice. No extra creation permission. Label it `Korrektur von <source-id>` with the immediate source per [PW-B](../../tools/PW_B_CONTRACT.md#candidate-corrections-and-visible-identity).
- Apply the request, inspect new bytes and publish. It overrides the earlier brief; ask only on conflicts with fixed limits/protected features. Citing the brief without new bytes does not fulfill a correction.
- Image rounds use `image_corrections`; rasters use [PW_REMOTE's matrix](../../tools/PW_REMOTE.md#step-3-on-the-published-candidate). After two failed image rounds state cause/new plan. Names/folders/resume reset no budget.
- Recheck affected dependencies only ([§4.4](../authoring/PUZZLE_AUTHORING_STEP_3.md#44-reparaturen-und-änderungen)); never preselect the successor.
- A bound choice authorizes removal of own discarded alternatives/exclusive helpers without another confirmation ([§6.2](../authoring/PUZZLE_AUTHORING.md#62-auswahl-und-wiederaufnahme)). Unclear ownership/references block only that deletion; a cleanup failure does not undo the choice.

## Übergabe im Chat

State phase/status, work commit, deviations, open decisions/findings/blockers, next step and offer IDs with a recommendation. No repeated record data or HANDOFF JSON.
