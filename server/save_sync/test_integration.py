"""Synthetic black-box acceptance run against two private Compose projects."""

import concurrent.futures
import copy
import hashlib
import http.client
import json
import os
import platform
import secrets
import subprocess
import sys
import threading
import time
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def compact(obj):
    return json.dumps(obj, separators=(",", ":")).encode()


def run(args, env, **options):
    return subprocess.run(args, cwd=HERE, env=env, check=True, **options)


class Project:
    def __init__(self, name, image, password):
        self.env = dict(
            os.environ, COMPOSE_PROJECT_NAME=name, SYNC_DB_PASSWORD=password, SYNC_PORT="0", SYNC_IMAGE=image
        )
        self.port = None

    def compose(self, *args, capture=False):
        proc = run(["docker", "compose", *args], self.env, capture_output=capture, text=True)
        return proc.stdout.strip() if capture else None

    def up(self, *options):
        self.compose("up", "-d", "--wait", *options)
        self.port = int(self.compose("port", "api", "8000", capture=True).split(":")[-1])

    def admin(self, *args):
        return self.compose("exec", "-T", "api", "python", "-m", "sync.admin", *args, capture=True)

    def sql(self, statement):
        return self.compose(
            "exec",
            "-T",
            "db",
            "psql",
            "-XAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "picross",
            "-c",
            statement,
            capture=True,
        )

    def archive(self, operation, path, success=True):
        proc = subprocess.run(
            [sys.executable, "db_archive.py", operation, str(path)],
            env=self.env,
            cwd=HERE,
            check=False,
            capture_output=True,
        )
        if (proc.returncode == 0) != success:
            # Diagnostic identifiers only; archive rows and stderr may contain private data.
            errors = proc.stderr.decode(errors="replace").splitlines()
            category = next(
                (
                    code
                    for line in errors
                    if "ERROR:" in line
                    if (code := line.partition("ERROR:")[2].strip()).isalnum() and len(code) == 5
                ),
                "archive process",
            )
            raise AssertionError(f"{operation} returned {proc.returncode}: {category}")

    def down(self):
        self.compose("down", "--volumes", "--remove-orphans")


@dataclass
class Response:
    status: int
    raw: bytes
    generation: str | None
    headers: dict

    @property
    def body(self):
        return json.loads(self.raw) if self.raw else None


class Client:
    def __init__(self, project, name):
        self.project, self.name = project, name
        self.token = self.device = self.generation = self.code = None
        self.password = secrets.token_urlsafe(24)

    def http(self, method, path, body=None, status=200, headers=None, drop=False):
        data = body if isinstance(body, bytes) or body is None else compact(body)
        h = {"Content-Type": "application/json"}
        if self.token:
            h["Authorization"] = "Bearer " + self.token
        if self.generation:
            h["X-Picross-Generation"] = self.generation
        h.update(headers or {})
        conn = http.client.HTTPConnection("127.0.0.1", self.project.port, timeout=30)
        try:
            conn.request(method, path, body=data, headers=h)
            if drop:
                # Observe commit over a second transport, then close the first socket
                # without receiving even the status line. No test hook in the service.
                deadline = time.monotonic() + 15
                expected = json.loads(data)["request_seq"]
                while self.get("account")["last_request_seq"] != expected:
                    if time.monotonic() >= deadline:
                        raise AssertionError("Commit was not observed before disconnect")
                    time.sleep(0.02)
                return None
            res = conn.getresponse()
            result = Response(
                res.status, res.read(), res.getheader("X-Picross-Generation"), dict(res.getheaders())
            )
            assert res.getheader("Cache-Control") == "no-store"
            if path.startswith("/v1/"):
                assert result.generation
            if status is not None and result.status != status:
                code = result.body.get("code") if isinstance(result.body, dict) else None
                raise AssertionError(
                    f"{method} {path.split('?')[0]} expected {status}, got {result.status} ({code})"
                )
            return result
        finally:
            conn.close()

    def bind(self, response):
        data = response.body
        self.token, self.device, self.generation = data["token"], data["device_id"], response.generation
        if data["recovery_code"]:
            self.code = data["recovery_code"]

    def register(self):
        body = {
            "username": self.name,
            "password": self.password,
            "device_name": "synthetic",
            "invitation": self.project.admin("invite"),
        }
        self.bind(self.http("POST", "/v1/auth/register", body, 201))
        return body

    def login(self, status=200):
        res = self.http(
            "POST",
            "/v1/auth/login",
            {
                "username": self.name,
                "password": self.password,
                "device_id": self.device,
                "device_name": "technical client",
            },
            status,
        )
        if status == 200:
            self.bind(res)
        return res

    def get(self, path, status=200):
        return self.http("GET", "/v1/" + path, status=status).body

    def put(self, puzzle, seq, base, op, status=200, **fields):
        return self.http("POST", f"/v1/puzzles/{puzzle}/mutations", mutation(seq, base, op, **fields), status)


def mutation(seq, base, op, **fields):
    return dict(format="picross-sync/v1", request_seq=seq, base_server_revision=base, operation=op, **fields)


def save(puzzle, revision=1):
    return {
        "format": "picross-progress/v1",
        "definition_id": puzzle,
        "definition_revision": revision,
        "width": 2,
        "height": 1,
        "cells": [91, -1],
        "undo_used": True,
        "completed": False,
    }


def service(p, a):
    p.env["SYNC_ORIGINS"] = "https://picross.example"
    # Start with the actual previous schema and a real legacy slot, then migrate in place.
    p.compose("up", "-d", "--wait", "db")
    p.sql((HERE / "migrations/001.sql").read_text())
    legacy = str(uuid4())
    p.sql(f"""UPDATE instance SET version=2;
              INSERT INTO accounts(account_id,username,password_hash) VALUES ('{legacy}','migration-canary','unused');
              INSERT INTO puzzles VALUES ('{legacy}','legacy-slot',1);
              INSERT INTO versions(account_id,puzzle_id,server_revision,definition_revision,device_id,device_name,save)
              VALUES ('{legacy}','legacy-slot',1,1,gen_random_uuid(),'fixture','{json.dumps(save("legacy-slot"))}');""")
    p.up("--build")
    assert p.sql("SELECT version FROM instance") == "6"
    assert json.loads(p.sql("SELECT save FROM versions WHERE progress_space='' AND puzzle_id='legacy-slot'")) == save("legacy-slot")
    assert p.compose("port", "api", "8000", capture=True).startswith("127.0.0.1:")
    ports = json.loads(p.compose("ps", "--format", "json", "db", capture=True))
    if isinstance(ports, list):
        ports = ports[0]
    assert not any(x.get("PublishedPort") for x in (ports.get("Publishers") or []))
    p.admin("migrate")
    for health in ("live", "ready"):
        assert a.http("GET", "/health/" + health).body == {"status": "ok"}
    a.http("GET", "/health/live?extra=1", status=422)
    cross_origin = {
        "Origin": "https://picross.example",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Authorization, Content-Type, X-Picross-Generation",
    }
    preflight = a.http("OPTIONS", "/v1/auth/login", headers=cross_origin)
    assert preflight.headers["access-control-allow-origin"] == cross_origin["Origin"]
    denied = a.http(
        "OPTIONS", "/v1/auth/login", status=400, headers=dict(cross_origin, Origin="https://other.example")
    )
    assert "access-control-allow-origin" not in denied.headers
    p.sql("UPDATE instance SET version=99")
    try:
        assert a.http("GET", "/health/ready", status=503).body == {"status": "unavailable"}
        assert a.http("GET", "/health/live").body == {"status": "ok"}
    finally:
        p.sql("UPDATE instance SET version=6")
    api = a.http("GET", "/openapi.json").body
    assert len(api["paths"]) == 44 and api["paths"]["/v4/spaces/{space}/puzzles/{puzzle}/mutations"] and api["components"]["schemas"]["Save"]["additionalProperties"] is False
    headers = api["paths"]["/v1/account"]["get"]["responses"]["200"]["headers"]
    assert (
        headers["X-Picross-Generation"]["required"]
        and headers["Cache-Control"]["schema"]["const"] == "no-store"
    )
    print("PostgreSQL", p.sql("SHOW server_version"), flush=True)


