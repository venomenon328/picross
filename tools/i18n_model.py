"""Offline German source and per-language translation codec. See docs/tools/I18N_MODEL.md."""
from copy import deepcopy
from hashlib import sha256
import json
import re

SOURCE = "i18n-source/v1"
TARGET = "i18n-target/v1"
LIMIT = 16 * 1024 * 1024
FORMS = {"zero", "one", "two", "few", "many", "other"}
VARIABLE = r"[A-Za-z_][A-Za-z_0-9]{0,63}"
TOKEN = re.compile(r"\{(" + VARIABLE + r")\}")
KEYS = {
    "ui": r"ui\.(?!title\.)[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)+",
    "title": r"ui\.title\.(catalog|help|settings)",
    "category": r"category\.[a-z0-9][a-z0-9-]{0,63}\.name",
    "name": r"puzzle\.pz-[a-z0-9][a-z0-9-]{0,59}\.name",
    "info": r"puzzle\.pz-[a-z0-9][a-z0-9-]{0,59}\.info",
}


def _require(ok, path, reason):
    if not ok:
        raise ValueError(f"{path}: {reason}")


def _fields(row, names, path):
    _require(type(row) is dict, path, "expected object")
    diff = set(row) ^ set(names.split())
    _require(not diff, path, f"missing or unexpected fields {diff!r}")


def _string(value, path, pattern=None):
    _require(type(value) is str and value.strip() and len(value) <= 16384
             and not re.search(r"[\x00-\x08\x0b-\x1f\ud800-\udfff]", value),
             path, "expected nonblank Unicode text, max 16384 characters, LF or tab")
    if pattern:
        _require(re.fullmatch(pattern, value), path, f"expected {pattern}")


def _policy(locale, forms):
    _string(locale, "locale", r"(?!de(?:-|$))[a-z]{2,3}(?:-[A-Z][a-z]{3})?(?:-[A-Z]{2}|-[0-9]{3})?")
    _require(type(forms) in (tuple, list) and all(type(x) is str for x in forms)
             and len(forms) == len(set(forms)) and "other" in forms and set(forms) <= FORMS,
             "forms", "expected unique plural categories including other")


def _bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def _hash(value):
    return sha256(_bytes(value)).hexdigest()


def _check_text(key, kind, value, variables, plural, forms, path):
    if kind != "ui":
        _require(variables == [] and plural is None, path, "literal text only")
        _string(value, path)
        if kind == "name":
            _require(len(value) <= 128 and not re.search(r"[\t\n\x7f-\x9f\u2028\u2029]", value),
                     path, "Motivname muss einzeilig sein und darf höchstens 128 Zeichen enthalten")
        return
    if plural is None:
        variants = {None: value}
    else:
        _string(plural, path + ".plural", VARIABLE)
        _require(plural in variables, path, "undeclared plural selector")
        _fields(value, " ".join(forms), path)
        variants = value
    for form, sentence in variants.items():
        where = path if form is None else f"{path}.{form}"
        _string(sentence, where)
        if key.startswith("ui.help.") and key.endswith(".tab"):
            _require("\n" not in sentence and "\t" not in sentence, where,
                     "Kapitelregister dürfen keinen Zeilenumbruch oder Tabulator enthalten")
        _require(not re.search("[{}]", TOKEN.sub("", sentence))
                 and sorted(TOKEN.findall(sentence)) == sorted(variables),
                 where, f"expected each named placeholder once: {variables}")


def _entry(row, source, forms, path):
    common = "key kind text variables plural"
    extra = "context location hint role" if source else "source origin review image"
    _fields(row, common + " " + extra, path)
    key, kind = row["key"], row["kind"]
    _string(kind, path + ".kind")
    _require(kind in KEYS, path, "unknown kind")
    _string(key, path + ".key", KEYS[kind])
    path += f"[{key}]"
    variables = row["variables"]
    _require(type(variables) is list and len(variables) <= 32, path, "expected up to 32 variables")
    for i, name in enumerate(variables):
        _string(name, f"{path}.variables[{i}]", VARIABLE)
    _require(len(set(variables)) == len(variables), path, "duplicate variable")
    if source:
        _string(row["context"], path + ".context")
        for field in ("hint", "location"):
            if row[field] is not None:
                _string(row[field], path + "." + field)
        role = key.split(".")[-1] if kind == "title" else None
        _require(row["role"] == role, path, "role does not match key")
        if kind == "info" and row["text"] is None:
            _require(not variables and row["plural"] is None, path, "missing info must be literal")
            return
    else:
        _require(row["origin"] in ("manual", "ai"), path, "unknown origin")
        for field in ("source", "review", "image"):
            if field == "source" or row[field] is not None:
                _string(row[field], path + "." + field, "[0-9a-f]{64}")
        _require(kind == "title" or row["image"] is None, path, "unexpected image")
    _check_text(key, kind, row["text"], variables, row["plural"], forms, path + ".text")


def _source(key, kind, text, context, *, location=None, hint=None, variables=None, plural=None, role=None):
    row = dict(key=key, kind=kind, text=text, context=context, location=location, hint=hint,
               variables=[] if variables is None else variables, plural=plural, role=role)
    _entry(row, True, ("one", "other"), "source")
    return deepcopy(row)


