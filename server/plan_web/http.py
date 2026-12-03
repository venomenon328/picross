"""Loopback HTTP boundary for the planning reverse proxy."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re

from . import comments
from .contracts import Fault, PUZZLE, UUID, check, decode, encode, fields


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # URLs and headers may contain sensitive input.

    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def send_json(self, status, value, headers=None):
        raw = encode(value)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(raw)))
        for key, val in (headers or {}).items():
            self.send_header(key, val)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)

    def single(self, key, default=""):
        values = self.headers.get_all(key) or []
        if len(values) > 1:
            raise Fault("invalid_request")
        return values[0] if values else default

    def request_body(self, mutation, limit):
        length = self.single("Content-Length", "0")
        if self.single("Transfer-Encoding") or not re.fullmatch(r"[0-9]{1,12}", length):
            raise Fault("invalid_request")
        size = int(length)
        if size > limit:
            raise Fault("body_too_large")
        if not mutation:
            if size:
                raise Fault("invalid_request")
            return None
        if self.single("Origin") != self.server.security.origin or self.single("X-Plan-Web-Request") != "1":
            raise Fault("origin_rejected")
        if not re.fullmatch(r"application/json(?:\s*;\s*charset=utf-8)?", self.single("Content-Type"), re.I):
            raise Fault("unsupported_media_type")
        return decode(self.rfile.read(size).decode("utf-8"))

    def dispatch(self):
        service, security = self.server.service, self.server.security
        prefix = security.cookie_path + "v1/"
        if "?" in self.path or "#" in self.path:
            raise Fault("invalid_request")
        projection = self.single("X-Plan-Web-Projection", None)
        route = self.path.removeprefix(prefix) if self.path.startswith(prefix) else None
        reservation = route and re.fullmatch("reservations/" + PUZZLE, route)
        method = self.command
        expanded = projection is not None
        comment_id = re.fullmatch("comments/(" + UUID + ")", route or "")
        comment_write = (method, route) == ("POST", "comments") or (method == "DELETE" and comment_id)
        if comment_write and projection != "expanded-v2":
            raise Fault("invalid_request")
        if expanded:
            projected_route = (comment_write or (method, route) in (("GET", "state"), ("POST", "ideas"))
                               or (method == "PUT" and reservation))
            if projection not in ("expanded-v1", "expanded-v2") or not projected_route:
                raise Fault("invalid_request")
            self.extra["Vary"] = "X-Plan-Web-Projection"
        routes = {"state": ["GET"], "session": ["GET"], "ideas": ["GET", "POST"],
                  "unlock": ["POST"], "logout": ["POST"], "comments": ["POST"]}
        if reservation:
            allowed = ["PUT"]
        elif comment_id:
            allowed = ["DELETE"]
        elif route and re.fullmatch("ideas/" + UUID, route):
            allowed = ["GET"]
        elif route in routes:
            allowed = routes[route]
        else:
            raise Fault("not_found")
        if method not in allowed:
            self.extra["Allow"] = ", ".join(allowed)
            raise Fault("method_not_allowed")
        body = self.request_body(method != "GET", 16384 if (method, route) == ("POST", "comments") else 4096)
        action = "read" if method == "GET" else "reservation" if method == "PUT" else route
        if comment_write:
            action = "comments"
        if action == "unlock":
            fields(body, "code remember")
            check(isinstance(body["code"], str) and len(body["code"]) <= 128 and type(body["remember"]) is bool)
        if action == "logout":
            fields(body, "")
        peer = self.client_address[0]
        ip = self.single("X-Real-IP", peer) if peer == self.server.proxy else peer
        session, cookie = security.authorize(action, self.single("Cookie"), self.single("X-CSRF-Token"), ip, body)
        if cookie:
            self.extra["Set-Cookie"] = cookie
        if route in ("session", "unlock", "logout"):
            return 200, session
        if route == "state":
            return 200, service.state(expanded=expanded, comments=projection == "expanded-v2")
        if comment_write:
            result = comments.write(service, body, comment_id[1] if comment_id else None)
            return 201 if result["outcome"] == "created" else 200, result
        if route == "ideas":
            if method == "GET":
                return 200, service.ideas()
            result = service.submit(body, expanded=expanded)
            return 200 if result["replayed"] else 201, result
        identifier = route.split("/")[1]
        if method == "GET":
            return 200, service.idea(identifier)
        return 200, service.reserve(identifier, body, expanded=expanded)

    def handle_api(self):
        self.extra = {}
        try:
            status, value = self.dispatch()
        except Exception as exc:
            if isinstance(exc, Fault):
                error = exc
            elif isinstance(exc, (ValueError, UnicodeError, RecursionError)):
                error = Fault("invalid_request")
            else:
                error = Fault("service_unavailable")
            if error.code == "rate_limited":
                self.extra["Retry-After"] = str(error.error["retry_after_seconds"])
            status, value = error.status, {"api_version": 1, "error": error.error}
        self.send_json(status, value, self.extra)

    def __getattr__(self, name):
        if name.startswith("do_"):
            return self.handle_api
        raise AttributeError(name)


def server(service, security, port=8764, *, proxy="127.0.0.1"):
    http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    http.service, http.security, http.proxy = service, security, proxy
    return http
