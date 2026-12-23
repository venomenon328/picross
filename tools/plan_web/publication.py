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
import stat
import struct
import sys
import tempfile
import time
import zlib
from zipfile import ZipFile

FORMAT = "picross-plan-web-bundle-v1"
LEGACY_REPORT_FORMAT = "picross-plan-web-report-v1"
V2_REPORT_FORMAT = "picross-plan-web-report-v2"
V3_REPORT_FORMAT = "picross-plan-web-report-v3"
V4_REPORT_FORMAT = "picross-plan-web-report-v4"
V5_REPORT_FORMAT = "picross-plan-web-report-v5"
REPORT_FORMAT = "picross-plan-web-report-v6"
ILLUSTRATED_REPORT_FORMATS = frozenset({V5_REPORT_FORMAT, REPORT_FORMAT})
BACKGROUND_REPORT_FORMATS = ILLUSTRATED_REPORT_FORMATS | {V4_REPORT_FORMAT}
WRITABLE_REPORT_FORMATS = BACKGROUND_REPORT_FORMATS | {V3_REPORT_FORMAT}
REPORT_FORMATS = WRITABLE_REPORT_FORMATS | {LEGACY_REPORT_FORMAT, V2_REPORT_FORMAT}
SHA = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
SNAPSHOT = re.compile(r"([1-9][0-9]*)-([1-9][0-9]*)-([0-9a-f]{40})")
STATIC = {"index.html", "style.css", "app.mjs", "report.mjs", "report.json"}
IMAGE = re.compile(r"(?:images|grids|backgrounds)/pz-[a-z0-9][a-z0-9-]{0,59}\.png")
CHAPTER_IMAGE_DIR = "chapter-images"
CHAPTER_ID = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
CHAPTER_IMAGE = re.compile(r"chapter-images/[a-z][a-z0-9-]{0,63}\.png")
CHAPTER_IMAGE_LIMIT = 1024**2
CHAPTER_IMAGE_SIZE = 256
FAMILIARITY = ("familiar", "rare", None)
MANIFEST = "manifest.json"
GRID_CELL_PIXELS = 8
BACKGROUND_LIMIT = 32 * 1024**2
BACKGROUND_SIZES = {(2304, 576), (2304, 768)}
PNG_DEPTHS = {0: {1, 2, 4, 8}, 2: {8}, 3: {1, 2, 4, 8}, 4: {8}, 6: {8}}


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


def background_png(stream, name):
    """Check HG31 framing and hash the same bytes in one pass, without decoding pixels."""
    def profile(width, height, depth, color, interlace):
        return ((width, height) in BACKGROUND_SIZES and depth in PNG_DEPTHS.get(color, ())
                and interlace in (0, 1) and (height == 576 or (depth, color) == (8, 6)))

    return checked_png(stream, f"Ungültiges Hintergrund-PNG: {name}", BACKGROUND_LIMIT, profile)


def chapter_png(stream, name):
    def profile(width, height, depth, color, interlace):
        return (width, height, depth, color, interlace) == (CHAPTER_IMAGE_SIZE, CHAPTER_IMAGE_SIZE, 8, 6, 0)

    return checked_png(stream, f"Ungültiges Kapitel-PNG: {name}", CHAPTER_IMAGE_LIMIT, profile)[1]


