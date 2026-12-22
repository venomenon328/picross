"""Read-only, two-pass selection for a later language PR on managed PE stock."""
from io import BytesIO
import json
from pathlib import Path
import tarfile
import tempfile

from tools import i18n_model as model, i18n_preview as preview, i18n_sources as sources
from tools.puzzle_production import catalog_io as io, puzzle_record
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import exact_keys
from tools.puzzle_production.motif_transfer import POLICY
from .translations import ENGLISH, read_source

NAMES = "game/data/i18n-names-en.json"


def baseline(stock, main, root, *, resources=None):
    # Only the managed bare object store supplies files. No checkout hooks, user paths or code.
    paths = [ENGLISH, NAMES, "content/puzzles", "content/categories.json", "game/data/registry.json",
             sources.CATALOG, sources.HELP, sources.PLAY, sources.ACCOUNT, sources.SETTINGS,
             sources.LANGUAGE, sources.TITLES, "game/art/drawing/view_titles"]
    if resources is not None:
        paths = paths[2:] + resources
    raw = stock.git("archive", "--format=tar", main, "--", *paths)
    with tarfile.open(fileobj=BytesIO(raw), mode="r:") as archive:
        for member in archive:
            if member.isdir():
                continue
            require(member.isfile() and member.size <= model.LIMIT, "Ungültige Quelle in main.")
            dest = io.safe(root, member.name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as file:
                file.write(archive.extractfile(member).read())


def preserve_layout(public, old, target, policy=POLICY):
    compact = model.encode(target, **policy)
    if public == model.encode(old, **policy):
        return compact

    def pretty(raw):
        return (json.dumps(json.loads(raw), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()

    require(pretty(public) == public, "Abweichendes Dateiformat separat klären.")
    result = pretty(compact)
    require(len(result) <= model.LIMIT, "Ausgabe überschreitet die Dateigrenze.")
    return result


def candidate(root, stock, keys):
    require(stock.private and set(stock.forms) == {"one", "other"}, "Privaten EN-Entwurf zuerst speichern.")
    require(type(keys) is list and keys and all(type(k) is str for k in keys)
            and len(set(keys)) == len(keys), "Einzelne Schlüssel wählen.")
    sources_de = sources.extract(root, read=read_source)
    public = io.read(root, ENGLISH, model.LIMIT)
    require(public == stock.published, "Öffentliche Fassung geändert. Bestand aktualisieren.")
    old = model.decode(public, **POLICY)
    merged = {row["key"]: row for row in old}
    fresh = {row["key"]: row for row in sources_de}
    rows, _ = stock.inventory()
    changes = {}
    for key in keys:
        require(key in fresh and fresh[key]["kind"] in ("name", "info")
                and key in rows and rows[key]["de"] == fresh[key], "Deutsch fehlt oder weicht von main ab · " + key)
        row = rows[key]
        require(row["status"]["text_ready"], "Aktuelle EN-Prüfung fehlt · " + key)
        # Only own, resolved intent; never public, unresolved or conflicting rows.
        result = stock.results.get(key)
        require(result is not None and result.eligible and result.effective == row["target"],
                "Keine eigene geklärte Änderung · " + key)
        changes[key] = dict(de=fresh[key], before=merged.get(key), after=row["target"])
        merged[key] = row["target"]
    target = list(merged.values())
    states, retired = model.evaluate(sources_de, target, **POLICY)
    files = {}
    if target != old:
        files[ENGLISH] = preserve_layout(public, old, target)
    names, report = preview._project(sources_de, target, "en", POLICY["forms"], "names", root=root)
    existing = io.read(root, NAMES, model.LIMIT)
    if names != existing:
        # Never silently refresh a different name, even if its projection is stale.
        before = io.json_bytes(existing, model.LIMIT)
        require(existing == model._bytes(before) + b"\n", "Abweichendes Namensformat separat klären.")
        after = json.loads(names)
        for key in keys:
            if key.endswith(".name"):
                identifier = key.split(".")[1]
                before["overrides"][identifier] = after["overrides"][identifier]
        require(before == after, "Weitere Namensabweichungen separat klären.")
        files[NAMES] = names
    info, _ = preview._project(sources_de, target, "en", POLICY["forms"], "info", root=root)
    return dict(changes=changes, files={path: dict(bytes=len(data), sha256=io.checksum(data))
                                       for path, data in files.items()},
                coverage={flag: [k for k, s in states.items() if s[flag]]
                          for flag in ("missing_source", "missing", "stale", "unchecked")},
                retired=retired, titles=report["titles"], info_sha256=io.checksum(info)), files


def check_info(root, local, changes):
    # The translation version intentionally excludes evidence. A release must
    # nevertheless wait for the corresponding German maintenance change.
    for key in changes:
        if key.endswith(".info"):
            identifier = key.split(".")[1]
            path = puzzle_record.path(identifier)

            def pair(directory):
                return puzzle_record.decode(io.read(directory, path, puzzle_record.LIMIT), identifier).get("info")

            require(pair(root) == pair(local), "Deutsche Redaktion noch nicht integriert · " + key)


def prepare(service, directory, body, output):
    exact_keys(body, {"keys", "revision"} | ({"preview"} if output else set()))
    repo = service.stock
    require(repo is not None, "Für den main-Abgleich den eigenen PE-Bestand öffnen.")
    main = repo.remote_main()
    require(repo.check_own()["base"] == main, "main geändert. Bestand aktualisieren und neu vergleichen.")
    stock = service.open(directory, "en")
    token = service.revision(stock)
    require(body["revision"] == token, "Entwurf geändert. Neu vergleichen.")
    with tempfile.TemporaryDirectory(dir=service.settings.directory, prefix="language-") as folder:
        root = Path(folder)
        baseline(repo, main, root)
        result, files = candidate(root, stock, body["keys"])
        check_info(root, service.root, result["changes"])
    digest = model._hash([main, token, result])
    require(service.revision(service.open(directory, "en")) == token and repo.remote_main() == main,
            "Stand geändert. Erneut vergleichen.")
    if output:
        require(body["preview"] == digest, "Vorschau nicht mehr aktuell.")
        result["contents"] = {name: data.decode() for name, data in files.items()}
    return dict(main=main, preview=digest, **result)
