"""Revision-bound planning actions. Every successful response uses a fresh data head."""
from copy import deepcopy
from dataclasses import dataclass

from .contracts import (Fault, COMMENTS, INBOX, RES, ID, PUZZLE, UUID, check, context, fields, number,
                        operation, plaintext, reason, reservation_allowed, resolution, serialized, token, utc)


@dataclass
class Change:
    path: str
    identifier: str
    replay: object
    apply: object
    marker: object = None
    collection: str = "entries"


def idea_view(identifier, entry):
    return {"entry_id": identifier, **{k: v for k, v in entry.items() if k != "last_operation"}}


def reservation_view(identifier, entry, puzzles, chapters):
    chapter = entry["chapter_id"]
    issue = reason(puzzles, chapters, identifier, chapter)
    validity = "cleared" if chapter is None else "needs_review" if issue else "valid"
    return dict(puzzle_id=identifier, chapter_id=chapter, chapter_name=chapters.get(chapter),
                revision=entry["revision"], updated_at=entry["updated_at"], validity=validity, reason=issue)


def open_ideas(snapshot):
    entries = snapshot.docs[INBOX]["entries"]
    # Stable second sort retains ascending IDs within each UTC second.
    ids = sorted(key for key, entry in entries.items() if entry["status"] == "open")
    ids.sort(key=lambda key: entries[key]["created_at"], reverse=True)
    return [{"entry_id": key, "name": entries[key]["name"]} for key in ids]


def reservations(snapshot, puzzles, chapters):
    return [reservation_view(key, entry, puzzles, chapters)
            for key, entry in snapshot.docs[RES]["entries"].items()]


def current_revision(entry):
    return entry["revision"] if entry else 0


def same_operation(entry, op):
    if entry and entry["last_operation"] and entry["last_operation"]["id"] == op["id"]:
        if entry["last_operation"] != op:
            raise Fault("operation_conflict", current_revision=entry["revision"])
        return True
    return False


def expect(entry, revision):
    if current_revision(entry) != revision:
        raise Fault("revision_conflict", current_revision=current_revision(entry))


