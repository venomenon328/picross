"""Account lock held by caller throughout reads, comparison, rotation and receipt."""

import base64
import hashlib
import hmac
import json

from psycopg.types.json import Jsonb

from fastapi.responses import Response

from .db import Failure, quota, stamp
from .models import Mutation, SpaceMutation, TimedMutation, TimedSnapshot, TypedMutation

VERSION = " FROM versions WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s"
CANDIDATE = " FROM candidates WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s"
META = "puzzle_id, definition_revision, device_id, device_name, CASE WHEN save IS NULL THEN 'reset' ELSE 'snapshot' END AS kind"
VMETA = META + ", server_revision, updated_at"
CMETA = META + ", base_server_revision, candidate_id, created_at"


def export(row, *, full=False):
    if row is None:
        raise Failure(404, "not_found")
    result = dict(row)
    for key in ("created_at", "updated_at"):
        if key in result:
            result[key] = stamp(result[key])
    for key in ("candidate_id", "device_id"):
        if key in result:
            result[key] = str(result[key])
    if full:
        if result["save"] is not None:
            result["save"] = json.loads(result["save"])
        result["validation"] = "progress_structure_checked" if result["kind"] == "snapshot" else None
    return result


def version(db, key, revision=None, timed=False):
    if revision is None:
        suffix = " ORDER BY server_revision DESC LIMIT 1"
    else:
        suffix = " AND server_revision=%s AND server_revision < (SELECT server_revision FROM puzzles WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s)"
        key = (*key, revision, *key)
    row = db.execute("SELECT " + VMETA + ",save,attempt_time" + VERSION + suffix, key).fetchone()
    stored = row.pop("attempt_time") if row else None
    record = scoped_record(db, key[:3], export(row, full=True))
    if timed:
        # The current record shows the attempt's latest confirmed time, also after a v3 write.
        current = revision is None and record["save"] is not None
        timed_record(db, key[:3], record, effective_time(db, key[:3], record["save"]["attempt"]["id"]) if current else stored)
    return record


def candidate(db, key, cid, timed=False):
    row = db.execute("SELECT " + CMETA + ",save,attempt_time" + CANDIDATE + " AND candidate_id=%s", (*key, cid)).fetchone()
    stored = row.pop("attempt_time") if row else None
    record = scoped_record(db, key, export(row, full=True))
    if timed:
        timed_record(db, key, record, stored)
    return record


def timed_record(db, key, record, time):
    record["time"] = time if record["save"] is not None else None
    record["completions"] = completions(db, key)


TIME_KEY = "account_id=%s AND progress_space=%s AND puzzle_id=%s AND attempt_id=%s"
COMPLETION_FIELDS = ("attempt_id", "definition_revision", "first_solution", "incomplete", "start_unix",
                     "active_ms", "end_unix", "checks", "reveals", "stars")


def completion_row(row):
    result = {field: row[field] for field in COMPLETION_FIELDS}
    result["attempt_id"] = str(result["attempt_id"])
    return result


def completions(db, key):
    rows = db.execute(
        "SELECT " + ",".join(COMPLETION_FIELDS) + """ FROM completions WHERE account_id=%s AND progress_space=%s
           AND puzzle_id=%s ORDER BY recorded_at, attempt_id""", key,
    ).fetchall()
    return [completion_row(row) for row in rows]


def booked(db, key, attempt):
    row = db.execute("SELECT " + ",".join(COMPLETION_FIELDS) + " FROM completions WHERE " + TIME_KEY,
                     (*key, attempt)).fetchone()
    return completion_row(row) if row else None


def measured(completion):
    return {"attempt_id": completion["attempt_id"], "status": "measured", "started": True,
            "incomplete": completion["incomplete"], "start_unix": completion["start_unix"],
            "active_ms": completion["active_ms"], "end_unix": completion["end_unix"]}


def effective_time(db, key, attempt):
    """A booked completion is final. Otherwise the last applied absolute time, or none."""
    completion = booked(db, key, attempt)
    if completion is not None:
        return measured(completion)
    row = db.execute("SELECT state FROM attempt_times WHERE " + TIME_KEY, (*key, attempt)).fetchone()
    return row["state"] if row else None


def keep_time(db, key, time):
    """Replace the attempt's absolute time. Never after its completion was booked."""
    if time is None or booked(db, key, time["attempt_id"]) is not None:
        return
    db.execute(
        """INSERT INTO attempt_times(account_id,progress_space,puzzle_id,attempt_id,state) VALUES (%s,%s,%s,%s,%s)
           ON CONFLICT(account_id,progress_space,puzzle_id,attempt_id) DO UPDATE SET state=excluded.state""",
        (*key, time["attempt_id"], Jsonb(time)),
    )


