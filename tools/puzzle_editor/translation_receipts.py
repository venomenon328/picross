"""Private proof of published translation rows per locale (PE-I18N-C). Pure codec and rules.

`published-<locale>.json` lies next to the draft but stays a separate file: the
draft envelope, its digest and every bound reader keep meaning saved intent only.
A receipt names one read-back draft PR and the exact rows it publishes. It never
clears intent by itself; only a matching public row proves integration.
"""
from dataclasses import dataclass, replace
import json
import re

from tools import i18n_model as model
from . import translation_draft as drafts
from .translation_reconciliation import UNKNOWN, _same

FORMAT = "picross-pe-translation-publication-v1"
FORMS = ("one", "other")  # The only forms a language PR supports.
MAX_RECEIPTS = 100
LIMIT = drafts.LIMIT
SHA = re.compile("[0-9a-f]{40}")


@dataclass(frozen=True)
class Receipt:
    pr: int
    branch: str
    head: str
    base: str
    rows: dict


def branch_name(locale, digest):
    return "feat/1326-language-" + locale + "-" + digest[:16]


def is_branch(locale, name):
    return type(name) is str and re.fullmatch(re.escape(branch_name(locale, "")) + "[0-9a-f]{16}", name) is not None


def _check(receipts, locale):
    if len(receipts) > MAX_RECEIPTS or sum(len(r.rows) for r in receipts) > drafts.MAX_EDITS:
        drafts._fail("receipts", "too many open publications")
    if len({r.pr for r in receipts}) != len(receipts) or len({r.branch for r in receipts}) != len(receipts):
        drafts._fail("receipts", "duplicate publication")
    for receipt in receipts:
        path = f"receipts.{receipt.pr}"
        if type(receipt.pr) is not int or receipt.pr <= 0 or not is_branch(locale, receipt.branch):
            drafts._fail(path, "invalid PR binding")
        if any(type(sha) is not str or not SHA.fullmatch(sha) for sha in (receipt.head, receipt.base)):
            drafts._fail(path, "invalid commit binding")
        rows = receipt.rows
        if type(rows) is not dict or not rows or any(type(r) is not dict or r.get("key") != k for k, r in rows.items()):
            drafts._fail(path, "expected complete rows by exact key")
        model._index(list(rows.values()), locale, FORMS)


def decode(raw, locale):
    """Read validated receipts; None means no publication was ever recorded."""
    if raw is None:
        return ()
    if type(raw) is not bytes or len(raw) > LIMIT:
        drafts._fail("receipts", f"expected at most {LIMIT} bytes")
    try:
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=drafts._unique)
    except RecursionError as error:
        raise ValueError("receipts: excessive JSON nesting") from error
    if type(doc) is not dict or set(doc) != {"format", "locale", "receipts"} or doc["format"] != FORMAT:
        drafts._fail("receipts", "unsupported publication proof")
    if doc["locale"] != locale or type(doc["receipts"]) is not list:
        drafts._fail("receipts", "proof belongs to another language")
    fields = set(Receipt.__dataclass_fields__)
    if any(type(row) is not dict or set(row) != fields for row in doc["receipts"]):
        drafts._fail("receipts", "unexpected fields")
    receipts = tuple(Receipt(**row) for row in doc["receipts"])
    _check(receipts, locale)
    return receipts


def encode(receipts, locale):
    model._policy(locale, FORMS)
    receipts = sorted(receipts, key=lambda r: r.pr)
    _check(receipts, locale)
    raw = model._bytes(dict(format=FORMAT, locale=locale, receipts=[vars(r) for r in receipts])) + b"\n"
    if len(raw) > LIMIT:
        drafts._fail("receipts", f"proof exceeds {LIMIT} bytes")
    return raw


def add(receipts, receipt):
    """Record a read-back PR. Repeating the identical publication changes nothing."""
    others = tuple(r for r in receipts if r.branch != receipt.branch)
    return tuple(sorted((*others, receipt), key=lambda r: r.pr))


def pending(receipts, row):
    """Number of the newest open PR that already carries exactly this row, or None."""
    return max((r.pr for r in receipts if row["key"] in r.rows and _same(r.rows[row["key"]], row)), default=None)


def rebase(edits, public, receipts):
    """Bind newer local work to its proven integrated row. Unknown history stays unknown."""
    result = dict(edits)
    for receipt in receipts:
        for key, row in receipt.rows.items():
            edit = result.get(key)
            if (edit is not None and edit.baseline is not UNKNOWN and _same(row, public.get(key))
                    and not _same(edit.local, row)):
                result[key] = replace(edit, baseline=public[key])
    return result


def settle(receipts, public, states=None):
    """Return remaining receipts, integrated keys and released PR numbers.

    States hold online verified PR results read before the public snapshot was
    fetched: `closed` (unmerged) or `merged`. Neither proves any row; both only
    end the wait for this PR. Open or unverified PRs keep their proof.
    """
    kept, integrated, released = [], set(), []
    for receipt in receipts:
        proven = {key for key, row in receipt.rows.items() if _same(row, public.get(key))}
        integrated |= proven
        rows = {key: row for key, row in receipt.rows.items() if key not in proven}
        if rows and (states or {}).get(receipt.pr) in ("closed", "merged"):
            released.append(receipt.pr)
        elif rows:
            kept.append(replace(receipt, rows=rows))
    return tuple(kept), sorted(integrated), released
