"""One PE session, one current editorial view and at most one transfer preview."""
from pathlib import Path
import json
import secrets
import time

from tools import motif_info as desk, motif_stock, i18n_model as model
from tools.puzzle_production import catalog_io as io, editor_change as change, puzzle_record as records
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import digest, exact_keys
from . import info_queue, publication
from .settings import Settings
from .stock import Stock
from .translations import Translations

STALE = "Stand geändert oder abgelaufen. Eingaben sichern und Motiv neu öffnen."
FIELDS = {"open": set(), "edit": {"draft"}, "request": {"wish"}, "reply": {"raw"},
          "discard": set(), "accept": {"draft"}, "review": {"revision"}, "preview": set(),
          "apply": {"plan", "previous", "revision"}}


def draft_of(pair):
    if pair:
        return dict(text=pair["player"]["row"]["text"],
                    **{k: pair["internal"][k] for k in ("kind", "sources", "exception")})


def overview(root, settings, db, locale, stock):
    work = desk.Desk(db, root, overview=True)
    rows, sources = [], []
    queued = set()
    conflicts = set()
    if stock:
        applied = stock.state()["applied"]
        for i, item in enumerate(stock.entries()):
            if "seal" in item:
                (queued if i < applied else conflicts).add(item["id"])
    for item in work.report():
        key, context = item["id"], item["context"]
        if item["reason"]:
            rows.append(dict(id=key, error=work.errors.get(key, item["reason"])))
            continue
        saved = work.integrated.get(key)
        suspended = bool(saved and saved["internal"]["context"] != context)
        last = work.latest(key)
        local = last["status"] if last and last["draft"] else None
        if local == "reviewed" and motif_stock.reviewed(last) == saved:
            local = None
        text = saved["player"]["row"]["text"] if saved and not suspended else None
        source = model.puzzle(key, context["name"], text)[1]
        sources.append(source)
        conflict = item["status"] == "conflict" or key in conflicts
        rows.append(dict(id=key, name=context["name"], category=context["category"], hidden=key in work.hidden,
                         present=bool(saved), suspended=suspended, local=local, queued=key in queued,
                         check=conflict or suspended or local in ("edited", "proposed"),
                         conflict=conflict, key=source["key"]))
    if locale is not None:
        directory = io.safe(settings.directory, "catalog-translations")
        german = model.encode(sources, locale="de")
        inventory, _ = Translations(root, settings, stock).with_target(directory, locale, german).inventory()
        for row in rows:
            if "key" in row:
                row["language"] = inventory[row["key"]]["status"]
    return dict(rows=rows)


def transfer(work, key, inputs, record, context, state, action, body, stock):
    last = work.latest(key)
    after = motif_stock.reviewed(last)
    before = record.get("info")
    require(after and after["internal"]["context"] == context, "Aktuelle Fassung zuerst prüfen.")
    if stock:
        require(stock.state()["applied"] == len(stock.entries()) and publication.load(stock) is None,
                "Konflikt oder Veröffentlichung zuerst abschließen.")
    if before == after:
        require(action == "preview", STALE)
        return dict(identical=True)
    plan = motif_stock.plan(inputs, record, after)
    previous = info_queue.revision(before)
    revision = info_queue.revision(after)
    if action == "preview":
        change.validate_targets(work.root, plan, change.validate(plan), inputs.raw)
        token = secrets.token_hex(16)
        state["note_plan"] = (token, plan["plan_hash"], time.monotonic())
        return dict(plan=token, before=before, after=after, previous=previous, revision=revision)
    prepared = state.pop("note_plan", None)
    require(prepared and prepared[:2] == (body["plan"], plan["plan_hash"]) and
            time.monotonic() - prepared[2] <= 600 and
            (body["previous"], body["revision"]) == (previous, revision), STALE)
    if stock:
        info_queue.prepare(stock, plan)
    change._apply(work.root, plan)
    if stock:
        info_queue.reconcile(stock)
    return dict(applied=True)


