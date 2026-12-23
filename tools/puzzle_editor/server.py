"""Bounded loopback session and asynchronous calls to the shared writers."""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import base64
import hmac
import json
import os
import re
import secrets
import socket
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from tools.puzzle_production import catalog_io as io, editor_change
from tools.puzzle_production import catalog_transaction as tx, content_registry
from tools.puzzle_production import catalog_publication
from tools.puzzle_production.contract import digest, exact_keys
from tools.puzzle_production.authoring_package import require
from .instance import Instance
from .translations import Translations

API = "/api/pe/v1/"
FORMAT = "picross-pe-api-v1"
UI = Path(__file__).parent/"ui"
CODE = Path(__file__).resolve().parents[2]
HEX = re.compile(r"[0-9a-f]{32}")
PILOTS = {"wasserwelt": "water", "landschaften-natur": "nature"}


def encoded(value): return editor_change.encoded(value)


def pending(root):
    from tools.puzzle_production.editor_change import pending as check
    return check(root)


def summary(request, after):
    """Short German label of one applied change for the queue, PR and CI plan."""
    if request["id"] is None:
        operation = request["metadata"][0]
        labels = {"category_create": "Kategorie angelegt", "category_rename": "Kategorie umbenannt",
                  "category_delete": "Kategorie gelöscht"}
        rows = [c for c in after if c["kind"] == "category"]
        name = next(((c["after"] or c["before"])["name"] for c in rows), operation.get("name", ""))
        return labels[operation["op"]] + ": " + name
    if request.get("format") == editor_change.PALETTE_REQUEST:
        colors = ", ".join(f"{i} {rgb}" for i, rgb in enumerate(request["colors"], 1))
        effect = "Neustart" if after["save"] == "restart" else "Fortschritt bleibt"
        return f"{request['id']} · Palette {colors} · {len(after['affected_cells'])} Zellen · {effect}"
    parts = []
    metadata = request["metadata"] or {}
    for key, label in (("name", "Name"), ("category_id", "Kategorie")):
        if key in metadata: parts.append(label)
    if "visible" in metadata: parts.append("eingeblendet" if metadata["visible"] else "ausgeblendet")
    for key, label in (("text", "Raster"), ("reveal", "Abschlussbild"), ("background", "Hintergrund")):
        if request[key] is not None: parts.append(label)
    if isinstance(after, dict):
        name = after["metadata"]["name"]
    else:  # Pure metadata plans list their puzzle/category rows.
        name = next(c["after"]["name"] for c in after if c["kind"] == "puzzle" and c["id"] == request["id"])
    return name + ": " + ", ".join(parts)


def replayable(request, after):
    """The request as it must be replayed: a new category keeps its generated ID."""
    request = json.loads(json.dumps(request))
    if request["id"] is None and request["metadata"][0]["op"] == "category_create":
        created = [c for c in after if c["kind"] == "category" and c["before"] is None]
        require(len(created) == 1, "Neue Kategorie nicht eindeutig.")
        request["metadata"][0]["id"] = created[0]["id"]
    return request


def catalog(root):
    from tools.puzzle_production.editor_change import listing
    return listing(root)


