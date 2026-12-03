"""GitHub transport. Only the two planning documents can enter a data commit."""
import base64
from dataclasses import dataclass
import hashlib
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPRedirectHandler, Request

from .contracts import (FORMATS, RES, INBOX, LIMIT, SHA, Fault, check, decode,
                        document, serialized, token)

BRANCH = "plan-web-data"
MUTATION = """mutation PlanWrite($input: CreateCommitOnBranchInput!) {
  createCommitOnBranch(input: $input) { commit { oid } }
}"""


class StaleHead(Fault):
    """The provider explicitly rejected the expected branch head."""
    def __init__(self):
        super().__init__("write_conflict")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


@dataclass
class Snapshot:
    head: str
    parents: list
    blobs: dict
    docs: dict


class GitHub:
    def __init__(self, repository, credential):
        token(repository, r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+")
        check(credential and not any(c.isspace() for c in credential))
        self.repository = repository
        self.credential = credential
        self.http = build_opener(NoRedirect)

    def call(self, endpoint, payload=None):
        url = "https://api.github.com" + (endpoint if endpoint == "/graphql" else
                                          "/repos/" + self.repository + endpoint)
        request = Request(url, None if payload is None else json.dumps(payload).encode(),
                          headers={"Authorization": "Bearer " + self.credential,
                                   "Accept": "application/vnd.github+json", "Content-Type": "application/json",
                                   "User-Agent": "picross-plan-web"})
        try:
            with self.http.open(request, timeout=8) as response:
                raw = response.read(2 * LIMIT + 1)
                check(len(raw) <= 2 * LIMIT)
                return decode(raw.decode("utf-8"))
        except (URLError, OSError, ValueError) as exc:
            raise Fault("upstream_unavailable", retryable=True) from exc

    def head(self, branch=BRANCH, *, optional=False):
        check(branch in (BRANCH, "main"))
        try:
            ref = self.call("/git/ref/heads/" + branch)
        except Fault as exc:
            if optional and isinstance(exc.__cause__, HTTPError) and exc.__cause__.code == 404:
                return None
            raise
        check(ref["ref"] == "refs/heads/" + branch and ref["object"]["type"] == "commit")
        result = ref["object"]["sha"]
        token(result, SHA)
        return result

    def tree(self, commit):
        token(commit, SHA)
        meta = self.call("/git/commits/" + commit)
        check(meta["sha"] == commit)
        tree_id = meta["tree"]["sha"]
        token(tree_id, SHA)
        tree = self.call("/git/trees/" + tree_id + "?recursive=1")
        check(tree["sha"] == tree_id and tree["truncated"] is False)
        rows = {r["path"]: r for r in tree["tree"]}
        check(len(rows) == len(tree["tree"]))
        return [p["sha"] for p in meta["parents"]], rows

    def bytes(self, ref):
        check(ref["mode"] == "100644" and ref["type"] == "blob")
        if ref["size"] > LIMIT:
            raise Fault("capacity_exceeded")
        sha = ref["sha"]
        token(sha, SHA)
        obj = self.call("/git/blobs/" + sha)
        check(obj["sha"] == sha and obj["encoding"] == "base64")
        raw = base64.b64decode("".join(obj["content"].split()), validate=True)
        check(len(raw) == ref["size"] == obj["size"]
              and hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == sha)
        return raw

    def read(self, commit=None):
        commit = commit or self.head()
        try:
            parents, tree = self.tree(commit)
            check(tree.keys() == {"planning", RES, INBOX} and tree["planning"]["type"] == "tree"
                  and tree["planning"]["mode"] == "040000")
            blobs = {path: self.bytes(tree[path]) for path in FORMATS}
            return Snapshot(commit, parents, blobs, {p: document(p, b) for p, b in blobs.items()})
        except (ValueError, KeyError, TypeError) as exc:
            raise Fault("data_invalid") from exc

    def contains(self, ancestor, head):
        token(ancestor, SHA)
        token(head, SHA)
        if ancestor == head:
            return True
        comparison = self.call("/compare/" + ancestor + "..." + head + "?per_page=1")
        return comparison["status"] == "ahead" and comparison["merge_base_commit"]["sha"] == ancestor

    def commit(self, expected, path, raw):
        token(expected, SHA)
        check(path in FORMATS)
        document(path, raw)
        data = {"branch": {"repositoryNameWithOwner": self.repository, "branchName": BRANCH},
                "expectedHeadOid": expected, "message": {"headline": "Update planning data"},
                "fileChanges": {"additions": [{"path": path, "contents": base64.b64encode(raw).decode()}]}}
        result = self.call("/graphql", {"query": MUTATION, "variables": {"input": data}})
        if result.get("errors"):
            for error in result["errors"]:
                if error.get("type") == "STALE_DATA" or re.search(
                    r"expected (?:the )?branch to point to [0-9a-f]{7,40} but",
                    error.get("message", ""), re.I
                ):
                    raise StaleHead()
                # GitHub can reject the concurrent ref update with FORBIDDEN
                # rather than STALE_DATA. Require the exact mutation and
                # expected SHA; ordinary permission errors remain unconfirmed.
                if error.get("type") == "FORBIDDEN" and error.get("path") == ["createCommitOnBranch"]:
                    conflict = re.fullmatch(
                        rf"is at ({SHA}) but expected ({SHA})", error.get("message", "")
                    )
                    if conflict and conflict.group(2) == expected and conflict.group(1) != expected:
                        raise StaleHead()
            raise Fault("write_unconfirmed", retryable=True)
        oid = result["data"]["createCommitOnBranch"]["commit"]["oid"]
        token(oid, SHA)
        return oid

    def prepare_root(self, docs):
        check(docs.keys() == FORMATS.keys())
        tree = self.call("/git/trees", {"tree": [
            {"path": p, "mode": "100644", "type": "blob", "content": serialized(p, docs[p]).decode()}
            for p in FORMATS]})
        commit = self.call("/git/commits", {"message": "Initialize planning data", "tree": tree["sha"], "parents": []})
        snapshot = self.read(commit["sha"])
        check(snapshot.parents == [] and snapshot.blobs == {p: serialized(p, docs[p]) for p in FORMATS})
        return snapshot

    def create_ref(self, commit):
        token(commit, SHA)
        self.call("/git/refs", {"ref": "refs/heads/" + BRANCH, "sha": commit})
