"""GitHub transport. Only the fixed planning documents can enter a data commit."""
import base64
from collections import Counter, OrderedDict
from dataclasses import dataclass
import hashlib
import json
import re
from threading import Lock
import time
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPRedirectHandler, Request

from .contracts import (FORMATS, COMMENTS, LIMIT, SHA, Fault, check, decode,
                        document, serialized, token)

BRANCH = "plan-web-data"
MUTATION = """mutation PlanWrite($input: CreateCommitOnBranchInput!) {
  createCommitOnBranch(input: $input) { commit { oid } }
}"""


SNAPSHOT = """fragment Snapshot on Commit {
  oid
  parents(first: 1) { totalCount pageInfo { hasNextPage } nodes { oid } }
  tree { oid entries { name mode type oid object {
    ... on Tree { oid entries { name mode type oid object {
      ... on Blob { oid byteSize isTruncated text }
    } } }
  } } }
}"""
READ_REF = """query PlanRead($owner: String!, $name: String!) {
  rateLimit { cost }
  repository(owner: $owner, name: $name) {
    nameWithOwner ref(qualifiedName: "refs/heads/plan-web-data") { prefix name target { ...Snapshot } }
  }
}""" + SNAPSHOT
READ_OID = """query PlanCommit($owner: String!, $name: String!, $oid: GitObjectID!) {
  rateLimit { cost }
  repository(owner: $owner, name: $name) { nameWithOwner object(oid: $oid) { ...Snapshot } }
}""" + SNAPSHOT


def git_oid(kind, raw):
    return hashlib.sha1(f"{kind} {len(raw)}\0".encode() + raw).hexdigest()


