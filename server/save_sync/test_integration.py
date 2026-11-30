"""Synthetic black-box acceptance run against two private Compose projects."""

import concurrent.futures
import copy
import platform
import hashlib
import http.client
import json
import os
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
    assert p.sql("SELECT version FROM instance") == "3"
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
        p.sql("UPDATE instance SET version=3")
    api = a.http("GET", "/openapi.json").body
    assert len(api["paths"]) == 26 and api["components"]["schemas"]["Save"]["additionalProperties"] is False
    headers = api["paths"]["/v1/account"]["get"]["responses"]["200"]["headers"]
    assert (
        headers["X-Picross-Generation"]["required"]
        and headers["Cache-Control"]["schema"]["const"] == "no-store"
    )
    print("PostgreSQL", p.sql("SHOW server_version"), flush=True)


def access(p, a, foreign):
    body = a.register()
    a.http("POST", "/v1/auth/register", dict(body, username="other"), 409)
    foreign.register()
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


def campaign_roundtrip(p, work, cache):
    # Both processes use the production transport against this job's private API.
    root = HERE.parents[1]
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / "tools"))
    import p1_preflight as tool
    from product_fixtures import copy_regression_game

    host = platform.system()
    asset = tool.EDITORS[host]
    archive = cache / asset.name
    if not archive.exists():
        urls = tool.official_asset_urls(tool.request_json(tool.RELEASE_API), (asset,))
        tool.download_asset(urls[asset.name], archive, asset.sha256, 600)
    tool.verify_sha256(archive, asset.sha256)
    editor = tool.extract_editor(archive, work / "editor", host)
    project = work / "synthetic-game"
    copy_regression_game(root, project)
    writer = Client(p, "campaign-trip")
    writer.register()
    reader = Client(p, writer.name)
    reader.password = writer.password
    reader.login()
    legacy_device = Client(p, writer.name)
    legacy_device.password = writer.password
    legacy_device.login()
    old = compact(mutation(1, 0, "snapshot", save=save("T-01")))
    for name, client in (("writer", writer), ("reader", reader)):
        env = tool.isolated_environment(work / name, host)
        credentials = dict(client.get("account"), token=client.token, generation=client.generation)
        env.update(KAMP_TEST_SESSION=json.dumps(credentials), KAMP_TEST_HOST=f"http://127.0.0.1:{p.port}")
        result = tool.run_command("isolated " + name, [str(editor), "--headless", "--path", str(project),
                                  "--script", "res://tests/campaign_roundtrip.gd", "--", "--" + name], env, 90)
        tool.require_success(result, "KAMP_A_T02_" + name.upper() + "_OK")
        record = client.http("GET", "/v2/spaces/test-trip/puzzles/T-01").body["save"]
        assert record["performance"] == {"ever_solved": True, "best_stars": 2}
        if name == "writer":
            original = record["attempt"]
            assert original["help_count"] == 1 and record["completed"]
            legacy_device.http("POST", "/v1/puzzles/T-01/mutations", old)
        else:
            assert record["attempt"]["id"] != original["id"] and record["attempt"]["help_count"] == 0
            assert not record["completed"] and set(record["cells"]) == {-1}
    assert legacy_device.get("puzzles/T-01")["save"] == save("T-01")

    space = "/v2/spaces/test-trip/puzzles/"
    path = space + "T-01"
    current = writer.http("GET", path).body
    conflict = dict(mutation(1, 0, "snapshot", save=current["save"]),
                    format="picross-sync/v2", progress_space="test-trip")
    legacy_device.http("GET", space.rstrip("/"))
    receipt = legacy_device.http("POST", path + "/mutations", conflict, 409).body
    assert receipt["code"] == "conflict_saved"
    conflicts = writer.http("GET", path + "/conflicts").body
    independent = writer.http("GET", space + "T-02").body["save"]
    assert independent["attempt"]["help_count"] == 1

    next_device = Client(p, writer.name)
    next_device.password = writer.password
    next_device.login()
    env = tool.isolated_environment(work / "conflict-reader", host)
    credentials = dict(next_device.get("account"), token=next_device.token, generation=next_device.generation)
    env.update(KAMP_TEST_SESSION=json.dumps(credentials), KAMP_TEST_HOST=f"http://127.0.0.1:{p.port}")
    result = tool.run_command("isolated conflict reader", [str(editor), "--headless", "--path", str(project),
                              "--script", "res://tests/campaign_roundtrip.gd", "--", "--conflict-reader"], env, 90)
    tool.require_success(result, "KAMP_A_R01_B03_OK")
    independent["attempt"]["help_count"] = 2
    assert writer.http("GET", space + "T-02").body["save"] == independent
    assert writer.http("GET", path).body == current
    assert writer.http("GET", path + "/conflicts").body == conflicts
    campaign_conflict_regressions(p, work, host, tool, editor, project, writer, independent)


