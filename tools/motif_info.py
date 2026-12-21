"""Offline German motif desk. Exchange and editorial rules in docs/tools/MOTIF_INFO.md."""
import argparse
from collections import Counter
from copy import deepcopy
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import sqlite3
import sys

if __package__:
    from . import i18n_model
    from .puzzle_production import categories, catalog_io, catalog_publication, current_content, puzzle_catalog, puzzle_record
    from .puzzle_production.contract import Aborted
else:
    import i18n_model
    from puzzle_production import categories, catalog_io, catalog_publication, current_content, puzzle_catalog, puzzle_record
    from puzzle_production.contract import Aborted

ROOT = Path(__file__).resolve().parents[1]
ERRORS = (ValueError, KeyError, TypeError, OSError, Aborted, RecursionError)
BRIEF = ("ChatGPT/Codex: Inspect each supplied reveal. Write original, accessible German copy "
         "with context and a distinctive detail. Follow docs/tools/MOTIF_INFO.md. Aim for 50–90 "
         "words in one or two paragraphs. Explain exceptions. Research every real claim, including "
         "in mixed stories. Give actual titles, locators and supported claims. Label legends. "
         "Use fiction only for pure invention. Return the filled response alone, omit uncertain IDs.")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, names):
    check(type(obj) is dict and obj.keys() == set(names.split()), "Expected exactly " + names)


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


class Duplicate(dict):
    """Retain a malformed row for diagnosis without rejecting its siblings."""


def pairs(items):
    result = dict(items)
    return result if len(result) == len(items) else Duplicate(items)


def read(path):
    return json.loads(Path(path).read_bytes().decode("utf-8"), object_pairs_hook=pairs)


def string(value):
    check(isinstance(value, str) and value.strip() and
          not re.search(r"[\x00-\x08\x0b-\x1f\ud800-\udfff]", value), "Expected nonblank Unicode")
    return value


def measures(text):
    words = len(text.split())
    paragraphs = len(re.split(r"\n[ \t]*\n+", text.strip()))
    return dict(words=words, paragraphs=paragraphs, explain=not (50 <= words <= 90 and paragraphs <= 2))


def validate(context, draft):
    fields(draft, "text kind sources exception")
    text = string(draft["text"])
    check(draft["kind"] in ("fact", "mixed", "fiction"), "Invalid kind")
    sources = draft["sources"]
    check(isinstance(sources, list) and (sources or draft["kind"] == "fiction"), "Sources required")
    for source in sources:
        fields(source, "title locator claim")
        for value in source.values():
            string(value)
    if draft["exception"] is not None or measures(text)["explain"]:
        check(draft["exception"] is not None, "Explain length or paragraph exception")
        string(draft["exception"])
    row = i18n_model.puzzle(context["id"], context["name"], text)[1]
    return row, i18n_model.version(row)


def check_projection_paths(record):
    """runtime_row strips the game/ prefix from each of these paths."""
    def check_file(ref, field):
        path = ref.get("file") if isinstance(ref, dict) else None
        check(isinstance(path, str) and path.strip(), f"Invalid {field}.file")

    check_file(record["definition"], "definition")
    reveal = record["reveal"]
    check_file(reveal["asset"], "reveal.asset")
    for index, profile in enumerate(reveal["catalog"]["profiles"]):
        check_file(profile["asset"], f"reveal.catalog.profiles[{index}].asset")
    background = record["background"]["asset"]
    if background is not None:
        check_file(background, "background.asset")


