# SD-Catalog: stored ratings and explicit adoption

<a id="sd-catalog-aktive-bewertung-und-katalogübernahme"></a>

Document ID: `SD-CATALOG`. This contract owns the authoritative current rating, source priority, catalog adoption and journal. **Orientation v2 is the productive method; any catalog reassessment/adoption remains a separate order.** Method forms, productive default and the temporary old-value reader belong to [SD2-Integration](SD2_INTEGRATION.md); calculation belongs to [orientation v2](DIFFICULTY_PREVIEW.md).

<a id="quellen-und-geltung"></a>
## Sources and scope

[SD](PUZZLE_DIFFICULTY.md) owns common deduction, meaning and order boundaries. First integration follows [RI](../production/PUZZLE_INTEGRATION.md) and [RI-ONE](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md); targeted maintenance follows [PE §13](../tools/PUZZLE_EDITOR.md#13-pe-edit2-gezielte-pflege-statt-vollbestandsprüfung). Historical production/export/recovery generations are not additional current writers.

The productive-method switch and removal of old calculators must leave every existing puzzle rating and runtime projection unchanged. They authorize no catalog analysis, automatic adoption or relabeling of a 0.4 result as orientation v2. A later expressly commissioned reassessment produces reviewable external working results first; accepting those values is a separate operation unless the owner's actual order combines both.

<a id="aktuelle-bewertung-und-geprüfter-eingang"></a>
## Current rating and checked input

The authoritative value is `difficulty` in the [current puzzle record](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md#2-current-content-as-the-only-stock-authority), with exactly `rating_revision,logic_binding,rating,compact_analysis`. Preserve its method identity, complete inner hashes, original rating input and positive revision at most 1000000. New orientation values use the compact form in SD2-Integration; full trajectories remain external. Existing 0.4 values retain their original bytes and interpretation under the limited reader.

The reader checks the actual current definition, geometry, matrix, ID and mode bindings. It does not rerun deduction on read. A historical original rating source may differ only when unchanged logic permits the owning writer's explicit rebind. Invalid or missing mandatory values stop the operation; there is no fallback to obsolete production data or a fabricated rating.

`picross-current-difficulty-v1` transports the checked current integration value. Registration copies its valid fields once into the record. New registrations and genuine logic/matrix/mode changes require orientation v2 after productive activation. Name, category, image and date maintenance preserve the valid rating; a method change alone does not increment puzzle or rating revisions. Runtime v9 projects only the defined six player fields.

<a id="auswahlbericht-und-getrennte-übernahme"></a>
## Selection report and separate adoption

`catalog_analysis.preview` must report the explicit ID selection and actually verified proposed values under the sole new calculation method. Preserve old method/value beside the proposal. Invalid, stalled, contradictory, aborted or technically failed cases remain visible with their reason and any valid old value; none become L5 by fallback. The report's distribution is descriptive, not a desired histogram or a fitting procedure.

`adopt` accepts only unchanged verified working data bound to fresh categories, runtime, selected records/definitions and the active method. Saved plans are compared again immediately before mutation. The exact already adopted result and report is a no-op; conflicts are neither recalculated nor overwritten. `current_rating` preserves the existing revision for an identical value and increases it by one for an actually adopted new value. The old-value reader cannot authorize adoption of newly supplied old-method work.

Preview, adoption planning and the start of an adoption transaction require a valid active orientation-v2 default. A missing, malformed, incorrectly hashed or 0.4 default stops the operation before output or mutation. Recovery of an existing adoption journal compares the default with its original source binding and only rolls back the journal's own changes. This includes journals created before the active default was validated at adoption start.

This catalog operation binds its current sources; it does not demand old archives, producers, exports, tool checkouts or replay. It does not broaden the targeted read boundary of RI or PE. A durable adoption report records an authorized transaction and is not a second rating authority. An exploratory comparison remains outside the repository until a separate adoption order defines its durable result.

Method activation is separately bound by [SD2-Integration](SD2_INTEGRATION.md#c-v01-04--explizite-aktivierung). It changes only the default record, with puzzle records and runtime byte-identical. An old historical plan is not a current authorization. Calculating or approving the method's logic does not itself approve applying its values to the existing catalog.

<a id="aktuelle-katalogjournale"></a>
## Current catalog journals

`picross-puzzle-catalog-journal-v1` has exactly `format,operation,old,new,retained`, with a **24 MiB** limit. It writes only the current catalog texts and their runtime projection.

| Operation | Authorized data delta |
| --- | --- |
| `metadata` | Current content/category metadata and its projection |
| `adoption` | Selected ratings, the bound durable report and difficulty projection |
| `added-adoption` | Ordered dates, associated report and date projection |
| `method-activation` | Only the new default record; runtime byte-identical |
| `sync` | Projection of unchanged current sources |

No catalog operation registers an ID or changes definitions/images. Derive old/new views from current data and bind active images and every unrelated value. Preserve the common lock, durable journal before mutation, fresh phase comparison, atomic publication, independent readback and runtime-last ordering. Recovery verifies its own actual old/new/temporary bytes and unchanged dependencies, preserves foreign changes and is repeatable. It neither analyzes difficulty nor restores an old calculation path. Unsupported old journal generations remain unsupported.

First integration retains its RI writer and journal. Targeted PE changes retain the small current editor plan and journal; former shared export/package/receipt matrices are not parallel writing paths.

<a id="nachweise-und-lebenszyklus"></a>
## Evidence and retirement

Small independent synthetic cases cover the new method, the bounded 0.4 stored-value reader, source/mode binding, activation, adoption/no-op and affected maintenance/recovery. Replace old formula/freeze tests with these actual current responsibilities; do not preserve old calculators merely to produce fixtures. Keep existing orientation arithmetic and independent-verifier tests while that method is supported.

One read-only baseline inventory and before/after byte comparison must show that the implementation switch preserves all existing records, definitions, ratings, runtime, dates and save identity. This is not a real-catalog difficulty run, a permanent corpus replay or access to personal saves. The temporary legacy reader ends when the last authoritative current dependency has been removed by a separately authorized operation; retire its tests and documentation then as well.

The [delivered predecessor](https://github.com/venomenon328/picross/blob/18976399661259740e1c7fc734d6035da112487a/docs/difficulty/SD_CATALOG.md) and older Git history preserve previous forms and evidence, not new compatibility duties. Current checks bind the actual package, diff and [CI contract](../ci/CI_WORKFLOW_V2.md).

<a id="katalogprofile-für-abschlussbilder"></a>
## Catalog image profiles and limits

The current source set includes both catalog image profiles per ID and retains its 110005-source structural limit. Current difficulty reports and method plans remain limited to 16 MiB each, date plans to 8 MiB and catalog journals to 24 MiB. Count complete canonical pages, including reports, before publication. A technical image-profile change does not require a new difficulty assessment.