def access(p, a, foreign):
    body = a.register()
    a.http("POST", "/v1/auth/register", dict(body, username="other"), 409)
    reserved_names(p, foreign)
    fresh = foreign.get("device/checkpoint")
    assert fresh == {"format": "picross-device-checkpoint/v1", "account_id": foreign.get("account")["account_id"],
                     "device_id": foreign.device, "last_request_seq": 0,
                     "last_request_hash": None, "response_status": None, "response_body": None}
    a.get("device/checkpoint?device_id=" + foreign.device, 422)
    alien = Client(p, foreign.name)
    alien.password, alien.device = foreign.password, a.device
    alien.login(401)
    a.put("private", 1, 0, "snapshot", save=save("private"))
    assert foreign.get("puzzles")["items"] == []
    foreign.get("puzzles/private", 404)
    assert foreign.put("private", 1, 1, "reset", 409, definition_revision=1).body["code"] == "conflict_saved"
    assert a.get("puzzles/private")["save"] == save("private")
    abandon_orders(foreign)
    revoked = copy.copy(a)
    a.http("POST", "/v1/auth/logout", status=204)
    revoked.get("puzzles", 401)
    revoked.get("device/checkpoint", 401)
    revoked.put("private", 2, 1, "reset", 401, definition_revision=1)
    a.login()
    p.sql("UPDATE devices SET expires_at=now()-interval '1 second' WHERE device_id='" + a.device + "'")
    a.get("account", 401)
    a.login()
    guest = copy.copy(a)
    guest.token = None
    guest.get("puzzles", 401)
    guest.put("private", 2, 1, "reset", 401, definition_revision=1)
    expired = p.admin("invite")
    p.sql("UPDATE invitations SET expires_at=now()")
    a.http("POST", "/v1/auth/register", dict(body, username="unused", invitation=expired), 409)
    unknown = Client(p, "unknown")
    for _ in range(10):
        unknown.login(401)
    limited = unknown.login(429)
    assert limited.body == {"code": "rate_limited"} and int(limited.headers["retry-after"]) > 0
    p.env["SYNC_AUTH_IP"] = "2"
    p.up()
    assert Client(p, "another-name").login(429).body["code"] == "rate_limited"
    p.env["SYNC_AUTH_IP"] = "100"
    p.up()


def reserved_names(p, foreign):
    """ZS-O2: by default `timetest…` cannot register: no account, the invitation stays usable."""
    invitation = p.admin("invite")
    attempt = {"password": foreign.password, "device_name": "synthetic", "invitation": invitation}
    for name in ("timetest-reserved", "TimeTest-Upper", "timetest"):
        assert foreign.http("POST", "/v1/auth/register", dict(attempt, username=name), 422).body == {
            "code": "invalid_request"}
    assert p.sql("SELECT count(*) FROM accounts WHERE username LIKE 'timetest%'") == "0"
    assert p.sql("SELECT count(*) FROM invitations") == "1"
    # The same invitation still registers an ordinary name, unchanged.
    foreign.bind(foreign.http("POST", "/v1/auth/register", dict(attempt, username=foreign.name), 201))


def recovery(a, b):
    b.password = a.password
    b.login()
    original = a.code
    args = {"username": a.name, "recovery_code": original, "new_password": secrets.token_urlsafe(24)}
    a.code = a.http("POST", "/v1/auth/recover", args).body["recovery_code"]
    a.get("account", 401)
    b.get("account", 401)
    a.http("POST", "/v1/auth/recover", args, 401)
    a.password = b.password = args["new_password"]
    a.login()
    assert a.get("account")["last_request_seq"] == 1
    assert a.get("puzzles/private")["save"] == save("private")
    # The low default was tested above; allow the remaining recovery/rotation cases.
    a.project.env["SYNC_AUTH_NAME"] = "200"
    a.project.up()
    a.http("POST", "/v1/auth/recovery-code", {"password": "wrong-password"}, 401)
    replaced = a.code
    a.code = a.http("POST", "/v1/auth/recovery-code", {"password": a.password}).body["recovery_code"]
    a.http("POST", "/v1/auth/recover", dict(args, recovery_code=replaced), 401)
    b.login()
    password_bounds(a.project, a)


def password_bounds(p, client):
    fields = {"Register": "password", "Login": "password", "Recover": "new_password", "Confirm": "password"}
    schemas = client.http("GET", "/openapi.json").body["components"]["schemas"]
    for shape, field in fields.items():
        definition = schemas[shape]["properties"][field]
        assert (definition["minLength"], definition["maxLength"]) == (8, 128)

    user = Client(p, "password-bounds")
    # Two boundary spaces and a non-BMP character must survive without normalization.
    user.password = " " + "🧩" * 6 + " "
    seven = user.password[:-1]
    register = {"username": user.name, "device_name": "synthetic",
                "invitation": p.admin("invite"), "password": user.password}
    login = {"username": user.name, "device_name": register["device_name"], "device_id": None}
    assert user.http("POST", "/v1/auth/register", dict(register, password=seven), 422).body == {"code": "invalid_request"}
    user.bind(user.http("POST", "/v1/auth/register", register, 201))
    assert p.sql("SELECT split_part(password_hash, '$', 2) FROM accounts WHERE username='password-bounds'") == "argon2id"
    login["device_id"] = user.device
    assert user.http("POST", "/v1/auth/login", dict(login, password=seven), 422).body == {"code": "invalid_request"}
    user.login()

    assert user.http("POST", "/v1/auth/recovery-code", {"password": seven}, 422).body == {"code": "invalid_request"}
    original = user.code
    # Check the rejected rotation did not invalidate the original code.
    check = {"username": user.name, "recovery_code": original, "new_password": seven}
    assert user.http("POST", "/v1/auth/recover", check, 422).body == {"code": "invalid_request"}
    assert user.get("account")["username"] == user.name
    user.code = user.http("POST", "/v1/auth/recovery-code", {"password": user.password}).body["recovery_code"]
    user.http("POST", "/v1/auth/recover", dict(check, new_password=user.password), 401)

    check["recovery_code"] = user.code
    assert user.http("POST", "/v1/auth/recover", check, 422).body == {"code": "invalid_request"}
    user.get("account")
    user.code = user.http("POST", "/v1/auth/recover", dict(check, new_password="🎨" * 8)).body["recovery_code"]
    user.get("account", 401)
    user.password = "🎨" * 8
    user.login()

    longest = "🧩" * 128
    assert user.http("POST", "/v1/auth/recover", dict(check, recovery_code=user.code, new_password=longest + "y"), 422).body == {"code": "invalid_request"}
    user.http("POST", "/v1/auth/recover", dict(check, recovery_code=user.code, new_password=longest))
    user.password = longest
    user.login()
    print("SYNC-UX-03 password bounds, closed OpenAPI shapes and auth state verified", flush=True)


def validation(a):
    path = "/v1/puzzles/check/mutations"
    good = mutation(2, 0, "snapshot", save=save("check"))
    for raw, status in (
        (b'{"x":0,"x":1}', 400),
        (b"\xff", 400),
        (b"NaN", 400),
        (b" " * ((16 << 20) + 1), 413),
    ):
        a.http("POST", path, raw, status)
    a.http("POST", "/v1/auth/login", b" " * 16385, 413)
    a.http("POST", path, good, 415, {"Content-Type": "text/plain"})
    a.http("POST", path, good, 422, {"X-Picross-Generation": "bad"})
    a.http("POST", path, good, 409, {"X-Picross-Generation": str(uuid4())})
    for target, value in (
        (["format"], "v2"),
        (["extra"], 0),
        (["request_seq"], True),
        (["save", "format"], "other"),
        (["save", "definition_id"], "other"),
        (["save", "width"], 51),
        (["save", "cells"], [-1]),
        (["save", "completed"], 1),
        (["save", "view"], {}),
    ):
        body = copy.deepcopy(good)
        node = body
        for part in target[:-1]:
            node = node[part]
        node[target[-1]] = value
        a.http("POST", path, body, 422)
    legacy = copy.deepcopy(good)
    del legacy["save"]["format"]
    legacy["save"].update(schema=1, history=[], cursor=0, view={})
    assert a.http("POST", path, legacy, 422).body["code"] == "invalid_request"
    palette = copy.deepcopy(good)
    palette["save"].update(width=9, cells=list(range(1, 10)))
    a.http("POST", path, palette, 422)
    assert a.get("account")["last_request_seq"] == 1
    a.get("puzzles/check", 404)
    assert a.http("POST", path, good).body["sequence_consumed"]
    record = a.get("puzzles/check")
    assert record["save"] == good["save"] and record["validation"] == "progress_structure_checked"


