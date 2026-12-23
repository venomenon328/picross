# Offline translation model

[Python API](../../tools/i18n_model.py) for German source exchange, one target language and read-only review status. Python 3.11+ standard library. The [package decision](https://github.com/venomenon328/picross/issues/1166#issuecomment-7735113871) covers the codec only.
See [Offline translation editing](I18N_EDIT.md) for selection, exchange and explicit decisions.

## Minimal example

Run from the repository root with Python. All examples use synthetic data.

```python
from tools import i18n_model as m

policy = dict(locale="ja", forms=["other"])
page = m.ui("ui.catalog.sheet", "Seite {number}", "Page label", variables=["number"])
name, info = m.puzzle("pz-demo", "Kō", "Ein Absatz.\n\nNoch einer.")
de = m.decode(m.encode([page, name, info], locale="de"), locale="de")
entry = m.translation(page, "{number}ページ", "manual", reviewed=True, **policy)
data = m.encode([entry], **policy)
saved = m.decode(data, **policy)
states, retired = m.evaluate(de, saved, **policy)
assert states[page["key"]]["ready"] and states[info["key"]]["missing"]
assert not retired and m.encode(saved, **policy) == data
```

Other constructors and an explicit plural contract

```python
heading = m.title("help", "Anleitung")
label = m.category("demo", "Beispiel")
count = m.ui("ui.demo.items", {"one": "{n} Teil", "other": "{n} Teile"},
             "Total items", location="example.gd", hint="Short", variables=["n"], plural="n")
draft = m.translation(count, {"other": "{n}個"}, "ai", **policy)
```

## Ownership and handoff

| Kind | Stable key | German source |
| --- | --- | --- |
| ui | `ui.<area>.<short key>` | Caller supplies whole UI strings. Prefix every [CatalogText.DE](../../game/ui/catalog_text.gd) key with `ui.catalog.` verbatim. Prefix [LanguageChoice.DE](../../game/ui/language_choice.gd) keys with `ui.settings.` verbatim. Prefix [SettingsText.DE](../../game/ui/settings_text.gd) keys with `ui.options.`. Prefix [HelpText.DE](../../game/ui/help_text.gd) keys with `ui.help.`. Keep shared status/filter entries shared. Pass the already formatted sheet number as `{number}` later. |
| title | `ui.title.<role>` | [Page headings](../../game/ui/view_title.gd) by explicit role catalog, help or settings |
| category | `category.<id>.name` | [Category names](../../content/categories.json) by stable ID, independent of order |
| name, info | `puzzle.<id>.name`, `puzzle.<id>.info` | [Leading record](../production/PUZZLE_INTEGRATION_SINGLE_PATH.md#2-current-content-as-the-only-stock-authority) under `content/puzzles/<id>.json` |

Keep technical IDs unchanged. Never derive them from display text, paths, positions, save slots or revisions. Generate German exchange data from the owners on demand. Keep research, prompts, approvals and private data outside both formats.

[Stock intake](MOTIF_INFO.md#registered-stock) supplies the v2 player text through `puzzle`. A v1 record or changed review context yields a null info row. The name and info have independent versions. Changing only evidence preserves translation review. Retain stale translations for comparison. German publication is independent of target readiness.

Keep one public UTF-8 target per language at `content/i18n/<locale>.json`. [English](../../content/i18n/en.json) covers the catalogue, category names, language selector, player help, display and puzzle settings, book navigation, account messages, play, motif names, browser shell and illustrated titles. Keep partial PE drafts outside the repository. Project only current, reviewed player text with German fallback. Preserve the earned reveal boundary for names, info, images and indirect access including search and accessibility. No files are installed or projected by this API.

## Wire contract

Both formats use closed JSON objects. Every listed field is required. Only explicitly nullable fields accept null. Duplicate fields or entry keys are errors. Input is UTF-8 bytes without BOM, at most 16 MiB per document. Output preserves array order and exact strings, sorts object keys and adds one final LF. Whitespace outside strings has no meaning.

| Object | Exact fields |
| --- | --- |
| Envelope | `format` = `i18n-source/v1` for `de` or `i18n-target/v1` for one target, `locale` string, `entries` array of 0–50000 rows |
| Both row types | `key`, `kind` strings as above, `text` string or plural object, `variables` array, `plural` selector string or null |
| Source only | `context` semantic description, `location` reference string or null, `hint` usage or brevity string or null, `role` exact title role or null for all other kinds. Only source info may have null text. |
| Target only | `source` German version digest, `origin` = `manual` or `ai`, `review` review digest or null, `image` illustration digest or null (mandatory null outside titles) |

- Strings have 1–16384 Unicode scalar values, contain non-whitespace and exclude C0 controls except tab and LF. For player help chapter tabs (`ui.help.*.tab`), reject both LF and tab with the key before accepting edits or exporting. No trimming or normalization. Digests are 64 lowercase hex characters.
- Target locale syntax is `[a-z]{2,3}(-[A-Z][a-z]{3})?(-[A-Z]{2}|-[0-9]{3})?` excluding German and its variants. This is a syntactic subset without registry lookup. Pass the expected locale independently. For targets always supply the language's required `forms` as a list or tuple of unique categories from zero, one, two, few, many, other including other. German uses one and other with no policy argument.
- UI key segments after `ui.` match `[a-z][a-z0-9_-]*` with at least two segments. Area title is reserved. Category IDs match `[a-z0-9][a-z0-9-]{0,63}`, puzzle IDs `pz-[a-z0-9][a-z0-9-]{0,59}`.
- Motif names are single-line literals of 1–128 characters without C0, DEL, C1 or Unicode line and paragraph separators. Extract both rows from `puzzle`. Keep the info row exactly as generated. The ID and exact name bind its review independently of category, visibility and order. Only UI messages interpret braces. Declare 0–32 distinct names matching `[A-Za-z_][A-Za-z_0-9]{0,63}`. Each whole sentence must use each `{name}` exactly once in any order, with no other braces. A non-null selector names a declared variable and requires an object mapping exactly the language's categories to sentences. Otherwise use a single string. Literal kinds use an empty array and null selector. Target rows retain the variable and selector contract of their bound version so stale and retired rows remain readable.

## Versions and review

Hash the compact UTF-8 JSON value with SHA-256 using Python `json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))` without final LF. For `version(row)` hash the source row with variables sorted and location omitted. All remaining fields count, including nulls, semantic context, hints, exact paragraphs, forms and role. Keep paths in location and timestamps, ordering and asset revisions out of the row. Missing prose has no version.

`translation` binds a new target to the supplied source. The boolean flags `reviewed` and `illustrated` default to false. Set them only for an intentional review or confirmed title illustration. Review binds the array `[locale,key,source,origin,text]`, illustration binds `[locale,key,text]` using the same hash. These are change detectors, not signatures. An old digest cannot approve edited text. Preserve existing rows when sources change. Never regenerate their bindings on load.

`evaluate` returns a map by current key and a sorted list of retired target keys. Retain all rows in the language file for possible return under the same ID.

- `missing_source` flags absent German prose. `missing` means a source exists without a target. Identical names are allowed.
- `stale` means a stored source digest differs from the current version (including disappearance). Independently, `unchecked` marks a target without a matching review. `text_ready` needs a present source and current, reviewed translation.
- `image` is null outside titles, otherwise missing, stale or current according to the supplied illustration binding. For titles the codec leaves `ready` false. Only the checkout-aware PE and projection can establish readiness from current reviewed text, a current binding and the matching verified original.

Use lists of rows. Decode and encode validate the individual document. Evaluate both together to check current contracts before any replacement. Invalid inputs raise `ValueError` with field, row or parser location. No operation repairs data, writes files or modifies the input. Callers must stage successful results before replacing any existing file.

<a id="offline-catalog-preview"></a>

## Offline previews

Use [i18n_preview](../../tools/i18n_preview.py) from the checkout root with Python 3.11+. Save the English partial draft in the PE, then copy its `catalog-translations/draft-en.json` from the PE state directory to a private directory outside the checkout. For example, with the copy in the parent directory and a fresh output name, run

```sh
python -m tools.i18n_preview ../draft-en.json ../preview.json --locale en --forms one other
python -m tools.i18n_preview ../draft-en.json ../language.json --locale en --forms one other --scope language
python -m tools.i18n_preview ../draft-en.json ../categories.json --locale en --forms one other --scope categories
python -m tools.i18n_preview ../draft-en.json ../help.json --locale en --forms one other --scope help
python -m tools.i18n_preview ../draft-en.json ../settings.json --locale en --forms one other --scope settings
python -m tools.i18n_preview ../draft-en.json ../account.json --locale en --forms one other --scope account
python -m tools.i18n_preview ../draft-en.json ../titles.json --locale en --forms one other --scope titles
python -m tools.i18n_preview ../draft-en.json ../play.json --locale en --forms one other --scope play
python -m tools.i18n_preview ../draft-en.json ../names.json --locale en --forms one other --scope names
```

The Python equivalent is `report = export(Path("../draft-en.json"), Path("../preview.json"), locale="en", forms=["one", "other"])` with `export` from `tools.i18n_preview` and `Path` from `pathlib`. Add `scope="language"` for the second output or `scope="categories"` for the third, each with a fresh destination. Supply the expected target policy independently. Form order is immaterial. English requires exactly one and other.

- Input is a UTF-8 PE copy. A current [v2 envelope](PUZZLE_EDITOR.md#translation-reconciliation) (`picross-pe-translation-draft-v2`, at most 2 × 16 MiB + 50,000 × 256 + 1024 bytes) is reconciled with this checkout's `content/i18n/<locale>.json` first; unresolved or conflicting keys contribute only the public row, so undecided private wording never reaches an output. The command neither reads nor writes the [publication proof](PUZZLE_EDITOR.md#publication-proof) and publishes nothing. An older v1 copy (at most 16 MiB plus 1024 bytes with exactly `format` = `picross-pe-catalog-titles-v1`, `forms` and `target`) is read as before. Duplicate keys, malformed rows and policy mismatches fail. The [extractor](../../tools/i18n_sources.py) reads current German sources on every call. A preview is a read path and never a publication.
- All preview outputs are compact sorted UTF-8 JSON with final LF and exactly `format`, `locale` and `overrides`. Only current, reviewed translations in the selected area qualify. Strings retain Unicode and placeholders. An empty map is valid.
- Default `catalog` uses `picross-catalog-preview/v1` and removes `ui.catalog.` from catalog keys. Shared status and filter labels appear once. Keep scalar values such as `"sheet": "Sheet {number}"` unchanged. The plural keys `best`, `summary`, `save.more`, `filter.matches` and `filter.relax.*` carry the complete target form object. For example, `"best": {"one":"Best: {count} star out of 3","other":"Best: {count} stars out of 3"}`. The English reader selects by count and rejects a bad form set as one entry. Older scalar-only previews still work. Missing overrides fall back to German.
- `language` uses `picross-language-preview/v1`. Select `ui.settings.language.*` and remove only `ui.settings.`. Require exactly one movable `{name}` in `language.accessible` and no other placeholders in this scope.
- `settings` uses `picross-settings-preview/v1`. Strip only `ui.options.`. The desktop and minimum sizes take `{width}` and `{height}`. Both forms of `display.countdown` take `{count}`. The selector belongs exclusively to `language`. The [web shell](../operations/WEB_HOSTING.md#language-persistence) uses `web.*` from this same projection.
- `info` uses the same projection in previews and player builds. Run `python -m tools.i18n_preview ../de.json --scope info --locale de` for German and `python -m tools.i18n_preview ../draft-en.json ../en.json --scope info --locale en --forms one other` for a PE copy. Both emit canonical UTF-8 JSON with final LF and exactly `format="picross-info-preview/v1",locale,overrides`. Each bare ID maps to `{source,text}` with the German model version and full literal prose. German includes all confirmed notes. Targets include only current reviewed translations. Use the matching target when its source equals the German version, otherwise German. Without that German ID return no text. The player loads German and the selected target for earned access. Display is deferred.
- `names` uses `picross-names-preview/v1`. Each bare puzzle ID maps to exactly `{source, text}`. After checking review, hash the full key `puzzle.<id>.name`, one LF and the exact German name as UTF-8 with SHA-256 (lowercase hex). This player binding in `source` lets the game reject an obsolete row after German maintenance without reading editorial data. Compare against the earned name from the current session. A mismatch or invalid literal affects only that ID. Keep old translations in editorial storage. Puzzle publication needs no translation update.
- `play` uses `picross-play-preview/v1`. Strip `ui.play.` for resume, worksheet, recovery and completion. Project both forms together for remaining uses, marked errors and star ratings. Supply the padded sheet number and dimensions separately. Insert earned names as literal values only where already visible.
- `account` uses `picross-account-preview/v1`. Strip `ui.account.` from the scalar messages. The book substitutes names and translated status or recovery fragments only at display time. Check placeholders against the German message before substitution.
- `categories` uses `picross-categories-preview/v1`. Each override maps the bare category ID to its literal translation. Strip only the leading `category.` and trailing `.name`. There is no ordering field. In isolated game tests pass the bytes as `category_sources[locale]` alongside `catalog_sources[locale]`. Only known IDs can override names. Braces are literal, even when a name is substituted into the menu caption.
- `help` uses `picross-help-preview/v1`. Strip `ui.help.` from scalar overrides. The image role `ui.title.help` stays in the title report.
- Use an existing external directory supporting hard links. The exporter links the completed temporary file exclusively and leaves existing files intact. Errors raise ValueError or an I/O error (CLI exits nonzero).
- The separate report (CLI stdout) lists full keys and reasons under `included` and `omitted`, their `counts`, target keys absent from the full extract under `retired`, and `titles` with text readiness, reasons and image binding. Active UI and category keys outside the selection count as omitted with reason `outside_scope`. A current digest says nothing about image file availability. Only the titles scope includes title overrides.
- `titles` uses `picross-titles-preview/v1`. Strip `ui.title.` and emit each current reviewed role as `{text, sha256}`. The digest is null for a label fallback. The report separates German and target wording (`german` and `artwork`, each with requested text, stock wording, match and file status), translation review, illustration binding and final target readiness. No translation supplies a path. See [file checks](I18N_EDIT.md) and [book fallback](../game/VIEW_TITLE_ART.md).

### Bundled text

[PE language management](PUZZLE_EDITOR.md#language-management) adds further
locales through [extra-languages.json](../../game/data/extra-languages.json),
a sorted unique array of target IDs (UTF-8, at most 16384 bytes) excluding
the built-in locales and the British alias. Missing list means no additions.
Use one and other. Register each target with all nine scope files in one PR.
The builder creates the corresponding info resource per extra locale during
export. Missing messages use German. Registration is independent of draft
creation. A language may be partially implemented.

The player uses `en-GB` for British English (default) and `en-US` for American English.
The existing PE/PW code `en`, draft names, verified source bindings and `-en.json`
resources remain the British edition. The game maps that edition at load time.
[US English](../../content/i18n/en-US.json) is a separate target with independent
reviews and `-en-US.json` projections. Rebuild with the exact target locale and
the same two plural categories. The English editions share Help and Settings
artwork. Use `python -m tools.i18n_audit --locale en-US` for the American edition.

### Italian and Brazilian Portuguese

Use *tu* in Italian and *você* in Brazilian Portuguese. Distinguish *indizi*
and *pistas* (number clues) from *aiuti* and *ajudas* (optional assistance).
Use *rompicapo* and *nonograma* for individual puzzles. In the integer counts
used by the player, Italian uses one for 1, Brazilian Portuguese for 0 and 1.
German fallback messages keep German agreement. Both editions use the shared
motif note fallback until the corresponding translation has been reviewed.

### English editorial conventions

For lists of three or more items, use the Oxford comma in American English
(“tomatoes, peppers, and potatoes”). In British English normally omit it
(“tomatoes, peppers and potatoes”). Keep punctuation needed for clarity.
Use metric measurements in both editions without conversions. Preserve
diacritics in names. In US prose, put periods and commas inside closing
quotation marks. In British motif notes, use single quotation marks and
place punctuation outside unless it belongs to the quoted text. Use double
quotation marks for UI labels in help. Keep controls and help consistent.

### Spanish editorial conventions (es-ES)

Use familiar names in Spain, including established Spanish names for landmarks
and species. Preserve culturally specific terms and their diacritics (Fūrin,
Torii, Jebena). Explain unfamiliar terms in the motif note when needed.
Use sentence case for common names and respect proper names and brands.
Use metric units, decimal commas, a space before %, Spanish punctuation
and «comillas» in prose. Normally omit the comma before the last y in a list.

Address the player as tú. Use puzle for one puzzle, nonograma for the genre,
hoja for the puzzle sheet, página for book navigation, pistas for the number
clues and ayudas for optional assistance. Use Ajustes and Ayuda in the game
and Guía del juego for the separate guide. Distinguish comparing data,
recovering a profile and synchronising progress. Say what happens to the best
result when restarting or deleting progress.

### French editorial conventions (fr-FR)

Address the player as *tu* consistently. Use the infinitive for action labels.
Use *grille* for a single puzzle, *nonogramme* for the genre, *feuille* for the
numbered puzzle sheet, *page* for book navigation, *indices* for number clues
and *aide* for optional assistance. Use *Meilleur résultat* for the best rating,
*Recommencer* for a new attempt that keeps it, and *Effacer la progression*
when erasing the attempt and rating. Distinguish restoring from a backup,
recreating the backup, comparing protected data, restoring a profile and
synchronising progress. Explain the actual consequence and available action
without losing the distinctions between recovery states.

Use idiomatic names established in France for species and geographical names.
Keep culturally specific names and their diacritics (Fūrin, Torii, Jebena).
Use sentence case for foreign common names (Bánh mì, Halo-halo, Nasi lemak,
Sepak takraw) while preserving proper names, brands and established exceptions.
Keep the ampersand in compact category labels. Use metric units and decimal
commas, typographic apostrophes, French quotation marks with nonbreaking
spaces (U+00A0), a nonbreaking space before the colon and percent sign, a
narrow nonbreaking space (U+202F) before question and exclamation marks and
semicolons, and an ellipsis directly after the word. The normal UI font uses
Plex Sans as its bundled fallback for the narrow nonbreaking space.

### Danish editorial conventions (da-DK)

[Danish](../../content/i18n/da-DK.json) is a registered addition with `one` and
`other` and covers all current German texts including motif notes. Write
Rigsdansk following Retskrivningsordbogen. Address the player as du and use
imperatives on buttons. Use opgave for one puzzle, nonogram for the genre, ark
for the puzzle sheet, side for book pages, ledetal for the number clues and
hjælp for optional assistance. Use felt and gitter for cells and the grid,
sikkerhedskopi for backups and gendanne, nulstille and synkronisere for
restoring, resetting and syncing. Use Indstillinger and Hjælp in the game and
Vejledning for the separate guide. Use sentence case, the established Danish
names of species and landmarks, »guillemets« in prose, metric units, decimal
commas and a space before %. Put a comma before subordinate clauses
(startkomma) consistently. Use lagring for saving errors and states. Until
title artwork is delivered, the Danish titles show as text labels. Use
`python -m tools.i18n_audit --locale da-DK --forms one other`.

### Ukrainian editorial conventions (uk-UA)

[Ukrainian](../../content/i18n/uk-UA.json) is a registered addition with `one`
and `other` and covers all current German texts including motif notes. Write
standard Ukrainian following the 2019 orthography, without Russianisms. Address
the player as ти. Use головоломка for one puzzle, японський кросворд for the
genre, аркуш for the puzzle sheet, сторінка for book pages, числа for the
number clues and підказки for optional assistance. Use клітинка and сітка for
cells and the grid, резервна копія for backups and відновити, скинути and
синхронізувати for restoring, resetting and syncing. Use Налаштування and
Довідка in the game. Ukrainian needs more plural categories than the player
supports, so every counted text is worded count-neutrally (for example
«Знайдено: {count}») and both forms may be identical. Use sentence case, the
typographic apostrophe ’, «ялинки» quotation marks, an ellipsis directly after
the word, metric units, decimal commas and a no-break space before units and
%. Normal text uses Pangolin. The display faces Bakso, Fraunces and Dancing
Script have no Cyrillic and draw it with the bundled handwritten Pangolin, while
their Latin punctuation gaps stay on Plex Sans. Until title artwork is
delivered, the Ukrainian titles show as handwritten text labels. Use `python -m tools.i18n_audit --locale uk-UA --forms one other`.

### European Portuguese editorial conventions (pt-PT)

[European Portuguese](../../content/i18n/pt-PT.json) is a registered addition
with `one` and `other` and covers all current German texts including motif
notes. It is an independent edition with its own reviews, adapted from the
Brazilian edition and checked against the German source; the two editions
never fall back to each other. Write the norm used in Portugal under the 1990
orthographic agreement (ação, ativo, atual, but facto, receção, contacto) with
European accentuation (ténis, António, económico). Address the player as tu,
use the infinitive on buttons and *a* + infinitive for progress (A guardar…),
with European clitic placement. Use nonograma for one puzzle and the genre,
folha for the puzzle sheet, página for book pages, pistas for the number clues
and ajudas for optional assistance. Use célula and grelha, guardar for saving,
cópia de segurança, ficheiro, ecrã and ecrã inteiro, separador, estado, repor,
iniciar sessão and utilizador. Use Definições and Ajuda in the game. Use the
names established in Portugal for places, species and dishes (Moscovo, Irão,
ananás, gelado), sentence case, «aspas angulares», metric units, decimal commas
and a no-break space before units. In the integer counts used by the player,
European Portuguese uses one only for 1. Until title artwork is delivered, the
European Portuguese titles show as text labels. Use
`python -m tools.i18n_audit --locale pt-PT --forms one other`.

### Other installed languages

[Spanish](../../content/i18n/es-ES.json) (`es-ES`) is a further installed target
with `-es-ES.json` projections and the same two plural categories `one` and
`other`. It is incomplete: missing rows fall back to German one by one, and
untranslated titles keep the German artwork. A private PE draft with other
plural categories must be recreated with `one` and `other` before release. Use
`python -m tools.i18n_audit --locale es-ES --forms one other`.

For a reviewed change, transfer only the intended target rows with their source and review bindings to the public target. Preserve unrelated entries. For scopes other than `info`, regenerate affected English resources with the same projection used for offline review. For example, after a reviewed settings or browser text change run

```python
from pathlib import Path
from tools.i18n_preview import project
target = Path("content/i18n/en.json").read_bytes()
data, report = project(target, locale="en", forms=["one", "other"], scope="settings")
assert all(reason == ["outside_scope"] for reason in report["omitted"].values())
Path("game/data/i18n-settings-en.json").write_bytes(data)
```

### Building and checking earned info

Before Godot import, the [builder](../../tools/i18n_info.py) reads every registered record, including hidden puzzles, checks the registry projection and review context against the current categories, and projects every installed public target. It creates `data/i18n-info-de.json`, `data/i18n-info-en.json`, `data/i18n-info-en-US.json` and `data/i18n-info-es-ES.json` only in the isolated game. Never check these files in. Missing, stale, unchecked and retired translations stay in the target and are omitted from the target projections. An empty set is valid. Invalid input structure, contradictory records or missing or different bytes in either exported PCK fail the build. Synthetic test catalogs use their own empty projections.

For a local comparison run `python -m tools.i18n_audit --pack path/to/index.pck` or supply `picross-p1.pck` from the same stock. `info.packed` reports byte counts and SHA-256 after exact comparison. A broken pack or a mismatch is an input error (exit 2). Editorial coverage and fallback remain separate from this check. Exit 1 with matching packed bytes means the editorial audit still has gaps. Builders require byte agreement regardless of coverage.

Run `python -m tools.i18n_audit` from the repository root for the public English comparison. For another versioned target supply `--locale` and `--forms`. The info audit reports German coverage, fallback keys and both preview SHA-256 values. Missing German notes keep coverage open. No installed info file is required. The read-only report compares current keys with their target and all projected bytes with the build inputs. It lists missing, stale, unchecked, retired, unmapped and multiply assigned keys, title problems by language, unexpected and differing files. Retired entries remain available for reuse. Active gaps, bad artwork or mismatched files give a nonzero exit. This is an editorial check on demand. Publishing German puzzle changes remains independent. Check the actual display paths, artwork and wording separately.

[LocalText](../../game/ui/local_text.gd) maps each installed scope and exact locale to a fixed player file. Both exports include `data/*.json`. At startup, before configuring the selector, and on every language change replace all ten sets of overrides. Isolated tests can supply bytes in `catalog_sources`, `category_sources`, `language_sources`, `settings_sources`, `account_sources`, `play_sources`, `name_sources`, `title_sources`, `help_sources` and `info_sources` by locale. An explicit entry always replaces the file, even when empty or corrupt.

Reject malformed UTF-8, duplicate JSON keys, invalid envelopes and mismatched formats or locales for that source alone. Ignore unknown keys. Fall back to German per invalid or missing message, including both forms when either is invalid. The player reads no PE state. The [player release list](../../game/model/language_preference.gd) enables German, both English editions, Spanish and registered additions in both builds. The [web shell](../operations/WEB_HOSTING.md#language-persistence) reads the same list for startup. Editing or projecting a target cannot change availability.

Keep private draft previews outside version control. The offline preview command neither installs resources nor releases a language. Loading, switching and refreshing visible text in the game require separate integration tests.
