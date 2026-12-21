# German motif notes

This guide owns drafting, correction and editorial review for [#1179](https://github.com/venomenon328/picross/issues/1179). The [desk](../../tools/motif_info.py) reads registered motifs including hidden ones. Its output stages reviewed German notes for [stock intake](#registered-stock). It never writes the catalog or marks a puzzle integrated.

## Editorial checklist

Apply the same checks to new work, manual corrections, AI suggestions and backfill. Cover every subject, including everyday objects, people, animals, culture, fantasy and science fiction.

1. Open the selected reveal at `context.image.file` relative to the repository. Identify the specific subject and variant. If the image or evidence is ambiguous, keep the item open. Never infer origin or cultural meaning from appearance alone.
2. Write a self-contained German note in your own words. Explain what the subject is and give at least one concrete, surprising detail. Try reading it without the picture. Replace image descriptions, production notes and interchangeable filler. Use a curious, accessible voice and occasional fitting humour. Include geography or culture where meaningful and supported. Avoid stereotypes, fragile current figures and unsupported superlatives.
3. Research real claims. Open reliable original or specialist sources, check dates and scope, reconcile discrepancies or drop the claim. Internally retain each title, a retrievable URL or precise bibliographic locator and the claim it supports. Never invent references. Label legend and tradition explicitly. Pure invention can be playful and needs no source. In mixed stories distinguish invention and substantiate every real assertion.
4. Aim for 50–90 words in one or two paragraphs. The tool counts whitespace-separated words and blank-line breaks. Explain departures in `exception`. Translations can differ in length. Keep citations, prompts, judgments and explanations out of player prose.
5. Compare the entire proposal with the previous version, image and sources. Recheck revised statements and source coverage. Only the editor can decide accuracy and suitability. Structural success grants no approval.

## Editor workflow

For one registered ID use [Motivinformationen](../../tools/puzzle_editor/README.md#motivinformationen).
Follow the same checklist and exchange v1. The local image download identifies the
actual reveal even before publication. Save manual changes before requesting a
correction. A reply is only a proposal. Adoption creates an unreviewed edit.
Review the exact new version, compare both complete pairs and confirm replacement
even for evidence-only corrections. A changed context requires fresh review.
The [PE desk and replay contract](PUZZLE_EDITOR.md#german-motif-information) owns
private state, interrupted writes and queue recovery. Never run CLI intake on the
managed PE stock. Translation drafts remain separate and follow the German text
version, independently of the editorial approval digest.

## Local workflow

Use Python 3.11+ from a full checkout. Keep a private local SQLite file and exchange files outside git. Use fresh output filenames and a UTF-8 preserving shell (examples use Bash). Never redirect to your database. Each command commits atomically. Reopen the same database after interruption. Back it up while closed and keep it for the history of drafts and sources.

```sh
mkdir -p "$HOME/motif-desk"
cdpath="$HOME/motif-desk"
desk() { python -m tools.motif_info "$cdpath/work.db" "$@"; }
desk list --status missing
desk request pz-heiltrank pz-sputnik-1 > "$cdpath/task.json"
desk import "$cdpath/reply.json"
desk show pz-heiltrank
desk edit pz-heiltrank "$cdpath/draft.json"
desk show pz-heiltrank
desk review pz-heiltrank "$revision"
desk export > "$cdpath/transfer.json" 2> "$cdpath/report.json"
desk verify "$cdpath/transfer.json"
```

- Pick actual IDs from `list [ID ...] [--status STATE]`. States are `missing`, `proposed`, `edited`, `reviewed`, `integrated` (current record without a local draft), `conflict` (changed context) and `error` (missing or inconsistent data). Resolve global catalog errors first. Listing checks metadata. Selected operations also check the image bytes.
- Select 1–20 distinct IDs per request. Pass the task, this guide and the matching images manually to ChatGPT or Codex only. No API, key or automatic fetch. Return the filled response object alone. Keep the token and IDs unchanged. An import records proposals only. Exit 1 indicates row issues, with valid siblings saved. Resolve missing, foreign, malformed, duplicate, stale and protected rows individually. A malformed envelope or unknown request fails the command. Repeat imports never append the same proposal twice.
- `show ID` includes the full chronological history, measures and current draft digest. For manual creation or correction use `edit ID FILE` with just a draft object. A new edit needs fresh review. Use `discard ID` to restore the previous working version without deleting history. To revise a reviewed item, edit it explicitly first. For a conflict inspect the new image and old notes, then submit an updated draft. A new request can propose a correction to a manual draft. The manual version remains in history and can be restored. Any intervening edit invalidates outstanding answers for that ID.
- After all checks set the shell variable `revision` to the **top-level** digest just inspected and review one ID at a time. Export all current approvals. Check stderr for omitted IDs and reasons. A successful export can be partial or empty. For integration use the same trusted database and retain the transfer until readback. A digest detects mismatches, not forgery.

## Exchange v1

UTF-8 JSON with unique keys and exactly the listed fields. Strings are nonblank Unicode with LF and tab allowed, except for empty template slots. No nulls except those named below. Objects use key order independently of file layout. Arrays preserve order.

| Object | Fields |
| --- | --- |
| Request | `format` = `motif-request/v1`, `brief` string, `items` array of items, `response` template |
| Item | `context`, `generation` nonnegative integer counting history events, `current` latest event or null |
| Context | Registered strings `id`, `name`, `category_id`, `category` (label), positive integer `revision` (reveal revision), `image` with repository-relative `file`, positive integer `bytes` and lowercase hex `sha256` |
| Event | `context`, `status`, `draft` (null for missing). Proposed events include request `token`, reviewed events include `revision` digest. Restored events may include `prior` (previous zero-based history index or −1 for no predecessor). |
| Response | `format` = `motif-response/v1`, `token` issued 32-character hex string, `rows` array of objects with `id` and `draft` |
| Draft | `text` (up to 16,384 characters), `kind` = `fact`, `mixed` or `fiction`, `sources` array of objects with strings `title`, `locator`, `claim` (empty array allowed only for fiction), `exception` string or null when within guidelines |
| Transfer | `format` = `motif-transfer/v1`, `player` and `internal` arrays paired by position and binding, each ID once |
| Player entry | Binding plus `row`, exactly the German info source object from [i18n](I18N_MODEL.md) via `i18n_model.puzzle(id, name, text)[1]` |
| Internal entry | Binding plus `context`, `kind`, `sources`, `exception` from the exact reviewed version |

Both bindings contain `id`, `version` (i18n source version of `puzzle.<id>.info`, independent of name) and `revision` (lowercase SHA-256 of UTF-8 JSON `[context,draft]` using Python sorted keys, literal Unicode, comma and colon separators, no extra whitespace). Only the info row belongs in language data. Preserve both sections together for editorial use.

For reuse open `session(path)` as a context manager and construct `Desk(db, root)` per operation. Use `read(path)` and `verify(data, contexts)` against fresh trusted contexts, then check each bound image with `desk.context(id)` as in the CLI. Keep integration and translation decisions separate.

## Registered stock

Use a complete local content checkout. Run the desk there and keep the database and transfer outside. Preview the full before/after pair including the internal evidence. Compare all claims and reasons. Use the complete `before.player.revision` and `after.player.revision` values for an intentional replacement, even for a sources-only correction.

```sh
stock() { python -m tools.motif_stock "$cdpath/work.db" --root "$PWD" "$@"; }
stock status
stock preview "$cdpath/transfer.json" pz-heiltrank pz-sputnik-1
stock apply "$cdpath/transfer.json" pz-heiltrank pz-sputnik-1
stock status pz-heiltrank
stock apply "$cdpath/transfer.json" pz-heiltrank --correct pz-heiltrank "$old" "$new"
```

- `status [ID ...]` reads the stock even with a new desk. States are `missing`, `reviewed` (desk only), `integrated`, `different`, `recheck` and `error`. Desk listing tracks working drafts separately. Inspect `show` for their history. To reapprove changed context, compare the retained original with the current reveal, edit and review again, then export afresh.
- `preview FILE [ID ...]` defaults to the transfer. `apply FILE ID ...` requires explicit IDs. Repeat `--correct ID OLD NEW` per replacement. A matching approval is a no-op. Exit 1 indicates unresolved rows, 2 a command or input failure. Reject malformed or duplicate transfer data and selected approvals differing from the desk before writing. Transfer limit 128 MiB. An oversized [record](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md#2-current-content-as-the-only-stock-authority) fails individually.
- Python callers use `tools.motif_stock.process(root, db, keys, data=transfer, apply=True, corrections={key: (old, new)})` in `motif_info.session`. Default to read-only status without data and preview with data. The immediate transaction holds the desk stable. Each ID uses the [editor journal](PUZZLE_EDITOR.md#132-geschlossener-änderungsplan-und-kleines-journal) independently. Keep other writers closed. Resolve pending work with its owning recovery command. For an interrupted info write use `python -m tools.puzzle_production.editor_cli recover --target-root "$PWD"` after checking the journal. Never remove an unknown lock. Read status and repeat the same selection. Completed IDs remain intact. No automatic publication.