def competition(a, b):
    gate = threading.Barrier(2)

    def write(client, seq, value):
        snapshot = save("race")
        snapshot["cells"][1] = value
        gate.wait(timeout=15)
        return client.put("race", seq, 0, "snapshot", None, save=snapshot)

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(write, a, 3, 0), pool.submit(write, b, 1, 1)]
        results = sorted((job.result() for job in jobs), key=lambda r: r.status)
    assert [r.status for r in results] == [200, 409]
    cid = results[1].body["candidate_id"]
    assert results[1].body["code"] == "conflict_saved" and cid
    old = a.get("puzzles/race")
    other = a.get("puzzles/race/conflicts/" + cid)
    assert old["save"]["cells"] != other["save"]["cells"]
    assert a.put("race", 4, 0, "resolve", 409, candidate_id=cid).body["code"] == "revision_conflict"
    assert a.put("check", 5, 1, "discard", 409, candidate_id=cid).body["code"] == "candidate_missing"
    assert a.get("puzzles/race") == old
    assert a.put("race", 6, 1, "resolve", candidate_id=cid).body["candidate_id"] == cid
    assert a.get("puzzles/race")["save"] == other["save"]
    assert a.get("puzzles/race/history/1") == old


def retry(a):
    path = "/v1/puzzles/race/mutations"
    raw = compact(mutation(7, 2, "reset", definition_revision=1))
    a.http("POST", path, raw, drop=True)
    assert a.get("account")["last_request_seq"] == 7
    result = a.http("POST", path, raw)
    a.login()
    assert a.http("POST", path, raw).raw == result.raw
    assert a.http("POST", path, raw + b" ", 409).body["code"] == "sequence_reused"
    assert a.put("race", 9, 3, "reset", 409, definition_revision=1).body["code"] == "sequence_gap"
    assert a.get("puzzles/race")["server_revision"] == 3
    assert len(a.get("puzzles/race/history")["items"]) == 2


def abandon_body(path, raw, seq, puzzle):
    return {"format": "picross-request-abandon/v1", "request_seq": seq,
            "expected_last_request_seq": seq - 1, "puzzle_id": puzzle,
            "request_hash": hashlib.sha256(b"POST\n" + path.encode() + b"\n" + raw).hexdigest()}


def abandon_orders(client):
    # Exercise both serializations of requests competing for the same device slot.
    path = "/v1/puzzles/order/mutations"
    endpoint = "/v1/device/abandon"
    for seq, original_first in ((2, True), (3, False)):
        raw = compact(mutation(seq, seq - 2, "reset", definition_revision=1))
        body = abandon_body(path, raw, seq, "order")
        client.http("POST", path if original_first else endpoint, raw if original_first else body, drop=True)
        checkpoint = client.http("POST", endpoint, body).body
        receipt = client.http("POST", path, raw, 200 if original_first else 409)
        assert checkpoint == client.get("device/checkpoint") == client.http("POST", endpoint, body).body
        assert (checkpoint["response_status"], checkpoint["response_body"]) == (receipt.status, receipt.raw.decode())
        assert checkpoint["last_request_hash"] == body["request_hash"] and checkpoint["last_request_seq"] == seq
        assert receipt.body["code"] == ("ok" if original_first else "request_abandoned")
        assert client.get("puzzles/order")["server_revision"] == 1
        client.http("POST", endpoint, dict(body, request_hash="0" * 64), 409)
    client.http("POST", endpoint, dict(body, request_seq=5, expected_last_request_seq=4), 409)
    client.http("POST", endpoint, dict(body, request_seq=2, expected_last_request_seq=1), 409)
    assert client.get("device/checkpoint") == checkpoint


def reset(a, b):
    p = a.project
    generation = a.generation
    p.compose("stop")
    p.up()
    assert a.get("puzzles/race")["kind"] == "reset"
    assert a.http("GET", "/v1/account").generation == generation
    for seq, base, rev in ((2, 2, 1), (3, 3, 2)):
        result = b.put("race", seq, base, "snapshot", 409, save=save("race", rev))
        assert result.body["code"] == "conflict_saved"
    assert a.get("puzzles/race")["server_revision"] == 3
    assert len(a.get("puzzles/race/conflicts")["items"]) == 2


def limits(a, b, foreign):
    for seq in range(8, 20):
        a.put("race", seq, seq - 5, "reset", definition_revision=1)
    history = a.get("puzzles/race/history")["items"]
    assert [row["server_revision"] for row in history] == list(range(14, 4, -1))
    assert a.put("race", 20, 15, "restore", 409, history_revision=1).body["code"] == "history_missing"
    assert a.put("race", 21, 15, "restore", history_revision=5).body["server_revision"] == 16
    assert a.put("race", 7, 2, "reset", 409, definition_revision=1).body["code"] == "sequence_stale"
    for seq in range(4, 7):
        assert b.put("race", seq, 0, "snapshot", 409, save=save("race")).body["candidate_id"]
    assert b.put("race", 7, 0, "reset", 409, definition_revision=1).body["code"] == "conflict_limit"
    page = a.get("puzzles?limit=1")
    cursor = quote(page["next_cursor"])
    assert a.get("puzzles?limit=1&cursor=" + cursor)["items"][0]["puzzle_id"] > page["items"][0]["puzzle_id"]
    foreign.get("puzzles?cursor=" + cursor, 422)
    a.get("puzzles/race/history?cursor=" + cursor, 422)
    a.get("puzzles?offset=0", 422)
    p = a.project
    p.env.update(SYNC_BYTES="1", SYNC_DEVICES="1")
    p.up()
    fresh = Client(p, a.name)
    fresh.password = a.password
    fresh.login(409)
    b.login()
    body = mutation(22, 0, "snapshot", save=save("over"))
    res = a.http("POST", "/v1/puzzles/over/mutations", body, 409)
    assert res.body["code"] == "storage_limit" and res.body["sequence_consumed"]
    assert a.http("POST", "/v1/puzzles/over/mutations", body, 409).raw == res.raw
    a.get("puzzles/over", 404)
    # Exercise puzzle count independently from the byte quota.
    p.env.update(SYNC_BYTES=str(512 << 20), SYNC_PUZZLES="1")
    p.up()
    assert b.put("new-puzzle", 8, 0, "reset", 409, definition_revision=1).body["code"] == "storage_limit"
    b.get("puzzles/new-puzzle", 404)
    cid = a.get("puzzles/race/conflicts")["items"][0]["candidate_id"]
    assert a.put("race", 23, 16, "discard", candidate_id=cid).body["outcome"] == "discarded"
    assert len(a.get("puzzles/race/conflicts")["items"]) == 4
    assert a.get("puzzles/race")["server_revision"] == 16


def scoped_sync(a, b):
    prefix = "/v2/spaces/test-ledger"
    path = prefix + "/puzzles/private"
    attempt = str(uuid4())
    base = dict(save("private"), format="picross-progress/v2", progress_space="test-ledger",
                cells=[91, 0], completed=True,
                attempt={"id": attempt, "help_count": 1}, performance={"ever_solved": True, "best_stars": 2})
    def send(seq, revision, operation, status=200, **fields):
        body = dict(mutation(seq, revision, operation, **fields), format="picross-sync/v2", progress_space="test-ledger")
        return a.http("POST", path + "/mutations", body, status)

    legacy = a.get("puzzles/private")
    assert a.http("GET", prefix + "/puzzles").body["items"] == []
    receipt = send(1, 0, "snapshot", save=base)
    assert send(1, 0, "snapshot", save=base).raw == receipt.raw
    assert a.get("puzzles/private") == legacy
    other = "/v2/spaces/other"
    b.http("GET", other + "/puzzles/private", status=404)
    a.http("GET", other + "/puzzles")
    alt = dict(base, progress_space="other", cells=[91, -1], completed=False,
               attempt={"id": str(uuid4()), "help_count": 0},
               performance={"ever_solved": False, "best_stars": 0})
    alt_body = dict(mutation(1, 0, "snapshot", save=alt), format="picross-sync/v2", progress_space="other")
    a.http("POST", other + "/puzzles/private/mutations", alt_body)
    a.http("POST", path + "/mutations", alt_body, 422)
    assert b.http("GET", other + "/puzzles/private").body["save"] == alt
    assert a.http("GET", path).body["save"] == base
    extra = dict(base, attempt={"id": attempt, "help_count": 4})
    send(2, 1, "snapshot", save=extra)
    send(3, 2, "restore", history_revision=1)
    assert a.http("GET", path).body["save"] == extra
    stale = dict(base, cells=[91, -1], completed=False, attempt={"id": str(uuid4()), "help_count": 0},
                 performance={"ever_solved": False, "best_stars": 0})
    conflict = send(4, 0, "snapshot", status=409, save=stale).body
    assert conflict["code"] == "conflict_saved"
    assert a.http("GET", path + "/conflicts/" + conflict["candidate_id"]).body["save"]["performance"] == base["performance"]
    send(5, 3, "reset", definition_revision=1)
    assert a.http("GET", path).body["performance"] == base["performance"]
    send(6, 4, "restore", history_revision=1)
    assert a.http("GET", path).body["save"] == extra
    cp = a.http("GET", prefix + "/device/checkpoint").body
    assert cp["last_request_seq"] == 6 and cp["progress_space"] == "test-ledger"
    old = compact(mutation(24, 0, "reset", definition_revision=1))
    a.http("POST", path + "/mutations", old, 422)
    assert a.http("GET", prefix + "/device/checkpoint").body == cp
    return [path, path + "/conflicts", path + "/conflicts/" + conflict["candidate_id"], prefix + "/device/checkpoint",
            other + "/puzzles/private", other + "/device/checkpoint"]


