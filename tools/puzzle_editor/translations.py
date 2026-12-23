"""Session-local translation jobs over PE-owned, partial language drafts."""
from copy import deepcopy
from dataclasses import dataclass, replace
import re
import secrets

from tools import i18n_edit as edit, i18n_model as model, i18n_sources as sources, i18n_preview as preview
from tools.puzzle_production import catalog_io as io, categories
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import Aborted, exact_keys
from . import translation_batch as batch, translation_draft as drafts, translation_receipts as receipts
from .translation_reconciliation import LocalEdit, reconcile, resolve
from .stock import write_atomic

ENGLISH = "content/i18n/en.json"
PUBLIC = {code: f"content/i18n/{code}.json" for code in (*preview.INSTALLED, "fr-FR")}


def public_paths(root):
    return {**PUBLIC, **{code: f"content/i18n/{code}.json" for code in preview.extra_languages(root)}}


DRAFT = drafts.V2
LIMIT = drafts.LIMIT
CONFLICT = "Bestand oder Entwurf geändert. Zum Vergleich neu öffnen und erneut auswählen."
UNCLEAR = "Speicherstand unklar. Sprache neu öffnen."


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


def backup_name(locale):
    """Original v1 bytes kept until the converted v2 draft has been read back."""
    model._policy(locale, ["other"])
    return f"v1-backup-{locale}.json"


def receipt_name(locale):
    """Private proof of rows published in draft PRs; separate from saved intent."""
    model._policy(locale, ["other"])
    return f"published-{locale}.json"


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


@dataclass(frozen=True, eq=False)
class Language(edit.Stock):
    """Effective target: the public snapshot reconciled with saved private intent."""
    private: bool
    published: bytes | None
    private_digest: str | None
    draft: drafts.Draft | None = None
    results: dict | None = None
    receipts: tuple = ()

    @property
    def public_rows(self):
        return model.decode(self.published, locale=self.locale, forms=["one", "other"]) if self.published else []

    @property
    def legacy(self):
        return self.draft is not None and self.draft.legacy

    def remaining(self):
        return drafts.remaining(self.results)

    def settle_receipts(self, states=None):
        return receipts.settle(self.receipts, {row["key"]: row for row in self.public_rows}, states)

    def open_receipts(self):
        return self.settle_receipts()[0]

    def settled(self):
        """True when the stored files already equal the reconciled remaining state."""
        if self.open_receipts() != self.receipts:
            return False
        if not self.private:
            return True
        return (not self.legacy and
                io.checksum(drafts.encode(self.locale, self.forms, self.remaining())) == self.private_digest)


def language(german, published, draft, locale, private_digest=None, proofs=()):
    """Build the effective view from validated German source bytes, public bytes and a draft."""
    public = model.decode(published, locale=locale, forms=["one", "other"]) if published is not None else []
    if draft is not None and proofs:
        # A proven integrated row is the baseline of any newer local edit.
        draft = replace(draft, edits=receipts.rebase(draft.edits, {row["key"]: row for row in public}, proofs))
    results, rows = drafts.effective(model.decode(german, locale="de"), public, draft, locale=locale)
    forms = draft.forms if draft is not None else ("one", "other")
    target = model.encode(rows, locale=locale, forms=forms)
    return Language(german, target, locale, forms, private_digest is not None, published,
                    private_digest, draft, results, proofs)


def blocked(stock, result):
    """Why a key with saved intent cannot be selected for a language PR, or None."""
    state = result.source_status
    if result.status != "local":
        return result.status
    if state is None:
        return "retired"
    for flag in ("missing_source", "stale", "unchecked"):
        if state[flag]:
            return flag
    if not result.eligible:
        return "unchecked"
    return "published" if receipts.pending(stock.receipts, result.effective) else None


def reconciliation(stock):
    """Per-key decision data for every key with saved intent, including retired keys."""
    entries = {}
    for key, result in stock.results.items():
        if result.status == "public":
            continue
        original = result.original
        entries[key] = dict(status=result.status, local=original.local,
                            baseline="unknown" if original.baseline is drafts.UNKNOWN else original.baseline,
                            public=result.public, eligible=result.eligible,
                            review=original.review_intent, exact=original.exact_intent,
                            source=result.source is not None, blocked=blocked(stock, result),
                            pr=receipts.pending(stock.receipts, original.local))
    return entries


