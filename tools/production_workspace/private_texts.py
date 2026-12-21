"""One private draft per local handle. Never part of an order or worktree."""
from uuid import uuid4
import re
import threading

from tools import i18n_edit as edit, i18n_model as model
from tools.puzzle_production import catalog_io as io, current_authoring as current
from tools.puzzle_production import motif_transfer as exchange
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import exact_keys, Aborted
from .motifs import Relations

FORMAT = "pw-private-text/v1"
LIMIT = 512 * 1024
FIELDS = ("name", "info")
CONFLICT = "Entwurf geändert. Neu öffnen und beide Fassungen vergleichen."


def filename(key):
    return "private-texts/" + exchange.handle(key) + ".json"


def validate(doc, key):
    exchange.checked(doc, "format key id commit fields pending generation")
    require(doc["key"] == key and doc["format"] == FORMAT and type(doc["generation"]) is int
            and doc["generation"] > 0, "Ungültiger Entwurf.")
    if doc["id"] is not None:
        model.puzzle(doc["id"], "x")
        require(re.fullmatch("[0-9a-f]{40}", doc["commit"]), "Quellstand fehlt.")
    else:
        require(doc["commit"] is None, "Unerwartete Quelle.")
    exact_keys(doc["fields"], set(FIELDS))
    for kind, field in doc["fields"].items():
        exact_keys(field, {"de", "text", "origin", "base", "version"})
        for name in ("de", "text"):
            if field[name] != "":
                model._string(field[name], name)
                if kind == "name":
                    require(len(field[name]) <= 128 and not re.search(r"[\t\n\x7f-\x9f\u2028\u2029]", field[name]),
                            "Name einzeilig, höchstens 128 Zeichen.")
        require(field["origin"] in ("manual", "ai") and field["base"] == "unknown", "Unbekannte Herkunft.")
        require(field["version"] == version(doc["id"], kind, field["de"]), "Quellbindung defekt.")
    if doc["pending"] is not None:
        packet = exchange.packet(model._bytes(doc["pending"]))
        require(packet["id"] == doc["id"] and all(doc["fields"][k.split(".")[-1]] == v
                for k, v in packet["fields"].items()), "Fremde Übergabe.")
    return doc


def version(identifier, kind, de):
    if not identifier or not de:
        return None
    return model.version(exchange.source_row(identifier, kind, de))