def stale_completion(a, b):
    space = "stale-completion"
    path = f"/v2/spaces/{space}/puzzles/stars"
    attempt_id = str(uuid4())

    def progress(help_count, stars, *, completed=False, attempt=attempt_id):
        return dict(save("stars"), format="picross-progress/v2", progress_space=space,
                    cells=[91, 0] if completed else [91, -1], completed=completed,
                    attempt={"id": attempt, "help_count": help_count},
                    performance={"ever_solved": stars > 0, "best_stars": stars})

    def send(client, seq, revision, operation, status=200, **fields):
        body = dict(mutation(seq, revision, operation, **fields), format="picross-sync/v2", progress_space=space)
        return client.http("POST", path + "/mutations", body, status)

    for client in (a, b):
        assert client.http("GET", f"/v2/spaces/{space}/puzzles").body["items"] == []
    send(a, 1, 0, "snapshot", save=progress(0, 0))
    offline_basis = b.http("GET", path).body
    send(a, 2, 1, "snapshot", save=progress(1, 0))
    assert offline_basis["server_revision"] == 1 and offline_basis["save"] == progress(0, 0)

    stale = progress(0, 3, completed=True)
    response = send(b, 1, 1, "snapshot", 409, save=stale)
    assert response.raw == send(b, 1, 1, "snapshot", 409, save=stale).raw
    assert response.body["code"] == "conflict_saved"
    assert response.body["achievement"] == {
        "help_count": 1, "completion_help_count": 1, "performance": {"ever_solved": True, "best_stars": 2}
    }
    candidate_id = response.body["candidate_id"]
    candidate_path = path + "/conflicts/" + candidate_id
    current = a.http("GET", path).body
    assert current["server_revision"] == 2 and current["save"] == progress(1, 2)
    assert a.http("GET", candidate_path).body["save"] == progress(1, 2, completed=True)
    send(a, 3, 2, "resolve", candidate_id=candidate_id)
    assert a.http("GET", path).body["save"] == progress(1, 2, completed=True)
    send(a, 4, 3, "restore", history_revision=1)
    assert a.http("GET", path).body["save"] == progress(1, 2)

    # A genuinely better completion in a different attempt survives both
    # another stale submission and selection of an old assisted raster.
    # A new attempt cannot turn an inherited high into a completion.
    inherited = progress(0, 3, attempt=str(uuid4()))
    send(b, 2, 4, "snapshot", save=inherited)
    assert a.http("GET", path).body["save"]["performance"]["best_stars"] == 2
    earned = progress(0, 3, completed=True, attempt=inherited["attempt"]["id"])
    send(a, 5, 5, "snapshot", save=earned)
    conflict = send(b, 3, 1, "snapshot", 409, save=stale).body
    assert a.http("GET", path).body["save"] == earned
    send(a, 6, 6, "restore", history_revision=3)
    assert a.http("GET", path).body["save"] == progress(1, 3, completed=True)
    return [path, path + "/history/1", path + "/conflicts/" + conflict["candidate_id"]]


def typed_progress(a, b):
    space = "precampaign-v1"
    prefix = f"/v3/spaces/{space}"
    path = prefix + "/puzzles/typed"
    attempt_id = str(uuid4())
    first, second = str(uuid4()), str(uuid4())

    def send(client, seq, revision, uses, basis=None, status=200):
        snapshot = dict(save("typed"), format="picross-progress/v3", progress_space=space,
                        completed=basis is not None, attempt=dict(id=attempt_id, uses=uses,
                        help_count=len(uses), completion_uses=basis),
                        performance=dict(ever_solved=basis is not None, best_stars=3 if basis is not None else 0))
        body = dict(mutation(seq, revision, "snapshot", save=snapshot), format="picross-sync/v3", progress_space=space)
        return client.http("POST", path + "/mutations", body, status)

    for client in (a, b):
        assert client.http("GET", prefix + "/puzzles").body["items"] == []
    send(a, 1, 0, {first: "check"})
    accepted = send(b, 1, 0, {second: "reveal"}, {}, 409)
    assert accepted.raw == send(b, 1, 0, {second: "reveal"}, {}, 409).raw
    score = accepted.body["achievement"]
    assert score["completion_uses"] == {first: "check"} and score["performance"]["best_stars"] == 2
    assert score["uses"] == {first: "check", second: "reveal"}
    later = {str(uuid4()): "check" for _ in range(4)}
    receipt = send(a, 2, 1, later).body["achievement"]
    assert receipt["help_count"] == 6 and receipt["completion_uses"] == score["completion_uses"]
    assert receipt["performance"] == score["performance"]
    send(a, 3, 2, {first: "reveal"}, status=422)
    assert a.http("GET", prefix+"/device/checkpoint").body["last_request_seq"] == 2
    a.http("GET", path.replace("/v3/", "/v2/"), status=404)
    return [path, path+"/conflicts/"+accepted.body["candidate_id"], path+"/history/1"]


MINUTE = 60_000