@catalog_io.bounded
def inventory(root, *, integrated=None, hidden=None):
    catalog_publication.require_idle(root)
    ids = puzzle_record.inventory(root)
    def source(path, limit):
        return catalog_io.json_bytes(catalog_io.read(root, path, limit), limit)

    cats = categories.validate(source(categories.PATH, categories.MAX_BYTES))
    runtime = source(current_content.RUNTIME, current_content.RUNTIME_LIMIT)
    registered = {row["id"] for row in runtime["entries"]}
    puzzle_catalog.validate_runtime(runtime, cats, registered)
    stock, approvals = {}, {}
    errors = {key: "Record absent from registry" for key in ids - registered}
    for entry in runtime["entries"]:
        key = entry["id"]
        try:
            check(key in ids, "Missing puzzle record")
            raw = catalog_io.read(root, puzzle_record.path(key), puzzle_record.LIMIT)
            record = puzzle_record.decode(raw, key)
            check_projection_paths(record)
            check(puzzle_record.runtime_row(record) == entry, "Record differs from registry")
            reveal = record["reveal"]
            current_content.reference(reveal["asset"], limit=32 * 1024**2)
            rev = reveal["image_revision"]
            check(type(rev) is int and rev > 0, "Invalid reveal revision")
            stock[key] = puzzle_record.context(record, cats)
            if hidden is not None and not record["visible"]:
                hidden.add(key)
            if integrated is not None and "info" in record:
                approvals[key] = record["info"]
        except ERRORS as error:
            errors[key] = str(error)
    catalog_publication.require_idle(root)
    if integrated is not None:
        integrated.update(approvals)
    return stock, errors


@contextmanager
def session(path):
    """One local writer. Commit a complete command or roll it back on interruption."""
    path = Path(path).resolve()
    check(not path.is_relative_to(ROOT) and not any((p / ".git").exists() for p in path.parents),
          "Keep the desk outside checkouts")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            check(not db.execute("SELECT 1 FROM sqlite_master").fetchone(), "Foreign database")
            db.execute("CREATE TABLE history (id TEXT, event TEXT)")
            db.execute("CREATE TABLE tasks (token TEXT PRIMARY KEY, payload TEXT)")
            db.execute("PRAGMA user_version=1")
        check(version in (0, 1), "Unsupported desk version")
        yield db


def package(context, draft):
    row, version = validate(context, draft)
    digest = sha256(encode([context, draft]).encode()).hexdigest()
    binding = dict(id=context["id"], revision=digest, version=version)
    evidence = {k: v for k, v in draft.items() if k != "text"}
    return dict(**binding, row=row), dict(**binding, context=context, **evidence)


def verify(data, contexts):
    """Rebuild both sections from the exact texts and current, trusted contexts."""
    def unique(value):
        check(not isinstance(value, Duplicate), "Duplicate transfer field")
        if isinstance(value, (list, dict)):
            for child in value.values() if isinstance(value, dict) else value:
                unique(child)

    unique(data)
    fields(data, "format player internal")
    check(data["format"] == "motif-transfer/v1", "Invalid transfer")
    player, internal = data["player"], data["internal"]
    check(isinstance(player, list) and isinstance(internal, list) and len(player) == len(internal),
          "Unpaired sections")
    seen = set()
    for public, private in zip(player, internal):
        fields(public, "id revision version row")
        fields(private, "id revision version context kind sources exception")
        key = string(public["id"])
        check(key in contexts and key not in seen, "Unknown or duplicate ID " + key)
        seen.add(key)
        draft = dict(text=public["row"]["text"], kind=private["kind"],
                     sources=private["sources"], exception=private["exception"])
        expected = package(contexts[key], draft)
        check(encode(expected) == encode([public, private]), "Changed transfer for " + key)
    return data


