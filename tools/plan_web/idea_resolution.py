"""Read resolution requests and bind them to commits in the Git history."""
from dataclasses import dataclass
from pathlib import PurePosixPath
import subprocess

from server.plan_web import admin
from server.plan_web.contracts import SHA, UUID, check, decode, fields, number, resolution, token
from tools.ci_paths import IDEA_REQUESTS, idea_request_path
from . import model

FORMAT = "picross-plan-web-idea-resolution-batch-v1"
MAX_BYTES = 64 * 1024


class RequestError(ValueError):
    """A validation error safe to display in the Actions log."""


@dataclass(frozen=True)
class Batch:
    identifier: str
    integration: str
    observed_data_head: str
    requests: tuple


def parse_batch(raw, identifier, integration):
    token(identifier, UUID)
    token(integration, SHA)
    check(len(raw) <= MAX_BYTES and raw.endswith(b"\n") and b"\r" not in raw)
    obj = decode(raw.decode("utf-8"))
    fields(obj, "format batch_id observed_data_head decisions")
    check(obj["format"] == FORMAT and obj["batch_id"] == identifier)
    token(obj["observed_data_head"], SHA)
    check(type(obj["decisions"]) is list and obj["decisions"])
    entries, operations, requests = set(), set(), []
    for row in obj["decisions"]:
        fields(row, "entry_id expected_revision operation_id status resolution")
        token(row["entry_id"], UUID)
        token(row["operation_id"], UUID)
        number(row["expected_revision"])
        check(row["entry_id"] not in entries and row["operation_id"] not in operations)
        entries.add(row["entry_id"])
        operations.add(row["operation_id"])
        result = row["resolution"]
        if row["status"] == "accepted":
            check(type(result) is dict and result.keys() in ({"candidate_id"}, {"candidate_id", "integration_commit"}))
            if "integration_commit" in result:
                token(result["integration_commit"], SHA)
                check(result["integration_commit"] != integration)
            else:
                result = result | {"integration_commit": integration}
        resolution(row["status"], result, row["entry_id"])
        requests.append(row | {"resolution": result})
    return Batch(identifier, integration, obj["observed_data_head"], tuple(requests))


class GitSource:
    """Local, commit-bound implementation of the read interface used by verify_closure."""

    def __init__(self, root, main):
        token(main, SHA)
        self.root, self.main = root, main

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, stderr=subprocess.PIPE)

    def head(self, branch="main"):
        check(branch == "main")
        return self.main

    def contains(self, ancestor, head):
        token(ancestor, SHA)
        token(head, SHA)
        result = subprocess.run(["git", "merge-base", "--is-ancestor", ancestor, head],
                                cwd=self.root, capture_output=True)
        check(result.returncode in (0, 1))
        return result.returncode == 0

    def history(self, ref, *paths):
        return self.git("log", "--first-parent", "--format=%H", ref, "--", *paths).decode().splitlines()

    def parent(self, commit):
        return self.git("rev-parse", commit + "^1").decode().strip()

    def tree(self, commit):
        token(commit, SHA)
        raw = self.git("ls-tree", "-rlz", commit, "--", model.IDEAS, model.PLAN,
                       "tools/plan_web/candidates.json", "content/categories.json", "content/puzzles")
        rows = {}
        for item in raw.split(b"\0")[:-1]:
            meta, path = item.split(b"\t", 1)
            mode, kind, oid, size = meta.decode().split()
            rows[path.decode()] = dict(mode=mode, type=kind, sha=oid, size=size)
        return [], rows

    def bytes(self, ref):
        check(ref["mode"] == "100644" and ref["type"] == "blob")
        return self.git("cat-file", "blob", ref["sha"])

    def changes(self, before, after):
        token(before, SHA)
        token(after, SHA)
        raw = self.git("diff", "--raw", "--no-abbrev", "--no-renames", "-z", before, after, "--", IDEA_REQUESTS)
        rows = iter(raw.split(b"\0")[:-1])
        for meta, name in zip(rows, rows, strict=True):
            path = name.decode("utf-8")
            old_mode, new_mode, _, _, change = meta[1:].decode().split()
            if not idea_request_path(path) or {old_mode, new_mode} != {"000000", "100644"}:
                raise RequestError("Invalid path, mode or modification in resolution request directory")
            check(change in ("A", "D"))
            yield path, change

    def batch(self, path, commit):
        check(idea_request_path(path))
        identifier = PurePosixPath(path).stem
        spec = f"{commit}:{path}"
        try:
            check(int(self.git("cat-file", "-s", spec)) <= MAX_BYTES)
            return parse_batch(self.git("cat-file", "blob", spec), identifier, commit)
        except (ValueError, KeyError, TypeError) as exc:
            raise RequestError(f"Invalid resolution batch {identifier} at {commit}") from exc