def campaign_conflict_regressions(p, work, host, tool, editor, project, writer, independent):
    def run(client, profile, space, mode, marker):
        env = tool.isolated_environment(work / profile, host)
        credentials = dict(client.get("account"), token=client.token, generation=client.generation)
        env.update(KAMP_TEST_SESSION=json.dumps(credentials), KAMP_TEST_HOST=f"http://127.0.0.1:{p.port}",
                   KAMP_TEST_SPACE=space)
        result = tool.run_command("isolated " + mode, [str(editor), "--headless", "--path", str(project),
                                  "--script", "res://tests/campaign_roundtrip.gd", "--", "--" + mode], env, 90)
        tool.require_success(result, marker)

    offline = Client(p, writer.name)
    offline.password = writer.password
    offline.login()
    space = "offline-score"
    for client, profile, mode in ((writer, "stale-a", "stale-seed"), (offline, "stale-b", "stale-local"),
                                  (writer, "stale-a", "stale-help"), (offline, "stale-b", "stale-send"),
                                  (offline, "stale-b", "stale-resume")):
        run(client, profile, space, mode, "KAMP_A_R01_B01_OK")
    first = offline.http("GET", f"/v2/spaces/{space}/puzzles/T-01").body["save"]
    second = offline.http("GET", f"/v2/spaces/{space}/puzzles/T-02").body["save"]
    assert first["performance"]["best_stars"] == 2 and not first["completed"] and first["attempt"]["help_count"] == 0
    assert second["performance"]["best_stars"] == 3

    space = "old-raster"
    prefix = f"/v2/spaces/{space}/puzzles"
    assert writer.http("GET", prefix).body["items"] == []
    bad = dict(first, progress_space=space, definition_revision=first["definition_revision"] + 1)
    good = dict(independent, progress_space=space, attempt=dict(independent["attempt"], help_count=1))
    for seq, snapshot in enumerate((bad, good), 1):
        body = dict(mutation(seq, 0, "snapshot", save=snapshot), format="picross-sync/v2", progress_space=space)
        writer.http("POST", f"{prefix}/{snapshot['definition_id']}/mutations", body)
    assert all(row["conflict_count"] == 0 for row in writer.http("GET", prefix).body["items"])
    protected = writer.http("GET", prefix + "/T-01").body
    run(offline, "revision-reader", space, "revision-reader", "KAMP_A_R01_B04_OK")
    assert writer.http("GET", prefix + "/T-01").body == protected
    good["attempt"]["help_count"] = 2
    assert writer.http("GET", prefix + "/T-02").body["save"] == good


def archive(a, b, restored, work):
    p = a.project
    p.env.update(SYNC_PUZZLES="2000", SYNC_DEVICES="100")
    p.up()
    paths = scoped_sync(a, b) + stale_completion(a, b)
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
        (archive, (a, b, restored, report.parent)),
    ]
    with ExitStack() as stack:
        stack.callback(remove_image, image)
        stack.callback(p.down)
        stack.callback(restored.down)
        for n, (test, args) in enumerate(scenarios, 1):
            key = f"SYNC-A-{n:02}"
            test(*args)
            rows[key] = "passed"
            print(key, test.__name__, "passed", flush=True)
        if len(sys.argv) > 2:
            assert sys.argv[2] == "--campaign-editor-cache"
            campaign_roundtrip(p, report.parent, Path(sys.argv[3]).resolve())
            rows["KAMP-A-T02"] = "passed"
    binding = {
        "source_head": os.environ["P1_PREFLIGHT_SOURCE_COMMIT"],
        "base_commit": os.environ["P1_BASE_COMMIT"],
        "tested_checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip(),
        "run_attempt": os.environ["CI_SELECTION_ATTEMPT"],
        "run_id": os.environ.get("GITHUB_RUN_ID", "local"),
    }
    report.write_text(json.dumps({"binding": binding, "results": rows}), encoding="utf-8")


if __name__ == "__main__":
    main()
