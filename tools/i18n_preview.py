"""Export reviewed text and illustrated title overrides from a copy of a PE draft (v1 or v2)."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

if __package__:
    from . import i18n_model as model, i18n_sources as sources
else:
    import i18n_model as model
    import i18n_sources as sources

ROOT = Path(__file__).resolve().parents[1]
# Installed player bundles. The player selects only one and other.
INSTALLED = ("en", "en-US", "es-ES")
EXTRA = "game/data/extra-languages.json"


def extra_languages(root):
    return extra_in_game(root / "game")


def extra_in_game(game):
    raw = sources.catalog_io.read(game, EXTRA.removeprefix("game/"), 16384, missing=True)
    ids = json.loads(raw.decode("utf-8")) if raw is not None else []
    if not isinstance(ids, list):
        raise ValueError("Expected a list of additional player languages")
    for code in ids:
        model._policy(code, ["one", "other"])
    if ids != sorted(set(ids)) or set(ids).intersection((*INSTALLED, "en-GB")):
        raise ValueError("Duplicate or reserved player language")
    return ids


# Selection prefix, prefix and suffix to strip, wire format.
SCOPES = {
    "names": ("puzzle.", "puzzle.", ".name", "picross-names-preview/v1"),
    "play": ("ui.play.", "ui.play.", "", "picross-play-preview/v1"),
    "titles": ("ui.title.", "ui.title.", "", "picross-titles-preview/v1"),
    "account": ("ui.account.", "ui.account.", "", "picross-account-preview/v1"),
    "settings": ("ui.options.", "ui.options.", "", "picross-settings-preview/v1"),
    "help": ("ui.help.", "ui.help.", "", "picross-help-preview/v1"),
    "catalog": ("ui.catalog.", "ui.catalog.", "", "picross-catalog-preview/v1"),
    "language": ("ui.settings.language.", "ui.settings.", "", "picross-language-preview/v1"),
    "categories": ("category.", "category.", ".name", "picross-categories-preview/v1"),
}
# SCOPES are source-tree resources. The info pair is generated at build time.
PREVIEWS = {**SCOPES, "info": ("puzzle.", "puzzle.", ".info", "picross-info-preview/v1")}
LIMIT = model.LIMIT + 1024
DRAFT_V2 = "picross-pe-translation-draft-v2"
# Two complete rows per key plus bounded per-entry overhead (see PE translation_draft).
V2_LIMIT = 2 * model.LIMIT + 50000 * 256 + 1024


def _effective(doc, locale, forms):
    """Resolved effective rows of a v2 copy against this checkout's public target.

    Unresolved or conflicting keys contribute only the public row: undecided
    private wording never reaches an export. Nothing here publishes anything.
    """
    from tools.puzzle_editor import translation_draft as drafts

    draft = drafts.parse(doc, locale)
    model._policy(locale, forms)
    if set(forms) != set(draft.forms):
        raise ValueError("forms: draft differs from expected categories")
    public_raw = sources.catalog_io.read(ROOT, f"content/i18n/{locale}.json", model.LIMIT, missing=True)
    public = model.decode(public_raw, locale=locale, forms=["one", "other"]) if public_raw is not None else []
    results, _ = drafts.effective(sources.extract(ROOT), public, draft, locale=locale)
    rows = [result.public if result.status in ("conflict", "unresolved") else result.effective
            for result in results.values()]
    return model.encode([row for row in rows if row is not None], locale=locale, forms=draft.forms)


def _decode(raw, locale, forms):
    if len(raw) > V2_LIMIT:
        raise ValueError(f"PE draft exceeds {V2_LIMIT} bytes")
    try:
        try:
            doc = json.loads(raw.decode("utf-8"), object_pairs_hook=sources._unique)
        except ValueError:
            if len(raw) > LIMIT:
                raise ValueError(f"PE draft exceeds {LIMIT} bytes") from None
            raise
        if isinstance(doc, dict) and doc.get("format") == DRAFT_V2:
            return _effective(doc, locale, forms)
        if len(raw) > LIMIT:
            raise ValueError(f"PE draft exceeds {LIMIT} bytes")
        model._fields(doc, "format forms target", "PE draft")
        if doc["format"] != "picross-pe-catalog-titles-v1":
            raise ValueError("format: expected partial PE catalog draft")
        model._policy(locale, forms)
        model._policy(locale, doc["forms"])
        if set(forms) != set(doc["forms"]):
            raise ValueError("forms: draft differs from expected categories")
        return model._bytes(doc["target"]) + b"\n"
    except RecursionError as error:
        raise ValueError("PE draft: excessive JSON nesting") from error


def _project(current, targets, locale, forms, scope, *, root=None):
    if scope not in PREVIEWS:
        raise ValueError(f"Unknown preview scope: {scope}")
    area, prefix, suffix, wire_format = PREVIEWS[scope]
    states, retired = model.evaluate(current, targets, locale=locale, forms=forms)
    texts = {row["key"]: row["text"] for row in targets}
    overrides, included, omitted, titles = {}, {}, {}, {}
    if any(row["kind"] == "title" for row in current):
        german = sources.title_stock(root or ROOT, "de")
        target = sources.title_stock(root or ROOT, locale)
    by_key = {row["key"]: row for row in current}
    for key, state in states.items():
        reasons = [flag for flag in ("missing_source", "missing", "stale", "unchecked") if state[flag]]
        if key.startswith("ui.title."):
            state = sources.title_status(state, by_key[key], texts.get(key), german, target)
            titles[key] = dict(text_ready=state["text_ready"], reasons=reasons, ready=state["ready"],
                               image_binding=state["image"], german=state["german"], artwork=state["artwork"])
            if scope != "titles":
                continue
        if not key.startswith(area) or not key.endswith(suffix):
            omitted[key] = ["outside_scope"]
        elif not state["text_ready"]:
            omitted[key] = reasons
        else:
            included[key] = "current_reviewed"
            value = texts[key]
            if scope == "names":
                binding = key + "\n" + by_key[key]["text"]
                value = dict(source=sha256(binding.encode()).hexdigest(), text=value)
            if scope == "info":
                value = dict(source=model.version(by_key[key]), text=value)
            if scope == "titles":
                value = dict(text=value, sha256=state["artwork"]["sha256"] if state["ready"] else None)
            overrides[key.removeprefix(prefix).removesuffix(suffix)] = value
    report = dict(included=included, omitted=omitted, titles=titles, retired=retired,
                  counts=dict(included=len(included), omitted=len(omitted)))
    preview = dict(format=wire_format, locale=locale, overrides=overrides)
    return model._bytes(preview) + b"\n", report


def german_info(current):
    """The offline fallback. A missing approval contributes no text."""
    texts = {row["key"].split(".")[1]: dict(source=model.version(row), text=row["text"])
             for row in current if row["kind"] == "info" and row["text"] is not None}
    return model._bytes(dict(format="picross-info-preview/v1", locale="de", overrides=texts)) + b"\n"


def project(target: bytes | None, *, locale: str, forms, scope: str):
    """Build the player resource and report from a versioned i18n-target/v1."""
    if scope == "info" and locale == "de":
        current = sources.extract(ROOT)
        return german_info(current), dict(missing_source=[r["key"] for r in current
                                                          if r["kind"] == "info" and r["text"] is None])
    rows = model.decode(target, locale=locale, forms=forms)
    if locale in (*INSTALLED, "en-GB") and set(forms) != {"one", "other"}:
        raise ValueError(f"forms: {locale} requires one and other")
    return _project(sources.extract(ROOT), rows, locale, forms, scope)


def export(draft: Path | None, destination: Path, *, locale: str,
           forms: list[str] | tuple[str, ...] | None, scope: str = "catalog"):
    """Read the explicit copy and this checkout's live sources. Return only diagnostics."""
    parent = destination.parent.resolve(strict=True)
    if parent.is_relative_to(ROOT):
        raise ValueError("destination must be outside the checkout")
    target = None
    if locale != "de" or scope != "info":
        if draft is None:
            raise ValueError("Expected a PE draft")
        with draft.open("rb") as stream:
            target = _decode(stream.read(V2_LIMIT + 1), locale, forms)
    elif draft is not None:
        raise ValueError("German info uses the current records only")
    data, report = project(target, locale=locale, forms=forms, scope=scope)
    # Link only the completed, closed file. Even a concurrent creator wins safely.
    stage = NamedTemporaryFile(dir=parent, delete=False)
    try:
        with stage:
            stage.write(data)
        os.link(stage.name, parent / destination.name)
    finally:
        Path(stage.name).unlink()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path, nargs="?", help="copy of a saved PE draft")
    parser.add_argument("destination", type=Path, help="new file outside the checkout")
    parser.add_argument("--locale", required=True)
    parser.add_argument("--forms", nargs="+", default=None)
    parser.add_argument("--scope", choices=PREVIEWS, default="catalog")
    args = parser.parse_args()
    try:
        report = export(**vars(args))
    except (ValueError, OSError, RuntimeError) as error:
        parser.error(str(error))
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