class Desk:
    def __init__(self, db, root=ROOT, *, selected=None, overview=False):
        self.db = db
        self.root = root
        self.integrated = {}
        self.hidden = set()
        if selected is None:
            options = {"hidden": self.hidden} if overview else {}
            self.stock, self.errors = inventory(root, integrated=self.integrated, **options)
        else:
            record, context = selected
            self.stock, self.errors = {context["id"]: context}, {}
            if "info" in record:
                self.integrated[record["id"]] = record["info"]
        self.history = {}
        query = "SELECT id,event FROM history"
        if overview:
            rows = db.execute(query + " WHERE rowid IN (SELECT MAX(rowid) FROM history GROUP BY id)")
        elif selected is not None:
            rows = db.execute(query + " WHERE id=? ORDER BY rowid", (context["id"],))
        else:
            rows = db.execute(query + " ORDER BY rowid")
        for key, raw in rows:
            self.history.setdefault(key, []).append(json.loads(raw))

    def context(self, key):
        check(key in self.stock, f"{key}: " + self.errors.get(key, "Not registered"))
        context = self.stock[key]
        current_content.bound(self.root, context["image"], limit=32 * 1024**2)
        return deepcopy(context)

    def latest(self, key):
        return deepcopy(self.history[key][-1]) if key in self.history else None

    def status(self, key):
        last = self.latest(key)
        if key in self.errors or key not in self.stock:
            return "error"
        if last and last["draft"] and last["context"] != self.stock[key]:
            return "conflict"
        saved = self.integrated.get(key)
        if saved and (not last or not last["draft"]):
            return "integrated" if saved["internal"]["context"] == self.stock[key] else "conflict"
        return last["status"] if last else "missing"

    def report(self, keys=(), state=None):
        keys = keys or sorted(self.stock.keys() | self.errors.keys() | self.history.keys())
        return [dict(id=k, status=self.status(k), context=self.stock.get(k),
                     reason=self.errors.get(k) if k in self.stock else self.errors.get(k, "Not registered"))
                for k in keys if state is None or self.status(k) == state]

    def append(self, key, event):
        self.db.execute("INSERT INTO history VALUES (?,?)", (key, encode(event)))
        self.history.setdefault(key, []).append(json.loads(encode(event)))

    def request(self, keys):
        check(1 <= len(keys) <= 20 and len(set(keys)) == len(keys), "Select 1–20 distinct IDs")
        token = secrets.token_hex(16)
        items, rows = [], []
        for key in keys:
            context = self.context(key)
            items.append(dict(context=context, generation=len(self.history.get(key, [])),
                              current=self.latest(key)))
            rows.append(dict(id=key, draft=dict(text="", kind="fact", sources=[
                dict(title="", locator="", claim="")], exception=None)))
        self.db.execute("INSERT INTO tasks VALUES (?,?)", (token, encode(items)))
        return dict(format="motif-request/v1", brief=BRIEF, items=items,
                    response=dict(format="motif-response/v1", token=token, rows=rows))

    def receive(self, data, *, correction=False):
        fields(data, "format token rows")
        check(data["format"] == "motif-response/v1" and isinstance(data["rows"], list), "Bad response")
        token = string(data["token"])
        task = self.db.execute("SELECT payload FROM tasks WHERE token=?", (token,)).fetchone()
        check(task, "Unknown request")
        expected = {i["context"]["id"]: i for i in json.loads(task[0])}
        counts = Counter()
        issues, accepted = [], []
        for index, row in enumerate(data["rows"]):
            if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                issues.append(f"row {index}: invalid ID")
                continue
            key = row["id"]
            counts[key] += 1
            if key not in expected:
                issues.append(f"row {index}: foreign ID {ascii(key)}")
        for key in expected.keys() - counts.keys():
            issues.append(key + ": missing")
        for row in data["rows"]:
            if not isinstance(row, dict) or not isinstance(row.get("id"), str) or row["id"] not in expected:
                continue
            key = row["id"]
            item = expected[key]
            try:
                check(counts[key] == 1, "duplicate")
                fields(row, "id draft")
                context = self.context(key)
                check(context == item["context"], "stale motif")
                draft = row["draft"]
                validate(context, draft)
                event = dict(status="proposed", context=context, draft=draft, token=token)
                if self.latest(key) == event:
                    accepted.append(key)
                    continue
                check(len(self.history.get(key, [])) == item["generation"], "stale response")
                check(self.status(key) in ("missing", "edited", "conflict") or
                      (correction and self.status(key) in ("integrated", "reviewed")), "protected version")
                self.append(key, event)
                accepted.append(key)
            except ERRORS as error:
                issues.append(f"{key}: {error}")
        return dict(proposed=accepted, issues=issues)

    def edit(self, key, draft):
        context = self.context(key)
        validate(context, draft)
        self.append(key, dict(context=context, draft=draft, status="edited"))

    def discard(self, key):
        last = self.latest(key)
        check(last and last["status"] in ("edited", "proposed"), "No draft to discard")
        # Pop the working copy only. Keep the abandoned event for provenance.
        prior = last.get("prior", len(self.history[key]) - 2)
        if prior < 0:
            restored = dict(status="missing", context=last["context"], draft=None)
        else:
            restored = dict(self.history[key][prior])
            restored.setdefault("prior", prior - 1)
        self.append(key, restored)

    def review(self, key, revision):
        context = self.context(key)
        check(self.status(key) in ("proposed", "edited"), "No current draft")
        draft = self.latest(key)["draft"]
        check(package(context, draft)[0]["revision"] == revision, "Review the displayed revision")
        self.append(key, dict(context=context, draft=draft, status="reviewed", revision=revision))

    def show(self, key):
        result = self.report([key])[0]
        result["integrated"] = self.integrated.get(key)
        result["history"] = deepcopy(self.history.get(key, []))
        last = self.latest(key)
        if last and last["draft"]:
            result["measures"] = measures(last["draft"]["text"])
            result["revision"] = package(last["context"], last["draft"])[0]["revision"]
        return result

    def export(self):
        self.integrated = {}
        self.stock, self.errors = inventory(self.root, integrated=self.integrated)
        data = dict(format="motif-transfer/v1", player=[], internal=[])
        omitted = {}
        for row in self.report():
            key = row["id"]
            if row["status"] != "reviewed":
                omitted[key] = row["reason"] or row["status"]
                continue
            try:
                last = self.latest(key)
                public, private = package(self.context(key), last["draft"])
                check(last["revision"] == public["revision"], "Review differs")
                data["player"].append(public)
                data["internal"].append(private)
            except ERRORS as error:
                omitted[key] = str(error)
        return deepcopy(verify(data, self.stock)), omitted


