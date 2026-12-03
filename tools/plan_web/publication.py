"""Validate a report archive and activate it atomically on a separate static host.

This file also runs standalone on the publication host using the standard library.
"""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import tempfile
import time
from zipfile import ZipFile

FORMAT = "picross-plan-web-bundle-v1"
LEGACY_REPORT_FORMAT = "picross-plan-web-report-v1"
V2_REPORT_FORMAT = "picross-plan-web-report-v2"
REPORT_FORMAT = "picross-plan-web-report-v3"
SHA = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
SNAPSHOT = re.compile(r"([1-9][0-9]*)-([1-9][0-9]*)-([0-9a-f]{40})")
STATIC = {"index.html", "style.css", "app.mjs", "report.mjs", "report.json"}
IMAGE = re.compile(r"(?:images|grids)/pz-[a-z0-9][a-z0-9-]{0,59}\.png")
MANIFEST = "manifest.json"
GRID_CELL_PIXELS = 8


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, f"Doppelter JSON-Schlüssel: {key}")
            result[key] = value
        return result

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda value: require(False, value))


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest_for(source, snapshot):
    files = sorted(path for path in source.rglob("*") if path.is_file())
    return {
        "format": FORMAT,
        "snapshot": snapshot,
        "files": {path.relative_to(source).as_posix(): {"bytes": path.stat().st_size, "sha256": sha256(path)} for path in files},
    }


def validate(source, *, with_report=False):
    manifest_bytes = (source / MANIFEST).read_bytes()
    manifest = decode(manifest_bytes)
    require(manifest.keys() == {"format", "snapshot", "files"} and manifest["format"] == FORMAT, "Unbekanntes Paketformat")
    names = set(manifest["files"])
    require(STATIC <= names and all(name in STATIC or IMAGE.fullmatch(name) for name in names), "Paketdateien stimmen nicht")
    actual = {path.relative_to(source).as_posix() for path in source.rglob("*") if path.is_file()}
    require(names | {MANIFEST} == actual, "Fehlende oder zusätzliche Paketdateien")
    report_bytes = (source / "report.json").read_bytes()
    for name in names:
        ref, path = manifest["files"][name], source / name
        if name == "report.json":
            actual_ref = {"bytes": len(report_bytes), "sha256": hashlib.sha256(report_bytes).hexdigest()}
        else:
            actual_ref = {"bytes": path.stat().st_size, "sha256": sha256(path)}
        require(not path.is_symlink() and ref == actual_ref, f"Dateibindung: {name}")
    report = decode(report_bytes)
    snapshot = manifest["snapshot"]
    require(report["format"] in {LEGACY_REPORT_FORMAT, V2_REPORT_FORMAT, REPORT_FORMAT} and report["snapshot"] == snapshot, "Bericht und Manifest stammen aus unterschiedlichen Läufen")
    require(isinstance(snapshot["commit"], str) and SHA.fullmatch(snapshot["commit"]), "Ungültiger Quellcommit")
    generated = datetime.fromisoformat(snapshot["generatedAt"])
    require(generated.utcoffset() is not None, "Erzeugungszeit ohne Zeitzone")
    if report["format"] == REPORT_FORMAT:
        for row in [*report["puzzles"], *report["candidates"]]:
            require(set(row["assessment"]) == {"status", "note", "matches"}, "Ungültige v3-Beurteilung")
    previews = []
    for row in report["puzzles"]:
        if report["format"] == LEGACY_REPORT_FORMAT:
            preview = row["preview"]
            require(preview.startswith("images/"), f"Ungültige Vorschau: {preview}")
            previews.append(preview)
            continue
        identifier = row["id"]
        preview, grid = f"images/{identifier}.png", f"grids/{identifier}.png"
        require(row.get("preview") == preview and row.get("grid") == grid,
                f"Fremde oder fehlende Bildreferenz: {identifier}")
        require({preview, grid} <= names, f"Fehlendes Vorschaubild: {identifier}")
        require(row.get("difficulty") in ("L1", "L2", "L3", "L4", "L5"),
                f"Fehlende oder ungültige Bewertung: {identifier}")
        width, height = row.get("width"), row.get("height")
        require(all(type(edge) is int and 1 <= edge <= 100 for edge in (width, height)),
                f"Ungültige Rastermaße: {identifier}")
        expected_header = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR" + struct.pack(
            ">IIBBBBB", width * GRID_CELL_PIXELS + 1, height * GRID_CELL_PIXELS + 1, 8, 2, 0, 0, 0)
        with (source / grid).open("rb") as stream:
            require(stream.read(len(expected_header)) == expected_header, f"Ungültiges Raster-PNG: {identifier}")
        previews.extend((preview, grid))
    require(len(previews) == len(set(previews)) and set(previews) == names - STATIC,
            "Vorschaubilder sind nicht vollständig an den Bericht gebunden")
    if with_report:
        return snapshot, report, hashlib.sha256(manifest_bytes).hexdigest()
    return snapshot


