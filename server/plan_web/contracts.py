"""Closed documents shared by the HTTP service, migration and inbox maintenance."""
import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone

from tools.plan_web.publication import decode, encode, SNAPSHOT
from tools.ci_paths import UUID4 as UUID

RES = "planning/reservations.json"
INBOX = "planning/idea-inbox.json"
COMMENTS = "planning/comments.json"
FORMATS = {COMMENTS: "picross-plan-web-comments-v1", RES: "picross-plan-web-reservations-v1", INBOX: "picross-plan-web-idea-inbox-v1"}
LIMIT = 8 * 1024**2
MAX = 2**53 - 1
PUZZLE = r"pz-[a-z0-9][a-z0-9-]{0,59}"
ID = r"(?=.{1,128}\Z)[a-z][a-z0-9]*(?:-[a-z0-9]+)*"
SHA = r"[0-9a-f]{40}"
HASH = r"[0-9a-f]{64}"
STATUS = {
    "invalid_request": 400, "unlock_failed": 401, "editing_required": 401,
    "origin_rejected": 403, "csrf_rejected": 403, "not_found": 404, "method_not_allowed": 405,
    "report_conflict": 409, "revision_conflict": 409, "operation_conflict": 409, "write_conflict": 409,
    "body_too_large": 413, "unsupported_media_type": 415, "invalid_name": 422,
    "chapter_not_eligible": 422, "rate_limited": 429, "upstream_unavailable": 502,
    "write_unconfirmed": 502, "service_unavailable": 503, "data_invalid": 503,
    "capacity_exceeded": 503, "report_unavailable": 503, "report_incompatible": 503, "comments_not_initialized": 503,
}


class Fault(Exception):
    def __init__(self, code, *, retryable=False, report=None, current_revision=None, retry_after_seconds=None):
        super().__init__(code)
        self.code = code
        self.status = STATUS[code]
        self.error = dict(code=code, message=MESSAGES.get(code, code.replace("_", " ")),
                          retryable=retryable, report=report, current_revision=current_revision,
                          retry_after_seconds=retry_after_seconds)


MESSAGES = {"revision_conflict": "Die Vormerkung oder der Eingang wurde inzwischen geändert.",
            "report_conflict": "Ein neuer Bericht ist aktiv.", "write_unconfirmed": "Speicherung unbestätigt.",
            "unlock_failed": "Freischaltcode ungültig.", "editing_required": "Bearbeitung bitte freischalten.",
            "rate_limited": "Zu viele Anfragen.", "chapter_not_eligible": "Kapitel nicht zulässig.",
            "invalid_name": "Bitte einen gültigen Motivnamen eingeben."}


def check(condition):
    if not condition:
        raise ValueError("Invalid field")


def fields(obj, keys):
    check(type(obj) is dict and obj.keys() == set(keys.split()))


def token(value, pattern):
    check(isinstance(value, str) and re.fullmatch(pattern, value))


def number(value, minimum=1):
    check(type(value) is int and minimum <= value <= MAX)


