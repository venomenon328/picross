"""Extract the German catalog, category names, language choice and illustrated headings offline."""
import argparse
import json
from pathlib import Path
import re

if __package__:
    from . import i18n_model as model
    from .puzzle_production import categories
else:
    import i18n_model as model
    from puzzle_production import categories

CATALOG = "game/ui/catalog_text.gd"
LANGUAGE = "game/ui/language_choice.gd"
TITLES = "game/ui/view_title.gd"
MANIFEST = "game/art/drawing/view_titles/manifest.json"
ART = {"catalog": "catalog.png", "help": "help.png", "settings": "settings.png"}
FILTERS = {"all": "filter.all", "open": "filter.open", "new": "status.new",
           "started": "status.started", "solved": "status.solved"}
CONTEXT = {
    "status.new": "New attempt, card and filter",
    "status.started": "Started attempt, card and filter",
    "status.solved": "Solved puzzle, card and filter",
    "status.invalid": "Invalid saved state on a puzzle card",
    "filter.all": "Show all puzzles",
    "filter.open": "Show unsolved puzzles",
    "action.play": "Start a puzzle from its card",
    "action.resume": "Continue an attempt from its card",
    "action.view": "View a completed puzzle",
    "action.blocked": "Opening this puzzle is disabled",
    "sheet": "Puzzle sheet label",
}


LANGUAGE_METADATA = {
    "language.label": ("Settings language selector", "Short field label.", []),
    "language.accessible": ("Accessible name of the language selector",
                            "Keep concise. {name} is the unchanged language endonym.", ["name"]),
    "language.pending": ("Saving the language preference", "Brief progress message.", []),
    "language.error": ("Saving the language preference failed", "Short error message.", []),
    "language.retry": ("Retry saving the language preference", "Short button label.", []),
}


def _read(root, path):
    try:
        if path == categories.PATH:
            return categories.source_bytes(root / path).decode("utf-8")
        return (root / path).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise ValueError(f"{path}: {error}") from error


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


# Consume complete declarations. Never search ahead for the next usable pair.
_HEADER = re.compile(r'^const[ \t]+(\w+)[ \t]*:?=[ \t]*\{\s*', re.M)
_PAIR = re.compile(r'"([^"\\\n]*)"\s*:\s*"([^"\\\n]*)"\s*([,}])\s*')


def _dictionary(source, path, name):
    where = f"{path}:{name}"
    if '"' * 3 in source or "'" * 3 in source or "\\\n" in source:
        raise ValueError(f"{where}: multiline literals and line continuations unsupported")
    matches = list(re.finditer(rf"^[ \t]*const[ \t]+{name}\b", source, re.M))
    if len(matches) != 1:
        raise ValueError(f"{where}: expected one declaration, found {len(matches)}")
    header = _HEADER.match(source, matches[0].start())
    if not header:
        raise ValueError(f"{where}: unsupported declaration")
    pos = header.end()
    pairs = []
    while not source.startswith("}", pos):
        match = _PAIR.match(source, pos)
        if not match:
            raise ValueError(f"{where} line {source.count(chr(10), 0, pos) + 1}: expected literal pair")
        key, value, separator = match.groups()
        pairs.append((key, value))
        if separator == "}":
            pos = match.end(3) - 1
            break
        pos = match.end()
    if not re.match(r"}[ \t]*(?:#[^\n]*)?(?:\n|$)", source[pos:]):
        raise ValueError(f"{where}: unsupported dictionary suffix")
    try:
        return _unique(pairs)
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from error