def book_completion(db, device, key, body, prior_best, frozen):
    """Book a measured completion exactly once, applied or saved as a conflict."""
    time = body.time
    existing = booked(db, key, time.attempt_id)
    if time.status != "measured":
        if existing is not None and time.status == "unknown":
            raise Rejected("completion_conflict")
        return existing
    offered = (body.save.definition_revision, time.incomplete, time.start_unix, time.active_ms, time.end_unix)
    if existing is not None:
        if offered != tuple(existing[k] for k in ("definition_revision", "incomplete", "start_unix", "active_ms", "end_unix")):
            raise Rejected("completion_conflict")
        return existing
    kinds = list((frozen or {}).values())
    first = prior_best == 0 and not db.execute(
        "SELECT 1 FROM completions WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s LIMIT 1", key
    ).fetchone()
    row = db.execute(
        """INSERT INTO completions(account_id,progress_space,puzzle_id,attempt_id,definition_revision,first_solution,
           incomplete,start_unix,active_ms,end_unix,checks,reveals,stars,device_id)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING """ + ",".join(COMPLETION_FIELDS),
        (*key, time.attempt_id, *offered[:1], first, *offered[1:], kinds.count("check"), kinds.count("reveal"),
         max(1, 3 - len(kinds)), device["device_id"]),
    ).fetchone()
    return completion_row(row)


def wire_space(key):
    return key.removeprefix("/v3/")


def protocol_version(device):
    # v3 and v4 share the stored space, its rows and the device watermark.
    if "protocol" in device:
        return device["protocol"]
    return 3 if device.get("progress_space", "").startswith("/v3/") else 2


def mutation_model(device, receipt=None):
    if "progress_space" not in device:
        return Mutation
    if not device["progress_space"].startswith("/v3/"):
        return SpaceMutation
    if receipt is None:
        return TimedMutation if protocol_version(device) == 4 else TypedMutation
    # A stored receipt keeps the version of the route that produced it.
    try:
        timed = json.loads(receipt).get("format") == "picross-sync/v4"
    except (ValueError, AttributeError):
        timed = False
    return TimedMutation if timed else TypedMutation


def read_uses(db, attempt_key):
    rows = db.execute(
        """SELECT operation_id,kind FROM help_uses WHERE account_id=%s AND progress_space=%s
           AND puzzle_id=%s AND attempt_id=%s""", attempt_key,
    )
    return {str(row["operation_id"]): row["kind"] for row in rows}


def remember_typed(db, key, save):
    attempt_key = (*key, save.attempt.id)
    previous = read_uses(db, attempt_key)
    for operation, kind in save.attempt.uses.items():
        if operation in previous:
            if previous[operation] != kind:
                raise Failure(422, "invalid_request")
            continue
        result = db.execute(
            """INSERT INTO help_uses(account_id,progress_space,puzzle_id,attempt_id,operation_id,kind)
               VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""", (*attempt_key, operation, kind),
        )
        if not result.rowcount:
            raise Failure(422, "invalid_request")
    uses = previous | save.attempt.uses
    basis = save.attempt.completion_uses
    if basis is not None:
        basis = previous | basis
    row = db.execute(
        """INSERT INTO attempt_highs(account_id,progress_space,puzzle_id,attempt_id,help_count,completion_uses)
           VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(account_id,progress_space,puzzle_id,attempt_id)
           DO UPDATE SET help_count=excluded.help_count,
           completion_uses=coalesce(attempt_highs.completion_uses,excluded.completion_uses)
           RETURNING completion_uses""", (*attempt_key, len(uses), Jsonb(basis) if basis is not None else None),
    ).fetchone()
    frozen = row["completion_uses"]
    stars = max(1, 3-len(frozen)) if frozen is not None else 0
    best = db.execute(
        """UPDATE puzzles SET best_stars=greatest(best_stars,%s)
           WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s RETURNING best_stars""",
        (stars, *key),
    ).fetchone()["best_stars"]
    return {"id": save.attempt.id, "help_count": len(uses), "uses": uses, "completion_uses": frozen,
            "performance": {"best_stars": best, "ever_solved": best > 0}}


