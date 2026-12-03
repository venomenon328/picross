"""Public comment operations and the effective view of immutable idea transfers."""
from .contracts import (COMMENTS, Fault, UUID, comment_text, context, fields, number,
                        operation, subject, token, utc)
from .service import Change, same_operation


def projection(snapshot, puzzles, ideas):
    if COMMENTS not in snapshot.docs:
        raise Fault("comments_not_initialized")
    doc = snapshot.docs[COMMENTS]
    result = []
    for key, entry in doc["entries"].items():
        target = entry["subject"]
        if entry["deleted_at"] is not None:
            continue
        if target["kind"] == "idea" and target["id"] in doc["transfers"]:
            target = dict(kind="puzzle", id=doc["transfers"][target["id"]]["puzzle_id"])
        if target["id"] in (puzzles if target["kind"] == "puzzle" else ideas):
            result.append(dict(comment_id=key, subject=target, text=entry["text"],
                               revision=1, created_at=entry["created_at"]))
    return sorted(result, key=lambda row: (row["created_at"], row["comment_id"]))


def require_unused(doc, identifier):
    if identifier in doc["entries"] or any(row["last_operation"]["id"] == identifier
            for collection in ("entries", "transfers") for row in doc[collection].values()):
        raise Fault("operation_conflict")


def write(service, request, comment_id=None):
    creating = comment_id is None
    kind = "comment_create" if creating else "comment_delete"
    fields(request, "operation_id report_context subject text" if creating else
           "operation_id report_context expected_revision")
    context(request["report_context"])
    if creating:
        comment_id = request["operation_id"]
        subject(request["subject"])
        request = request | {"text": comment_text(request["text"])}
    else:
        token(comment_id, UUID)
        number(request["expected_revision"])
    op = operation(request["operation_id"], dict(kind=kind, comment_id=comment_id, **request))

    def replay(entry):
        if creating and entry:
            if entry["create_payload_sha256"] != op["payload_sha256"]:
                raise Fault("operation_conflict", current_revision=entry["revision"])
            return True
        return same_operation(entry, op)

    with service.runtime.report() as (report, puzzles, chapters, ideas), service.runtime.writer():
        def apply(entry, snapshot):
            doc = snapshot.docs[COMMENTS]
            require_unused(doc, op["id"])
            if request["report_context"] != report:
                raise Fault("report_conflict", report=report)
            if creating:
                target = request["subject"]
                if target["id"] not in (puzzles if target["kind"] == "puzzle" else ideas):
                    raise Fault("not_found")
                if target["kind"] == "idea" and target["id"] in doc["transfers"]:
                    raise Fault("operation_conflict")
                return dict(subject=target, text=request["text"], created_at=utc(), deleted_at=None,
                            revision=1, create_payload_sha256=op["payload_sha256"], last_operation=op)
            if not entry:
                raise Fault("not_found")
            if request["expected_revision"] != 1:
                raise Fault("revision_conflict", current_revision=entry["revision"])
            if entry["deleted_at"] is not None:
                return None
            return entry | dict(text=None, revision=2, deleted_at=utc(), last_operation=op)

        marker = dict(kind=kind, comment_id=comment_id, operation_id=op["id"],
                      payload_sha256=op["payload_sha256"], report=request["report_context"])
        after, repeated, _ = service.transact(Change(COMMENTS, comment_id, replay, apply, marker))
        entry = after.docs[COMMENTS]["entries"][comment_id]
        if entry["revision"] == 2 and (creating or entry["last_operation"] != op):
            outcome = "already_deleted"
        elif repeated:
            outcome = "replayed"
        else:
            outcome = "created" if creating else "deleted"
        return dict(api_version=1, operation_id=op["id"], comment_id=comment_id, revision=entry["revision"],
                    outcome=outcome, data_head=after.head, report=report, observed_at=utc(),
                    comments=projection(after, puzzles, ideas))
