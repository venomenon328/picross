"""Generation-bound edit sessions and crash-safe, fixed-window quotas."""
import base64
from datetime import datetime, timezone
from email.utils import format_datetime
import hashlib
import hmac
from http.cookies import SimpleCookie
import ipaddress
import re
import secrets
import time
from urllib.parse import urlsplit

from .contracts import Fault, MAX, canonical, check, decode, fields, number, token, utc
from .local import atomic, locked

COOKIE = "__Secure-plan_web_edit"
SHORT = 12 * 3600
LONG = 90 * 86400
LIMITS = {"unlock_ip": (900, 10), "unlock_all": (900, 100),
          "comments_ip": (600, 20), "comments_all": (3600, 200),
          "ideas_ip": (600, 20), "ideas_all": (3600, 200),
          "reservation_sid": (60, 60), "reservation_all": (60, 300), "read_ip": (60, 120)}


def b64(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def unb64(value, size=None):
    token(value, r"[a-zA-Z0-9_-]+")
    raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    check(b64(raw) == value and (size is None or len(raw) == size))
    return raw


class Security:
    def __init__(self, state, config, clock=time.time):
        self.state = state
        self.clock = clock
        self.code = unb64(config["code"])
        self.key = unb64(config["key"])
        self.epoch = config["auth_epoch"]
        unb64(self.epoch, 16)
        check(len(self.code) >= 16 and len(config["code"]) <= 128 and len(self.key) >= 32 and self.code != self.key)
        self.origin = config["origin"]
        parsed = urlsplit(self.origin)
        check(parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password
              and self.origin == parsed.scheme + "://" + parsed.netloc)
        self.cookie_path = config["base_path"].rstrip("/") + "/api/"
        token(self.cookie_path, r"/(?:[a-zA-Z0-9_-]+/)*api/")
        self.limits = LIMITS.copy()
        for name, count in config.get("limits", {}).items():
            number(count)
            self.limits[name] = (LIMITS[name][0], count)

    def mac(self, value):
        return b64(hmac.digest(self.key, value.encode("ascii"), "sha256"))

    def initial(self):
        return {"epoch": self.epoch, "revoked": {}, "counts": {}}

    def state_signature(self, data):
        # A partial configuration rotation must fail closed even if the old
        # key and epoch were accidentally retained alongside a different code.
        return self.mac("plan-web-security-v1|" + b64(self.code) + "|" + b64(canonical(data)))

    def save(self, data):
        atomic(self.state / "security.json", {"data": data, "signature": self.state_signature(data)})

    def initialize(self):
        with locked(self.state / "security.lock"):
            check(not (self.state / "security.json").exists())
            self.save(self.initial())

    def load(self, now):
        try:
            obj = decode((self.state / "security.json").read_bytes().decode())
            fields(obj, "data signature")
            data = obj["data"]
            check(hmac.compare_digest(obj["signature"], self.state_signature(data)))
            fields(data, "epoch revoked counts")
            check(data["epoch"] == self.epoch)
            for key, expiry in list(data["revoked"].items()):
                unb64(key, 32)
                number(expiry)
                if expiry <= now:
                    del data["revoked"][key]
            for key, entry in list(data["counts"].items()):
                fields(entry, "until used")
                number(entry["until"])
                number(entry["used"])
                if entry["until"] <= now:
                    del data["counts"][key]
            return data
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            raise Fault("service_unavailable") from exc

    def parse(self, header, now, revoked):
        try:
            cookies = SimpleCookie(header)
            body, signature = cookies[COOKIE].value.split(".")
            check(hmac.compare_digest(signature, self.mac(body)))
            raw = unb64(body)
            session = decode(raw.decode())
            fields(session, "v sid auth_epoch iat exp")
            number(session["v"])
            number(session["iat"], 0)
            number(session["exp"])
            unb64(session["sid"], 32)
            check(raw == canonical(session) and session["v"] == 1 and session["auth_epoch"] == self.epoch
                  and session["iat"] <= now < session["exp"] and session["exp"] - session["iat"] in (SHORT, LONG)
                  and session["sid"] not in revoked)
            return session
        except (KeyError, TypeError, ValueError):
            return None

    def csrf(self, session):
        return self.mac("plan-web-csrf-v1|" + session["sid"] + "|" + self.epoch)

    def view(self, session):
        return dict(api_version=1, editing=bool(session), expires_at=utc(session["exp"]) if session else None,
                    remembered=bool(session and session["exp"] - session["iat"] == LONG),
                    csrf_token=self.csrf(session) if session else None)

    def authorize(self, action, cookie, csrf, client_ip, body):
        ip = self.mac(str(ipaddress.ip_address(client_ip)))
        with locked(self.state / "security.lock"):
            now = int(self.clock())
            data = self.load(now)
            session = self.parse(cookie, now, data["revoked"])
            if action == "reservation" and not session:
                raise Fault("editing_required")
            if action in ("reservation", "logout") and session:
                if not hmac.compare_digest(csrf.encode(), self.csrf(session).encode()):
                    raise Fault("csrf_rejected")
            subjects = {"unlock": [("unlock_ip", ip), ("unlock_all", "")],
                        "comments": [("comments_ip", ip), ("comments_all", "")],
                        "ideas": [("ideas_ip", ip), ("ideas_all", "")],
                        "read": [("read_ip", ip)], "logout": []}
            if action == "reservation":
                quotas = [("reservation_sid", session["sid"]), ("reservation_all", "")]
            else:
                quotas = subjects[action]
            wait = 0
            for name, subject in quotas:
                window, maximum = self.limits[name]
                until = (now // window + 1) * window
                entry = data["counts"].setdefault(name + ":" + subject, {"used": 0, "until": until})
                entry["used"] = min(MAX, entry["used"] + 1)
                if entry["used"] > maximum:
                    wait = max(wait, until - now)
            if action == "logout" and session:
                data["revoked"][session["sid"]] = session["exp"]
            self.save(data)
            if wait:
                raise Fault("rate_limited", retryable=True, retry_after_seconds=wait)
            attributes = "; Path=" + self.cookie_path + "; Secure; HttpOnly; SameSite=Strict"
            if action == "logout":
                return self.view(None), COOKIE + "=; Max-Age=0" + attributes
            if action != "unlock":
                return self.view(session), None
            if not secrets.compare_digest(body["code"].encode(), b64(self.code).encode()):
                raise Fault("unlock_failed")
            duration = LONG if body["remember"] else SHORT
            session = dict(v=1, sid=b64(secrets.token_bytes(32)), auth_epoch=self.epoch, iat=now, exp=now + duration)
            encoded = b64(canonical(session))
            if body["remember"]:
                expires = datetime.fromtimestamp(session["exp"], timezone.utc)
                attributes += f"; Max-Age={duration}; Expires=" + format_datetime(expires, usegmt=True)
            return self.view(session), COOKIE + "=" + encoded + "." + self.mac(encoded) + attributes