def remember(db, key, save):
    attempt_key = (*key, save.attempt.id)
    prior = db.execute(
        """SELECT help_count FROM attempt_highs WHERE account_id=%s AND progress_space=%s
           AND puzzle_id=%s AND attempt_id=%s""", attempt_key,
    ).fetchone()
    previously_known = prior["help_count"] if prior else 0
    known = db.execute(
        """INSERT INTO attempt_highs(account_id,progress_space,puzzle_id,attempt_id,help_count)
           VALUES (%s,%s,%s,%s,%s) ON CONFLICT(account_id,progress_space,puzzle_id,attempt_id)
           DO UPDATE SET help_count=greatest(attempt_highs.help_count,excluded.help_count)
           RETURNING help_count""",
        (*attempt_key, save.attempt.help_count),
    ).fetchone()
    # An inherited best is display metadata. Only this attempt's reported
    # completion can establish more stars, subject to already known assistance.
    completion = save.completion_help()
    if completion is not None:
        completion = max(completion, previously_known)
    stars = max(1, 3 - completion) if completion is not None else 0
    best = db.execute(
        """UPDATE puzzles SET best_stars=greatest(best_stars,%s)
           WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s RETURNING best_stars""",
        (stars, *key),
    ).fetchone()["best_stars"]
    return {
        "performance": {"best_stars": best, "ever_solved": best > 0},
        "help_count": known["help_count"],
        "completion_help_count": completion,
    }


def apply_highs(db, key, save):
    row = db.execute(
        "SELECT best_stars FROM puzzles WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s", key
    ).fetchone()
    performance = {"best_stars": row["best_stars"], "ever_solved": row["best_stars"] > 0}
    if save is not None and key[1].startswith("/v3/"):
        attempt = save["attempt"]
        attempt_key = (*key, attempt["id"])
        uses = read_uses(db, attempt_key)
        row = db.execute(
            """SELECT completion_uses FROM attempt_highs WHERE account_id=%s AND progress_space=%s
               AND puzzle_id=%s AND attempt_id=%s""", attempt_key,
        ).fetchone()
        attempt.update(uses=uses, help_count=len(uses), completion_uses=row["completion_uses"])
        save["performance"] = performance
    elif save is not None:
        high = db.execute(
            """SELECT help_count FROM attempt_highs WHERE account_id=%s AND progress_space=%s
               AND puzzle_id=%s AND attempt_id=%s""", (*key, save["attempt"]["id"]),
        ).fetchone()
        save["attempt"]["help_count"] = high["help_count"]
        if "completion_help_count" in save["attempt"]:
            save["attempt"]["completion_help_count"] = high["help_count"]
        save["performance"] = performance
    return performance


def scoped_record(db, key, record):
    if key[1]:
        record["progress_space"] = wire_space(key[1])
        record["performance"] = apply_highs(db, key, record["save"])
    return record


def device_key(device):
    if "progress_space" in device:
        return "space_devices", "device_id=%s AND progress_space=%s", (device["device_id"], device["progress_space"])
    return "devices", "device_id=%s", (device["device_id"],)


def scoped_device(db, device, space):
    db.execute("INSERT INTO space_devices(device_id,progress_space) VALUES (%s,%s) ON CONFLICT DO NOTHING",
               (device["device_id"], space))
    row = db.execute("SELECT * FROM space_devices WHERE device_id=%s AND progress_space=%s",
                     (device["device_id"], space)).fetchone()
    return {**device, **row}


def cursor_token(key, scope, position):
    data = json.dumps(position, separators=(",", ":")).encode()
    tag = hmac.digest(key, scope + data, "sha256")
    return base64.urlsafe_b64encode(tag + data).decode().rstrip("=")


