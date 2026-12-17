# RI: reliable, measurable puzzle integration

In the bound PW first integration, step 5 delivers the chosen files with their existing reviews, technical evidence and statements. Before writing, check the source bytes, the current target and the authority. Both catalog profiles are created together for the first registration.

## Scope and sources

- **Status:** active technical contract for current content forms, first integration and recovery.
- **Domain limit:** [RI-ONE](PUZZLE_INTEGRATION_SINGLE_PATH.md); [package decision #660](https://github.com/venomenon328/picross/issues/660#umsetzungsvorbereitung-ri-one).
- **Input manifest and CLI:** [ZA-1](ZA1_ADAPTER.md).
- **Background profiles and capability:** only the [background contract](PUZZLE_BACKGROUNDS.md#hg31-two-closed-image-profiles); RI defines no own sizes or profiles.
- **Historical integrations:** earlier RI-A/B/C and v1–v10 variants are superseded. Their delivery states in Git are not current admission rules.

## One current input and core

`integration_input.Input` checks `picross-integration-input-v3` and legacy v1/v2; [ZA-1](ZA1_ADAPTER.md) describes the closed data. `target_adapter`, builder/finalizer, the assistant and the integration batch use the same input. `catalog_integration.integrate` is the only first-integration core, and `content_registry.registration` delegates to it. `apply=False` plans read-only; `apply=True` checks and plans freshly itself. An earlier plan is no write authority.

Required: final definition, clues, palette, explicit mode, current reveal, background preference, rights, metadata, rating, a complete independently checked logic proof and the actual content and integration decision. An existing valid proof is checked against the final raster; no search solver runs in the integrator. Producer, old tool modules, original ZIP, repair history and historical rulebook states are not input conditions.

## Content authority and access limit

The full data contract for `content/puzzles/<id>.json` is in [RI-ONE §2](PUZZLE_INTEGRATION_SINGLE_PATH.md#2-current-content-as-the-only-stock-authority). The flat ID inventory and the checked-in runtime v9 provide the shared derived index.
- For existing IDs, the core compares the current record projection with the row of the bound checkout.
- A first integration checks the full input and paths, slots, categories, the active method and the needed capability.
- The full check rebuilds every row, including invisible puzzles, and compares the runtime bytes.

## Planning, conflict and publication

Identical current entry, definition, metadata, image, notice, background and rating data yield a no-op without new dates, bytes or mtimes. A differing occupied ID needs a separate change order. ID, key, slot, definition path and image stem are collision-free, including Windows case folding and reserved device names. Current resources live directly under `data/content` or `art/content`; there are no free external write targets.

**Journal and lock.**
- The shared lock is `content/.registration-pending.json`.
- The current first-integration writer uses only `picross-puzzle-registration-journal-v1` with `format,id,dependencies,files`. `files` binds old and new bytes; `dependencies` binds the unchanged shared sources.
- The journal is fsynced before any payload and published without replacing. It covers exactly seven targets, or nine with a selected background, and 128 MiB.
- New targets must not replace existing bytes. Every step uses safe temporary files, a fresh byte/lock/source comparison, atomic rename and read-back. The runtime is published last.

**Recovery.** Controlled input, resource or I/O errors attempt a separately budgeted rollback. A process abort can leave journal and staging behind. Recovery checks only the current journal and its allowed deltas, the actual intermediate bytes, dependencies and own temporary prefixes. Foreign bytes, or bytes not clearly its own, stay; a blocked rollback is no success. Rollback removes the new runtime row first, then reverts the other own changes. Recovery can repeat; after full completion it is a no-op. Old journal generations are neither migrated nor interpreted.

Separate editor, metadata, rating, date and method operations stay their own domain operations on the same current catalog. They have their own current journals and share the lock; none is an alternative first-registration writer. Raster and image changes stay in the [editor contract](../tools/PUZZLE_EDITOR.md).

On compatible main progress before the double push, the remote writer checks the already qualified delivery set on the new base. The finished record binds the actual product commit. A confirmed publication continues through the existing recovery path ([PW-REMOTE](../tools/PW_REMOTE.md)).

## Budgets and diagnosis

Publication and current registration recovery have separate finite defaults of 1800 seconds each, with a warning at 300 seconds. Overrides chosen in advance must be finite and positive. A spent outer publication frame must not shorten the rollback to the remaining time. Time limits are checked outside injectable test checkpoints. Other domain operations keep their own limits.

`--operation-report <new file>` optionally writes the actual RI diagnosis outside checkout, input and output. It is no catalog authority. Do not add inclusive times; missing measurements are named as such. stdout holds one result JSON; progress and undeliverable diagnosis output go to stderr. A failed report delivery does not undo an integration that is already durable.

## Completion and evidence

Completion checks the same current input against the actually registered state and the chosen commit. The work projection may bind the current delivery; no permanent integration receipt results from it. After a confirmed merge, update `origin/main` and run [Authoring step 5 §9](authoring/PUZZLE_AUTHORING_STEP_5.md#9-produktionsabschluss-und-bereinigung). The current writer checks the bound work ref and the work bytes that actually belong to it. Open or foreign work stays.

Current checks cover new inputs, no-op, conflicts and limited recovery per the respective CI selection. The one-time stock and effort comparison and its evidence are in [issue #660](https://github.com/venomenon328/picross/issues/660) and the [specification at the time](https://github.com/venomenon328/picross/blob/6fe91a08a4d073547df43c6aebbe8ead4c45ae0f/docs/PUZZLE_INTEGRATION.md#abschluss-und-nachweise). This creates no permanent legacy importer, no corpus replay and no general performance guarantee.

A first registration already published on an older base is planned on the current base through the [recovery request](../tools/PW_REMOTE.md#continuing-a-published-step-5-delivery-on-current-main). Category, method, capability and target paths are checked freshly; added data, rating and profile bytes come from the confirmed delivery.