def inventory(root, stock, revision):
    rows, retired = stock.inventory()
    check_titles(root, stock.locale, rows)
    saved = {t["key"]: t for t in model.decode(stock.target, **stock.policy)} if retired else {}
    public = {t["key"]: t for t in stock.public_rows}
    changes = reconciliation(stock)
    counts = {name: sum(entry["status"] == name for entry in changes.values())
              for name in ("local", "conflict", "unresolved")}
    return dict(**stock.policy, revision=revision, rows=rows, public=public, private=stock.private,
                retired=[saved[key] for key in retired], reconcile=changes, counts=counts,
                legacy=stock.legacy, settle=not stock.settled())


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
        """Read-only effective view. Opening never writes, not even for a v1 draft."""
        name = filename(locale)
        raw = io.read(directory, name, LIMIT, missing=True)
        path = public_paths(self.root).get(locale)
        published = io.read(self.root, path, model.LIMIT, missing=True) if path else None
        if create is not None:
            require(raw is None, "Sprache bereits vorhanden. Bitte öffnen.")
            model._policy(locale, create["forms"])
            if published is not None:
                require(set(create["forms"]) == {"one", "other"}, "Diese Sprache benötigt one und other.")
            draft = drafts.Draft(drafts.V2, tuple(create["forms"]), {})
        elif raw is None:
            require(published is not None, "Entwurf fehlt. Sprache neu auswählen.")
            draft = None
        else:
            draft = drafts.decode(raw, locale)
        source = german if german is not None else model.encode(
            sources.extract(self.root, read=read_source), locale="de")
        proofs = receipts.decode(io.read(directory, receipt_name(locale), receipts.LIMIT, missing=True), locale)
        return language(source, published, draft, locale, io.checksum(raw) if raw is not None else None, proofs)

    def compose(self, stock, target, *, review=frozenset(), decisions=None, settle=False):
        """Bytes of the next private draft, or None when nothing durable changes.

        The first saved change of a key records the public row (or proven absence)
        of this bound snapshot as its baseline. Later saves keep that baseline.
        Unresolved and conflicting intent stays unresolved unless decided here.
        """
        before = {row["key"]: row for row in model.decode(stock.target, **stock.policy)}
        after = {row["key"]: row for row in model.decode(target, **stock.policy)}
        require(before.keys() <= after.keys(), "Keine implizite Löschung von Übersetzungen.")
        public = {row["key"]: row for row in stock.public_rows}
        edits = stock.remaining()
        for key, row in sorted(after.items()):
            if before.get(key) == row:
                continue
            prior = edits.get(key)
            baseline = prior.baseline if prior else deepcopy(public.get(key))
            edits[key] = LocalEdit(stock.locale, deepcopy(row), baseline,
                                   (prior.review_intent if prior else False) or key in review,
                                   prior.exact_intent if prior else False)
        for key, choice in (decisions or {}).items():
            result = stock.results.get(key)
            require(result is not None and result.status in ("conflict", "unresolved"),
                    "Für diesen Schlüssel ist keine Entscheidung offen.")
            decided = resolve(result, choice)
            if decided is None:
                edits.pop(key, None)
            else:
                edits[key] = decided
        sources_de = model.decode(stock.german, locale="de")
        results = reconcile(sources_de, stock.public_rows, edits, locale=stock.locale, forms=list(stock.forms))
        raw = drafts.encode(stock.locale, stock.forms, drafts.remaining(results))
        if stock.private and not stock.legacy and io.checksum(raw) == stock.private_digest:
            return None
        if stock.legacy and not settle and not decisions and after == before:
            return None  # A no-op never converts an older draft.
        if not stock.private and not drafts.remaining(results):
            return None  # Nothing of our own to keep; public stays the effective source.
        return raw

    def write(self, directory, stock, raw):
        """Atomic replacement with byte readback. v1 bytes stay backed up until then."""
        name, backup = filename(stock.locale), backup_name(stock.locale)
        current = io.read(directory, name, LIMIT, missing=True)
        require((io.checksum(current) if current is not None else None) == stock.private_digest, CONFLICT)
        if stock.legacy:
            existing = io.read(directory, backup, drafts.V1_LIMIT, missing=True)
            require(existing is None or existing == current,
                    "Andere v1-Sicherung vorgefunden. Dateien vergleichen, bevor weiter gespeichert wird.")
            if existing is None:
                write_atomic(directory, backup, current)
            require(io.read(directory, backup, drafts.V1_LIMIT) == current, "v1-Sicherung nicht bestätigt.")
        write_atomic(directory, name, raw)
        require(io.read(directory, name, LIMIT, missing=True) == raw, UNCLEAR)
        io.safe(directory, backup).unlink(missing_ok=True)

    def write_receipts(self, directory, stock, updated):
        """Atomic proof update with byte readback, only over the state this view was built from."""
        name = receipt_name(stock.locale)
        require(receipts.decode(io.read(directory, name, receipts.LIMIT, missing=True), stock.locale)
                == stock.receipts, CONFLICT)
        if updated == stock.receipts:
            return
        raw = receipts.encode(updated, stock.locale)
        write_atomic(directory, name, raw)
        require(io.read(directory, name, receipts.LIMIT, missing=True) == raw, UNCLEAR)

    def save(self, directory, stock, target, previous, *, review=frozenset(), decisions=None, settle=False):
        """The only writer for all edit paths. Rechecks the bound revision first."""
        fresh = self.open(directory, stock.locale)
        require(self.revision(fresh) == previous, CONFLICT)
        raw = self.compose(fresh, target, review=review, decisions=decisions, settle=settle)
        if raw is None and not settle:
            return inventory(self.root, fresh, previous)
        # Draft first: an interruption leaves the proof, so the next run repeats the same result.
        if raw is not None:
            self.write(directory, fresh, raw)
        self.write_receipts(directory, fresh, fresh.open_receipts())
        saved = self.open(directory, stock.locale)
        require(raw is None or saved.private_digest == io.checksum(raw), UNCLEAR)
        self.expire(saved.locale, self.revision(saved))
        return inventory(self.root, saved, self.revision(saved))

    def create(self, directory, body):
        exact_keys(body, {"locale", "forms"})
        stock = self.open(directory, body["locale"], body)
        raw = drafts.encode(stock.locale, stock.forms, {})
        require(io.read(directory, filename(stock.locale), LIMIT, missing=True) is None, CONFLICT)
        write_atomic(directory, filename(stock.locale), raw)
        require(io.read(directory, filename(stock.locale), LIMIT) == raw, UNCLEAR)
        saved = self.open(directory, stock.locale)
        self.expire(saved.locale, self.revision(saved))
        return inventory(self.root, saved, self.revision(saved))

    def locales(self, directory, *patterns):
        found = set()
        for prefix in patterns:
            for path in directory.glob(prefix + "*.json"):
                found.add(path.name[len(prefix):-5])
        return sorted(found)

    def publication_states(self):
        """Read-only PR results for all proofs, taken before main is fetched.

        Without a sign-in or connection nothing is claimed: those proofs stay.
        """
        from . import publication
        proofs = {}
        with self.settings.locked():
            directory = io.safe(self.settings.directory, "catalog-translations")
            if self.stock is None or not directory.exists():
                return {}
            for locale in self.locales(directory, "published-"):
                try:
                    raw = io.read(directory, receipt_name(locale), receipts.LIMIT, missing=True)
                    proofs.update({r.pr: r for r in receipts.decode(raw, locale)})
                except (ValueError, OSError, Aborted):
                    continue  # settle_all reports the damaged proof for its locale.
        states = {}
        if not proofs:
            return states
        try:
            with publication.publisher_auth(self.settings.read()["auth"]):
                for number, proof in proofs.items():
                    state = publication.pr_state(number, proof.branch)
                    if state is not None:
                        states[number] = state
        except (ValueError, OSError):
            pass
        return states

    def settle_all(self, states=None):
        """After a confirmed stock refresh persist remaining v2 intent per locale.

        Satisfied changes leave the draft so later public edits win. v1 drafts stay
        untouched until an explicit save. One failing locale never affects another.
        Published rows that main now holds are retired; newer edits stay on top.
        """
        report = {}
        with self.settings.locked():
            directory = io.safe(self.settings.directory, "catalog-translations")
            if not directory.exists():
                return report
            for locale in self.locales(directory, "draft-", "published-"):
                try:
                    filename(locale)
                    stock = self.open(directory, locale)
                    raw = None if stock.legacy else self.compose(stock, stock.target, settle=True)
                    if raw is not None:
                        self.write(directory, stock, raw)
                    kept, integrated, released = stock.settle_receipts(states)
                    self.write_receipts(directory, stock, kept)
                    counts = {name: sum(r.status == name for r in stock.results.values())
                              for name in ("local", "conflict", "unresolved")}
                    changed = raw is not None or kept != stock.receipts
                    report[locale] = dict(
                        status="legacy" if stock.legacy else "settled" if changed else "unchanged",
                        cleared=len(stock.draft.edits if stock.draft else ()) - sum(counts.values()),
                        integrated=len(integrated), released=released, open=[r.pr for r in kept], **counts)
                except (ValueError, OSError, Aborted) as error:
                    report[locale] = dict(status="error", error=str(error)[:256])
        return report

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
            return self.create(directory, body)
        if action in ("decide", "settle"):
            # Explicit, revision-bound classification or confirmed reconciliation write.
            exact_keys(body, {"locale", "revision"} | ({"key", "choice"} if action == "decide" else set()))
            stock = self.open(directory, body["locale"])
            require(self.revision(stock) == body["revision"], CONFLICT)
            decisions = None
            if action == "decide":
                require(type(body["key"]) is str and body["choice"] in ("public", "local"),
                        "Öffentlich übernehmen oder lokal behalten wählen.")
                decisions = {body["key"]: body["choice"]}
            return self.save(directory, stock, stock.target, body["revision"],
                             decisions=decisions, settle=action == "settle")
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
        result = self.save(directory, stock, target, selection.revision, review=batch.reviewed(body["choices"]))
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
                require(target in ("plan", "direct", "revise", "implementation", "implement") and owner is None, "Ungültiges Ziel.")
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
            review = frozenset().union(*(batch.reviewed(answer["choices"]) for answer in body["answers"].values()))
            result = self.save(directory, stock, target, session["revision"], review=review)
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
