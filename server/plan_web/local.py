"""POSIX locks and durable replacement. The publication lock is shared with the activator."""
from contextlib import contextmanager
import os
from pathlib import Path
import tempfile
import time

from tools.plan_web import publication
from .contracts import Fault, decode, encode, fields, token, UUID, SHA, HASH, PUZZLE, context, timestamp, check

PENDING = "picross-plan-web-pending-v1"


@contextmanager
def locked(path, *, shared=False, timeout=12):
    import fcntl
    deadline = time.monotonic() + timeout
    with path.open("rb" if shared else "a+b") as stream:
        while True:
            try:
                fcntl.flock(stream, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise Fault("service_unavailable", retryable=True)
                time.sleep(.025)
        yield


def atomic(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        name = Path(stream.name)
        try:
            stream.write(encode(value))
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            name.unlink(missing_ok=True)
            raise
    try:
        os.replace(name, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        name.unlink(missing_ok=True)


class Runtime:
    def __init__(self, root, state):
        self.root, self.state = Path(root), Path(state)
        check(self.root.is_absolute() and self.state.is_absolute()
              and not self.state.resolve().is_relative_to(self.root.resolve()))
        self.marker = self.state / "pending.json"

    def write_marker(self, op):
        atomic(self.marker, {"format": PENDING, "operation": op})

    def pending(self):
        try:
            obj = decode(self.marker.read_bytes().decode())
            fields(obj, "format operation")
            check(obj["format"] == PENDING)
            op = obj["operation"]
            if op is not None:
                if op["kind"] == "initialization":
                    fields(op, "kind target_commit source_main report started_at")
                    token(op["target_commit"], SHA)
                    token(op["source_main"], SHA)
                else:
                    check(op["kind"] in ("reservation", "comment_create", "comment_delete"))
                    key = "puzzle_id" if op["kind"] == "reservation" else "comment_id"
                    fields(op, f"kind expected_head operation_id {key} payload_sha256 report started_at")
                    token(op["expected_head"], SHA)
                    token(op["operation_id"], UUID)
                    token(op[key], PUZZLE if key == "puzzle_id" else UUID)
                    token(op["payload_sha256"], HASH)
                context(op["report"])
                timestamp(op["started_at"])
            return op
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise Fault("service_unavailable") from exc

    @contextmanager
    def report(self):
        try:
            with locked(self.root / ".plan-web.lock", shared=True):
                try:
                    identifier = publication.active_identifier(self.root / "index.html")
                    check(identifier)
                    folder = self.root / "snapshots" / identifier
                    check(folder.resolve() == folder and not (folder / publication.MANIFEST).is_symlink())
                    snapshot, data, manifest_hash = publication.validate(folder, with_report=True)
                    check(publication.publication_id(snapshot) == identifier)
                    if data["format"] not in publication.WRITABLE_REPORT_FORMATS:
                        raise Fault("report_incompatible")
                    report = {"snapshot_id": identifier, "manifest_sha256": manifest_hash}
                    puzzles = {row["id"]: row for row in data["puzzles"]}
                    ideas = {row["id"] for row in data["candidates"]}
                    chapters = {row["id"]: row["name"] for row in data["chapters"]}
                except (ValueError, KeyError, TypeError, OSError) as exc:
                    raise Fault("report_unavailable") from exc
                yield report, puzzles, chapters, ideas
        except FileNotFoundError as exc:
            raise Fault("report_unavailable") from exc

    def writer(self):
        return locked(self.state / "writer.lock")
