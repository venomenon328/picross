"""Session-local translation jobs over PE-owned, partial language drafts."""
from dataclasses import dataclass
import json
import re
import secrets

from tools import i18n_edit as edit, i18n_model as model, i18n_sources as sources, i18n_preview as preview
from tools.puzzle_production import catalog_io as io, categories
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import Aborted, exact_keys
from . import translation_batch as batch
from .stock import write_atomic

ENGLISH = "content/i18n/en.json"
PUBLIC = {code: f"content/i18n/{code}.json" for code in (*preview.INSTALLED, "fr-FR")}


def public_paths(root):
    return {**PUBLIC, **{code: f"content/i18n/{code}.json" for code in preview.extra_languages(root)}}


DRAFT = "picross-pe-catalog-titles-v1"
LIMIT = model.LIMIT + 1024
CONFLICT = "Bestand oder Entwurf geändert. Zum Vergleich neu öffnen und erneut auswählen."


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


@dataclass(frozen=True)
class Language(edit.Stock):
    private: bool
    published: bytes | None
    private_digest: str | None


def inventory(root, stock, revision):
    rows, retired = stock.inventory()
    check_titles(root, stock.locale, rows)
    saved = {t["key"]: t for t in model.decode(stock.target, **stock.policy)} if retired else {}
    public = {}
    if stock.published is not None:
        public = {t["key"]: t for t in model.decode(stock.published, locale=stock.locale, forms=["one", "other"])}
    return dict(**stock.policy, revision=revision, rows=rows, public=public, private=stock.private,
                retired=[saved[key] for key in retired])


def public_changes(root, locale, changes):
    rows = {}
    for key, change in changes.items():
        public = {k: v for k, v in change.items() if k not in ("accept", "confirm", "review")}
        rows[key] = dict(**public, protected=change["confirm"] is not None)
    check_titles(root, locale, rows)
    return rows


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
        rows = public_changes(root, self.job.locale, changes)
        return dict(job=self.job.id, preview=self.preview, changes=rows)

    def apply(self, stock, choices):
        decisions = batch.decisions(self.changes, choices)
        return self.job.apply(stock, self.raw, decisions, origin=self.origin, edits=self.edits)