def checked_png(stream, message, limit, profile):
    digest = hashlib.sha256()
    size = 0

    def read(length):
        nonlocal size
        require(size + length <= limit, message)
        data = stream.read(length)
        require(len(data) == length, message)
        size += length
        digest.update(data)
        return data

    require(read(16) == b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR", message)
    header = read(13)
    width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", header)
    require(compression == filtering == 0 and profile(width, height, depth, color, interlace), message)
    require(read(4) == struct.pack(">I", zlib.crc32(header, zlib.crc32(b"IHDR"))), message)
    palette = 0
    transparency = False
    image_bytes = 0
    seen_idat = False
    previous = None
    while previous != b"IEND":
        length, tag = struct.unpack(">I4s", read(8))
        require(re.fullmatch(rb"[A-Za-z]{2}[A-Z][A-Za-z]", tag), message)
        if tag == b"PLTE":
            require(not palette and not transparency and not seen_idat and color not in (0, 4)
                    and 0 < length <= 768 and length % 3 == 0, message)
            palette = length // 3
            require(color != 3 or palette <= 2**depth, message)
        elif tag == b"tRNS":
            require(not transparency and not seen_idat
                    and (color == 0 and length == 2 or color == 2 and length == 6
                         or color == 3 and 0 < length <= palette), message)
            transparency = True
        elif tag == b"IDAT":
            require((not seen_idat or previous == b"IDAT") and (color != 3 or palette), message)
            seen_idat = True
            image_bytes += length
        elif tag == b"IEND":
            require(image_bytes and length == 0, message)
        else:
            require(tag[:1].islower(), message)  # Unknown critical chunks are invalid.
        crc = zlib.crc32(tag)
        while length:
            block = read(min(length, 65536))
            length -= len(block)
            crc = zlib.crc32(block, crc)
        require(read(4) == struct.pack(">I", crc), message)
        previous = tag
    require(not stream.read(1), message)
    return (width, height), {"bytes": size, "sha256": digest.hexdigest()}


def chapter_image_names(chapters):
    require(isinstance(chapters, list) and chapters, "Kapitel für Illustrationen fehlen")
    names = set()
    for chapter in chapters:
        identifier = chapter.get("id") if isinstance(chapter, dict) else None
        require(isinstance(identifier, str) and len(identifier) <= 64 and CHAPTER_ID.fullmatch(identifier),
                "Ungültige Kapitel-ID für Illustration")
        name = f"{CHAPTER_IMAGE_DIR}/{identifier}.png"
        require(name not in names, f"Doppelte Kapitel-ID für Illustration: {identifier}")
        names.add(name)
    return names


def chapter_resources(report, names):
    resources = {name for name in names if CHAPTER_IMAGE.fullmatch(name)}
    if report["format"] not in ILLUSTRATED_REPORT_FORMATS:
        require(not resources, "Kapitelbilder benötigen v5")
    else:
        require(resources == chapter_image_names(report.get("chapters")),
                "Kapitelbilder sind nicht vollständig an den Bericht gebunden")
    return resources


def background_resources(report, names):
    if report["format"] not in BACKGROUND_REPORT_FORMATS:
        require(not any(name.startswith("backgrounds/") for name in names), "Hintergründe benötigen v4")
        return {}
    require(all("background" not in row for row in report["candidates"]), "Ideen haben keine Hintergrundressource")
    resources = {}
    for row in report["puzzles"]:
        identifier = row["id"]
        background = row.get("background")
        require(isinstance(background, dict) and background.keys() == {"status", "file", "width", "height"},
                f"Ungültige Hintergrundfelder: {identifier}")
        if background["status"] == "selected":
            name = f"backgrounds/{identifier}.png"
            size = background["width"], background["height"]
            require(background["file"] == name and name in names and name not in resources
                    and all(type(edge) is int for edge in size) and size in BACKGROUND_SIZES,
                    f"Ungültige Hintergrundreferenz: {identifier}")
            resources[name] = size
        else:
            require(background["status"] in ("none", "standard")
                    and all(background[key] is None for key in ("file", "width", "height")),
                    f"Ungültiger Hintergrundstatus: {identifier}")
    require(set(resources) == {name for name in names if name.startswith("backgrounds/")},
            "Hintergrundbilder sind nicht vollständig an den Bericht gebunden")
    return resources


def validate(source, *, with_report=False):
    require(not source.is_symlink(), "Ungültiger Paketordner")
    manifest_info = (source / MANIFEST).lstat()
    require(stat.S_ISREG(manifest_info.st_mode)
            and not getattr(manifest_info, "st_file_attributes", 0) & 1024,
            "Manifest ist keine reguläre Datei")
    manifest_bytes = (source / MANIFEST).read_bytes()
    manifest = decode(manifest_bytes)
    require(manifest.keys() == {"format", "snapshot", "files"} and manifest["format"] == FORMAT, "Unbekanntes Paketformat")
    names = set(manifest["files"])
    require(STATIC <= names and all(name in STATIC or IMAGE.fullmatch(name) or CHAPTER_IMAGE.fullmatch(name)
                                   for name in names), "Paketdateien stimmen nicht")
    actual = set()
    directories = {name.split("/")[0] for name in names if "/" in name}
    for path in source.rglob("*"):
        info = path.lstat()
        name = path.relative_to(source).as_posix()
        require(not getattr(info, "st_file_attributes", 0) & 1024, f"Verknüpfte Paketdatei: {name}")
        if stat.S_ISDIR(info.st_mode):
            require(name in directories, f"Unerwarteter Paketordner: {name}")
        else:
            require(stat.S_ISREG(info.st_mode), f"Keine reguläre Paketdatei: {name}")
            actual.add(name)
    require(names | {MANIFEST} == actual, "Fehlende oder zusätzliche Paketdateien")
    report_bytes = (source / "report.json").read_bytes()
    report = decode(report_bytes)
    snapshot = manifest["snapshot"]
    require(report["format"] in REPORT_FORMATS and report["snapshot"] == snapshot,
            "Bericht und Manifest stammen aus unterschiedlichen Läufen")
    backgrounds = background_resources(report, names)
    illustrations = chapter_resources(report, names)
    for name in names:
        ref, path = manifest["files"][name], source / name
        if name == "report.json":
            actual_ref = {"bytes": len(report_bytes), "sha256": hashlib.sha256(report_bytes).hexdigest()}
        elif name in backgrounds:
            with path.open("rb") as stream:
                size, actual_ref = background_png(stream, name)
            require(size == backgrounds[name], f"Hintergrundmaße stimmen nicht: {name}")
        elif name in illustrations:
            with path.open("rb") as stream:
                actual_ref = chapter_png(stream, name)
        else:
            actual_ref = {"bytes": path.stat().st_size, "sha256": sha256(path)}
        require(ref == actual_ref, f"Dateibindung: {name}")
    require(isinstance(snapshot["commit"], str) and SHA.fullmatch(snapshot["commit"]), "Ungültiger Quellcommit")
    generated = datetime.fromisoformat(snapshot["generatedAt"])
    require(generated.utcoffset() is not None, "Erzeugungszeit ohne Zeitzone")
    if report["format"] in WRITABLE_REPORT_FORMATS:
        keys = {"status", "note", "matches"} | ({"familiarity"} if report["format"] == REPORT_FORMAT else set())
        for row in [*report["puzzles"], *report["candidates"]]:
            require(set(row["assessment"]) == keys and row["assessment"].get("familiarity") in FAMILIARITY,
                    "Ungültige Beurteilung")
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
    require(len(previews) == len(set(previews)) and set(previews) == names - STATIC - backgrounds.keys() - illustrations,
            "Vorschaubilder sind nicht vollständig an den Bericht gebunden")
    if with_report:
        return snapshot, report, hashlib.sha256(manifest_bytes).hexdigest()
    return snapshot


def extract(archive, destination):
    with ZipFile(archive) as source:
        entries = source.infolist()
        names = [entry.filename for entry in entries]
        require(len(names) == len(set(names)) and all(name in STATIC or name == MANIFEST or IMAGE.fullmatch(name)
                                                    or CHAPTER_IMAGE.fullmatch(name) for name in names),
                "Unerwartete Archiveinträge")
        require(all(stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
                    and not entry.external_attr & 0x10 for entry in entries), "Keine reguläre Archivdatei")
        destination.mkdir(exist_ok=True)
        require(not destination.is_symlink(), "Ungültiges Archivziel")
        destination.chmod(0o755)
        for entry in entries:
            target = destination / entry.filename
            target.parent.mkdir(exist_ok=True)
            require(not target.parent.is_symlink(), "Ungültiger Archivordner")
            target.parent.chmod(0o755)
            require(not entry.filename.startswith("backgrounds/") or 0 < entry.file_size <= BACKGROUND_LIMIT,
                    f"Ungültige Hintergrundgröße: {entry.filename}")
            require(not CHAPTER_IMAGE.fullmatch(entry.filename) or 0 < entry.file_size <= CHAPTER_IMAGE_LIMIT,
                    f"Ungültige Kapitelbildgröße: {entry.filename}")
            with source.open(entry) as stream, target.open("xb") as output:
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
                # Fence an outstanding write on either side of a snapshot switch.
                versions = {decode((bundle / "report.json").read_bytes())["format"]}
                if previous:
                    versions.add(decode((root / "snapshots" / previous / "report.json").read_bytes())["format"])
                if versions & WRITABLE_REPORT_FORMATS:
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
