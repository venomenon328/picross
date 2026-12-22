"""Bound, in-memory PE review. Only Translations may commit the reconciled result."""
import json
import secrets

from tools import i18n_edit as edit, i18n_model as model
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import exact_keys

POST = 256 * 1024
POOL = 64 * 1024 * 1024
MAX_JOBS = 16


def length(value):
    return len(model._bytes(value))


def response_size(job, rows):
    # Estimate a filled reply using the actual DE text for every target form.
    # Measure the escaped string in the POST, including both capability IDs.
    reply = json.loads(job.template())
    for item in reply["entries"]:
        de = rows[item["key"]]["de"]["text"]
        item["text"] = ({form: de.get(form, de["other"]) for form in job.forms}
                        if isinstance(de, dict) else de)
    return length(dict(batch="0"*32, job=job.id, raw=model._bytes(reply).decode()))


def decisions(changes, choices):
    require(isinstance(choices, dict) and choices.keys() == changes.keys(),
            "Jede Zeile annehmen oder verwerfen.")
    result = {}
    for key, choice in choices.items():
        if choice is None:
            continue
        exact_keys(choice, {"confirm", "review"})
        row = changes[key]
        require(choice["confirm"] is (row["confirm"] is not None),
                f"{key}: Ersetzen oder Neubinden gesondert bestätigen.")
        require(type(choice["review"]) is bool, "Prüfentscheidung fehlt.")
        result[key] = dict(accept=row["accept"], confirm=row["confirm"],
                           review=row["review"] if choice["review"] else None)
    return result


def reviewed(choices):
    """Keys whose saved decision explicitly includes a review of this exact version."""
    return frozenset(key for key, choice in choices.items() if choice is not None and choice["review"] is True)


def pack(stock, rows, keys, size, reviewed, glossary):
    def fits(job):
        return response_size(job, rows) <= POST

    groups = {}
    for job, part in edit.exact_groups(stock, rows, keys, size, reviewed, glossary, fits):
        # Do not keep a copy of the inventory, a prompt or a rendered preview.
        estimate = response_size(job, rows)
        groups[job.id] = dict(keys=part, binding=model._hash([rows[k] for k in part]),
                              active=False, raw=None, edits={}, preview=None, estimate=estimate)
    return groups


def reconcile(batch):
    union = [key for group in batch["groups"].values() for key in group["keys"]]
    require(all(a < b for a, b in zip(union, union[1:])) and
            model._hash(dict.fromkeys(union)) == batch["confirmed"],
            "Gruppen und bestätigte Auswahl unterscheiden sich.")


def job_for(stock, rows, identifier, group):
    snapshot = [rows[key] for key in group["keys"]]
    require(model._hash(snapshot) == group["binding"], "Einzelbindung geändert.")
    return edit.Job(identifier, stock.locale, stock.forms, model._bytes(snapshot))


def budget(batches, transfers):
    # All durable batch data is JSON. Charge actual bytes, plus headroom for
    # not-yet-received replies, corrections and the complete decision upload.
    used = length(batches) + length(transfers)
    uploading = {}
    for item in transfers.values():
        if item["action"] == "finish":
            uploading[item["batch"]] = length(item["parts"])
    for key, batch in batches.items():
        reserve = 0
        for group in batch["groups"].values():
            if group["raw"] is None:
                used += group["estimate"] + 160
            if not group["edits"]:
                used += group["estimate"]
            reserve += length(group["keys"]) + 64 * len(group["keys"]) + 192
        used += max(0, reserve - uploading.get(key, 0))
    return used


def check_budget(batches, transfers):
    require(budget(batches, transfers) <= POOL,
            "64 MiB für Auswahl, Rückläufe und Entscheidungen überschritten. "
            "Andere Aufträge abschließen oder kleinere Auswahl verwenden.")


def active(batches):
    return sum(g["active"] for batch in batches.values() for g in batch["groups"].values())


def wave(batch, stock, rows, slots):
    reconcile(batch)
    groups = batch["groups"]
    waiting = [i for i, g in groups.items() if not g["active"] and g["raw"] is None]
    for i in waiting[:slots]:
        groups[i]["active"] = True
    prompts = {i: job_for(stock, rows, i, g).prompt(batch["glossary"]).decode()
               for i, g in groups.items() if g["active"]}
    require(prompts, "Keine freien Aufträge. Andere Bearbeitung beenden.")
    return dict(order=list(groups), prompts=prompts, groups={i: g["keys"] for i, g in groups.items()})


def split(batch, identifier, stock, rows):
    old = batch["groups"].get(identifier)
    require(old and old["active"], "Keine aktive Gruppe.")
    keys = old["keys"]
    require(len(keys) > 1, f"{keys[0]}: Einzelantwort zu groß. Kürzere Übersetzung neu anfordern.")
    parts = pack(stock, rows, keys, (len(keys) + 1) // 2, True, batch["glossary"])
    groups = {}
    for i, group in batch["groups"].items():
        if i == identifier:
            groups.update(parts)
        else:
            groups[i] = group
    batch["groups"] = groups


def stage(batch, stock, rows, identifier, body):
    group = batch["groups"].get(identifier)
    require(group, "Unbekannte oder ersetzte Gruppe.")
    job = job_for(stock, rows, identifier, group)
    if "raw" in body:
        require(group["active"] and type(body["raw"]) is str, "Antwort doppelt oder Auftrag inaktiv.")
        raw, edits = body["raw"], {}
    else:
        require(group["preview"] and group["preview"] == body["preview"], "Veraltete Vorschau.")
        raw, edits = group["raw"], body["edits"]
        require(type(edits) is dict, "Korrekturen fehlen.")
    changes = job.preview_rows(stock, rows, raw.encode(), edits=edits)
    token = model._hash([secrets.token_hex(16), changes])
    group.update(active=False, raw=raw, edits=edits, preview=token, digest=model._hash(changes))
    return changes


def finish(batch, stock, rows, answers):
    reconcile(batch)
    groups = batch["groups"]
    require(type(answers) is dict and answers.keys() == groups.keys(), "Gruppen unvollständig.")
    all_changes, accepted = {}, {}
    for identifier, group in groups.items():
        answer = answers[identifier]
        exact_keys(answer, {"preview", "choices"})
        require(group["preview"] and group["preview"] == answer["preview"],
                "Vorschau fehlt oder wurde ersetzt.")
        job = job_for(stock, rows, identifier, group)
        changes = job.preview_rows(stock, rows, group["raw"].encode(), edits=group["edits"])
        require(model._hash(changes) == group["digest"], "Vorschau geändert.")
        accepted.update(decisions(changes, answer["choices"]))
        all_changes.update(changes)
    return edit.merge_changes(stock, all_changes, accepted) if accepted else stock.target