def page(db, device, request, puzzle=None, kind="inventory"):
    params = request.query_params
    limit = int(params.get("limit", 100))
    token = params.get("cursor")
    account = device["account_id"]
    space = device.get("progress_space", "")
    scope = f"{account}/{kind}/{puzzle or ''}/".encode()
    if space:
        scope = b"v2/" + space.encode() + b"/" + scope
    key = request.state.instance["cursor_key"]
    after = None
    if token is not None:
        try:
            raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
            after = json.loads(raw[32:])
            if not hmac.compare_digest(cursor_token(key, scope, after), token):
                raise ValueError()
        except (ValueError, UnicodeError, RecursionError):
            raise Failure(422, "invalid_request") from None
    args = (account, space) if puzzle is None else (account, space, puzzle)
    if kind == "inventory":
        sql = """SELECT puzzle_id,server_revision,(SELECT count(*) FROM candidates c
                 WHERE c.account_id=p.account_id AND c.progress_space=p.progress_space AND c.puzzle_id=p.puzzle_id) AS conflict_count
                 FROM puzzles p WHERE account_id=%s AND progress_space=%s"""
        seek, order = " AND puzzle_id>%s", "puzzle_id"
        fields = ("puzzle_id",)
    elif kind == "history":
        sql = (
            "SELECT "
            + VMETA
            + VERSION
            + " AND server_revision < (SELECT server_revision FROM puzzles WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s)"
        )
        args += args
        seek, order = " AND server_revision<%s", "server_revision DESC"
        fields = ("server_revision",)
    else:
        sql = "SELECT " + CMETA + CANDIDATE
        seek, order = " AND (created_at,candidate_id)>(%s,%s)", "created_at,candidate_id"
        fields = ("created_at", "candidate_id")
    if after is not None:
        sql += seek
        args += tuple(after)
    rows = db.execute(sql + " ORDER BY " + order + " LIMIT %s", (*args, limit + 1)).fetchall()
    items = [export(row) for row in rows[:limit]]
    next_cursor = None
    if len(rows) > limit:
        next_cursor = cursor_token(key, scope, [items[-1][f] for f in fields])
    elif kind == "inventory" and device["needs_inventory"]:
        table, where, identity = device_key(device)
        db.execute(f"UPDATE {table} SET needs_inventory=false WHERE {where}", identity)
    return {"items": items, "next_cursor": next_cursor, **({"progress_space": wire_space(space)} if space else {})}


class Rejected(Exception):
    pass


def check_quota(db, account):
    # Time data counts against the same byte quota as its snapshots.
    sizes = db.execute(
        """
        SELECT (SELECT count(*) FROM puzzles WHERE account_id=%s) AS puzzles,
               coalesce((SELECT sum(octet_length(save) + coalesce(octet_length(attempt_time::text),0))
                         FROM versions WHERE account_id=%s),0)
               + coalesce((SELECT sum(octet_length(save) + coalesce(octet_length(attempt_time::text),0))
                           FROM candidates WHERE account_id=%s),0)
               + coalesce((SELECT sum(octet_length(state::text)) FROM attempt_times WHERE account_id=%s),0)
               + coalesce((SELECT sum(octet_length(c::text)) FROM completions c WHERE account_id=%s),0) AS bytes
    """,
        (account, account, account, account, account),
    ).fetchone()
    if sizes["puzzles"] > quota("PUZZLES", 2000) or sizes["bytes"] > quota("BYTES", 512 << 20):
        raise Rejected("storage_limit")