def timed_progress(a, b):
    """ZEIT-SYNC-B: v4 time over the v3 progress of one space, with one shared device watermark."""
    space = "precampaign-v1"
    v3, v4 = f"/v3/spaces/{space}", f"/v4/spaces/{space}"
    path = v4 + "/puzzles/timed"
    seq = {a.device: a.http("GET", v3 + "/device/checkpoint").body["last_request_seq"],
           b.device: b.http("GET", v3 + "/device/checkpoint").body["last_request_seq"]}
    first, repeat, dropped, later, legacy = (str(uuid4()) for _ in range(5))
    reveals = {str(uuid4()): "reveal" for _ in range(2)}

    def progress(attempt, *, basis=None, uses=None, cells=None, best=0):
        uses = uses if uses is not None else dict(basis or {})
        done = basis is not None
        return dict(save("timed"), format="picross-progress/v3", progress_space=space, completed=done,
                    cells=cells or ([91, 0] if done else [91, -1]),
                    attempt=dict(id=attempt, uses=uses, help_count=len(uses), completion_uses=basis),
                    performance=dict(ever_solved=best > 0, best_stars=best))

    def time(attempt, active, *, status="open", end=None):
        if status == "unknown":
            return dict(attempt_id=attempt, status=status, started=False, incomplete=False,
                        start_unix=None, active_ms=None, end_unix=None)
        return dict(attempt_id=attempt, status=status, started=True, incomplete=False,
                    start_unix=1_700_000_000, active_ms=active, end_unix=end)

    def body(client, base, operation="snapshot", fresh=True, **fields):
        if fresh:
            seq[client.device] += 1
        return dict(mutation(seq[client.device], base, operation, **fields), format="picross-sync/v4", progress_space=space)

    def send(client, data, status=200):
        return client.http("POST", path + "/mutations", data, status)

    def current(client=a):
        return client.http("GET", path).body

    assert a.http("GET", v4 + "/puzzles").body == a.http("GET", v3 + "/puzzles").body
    twenty = body(a, 0, save=progress(first), time=time(first, 20 * MINUTE))
    applied = send(a, twenty)
    # A lost response is retried with the same bytes: same receipt, nothing added.
    assert send(a, twenty).raw == applied.raw
    assert applied.body["achievement"]["time"]["active_ms"] == 20 * MINUTE
    assert applied.body["achievement"]["completion"] is None
    checkpoint = a.http("GET", v4 + "/device/checkpoint").body
    assert checkpoint["format"] == "picross-device-checkpoint/v4"
    assert checkpoint["last_request_seq"] == a.http("GET", v3 + "/device/checkpoint").body["last_request_seq"]
    # Another device adopts 20 min and adds only what it measured itself.
    assert current(b)["time"]["active_ms"] == 20 * MINUTE
    send(b, body(b, 1, save=progress(first), time=time(first, 35 * MINUTE)))
    # The first device's offline version of the same base, raster equal: a conflict, never a sum.
    pure = send(a, body(a, 1, save=progress(first), time=time(first, 25 * MINUTE)), 409).body
    assert pure["code"] == "conflict_saved" and current()["time"]["active_ms"] == 35 * MINUTE
    raster = send(a, body(a, 1, save=progress(first, cells=[0, -1]), time=time(first, 22 * MINUTE)), 409).body
    assert raster["code"] == "conflict_saved" and current()["time"]["active_ms"] == 35 * MINUTE
    candidate = a.http("GET", path + "/conflicts/" + pure["candidate_id"]).body
    assert candidate["time"]["active_ms"] == 25 * MINUTE and candidate["save"]["cells"] == [91, -1]
    assert a.http("GET", v3 + "/puzzles/timed/conflicts/" + raster["candidate_id"]).body.get("time") is None
    # A chosen version brings its own time; so does a restored one.
    send(a, body(a, 2, "resolve", candidate_id=pure["candidate_id"]))
    assert current()["time"]["active_ms"] == 25 * MINUTE
    send(a, body(a, 3, "restore", history_revision=2))
    assert current()["time"]["active_ms"] == 35 * MINUTE
    assert a.http("GET", path + "/history/1").body["time"]["active_ms"] == 20 * MINUTE
    # 20 + 15 + 10 min over three instances: the completion is booked once with 45 min.
    end = 1_700_009_000
    solved = progress(first, basis={}, best=3)
    done = send(b, body(b, 4, save=solved, time=time(first, 45 * MINUTE, status="measured", end=end))).body
    booked = done["achievement"]["completion"]
    assert booked["active_ms"] == 2_700_000 and booked["first_solution"] and booked["stars"] == 3
    assert done["achievement"]["time"]["status"] == "measured"
    # The same offline completion from another device: booked once, identical answer.
    late = send(a, body(a, 2, save=solved, time=time(first, 45 * MINUTE, status="measured", end=end)), 409).body
    assert late["code"] == "conflict_saved" and late["achievement"]["completion"] == booked
    # A differing completion of the same attempt is rejected, traceably.
    other = send(a, body(a, 5, save=solved, time=time(first, 50 * MINUTE, status="measured", end=end)), 409).body
    assert other["code"] == "completion_conflict" and other["sequence_consumed"]
    assert current()["completions"] == [booked]
    # A v3 writer on the same account sees no time and removes none.
    record = a.http("GET", v3 + "/puzzles/timed").body
    assert "time" not in record and "completions" not in record
    typed = dict(mutation(seq[a.device] + 1, 5, "snapshot", save=solved), format="picross-sync/v3", progress_space=space)
    seq[a.device] += 1
    a.http("POST", v3 + "/puzzles/timed/mutations", typed)
    assert current()["time"]["active_ms"] == 2_700_000 and current()["completions"] == [booked]
    # A repeat with two reveals: its own completion with one star, best stays three.
    again = progress(repeat, basis=reveals, best=3)
    second = send(a, body(a, 6, save=again, time=time(repeat, 5 * MINUTE, status="measured", end=end + 900))).body
    assert second["achievement"]["completion"]["stars"] == 1 and not second["achievement"]["completion"]["first_solution"]
    assert second["achievement"]["performance"]["best_stars"] == 3
    # A discarded attempt never gets a completion. Neither does an unmeasured legacy solution.
    send(a, body(a, 7, save=progress(dropped, best=3), time=time(dropped, MINUTE)))
    send(a, body(a, 8, save=progress(later, best=3), time=time(later, 0)))
    send(a, body(a, 9, save=progress(legacy, basis={}, best=3), time=time(legacy, None, status="unknown")))
    assert current()["time"]["status"] == "unknown"
    assert [item["attempt_id"] for item in current()["completions"]] == [first, repeat]
    assert current()["performance"]["best_stars"] == 3
    offline = offline_completion(a, b, v4, body, progress, time)
    return [path, path + "/history/2", path + "/conflicts/" + raster["candidate_id"], v4 + "/device/checkpoint", offline]


def offline_completion(a, b, v4, body, board, time):
    """ZS-B1: a completion booked from a saved conflict closes its attempt, whichever version is chosen."""
    path = v4 + "/puzzles/offline"

    def progress(*args, **fields):
        return dict(board(*args, **fields), definition_id="offline")

    attempt = str(uuid4())
    end = 1_700_005_000

    def send(client, data, status=200):
        return client.http("POST", path + "/mutations", data, status).body

    def current():
        return a.http("GET", path).body

    def closed(record):
        # Open exactly while completion_uses is null: the ledger and the time agree.
        return (record["save"]["attempt"]["completion_uses"] == {} and record["time"] == finished
                and record["completions"] == [booked])

    send(a, body(a, 0, save=progress(attempt), time=time(attempt, 10 * MINUTE)))
    send(b, body(b, 1, save=progress(attempt), time=time(attempt, 15 * MINUTE)))
    finished = time(attempt, 12 * MINUTE, status="measured", end=end)
    saved = send(a, body(a, 1, save=progress(attempt, basis={}, best=3), time=finished), 409)
    booked = saved["achievement"]["completion"]
    assert saved["code"] == "conflict_saved" and saved["achievement"]["time"] == finished
    assert (booked["active_ms"], booked["first_solution"], booked["stars"]) == (12 * MINUTE, True, 3)
    assert current()["save"]["completed"] is False and closed(current())
    # Discarding the completed board keeps the open board, never the open time.
    send(b, body(b, 2, "discard", candidate_id=saved["candidate_id"]))
    assert current()["save"]["completed"] is False and closed(current())
    # An open version restored: the same closed attempt.
    send(b, body(b, 2, "restore", history_revision=1))
    assert current()["server_revision"] == 3 and closed(current())
    # Further open time of the closed attempt counts nothing.
    send(b, body(b, 3, save=progress(attempt), time=time(attempt, 20 * MINUTE)))
    assert closed(current())
    # A device that adopted the closed attempt sends the booked time: accepted, booked once.
    done = send(b, body(b, 4, save=progress(attempt, basis={}, best=3), time=finished))
    assert done["code"] == "ok" and done["achievement"]["completion"] == booked
    assert current()["save"]["completed"] is True and closed(current())
    # Its own differing completion is rejected, traceably.
    other = time(attempt, 30 * MINUTE, status="measured", end=end + 900)
    rejected = send(b, body(b, 5, save=progress(attempt, basis={}, best=3), time=other), 409)
    assert rejected["code"] == "completion_conflict" and rejected["sequence_consumed"]
    assert current()["server_revision"] == 5 and closed(current())
    return path