def exchange(work, key, action, body, binding, record):
    if action == "request":
        require((work.latest(key) or {}).get("status") != "proposed", "Vorschlag zuerst entscheiden.")
        wish = body["wish"]
        require(isinstance(wish, str), "Änderungswunsch als Text angeben.")
        task = work.request([key])
        item = task["items"][0]
        if not (item["current"] or {}).get("draft") and "info" in record:
            info = record["info"]
            item["current"] = dict(status="reviewed", context=info["internal"]["context"],
                                   draft=draft_of(info), revision=info_queue.revision(info))
        task["brief"] += (" Use the attached local image matching the SHA-256, not an earlier repository image. "
                          "Read https://github.com/venomenon328/picross/blob/main/docs/tools/MOTIF_INFO.md"
                          "#editorial-checklist and exchange v1. " +
                          ("Korrektur: " if item["current"] and item["current"]["draft"] else "Neufassung: ") + wish)
        work.db.execute("INSERT OR REPLACE INTO pe_requests VALUES (?,?,?)",
                        (key, task["response"]["token"], binding))
        return dict(prompt=json.dumps(task, ensure_ascii=False, indent=2))
    raw = desk.string(body["raw"]).encode()
    reply = io.json_bytes(raw, 256 * 1024)
    task = work.db.execute("SELECT token,binding FROM pe_requests WHERE id=?", (key,)).fetchone()
    require(task == (reply["token"], binding) and len(reply["rows"]) == 1 and
            reply["rows"][0]["id"] == key, "Fremde oder überholte Antwort.")
    result = work.receive(reply, correction=True)
    require(not result["issues"] and result["proposed"] == [key], " · ".join(result["issues"]) or STALE)


def selected(root, db, stock, action, body, state):
    require(action in FIELDS, "Unbekannte Motivaktion.")
    exact_keys(body, {"id"} | FIELDS[action] | (set() if action == "open" else {"view"}))
    key = body["id"]
    records.path(key)
    inputs, record, context = motif_stock.inspect(root, key)
    work = desk.Desk(db, root, selected=(record, context))
    binding = digest([str(root), stock.state() if stock else None,
                      {p: io.checksum(v) for p, v in inputs.raw.items()}])
    def snapshot():
        return digest([binding, len(work.history.get(key, [])), work.latest(key)])
    if action != "open":
        require(state.get("note_view") == (body["view"], snapshot()), STALE)
    if action in ("preview", "apply"):
        return transfer(work, key, inputs, record, context, state, action, body, stock)
    if action in ("request", "reply"):
        db.execute("CREATE TABLE IF NOT EXISTS pe_requests (id TEXT PRIMARY KEY, token TEXT, binding TEXT)")
        result = exchange(work, key, action, body, binding, record)
        if result:
            return result
    last = work.latest(key)
    proposed = bool(last and last["status"] == "proposed")
    if action in ("accept", "edit"):
        require(proposed == (action == "accept"), "Vorschlag zuerst entscheiden.")
        work.edit(key, body["draft"])
    elif action == "discard":
        if last and last["status"] == "reviewed":
            # Return to the exact editable event, without deleting the review.
            require(motif_stock.reviewed(last) != record.get("info"), "Bereits im Bestand.")
            previous = last.get("prior", len(work.history[key]) - 2)
            require(previous >= 0, "Früherer Entwurf fehlt.")
            edited = dict(work.history[key][previous])
            require(edited["status"] == "edited" and edited["draft"] == last["draft"], STALE)
            edited.setdefault("prior", previous - 1)
            work.append(key, edited)
        else:
            work.discard(key)
    elif action == "review":
        require(last and last["status"] == "edited", "Entwurf zuerst speichern.")
        work.review(key, body["revision"])
    last = work.latest(key)
    if last and last["draft"] and action in ("edit", "accept", "reply", "review"):
        player, internal = desk.package(context, last["draft"])
        records.encode(dict(record, format=records.INFO_FORMAT, info=dict(player=player, internal=internal)))
    view = secrets.token_hex(16)
    state["note_view"] = (view, snapshot())
    prior = None
    if last and last["status"] == "proposed":
        index = last.get("prior", len(work.history[key]) - 2)
        if index >= 0:
            prior = work.history[key][index]
    return dict(view=view, context=context, saved=record.get("info"), current=last, prior=prior,
                revision=desk.package(context, last["draft"])[0]["revision"] if last and last["draft"] else None,
                can_withdraw=bool(last and last["status"] == "reviewed" and
                                  motif_stock.reviewed(last) != record.get("info")),
                status=work.status(key))


def run(root, command, state):
    action, body = command["action"], command["body"]
    settings = Settings(Path(command["directory"]))
    stock = Stock(settings.directory) if command["own"] else None
    require(not stock or stock.data == root, "Falscher Bestand.")
    if state.get("note_epoch") != command["epoch"]:
        state.pop("note_view", None)
        state.pop("note_plan", None)
        state["note_epoch"] = command["epoch"]
    if action not in ("list", "apply"):
        state.pop("note_plan", None)
    with settings.locked():
        path = io.safe(settings.directory, "motif-desk.sqlite")
        for suffix in ("-wal", "-shm", "-journal"):
            io.safe(settings.directory, path.name + suffix)
        with desk.session(path) as db:
            if action == "list":
                exact_keys(body, {"locale"})
                return overview(root, settings, db, body["locale"], stock)
            return selected(root, db, stock, action, body, state)