def check_new(source, path, parent):
    # Look through side history as well: removing a file retires its UUID.
    if source.git("log", "--full-history", "--format=%H", "-1", parent, "--", path):
        raise RequestError("Resolution batch ID already used: " + PurePosixPath(path).stem)


def active(source, path, integration):
    if source.history(f"{integration}..{source.main}", path):
        raise RequestError("Resolution batch changed or withdrawn: " + PurePosixPath(path).stem)


def push_batches(source, before, head):
    if head not in source.history(source.main) or not source.contains(before, head):
        raise RequestError("Push range is not on current main")
    commits = list(reversed(source.history(f"{before}..{head}")))
    pending = {}
    parent = before
    for commit in commits:
        if source.parent(commit) != parent:
            raise RequestError("Push base is outside the first-parent main history")
        for path, change in source.changes(parent, commit):
            if change == "A":
                check_new(source, path, parent)
                pending[path] = commit
            else:
                pending.pop(path, None)
        parent = commit
    batches = []
    for path, commit in pending.items():
        active(source, path, commit)
        batches.append(source.batch(path, commit))
    return tuple(batches)


def recovery_batch(source, identifier, integration):
    token(identifier, UUID)
    token(integration, SHA)
    if integration not in source.history(source.main):
        raise RequestError("Recovery commit is outside the first-parent main history")
    path = f"{IDEA_REQUESTS}/{identifier}.json"
    parent = source.parent(integration)
    if (path, "A") not in list(source.changes(parent, integration)):
        raise RequestError("Recovery commit did not introduce the batch")
    active(source, path, integration)
    check_new(source, path, parent)
    return source.batch(path, integration)


def verify_history(source, batch):
    history = None
    for request in batch.requests:
        if request["status"] == "accepted":
            integration = request["resolution"]["integration_commit"]
            if integration != batch.integration:
                if history is None:
                    history = set(source.history(batch.integration))
                if integration not in history:
                    raise RequestError(f"Historical integration is outside main for batch {batch.identifier}")


def verify_main_references(source, batch):
    verify_history(source, batch)
    for request in batch.requests:
        status, result = request["status"], request["resolution"]
        if status == "duplicate" and result["kind"] == "inbox":
            continue
        try:
            admin.verify_closure(source, None, request["entry_id"], status, result)
        except (ValueError, LookupError, TypeError) as exc:
            raise RequestError(f"Invalid main reference in batch {batch.identifier}, entry {request['entry_id']}") from exc


def validate_pr(root, base, tested):
    source = GitSource(root, tested)
    batches = [source.batch(path, tested) for path, change in source.changes(base, tested) if change == "A"]
    if any(row["status"] == "accepted" and row["resolution"]["integration_commit"] != tested
           for batch in batches for row in batch.requests):
        # Only a historical backfill needs ancestry beyond the shallow PR test merge.
        if source.git("rev-parse", "--is-shallow-repository").strip() == b"true":
            source.git("fetch", "--unshallow", "--no-tags", "origin", "refs/heads/main")
    for batch in batches:
        verify_main_references(source, batch)
    return len(batches)
