"""Bind the pre-engine HTML to the same settings projection and release list as Godot."""
import json
import re

if __package__:
    from . import i18n_sources as sources, i18n_model as model, i18n_preview
else:
    import i18n_sources as sources
    import i18n_model as model
    import i18n_preview


def start_language(script):
    match = re.findall(r"^const RELEASED: Array\[String\] = (\[.*\])$", script, re.M)
    if len(match) != 1:
        raise ValueError("Expected one literal LanguagePreference.RELEASED")
    released = json.loads(match[0])
    return "en-GB" if "de" in released and "en-GB" in released else "de"


def messages(root):
    # Limit the binding to this UI area. German puzzle changes need no rebuild of translations.
    words = sources._dictionary(sources._read(root, sources.SETTINGS), sources.SETTINGS, "DE")
    rows = list(sources._ui(words, sources.SETTINGS, "ui.options.", sources.SETTINGS_METADATA,
                            sources.SETTINGS_SELECTORS))
    translations = {"de": words}
    for bundle in (*i18n_preview.INSTALLED, *i18n_preview.extra_languages(root)):
        locale = "en-GB" if bundle == "en" else bundle
        policy = dict(locale=bundle, forms=["one", "other"])
        target = model.decode((root / f"content/i18n/{bundle}.json").read_bytes(), **policy)
        states, _ = model.evaluate(rows, target, **policy)
        expected = {r["key"].removeprefix("ui.options."): r["text"] for r in target
                    if r["key"] in states and states[r["key"]]["text_ready"]}
        data = model._bytes(dict(format="picross-settings-preview/v1", locale=bundle, overrides=expected)) + b"\n"
        if (root / f"game/data/i18n-settings-{bundle}.json").read_bytes() != data:
            raise ValueError("Regenerate the reviewed settings projection before web export")
        translations[locale] = expected
    return {locale: {key[4:]: value for key, value in source.items() if key.startswith("web.")}
            for locale, source in translations.items()}


def embed(html, root):
    locale = start_language(sources._read(root, "game/model/language_preference.gd"))
    if html.count("@@LANG@@") != 1 or html.count("@@MESSAGES@@") != 1:
        raise ValueError("Missing or repeated shell translation marker")
    # Insert last. No markup parsing, replacement-string escapes or script end tag.
    data = json.dumps(messages(root), ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    return html.replace("@@LANG@@", locale).replace("@@MESSAGES@@", data)
