# Usability of PW and PE

This contract defines how to evaluate and improve the [production workspace](PRODUCTION_WORKSPACE.md) and [puzzle editor](PUZZLE_EDITOR.md). [Issue #1227](https://github.com/venomenon328/picross/issues/1227) owns delivery scope, decisions and evidence. The two apps stay independent. Their domain contracts continue to govern data, approval, validation, publication and recovery.

## Coverage

Inventory each user action, entry point and relevant state in each app. Include the launcher, setup, settings, secondary dialogs, empty and busy states, errors, interruption, recovery and exit. Map each item to a scenario or an explicit coverage gap. Cross-check source inventory against the running UI.

| App | Tasks to trace |
| --- | --- |
| PW | Find active work and its next action, start a motif, follow all five steps, inspect and compare candidates, select, correct, reassess, hand off and resume. Distinguish pending input, confirmed state, final scope, blocked publication and cleanup. |
| PE | Find and edit several puzzles, manage categories and visibility, compare images, preview and change grids, exchange AI requests, maintain motif information and translations. Follow selection and unsaved work across areas, local drafts, checks, stock changes, publication and recovery. |

## Baseline and comparison

1. Use isolated synthetic data. Exercise the actual UI. Simulate external effects at the boundary and identify those substitutions. Keep live work, credentials, personal paths and remote services out of the trial.
2. Record code revision, environment, window size, scaling, appearance, starting state, actions, expected and observed outcome. Separate observed behavior, source inference and owner feedback. Name untested states and their impact. A screenshot cannot prove an interaction.
3. Examine visual hierarchy, spacing, typography, contrast, resizing, navigation, terminology, mouse and keyboard paths, focus, scrolling, clipboard, drag and drop, preferences and consistency. Check startup, switching, feedback during waits, cancellation, recovery and preservation of unsaved input.
4. For repeatable tasks record required actions, context switches, unnecessary scrolling or repeated entry, waits and errors where relevant. Define counts and timing boundaries. Separate application latency from external waits. Compare like scenarios on equivalent setups after changes and disclose regressions.

## Decisions

Give each function a disposition with a reason. Keep, improve, combine, move out of the primary path, automate or remove. Identify missing capabilities separately. Check rare protective actions for unique purposes and retain access to safeguards. Unknown usage frequency stays unknown.

For each proposal give a stable ID, task, evidence, problem, intended behavior, benefit, effort, risk, priority, dependencies and a verifiable success criterion. Provide a visual design for substantial layout changes before selection. Rank by impact, recurrence and risk, including the cost of mistakes.

Synthesize both audits into common interaction conventions and app-specific choices. Record the owner's selection before changing product behavior. Preserve deliberate domain differences. Avoid speculative rewrites or platform changes. Finish with matched comparisons and an owner walkthrough of the selected changes.