class Service:
    def __init__(self, root, *, temporary=None, state=None, stock=None):
        self.root = io.external(root)
        self.stock = stock
        from .settings import Settings
        self.settings = Settings(state)
        require(not self.settings.directory.is_relative_to(self.root), "Programmeinstellungen müssen außerhalb des Checkouts liegen.")
        require(self.root.is_dir() and io.safe(self.root, ".git").exists(), "Vorhandenes Picross-Gitcheckout wählen.")
        # A confirmed integrated checkout can also be interrupted between files.
        # Keep the service reachable for explicit completion of that journal.
        pending_state = pending(self.root)
        integrated_pending = self.integrated_pending()
        if not pending_state and not integrated_pending: catalog(self.root)
        temp_base = io.external(temporary if temporary is not None else tempfile.gettempdir())
        require(not temp_base.is_relative_to(self.root),
                "Editor-Tempablage muss außerhalb des Checkouts liegen.")
        self.instance = Instance(self.root)
        try:
            if stock and not pending_state and not integrated_pending:
                from . import info_queue
                info_queue.reconcile(stock)
            self.directory = tempfile.TemporaryDirectory(prefix="picross-pe-", dir=temp_base)
        except BaseException:
            self.instance.close(); raise
        self.work = io.external(self.directory.name)
        require(not self.work.is_relative_to(self.root) and not self.root.is_relative_to(self.work),
                "Editor-Tempablage muss außerhalb des Checkouts liegen.")
        self.translations = Translations(self.root, self.settings, stock)
        self.note_epoch = secrets.token_hex(16)
        self.secret = secrets.token_hex(32)
        self.origin, self.stopping, self.job = None, False, None
        self.lock = threading.RLock()
        self.thread, self.http, self.server_thread = None, None, None
        self.assets, self.uploads, self.plans, self.details = {}, {}, {}, {}
        self.worker = None; self.worker_log = None

    def bind(self, port=0):
        self.http = HTTP(("127.0.0.1", port), Handler)
        self.http.service = self
        self.origin = "http://127.0.0.1:"+str(self.http.server_port)
        self.server_thread = threading.Thread(target=self.http.serve_forever, name="PE-http")
        self.server_thread.start()
        return self.origin

    def url(self): return self.origin+"/#"+self.secret

    def status(self):
        with self.lock:
            if not self.thread or not self.thread.is_alive(): self.purge()
            job = dict(self.job) if self.job else None
            if job:
                job.pop("started", None)
                if job["state"] == "running": job["elapsed_seconds"] = round(time.monotonic()-self.job["started"], 1)
            running = bool(self.thread and self.thread.is_alive())
            return {"format": FORMAT, "checkout": str(self.root), "origin": self.origin,
                    "stopping": self.stopping, "recovery_required": False if running else pending(self.root), "job": job,
                    "stock": None if running else self.stock_status()}

    def stock_status(self):
        if self.stock is None: return None
        from . import publication
        state = self.stock.state()
        rows = self.stock.entries()
        op = publication.load(self.stock)
        return {"base": state["base"], "applied": state["applied"],
                "entries": [{"name": r["name"], "id": r["id"], "summary": r["summary"]} for r in rows],
                "publication": None if op is None else {**{k: op.get(k) for k in ("step", "branch", "pr", "summaries")},
                                                        "integrated": "integrated" in op},
                "last": publication.last(self.stock), "auth": self.settings.read()["auth"]}

    def integrated_pending(self):
        if self.stock is None:
            return False
        from . import publication
        op = publication.load(self.stock)
        return op is not None and "integrated" in op

    def idle(self):
        require(not self.stopping, "Editor wird beendet.")
        require(not self.thread or not self.thread.is_alive(), "Fachprüfung läuft. Danach erneut versuchen.")

    def purge(self):
        now = time.monotonic()
        for key, row in list(self.uploads.items()):
            if row["expires"] < now:
                io.safe(self.work, row["file"]).unlink(missing_ok=True)
                self.uploads.pop(key)
        for key, row in list(self.plans.items()):
            if row["expires"] < now:
                self.remove_plan(key)

    def remove_plan(self, key):
        row = self.plans.pop(key)
        path = io.external(row["work"])
        require(path.is_relative_to(self.work), "Ungültige eigene Planablage.")
        require(path.name == "work" and re.fullmatch(r"job-[0-9a-f]{32}", path.parent.name) and path.parent.parent == self.work,
                "Ungültige eigene Planwurzel.")
        path = path.parent
        # Verify all components before deleting only our own plan workspace.
        for child in path.rglob("*"): io.safe(path, child.relative_to(path).as_posix())
        shutil.rmtree(path)

    def notes(self, action, body):
        self.idle()
        if action == "preview":
            for key in list(self.plans):
                self.remove_plan(key)
        def complete(result, work):
            if "context" in result:
                image = result["context"]["image"]
                result["asset"] = self.asset(image["file"], expected=image["sha256"])
            if result.get("applied"):
                self.translations.reset()
                self.invalidate()
            return result
        return self.start("notes", dict(action=action, body=body, own=self.stock is not None,
                                        directory=str(self.settings.directory), epoch=self.note_epoch),
                          complete=complete)

    def invalidate(self):
        self.note_epoch = secrets.token_hex(16)
        for key in list(self.plans): self.remove_plan(key)

    def asset(self, path, *, root=None, expected=None, validated=False):
        root = self.root if root is None else root
        for key, row in self.assets.items():
            if row["root"] == root and row["file"] == path and row["sha256"] == expected: return key
        while len(self.assets) >= 32: self.assets.pop(next(iter(self.assets)))
        key = secrets.token_hex(16)
        self.assets[key] = {"root": root, "file": path, "sha256": expected, "validated": validated}
        return key

    def picture(self, key):
        require(HEX.fullmatch(key) and key in self.assets, "Bild ist nicht freigegeben. Detail neu laden.")
        row = self.assets[key]
        raw = io.read(row["root"], row["file"], 32*1024*1024)
        require(row["sha256"] is None or io.checksum(raw) == row["sha256"], "Bildbytes geändert. Neu laden.")
        if row["file"].endswith(".svg") and not row["validated"]:
            from tools.puzzle_production.editor_image_input import validate_reveal
            validate_reveal(raw, ".svg")
            row["validated"] = row["sha256"] is not None
        return raw, "image/svg+xml" if row["file"].endswith(".svg") else "image/png"

    def standard(self, identifier):
        assets = []
        if identifier in PILOTS:
            assets = [self.asset("game/art/drawing/margins/"+PILOTS[identifier]+"_"+side+".png", root=CODE) for side in ("left", "right")]
        return {"format": FORMAT, "assets": assets}

    def start_worker(self):
        if self.worker is not None:
            require(self.worker.poll() is None, "Fachprozess beendet. Editor neu starten; ggf. Recovery prüfen.")
            return
        command = [sys.executable, "--session"] if getattr(sys, "frozen", False) else [sys.executable, "-I", "-c",
            "import sys;sys.path.insert(0,sys.argv[1]);from tools.puzzle_editor.worker import loop;loop(sys.argv[2])", str(CODE)]
        env = os.environ.copy()
        temp = self.work/"session-temp"; temp.mkdir()
        env.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp), PYTHONNOUSERSITE="1")
        self.worker_log = (self.work/"worker.log").open("wb")
        self.worker = subprocess.Popen(command+[str(self.work)], cwd=CODE, env=env,
            stdin=subprocess.PIPE, stdout=self.worker_log, stderr=self.worker_log,
            text=True, encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def start(self, action, body, *, work=None, complete=None):
        self.idle()
        jid = secrets.token_hex(16)
        jobdir = self.work/("job-"+jid)
        jobdir.mkdir()
        work = jobdir/"work" if work is None else work
        work.mkdir(exist_ok=True)
        payload = {"root": str(self.root), "work": str(work), "action": action, "body": body}
        (jobdir/"job.json").write_bytes(encoded(payload))
        self.job = {"id": jid, "operation": action, "state": "running", "stage": "Fachoperation gestartet: "+action,
                    "started": time.monotonic(), "result": None, "error": None}

        def execute():
            result, error = None, None
            try:
                self.start_worker()
                self.worker.stdin.write(str(jobdir/"job.json")+"\n"); self.worker.stdin.flush()
                while not (jobdir/"result.json").exists():
                    require(self.worker.poll() is None, "Fachprozess fehlgeschlagen. Neu starten; ggf. Recovery prüfen.")
                    time.sleep(.025)
                    with self.lock:
                        try:
                            progress = io.read(jobdir, "progress.json", 4096, missing=True)
                            if progress is not None:
                                progress = io.json_bytes(progress, 4096)
                                exact_keys(progress, {"stage", "elapsed_seconds"})
                                require(isinstance(progress["stage"], str) and len(progress["stage"]) <= 512, "Ungültige Fachprozessphase")
                                self.job["stage"] = progress["stage"]
                        except Exception:
                            pass
                value = io.json_bytes(io.read(jobdir, "result.json", 48*1024*1024), 48*1024*1024)
                require(not value["error"], value["error"] or "Fachprüfung fehlgeschlagen.")
                result = value["result"]
                with self.lock:
                    if complete is not None: result = complete(result, work)
            except Exception as exc:
                error = str(exc)[:2048]
            finally:
                if action == "validate_upload" and not any(row["file"] == body["file"] for row in self.uploads.values()):
                    io.safe(self.work, body["file"]).unlink(missing_ok=True)
                # Keep only the current plan; all other per-operation work ends here.
                keep = any(Path(row["work"]).is_relative_to(jobdir) for row in self.plans.values())
                if not keep:
                    for child in jobdir.rglob("*"): io.safe(jobdir, child.relative_to(jobdir).as_posix())
                    shutil.rmtree(jobdir)
                with self.lock:
                    self.job.update(state="error" if error else "done", stage="Fachoperation fehlgeschlagen" if error else "Readback / Fachoperation abgeschlossen", result=result, error=error,
                                    elapsed_seconds=round(time.monotonic()-self.job["started"], 1))
                    self.thread = None
        self.thread = threading.Thread(target=execute, name="PE-writer")
        self.thread.start()
        return {"format": FORMAT, "job": jid}

    def detail(self, body):
        exact_keys(body, {"id", "snapshot"})
        def complete(result, work):
            self.assets.clear()
            row = result["detail"]["runtime"]
            bound = result.pop("_resources")
            name = "game/"+row["reveal"]
            pictures = {"reveal": [self.asset(name, expected=bound[name])], "background": []}
            bg = row["background"]
            if bg["status"] == "selected":
                name = "game/"+bg["asset"]["file"]
                pictures["background"] = [self.asset(name, expected=bound[name])]
            elif bg["status"] in ("legacy", "standard") and row["category_id"] in PILOTS:
                pictures["background"] = self.standard(row["category_id"])["assets"]
            pictures["paper"] = self.asset("game/book/paper.png", root=CODE)
            keys = ("snapshot", "definition_sha256", "record_sha256")
            self.details = {body["id"]: {key: result[key] for key in keys}}
            result["pictures"] = pictures
            return result
        return self.start("detail", body, complete=complete)

    def upload(self, kind, suffix, raw):
        self.idle(); self.purge(); self.invalidate()
        require(len(self.uploads) < 2 or any(row["kind"] == kind for row in self.uploads.values()), "Höchstens zwei Importe. Verwerfen oder neu starten.")
        require(kind in ("reveal", "background") and suffix in ("png", "svg") and
                (kind != "background" or suffix == "png"), "Ungültiger Bildimport.")
        key = secrets.token_hex(16)
        name = "upload-"+key+"."+suffix
        with io.safe(self.work, name).open("xb") as stream: stream.write(raw)
        ref = {"file": name, "sha256": io.checksum(raw), "bytes": len(raw), "kind": kind,
               "expires": time.monotonic()+900}
        def complete(result, work):
            # Like the worker, replace the previous binding only after validation.
            for prior, row in list(self.uploads.items()):
                if row["kind"] == kind:
                    io.safe(self.work, row["file"]).unlink(missing_ok=True)
                    self.uploads.pop(prior)
            ref["checked"] = result
            self.uploads[key] = ref
            asset = self.asset(name, root=self.work, expected=ref["sha256"], validated=True)
            return {"upload": key, "asset": asset, "sha256": ref["sha256"], "bytes": ref["bytes"]}
        return self.start("validate_upload", {"file": name, "kind": kind}, work=self.work, complete=complete)

    def plan(self, body):
        self.idle(); self.purge(); self.invalidate()
        if self.stock is not None:
            from . import publication
            require(self.stock.state()["applied"] == len(self.stock.entries()),
                    "Eine Änderung passt nicht zum aktuellen main-Stand. Zuerst verwerfen.")
            require(publication.load(self.stock) is None, "Veröffentlichung läuft. Zuerst abschließen.")
        require(isinstance(body, dict), "Änderungsauftrag erwartet.")
        palette = "colors" in body
        fields = {"record_sha256", "definition_sha256", "colors", "matrix"} if palette else {
            "metadata", "text", "reveal", "background"}
        exact_keys(body, fields | {"snapshot", "id", "profile"})
        if palette:
            require(body["id"] is not None and body["matrix"] is not None, "Rätsel und vollständiges Raster fehlen.")
        identifier = body["id"]
        if identifier is None:
            require(all(body[k] is None for k in ("text", "profile", "reveal", "background")), "Kategorien separat speichern.")
            require(isinstance(body["metadata"], list) and len(body["metadata"]) == 1 and
                    body["metadata"][0].get("op") in ("category_create", "category_rename", "category_delete"), "Eine Kategorienaktion erwartet.")
        else:
            require(isinstance(identifier, str) and identifier in self.details and self.details[identifier]["snapshot"] == body["snapshot"], "Detailbindung fehlt/veraltet.")
        request = dict(body); request.pop("snapshot")
        if palette:
            require(all(body[k] == v for k, v in self.details[identifier].items()),
                    "Palette oder Quelle veraltet. Entwurf sichern und neu laden.")
            request.update(format=editor_change.PALETTE_REQUEST, mapping=None, cells=None)
        uploads = {}
        selected = []
        for kind in ("reveal", "background"):
            part = body.get(kind)
            if part is None: continue
            exact_keys(part, {"upload"} | ({"status"} if kind == "background" else set()))
            key = part["upload"]
            if key is None:
                require(kind == "background" and part["status"] in ("none", "standard", "selected"), "Bilddatei fehlt.")
            else:
                require(key in self.uploads and self.uploads[key]["kind"] == kind, "Import fehlt/abgelaufen oder falscher Bildtyp.")
                row = self.uploads[key]
                uploads[key] = {"file": row["file"], "sha256": row["sha256"]}
                selected.append(key)
        action = "plan"
        payload = {"request": request, "uploads": uploads, "catalog_snapshot": body["snapshot"],
                   "definition_sha256": self.details[identifier]["definition_sha256"] if identifier else None}
        def complete(result, work):
            key = secrets.token_hex(16)
            plan_hash = result["plan_hash"]
            self.plans[key] = {"work": str(work), "kind": result["kind"], "id": identifier,
                               "expires": time.monotonic()+600, "plan_hash": plan_hash,
                               "uploads": selected, "hashes": result.pop("hashes"),
                               # Bound before any write, so recording cannot fail after apply.
                               "request": replayable(request, result["after"]),
                               # An empty metadata delta has no row to summarize and never enters stock.
                               "summary": summary(request, result["after"]) if result["files"] else "",
                               # Bytes are bound now: an expiring upload must not split stock and queue later.
                               "imports": {self.uploads[k]["kind"]: (self.uploads[k]["file"].rsplit(".", 1)[1],
                                           io.read(self.work, self.uploads[k]["file"], 32*1024*1024)) for k in selected}}
            return {"plan": key, "id": identifier, **result, "expires_seconds": 600}
        return self.start(action, payload, complete=complete)

    def raster_offer(self, body):
        """PE-PFLEGE-C: certified raster suggestions from the current or the imported reveal."""
        self.purge()
        exact_keys(body, {"id", "snapshot", "upload"})
        identifier = body["id"]
        require(isinstance(identifier, str) and identifier in self.details and
                self.details[identifier]["snapshot"] == body["snapshot"], "Detailbindung fehlt/veraltet.")
        upload = body["upload"]
        if upload is not None:
            require(upload in self.uploads and self.uploads[upload]["kind"] == "reveal", "Import fehlt/abgelaufen.")
            upload = self.uploads[upload]["file"]
        definition = self.details[identifier]["definition_sha256"]
        def complete(result, work):
            require(result["definition_sha256"] == definition, "Raster hat sich geändert. Neu laden.")
            return result
        return self.start("raster_offer", {"id": identifier, "snapshot": body["snapshot"], "upload": upload},
                          complete=complete)

    def prompt(self, body):
        """PE-PFLEGE-D: a lean ChatGPT/Codex prompt for the shown puzzle; nothing is written."""
        from . import prompts
        self.idle()
        self.purge()
        require(isinstance(body, dict), "KI-Auftrag erwartet.")
        fields = {"id", "snapshot", "target", "wish", "puzzle"}
        exact_keys(body, fields | ({"plan"} if "plan" in body else set()))
        identifier = body["id"]
        require(isinstance(identifier, str) and identifier in self.details and
                self.details[identifier]["snapshot"] == body["snapshot"], "Detailbindung fehlt/veraltet.")
        commit = self.stock.state()["base"] if self.stock is not None else None
        local = self.stock is not None and any(row["id"] == identifier for row in self.stock.entries())
        puzzle = prompts.shown(identifier, body["puzzle"])
        binding = ""
        if body["target"] == "raster" or "plan" in body:
            source = editor_change.detail(self.root, identifier, body["snapshot"], include_record_hash=True)
            require(all(source[k] == v for k, v in self.details[identifier].items()),
                    "Ausgangsdaten geändert. Entwurf sichern und neu laden.")
            if "plan" not in body:
                expected = [(c["id"], c["color"].lower()) for c in source["raster"]["palette"]]
                require(expected == [(c["id"], c["color"].lower()) for c in puzzle["palette"]],
                        "Geänderte Palette zuerst prüfen.")
        if "plan" in body:
            require(isinstance(body["plan"], str), "Plan-ID fehlt.")
            row = self.plans.get(body["plan"])
            require(row and row["id"] == identifier and row["kind"] in ("palette", "palette-raster"),
                    "Palettenplan fehlt oder ist abgelaufen. Erneut prüfen.")
            request = row["request"]
            require(all(source[k] == request[k] for k in ("record_sha256", "definition_sha256")) and
                    puzzle["palette"] == [{"id": i, "color": rgb[1:]} for i, rgb in enumerate(request["colors"], 1)] and
                    puzzle["raster"] == "\n".join(" ".join(map(str, r)) for r in request["matrix"]),
                    "Entwurf oder Quelle weicht vom geprüften Palettenplan ab.")
            binding = f"\n\nLokaler Palettenplan {row['plan_hash']} · Ausgangsdefinition {request['definition_sha256']}"
        return {"format": "picross-pe-prompt-v1", "commit": commit, "local": local,
                "text": prompts.build(body["target"], puzzle, commit, body["wish"],
                                      codex_work_root=self.settings.read()["codex_work_root"]) + binding}

    def apply(self, body):
        self.idle(); self.purge()
        exact_keys(body, {"plan", "id"})
        require(body["plan"] in self.plans, "Plan fehlt/abgelaufen. Erneut prüfen.")
        row = self.plans[body["plan"]]
        require(row["id"] == body["id"], "Ziel-ID stimmt nicht mit dem Plan überein.")
        work = io.external(row["work"])
        def complete(result, ignored):
            # Consume immediately, defer filesystem cleanup to the normal purge.
            row["expires"] = 0
            if result["status"] == "conflict":
                return result
            if result["status"] == "updated":
                self.translations.reset()
            if self.stock is not None and result["status"] == "updated":
                self.record(row)
            for identifier, previous in self.details.items():
                previous["snapshot"] = result["catalog"]["snapshot"]
                if identifier == row["id"] and result.get("definition_sha256"):
                    previous["definition_sha256"] = result["definition_sha256"]
            return result
        return self.start("apply", {"kind": row["kind"], "plan_hash": row["plan_hash"]}, work=work, complete=complete)

    def record(self, row):
        """Keep the applied change as a replayable maintenance entry of the own stock."""
        self.stock.record(row["request"], dict(row["imports"]), row["hashes"], row["summary"])

    def task(self, name, function):
        """A long own operation (update/publish). Content writes still run in the worker."""
        self.idle(); self.purge(); self.invalidate()
        require(self.stock is not None, "Nur mit eigenem PE-Bestand verfügbar.")
        require(not pending(self.root), "Recovery erforderlich.")
        self.translations.reset()
        jid = secrets.token_hex(16)
        self.job = {"id": jid, "operation": name, "state": "running", "stage": name+" gestartet",
                    "started": time.monotonic(), "result": None, "error": None}
        def report(text):
            with self.lock: self.job["stage"] = str(text)[:512]
        def execute():
            result, error = None, None
            try:
                result = function(report)
                # The resume preview is usable even with a mixed checkout.
                # After completion the normal catalog readback is mandatory again.
                if not self.integrated_pending():
                    result = {**(result or {}), "catalog": catalog(self.root)}
            except Exception as exc:
                error = str(exc)[:2048]
            finally:
                with self.lock:
                    self.details = {}
                    self.job.update(state="error" if error else "done", stage="Fehlgeschlagen" if error else "Abgeschlossen",
                                    result=result, error=error, elapsed_seconds=round(time.monotonic()-self.job["started"], 1))
                    self.thread = None
        self.thread = threading.Thread(target=execute, name="PE-stock")
        self.thread.start()
        return {"format": FORMAT, "job": jid}

    def call_worker(self, action, body):
        jid = secrets.token_hex(16)
        jobdir = self.work/("job-"+jid)
        work = jobdir/"work"; work.mkdir(parents=True)
        (jobdir/"job.json").write_bytes(encoded({"root": str(self.root), "work": str(work), "action": action, "body": body}))
        try:
            self.start_worker()
            self.worker.stdin.write(str(jobdir/"job.json")+"\n"); self.worker.stdin.flush()
            while not (jobdir/"result.json").exists():
                require(self.worker.poll() is None, "Fachprozess fehlgeschlagen. Neu starten; ggf. Recovery prüfen.")
                time.sleep(.05)
            value = io.json_bytes(io.read(jobdir, "result.json", 48*1024*1024), 48*1024*1024)
        finally:
            for child in jobdir.rglob("*"): io.safe(jobdir, child.relative_to(jobdir).as_posix())
            shutil.rmtree(jobdir, ignore_errors=True)
        if value["error"]:
            from .stock import Conflict
            raise (Conflict if value["error"].startswith("Konflikt") else ValueError)(value["error"])
        return value["result"]

    def replay_entry(self, name):
        return self.call_worker("replay", {"folder": str(self.stock.queue/name), "entry": self.stock.entry(name)})

    def update_stock(self):
        from . import publication
        op = publication.load(self.stock)
        require(not op or "integrated" not in op, "Lokaler Abschluss bestätigt. Zuerst „Lokalen Abschluss fortsetzen“.")
        def run(report):
            # PR results first: a PR merged by now is contained in the main fetched afterwards.
            states = self.translations.publication_states()
            main = publication.update(self.stock, self.replay_entry, report)
            # Confirmed refresh: persist remaining translation intent and proofs per locale.
            return {"main": main, "translations": self.translations.settle_all(states)}
        return self.task("Bestand aktualisieren", run)

    def publish(self, body):
        exact_keys(body, {"auth"})
        require(body["auth"] in ("gh", "env"), "Unbekannte Anmeldung.")
        self.settings.update(auth=body["auth"])
        from . import publication
        return self.task("Veröffentlichen", lambda report: publication.publish(self.stock, self.replay_entry, report, body["auth"]))

    def integrated(self, body, confirm):
        """PE-LOKALABSCHLUSS-A: read-only proof, or the completion bound to its preview (#1300)."""
        exact_keys(body, {"auth", "selection"} if confirm else {"auth"})
        require(body["auth"] in ("gh", "env"), "Unbekannte Anmeldung.")
        from . import integrated, publication
        def run(report):
            with publication.publisher_auth(body["auth"]):
                if confirm:
                    return integrated.complete(self.stock, self.secret, body["selection"], report)
                return {"preview": integrated.check(self.stock, self.secret, report)}
        return self.task("Veröffentlichung lokal abschließen" if confirm else "Übernahme auf main prüfen", run)

    def drop_selection(self, name):
        from . import publication
        require(self.stock is not None, "Nur mit eigenem PE-Bestand verfügbar.")
        require(publication.load(self.stock) is None, "Veröffentlichung läuft. Zuerst abschließen.")
        rows, state = self.stock.entries(), self.stock.state()
        names = self.stock.dependents(name)
        affected = []
        bindings = []
        for row in rows:
            if row["name"] in names:
                entry = self.stock.entry(row["name"])
                affected.append(dict(id=row["id"], summary=row["summary"], imports=bool(entry.get("imports"))))
                bindings.append(digest(entry))
        require([row["name"] for row in rows if row["name"] in names] == names,
                "Pflegeliste geändert. Auswahl erneut prüfen.")
        binding = encoded([state, rows, names, bindings])
        token = hmac.digest(self.secret.encode(), binding, "sha256").hex()
        return rows, state, names, dict(format=FORMAT, selection=token, affected=affected)

    def preview_drop(self, body):
        self.idle()
        exact_keys(body, {"name"})
        return self.drop_selection(body["name"])[3]

    def drop(self, body):
        from . import publication
        exact_keys(body, {"name", "selection"})
        def run(report):
            rows, state, names, preview = self.drop_selection(body["name"])
            require(body["selection"] == preview["selection"], "Pflegeliste geändert. Auswahl erneut prüfen.")
            if any(row["name"] in names for row in rows[:state["applied"]]):
                # The changes are in the stock: return to its base first, then replay the rest.
                report("Bestand zurücksetzen …")
                self.stock.reset(state["base"])
            for name in names: self.stock.drop(name)
            return {"main": publication.update(self.stock, self.replay_entry, report), "dropped": len(names)}
        return self.task("Änderung verwerfen", run)

    def stop(self):
        with self.lock: self.stopping = True

    def close(self):
        self.stop()
        active = self.thread
        if active: active.join()
        if self.worker is not None:
            if self.worker.poll() is None:
                self.worker.stdin.write("stop\n"); self.worker.stdin.flush()
                self.worker.stdin.close(); self.worker.wait()
            self.worker = None
        if self.worker_log: self.worker_log.close(); self.worker_log = None
        if self.http:
            self.http.shutdown(); self.http.server_close()
        if self.server_thread: self.server_thread.join()
        self.directory.cleanup()
        self.instance.close()


class HTTP(ThreadingHTTPServer):
    daemon_threads = False
    request_queue_size = 8

    def server_bind(self):
        if os.name == "nt":
            # Windows SO_REUSEADDR permits a second listener on our live port.
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, *args):
        self.slots = threading.BoundedSemaphore(8)
        super().__init__(*args)

    def process_request(self, request, address):
        if not self.slots.acquire(False):
            request.close(); return
        try: super().process_request(request, address)
        except Exception:
            self.slots.release(); raise

    def process_request_thread(self, *args):
        try: super().process_request_thread(*args)
        finally: self.slots.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass  # Never log session headers/fragment.
    def setup(self):
        super().setup(); self.connection.settimeout(15)

    def reply(self, status, value, mime="application/json; charset=utf-8"):
        raw = encoded(value) if isinstance(value, dict) else value
        self.send_response(status)
        for key, content in {"Content-Type": mime, "Content-Length": str(len(raw)), "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Connection": "close",
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"}.items():
            self.send_header(key, content)
        self.end_headers(); self.wfile.write(raw)

    def handle_route(self):
        status = 400
        try:
            s = self.server.service
            for key in ("Host", "Origin", "Sec-Fetch-Site", "X-PE-Session", "Content-Length", "Content-Type"):
                require(len(self.headers.get_all(key, [])) <= 1, "Doppelter HTTP-Header.")
            status = 403
            require(self.headers.get("Host") == s.origin.removeprefix("http://"), "Fremder Host.")
            require(self.headers.get("Origin") in (None, s.origin), "Fremder Ursprung.")
            require(self.headers.get("Sec-Fetch-Site") in (None, "none", "same-origin"), "Fremder Browserzugriff.")
            status = 400
            require(re.fullmatch(r"/[a-zA-Z0-9/._-]*", self.path) and ".." not in self.path, "Ungültige Route.")
            require(not self.headers.get_all("Transfer-Encoding"), "Transfer-Encoding ist nicht erlaubt.")
            if self.command == "GET": require(self.headers.get("Content-Length", "0") == "0", "GET hat keinen Body.")
            static = {
                "/": ("index.html", "text/html; charset=utf-8"),
                "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                "/notes.js": ("notes.js", "text/javascript; charset=utf-8"),
                "/translations.js": ("translations.js", "text/javascript; charset=utf-8"),
                "/style.css": ("style.css", "text/css; charset=utf-8"),
            }
            if self.command == "GET" and self.path in static:
                name, mime = static[self.path]; return self.reply(200, (UI/name).read_bytes(), mime)
            status = 403
            require(hmac.compare_digest(self.headers.get("X-PE-Session", "").encode(), s.secret.encode()), "Sitzung fehlt. Im Starter Browser öffnen.")
            status = 404
            require(self.path.startswith(API), "Unbekannte Route.")
            route = self.path[len(API):]
            if self.command == "GET":
                if route == "status": return self.reply(200, s.status())
                if route == "settings":
                    value = s.settings.read()
                    return self.reply(200, {key: value[key] for key in ("theme", "codex_work_root")})
                if route == "catalog": return self.reply(200, catalog(s.root))
                if re.fullmatch(r"standard/[a-z][a-z0-9-]{0,63}", route):
                    with s.lock:
                        s.idle(); return self.reply(200, s.standard(route.split("/")[1]))
                if re.fullmatch(r"image/[0-9a-f]{32}", route):
                    raw, mime = s.picture(route.split("/")[1]); return self.reply(200, raw, mime)
                raise ValueError("Unbekannte Leseroute.")
            status = 403
            require(self.command == "POST" and self.headers.get("Origin") == s.origin, "POST verlangt den eigenen Ursprung.")
            status = 400
            length = self.headers.get("Content-Length", "")
            require(re.fullmatch(r"[0-9]{1,9}", length), "Exakte Content-Length erforderlich.")
            upload = re.fullmatch(r"upload/(reveal|background)/(png|svg)", route)
            size = int(length)
            status = 413
            require(0 < size <= (32*1024*1024 if upload else 256*1024), "Anfrage überschreitet Bytegrenze.")
            status = 400
            expected = ("image/png" if upload[2] == "png" else "image/svg+xml") if upload else "application/json"
            require(self.headers.get("Content-Type") == expected, "Unpassender Content-Type.")
            raw = self.rfile.read(size)
            require(len(raw) == size, "Unvollständige Anfrage.")
            body = None if upload else io.json_bytes(raw, 256*1024)
            status = 409
            with s.lock:
                # Read-only prompts, settings and unrelated requests never advance the queue.
                if s.stock and route in ("stock/update", "stock/publish", "stock/drop", "plan", "apply",
                                         "notes/preview", "notes/apply"):
                    from . import info_queue
                    s.idle()
                    info_queue.reconcile(s.stock)
                if route == "stock/update": return self.reply(202, s.update_stock())
                if route == "stock/publish": return self.reply(202, s.publish(body))
                if route == "stock/drop/preview": return self.reply(200, s.preview_drop(body))
                if route == "stock/integrated/check": return self.reply(202, s.integrated(body, False))
                if route == "stock/integrated/complete": return self.reply(202, s.integrated(body, True))
                if route == "stock/drop": return self.reply(202, s.drop(body))
                if route == "prompt": return self.reply(200, s.prompt(body))
                if route == "stop":
                    exact_keys(body, {"confirmed"}); require(body["confirmed"] is True, "Bestätigung fehlt.")
                    s.stop(); return self.reply(200, {"format": FORMAT, "stopping": True})
                if route == "settings":
                    require(isinstance(body, dict) and body and set(body) <= {"theme", "codex_work_root"},
                            "Ungültige Programmeinstellungen.")
                    value = s.settings.update(**body)
                    return self.reply(200, {key: value[key] for key in ("theme", "codex_work_root")})
                s.idle()
                if route.startswith("notes/"):
                    return self.reply(202, s.notes(route.removeprefix("notes/"), body))
                if route.startswith("translations/"):
                    result = s.translations.request(route.removeprefix("translations/"), body)
                    return self.reply(200, {"format": FORMAT, **result})
                if upload: result = s.upload(upload[1], upload[2], raw)
                elif route == "detail": result = s.detail(body)
                elif route == "plan": result = s.plan(body)
                elif route == "raster/offer": result = s.raster_offer(body)
                elif route == "apply": result = s.apply(body)
                elif route == "recover":
                    exact_keys(body, {"confirmed"}); require(body["confirmed"] is True, "Bestätigung fehlt.")
                    s.invalidate()
                    def recovered(value, work):
                        s.translations.reset()
                        if s.stock:
                            from . import info_queue
                            info_queue.reconcile(s.stock)
                        return value
                    result = s.start("recover", {}, complete=recovered)
                elif route == "discard":
                    exact_keys(body, {"confirmed"}); require(body["confirmed"] is True, "Bestätigung fehlt.")
                    s.invalidate()
                    for row in s.uploads.values(): io.safe(s.work, row["file"]).unlink(missing_ok=True)
                    s.uploads.clear(); s.assets.clear()
                    return self.reply(200, {"format": FORMAT, "discarded": True})
                else:
                    status = 404; raise ValueError("Unbekannte Schreibroutine.")
            return self.reply(202, result)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError): pass
        except Exception as exc:
            try: self.reply(status, {"format": "picross-pe-error-v1", "error": str(exc)[:2048]})
            except OSError: pass

    do_GET = handle_route
    do_POST = handle_route
    do_PUT = handle_route
    do_DELETE = handle_route
    do_OPTIONS = handle_route