class Drafts:
    def __init__(self, service):
        self.service = service
        self.lock = threading.RLock()
        self.jobs = {}

    @property
    def root(self):
        return self.service.repository.state

    def read(self, key):
        raw = io.read(self.root, filename(key), LIMIT, missing=True)
        return None if raw is None else validate(io.json_bytes(raw, LIMIT), key)

    def store(self, doc, expected):
        key = doc["key"]
        doc = exchange.seal({**doc, "generation": doc["generation"] + 1})
        validate(doc, key)
        raw = model._bytes(doc) + b"\n"
        require(len(raw) <= LIMIT, "Entwurf zu groß.")
        require((self.read(key) or {}).get("digest") == expected, CONFLICT)
        current._atomic(self.root, filename(key), raw)
        require(self.read(key) == doc, "Speicherung unklar. Entwurf neu öffnen.")
        return doc

    def index(self):
        rows = []
        for path in io.safe(self.root, "private-texts").glob("*.json"):
            try:
                doc = self.read(path.stem)
                rows.append(dict(key=doc["key"], id=doc["id"], name=doc["fields"]["name"]["de"],
                                 pending=bool(doc["pending"])))
            except (Aborted, ValueError, OSError, TypeError, KeyError):
                rows.append(dict(key=path.stem, error=True))
        return rows

    def source(self, view):
        exact_keys(view, {"jid", "snapshot", "commit"})
        job = self.service.selected(view["jid"], view["snapshot"])
        state = self.service.status()
        pid = job["puzzle_id"]
        require(job["commit"] == view["commit"] and not state.get("sync_error")
                and state["update"]["state"] not in ("running", "error")
                and any(m["current_job"] == view["jid"] for m in state["motifs"])
                and (not self.service.repository.remote or state["remote_confirmed"]), "Aktuelle Quelle neu laden.")
        record = self.service.detail(view["jid"])["facts"]["originals"]["record"]
        require(record["puzzle_id"] == pid and record["operation"] == "production", "Falsches Motiv.")
        note = record.get("info") or {}
        text = (note.get("draft") or {}).get("text", "")
        eligible = (note.get("subject") or {}).get("image") and not note.get("proposal")
        source = dict(name=record["title"], info=text if eligible and text.strip() else "")
        receipt = None
        locked = record["state"] == "registered"
        if self.service.inbox:
            with self.service.inbox.view_lock:
                inbox = self.service.inbox.view
                receipt = inbox.get("text_receipts", {}).get(pid)
                locked |= any(row["puzzle_id"] == pid for row in inbox["orders"])
                if receipt and inbox["drafts"].get(receipt["key"]) != pid:
                    receipt = None
        if receipt and receipt["head"] != job["commit"]:
            require(Relations(self.service.repository).compare(job["commit"], receipt["head"]) == "ahead",
                    "Quellstand folgt nicht eindeutig auf den bestätigten Empfang.")
        return pid, source, locked, receipt, record["brief"]

    def action(self, body):
        with self.lock:
            return self.dispatch(body)

    def dispatch(self, body):
        exact_keys(body, {"action", "key", "expected", "view", "data"})
        action, key, expected, view, data = (body[k] for k in ("action", "key", "expected", "view", "data"))
        if action == "list":
            return dict(rows=self.index())
        current_source = None
        if action == "find":
            current_source = self.source(view)
            pid, source, locked, receipt, brief = current_source
            rows = self.index()
            bound = [row["key"] for row in rows if row.get("id") == pid]
            matches = [row["key"] for row in rows if not row.get("error") and not row["id"] and
                       ((receipt and receipt["key"] == row["key"]) or
                        (not receipt and "PW-" + model._hash(["order", row["key"]])[:24] in brief.split()))]
            require(len(bound + matches) <= 1, "Zuordnung mehrdeutig. Private Entwürfe vergleichen.")
            key = next(iter(bound + matches), None)
            action = "open"
        if action == "open" and not key:
            key = str(uuid4())
        old = self.read(key)
        if action != "open":
            require((old or {}).get("digest") == expected, CONFLICT)
        doc = {k: v for k, v in old.items() if k != "digest"} if old else dict(
            format=FORMAT, key=key, generation=0, id=None, commit=None, fields={}, pending=None)
        if action == "delete":
            require(old and not doc["pending"] and data == key, "Offene Übergabe oder Bestätigung fehlt.")
            io.safe(self.root, filename(key)).unlink()
            return dict(deleted=self.read(key) is None)
        if action in ("received", "abort"):
            require(doc["pending"] and data == doc["pending"]["digest"], "Übergabe prüfen.")
            doc["pending"] = None
            return dict(saved=self.store(doc, expected))
        if action == "download":
            require(doc["pending"], "Keine offene Übergabe.")
            return dict(packet=doc["pending"])
        pid, source, locked, receipt, brief = (current_source or self.source(view)) if view else (None, {}, False, None, "")
        if not view and self.service.inbox:
            with self.service.inbox.view_lock:
                locked = any(row.get("draft_id") == key for row in self.service.inbox.view["orders"])
        if action == "open" and not view:
            return dict(key=key, saved=old, locked=locked or bool(doc["id"]))
        require(not doc["id"] or doc["id"] == pid, "Entwurf gehört zu einer anderen Produktions-ID.")
        mapping = bool(old and not doc["id"] and pid)
        if mapping:
            # First Codex orders echo an opaque order code in the creative brief.
            code = "PW-" + model._hash(["order", key])[:24]
            if receipt:
                require(receipt["key"] == key and receipt["id"] == pid, "Auftrag und Empfangsbeleg passen nicht.")
            else:
                require([line.strip() for line in brief.splitlines()].count(code) == 1,
                        "Eindeutige Auftragskennung im Briefing fehlt.")
                if self.service.inbox:
                    with self.service.inbox.view_lock:
                        assigned = self.service.inbox.view["drafts"].get(key)
                    require(not assigned or assigned == pid, "Lokaler Auftrag gehört zu einer anderen ID.")
        if action == "open":
            return dict(key=key, saved=old, id=pid, source=source, locked=locked, mapping=mapping,
                        receipt=receipt if mapping else None)
        require(not locked and not doc["pending"], "Nur Lesen. Ursprünglichen Vorgang abschließen.")
        if action == "save":
            if pid and not doc["id"]:
                require(not any(row.get("id") == pid for row in self.index()), CONFLICT)
            exact_keys(data, {"texts", "de", "confirm", "ai"})
            exact_keys(data["texts"], set(FIELDS))
            exact_keys(data["de"], set(FIELDS))
            require(isinstance(data["ai"], dict) and set(data["ai"]) <= set(FIELDS), "Falsche KI-Auswahl.")
            require(not pid or source == data["de"], "Quelltext geändert.")
            if mapping:
                require(data["confirm"] == pid, "Zuordnung bestätigen.")
            for kind in FIELDS:
                prior = doc["fields"].get(kind, {})
                text, de = data["texts"][kind], data["de"][kind]
                if pid and not de:
                    require(text == prior.get("text", ""), "Deutsche Quelle fehlt.")
                    de = prior.get("de", "")
                if prior.get("text") and prior.get("de") != de:
                    require(data["confirm"] == (pid or key), "Quellenwechsel bestätigen.")
                origin = prior.get("origin", "manual") if text == prior.get("text") else "manual"
                token = data["ai"].get(kind)
                if token:
                    require(self.jobs.get(token) == (key, expected, view, kind, text), "Vorschlag abgelaufen.")
                    origin = "ai"
                doc["fields"][kind] = dict(text=text, de=de, version=version(pid, kind, de),
                                            origin=origin, base="unknown")
            doc.update(id=pid, commit=view["commit"] if view else None)
            return dict(saved=self.store(doc, expected), code="PW-" + model._hash(["order", key])[:24])
        require(pid and doc["id"] == pid and not mapping, "Zuerst am bestätigten Motiv speichern.")
        if action == "export":
            require(isinstance(data, list) and data and len(set(data)) == len(data), "Felder auswählen.")
            fields = {}
            for kind in data:
                require(kind in FIELDS and source[kind] and doc["fields"][kind]["text"] and doc["fields"][kind]["de"] == source[kind],
                        "Deutsche Quelle fehlt oder ist veraltet.")
                fields[f"puzzle.{pid}.{kind}"] = doc["fields"][kind]
            doc["pending"] = exchange.seal(dict(format=exchange.FORMAT, transfer=str(uuid4()), id=pid, fields=fields))
            return dict(saved=self.store(doc, expected))
        return self.exchange(action, data, key, expected, view, pid, source)

    def exchange(self, action, data, key, expected, view, pid, source):
        require(action in ("prompt", "reply"), "Unbekannte Aktion.")
        exact_keys(data, {"kind"} if action == "prompt" else {"kind", "job", "raw"})
        kind = data["kind"]
        require(kind in FIELDS and source[kind], "Quelle fehlt.")
        row = exchange.source_row(pid, kind, source[kind])
        stock = edit.Stock(model.encode([row], locale="de"), model.encode([], **exchange.POLICY), **exchange.POLICY)
        binding = (key, expected, view, kind)
        if action == "prompt":
            job, = stock.groups()
            if len(self.jobs) >= 32:
                del self.jobs[next(iter(self.jobs))]
            self.jobs[job.id] = (*binding, job)
            return dict(job=job.id, prompt=job.prompt().decode())
        saved = self.jobs.get(data["job"])
        require(saved and saved[:-1] == binding and isinstance(saved[-1], edit.Job), "Auftrag abgelaufen.")
        change = saved[-1].preview(stock, data["raw"].encode())[row["key"]]
        self.jobs[data["job"]] = (*binding, change["suggestion"])
        return dict(text=change["suggestion"])
