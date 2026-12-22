"""One explicit PW transfer, with a durable intent before the single EN write."""
from tools import i18n_edit as edit, i18n_model as model
from tools.puzzle_production import catalog_io as io, motif_transfer as exchange
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import exact_keys
from .stock import write_atomic


def intake(service, directory, body, apply):
    fields = {"raw", "id", "revision"}
    exact_keys(body, fields | ({"preview", "choices"} if apply else set()))
    packet = exchange.packet(body["raw"].encode())
    require(body["id"] == packet["id"], "Übergabe gehört zu einem anderen Motiv.")
    name = "intake-" + packet["transfer"] + ".json"
    stock = service.open(directory, "en")
    token = service.revision(stock)
    prior = io.read(directory, name, 2048, missing=True)
    basis = model._hash([io.checksum(stock.german), io.checksum(stock.target),
                         io.checksum(stock.published) if stock.published else None])
    intent = None
    if prior is not None:
        intent = exchange.checked(io.json_bytes(prior, 2048), "format transfer packet before after basis done")
        require(intent["format"] == "pe-intake/v1" and intent["transfer"] == packet["transfer"]
                and intent["packet"] == packet["digest"], "Übergabeidentität bereits belegt.")
        if intent["done"] or intent["after"] == stock.private_digest:
            if not intent["done"]:
                finish(directory, name, intent)
            return dict(received=packet["digest"], current=stock.private_digest == intent["after"])
        require(intent["before"] == stock.private_digest and intent["basis"] == basis,
                "Unklarer Eingang. Andere private Fassung vorgefunden. Original behalten und vergleichen.")
    require(token == body["revision"], "Sprachstand neu öffnen und vergleichen.")
    rows, _ = stock.inventory()
    public = {r["key"]: r for r in model.decode(stock.published, **exchange.POLICY)} if stock.published else {}
    changes, comparison = {}, {}
    preview = model._hash([token, packet["digest"]])
    for key, field in packet["fields"].items():
        require(key in rows, "Motiv noch nicht registriert.")
        row = rows[key]
        active = not row["status"]["missing_source"]
        if active:
            changes[key] = edit._change(stock, preview, row, field["text"], field["text"], field["origin"])
        stale = not active or model.version(row["de"]) != field["version"]
        comparison[key] = dict(**row, incoming=field, public=public.get(key), stale=stale,
                               compare=stale or field["base"] == "unknown" or field["base"] != row["target"],
                               protected=active and bool(changes[key]["confirm"]))
    if not apply:
        return dict(preview=preview, comparison=comparison, retry=bool(intent))
    exact_keys(body["choices"], set(comparison))
    decisions = {}
    for key, choice in body["choices"].items():
        if choice is None:
            continue
        exact_keys(choice, {"confirm", "compare"})
        row = comparison[key]
        require(key in changes and choice["confirm"] is row["protected"]
                and choice["compare"] is row["compare"],
                "Quelle, Ausgangsstand und Ersetzung einzeln bestätigen.")
        change = changes[key]
        decisions[key] = dict(accept=change["accept"], confirm=change["confirm"], review=None)
    require(decisions and body["preview"] == preview, "Aktuelle Auswahl und Vorschau erforderlich.")
    target = edit.merge_changes(stock, changes, decisions)
    # The same composer as every other writer: the bytes are deterministic for this
    # bound state, so the intent can name the exact private result in advance.
    raw = service.compose(stock, target)
    after = stock.private_digest if raw is None else io.checksum(raw)
    record = exchange.seal(dict(format="pe-intake/v1", transfer=packet["transfer"], packet=packet["digest"],
                                basis=basis, before=stock.private_digest, after=after, done=False))
    require(not intent or record == intent, "Nur die unveränderte Entscheidung wiederholen.")
    if not intent:
        write_atomic(directory, name, model._bytes(record))
    require(io.read(directory, name, 2048) == model._bytes(record), "Eingangsbeleg nicht bestätigt.")
    service.save(directory, stock, target, token)
    require(service.open(directory, "en").private_digest == after, "Speicherung unklar. Übergabe neu öffnen.")
    finish(directory, name, record)
    return dict(received=packet["digest"], current=True)


def finish(directory, name, record):
    done = exchange.seal({**{k: v for k, v in record.items() if k != "digest"}, "done": True})
    write_atomic(directory, name, model._bytes(done))
    require(io.read(directory, name, 2048) == model._bytes(done), "Eingangsbestätigung erneut lesen.")