def run(desk, args):
    command = args.command
    if command == "list":
        return desk.report(args.ids, args.status)
    if command == "request":
        return desk.request(args.ids)
    if command == "import":
        return desk.receive(read(args.file))
    if command == "export":
        data, omitted = desk.export()
        print(encode(dict(reviewed=len(data["player"]), omitted=omitted, integrated=False)), file=sys.stderr)
        return data
    if command == "verify":
        data = read(args.file)
        verify(data, desk.stock)
        for row in data["player"]:
            desk.context(row["id"])
        return dict(valid=len(data["player"]), integrated=False)
    if command == "edit":
        desk.edit(args.id, read(args.file))
    elif command == "discard":
        desk.discard(args.id)
    elif command == "review":
        desk.review(args.id, args.revision)
    return desk.show(args.id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list")
    listing.add_argument("ids", nargs="*")
    listing.add_argument("--status", choices="missing proposed edited reviewed integrated conflict error".split())
    commands.add_parser("request").add_argument("ids", nargs="+")
    for name in ("import", "verify"):
        commands.add_parser(name).add_argument("file")
    for name in ("show", "edit", "discard", "review"):
        command = commands.add_parser(name)
        command.add_argument("id")
        if name == "edit":
            command.add_argument("file")
        if name == "review":
            command.add_argument("revision")
    commands.add_parser("export")
    args = parser.parse_args()
    try:
        with session(args.database) as db:
            result = run(Desk(db), args)
        sys.stdout.buffer.write((json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode())
        return int(args.command == "import" and bool(result["issues"]))
    except ERRORS + (sqlite3.Error,) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