def time_history(a, b):
    """ZEIT-DIENST-B (ZS-O1): a run of time-only versions of one attempt keeps only its newest one."""
    space = "precampaign-v1"
    v3, v4 = f"/v3/spaces/{space}", f"/v4/spaces/{space}"
    path = v4 + "/puzzles/coalesce"
    seq = {c.device: c.http("GET", v4 + "/device/checkpoint").body["last_request_seq"] for c in (a, b)}
    first, second = str(uuid4()), str(uuid4())

    def progress(attempt, cells=(91, -1), basis=None):
        done = basis is not None
        return dict(save("coalesce"), format="picross-progress/v3", progress_space=space, completed=done,
                    cells=list(cells), attempt=dict(id=attempt, uses=dict(basis or {}), help_count=len(basis or {}),
                                                    completion_uses=basis),
                    performance=dict(ever_solved=done, best_stars=3 if done else 0))

    def time(attempt, minutes, end=None):
        return dict(attempt_id=attempt, status="open" if end is None else "measured", started=True,
                    incomplete=False, start_unix=1_700_100_000, active_ms=minutes * MINUTE, end_unix=end)

    def body(client, base, operation="snapshot", fmt="picross-sync/v4", **fields):
        seq[client.device] += 1
        return dict(mutation(seq[client.device], base, operation, **fields), format=fmt, progress_space=space)

    def send(client, data, status=200, route=v4):
        return client.http("POST", route + "/puzzles/coalesce/mutations", data, status)

    def tick(base, attempt, minutes, cells=(91, -1), client=a):
        return send(client, body(client, base, save=progress(attempt, cells), time=time(attempt, minutes))).body

    def history():
        return [row["server_revision"] for row in a.http("GET", path + "/history").body["items"]]

    def revision():
        return a.http("GET", path).body["server_revision"]

    # 1 is a progress version. 2 starts a run of time-only versions; each newer one replaces the previous.
    tick(0, first, 1)
    for minutes in range(2, 16):
        tick(minutes - 1, first, minutes)
    assert revision() == 15 and history() == [1]
    # The run counts once for SYNC-P06: version 1 is still restorable, the replaced ones are gone like fallen ones.
    assert a.http("GET", path + "/history/1").body["time"]["active_ms"] == MINUTE
    a.http("GET", path + "/history/14", status=404)
    assert a.http("GET", path).body["time"]["active_ms"] == 15 * MINUTE
    missing = send(a, body(a, 15, "restore", history_revision=14), 409).body
    assert missing["code"] == "history_missing" and missing["sequence_consumed"]
    # A repeated request (lost response) returns its stored receipt and changes nothing.
    again = body(a, 15, save=progress(first), time=time(first, 16))
    receipt = send(a, again)
    assert send(a, again).raw == receipt.raw and revision() == 16 and history() == [1]
    # A progress change ends the run: the last time-only version 16 stays.
    tick(16, first, 17, cells=(91, 0))
    assert history() == [16, 1]
    tick(17, first, 18, cells=(91, 0))
    tick(18, first, 19, cells=(91, 0))
    assert revision() == 19 and history() == [17, 16, 1]
    # A conflict candidate keeps its own time and changes neither the current version nor the history.
    candidate = send(b, body(b, 18, save=progress(first, (91, 0)), time=time(first, 30)), 409).body
    assert a.http("GET", path + "/conflicts/" + candidate["candidate_id"]).body["time"]["active_ms"] == 30 * MINUTE
    assert a.http("GET", path).body["time"]["active_ms"] == 19 * MINUTE and history() == [17, 16, 1]
    # A v3 write of the same progress is no time-only version: it ends the run and stays.
    v3_save = progress(first, (91, 0))
    send(a, body(a, 19, fmt="picross-sync/v3", save=v3_save), route=v3)
    tick(20, first, 20, cells=(91, 0))
    tick(21, first, 21, cells=(91, 0))
    assert revision() == 22 and history() == [20, 19, 17, 16, 1]
    # resolve and restore are never displaced, also when only the time changes afterwards.
    send(a, body(a, 22, "resolve", candidate_id=candidate["candidate_id"]))
    tick(23, first, 31, cells=(91, 0))
    tick(24, first, 32, cells=(91, 0))
    assert revision() == 25 and history()[:2] == [23, 22]
    send(a, body(a, 25, "restore", history_revision=1))
    assert a.http("GET", path).body["time"]["active_ms"] == MINUTE
    tick(26, first, 33)
    tick(27, first, 34)
    assert revision() == 28 and history()[:3] == [26, 25, 23]
    # Another attempt ends the run; its own time-only versions form a new run.
    tick(28, second, 1)
    tick(29, second, 2)
    tick(30, second, 3)
    assert revision() == 31 and history()[:4] == [29, 28, 26, 25]
    # A completion ends the run and its identical repeat is kept as well.
    solved = dict(save=progress(second, (91, 0), basis={}), time=time(second, 4, end=1_700_200_000))
    done = send(a, body(a, 31, **solved)).body["achievement"]["completion"]
    repeat = send(a, body(a, 32, **solved)).body["achievement"]["completion"]
    assert repeat == done and done["active_ms"] == 4 * MINUTE and revision() == 33
    # SYNC-P06 keeps the current version and ten earlier stored ones.
    assert history() == [32, 31, 29, 28, 26, 25, 23, 22, 20, 19]
    # The v3 view of the same account is unchanged: the same history entries, no time.
    assert a.http("GET", v3 + "/puzzles/coalesce/history").body == a.http("GET", path + "/history").body
    assert "time" not in a.http("GET", v3 + "/puzzles/coalesce").body
    return [path, path + "/history", path + "/history/26", path + "/conflicts"]


def godot_project(cache, work):
    """The pinned editor and the fixed regression project, imported once for all client instances."""
    for path in (ROOT, ROOT / "tools"):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    import background_import
    import i18n_info
    import p1_preflight as toolchain
    from product_fixtures import copy_regression_game

    host = platform.system()
    editor = toolchain.EDITORS[host]
    urls = toolchain.official_asset_urls(toolchain.request_json(toolchain.RELEASE_API), (editor,))
    toolchain.download_asset(urls[editor.name], cache / editor.name, editor.sha256, 900)
    engine = toolchain.extract_editor(cache / editor.name, work / "engine", host)
    project = work / "time-clients"
    copy_regression_game(ROOT, project)
    i18n_info.fixtures(project)
    background_import.prepare_import(project)
    environment = toolchain.isolated_environment(work / "import-profile", host)
    subprocess.run([str(engine), "--headless", "--path", str(project), "--import"], env=environment,
                   check=True, timeout=1200, stdout=subprocess.DEVNULL)
    return lambda role: toolchain.isolated_environment(work / ("profile-" + role), host), engine, project


def time_client(godot, work, client, role, profile=None, **options):
    """One real v6 client process: its own profile root, device ID and session."""
    environment, engine, project = godot
    out = work / (role + ".json")
    args = [str(engine), "--headless", "--path", str(project), "--script", "res://tests/time_sync_client.gd", "--",
            "--role=" + role, f"--server=http://127.0.0.1:{client.project.port}",
            "--account=" + client.get("account")["account_id"], "--device=" + client.device,
            "--generation=" + client.generation, "--token=" + client.token, "--out=" + str(out)]
    args += [f"--{key}={value}" for key, value in options.items()]
    result = subprocess.run(args, env=environment(profile or role), capture_output=True, text=True, timeout=600)
    if result.returncode or "TIME_SYNC_CLIENT OK" not in result.stdout or "SCRIPT ERROR" in result.stdout + result.stderr:
        raise AssertionError(f"time client {role} failed:\n{result.stdout[-4000:]}\n{result.stderr[-4000:]}")
    return json.loads(out.read_text(encoding="utf-8"))


def time_clients(p, cache, work):
    """20 + 15 + 10 minutes over three independent clients: exactly 2 700 000 ms at completion."""
    godot = godot_project(cache, work)
    first = Client(p, "timetest-clients")
    first.register()
    second, third = copy.copy(first), copy.copy(first)
    for client in (second, third):
        client.token = client.device = client.generation = None
        client.login()
    assert len({first.device, second.device, third.device}) == 3
    record = "/v4/spaces/precampaign-v1/puzzles/T-01"
    one = time_client(godot, work, first, "first", minutes=20)
    assert one["record"]["time"]["active_ms"] == 20 * MINUTE and one["record"]["completions"] == []
    # A night pause and a device change add nothing. Only the newly measured 15 minutes count.
    two = time_client(godot, work, second, "second", minutes=15, night=1)
    assert two["adopted_ms"] == 20 * MINUTE and two["record"]["time"]["active_ms"] == 35 * MINUTE
    # The third instance uses the deferred (web storage) confirmation path.
    three = time_client(godot, work, third, "third", minutes=10, solve=1, web=1)
    assert three["adopted_ms"] == 35 * MINUTE
    final = first.http("GET", record).body
    assert final["time"]["status"] == "measured" and final["time"]["active_ms"] == 2_700_000
    assert [(c["active_ms"], c["stars"], c["first_solution"]) for c in final["completions"]] == [(2_700_000, 3, True)]
    assert [r["active_ms"] for r in three["records"]] == [2_700_000]
    # The first device comes back later: it adopts the booked result and adds nothing.
    again = time_client(godot, work, first, "first-again", profile="first", minutes=0)
    assert again["adopted_ms"] == -1 and [r["active_ms"] for r in again["records"]] == [2_700_000]
    assert first.http("GET", record).body == final
    offline_clients(p, godot, work)
    migrated_clients(p, godot, work)
    transition_clients(p, godot, work)
    raster_clients(p, godot, work)