def entries(tree, expected_names, mode, kind):
    """Rebuild the tiny Git tree to detect omitted entries as well as extra ones."""
    rows = {r["name"]: r for r in tree["entries"]}
    check(len(rows) == len(tree["entries"]) and rows.keys() == expected_names)
    body = bytearray()
    for name, row in sorted(rows.items()):
        check(row["mode"] == mode and row["type"] == kind and row["oid"] == row["object"]["oid"])
        token(row["oid"], SHA)
        body.extend(f"{mode:o} {name}\0".encode() + bytes.fromhex(row["oid"]))
    check(git_oid("tree", body) == tree["oid"])
    return rows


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
        self.lock = Lock()
        self.cache = OrderedDict()
        self.cache_bytes = 0
        self.cache_limit = 2 * LIMIT
        self.calls = Counter()
        self.quota = Counter()
        self.retry_at = 0

    def usage(self):
        with self.lock:
            return dict(calls=dict(self.calls), quota=dict(self.quota))

    def observe_limits(self, api, headers, *, limited=False):
        now = time.time()
        def integer(key):
            value = headers.get(key, "")
            return int(value) if re.fullmatch(r"[0-9]{1,14}", value) else None

        remaining, reset = integer("X-RateLimit-Remaining"), integer("X-RateLimit-Reset")
        delay = integer("Retry-After")
        if remaining == 0 and reset:
            delay = max(delay or 0, int(reset - now) + 1)
        if limited and (delay is None or delay <= 0):
            delay = 60
        with self.lock:
            if remaining is not None:
                self.quota[api + "_remaining"] = remaining
            if reset is not None:
                self.quota[api + "_reset"] = reset
            if delay:
                self.retry_at = max(self.retry_at, now + delay)
        return delay

    def call(self, endpoint, payload=None):
        url = "https://api.github.com" + (endpoint if endpoint == "/graphql" else
                                          "/repos/" + self.repository + endpoint)
        request = Request(url, None if payload is None else json.dumps(payload).encode(),
                          headers={"Authorization": "Bearer " + self.credential,
                                   "Accept": "application/vnd.github+json", "Content-Type": "application/json",
                                   "User-Agent": "picross-plan-web"})
        api = "graphql" if endpoint == "/graphql" else "rest"
        with self.lock:
            wait = self.retry_at - time.time()
            if wait > 0:
                raise Fault("rate_limited", retryable=True, retry_after_seconds=int(wait) + 1)
            self.calls[api] += 1
        try:
            with self.http.open(request, timeout=8) as response:
                # JSON escaping can expand three complete UTF-8 documents on the wire.
                ceiling = 18 * LIMIT + 65536 if api == "graphql" else 2 * LIMIT
                raw = response.read(ceiling + 1)
                check(len(raw) <= ceiling)
                result = decode(raw.decode("utf-8"))
                limited = api == "graphql" and any(
                    e.get("type") == "RATE_LIMITED" for e in result.get("errors", []))
                delay = self.observe_limits(api, response.headers, limited=limited)
                if limited:
                    raise Fault("rate_limited", retryable=True, retry_after_seconds=delay)
                return result
        except HTTPError as exc:
            limited = exc.code == 429 or (exc.code == 403 and (
                exc.headers.get("Retry-After") or exc.headers.get("X-RateLimit-Remaining") == "0"
                or b"rate limit" in exc.read(4096).lower()))
            delay = self.observe_limits(api, exc.headers, limited=limited)
            if limited:
                raise Fault("rate_limited", retryable=True, retry_after_seconds=delay) from exc
            raise Fault("upstream_unavailable", retryable=True) from exc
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

    def blob_bytes(self, obj):
        oid, size = obj["oid"], obj["byteSize"]
        check(type(size) is int and size >= 0 and type(obj["isTruncated"]) is bool)
        if size > LIMIT:
            raise Fault("capacity_exceeded")
        if obj["isTruncated"] or obj["text"] is None:
            with self.lock:
                raw = self.cache.get(oid)
                if raw is not None:
                    self.cache.move_to_end(oid)
            if raw is None:
                raw = self.bytes(dict(mode="100644", type="blob", sha=oid, size=size))
        else:
            check(isinstance(obj["text"], str))
            raw = obj["text"].encode("utf-8")
        check(len(raw) == size and git_oid("blob", raw) == oid)
        return raw

    def read(self, commit=None):
        owner, name = self.repository.split("/")
        variables = dict(owner=owner, name=name)
        if commit is not None:
            token(commit, SHA)
            variables["oid"] = commit
        result = self.call("/graphql", {"query": READ_OID if commit else READ_REF, "variables": variables})
        try:
            if result.get("errors"):
                raise Fault("upstream_unavailable", retryable=True)
            data = result["data"]
            repository = data["repository"]
            check(repository["nameWithOwner"].lower() == self.repository.lower())
            if commit:
                target = repository["object"]
                check(target["oid"] == commit)
            else:
                ref = repository["ref"]
                check(ref["prefix"] == "refs/heads/" and ref["name"] == BRANCH)
                target = ref["target"]
            head = target["oid"]
            token(head, SHA)
            connection = target["parents"]
            parents = [node["oid"] for node in connection["nodes"]]
            check(connection["pageInfo"]["hasNextPage"] is False and type(connection["totalCount"]) is int
                  and connection["totalCount"] == len(parents) <= 1)
            for parent in parents:
                token(parent, SHA)
                check(parent != head)
            root = entries(target["tree"], {"planning"}, 0o40000, "tree")
            folder = root["planning"]["object"]
            paths = set(FORMATS)
            if len(folder["entries"]) == 2:
                paths.remove(COMMENTS)
            files = entries(folder, {p.split("/")[1] for p in paths}, 0o100644, "blob")
            blobs = {"planning/" + k: self.blob_bytes(row["object"]) for k, row in files.items()}
            docs = {p: document(p, raw) for p, raw in blobs.items()}
            cost = data["rateLimit"]["cost"]
            check(type(cost) is int and cost >= 0)
            with self.lock:
                self.quota["read_points"] += cost
                for name, row in files.items():
                    oid = row["oid"]
                    if oid not in self.cache:
                        raw = blobs["planning/" + name]
                        self.cache[oid] = raw
                        self.cache_bytes += len(raw)
                while self.cache_bytes > self.cache_limit or len(self.cache) > 256:
                    self.cache_bytes -= len(self.cache.popitem(last=False)[1])
            return Snapshot(head, parents, blobs, docs)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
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
