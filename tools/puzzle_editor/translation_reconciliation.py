"""Pure per-key reconciliation for one target locale (PE-I18N-A)."""
from copy import deepcopy
from dataclasses import dataclass
from enum import Enum

from tools import i18n_model as model


class Baseline(Enum):
    UNKNOWN = "unknown"


UNKNOWN = Baseline.UNKNOWN


@dataclass(frozen=True)
class LocalEdit:
    locale: str
    local: dict
    baseline: dict | None | Baseline
    review_intent: bool = False
    exact_intent: bool = False


@dataclass(frozen=True)
class KeyResult:
    locale: str
    key: str
    forms: tuple
    source: dict | None
    public: dict | None
    original: LocalEdit | None
    effective: dict | None
    status: str
    source_status: dict | None

    @property
    def remaining(self):
        return self.original if self.status != "public" else None

    @property
    def eligible(self):
        """Text eligibility only; artwork and publication guards belong to callers."""
        return (self.status == "local" and self.source_status is not None
                and self.source_status["text_ready"])


def legacy_edits(local, *, locale, forms):
    """Classify every present v1 row; absent rows express no local intent."""
    return {key: LocalEdit(locale, deepcopy(row), UNKNOWN)
            for key, row in model._index(local, locale, forms).items()}


def _value(row):
    if row is None or row is UNKNOWN:
        return row
    return dict(row, variables=sorted(row["variables"]))


def _same(left, right):
    return _value(left) == _value(right)


def _same_intent(local, other, review_intent):
    """Compare wording and its model binding; ignore incidental snapshot metadata."""
    if other is None or other is UNKNOWN:
        return False
    fields = ("key", "kind", "text", "variables", "plural", "source")
    left, right = _value(local), _value(other)
    return (all(left[field] == right[field] for field in fields)
            and (not review_intent or (left["origin"], left["review"]) == (right["origin"], right["review"])))


def _status(edit, public):
    if edit is None or _same(edit.local, public):
        return "public"
    if edit.baseline is UNKNOWN:
        return "unresolved"
    if _same(edit.local, edit.baseline):
        return "public"
    if not edit.exact_intent and (_same_intent(edit.local, edit.baseline, edit.review_intent)
                                  or _same_intent(edit.local, public, edit.review_intent)):
        return "public"
    return "local" if _same(edit.baseline, public) else "conflict"


def reconcile(sources, public, edits, *, locale, forms):
    """Return independent key results from validated current sources and target rows.

    Edits map exact keys to LocalEdit. Only saved local intent belongs there.
    None is a proven absent baseline; UNKNOWN marks a v1 row with no history.
    A missing local row never expresses deletion. Carry remaining edits into
    the next refresh; status public retires the original intent.
    """
    current = model._index(sources, "de", None)
    published = model._index(public, locale, forms)
    model._require(type(edits) is dict, "edits", "expected key map")
    local, baselines = [], []
    for key, edit in edits.items():
        model._require(isinstance(edit, LocalEdit) and edit.locale == locale
                       and type(edit.review_intent) is bool and type(edit.exact_intent) is bool, key, "invalid local edit")
        model._require(type(edit.local) is dict and edit.local.get("key") == key,
                       key, "local row required for exact key")
        local.append(edit.local)
        if edit.baseline is not None and edit.baseline is not UNKNOWN:
            model._require(type(edit.baseline) is dict and edit.baseline.get("key") == key,
                           key, "baseline key mismatch")
            baselines.append(edit.baseline)
    policy = dict(locale=locale, forms=forms)
    # Check even the variants that will not be effective, including current source contracts.
    for rows in (public, local, baselines):
        model.evaluate(sources, rows, **policy)

    results = {}
    effective = []
    for key in sorted(current.keys() | published.keys() | edits.keys()):
        edit, row = edits.get(key), published.get(key)
        status = _status(edit, row)
        value = row if status == "public" else edit.local
        if value is not None:
            effective.append(value)
        results[key] = (status, value)
    states, _ = model.evaluate(sources, effective, **policy)
    return {
        key: deepcopy(KeyResult(locale, key, tuple(forms), current.get(key),
                                published.get(key), edits.get(key), value, status, states.get(key)))
        for key, (status, value) in results.items()
    }


def resolve(result, choice, *, revised=None):
    """Classify a displayed conflict or unknown row against its displayed public row.

    The caller must bind the decision to this exact result and recheck revisions
    before persistence. Only explicit local selection can establish a new base.
    """
    model._require(result.status in ("conflict", "unresolved"), result.key, "no pending decision")
    if choice == "public":
        model._require(revised is None, result.key, "unexpected revised row")
        return None
    model._require(choice == "local", result.key, "expected public or local decision")
    row = result.original.local if revised is None else revised
    model._require(type(row) is dict and row.get("key") == result.key, result.key, "decision key mismatch")
    sources = [] if result.source is None else [result.source]
    model.evaluate(sources, [row], locale=result.locale, forms=result.forms)
    return LocalEdit(result.locale, deepcopy(row), deepcopy(result.public), exact_intent=True)