class Service:
    def __init__(self, provider, runtime):
        self.provider = provider
        self.runtime = runtime

    def recover(self, snapshot, retry=None, *, proven_parent=None):
        pending = self.runtime.pending()
        if pending is None:
            return
        if pending["kind"] == "initialization":
            target = self.provider.read(pending["target_commit"])
            if (target.docs[RES]["migration"]["source_main"] != pending["source_main"]
                    or snapshot.docs[RES]["migration"] != target.docs[RES]["migration"]
                    or not self.provider.contains(target.head, snapshot.head)):
                raise Fault("write_unconfirmed", retryable=True)
        elif pending["expected_head"] == snapshot.head:
            if retry and retry == {k: v for k, v in pending.items() if k not in ("expected_head", "started_at")}:
                return
            raise Fault("write_unconfirmed", retryable=True)
        elif (pending["expected_head"] != proven_parent and pending["expected_head"] not in snapshot.parents
              and not self.provider.contains(pending["expected_head"], snapshot.head)):
            raise Fault("data_invalid")
        check(self.runtime.pending() == pending)
        self.runtime.write_marker(None)

    def transact(self, change):
        provider = self.provider
        before = provider.read()
        if change.marker:
            self.recover(before, change.marker)
        for attempt in range(3):
            if change.path == COMMENTS and COMMENTS not in before.docs:
                raise Fault("comments_not_initialized")
            doc = before.docs[change.path]
            entry = doc[change.collection].get(change.identifier)
            if change.replay(entry):
                return before, True, current_revision(entry)
            replacement = change.apply(entry, before)
            if replacement is None:
                return before, True, current_revision(entry)
            updated = deepcopy(doc)
            updated[change.collection][change.identifier] = replacement
            raw = serialized(change.path, updated)
            if change.marker:
                self.runtime.write_marker(change.marker | {"expected_head": before.head, "started_at": utc()})
            try:
                oid = provider.commit(before.head, change.path, raw)
            except Fault as exc:
                if exc.code == "rate_limited":
                    raise
                oid = None
            except (OSError, KeyError, ValueError, TypeError):
                oid = None
            try:
                after = provider.read()
                if oid:
                    written = after if after.head == oid else provider.read(oid)
                    if written.parents != [before.head] or written.blobs != before.blobs | {change.path: raw}:
                        raise Fault("data_invalid")
                    if oid != after.head and oid not in after.parents and not provider.contains(oid, after.head):
                        raise Fault("write_unconfirmed", retryable=True)
                if change.marker and after.head != before.head:
                    self.recover(after, proven_parent=before.head if oid else None)
            except Fault as exc:
                if exc.code in ("data_invalid", "rate_limited"):
                    raise
                raise Fault("write_unconfirmed", retryable=True) from exc
            current = after.docs[change.path][change.collection].get(change.identifier)
            if oid:
                return after, False, replacement["revision"]
            if change.replay(current):
                # The reply was lost. Independently bind the actual commit to its
                # expected tree before acknowledging this attempt as a write.
                candidate = after
                while candidate.parents != [before.head]:
                    if len(candidate.parents) != 1 or candidate.head == before.head:
                        raise Fault("write_unconfirmed", retryable=True)
                    candidate = provider.read(candidate.parents[0])
                if candidate.blobs != before.blobs | {change.path: raw}:
                    # An equivalent concurrent request can win with its own time.
                    if not change.replay(candidate.docs[change.path][change.collection].get(change.identifier)):
                        raise Fault("write_unconfirmed", retryable=True)
                    allowed = deepcopy(doc)
                    allowed[change.collection][change.identifier] = candidate.docs[change.path][change.collection][change.identifier]
                    if candidate.blobs != before.blobs | {change.path: serialized(change.path, allowed)}:
                        raise Fault("data_invalid")
                return after, False, replacement["revision"]
            if current != entry and change.path != COMMENTS:
                raise Fault("revision_conflict", current_revision=current_revision(current))
            if attempt == 2:
                if before.head == after.head:
                    raise Fault("write_unconfirmed", retryable=True)
                raise Fault("write_conflict")
            before = after
        raise AssertionError("unreachable")

    def state(self, *, expanded=False, comments=False):
        from .comments import projection
        with self.runtime.report() as (report, puzzles, chapters, ideas):
            snapshot = self.provider.read()
            result = dict(api_version=1, report=report, data_head=snapshot.head, observed_at=utc(),
                          reservations=reservations(snapshot, puzzles, chapters))
            if expanded:
                result["open_ideas"] = open_ideas(snapshot)
            if comments:
                result["comments"] = projection(snapshot, puzzles, ideas)
            return result

    def ideas(self):
        snapshot = self.provider.read()
        return dict(api_version=1, data_head=snapshot.head, observed_at=utc(), open_ideas=open_ideas(snapshot))

    def reserve(self, identifier, request, *, expanded=False):
        fields(request, "operation_id expected_revision chapter_id report")
        token(identifier, PUZZLE)
        number(request["expected_revision"], 0)
        context(request["report"])
        chapter = request["chapter_id"]
        if chapter is not None:
            token(chapter, ID)
        op = operation(request["operation_id"], {"kind": "reservation", "puzzle_id": identifier,
                       **{k: v for k, v in request.items() if k != "operation_id"}})
        with self.runtime.report() as (report, puzzles, chapters, _), self.runtime.writer():
            def apply(entry, snapshot):
                if request["report"] != report:
                    raise Fault("report_conflict", report=report)
                expect(entry, request["expected_revision"])
                if identifier not in puzzles and not (entry and chapter is None):
                    raise Fault("not_found")
                if not reservation_allowed(puzzles, chapters, identifier, chapter):
                    raise Fault("chapter_not_eligible")
                return dict(chapter_id=chapter, revision=current_revision(entry) + 1, updated_at=utc(),
                            report_context=report, last_operation=op)

            marker = dict(kind="reservation", operation_id=op["id"], puzzle_id=identifier,
                          payload_sha256=op["payload_sha256"], report=request["report"])
            after, replayed, revision = self.transact(Change(RES, identifier, lambda e: same_operation(e, op),
                                                             apply, marker))
            view = reservation_view(identifier, after.docs[RES]["entries"][identifier], puzzles, chapters)
            result = dict(api_version=1, operation_id=op["id"], replayed=replayed, applied_revision=revision,
                          data_head=after.head, report=report, entry=view)
            if expanded:
                result.update(observed_at=utc(), reservations=reservations(after, puzzles, chapters),
                              open_ideas=open_ideas(after))
            return result

    def idea(self, identifier):
        token(identifier, UUID)
        snapshot = self.provider.read()
        entry = snapshot.docs[INBOX]["entries"].get(identifier)
        if entry is None:
            raise Fault("not_found")
        return dict(api_version=1, replayed=False, data_head=snapshot.head, entry=idea_view(identifier, entry))

    def submit(self, request, *, expanded=False):
        pending = self.runtime.pending()
        if pending and pending["kind"] == "initialization":
            raise Fault("service_unavailable")
        fields(request, "request_id name")
        identifier = request["request_id"]
        token(identifier, UUID)
        check(isinstance(request["name"], str))
        try:
            name = plaintext(request["name"], 160)
        except ValueError as exc:
            raise Fault("invalid_name") from exc

        def replay(entry):
            if entry and entry["name"] != name:
                raise Fault("operation_conflict", current_revision=entry["revision"])
            return bool(entry)

        def create(entry, snapshot):
            now = utc()
            return dict(name=name, created_at=now, updated_at=now, revision=1, status="open",
                        resolution=None, last_operation=None)

        after, replayed, _ = self.transact(Change(INBOX, identifier, replay, create))
        result = dict(api_version=1, replayed=replayed, data_head=after.head,
                      entry=idea_view(identifier, after.docs[INBOX]["entries"][identifier]))
        if expanded:
            result.update(observed_at=utc(), open_ideas=open_ideas(after))
        return result

    def resolve(self, request, verify, *, with_confirmation=False):
        fields(request, "entry_id expected_revision operation_id status resolution")
        identifier, status, result = request["entry_id"], request["status"], request["resolution"]
        token(identifier, UUID)
        number(request["expected_revision"])
        resolution(status, result, identifier)
        op = operation(request["operation_id"], {"kind": "idea-resolution",
                       **{k: v for k, v in request.items() if k != "operation_id"}})

        def apply(entry, snapshot):
            if entry is None:
                raise Fault("not_found")
            expect(entry, request["expected_revision"])
            if entry["status"] != "open":
                raise Fault("operation_conflict")
            verify(snapshot, identifier, status, result)
            return entry | dict(updated_at=utc(), revision=entry["revision"] + 1, status=status,
                                resolution=result, last_operation=op)

        after, replayed, revision = self.transact(Change(INBOX, identifier, lambda e: same_operation(e, op), apply))
        entry = after.docs[INBOX]["entries"][identifier]
        if with_confirmation:
            if not (same_operation(entry, op) and entry["status"] == status and entry["resolution"] == result
                    and revision == entry["revision"] == request["expected_revision"] + 1):
                raise Fault("write_unconfirmed", retryable=True)
            return dict(replayed=replayed, data_head=after.head, revision=revision)
        return idea_view(identifier, entry)