def ui(key, text, context, *, location=None, hint=None, variables=None, plural=None):
    return _source(key, "ui", text, context, location=location, hint=hint,
                   variables=variables, plural=plural)


def title(role, text):
    _string(role, "role")
    return _source(f"ui.title.{role}", "title", text, "Illustrated page heading", role=role)


def category(identifier, name):
    _string(identifier, "category.id")
    return _source(f"category.{identifier}.name", "category", name, "Category label")


def puzzle(identifier, name, info=None):
    _string(identifier, "puzzle.id")
    prefix = f"puzzle.{identifier}."
    return (_source(prefix + "name", "name", name, "Earned motif name"),
            _source(prefix + "info", "info", info, "Earned motif description"))


def version(row):
    """Fingerprint meaning independently of file moves and variable declaration order."""
    _entry(row, True, ("one", "other"), "source")
    if row["text"] is None:
        return None
    semantic = dict(row, variables=sorted(row["variables"]))
    del semantic["location"]
    return _hash(semantic)


def _review(locale, row):
    return _hash([locale, row["key"], row["source"], row["origin"], row["text"]])


def _image(locale, row):
    return _hash([locale, row["key"], row["text"]])


def translation(row, text, origin, *, locale, forms, reviewed=False, illustrated=False):
    """Create an explicit new binding. Never rewrites existing entries."""
    _policy(locale, forms)
    digest = version(row)
    _require(digest is not None, row["key"], "missing German source")
    _require(type(reviewed) is bool and type(illustrated) is bool, row["key"], "expected booleans")
    result = {k: deepcopy(row[k]) for k in ("key", "kind", "variables", "plural")}
    result.update(text=deepcopy(text), source=digest, origin=origin, review=None, image=None)
    _entry(result, False, forms, "translation")
    if reviewed:
        result["review"] = _review(locale, result)
    if illustrated:
        _require(row["kind"] == "title", row["key"], "unexpected image")
        result["image"] = _image(locale, result)
    return result


def _index(rows, locale, forms):
    source = locale == "de"
    if not source:
        _policy(locale, forms)
    else:
        _require(forms is None, "forms", "German forms are fixed")
    _require(type(rows) is list and len(rows) <= 50000, "entries", "expected list of at most 50000")
    index = {}
    for i, row in enumerate(rows):
        path = f"entries[{i}]"
        _entry(row, source, ("one", "other") if source else forms, path)
        key = row["key"]
        _require(key not in index, path, f"duplicate key {key}")
        index[key] = row
    return index


def evaluate(sources, targets, *, locale, forms):
    """Return independent facts for current keys and a separate list of retired keys."""
    _policy(locale, forms)
    current = _index(sources, "de", None)
    saved = _index(targets, locale, forms)
    states = {}
    for key, row in current.items():
        target = saved.get(key)
        digest = version(row)
        stale = target is not None and digest != target["source"]
        if target and not stale:
            _require(sorted(row["variables"]) == sorted(target["variables"])
                     and row["plural"] == target["plural"], key, "source contract mismatch")
        unchecked = target is not None and target["review"] != _review(locale, target)
        image = None
        if row["kind"] == "title":
            image = "missing"
            if target and target["image"]:
                image = "current" if target["image"] == _image(locale, target) else "stale"
        ready = digest is not None and target is not None and not stale and not unchecked
        states[key] = dict(missing_source=digest is None, missing=digest is not None and target is None,
                           stale=stale, unchecked=unchecked, text_ready=ready, image=image,
                           ready=ready and image is None)
    return states, sorted(saved.keys() - current.keys())


def encode(rows, *, locale, forms=None):
    """Validate before producing any bytes. No file I/O."""
    _index(rows, locale, forms)
    raw = _bytes(dict(format=SOURCE if locale == "de" else TARGET, locale=locale, entries=rows)) + b"\n"
    _require(len(raw) <= LIMIT, "$", "document exceeds 16 MiB")
    return raw


class _Pairs(list):
    pass


def _unpack(value, path):
    if isinstance(value, _Pairs):
        result = {}
        for key, item in value:
            _require(key not in result, path, f"duplicate field {key!r}")
            result[key] = _unpack(item, f"{path}.{key}")
        return result
    if isinstance(value, list):
        return [_unpack(item, f"{path}[{i}]") for i, item in enumerate(value)]
    return value


def decode(raw, *, locale, forms=None):
    _require(type(raw) is bytes and len(raw) <= LIMIT, "$", "expected at most 16 MiB of UTF-8 bytes")
    try:
        doc = _unpack(json.loads(raw.decode("utf-8"), object_pairs_hook=_Pairs), "$")
    except (RecursionError, ValueError) as error:
        raise ValueError(f"$: {error}") from error
    _fields(doc, "format locale entries", "$")
    _require(doc["format"] == (SOURCE if locale == "de" else TARGET), "format", "unsupported version")
    _require(doc["locale"] == locale, "locale", "unexpected language")
    _index(doc["entries"], locale, forms)
    return doc["entries"]