def extract(archive, destination):
    with ZipFile(archive) as source:
        names = source.namelist()
        require(len(names) == len(set(names)) and all(name in STATIC or name == MANIFEST or IMAGE.fullmatch(name) for name in names),
                "Unerwartete Archiveinträge")
        for name in names:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with source.open(name) as stream, target.open("xb") as output:
                shutil.copyfileobj(stream, output)
            target.chmod(0o644)
    return validate(destination)


def publication_id(snapshot):
    require(snapshot.get("kind") == "main", "Nur manuelle Main-Auswertungen sind veröffentlichbar")
    value = f"{snapshot['runNumber']}-{snapshot['runAttempt']}-{snapshot['commit']}"
    require(SNAPSHOT.fullmatch(value), "Ungültige Publikationsreihenfolge")
    return value


def order(identifier):
    match = SNAPSHOT.fullmatch(identifier)
    require(match, "Beschädigte aktive Publikationskennung")
    return int(match[1]), int(match[2])


def entry_page(identifier):
    target = f"./snapshots/{identifier}/index.html"
    return (
        f"<!doctype html>\n<!-- PLAN-WEB {identifier} -->\n"
        '<html lang="de"><head><meta charset="utf-8"><title>Picross · Rätselplanung</title>'
        f'<meta http-equiv="refresh" content="0; url={target}"></head>'
        f'<body><a href="{target}">Rätselplanung öffnen</a></body></html>\n'
    ).encode()


def active_identifier(path):
    if not path.exists():
        return None
    content = path.read_bytes()
    marker = re.search(rb"^<!-- PLAN-WEB ([0-9a-f-]+) -->$", content, re.MULTILINE)
    require(marker and content == entry_page(marker[1].decode()), "Ziel enthält eine fremde oder beschädigte Startseite")
    identifier = marker[1].decode()
    order(identifier)
    return identifier


def activate(root, archive, expected_sha, marker=None):
    import fcntl  # Nur der POSIX-Veröffentlichungshost benötigt Dateisperren.

    require(root.is_dir(), "Separates Veröffentlichungsziel fehlt")
    require(SHA256.fullmatch(expected_sha) and sha256(archive) == expected_sha, "ZIP-Übertragung ist unvollständig oder verändert")
    with tempfile.TemporaryDirectory(prefix=".plan-web-", dir=root) as temporary:
        stage = Path(temporary)
        bundle = stage / "snapshot"
        bundle.mkdir(mode=0o755)
        identifier = publication_id(extract(archive, bundle))
        bundle.chmod(0o755)
        for name in ("images", "grids"):
            if (bundle / name).exists():
                (bundle / name).chmod(0o755)
        pending = stage / "index.html"
        with pending.open("xb") as stream:
            stream.write(entry_page(identifier))
            stream.flush()
            os.fsync(stream.fileno())
        pending.chmod(0o644)
        with (root / ".plan-web.lock").open("a+b") as lock:
            deadline = time.monotonic() + 15
            while True:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    require(time.monotonic() < deadline, "Berichtssperre belegt")
                    time.sleep(.05)
            index = root / "index.html"
            previous = active_identifier(index)
            if previous != identifier:
                # A switch away from v3 also has to fence an outstanding write.
                versions = {decode((bundle / "report.json").read_bytes())["format"]}
                if previous:
                    versions.add(decode((root / "snapshots" / previous / "report.json").read_bytes())["format"])
                if REPORT_FORMAT in versions:
                    marker = marker or root.parent / ".plan-web-state" / "pending.json"
                    require(marker.is_file() and decode(marker.read_bytes()) ==
                            {"format": "picross-plan-web-pending-v1", "operation": None},
                            "Schreibmerker fehlt, ist beschädigt oder eine Aktion ist offen")
            if previous is not None:
                require(order(identifier) >= order(previous), "Ein jüngerer Lauf ist bereits aktiv")
                require(order(identifier) != order(previous) or identifier == previous, "Laufnummer ist bereits anders gebunden")
            snapshots = root / "snapshots"
            snapshots.mkdir(mode=0o755, exist_ok=True)
            snapshots.chmod(0o755)
            destination = snapshots / identifier
            if destination.exists():
                validate(destination)
                require((destination / MANIFEST).read_bytes() == (bundle / MANIFEST).read_bytes(),
                        "Publikationskennung ist bereits mit anderen Bytes belegt")
            else:
                bundle.rename(destination)
            if previous != identifier:
                # The public entry point only moves after the complete immutable directory is in place.
                os.replace(pending, index)
    return identifier


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--marker", type=Path, default=os.environ.get("PLAN_WEB_PENDING_FILE"))
    args = parser.parse_args()
    require(args.root.resolve() == args.root and args.root.is_dir(), "Ein absolutes, vorhandenes Ziel ohne Links ist erforderlich")
    with tempfile.TemporaryDirectory(prefix=".plan-web-upload-", dir=args.root) as temporary:
        incoming = Path(temporary) / "report.zip"
        with incoming.open("xb") as output:
            shutil.copyfileobj(sys.stdin.buffer, output)
        identifier = activate(args.root, incoming, args.sha256, args.marker)
    print(f"PLAN-WEB aktiviert: {identifier}")


if __name__ == "__main__":
    main()
