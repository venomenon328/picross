"""Closed local PW → PE exchange. A checksum detects damage, never grants review."""
import re
from uuid import UUID

from tools import i18n_model as model, i18n_sources
from . import catalog_io as io
from .authoring_package import require
from .contract import exact_keys

POLICY = dict(locale="en", forms=["one", "other"])
LIMIT = 192 * 1024
FORMAT = "pw-english/v1"


def handle(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f-]{36}", value)
            and str(UUID(value, version=4)) == value, "Ungültige Entwurfskennung.")
    return value


def seal(value):
    return dict(value, digest=model._hash(value))


def checked(value, fields):
    exact_keys(value, set(fields.split()) | {"digest"})
    require(value["digest"] == model._hash({k: v for k, v in value.items() if k != "digest"}),
            "Prüfsumme stimmt nicht.")
    return value


def packet(raw):
    value = checked(io.json_bytes(raw, LIMIT), "format transfer id fields")
    require(value["format"] == FORMAT, "Unbekannte Übergabe.")
    handle(value["transfer"])
    identifier, fields = value["id"], value["fields"]
    require(isinstance(fields, dict) and 1 <= len(fields) <= 2, "Ein oder zwei Texte wählen.")
    keys = {row["key"]: row["kind"] for row in model.puzzle(identifier, "x")}
    for key, field in fields.items():
        require(key in keys, "Fremder Schlüssel.")
        exact_keys(field, {"de", "version", "text", "origin", "base"})
        source = source_row(identifier, keys[key], field["de"])
        require(model.version(source) == field["version"], "Deutsche Fassung stimmt nicht.")
        model.translation(source, field["text"], field["origin"], **POLICY)
        if field["base"] not in (None, "unknown"):
            model.encode([field["base"]], **POLICY)
            require(field["base"]["key"] == key, "Fremde Zielbindung.")
    return value


def source_row(identifier, kind, text):
    return (i18n_sources.motif_name(model.puzzle(identifier, text)[0]) if kind == "name"
            else model.puzzle(identifier, "x", text)[1])