def utc(seconds=None):
    value = datetime.now(timezone.utc) if seconds is None else datetime.fromtimestamp(seconds, timezone.utc)
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def timestamp(value):
    token(value, r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
    datetime.fromisoformat(value)


def plaintext(value, limit):
    check(isinstance(value, str))
    # Reject line breaks / controls even at the edges.
    check(all(unicodedata.category(c) not in {"Cc", "Cs", "Zl", "Zp"} for c in value))
    value = unicodedata.normalize("NFC", value).strip()
    check(1 <= len(value) <= limit)
    return value


def context(obj):
    fields(obj, "snapshot_id manifest_sha256")
    token(obj["snapshot_id"], SNAPSHOT)
    token(obj["manifest_sha256"], HASH)


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def operation(identifier, payload):
    token(identifier, UUID)
    return dict(id=identifier, payload_sha256=hashlib.sha256(canonical(payload)).hexdigest())


def check_op(obj):
    fields(obj, "id payload_sha256")
    token(obj["id"], UUID)
    token(obj["payload_sha256"], HASH)


def resolution(status, obj, entry_id):
    if status == "accepted":
        fields(obj, "candidate_id integration_commit")
        token(obj["candidate_id"], ID)
        token(obj["integration_commit"], SHA)
    elif status == "duplicate":
        fields(obj, "kind id reason")
        patterns = {"candidate": ID, "puzzle": PUZZLE, "inbox": UUID}
        check(isinstance(obj["kind"], str) and obj["kind"] in patterns)
        token(obj["id"], patterns[obj["kind"]])
        check(obj["id"] != entry_id)
    else:
        check(status == "rejected")
        fields(obj, "reason")
    if "reason" in obj:
        check(obj["reason"] == plaintext(obj["reason"], 500))


def comment_text(value):
    check(isinstance(value, str))
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    check(all(c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cs"} for c in value))
    value = unicodedata.normalize("NFC", value).strip()
    check(1 <= len(value) <= 1000)
    return value


def idea_id(value):
    token(value, ID)
    check(value.startswith("idee-"))


def subject(obj):
    fields(obj, "kind id")
    if obj["kind"] == "idea":
        idea_id(obj["id"])
    else:
        check(obj["kind"] == "puzzle")
        token(obj["id"], PUZZLE)


def empty_comments():
    return dict(format=FORMATS[COMMENTS], entries={}, transfers={})


def validate_comments(obj):
    fields(obj, "format entries transfers")
    check(obj["format"] == FORMATS[COMMENTS] and type(obj["entries"]) is dict and type(obj["transfers"]) is dict)
    used = set(obj["entries"])
    for identifier, e in obj["entries"].items():
        token(identifier, UUID)
        fields(e, "subject text created_at deleted_at revision create_payload_sha256 last_operation")
        subject(e["subject"])
        timestamp(e["created_at"])
        token(e["create_payload_sha256"], HASH)
        check_op(e["last_operation"])
        number(e["revision"])
        if e["deleted_at"] is None:
            check(e["revision"] == 1 and e["text"] == comment_text(e["text"]))
            check(e["last_operation"] == dict(id=identifier, payload_sha256=e["create_payload_sha256"]))
        else:
            timestamp(e["deleted_at"])
            check(e["revision"] == 2 and e["text"] is None and e["last_operation"]["id"] not in used)
            used.add(e["last_operation"]["id"])
    for key, row in obj["transfers"].items():
        idea_id(key)
        fields(row, "puzzle_id source_main target_main transferred_at revision last_operation")
        token(row["puzzle_id"], PUZZLE)
        token(row["source_main"], SHA)
        token(row["target_main"], SHA)
        timestamp(row["transferred_at"])
        number(row["revision"])
        check(row["revision"] == 1)
        check_op(row["last_operation"])
        check(row["last_operation"]["id"] not in used)
        used.add(row["last_operation"]["id"])


def validate(path, obj):
    if path == COMMENTS:
        validate_comments(obj)
        return
    fields(obj, "format migration entries" if path == RES else "format entries")
    check(obj["format"] == FORMATS[path] and type(obj["entries"]) is dict)
    if path == RES:
        m = obj["migration"]
        fields(m, "source_main puzzles_sha256 candidates_sha256 completed_at imported_puzzles")
        token(m["source_main"], SHA)
        for key in ("puzzles_sha256", "candidates_sha256"):
            token(m[key], HASH)
        timestamp(m["completed_at"])
        number(m["imported_puzzles"], 0)
    for identifier, e in obj["entries"].items():
        if path == RES:
            token(identifier, PUZZLE)
            fields(e, "chapter_id revision updated_at report_context last_operation")
            if e["chapter_id"] is not None:
                token(e["chapter_id"], ID)
            context(e["report_context"])
            check_op(e["last_operation"])
        else:
            token(identifier, UUID)
            fields(e, "name created_at updated_at revision status resolution last_operation")
            check(e["name"] == plaintext(e["name"], 160))
            timestamp(e["created_at"])
            if e["status"] == "open":
                check(e["resolution"] is None and e["last_operation"] is None and e["revision"] == 1
                      and e["created_at"] == e["updated_at"])
            else:
                resolution(e["status"], e["resolution"], identifier)
                check(e["revision"] == 2)
                check_op(e["last_operation"])
        number(e["revision"])
        timestamp(e["updated_at"])


def document(path, raw):
    if len(raw) > LIMIT:
        raise Fault("capacity_exceeded")
    try:
        check(raw.endswith(b"\n") and b"\r" not in raw)
        obj = decode(raw.decode("utf-8"))
        validate(path, obj)
        return obj
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise Fault("data_invalid") from exc


def serialized(path, obj):
    raw = encode(obj)
    document(path, raw)
    return raw


def recommended(assessment, chapter):
    return any(m["chapter"] == chapter and m["strength"] in ("passend", "denkbar")
               for m in assessment["matches"])


def reason(puzzles, chapters, identifier, chapter):
    if chapter is None:
        return None
    if identifier not in puzzles:
        return "puzzle_missing"
    row = puzzles[identifier]
    if not row["visible"]:
        return "puzzle_hidden"
    if chapter not in chapters:
        return "chapter_missing"
    assessment = row["assessment"]
    if assessment["status"] in ("unreviewed", "stale"):
        return "assessment_" + assessment["status"]
    if assessment["status"] != "assessed" or not recommended(assessment, chapter):
        return "chapter_ineligible"
    return None


def reservation_allowed(puzzles, chapters, identifier, chapter):
    """A stale recommendation may be stored provisionally; validity still needs review."""
    issue = reason(puzzles, chapters, identifier, chapter)
    return issue is None or (issue == "assessment_stale" and
                             recommended(puzzles[identifier]["assessment"], chapter))