def offline_clients(p, godot, work):
    """ZS-B1 with real clients: an offline completion saved as a conflict, then discarded.

    The booked completion closes the attempt. A new device adopts it, and the
    device that kept the open board adopts it too and finishes with the booked time.
    """
    a = Client(p, "timetest-offline")
    a.register()
    b, c, d = copy.copy(a), copy.copy(a), copy.copy(a)
    for client in (b, c, d):
        client.token = client.device = client.generation = None
        client.login()
    path = "/v4/spaces/precampaign-v1/puzzles/T-01"
    time_client(godot, work, a, "offline-a", minutes=10)
    assert time_client(godot, work, b, "offline-b", minutes=5)["adopted_ms"] == 10 * MINUTE
    # A has not seen B's 15 minutes: it finishes its own 12 minutes offline, saved as a conflict.
    solved = time_client(godot, work, a, "offline-a-solves", profile="offline-a", minutes=2, solve=1, adopt=0)
    assert [r["active_ms"] for r in solved["records"]] == [12 * MINUTE]
    booked = solved["record"]["completions"]
    assert [(c["active_ms"], c["first_solution"], c["stars"]) for c in booked] == [(12 * MINUTE, True, 3)]
    assert solved["record"]["save"]["completed"] is False and solved["record"]["time"]["active_ms"] == 12 * MINUTE
    # A fourth device discards the completed board: the open board stays current, the attempt stays closed.
    # Like every fresh device, D reads the inventory before its first write.
    d.http("GET", "/v4/spaces/precampaign-v1/puzzles")
    conflicts = d.http("GET", path + "/conflicts").body["items"]
    assert len(conflicts) == 1
    current = d.http("GET", path).body
    seq = d.http("GET", "/v4/spaces/precampaign-v1/device/checkpoint").body["last_request_seq"] + 1
    discard = dict(mutation(seq, current["server_revision"], "discard", candidate_id=conflicts[0]["candidate_id"]),
                   format="picross-sync/v4", progress_space="precampaign-v1")
    d.http("POST", path + "/mutations", discard)
    kept = d.http("GET", path).body
    assert kept["save"]["completed"] is False and kept["time"]["status"] == "measured" and kept["completions"] == booked
    # A further device adopts the closed attempt: the booked result, no open clock.
    joined = time_client(godot, work, c, "offline-c", minutes=0)
    assert joined["adopted_ms"] == -1 and [r["active_ms"] for r in joined["records"]] == [12 * MINUTE]
    # B adopts it as well and finishes the board: its upload carries the booked time and is accepted.
    again = time_client(godot, work, b, "offline-b-again", profile="offline-b", minutes=3, solve=1)
    assert again["adopted_ms"] == -1 and [r["active_ms"] for r in again["records"]] == [12 * MINUTE]
    final = d.http("GET", path).body
    assert final["save"]["completed"] is True and final["time"]["active_ms"] == 12 * MINUTE
    assert final["completions"] == booked


def migrated_clients(p, godot, work):
    """ZEIT-HÄRTUNG-B: a v5 account profile with a held v3 request migrates to v6.

    The held request leaves with its exact bytes and path and is booked once.
    The migrated state has no measured time: it continues as an incomplete
    lower bound. A remaining v5 device keeps writing over v3, which leaves the
    stored time alone, and a fresh v6 device adopts that time.
    """
    m = Client(p, "timetest-migration")
    m.register()
    old5, v6 = copy.copy(m), copy.copy(m)
    for client in (old5, v6):
        client.token = client.device = client.generation = None
        client.login()
    path = "/v4/spaces/precampaign-v1/puzzles/T-01"
    test = "sync-migration"
    old = time_client(godot, work, m, "migrate-old", test=test, journal="v5", hold=1)
    held = old["held"]
    assert held["path"].startswith("/v3/") and "time" not in old["record"]
    before = m.http("GET", "/v4/spaces/precampaign-v1/device/checkpoint").body["last_request_seq"]
    new = time_client(godot, work, m, "migrate-new", profile="migrate-old", test=test, minutes=5, adopt=0)
    assert new["migration"] == "migrated" and new["resumed"] == held
    assert new["migrated_time"]["incomplete"] is True and new["migrated_time"]["active_ms"] == 0
    assert m.http("GET", "/v4/spaces/precampaign-v1/device/checkpoint").body["last_request_seq"] == before + 2
    record = m.http("GET", path).body
    assert record["time"]["incomplete"] is True and record["time"]["active_ms"] == 5 * MINUTE
    assert record["completions"] == [] and new["records"] == []
    # A second start migrates nothing and sends nothing again.
    again = time_client(godot, work, m, "migrate-again", profile="migrate-old", test=test, minutes=0, adopt=0)
    assert again["migration"] == "" and again["resumed"] == {} and again["receipts"] == []
    assert m.http("GET", path).body == record
    # Mixed devices: a v5 device writes over v3; the stored time stays.
    mixed = time_client(godot, work, old5, "migrate-v5-device", test=test, journal="v5")
    assert "time" not in mixed["record"]
    after = m.http("GET", path).body
    assert after["time"] == record["time"] and after["server_revision"] == record["server_revision"] + 1
    joined = time_client(godot, work, v6, "migrate-v6-device", minutes=0)
    assert joined["adopted_ms"] == 5 * MINUTE and joined["records"] == []
    assert m.http("GET", path).body["completions"] == []


def transition_clients(p, godot, work):
    """ZEIT-UEBERGANG-B: device A measured 20 minutes, device B migrates and plays 10 more.

    B holds A's progress on v5, with or without an unsent v3 entry. It plays
    offline before its first contact. Its first time upload reads the service's
    record, so both devices and the service end with 30 minutes, incomplete.
    """
    path = "/v4/spaces/precampaign-v1/puzzles/T-01"
    for wait, solve in ((1, 0), (0, 1)):
        name = f"transition-{wait}{solve}"
        a = Client(p, "timetest-" + name)
        a.register()
        b = copy.copy(a)
        b.token = b.device = b.generation = None
        b.login()
        time_client(godot, work, a, name + "-a", minutes=20)
        time_client(godot, work, b, name + "-old", test=name, journal="v5", wait=wait)
        before = a.http("GET", path).body
        assert before["time"]["active_ms"] == 20 * MINUTE and before["time"]["incomplete"] is False
        offline = time_client(godot, work, b, name + "-offline", profile=name + "-old", test=name, minutes=4, offline=1)
        assert offline["migration"] == "migrated" and offline["local_ms"] == 4 * MINUTE and offline["receipts"] == []
        assert a.http("GET", path).body == before
        new = time_client(godot, work, b, name + "-new", profile=name + "-old", test=name, minutes=6, solve=solve, adopt=0)
        assert new["settled"] == 1 and all(r["code"] == "ok" for r in new["receipts"])
        record = a.http("GET", path).body
        assert record["time"]["active_ms"] == 30 * MINUTE and record["time"]["incomplete"] is True
        assert record["time"]["start_unix"] is None and len(record["completions"]) == solve
        joined = time_client(godot, work, a, name + "-a-again", profile=name + "-a", minutes=0)
        again = time_client(godot, work, b, name + "-again", profile=name + "-old", test=name, minutes=0)
        for device in (new, joined, again):
            if solve:
                assert device["local_ms"] == -1 and [r["active_ms"] for r in device["records"]] == [30 * MINUTE]
            else:
                assert device["local_ms"] == 30 * MINUTE and device["records"] == []
        assert "settled" not in joined and "settled" not in again and again["receipts"] == []
        assert a.http("GET", path).body == record