def _catalog(source):
    words = _dictionary(source, CATALOG, "DE")
    filters = _dictionary(source, CATALOG, "FILTER_KEYS")
    for key in sorted(filters.keys() | FILTERS.keys()):
        if key not in filters or filters[key] != FILTERS.get(key) or filters[key] not in words:
            raise ValueError(f"{CATALOG}:FILTER_KEYS[{key}] invalid reference {filters.get(key)!r}")
    metadata = {
        key: (context, "Short label for a catalog card or filter.", [])
        for key, context in CONTEXT.items()
    }
    metadata["sheet"] = (CONTEXT["sheet"], "Keep short. {number} is the already formatted sheet number.",
                         ["number"])
    yield from _ui(words, CATALOG, "ui.catalog.", metadata)


def _ui(words, path, prefix, metadata):
    for key in sorted(words.keys() | metadata.keys()):
        location = f"{path}:DE[{key}]"
        if key not in words:
            raise ValueError(f"{location}: missing text")
        if key not in metadata:
            raise ValueError(f"{location}: missing translation metadata")
        context, hint, variables = metadata[key]
        try:
            yield model.ui(prefix + key, words[key], context, location=location,
                           hint=hint, variables=variables)
        except ValueError as error:
            raise ValueError(f"{location}: {error}") from error


def _titles(source, manifest):
    titles = _dictionary(source, TITLES, "TITLES")
    if titles.keys() != ART.keys():
        raise ValueError(f"{TITLES}:TITLES missing or unknown roles {sorted(titles.keys() ^ ART.keys())}")
    try:
        data = json.loads(manifest, object_pairs_hook=_unique)
        if not isinstance(data, dict) or data.get("format") != "picross-view-title-art-v1":
            raise ValueError("unexpected title manifest format")
        if not isinstance(data.get("assets"), list):
            raise ValueError("expected assets array")
        assets = {}
        for index, asset in enumerate(data["assets"]):
            file = asset.get("file") if isinstance(asset, dict) else None
            if file not in ART.values() or file in assets:
                raise ValueError(f"assets[{index}]: unknown or duplicate file {file!r}")
            assets[file] = asset
        for role, file in ART.items():
            if file not in assets:
                raise ValueError(f"missing asset for {role}")
            asset = assets[file]
            if asset.get("role", role) != role or asset.get("title") != titles[role]:
                raise ValueError(f"{file}: inconsistent with {TITLES}:TITLES[{role}]")
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{MANIFEST}: {error}") from error
    for role, text in titles.items():
        location = f"{TITLES}:TITLES[{role}]"
        try:
            yield dict(model.title(role, text), location=location, hint="Short heading for title artwork")
        except ValueError as error:
            raise ValueError(f"{location}: {error}") from error


def _categories(source):
    data = categories.validate(json.loads(source, object_pairs_hook=_unique))
    for entry in data["categories"]:
        identifier = entry["id"]
        yield dict(model.category(identifier, entry["name"]),
                   location=f"{categories.PATH}:categories[id={identifier}].name",
                   context="Puzzle category in the catalog and its filter",
                   hint="Keep the category label short.")


def extract(root, *, read=_read):
    rows = list(_catalog(read(root, CATALOG)))
    rows.extend(_titles(read(root, TITLES), read(root, MANIFEST)))
    language = _dictionary(read(root, LANGUAGE), LANGUAGE, "DE")
    rows.extend(_ui(language, LANGUAGE, "ui.settings.", LANGUAGE_METADATA))
    try:
        rows.extend(_categories(read(root, categories.PATH)))
    except (ValueError, RecursionError, OSError) as error:
        raise ValueError(f"{categories.PATH}: {error}") from error
    return sorted(rows, key=lambda row: row["key"])


def export(root, destination):
    rows = extract(root)
    raw = model.encode(rows, locale="de")
    output = destination.open("xb")
    try:
        with output:
            output.write(raw)
    except OSError:
        destination.unlink()
        raise
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new UTF-8 JSON file")
    args = parser.parse_args()
    try:
        count = export(Path(__file__).resolve().parents[1], args.destination)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(f"German partial export (CatalogText.DE, categories, LanguageChoice.DE and illustrated TITLES): {count} entries")


if __name__ == "__main__":
    main()