def apply(db, device, key, current, body):
    revision = current["server_revision"] if current else 0
    op = body.operation
    cid = None
    achievement = None
    timed = isinstance(body, TimedSnapshot)
    offered = body.time.model_dump() if timed else None
    if op in ("snapshot", "reset"):
        save = body.save.model_dump_json(by_alias=True, exclude_unset=True) if op == "snapshot" else None
        definition = body.save.definition_revision if save else body.definition_revision
        if not current:
            db.execute("INSERT INTO puzzles(account_id,progress_space,puzzle_id) VALUES (%s,%s,%s)", key)
        if key[1] and save:
            prior = db.execute("SELECT best_stars FROM puzzles WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s",
                               key).fetchone()["best_stars"]
            achievement = (remember_typed if key[1].startswith("/v3/") else remember)(db, key, body.save)
            if timed:
                completion = book_completion(db, device, key, body, prior, achievement["completion_uses"])
        if revision != body.base_server_revision or (
            revision and current["definition_revision"] != definition
        ):
            if db.execute("SELECT count(*) AS n" + CANDIDATE, key).fetchone()["n"] >= 5:
                raise Rejected("conflict_limit")
            row = db.execute(
                """
                INSERT INTO candidates(account_id,progress_space,puzzle_id,base_server_revision,definition_revision,save,device_id,device_name,attempt_time)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING candidate_id
            """,
                (
                    *key,
                    body.base_server_revision,
                    definition,
                    save,
                    device["device_id"],
                    device["device_name"],
                    Jsonb(offered) if timed else None,
                ),
            ).fetchone()
            check_quota(db, key[0])
            if timed:
                # The candidate keeps its own time. The current time stays unchanged: no sum.
                achievement.update(time=effective_time(db, key, body.time.attempt_id), completion=completion)
            return "conflict_saved", revision, str(row["candidate_id"]), achievement
    else:
        if body.base_server_revision != revision:
            raise Rejected("revision_conflict")
        if op == "restore":
            source = db.execute(
                "SELECT save,definition_revision,attempt_time"
                + VERSION
                + " AND server_revision=%s AND server_revision<%s",
                (*key, body.history_revision, revision),
            ).fetchone()
            if not source:
                raise Rejected("history_missing")
        else:
            cid = body.candidate_id
            source = db.execute(
                "DELETE" + CANDIDATE + " AND candidate_id=%s RETURNING save,definition_revision,attempt_time", (*key, cid)
            ).fetchone()
            if not source:
                raise Rejected("candidate_missing")
            if op == "discard":
                if not revision:
                    db.execute(
                        """DELETE FROM puzzles WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s AND NOT EXISTS
                               (SELECT 1 FROM candidates WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s)
                               AND NOT EXISTS (SELECT 1 FROM completions WHERE account_id=%s AND progress_space=%s
                               AND puzzle_id=%s)""",
                        (*key, *key, *key),
                    )
                return "ok", revision, cid, None
        save, definition = source["save"], source["definition_revision"]
        # A chosen version brings its own complete time. Without one, the attempt keeps its time.
        offered = source["attempt_time"]
    stamp = None
    time_only = False
    if save and key[1]:
        data = json.loads(save)
        apply_highs(db, key, data)
        save = json.dumps(data, separators=(",", ":"))
        if key[1].startswith("/v3/"):
            keep_time(db, key, offered)
            stamp = effective_time(db, key, data["attempt"]["id"])
            if timed:
                achievement.update(time=stamp, completion=completion)
                time_only = time_only_version(db, key, revision, data, body)
    revision += 1
    db.execute(
        """INSERT INTO versions(account_id,progress_space,puzzle_id,server_revision,definition_revision,save,device_id,device_name,attempt_time,time_only)
                  VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (*key, revision, definition, save, device["device_id"], device["device_name"], Jsonb(stamp) if stamp else None,
         time_only),
    )
    db.execute("UPDATE puzzles SET server_revision=%s WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s", (revision, *key))
    if time_only:
        # ZS-O1: of a run of time-only versions only the newest stays in the history.
        db.execute("DELETE" + VERSION + " AND server_revision=%s AND time_only", (*key, revision - 1))
    # SYNC-P06 counts stored versions: the current one plus ten earlier ones.
    db.execute(
        "DELETE" + VERSION + " AND server_revision < (SELECT min(server_revision) FROM (SELECT server_revision"
        + VERSION + " ORDER BY server_revision DESC LIMIT %s) AS kept)",
        (*key, *key, HISTORY + 1),
    )
    check_quota(db, key[0])
    return "ok", revision, cid, achievement


HISTORY = 10


def time_only_version(db, key, revision, data, body):
    """An applied v4 snapshot that leaves the current progress row unchanged and changes only its attempt's time.

    The progress row includes the attempt. A measured snapshot books or repeats a completion and never counts.
    """
    if not revision or body.time.status == "measured":
        return False
    row = db.execute("SELECT save" + VERSION + " AND server_revision=%s", (*key, revision)).fetchone()
    return row is not None and row["save"] is not None and json.loads(row["save"]) == data


def checkpoint(device):
    seq = device["last_request_seq"]
    signature, status, payload = (device[k] for k in ("request_hash", "response_status", "response_body"))
    if seq == 0:
        if any(value is not None for value in (signature, status, payload)):
            raise Failure(503, "unavailable")
    else:
        if signature is None or len(signature) != 32 or not isinstance(payload, str):
            raise Failure(503, "unavailable")
        try:
            model = mutation_model(device, payload)
            receipt = model.model_validate_json(payload)
            if isinstance(receipt, SpaceMutation) and receipt.progress_space != wire_space(device["progress_space"]):
                raise ValueError("foreign receipt")
        except ValueError:
            raise Failure(503, "unavailable") from None
        if (receipt.request_seq != seq or not receipt.sequence_consumed
                or status != (200 if receipt.code == "ok" else 409)):
            raise Failure(503, "unavailable")
        if receipt.code == "conflict_saved":
            valid = receipt.outcome == "conflict" and receipt.candidate_id is not None
        elif receipt.code == "ok":
            valid = receipt.outcome == "applied" or (receipt.outcome == "discarded" and receipt.candidate_id is not None)
        else:
            valid = (receipt.outcome == "rejected" and receipt.candidate_id is None
                     and receipt.code not in ("sequence_reused", "sequence_stale", "sequence_gap"))
        if not valid:
            raise Failure(503, "unavailable")
    return {
        **({"format": f"picross-device-checkpoint/v{protocol_version(device)}", "progress_space": wire_space(device["progress_space"])}
           if "progress_space" in device else {"format": "picross-device-checkpoint/v1"}), "account_id": str(device["account_id"]),
        "device_id": str(device["device_id"]), "last_request_seq": seq,
        "last_request_hash": signature.hex() if signature is not None else None,
        "response_status": status, "response_body": payload,
    }


def abandon(db, device, body):
    if device["needs_inventory"]:
        raise Failure(409, "server_generation_changed")
    prior = checkpoint(device)
    last = prior["last_request_seq"]
    if body.request_seq == last:
        if body.request_hash == prior["last_request_hash"]:
            return prior
        raise Failure(409, "sequence_reused")
    if body.expected_last_request_seq != last:
        raise Failure(409, "sequence_stale" if body.request_seq < last else "sequence_gap")
    current = db.execute(
        "SELECT server_revision FROM puzzles WHERE account_id=%s AND progress_space=%s AND puzzle_id=%s",
        (device["account_id"], device.get("progress_space", ""), body.puzzle_id),
    ).fetchone()
    model = mutation_model(device)
    receipt = model(
        **({"format": f"picross-sync/v{protocol_version(device)}", "progress_space": wire_space(device["progress_space"])}
           if "progress_space" in device else {"format": "picross-sync/v1"}), request_seq=body.request_seq, outcome="rejected",
        server_revision=current["server_revision"] if current else 0, candidate_id=None,
        code="request_abandoned", sequence_consumed=True,
    )
    table, where, identity = device_key(device)
    saved = db.execute(
        f"""UPDATE {table} SET last_request_seq=%s,request_hash=%s,response_status=409,response_body=%s
           WHERE {where} RETURNING *""",
        (body.request_seq, bytes.fromhex(body.request_hash), receipt.model_dump_json(exclude_unset=True), *identity),
    ).fetchone()
    return checkpoint({**device, **saved})


def mutate(db, device, puzzle, body, request):
    if body.operation == "snapshot" and body.save.definition_id != puzzle:
        raise Failure(422, "invalid_request")
    if device["needs_inventory"]:
        raise Failure(409, "server_generation_changed")
    key = (device["account_id"], device.get("progress_space", ""), puzzle)
    seq = body.request_seq
    last = device["last_request_seq"]
    signature = hashlib.sha256(
        f"POST\n{request.url.path}\n".encode() + request.state.raw
    ).digest()
    if seq == last and signature == device["request_hash"]:
        return Response(device["response_body"], device["response_status"], media_type="application/json")
    current = db.execute(
        """SELECT p.server_revision,v.definition_revision FROM puzzles p
                            LEFT JOIN versions v USING(account_id,progress_space,puzzle_id,server_revision)
                            WHERE p.account_id=%s AND p.progress_space=%s AND p.puzzle_id=%s""",
        key,
    ).fetchone()
    revision = current["server_revision"] if current else 0
    consumed = seq == last + 1
    cid = None
    achievement = None
    if consumed:
        try:
            with db.transaction():  # savepoint: a rejected quota check retains only its receipt
                code, revision, cid, achievement = apply(db, device, key, current, body)
        except Rejected as error:
            code = error.args[0]
    elif seq == last:
        code = "sequence_reused"
    else:
        code = "sequence_stale" if seq < last else "sequence_gap"
    status = 200 if code == "ok" else 409
    outcome = {
        "ok": "discarded" if body.operation == "discard" else "applied",
        "conflict_saved": "conflict",
    }.get(code, "rejected")
    payload = json.dumps(
        {
            "format": body.format,
            **({"progress_space": wire_space(key[1])} if key[1] else {}),
            **({"achievement": achievement} if achievement is not None else {}),
            "request_seq": seq,
            "outcome": outcome,
            "server_revision": revision,
            "candidate_id": cid,
            "code": code,
            "sequence_consumed": consumed,
        },
        separators=(",", ":"),
    )
    if consumed:
        table, where, identity = device_key(device)
        db.execute(
            f"""UPDATE {table} SET last_request_seq=%s,request_hash=%s,response_status=%s,response_body=%s
                      WHERE {where}""",
            (seq, signature, status, payload, *identity),
        )
    return Response(payload, status, media_type="application/json")
