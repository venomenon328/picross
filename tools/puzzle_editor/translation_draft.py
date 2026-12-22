"""Versioned private PE translation drafts (PE-I18N-B). Pure codec, no file access.

A v2 draft stores only saved local intent per exact key: the complete local row,
the original public row (null for proven absence, "unknown" for a converted v1
row) and the explicit review/exact decisions. The effective view always comes
from translation_reconciliation.reconcile against the bound public target.
"""
import json
from copy import deepcopy
from dataclasses import dataclass

from tools import i18n_model as model
from .translation_reconciliation import UNKNOWN, LocalEdit, legacy_edits, reconcile

V1 = "picross-pe-catalog-titles-v1"
V2 = "picross-pe-translation-draft-v2"
V1_LIMIT = model.LIMIT + 1024
MAX_EDITS = 50000
# Up to two complete rows per key (local and baseline) plus a bounded envelope per
# entry. Every valid v1 draft (≤ V1_LIMIT) converts with ample headroom.
ENTRY_OVERHEAD = 256
LIMIT = 2 * model.LIMIT + MAX_EDITS * ENTRY_OVERHEAD + 1024
FIELDS = {"local", "baseline", "review", "exact"}


@dataclass(frozen=True, eq=False)
class Draft:
    format: str
    forms: tuple
    edits: dict

    @property
    def legacy(self):
        return self.format == V1


def _fail(path, reason):
    raise ValueError(f"{path}: {reason}")


def parse(doc, locale):
    """Validate a decoded draft object. Unknown formats and fields fail closed."""
    if type(doc) is not dict or "format" not in doc:
        _fail("draft", "expected PE draft object")
    if doc["format"] == V1:
        if set(doc) != {"format", "forms", "target"}:
            _fail("draft", "unexpected v1 fields")
        model._policy(locale, doc["forms"])
        forms = tuple(doc["forms"])
        target = model._bytes(doc["target"]) + b"\n"
        rows = model.decode(target, locale=locale, forms=forms)
        return Draft(V1, forms, legacy_edits(rows, locale=locale, forms=forms))
    if doc["format"] != V2:
        _fail("format", "unsupported PE draft version")
    if set(doc) != {"format", "locale", "forms", "edits"}:
        _fail("draft", "unexpected v2 fields")
    if doc["locale"] != locale:
        _fail("locale", "draft belongs to another language")
    model._policy(locale, doc["forms"])
    forms = tuple(doc["forms"])
    entries = doc["edits"]
    if type(entries) is not dict or len(entries) > MAX_EDITS:
        _fail("edits", f"expected key map of at most {MAX_EDITS}")
    locals_, baselines, edits = [], [], {}
    for key, entry in sorted(entries.items()):
        path = "edits." + key
        if type(entry) is not dict or set(entry) != FIELDS:
            _fail(path, "expected local, baseline, review and exact")
        if type(entry["review"]) is not bool or type(entry["exact"]) is not bool:
            _fail(path, "expected boolean decisions")
        local, baseline = entry["local"], entry["baseline"]
        if type(local) is not dict or local.get("key") != key:
            _fail(path, "local row must carry the exact key")
        locals_.append(local)
        if baseline == UNKNOWN.value:
            baseline = UNKNOWN
        elif baseline is not None:
            if type(baseline) is not dict or baseline.get("key") != key:
                _fail(path, "baseline row must carry the exact key")
            baselines.append(baseline)
        edits[key] = LocalEdit(locale, local, baseline, entry["review"], entry["exact"])
    # Complete model validation of every stored variant, including plural forms.
    model._index(locals_, locale, forms)
    model._index(baselines, locale, forms)
    return Draft(V2, forms, edits)


def decode(raw, locale):
    """Read v1 or v2 bytes. The caller supplies duplicate-safe bounded JSON parsing."""
    if type(raw) is not bytes or len(raw) > LIMIT:
        _fail("draft", f"expected at most {LIMIT} bytes")
    try:
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except RecursionError as error:
        raise ValueError("draft: excessive JSON nesting") from error
    if type(doc) is dict and doc.get("format") == V1 and len(raw) > V1_LIMIT:
        _fail("draft", f"v1 draft exceeds {V1_LIMIT} bytes")
    return parse(doc, locale)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail("draft", f"duplicate field {key!r}")
        result[key] = value
    return result


def encode(locale, forms, edits):
    """Canonical v2 bytes of the given remaining intent. Validates before encoding."""
    model._policy(locale, forms)
    if len(edits) > MAX_EDITS:
        _fail("edits", f"more than {MAX_EDITS} saved changes")
    entries = {}
    for key, edit in sorted(edits.items()):
        if not isinstance(edit, LocalEdit) or edit.locale != locale or edit.local.get("key") != key:
            _fail("edits." + key, "invalid local edit")
        baseline = UNKNOWN.value if edit.baseline is UNKNOWN else edit.baseline
        entries[key] = dict(local=edit.local, baseline=baseline, review=edit.review_intent, exact=edit.exact_intent)
    raw = model._bytes(dict(format=V2, locale=locale, forms=list(forms), edits=entries)) + b"\n"
    if len(raw) > LIMIT:
        _fail("draft", f"draft exceeds {LIMIT} bytes")
    parse(json.loads(raw), locale)
    return raw


def effective(sources, public, draft, *, locale):
    """Reconcile against the bound public rows. Returns results and effective rows."""
    edits = {} if draft is None else draft.edits
    forms = ("one", "other") if draft is None else draft.forms
    results = reconcile(sources, public, edits, locale=locale, forms=list(forms))
    rows = [deepcopy(result.effective) for result in results.values() if result.effective is not None]
    return results, rows


def remaining(results):
    """Saved intent that survives this reconciliation; satisfied changes are dropped."""
    return {key: result.remaining for key, result in results.items() if result.remaining is not None}