def raster_clients(p, godot, work):
    """ZEIT-BESTAND-B: the raster changes while a v5 account still holds a v3 request.

    The held request of the old raster leaves with its exact bytes and is
    booked once. The sheet starts anew with its own measured clock; the service
    keeps the new raster beside the old one, as it does for v5.
    """
    m = Client(p, "timetest-raster")
    m.register()
    path = "/v4/spaces/precampaign-v1/puzzles/T-01"
    test = "sync-raster"
    old = time_client(godot, work, m, "raster-old", test=test, journal="v5", hold=1)
    held = json.loads(old["held"]["body"])["save"]
    before = m.http("GET", "/v4/spaces/precampaign-v1/device/checkpoint").body["last_request_seq"]
    fixture = godot[2] / "data/fixtures/t01.json"
    original = fixture.read_bytes()
    changed = json.loads(original)
    changed["revision"] += 1
    changed["solution"].reverse()
    changed["rows"].reverse()
    for column in changed["columns"]:
        column.reverse()
    fixture.write_text(json.dumps(changed), encoding="utf-8")
    try:
        new = time_client(godot, work, m, "raster-new", profile="raster-old", test=test, minutes=5, adopt=0)
        assert new["migration"] == "migrated" and new["resumed"] == old["held"]
        assert new["migrated_time"]["active_ms"] == 0 and new["migrated_time"]["incomplete"] is False
        assert new["local_ms"] == 5 * MINUTE and new["records"] == []
        assert [r["code"] for r in new["receipts"]] == ["ok", "conflict_saved"]
        assert m.http("GET", "/v4/spaces/precampaign-v1/device/checkpoint").body["last_request_seq"] == before + 2
        record = m.http("GET", path).body
        assert record["definition_revision"] == held["definition_revision"] and record["save"]["cells"] == held["cells"]
        conflicts = m.http("GET", path + "/conflicts").body["items"]
        assert [c["definition_revision"] for c in conflicts] == [changed["revision"]]
        # A second start resets, migrates and sends nothing again; the new clock goes on.
        again = time_client(godot, work, m, "raster-again", profile="raster-old", test=test, minutes=0, adopt=0)
        assert again["migration"] == "" and again["resumed"] == {} and again["receipts"] == []
        assert again["local_ms"] == 5 * MINUTE and m.http("GET", path).body == record
    finally:
        fixture.write_bytes(original)


def archive(a, b, restored, work, cache):
    p = a.project
    # The isolated test configuration opts out of the `timetest…` reservation (ZS-O2).
    p.env.update(SYNC_PUZZLES="2000", SYNC_DEVICES="100", SYNC_ALLOW_TIMETEST="1")
    p.up()
    paths = scoped_sync(a, b) + stale_completion(a, b) + typed_progress(a, b) + timed_progress(a, b)
    paths += time_history(a, b)
    time_clients(p, cache, work)
    coalesced = "SELECT puzzle_id,server_revision,time_only FROM versions ORDER BY progress_space,puzzle_id,server_revision"
    stored = p.sql(coalesced)
    assert "|t" in stored.replace("\n", " ")
    scoped = {path: a.http("GET", path).body for path in paths}
    saved = {
        path: a.get(path)
        for path in (
            "puzzles",
            "puzzles/private",
            "puzzles/check",
            "puzzles/race",
            "puzzles/race/history",
            "puzzles/race/conflicts",
        )
    }
    cid = saved["puzzles/race/conflicts"]["items"][0]["candidate_id"]
    saved["puzzles/race/conflicts/" + cid] = a.get("puzzles/race/conflicts/" + cid)
    invite = p.admin("invite")
    backup = work / "synthetic.dump"
    p.archive("backup", backup)
    restored.compose("up", "-d", "--wait", "db")
    bad = work / "partial.dump"
    bad.write_bytes(backup.read_bytes()[:100])
    restored.archive("restore", bad, False)
    assert restored.sql("SELECT to_regclass('public.instance') IS NULL") == "t"
    # Fail inside the final access-revocation transaction, after the whole archive
    # has loaded. A source-only synthetic constraint makes that UPDATE fail.
    blocked = work / "lockdown-failure.dump"
    p.sql("ALTER TABLE accounts ADD CONSTRAINT synthetic_lock_check CHECK (NOT locked)")
    try:
        p.archive("backup", blocked)
    finally:
        p.sql("ALTER TABLE accounts DROP CONSTRAINT synthetic_lock_check")
    restored.archive("restore", blocked, False)
    assert restored.sql("SELECT to_regclass('public.accounts') IS NULL") == "t"
    restored.archive("restore", backup)
    restored.archive("restore", backup, False)
    # The coalesced history and its time-only marks come back exactly.
    assert restored.sql(coalesced) == stored
    restored.up("--no-build")
    client = copy.copy(a)
    client.project = restored
    res = client.http("GET", "/v1/account", status=409)
    assert res.body["code"] == "server_generation_changed" and res.generation != a.generation
    client.generation = res.generation
    client.get("account", 401)
    client.login(401)
    client.http(
        "POST",
        "/v1/auth/register",
        {"username": "restored", "password": a.password, "device_name": "new", "invitation": invite},
        409,
    )
    change = {"username": a.name, "new_password": secrets.token_urlsafe(24), "recovery_code": a.code}
    client.http("POST", "/v1/auth/recover", change, 401)
    change["recovery_code"] = restored.admin("restore-code", a.name)
    client.http("POST", "/v1/auth/recover", change)
    client.http("POST", "/v1/auth/recover", change, 401)
    client.password = change["new_password"]
    client.login()
    for path, state in scoped.items():
        assert client.http("GET", path).body == state
    cp = scoped["/v2/spaces/test-ledger/device/checkpoint"]
    abandoned = dict(abandon_body("/v2/spaces/test-ledger/puzzles/private/mutations", b"unpublished", 7, "private"),
                     format="picross-request-abandon/v2", progress_space="test-ledger")
    assert client.http("POST","/v2/spaces/test-ledger/device/abandon",abandoned,409).body["code"] == "server_generation_changed"
    client.http("GET","/v2/spaces/test-ledger/puzzles")
    assert client.http("POST","/v2/spaces/test-ledger/device/abandon",abandoned).body["last_request_seq"] == cp["last_request_seq"] + 1
    assert client.get("account")["last_request_seq"] == 23
    assert (
        client.put("race", 24, 16, "reset", 409, definition_revision=1).body["code"]
        == "server_generation_changed"
    )
    pending = abandon_body("/v1/puzzles/race/mutations", compact(mutation(24, 16, "reset", definition_revision=1)), 24, "race")
    assert client.http("POST", "/v1/device/abandon", pending, 409).body["code"] == "server_generation_changed"
    assert client.get("device/checkpoint") == a.get("device/checkpoint")
    for path, original in saved.items():
        assert client.get(path) == original
    second = copy.copy(b)
    second.project, second.password = restored, client.password
    second.login()
    assert second.get("account")["last_request_seq"] == 8
    assert client.put("race", 7, 2, "reset", 409, definition_revision=1).body["code"] == "sequence_stale"
    assert client.put("race", 24, 16, "reset", definition_revision=1).body["server_revision"] == 17
    previous = client.get("puzzles/check")["save"]
    client.put("check", 25, 1, "reset", definition_revision=1)
    client.put("check", 26, 2, "restore", history_revision=1)
    assert client.get("puzzles/check")["save"] == previous == save("check")


def remove_image(image):
    if subprocess.check_output(["docker", "image", "ls", "--quiet", image], text=True).strip():
        subprocess.run(["docker", "image", "rm", image], check=True)


def main():
    if not __debug__:
        raise RuntimeError("Checks require normal Python assertion mode")
    report = Path(sys.argv[1]).resolve()
    if sys.argv[2:3] != ["--cache-dir"] or len(sys.argv) != 4:
        raise SystemExit("usage: test_integration.py RESULT --cache-dir TOOLCHAIN_CACHE")
    cache = Path(sys.argv[3]).resolve()
    group = "picross-sync-test-" + uuid4().hex[:12]
    image = group + ":local"
    p, restored = (Project(group + suffix, image, secrets.token_urlsafe(32)) for suffix in ("", "-restore"))
    a, b, foreign = Client(p, "primary"), Client(p, "primary"), Client(p, "foreign")
    rows = {}
    scenarios = [
        (service, (p, a)),
        (access, (p, a, foreign)),
        (recovery, (a, b)),
        (validation, (a,)),
        (competition, (a, b)),
        (retry, (a,)),
        (reset, (a, b)),
        (limits, (a, b, foreign)),
        (archive, (a, b, restored, report.parent, cache)),
    ]
    binding = {
        "source_head": os.environ["P1_PREFLIGHT_SOURCE_COMMIT"],
        "base_commit": os.environ["P1_BASE_COMMIT"],
        "tested_checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip(),
        "run_attempt": os.environ["CI_SELECTION_ATTEMPT"],
        "run_id": os.environ.get("GITHUB_RUN_ID", "local"),
    }
    with ExitStack() as stack:
        stack.callback(remove_image, image)
        stack.callback(p.down)
        stack.callback(restored.down)
        for n, (test, args) in enumerate(scenarios, 1):
            key = f"SYNC-A-{n:02}"
            test(*args)
            rows[key] = "passed"
            print(key, test.__name__, "passed", flush=True)
    report.write_text(json.dumps({"binding": binding, "results": rows}), encoding="utf-8")


if __name__ == "__main__":
    main()
