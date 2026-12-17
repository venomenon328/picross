"""Session-local translation jobs over PE-owned, partial language drafts."""
from dataclasses import dataclass
import json
import secrets

from tools import i18n_edit as edit, i18n_model as model, i18n_sources as sources
from tools.puzzle_production import catalog_io as io, categories
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import Aborted, exact_keys
from .stock import write_atomic

ENGLISH = "content/i18n/en.json"
DRAFT = "picross-pe-catalog-titles-v1"
LIMIT = model.LIMIT + 1024
CONFLICT = "Bestand oder Entwurf geändert. Eingaben sichern, Sprache neu öffnen und neu auswählen."


def read_source(root, path):
    limit = categories.MAX_BYTES if path == categories.PATH else 1024 * 1024
    try:
        raw = io.read(root, path, limit, missing=True)
    except (OSError, Aborted) as error:
        raise ValueError(f"Übersetzungsquelle nicht lesbar oder größer als {limit} Bytes: {path}") from error
    require(raw is not None, f"Übersetzungsquelle fehlt: {path}")
    try:
        return raw.decode("utf-8").replace("\r\n", "\n")
    except UnicodeError as error:
        raise ValueError(f"{path}: ungültiges UTF-8") from error


def filename(locale):
    # Check before path construction, including the German exclusion.
    model._policy(locale, ["other"])
    return f"draft-{locale}.json"


def check_titles(root, locale, rows):
    titles = [row for row in rows.values() if row["de"]["kind"] == "title"]
    if not titles:
        return
    german = sources.title_stock(root, "de")
    drawings = sources.title_stock(root, locale)
    for row in titles:
        for field, value in (("status", "target"), ("resulting_status", "after")):
            if field in row:
                text = row[value]["text"] if row[value] else None
                row[field] = sources.title_status(row[field], row["de"], text, german, drawings)


def inventory(root, stock, revision):
    rows, retired = stock.inventory()
    check_titles(root, stock.locale, rows)
    saved = {t["key"]: t for t in model.decode(stock.target, **stock.policy)} if retired else {}
    return dict(**stock.policy, revision=revision, rows=rows,
                retired=[saved[key] for key in retired])


@dataclass
class Selection:
    revision: str
    job: edit.Job
    origin: str
    raw: bytes | None = None
    edits: dict | None = None
    preview: str | None = None
    changes: dict | None = None

    def show(self, root, raw, edits, changes):
        self.raw, self.edits, self.changes = raw, edits, changes
        self.preview = secrets.token_hex(16)
        rows = {}
        for key, change in changes.items():
            public = {k: v for k, v in change.items() if k not in ("accept", "confirm", "review")}
            rows[key] = dict(**public, protected=change["confirm"] is not None)
        check_titles(root, self.job.locale, rows)
        return dict(job=self.job.id, preview=self.preview, changes=rows)

    def apply(self, stock, choices):
        require(isinstance(choices, dict) and choices.keys() == self.changes.keys(),
                "Jede Zeile annehmen oder verwerfen.")
        decisions = {}
        for key, choice in choices.items():
            if choice is None:
                continue
            exact_keys(choice, {"confirm", "review"})
            row = self.changes[key]
            protected = row["confirm"] is not None
            require(choice["confirm"] is protected,
                    f"{key}: Ersetzen oder Neubinden gesondert bestätigen.")
            require(type(choice["review"]) is bool, "Prüfentscheidung fehlt.")
            decisions[key] = dict(accept=row["accept"], confirm=row["confirm"],
                                  review=row["review"] if choice["review"] else None)
        return self.job.apply(stock, self.raw, decisions, origin=self.origin, edits=self.edits)


