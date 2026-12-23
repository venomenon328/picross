# Offline translation editing

[Python API](../../tools/i18n_edit.py) for one local editing session using the [model](I18N_MODEL.md). Keep the Python process and job open during external translation. No network, automatic imports, player data access or file replacement.

## Local editor goal

The [PE translation workspace](PUZZLE_EDITOR.md#translation-workspace) uses one table filtered by area and review needs for both direct editing and external AI exchange. Preview differences, accept, correct or reject individual suggestions, protect reviewed manual work and reopen saved drafts without programming or editing JSON. The API below supports that workflow. Opening the workspace extracts the player texts directly from the bound checkout. Drafts are local to PE state, separate from puzzle selection, maintenance and publication.

The approved [PE reconciliation contract](PUZZLE_EDITOR.md#translation-reconciliation) applies to direct edits, accepted group suggestions and paired edits alike. Only a saved decision changes local intent. Selection for translation, a preview and rejection alone do not. Publication selection is independent of prompt selection.

The PE opens the public [British](../../content/i18n/en.json) or [American](../../content/i18n/en-US.json) English, the [Spanish](../../content/i18n/es-ES.json) or another fixed public target, reconciled with saved private intent ([effective view](PUZZLE_EDITOR.md#translation-reconciliation)). [French](../../content/i18n/fr-FR.json) starts empty. The first saved change stores only that key with its public baseline. New public keys and later public edits of untouched keys appear without merging a private copy. An older v1 draft keeps its divergent rows as unresolved until decided. Compare public, own and proposed versions in the preview. Use [language management](PUZZLE_EDITOR.md#language-management) for a separate implementation PR of individually selected own, resolved and reviewed changes. They stay in the draft until a refresh [proves the published rows in main](PUZZLE_EDITOR.md#publication-proof); newer edits stay on top of the integrated text. Publication and [resource generation](I18N_MODEL.md#bundled-text) are separate from editing. The info preview remains outside the game.

<a id="partial-german-export"></a>

## German player text export

Run the [extractor](../../tools/i18n_sources.py) from the checkout root with Python 3.11+. Choose a new file in an existing directory outside the checkout.

```sh
python -m tools.i18n_sources ../catalog-de.json
```

The command validates before exclusive creation and writes sorted UTF-8 `i18n-source/v1` rows for all supported areas. Regenerate on demand. Keep private drafts separate. Use the [inventory comparison](I18N_MODEL.md#bundled-text) to check active keys, retired rows, artwork and packaged bytes.

- [CatalogText](../../game/ui/catalog_text.gd) supplies DE and FILTER_KEYS. Each short key has one context and one row even if a filter shares it. Maintain the extractor metadata and expected filter mapping when adding or removing entries. The sheet number arrives formatted. Maintain VARIABLES and SELECTORS with the German declaration. `summary`, `save.more` and `best` use `count`; each form includes every variable once. Keep the summary short enough for the right page.
- [PlayText.DE](../../game/ui/play_text.gd) supplies `ui.play`. Maintain PLAY_METADATA and PLAY_SELECTORS with the declarations. Translate both forms of `help.check_left`, `help.reveal_left`, `check.marked` and `rating.value` together. Use `count` for the selector. Preserve keys and shortcuts, check the two recovery directions and allow long literal names in confirmations.
- [HelpText.DE](../../game/ui/help_text.gd) supplies all four chapters. `BLOCKS` declares ordered tabs, sections (heading and body), actions (heading and effect), standalone paragraphs, legends and captions. The repeated seven-cell example has no caption in tips. Match the complete sequence, roles and asset references against `HELP_BLOCKS` before extracting the 85 scalar keys. Maintain semantic IDs independently of order and diagram names. Keep F and R unchanged and check cell ranges, colours, gaps, X and chapter references. Select `area="ui.help"` independently of the illustrated heading.
- [LanguageChoice.DE](../../game/ui/language_choice.gd) supplies the language selector. Prefix the original keys with `ui.settings.` and maintain matching context, length guidance and variables in the extractor. Only `language.accessible` takes a variable. Use `{name}` exactly once in any position for the unchanged endonym. Language IDs, endonyms and flags in LANGUAGES stay outside the export.
- [SettingsText.DE](../../game/ui/settings_text.gd) supplies display and puzzle options, browser feedback and book navigation. Select `area="ui.options"` for manual edits and AI groups. Preserve font names, numeric choices and IDs outside the messages. Keep both dimensions movable and use `{count}` in both forms of the confirmation countdown.
- Select `ui.options.web` within the settings area for the browser shell. Keep `{product}`, `{build}` and `{percent}` once each where declared. Supply the percent sign in the text. Reuse the catalogue retry action and the existing play, language and settings feedback for the storage bridge.
- [AccountMessages.DE](../../game/model/account_messages.gd) supplies `ui.account` for account actions, local profiles, recovery, catalogue status and sync. Preserve each declared placeholder exactly once. Move `{name}` (username), `{effect}` (recovery explanation), `{detail}` (status) and `{conflict}` (separate conflict message) as needed. Translate whole messages. Never include account data, credentials, codes or server responses in examples or prompts.
- [Category data](../../content/categories.json) supplies every name, even for unused categories. Both CLI and PE enforce the [category contract](../game/CATEGORIES.md#2-geschlossene-kategorienquelle) on at most 131072 original bytes. Duplicate JSON keys and invalid sources stop the whole operation.
- Select `area="puzzle"` for both motif fields, `puzzle.name` for names or `puzzle.info` for notes. CLI and PE check the [current index](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md#2-current-content-as-the-only-stock-authority) against the category list and flat record inventory. Use guarded reads for the v9 registry (16 MiB) and at most 10,000 canonical records (128 KiB each). Include hidden IDs. Check ID, name, category and visibility against the index. Extract the leading record's literal name and [current German note](I18N_MODEL.md#ownership-and-handoff) independently. Missing or context-stale notes have a null source, stay visible and produce no job. Preserve all paragraphs. No definition, save, motif artwork or historical production data enters the request. Stop on any conflict and reopen after correcting the source.
- Each `category.<id>.name` is a literal, including braces. The ID identifies the location and separates equal names. Neither array position nor `order` affects export or review. Use `area="category"` to select this group.
- [TITLES](../../game/ui/view_title.gd) supplies illustrated headings. The [v1 manifest](../../game/art/drawing/view_titles/manifest.json) must have one matching asset each for catalog → catalog.png, help → help.png and settings → settings.png. Compare exact wording by this fixed mapping. German extraction checks the text mapping. PE and projection additionally verify each registered manifest against its pinned SHA-256, then check the original bytes with guarded regular-file reads. The [English manifest](../../game/art/drawing/view_titles/manifest-en.json) binds the three English roles. The PNG limit is 4 MiB per file to cover the measured originals up to 2,500,745 bytes with headroom. The manifest and PE text source limit stays at 1 MiB with existing category and target limits. Only byte-identical originals qualify. Production tests decode them and remeasure alpha and optical bounds. Missing, invalid and unregistered files stay visible as separate diagnostics. A current illustration digest alone cannot complete a title.
- Read each script and title manifest at up to 1 MiB.
- Each named dictionary occurs once as a top-level `const NAME = {` or `const NAME := {` with the opening brace on that line. Use comma-separated pairs of plain double-quoted strings separated by a colon. Only a declared catalog, play or settings plural value uses a nested JSON object with exactly two literal strings under `one` and `other`. Whitespace, line breaks between tokens, a trailing comma and a comment after the closing brace are allowed. No escapes, expressions or internal comments. Keep all source scripts free of triple quotes and continued lines. Unsupported declarations, duplicate keys, missing metadata and invalid references or placeholders stop export. Other game code is neither interpreted nor checked.

In a Python session at the same root, create a disposable target and print a copyable translation request. The example locale is illustrative. Keep the session open and copy only the request JSON to the chat.

```python
from pathlib import Path
from tools import i18n_edit as edit, i18n_model as m

policy = dict(locale="ja", forms=["other"])
source = Path("../catalog-de.json")
target = m.encode([], **policy)
stock = edit.Stock(source.read_bytes(), target, **policy)
rows, retired = stock.inventory()
print(len(rows), rows["ui.title.help"]["status"]["image"])
job, = stock.groups(key="ui.catalog.best")
print(job.prompt().decode("utf-8"))
```

Use the same job with fresh source bytes for [preview and decisions](#decisions).

## Selection

Build `Stock(german, target, locale, forms)` from independent policy and UTF-8 document bytes. For a new language encode an empty target list. Document reads validate both through the model. Rebuild Stock from fresh bytes for preview and again for output.

- `inventory()` returns a key map and sorted retired target keys. Each value holds `de` (full source including location), `target` (full saved row or null) and `status` (all model flags including missing_source and image).
- `groups(size=10)` returns local jobs in lexical key order, 1–150 rows each. Except for the two motif selectors above, optional `area` matches a dotted prefix such as ui.demo followed by a dot. `key` matches exactly. Optional booleans `missing`, `stale`, `unchecked` intersect independently. Missing German and retired keys never qualify. Set `include_reviewed=True` to include current reviewed text even when a title image is missing.
- Each job freezes the selected rows, policy and a fresh random UUID4 in 32 lowercase hex digits. Trust only locally created jobs. Never send snapshots or accept replacements from a translator.
- In PE, combine search in key, German and target with area and review filters. Menu and navigation covers navigation segments and `ui.options.back` when present. Marking or clearing applies to the whole filtered result. Show marked matches, hidden marks and the total. Before switching languages or refreshing, identify pending marks and require explicit clearance. Keep old input for comparison in the tab only. Reuse requires a fresh selection, preview and decision.
- For a batch, inspect the entire selection, including hidden rows, exclusions, prior text and protection before confirmation. `exact_groups` uses only the validated inventory, excludes unavailable and retired sources, requires explicit inclusion of reviewed work and rejects duplicates. Use stable key order, one whole row per key including all plural forms, and check the disjoint union before copying.
- The PE suggests 15 for notes, 30 for help, 50 for mixed UI and 100 for short names and categories. Pack up to 150 rows, measuring actual prompt and template bytes and a POST with German-length example translations for each target form. A larger actual answer may need smaller replacement groups. Reject an indivisible excess by key. The [PE protocol](PUZZLE_EDITOR.md#exact-selection-and-joint-review) limits active jobs and buffers and binds each group to all source versions and prior targets, including absence.

## Exchange

Use `job.template()` for manual entry and the German rows of `job.prompt(glossary=None)` for context. For an external chat copy only the decoded prompt. Supply only editorial text in sources, context, hints and glossary. The export excludes locations, saved translations, decisions and unselected rows. Check free text for private information before copying.

Both exports and the reply use UTF-8 JSON bytes without BOM, at most 16 MiB each. Objects are closed, every field required. Model string, variable and form rules apply. Only the template contains blank strings. Split oversized groups. No Markdown fences in replies.

| Object | Fields |
| --- | --- |
| Request | `format` = i18n-request/v1, `instruction` string, `forms` array of target categories, `glossary` string or null, `german` array, `reply` template |
| German item | Model source fields `key kind text context hint variables plural` with their original types and null rules |
| Template and response | `format` = i18n-reply/v1, `job` local ID, `locale` exact target language, `entries` array covering every selected key exactly once in any order |
| Entry | `key` string, `source` model version digest, `text` whole target string or exact target plural object. Fill each blank, preserving each declared UI placeholder once per sentence. |

## Decisions

1. Call `job.preview(stock, raw, origin="ai", edits=None)` with the complete reply. Use local origin `manual` for a hand-filled template. For one selected key, `raw, view = job.direct(stock, text)` gives the manual pair without any external exchange. Pass the existing target text to review it.
2. Inspect the returned key map. Each inventory row gains `suggestion`, `proposed_origin`, `after` (candidate target), `resulting_status` before optional review, `changed_forms` (sorted changed, removed or added categories, empty string for a scalar) and local decision tokens. To correct a valid suggestion pass `edits` mapping selected keys to complete replacement texts and preview again. Changed suggestions become manual. Identical current text keeps all bindings and origin. A deliberate rebind of identical stale text retains origin. Changes start unchecked. The previous illustration digest is retained and evaluated against the candidate wording. No illustration is approved here.
3. Build a local dictionary keyed by accepted IDs. Omit rejected or undecided keys. Each value has exactly the following fields. Tokens are local SHA-256 change detectors for the job, language, old row, suggestion and candidate, not credentials. Never derive decisions from a reply.

| Field | Explicit action |
| --- | --- |
| `accept` | Copy this preview's accept token for the exact candidate. |
| `confirm` | Null unless a token is shown. Copy that separate token only to authorize replacing reviewed manual work (including stale work) or rebinding unchanged stale text. |
| `review` | Null by default. Copy the separate review token only after checking this exact version. |

4. Call `job.apply(fresh_stock, raw, decisions, origin=..., edits=...)` with the same origin and edits. It rebuilds the preview for the entire job, checks decisions, preserves unrelated and retired rows, evaluates the full result and returns new validated target bytes. Stage in a new file. The caller owns concurrent file access after reading.

In PE, paste originals in any order, separated by a line containing only `---`. A malformed reply leaves other valid previews intact. Recheck corrections against the original. Discard decisions for changed results. Bulk acceptance skips protected work. Decide every row explicitly. The prospective text review never grants artwork approval. After a conflict compare the retained corrections against a freshly opened inventory. After an uncertain response reopen before taking any new action. Restart discards live jobs.

Invalid documents, duplicate fields, unexpected IDs, policy or version mismatches, malformed forms, invalid decisions and size violations raise ValueError with a field, key or parser location. Any selected source version or saved row change, including creation or review, invalidates the batch. Start a fresh selection on conflict. No partial result or input mutation.

## Paired motif exchange

Both tools request just the selected available German name or information for the bound ID. Use the same context, hints, job/template validation and decision rules above. Do not copy previous targets, marked neighbors, private evidence or paths. Inspect free prose before copying. Correct a suggestion manually or reject it. Neither reply nor import grants review.

The separate PW → PE file is UTF-8 JSON, at most 192 KiB. Reject duplicate or unknown members, invalid types, a second ID, missing sources and invalid model strings. The closed envelope has exactly these fields.

| Field | Value |
| --- | --- |
| `format` | `pw-english/v1` |
| `transfer` | Canonical lowercase random UUID v4 |
| `id` | One production ID valid in the language model |
| `fields` | One or both exact keys `puzzle.<id>.name`, `puzzle.<id>.info` |
| `digest` | Lowercase SHA-256 of UTF-8 JSON of the other members, recursively sorted keys, compact separators, non-ASCII characters unescaped |

Each field has exactly `de,version,text,origin,base`. German and proposed English are nonblank literal strings up to 16,384 Unicode characters, names one line up to 128 characters. Use the [model](I18N_MODEL.md) version for the corresponding extracted source including the motif title hint. Origin is `ai` or `manual`. Basis is the complete previous EN target row for that key, null for proven absence or the string `unknown` when unavailable. PW emits unknown without verified target knowledge. No auxiliary metadata, paths, credentials or internal evidence. The checksum detects damage and binds the receipt. It cannot authenticate an author or prove a review.

[PE intake](PUZZLE_EDITOR.md#private-intake-and-release-selection) shows former and current sources, public and private targets and incoming text. Clarify an unknown or changed basis explicitly. Keep or accept each field separately, confirm protected handwork and unchanged stale rebinding individually. Cancellation before apply has no write. Changed text starts unchecked. Reopen the exact file after interruption and keep the [PW original](PRODUCTION_WORKSPACE.md#private-state-and-identity) until receipt or explicit cancellation.

## Executable example

Run from the repository root with Python 3.11+. This simulated exchange uses only temporary files.

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import i18n_edit as edit, i18n_model as m

policy = dict(locale="ja", forms=["other"])
page = m.ui("ui.demo.page", "Blatt {number}", "Page", variables=["number"],
            location="local-only.gd", hint="Short")
title = m.title("help", "Hilfe")
with TemporaryDirectory() as folder:
    root = Path(folder)
    (root / "de.json").write_bytes(m.encode([page, title], locale="de"))
    (root / "empty.json").write_bytes(m.encode([], **policy))

    def read(name):
        return edit.Stock((root / "de.json").read_bytes(), (root / name).read_bytes(), **policy)

    empty = read("empty.json")
    hand, = empty.groups(key=title["key"])
    raw, view = hand.direct(empty, "ヘルプ")
    decision = {title["key"]: dict(accept=view[title["key"]]["accept"], confirm=None, review=None)}
    (root / "draft.json").write_bytes(hand.apply(empty, raw, decision, origin="manual"))
    job, = read("draft.json").groups(missing=True)
    (root / "template.json").write_bytes(job.template())
    prompt = job.prompt("Blatt = ページ").decode()
    print(prompt)
    assert all(x not in prompt for x in ("local-only.gd", "ヘルプ", "ui.title.help"))
    reply = json.loads(prompt)["reply"]
    assert reply == json.loads((root / "template.json").read_bytes())
    for text in ("ページ", "{number}ページ"):
        reply["entries"][0]["text"] = text
        raw = json.dumps(reply, ensure_ascii=False).encode()
        try:
            view = job.preview(read("draft.json"), raw)
        except ValueError as error:
            assert text == "ページ" and "placeholder" in str(error)
            print(error)
            continue
        assert text == "{number}ページ"
        key = page["key"]
        print(view[key]["target"], view[key]["after"])
        choices = {key: dict(accept=view[key]["accept"], confirm=None, review=None)}
        result = job.apply(read("draft.json"), raw, choices)
        with (root / "next.json").open("xb") as output:
            output.write(result)
    rows, retired = read("next.json").inventory()
    assert rows[key]["target"]["origin"] == "ai" and rows[key]["status"]["unchecked"]
    assert rows[title["key"]]["target"]["text"] == "ヘルプ" and not retired
assert not root.exists()
```