class Translations:
    """One instance per PE service. Calls run under its idle/stop lock."""

    def __init__(self, root, settings, stock):
        self.root, self.settings, self.stock = root, settings, stock
        self.reset()

    def reset(self):
        self.epoch = secrets.token_hex(16)
        self.selections = {}
        self.batches = {}
        self.transfers = {}

    def remember(self, selection):
        require(len(self.selections) + batch.active(self.batches) < batch.MAX_JOBS,
                "16 Aufträge aktiv. Andere Bearbeitung beenden.")
        self.selections[selection.job.id] = selection

    def revision(self, stock):
        base = self.stock.state()["base"] if self.stock else None
        return model._hash([self.epoch, base, stock.policy, stock.private_digest,
                            io.checksum(stock.published) if stock.published is not None else None,
                            io.checksum(stock.german), io.checksum(stock.target)])

    def open(self, directory, locale, create=None):
        return self.with_target(directory, locale, None, create)

    def with_target(self, directory, locale, german, create=None):
        def language(target, forms):
            source = german if german is not None else model.encode(
                sources.extract(self.root, read=read_source), locale="de")
            return Language(source, target, locale, forms, raw is not None, published,
                            io.checksum(raw) if raw is not None else None)

        name = filename(locale)
        raw = io.read(directory, name, LIMIT, missing=True)
        # Existing local drafts always win, including partial work from older versions.
        path = public_paths(self.root).get(locale)
        published = io.read(self.root, path, model.LIMIT, missing=True) if path else None
        if published is not None:
            model.decode(published, locale=locale, forms=["one", "other"])
            if raw is None:
                forms = ["one", "other"]
                if create is not None:
                    model._policy(locale, create["forms"])
                    require(set(create["forms"]) == set(forms), "Diese Sprache benötigt one und other.")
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

    @staticmethod
    def envelope(stock):
        require(len(stock.target) <= model.LIMIT, "Zieldatei zu groß.")
        raw = model._bytes(dict(format=DRAFT, forms=stock.forms, target=json.loads(stock.target))) + b"\n"
        require(len(raw) <= LIMIT, "Teilentwurf zu groß.")
        return raw

    def save(self, directory, stock, previous=None, *, materialize=False):
        raw = self.envelope(stock)
        if previous is not None:
            fresh = self.open(directory, stock.locale)
            require(self.revision(fresh) == previous, CONFLICT)
            if (fresh.private or not materialize) and json.loads(fresh.target) == json.loads(stock.target):
                return inventory(self.root, fresh, previous)
        else:
            require(io.read(directory, filename(stock.locale), LIMIT, missing=True) is None, CONFLICT)
        write_atomic(directory, filename(stock.locale), raw)
        saved = self.open(directory, stock.locale)
        require(saved.private_digest == io.checksum(raw), "Speicherstand unklar. Sprache neu öffnen.")
        self.expire(saved.locale, self.revision(saved))
        return inventory(self.root, saved, self.revision(saved))

    def expire(self, locale, revision):
        for token, session in list(self.batches.items()):
            if session["locale"] == locale and session["revision"] != revision:
                self.drop(token)
        for token, selection in list(self.selections.items()):
            if selection.job.locale == locale and selection.revision != revision:
                del self.selections[token]

    def drop(self, token):
        self.batches.pop(token, None)
        for key, part in list(self.transfers.items()):
            if part["batch"] == token:
                del self.transfers[key]

    def request(self, action, body):
        # Serialize even across different developer checkouts using the same state.
        with self.settings.locked():
            directory = io.safe(self.settings.directory, "catalog-translations")
            require(not self.root.is_relative_to(directory), "Entwurfsordner und Checkout trennen.")
            if action in ("begin", "chunk", "complete", "forget"):
                return self.transfer(directory, action, body)
            return self.dispatch(directory, action, body)

    def dispatch(self, directory, action, body):
        if action in ("intake", "receive"):
            from .intake import intake
            return intake(self, directory, body, action == "receive")
        if action in ("release", "candidate"):
            from .language_release import prepare
            return prepare(self, directory, body, action == "candidate")
        if action in ("overview", "implementation", "implement"):
            from .language_management import manage
            return manage(self, directory, action, body)
        if action == "list":
            exact_keys(body, set())
            locales = []
            if directory.exists():
                for path in directory.glob("draft-*.json"):
                    locale = path.name[6:-5]
                    require(filename(locale) == path.name, "Unbekannte Entwurfsdatei.")
                    locales.append(locale)
            for locale, source in public_paths(self.root).items():
                if locale not in locales and io.read(self.root, source, model.LIMIT, missing=True) is not None:
                    locales.append(locale)
            return dict(locales=sorted(locales))
        if action == "create":
            exact_keys(body, {"locale", "forms"})
            return self.save(directory, self.open(directory, body["locale"], body))
        if action == "open":
            exact_keys(body, {"locale"})
            stock = self.open(directory, body["locale"])
            self.expire(stock.locale, self.revision(stock))
            return inventory(self.root, stock, self.revision(stock))
        if action == "cancel":
            exact_keys(body, {"id"})
            require(type(body["id"]) is str, "Kennung fehlt.")
            self.drop(body["id"])
            self.selections.pop(body["id"], None)
            return dict(cancelled=True)
        if action in ("plan", "wave", "split", "stage", "correct", "finish"):
            return self.collect(directory, action, body)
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
            changes = selection.job.preview(stock, raw)
            require(selection.raw is None, "Antwort bereits geprüft.")
            return selection.show(self.root, raw, None, changes)
        require(selection.preview and selection.preview == body["preview"], "Vorschau fehlt oder veraltet.")
        if action == "revise":
            edits = body["edits"]
            require(isinstance(edits, dict), "Korrekturen fehlen.")
            changes = selection.job.preview(stock, selection.raw, origin=selection.origin, edits=edits)
            return selection.show(self.root, selection.raw, edits, changes)
        target = selection.apply(stock, body["choices"])
        accepted = any(choice is not None for choice in body["choices"].values())
        result = self.save(directory, edit.Stock(stock.german, target, **stock.policy), selection.revision,
                           materialize=accepted and stock.published is not None)
        self.selections.pop(selection.job.id, None)
        return result

    def select(self, directory, action, body):
        fields = {"key", "text"} if action == "direct" else {"filters", "glossary", "index"}
        exact_keys(body, {"locale", "revision"} | fields)
        stock = self.open(directory, body["locale"])
        revision = self.revision(stock)
        require(revision == body["revision"], CONFLICT)
        self.expire(stock.locale, revision)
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
                    {"key", "area", "missing", "stale", "unchecked", "include_reviewed", "size"},
                    "Ungültige Filter.")
            jobs = stock.groups(**options)
            require(type(index) is int and 0 <= index < len(jobs), "Keine passende Gruppe.")
            job = jobs[index]
            selection = Selection(revision, job, "ai")
            result = dict(job=job.id, prompt=job.prompt(body["glossary"]).decode())
        self.remember(selection)
        return result

    def check_plan_handle(self, token):
        require(type(token) is str and re.fullmatch("[0-9a-f]{32}", token) is not None
                and token not in self.batches and token not in self.selections
                and all(part["batch"] != token for part in self.transfers.values()),
                "Ungültige oder bereits verwendete Auftragskennung.")

    def transfer(self, directory, action, body):
        """Long selections and decisions use a single-use, length and SHA-bound upload."""
        if action == "begin":
            exact_keys(body, {"action", "batch", "bytes", "sha256"})
            target, owner = body["action"], body["batch"]
            if target == "plan" and owner is not None:
                self.check_plan_handle(owner)
            elif target in ("correct", "finish"):
                require(type(owner) is str and owner in self.batches, "Ungültiges Ziel.")
            else:
                require(target in ("plan", "direct", "revise") and owner is None, "Ungültiges Ziel.")
            require(type(body["bytes"]) is int and 0 < body["bytes"] <= batch.POOL and
                    type(body["sha256"]) is str and len(body["sha256"]) == 64, "Bindung fehlt.")
            token = secrets.token_hex(16)
            entry = dict(**body, parts=[], received=0)
            batch.check_budget(self.batches, {**self.transfers, token: entry})
            self.transfers[token] = entry
            return dict(upload=token)
        exact_keys(body, {"upload", "index", "text"} if action == "chunk" else {"upload"})
        token = body["upload"]
        require(type(token) is str and token in self.transfers, "Übertragung abgelaufen.")
        item = self.transfers[token]
        if action == "chunk":
            text = body["text"]
            require(type(body["index"]) is int and body["index"] == len(item["parts"])
                    and type(text) is str and text, "Teil fehlt oder doppelt.")
            received = item["received"] + len(text.encode())
            require(received <= item["bytes"], "Zu viele Daten.")
            updated = dict(item, parts=item["parts"] + [text], received=received)
            batch.check_budget(self.batches, {**self.transfers, token: updated})
            self.transfers[token] = updated
            return dict(received=received)
        del self.transfers[token]
        if action == "forget":
            return dict(cancelled=True)
        raw = "".join(item["parts"]).encode()
        require(len(raw) == item["bytes"] and io.checksum(raw) == item["sha256"],
                "Übertragung unvollständig oder verändert.")
        data = io.json_bytes(raw, batch.POOL)
        require(type(data) is dict and data.get("batch") == item["batch"], "Falsche Auswahl.")
        return self.dispatch(directory, item["action"], data)

    def collect(self, directory, action, body):
        fields = {"plan": {"locale", "revision", "keys", "size", "include_reviewed", "glossary"},
                  "wave": {"batch"}, "split": {"batch", "job"},
                  "stage": {"batch", "job", "raw"}, "correct": {"batch", "job", "preview", "edits"},
                  "finish": {"batch", "answers"}}
        if action == "plan" and "batch" in body:
            fields["plan"].add("batch")
        exact_keys(body, fields[action])
        if action == "plan":
            token = body["batch"] if "batch" in body else secrets.token_hex(16)
            self.check_plan_handle(token)
            session = dict(locale=body["locale"], revision=body["revision"], glossary=body["glossary"])
        else:
            token = body["batch"]
            require(type(token) is str and token in self.batches, "Auswahl abgelaufen. Neu öffnen.")
            # Work on candidate metadata. A rejected request never damages siblings.
            session = self.batches[token].copy()
            session["groups"] = {k: g.copy() for k, g in session["groups"].items()}
        stock = self.open(directory, session["locale"])
        if self.revision(stock) != session["revision"]:
            self.expire(stock.locale, self.revision(stock))
            raise ValueError(CONFLICT)
        rows, _ = stock.inventory()
        if action == "plan":
            self.expire(stock.locale, session["revision"])
            groups = batch.pack(stock, rows, body["keys"], body["size"],
                                body["include_reviewed"], session["glossary"])
            session.update(groups=groups, confirmed=model._hash(dict.fromkeys(body["keys"])))
        if action == "finish":
            target = batch.finish(session, stock, rows, body["answers"])
            result = self.save(directory, edit.Stock(stock.german, target, **stock.policy), session["revision"])
            self.drop(token)
            return result
        candidate = {**self.batches, token: session}
        if action in ("stage", "correct"):
            identifier = body["job"]
            require(type(identifier) is str, "Auftrag fehlt.")
            changes = batch.stage(session, stock, rows, identifier, body)
            result = dict(job=identifier, preview=session["groups"][identifier]["preview"],
                          changes=public_changes(self.root, stock.locale, changes))
        else:
            if action == "split":
                require(type(body["job"]) is str, "Auftrag fehlt.")
                batch.split(session, body["job"], stock, rows)
            slots = batch.MAX_JOBS - len(self.selections) - batch.active(candidate)
            result = batch.wave(session, stock, rows, slots)
        batch.check_budget(candidate, self.transfers)
        self.batches[token] = session
        return dict(batch=token, **result)