class Translations:
    """One instance per PE service. Calls run under its idle/stop lock."""

    def __init__(self, root, settings, stock):
        self.root, self.settings, self.stock = root, settings, stock
        self.reset()

    def reset(self):
        self.epoch = secrets.token_hex(16)
        self.selections = {}

    def remember(self, selection):
        if len(self.selections) >= 16:
            self.selections.pop(next(iter(self.selections)))
        self.selections[selection.job.id] = selection

    def revision(self, stock):
        base = self.stock.state()["base"] if self.stock else None
        return model._hash([self.epoch, base, stock.policy,
                            io.checksum(stock.german), io.checksum(stock.target)])

    def open(self, directory, locale, create=None):
        return self.with_target(directory, locale, None, create)

    def with_target(self, directory, locale, german, create=None):
        def language(target, forms):
            source = german if german is not None else model.encode(
                sources.extract(self.root, read=read_source), locale="de")
            return edit.Stock(source, target, locale, forms)

        name = filename(locale)
        raw = io.read(directory, name, LIMIT, missing=True)
        # Existing local drafts always win, including partial work from older versions.
        if raw is None and locale == "en":
            published = io.read(self.root, ENGLISH, model.LIMIT, missing=True)
            if published is not None:
                forms = ["one", "other"]
                if create is not None:
                    model._policy(locale, create["forms"])
                    require(set(create["forms"]) == set(forms), "Englisch benötigt one und other.")
                    # Creation persists a compact private copy. Return the revision
                    # of those exact bytes so the first edit works without reopening.
                    policy = dict(locale=locale, forms=forms)
                    published = model.encode(model.decode(published, **policy), **policy)
                return language(published, forms)
        if create is not None:
            require(raw is None, "Sprache bereits vorhanden. Bitte öffnen.")
            forms = create["forms"]
            target = model.encode([], locale=locale, forms=forms)
        else:
            require(raw is not None, "Entwurf fehlt. Sprache neu auswählen.")
            doc = io.json_bytes(raw, LIMIT)
            exact_keys(doc, {"format", "forms", "target"})
            require(doc["format"] == DRAFT, "Kein PE-Teilentwurf.")
            forms = doc["forms"]
            target = model._bytes(doc["target"]) + b"\n"
        return language(target, forms)

    def save(self, directory, stock, previous=None):
        result = inventory(self.root, stock, self.revision(stock))
        raw = model._bytes(dict(format=DRAFT, forms=stock.forms, target=json.loads(stock.target))) + b"\n"
        require(len(raw) <= LIMIT, "Teilentwurf zu groß.")
        if previous is not None:
            fresh = self.open(directory, stock.locale)
            require(self.revision(fresh) == previous, CONFLICT)
            if fresh.target == stock.target:
                return result
        write_atomic(directory, filename(stock.locale), raw)
        return result

    def request(self, action, body):
        # Serialize even across different developer checkouts using the same state.
        with self.settings.locked():
            directory = io.safe(self.settings.directory, "catalog-translations")
            require(not self.root.is_relative_to(directory), "Entwurfsordner und Checkout trennen.")
            if action == "list":
                exact_keys(body, set())
                locales = []
                if directory.exists():
                    for path in directory.glob("draft-*.json"):
                        locale = path.name[6:-5]
                        require(filename(locale) == path.name, "Unbekannte Entwurfsdatei.")
                        locales.append(locale)
                if "en" not in locales and io.read(self.root, ENGLISH, model.LIMIT, missing=True) is not None:
                    locales.append("en")
                return dict(locales=sorted(locales))
            if action == "create":
                exact_keys(body, {"locale", "forms"})
                return self.save(directory, self.open(directory, body["locale"], body))
            if action == "open":
                exact_keys(body, {"locale"})
                stock = self.open(directory, body["locale"])
                return inventory(self.root, stock, self.revision(stock))
            if action in ("direct", "group"):
                return self.select(directory, action, body)
            require(action in ("reply", "revise", "apply"), "Unbekannte Übersetzungsaktion.")
            field = {"reply": "raw", "revise": "edits", "apply": "choices"}[action]
            exact_keys(body, {"job", field} if action == "reply" else {"job", "preview", field})
            selection = self.selections.get(body["job"]) if isinstance(body["job"], str) else None
            require(selection is not None, "Auftrag abgelaufen. Bitte neu auswählen.")
            stock = self.open(directory, selection.job.locale)
            require(self.revision(stock) == selection.revision, CONFLICT)
            if action == "reply":
                require(selection.origin == "ai" and isinstance(body["raw"], str), "Antworttext erwartet.")
                raw = body["raw"].encode()
                return selection.show(self.root, raw, None, selection.job.preview(stock, raw))
            require(selection.preview and selection.preview == body["preview"], "Vorschau fehlt oder veraltet.")
            if action == "revise":
                edits = body["edits"]
                require(isinstance(edits, dict), "Korrekturen fehlen.")
                changes = selection.job.preview(stock, selection.raw, origin=selection.origin, edits=edits)
                return selection.show(self.root, selection.raw, edits, changes)
            target = selection.apply(stock, body["choices"])
            result = self.save(directory, edit.Stock(stock.german, target, **stock.policy), selection.revision)
            del self.selections[selection.job.id]
            return result

    def select(self, directory, action, body):
        fields = {"key", "text"} if action == "direct" else {"filters", "glossary", "index"}
        exact_keys(body, {"locale", "revision"} | fields)
        stock = self.open(directory, body["locale"])
        revision = self.revision(stock)
        require(revision == body["revision"], CONFLICT)
        if action == "direct":
            require(isinstance(body["key"], str), "Schlüssel fehlt.")
            jobs = stock.groups(key=body["key"], include_reviewed=True)
            require(len(jobs) == 1, "Eintrag fehlt.")
            job = jobs[0]
            raw, changes = job.direct(stock, body["text"])
            selection = Selection(revision, job, "manual")
            result = selection.show(self.root, raw, None, changes)
        else:
            options, index = body["filters"], body["index"]
            require(isinstance(options, dict) and options.keys() <=
                    {"area", "missing", "stale", "unchecked", "include_reviewed", "size"},
                    "Ungültige Filter.")
            jobs = stock.groups(**options)
            require(type(index) is int and 0 <= index < len(jobs), "Keine passende Gruppe.")
            job = jobs[index]
            selection = Selection(revision, job, "ai")
            result = dict(job=job.id, prompt=job.prompt(body["glossary"]).decode())
        self.remember(selection)
        return result
