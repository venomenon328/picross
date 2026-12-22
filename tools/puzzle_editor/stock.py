"""PE-PFLEGE-B: the PE's own data stock and its maintenance queue (#1115).

The PE owns one shallow Git store and one detached worktree under its state
directory. Every applied editor change is also recorded as a semantic entry
(request, imported bytes, own path hashes). Updating to a newer main and
publishing replay these entries on the fresh main instead of merging bytes.
"""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import uuid

from tools.production_workspace import processes
from tools.puzzle_production import catalog_io as io, categories, content_registry as registry
from tools.puzzle_production.authoring_package import require

REMOTE = "https://github.com/venomenon328/picross.git"
STOCK = "picross-pe-stock-v1"
QUEUE = "picross-pe-maintenance-v1"
ENTRY = "picross-pe-maintenance-entry-v1"
INDEXES = (categories.PATH, registry.RUNTIME)
# Editor-owned transient files never count as data changes.
TRANSIENT = ("content/.registration-pending.json", "content/.editor-change-journal.tmp")
SHA = re.compile(r"[0-9a-f]{40}")
MAX_ENTRIES = 200


class Conflict(ValueError):
    """A queued change no longer fits the bound main."""


def dump(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def write_atomic(directory, name, raw):
    directory.mkdir(parents=True, exist_ok=True)
    temporary = io.safe(directory, "." + name + "-" + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, io.safe(directory, name))
    finally:
        temporary.unlink(missing_ok=True)


def file_hash(root, name):
    raw = io.read(root, name, 64*1024*1024, missing=True)
    return None if raw is None else io.checksum(raw)


class Stock:
    def __init__(self, state, *, remote=REMOTE):
        self.base = io.external(Path(state)/"bestand")
        self.db = self.base/"objects.git"
        self.data = self.base/"daten"
        self.queue = self.base/"pflege"
        self.remote = remote

    # --- Git -----------------------------------------------------------------
    def git(self, *args, cwd=None, timeout=180, env=None, data=None):
        clean = {k: v for k, v in os.environ.items() if not k.upper().startswith(("GIT_", "GH_", "GITHUB_TOKEN"))}
        config = [("core.hooksPath", os.devnull), ("credential.helper", ""), ("core.autocrlf", "false"),
                  ("core.safecrlf", "false"), ("gc.auto", "0"), ("advice.detachedHead", "false")]
        clean.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", GIT_CONFIG_COUNT=str(len(config)))
        for index, (key, value) in enumerate(config):
            clean["GIT_CONFIG_KEY_%d" % index], clean["GIT_CONFIG_VALUE_%d" % index] = key, value
        clean.update(env or {})
        target = str(cwd or self.db)
        try:
            # Readers such as status must never refresh the live index: an
            # interrupted reader could leave a lock outside the PE journal.
            result = processes.run(["git", "--no-optional-locks", "-C", target, *args], timeout=timeout, env=clean, input=data,
                                   capture_output=True)
        except FileNotFoundError:
            raise ValueError("Git ist nicht installiert oder nicht im Suchpfad.") from None
        except subprocess.TimeoutExpired:
            raise ValueError("Git-Vorgang hat zu lange gedauert. Verbindung prüfen und erneut versuchen.") from None
        if result.returncode:
            detail = (result.stderr or b"").decode("utf-8", "replace").strip().splitlines()
            raise ValueError("Git " + args[0] + " fehlgeschlagen" + (": " + detail[-1][:300] if detail else "."))
        return result.stdout

    def text(self, *args, **kwargs):
        return self.git(*args, **kwargs).decode("utf-8").strip()

    def exists(self):
        return (self.base/"stock.json").exists()

    def state(self):
        value = io.json_bytes(io.read(self.base, "stock.json", 4096), 4096)
        require(value.get("format") == STOCK and SHA.fullmatch(value.get("base", "")) and
                type(value.get("applied")) is int and value["applied"] >= 0, "Ungültiger PE-Bestandszustand.")
        return value

    def save_state(self, base, applied):
        write_atomic(self.base, "stock.json", dump({"format": STOCK, "base": base, "applied": applied}))

    def remote_main(self):
        line = self.text("ls-remote", "--refs", "--", self.remote, "refs/heads/main", timeout=60).split("\t")
        require(len(line) == 2 and SHA.fullmatch(line[0]) and line[1] == "refs/heads/main", "Main konnte nicht gelesen werden.")
        return line[0]

    def fetch(self, sha):
        if not self.has_commit(sha):
            self.git("fetch", "--no-tags", "--depth=1", "--no-write-fetch-head", "--", self.remote, sha, timeout=3600)
        require(self.has_commit(sha), "Main-Stand fehlt nach dem Abruf.")
        return sha

    def has_commit(self, sha):
        try:
            return self.text("cat-file", "-t", sha) == "commit"
        except ValueError:
            return False

    def setup(self, report=lambda text: None):
        """Create the store once. A half-created store is removed and rebuilt (own data only)."""
        if self.exists():
            return self.state()
        marker = self.base/".setup"
        if self.base.exists() and any(self.base.iterdir()):
            require(marker.exists(), "Fremder Inhalt im PE-Bestandsordner. Ordner prüfen: " + str(self.base))
            report("Unvollständige Einrichtung wird neu begonnen.")
            for path in (self.data, self.db, self.queue):
                if path.exists(): shutil.rmtree(path)
        self.base.mkdir(parents=True, exist_ok=True)
        marker.write_bytes(b"setup")
        processes.run(["git", "init", "-q", "--bare", str(self.db)], timeout=60, check=True, capture_output=True)
        self.git("config", "core.autocrlf", "false")
        report("Aktuellen Stand von main laden (einmalig, einige Minuten) …")
        main = self.fetch(self.remote_main())
        report("Arbeitsstand anlegen …")
        self.git("worktree", "add", "--detach", str(self.data), main, timeout=1800)
        self.save_state(main, 0)
        write_atomic(self.queue, "index.json", dump({"format": QUEUE, "entries": []}))
        marker.unlink()
        return self.state()

    # --- Queue ---------------------------------------------------------------
    def entries(self):
        raw = io.read(self.queue, "index.json", 1024*1024, missing=True)
        if raw is None:
            return []
        value = io.json_bytes(raw, 1024*1024)
        require(value.get("format") == QUEUE and isinstance(value.get("entries"), list), "Ungültige Pflegeliste.")
        return value["entries"]

    def entry(self, name):
        require(re.fullmatch(r"[0-9a-f]{32}", name), "Ungültiger Pflegeeintrag.")
        value = io.json_bytes(io.read(self.queue/name, "entry.json", 1024*1024), 1024*1024)
        from . import info_queue
        if value.get("format") == info_queue.FORMAT:
            info_queue.verify(self.queue/name, value)
            return value
        require(value.get("format") == ENTRY, "Ungültiger Pflegeeintrag.")
        return value

    def save_entries(self, rows):
        write_atomic(self.queue, "index.json", dump({"format": QUEUE, "entries": rows}))

    def record(self, request, imports, changes, summary):
        """Persist one applied change. imports: kind -> (suffix, raw bytes)."""
        rows = self.entries()
        require(len(rows) < MAX_ENTRIES, "Zu viele unveröffentlichte Änderungen. Zuerst veröffentlichen.")
        name = uuid.uuid4().hex
        folder = self.queue/name
        folder.mkdir(parents=True)
        files = {}
        for kind, (suffix, raw) in imports.items():
            require(kind in ("reveal", "background") and suffix in ("png", "svg"), "Ungültiger Import.")
            file = kind + "." + suffix
            write_atomic(folder, file, raw)
            files[kind] = {"file": file, "sha256": io.checksum(raw)}
        own = {path: pair for path, pair in changes.items() if path not in INDEXES}
        write_atomic(folder, "entry.json", dump({"format": ENTRY, "request": request, "imports": files,
                                                 "changes": own, "summary": summary}))
        rows.append({"name": name, "id": request["id"], "summary": summary})
        self.save_entries(rows)
        state = self.state()
        self.save_state(state["base"], state["applied"] + 1)
        return name

    def drop(self, name):
        rows = self.entries()
        index = next((i for i, row in enumerate(rows) if row["name"] == name), None)
        require(index is not None, "Pflegeeintrag nicht gefunden.")
        rows.pop(index)
        self.save_entries(rows)
        folder = self.queue/name
        for child in folder.iterdir(): io.safe(folder, child.name)
        shutil.rmtree(folder)
        return index

    def dependents(self, name):
        """The entry and every later entry that builds on one of its files."""
        rows = self.entries()
        index = next((i for i, row in enumerate(rows) if row["name"] == name), None)
        require(index is not None, "Pflegeeintrag nicht gefunden.")
        first = self.entry(name)
        names, touched = [name], set(first["changes"])
        categories_changed = set()
        def category_dependency(entry):
            request = entry.get("request")
            if request and request["id"] is None:
                categories_changed.update(op.get("id") for op in request["metadata"])
        category_dependency(first)
        for row in rows[index+1:]:
            later = self.entry(row["name"])
            paths = set(later["changes"])
            depends = "info" in later and later["info"]["internal"]["context"]["category_id"] in categories_changed
            if paths & touched or depends:
                names.append(row["name"])
                touched |= paths
                category_dependency(later)
        return names

    def clear(self):
        for row in self.entries():
            shutil.rmtree(self.queue/row["name"], ignore_errors=True)
        self.save_entries([])

    # --- Worktree ------------------------------------------------------------
    def changed_paths(self):
        raw = self.git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames", cwd=self.data)
        paths = set()
        for item in raw.split(b"\0"):
            if item:
                paths.add(item[3:].decode("utf-8"))
        return paths - set(TRANSIENT)

    def expected(self, rows=None):
        """Final hash per own path after the applied entries, plus touched indexes."""
        result = {}
        for row in (self.entries() if rows is None else rows):
            entry = self.entry(row["name"])
            if "seal" in row or "seal" in entry:
                from . import info_queue
                require(row == info_queue.row(row["name"], entry), info_queue.ERROR)
            for path, pair in entry["changes"].items():
                result[path] = pair["new"]
        return result

    def check_own(self):
        """The worktree may differ from its base only by the applied queue entries."""
        state = self.state()
        applied = self.entries()[:state["applied"]]
        expected = self.expected(applied)
        foreign = sorted(p for p in self.changed_paths() if p not in expected and p not in INDEXES)
        require(not foreign, "Fremde Änderungen im PE-Bestand: " + ", ".join(foreign[:5]))
        for path, digest in expected.items():
            require(file_hash(self.data, path) == digest, "Datei im PE-Bestand weicht ab: " + path)
        return state

    def reset(self, main):
        """Discard the verified own changes and move the worktree to main."""
        self.check_own()
        self.fetch(main)
        state = self.state()
        added = [p for p, h in self.expected(self.entries()[:state["applied"]]).items() if h is not None]
        self.git("checkout", "-f", "--detach", main, cwd=self.data, timeout=1800)
        tracked = set(self.text("ls-tree", "-r", "--name-only", main).splitlines())
        for path in added:
            if path not in tracked:
                io.safe(self.data, path).unlink(missing_ok=True)
        require(not self.changed_paths(), "PE-Bestand nach dem Zurücksetzen nicht sauber.")
        self.save_state(main, 0)


def replay_check(root, entry):
    """Return 'apply' or 'done'; raise Conflict when main changed an own path."""
    current = {path: file_hash(root, path) for path in entry["changes"]}
    if entry["changes"] and all(current[p] == pair["new"] for p, pair in entry["changes"].items()):
        return "done"
    for path, pair in entry["changes"].items():
        if current[path] != pair["old"]:
            raise Conflict("Konflikt: " + path + " wurde auf main seit dieser Änderung verändert.")
    return "apply"


def replay(root, folder, work, entry):
    """Plan and apply one queued entry exactly; raise Conflict on any deviation."""
    from tools.puzzle_production import editor_change as change, editor_image_input
    from . import info_queue
    if entry.get("format") == info_queue.FORMAT or "seal" in entry:
        return info_queue.replay(root, folder, entry)
    if replay_check(root, entry) == "done":
        return {"status": "done"}
    uploads = {}
    request = json.loads(json.dumps(entry["request"]))
    for kind, item in entry["imports"].items():
        raw = io.read(folder, item["file"], 32*1024*1024)
        require(io.checksum(raw) == item["sha256"], "Gespeicherter Import beschädigt.")
        suffix = Path(item["file"]).suffix
        checked = (editor_image_input.validate_background(raw) if kind == "background"
                   else editor_image_input.validate_reveal(raw, suffix))
        uploads[kind] = {"raw": raw, "suffix": suffix[1:], "checked": checked}
        request[kind]["upload"] = kind
    plan = change.plan(root, request, uploads=uploads, work=work)
    import base64
    produced = {path: {"old": None if pair["old"] is None else io.checksum(base64.b64decode(pair["old"])),
                       "new": None if pair["new"] is None else io.checksum(base64.b64decode(pair["new"]))}
                for path, pair in plan["changes"].items() if path not in INDEXES}
    if produced != entry["changes"]:
        raise Conflict("Konflikt: Die Änderung ergibt auf dem neuen main-Stand andere Dateien.")
    change.apply(root, plan)
    return {"status": "applied"}
