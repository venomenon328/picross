"""Authenticated local receipts for reviewed notes. No dependency on a later desk."""
import hmac
import secrets

from tools import motif_stock
from tools.puzzle_production import catalog_io as io, editor_change as change, puzzle_record as records
from tools.puzzle_production.authoring_package import require
from .stock import Conflict, MAX_ENTRIES, dump, write_atomic

FORMAT = "pe-reviewed-info-v1"
INTENT = "info-pending.json"
KEY = "info-key"
ERROR = "Konflikt: Motivübernahme unklar. Bestand und Pflegeliste prüfen."


def seal(base, value):
    key = io.read(base, KEY, 32)
    require(len(key) == 32, ERROR)
    return hmac.digest(key, change.encoded(value), "sha256").hex()


def verify(folder, entry):
    receipt = dict(entry)
    signature = receipt.pop("seal")
    require(receipt["format"] == FORMAT and
            hmac.compare_digest(signature, seal(folder.parent.parent, [folder.name, receipt])), ERROR)


def row(name, entry):
    return dict(name=name, id=entry["id"], summary=entry["summary"], seal=entry["seal"])


def revision(info):
    return info["player"]["revision"] if info else None


def prepare(stock, plan):
    """Called under the live desk transaction, before the writer takes its lock."""
    state = stock.check_own()
    rows = stock.entries()
    require(state["applied"] == len(rows) < MAX_ENTRIES, "Pflegeliste voll oder Konflikt offen.")
    if io.read(stock.base, KEY, 32, missing=True) is None:
        write_atomic(stock.base, KEY, secrets.token_bytes(32))
    key = plan["id"]
    name = secrets.token_hex(16)
    path = records.path(key)
    hashes = {k: io.checksum(change.unpack(v)) for k, v in plan["changes"][path].items()}
    entry = dict(format=FORMAT, id=key, info=plan["after"], previous=revision(plan["before"]),
                 changes={path: hashes}, summary=key + ": Motivinformation " +
                 ("korrigiert" if plan["before"] else "ergänzt"))
    entry["seal"] = seal(stock.base, [name, entry])
    folder = io.safe(stock.queue, name)
    folder.mkdir()
    write_atomic(folder, "entry.json", dump(entry))
    require(stock.entry(name) == entry, ERROR)
    stage(stock, rows, row(name, entry), state)


def stage(stock, rows, item, state):
    index = state["applied"]
    require(not io.safe(stock.base, INTENT).exists(), ERROR)
    data = dict(base=state["base"], index=index, item=item, prefix=io.checksum(dump(rows[:index])),
                suffix=io.checksum(dump(rows[index:])), replay=index < len(rows))
    write_atomic(stock.base, INTENT, dump(dict(data=data, seal=seal(stock.base, data))))


@io.bounded
def reconcile(stock):
    """Complete only the exact pending transition. Journal recovery has precedence."""
    raw = io.read(stock.base, INTENT, 4096, missing=True)
    if raw is None:
        return
    require(not change.pending(stock.data), "Zuerst Journal wiederherstellen.")
    marker = io.json_bytes(raw, 4096)
    data = marker["data"]
    require(marker == dict(data=data, seal=seal(stock.base, data)), ERROR)
    item, index = data["item"], data["index"]
    state, rows = stock.state(), stock.entries()
    name = item["name"]
    entry = stock.entry(name)
    require(item == row(name, entry) and state["base"] == data["base"] and
            state["applied"] in (index, index + 1) and len(rows) >= index and
            io.checksum(dump(rows[:index])) == data["prefix"], ERROR)
    if data["replay"]:
        require(rows[index:index+1] == [item] and io.checksum(dump(rows[index:])) == data["suffix"], ERROR)
    else:
        require(rows[index:] in ([], [item]), ERROR)
    status = reconstruct(stock.data, entry)
    if status is None:
        if len(rows) == index:
            require(state["applied"] == index, ERROR)
            stock.save_entries(rows + [item])
        if state["applied"] == index:
            stock.save_state(state["base"], index + 1)
    else:
        require(state["applied"] == index and (data["replay"] or len(rows) == index), ERROR)
    io.safe(stock.base, INTENT).unlink()


def reconstruct(root, entry):
    key, info = entry["id"], entry["info"]
    path = records.path(key)
    inputs, record, context = motif_stock.inspect(root, key)
    records.validate_info(info, key)
    require(info["internal"]["context"] == context, ERROR)
    pair = entry["changes"][path]
    actual = io.checksum(inputs.raw[path])
    if actual == pair["new"]:
        require(record.get("info") == info and records.encode(record) == inputs.raw[path], ERROR)
        return None
    require(actual == pair["old"] and revision(record.get("info")) == entry["previous"], ERROR)
    plan = motif_stock.plan(inputs, record, info)
    require(io.checksum(change.unpack(plan["changes"][path]["new"])) == pair["new"], ERROR)
    return plan


def replay(root, folder, entry):
    try:
        verify(folder, entry)
        plan = reconstruct(root, entry)
        if plan is None:
            return {"status": "done"}
        change._apply(root, plan)
        return {"status": "applied"}
    except Exception as error:
        raise Conflict(ERROR + " " + str(error)) from error


@io.bounded
def begin_replay(stock, rows, item):
    try:
        # A normal base conflict must remain discardable, without an intent.
        reconstruct(stock.data, stock.entry(item["name"]))
        stage(stock, rows, item, stock.state())
    except Exception as error:
        raise Conflict(ERROR + " " + str(error)) from error
