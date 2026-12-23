"""Build or inspect the Picross planning report."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tarfile
import tempfile
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

from tools import campaign_data
from . import model, publication

SOURCE_PATHS = (
    "content/categories.json", "content/puzzles", "game/data/content", "game/art/catalog",
    model.IDEAS, "tools/plan_web",
)
BACKGROUND_SOURCE = "game/art/backgrounds"
DEFAULT_BASE = "https://picross.venomenon.de/planung/"


def base_url(value):
    if not value:
        return None
    url = urlsplit(value)
    model.require(url.scheme in ("https", "http") and url.hostname and not url.username
                  and not url.password and not url.query and not url.fragment,
                  "Bereitstellungsziel muss eine HTTP(S)-URL ohne Anmeldung, Query oder Fragment sein")
    return value.rstrip("/") + "/"


def metadata(commit, kind, base):
    run_id = os.environ.get("GITHUB_RUN_ID")
    if run_id is not None:
        model.require(run_id.isascii() and run_id.isdecimal() and int(run_id) > 0, "Ungültige GitHub-Lauf-ID")
    result = {
        "commit": commit, "kind": kind, "baseUrl": base_url(base),
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runUrl": f"{model.REPOSITORY}/actions/runs/{run_id}" if run_id else None,
        "sourceUrl": f"{model.REPOSITORY}/commit/{commit}", "commitUrl": f"{model.REPOSITORY}/blob/{commit}",
    }
    if kind == "main":
        model.require(os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
                      and os.environ.get("GITHUB_REF") == "refs/heads/main"
                      and os.environ.get("GITHUB_SHA") == commit and run_id is not None,
                      "Veröffentlichbarer Snapshot erfordert einen manuellen Lauf am gebundenen Main-Commit")
        result["runNumber"] = model.count(int(os.environ["GITHUB_RUN_NUMBER"]), 10**12, "Laufnummer")
        result["runAttempt"] = model.count(int(os.environ["GITHUB_RUN_ATTEMPT"]), 10**12, "Versuch")
    return result


def chapter_images(source, chapters):
    parent = source / "tools/plan_web"
    folder = parent / publication.CHAPTER_IMAGE_DIR
    expected = publication.chapter_image_names(chapters)
    model.require(folder.is_dir() and not folder.is_symlink(),
                  "Quellordner der Kapitelbilder fehlt oder ist verknüpft")
    files = {path.relative_to(parent).as_posix(): path for path in folder.iterdir()}
    model.require(files.keys() == expected, "Kapitelbilder fehlen oder enthalten fremde Dateien")
    images = {}
    for name, path in files.items():
        info = path.lstat()
        model.require(stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 1024
                      and 0 < info.st_size <= publication.CHAPTER_IMAGE_LIMIT, f"Ungültige Kapitelbildquelle: {name}")
        images[name] = path.read_bytes()
    return images


def campaign_rules():
    """The campaign's own mile rule and gates. The browser applies them, no puzzle stores its miles."""
    return {
        "miles": {level: {mode: campaign_data.derive_miles(level, mode == "color") for mode in model.MODES.values()}
                  for level in campaign_data.MILES},
        "gates": campaign_data.START["gates"],
    }


def build(source, destination, snapshot):
    data, images = model.compile_data(source)
    images.update(chapter_images(source, data["chapters"]))
    destination.mkdir()
    for path in sorted(publication.STATIC - {"report.json"}):
        shutil.copyfile(source / "tools/plan_web/site" / path, destination / path)
    (destination / "report.json").write_bytes(publication.encode(
        data | {"format": publication.REPORT_FORMAT, "snapshot": snapshot, "campaign": campaign_rules()}))
    for name, raw in images.items():
        path = destination / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(raw)
    (destination / publication.MANIFEST).write_bytes(publication.encode(publication.manifest_for(destination, snapshot)))
    publication.validate(destination)
    return data


def write_bundle(source, destination, snapshot):
    destination = destination.absolute()
    model.require(not destination.exists(), f"Ausgabe existiert: {destination}")
    if destination.suffix == ".zip":
        with tempfile.TemporaryDirectory(prefix=".plan-web-", dir=destination.parent) as temporary:
            stage = Path(temporary)
            bundle = stage / "bundle"
            data = build(source, bundle, snapshot)
            archive = stage / "snapshot.zip"
            with ZipFile(archive, "x", ZIP_DEFLATED) as output:
                for path in sorted(bundle.rglob("*")):
                    if path.is_file():
                        output.write(path, path.relative_to(bundle).as_posix())
            publication.extract(archive, stage / "verified")
            os.link(archive, destination)
        print(f"{destination.name}: {destination.stat().st_size} Bytes · SHA-256 {publication.sha256(destination)}")
    else:
        with tempfile.TemporaryDirectory(prefix=".plan-web-", dir=destination.parent) as temporary:
            bundle = Path(temporary) / "bundle"
            data = build(source, bundle, snapshot)
            bundle.rename(destination)
    for name in ("puzzles", "candidates"):
        rows = data[name]
        statuses = dict(Counter(row["assessment"]["status"] for row in rows))
        print(f"{name}: {len(rows)} · {json.dumps(statuses, sort_keys=True)}")
    print(f"Quelle: {snapshot['commit']}")


def build_commit(commit, output, kind, base):
    model.require(publication.SHA.fullmatch(commit), "Ein vollständiger Git-Commit ist erforderlich")
    checked = subprocess.check_output(["git", "rev-parse", "--verify", f"{commit}^{{commit}}"], text=True).strip()
    model.require(checked == commit, "Quellstand muss ein Commit sein")
    with tempfile.TemporaryDirectory(prefix=".plan-web-source-", dir=output.absolute().parent) as temporary:
        root = Path(temporary)
        # git archive reads the tracked commit, even if the checkout is a PR test merge or has local edits.
        background_tree = subprocess.check_output(["git", "ls-tree", "-d", commit, "--", BACKGROUND_SOURCE])
        paths = (*SOURCE_PATHS, BACKGROUND_SOURCE) if background_tree else SOURCE_PATHS
        with subprocess.Popen(["git", "archive", "--format=tar", commit, "--", *paths], stdout=subprocess.PIPE) as archive:
            with archive.stdout:
                with tarfile.open(fileobj=archive.stdout, mode="r|") as document:
                    document.extractall(root, filter="data")
                # The tar reader may stop before Git finishes writing the final padded block.
                with open(os.devnull, "wb") as discard:
                    shutil.copyfileobj(archive.stdout, discard)
            if archive.wait() != 0:
                raise RuntimeError("Quellcommit konnte nicht vollständig gelesen werden")
        write_bundle(root, output, metadata(commit, kind, base))


def basis(root):
    _, puzzles, candidates, _ = model.inputs(root)
    plan = model.read_plan(root)
    chapters = model.chapter_data(plan)
    value = {"chapters": chapters, "all": model.digest(chapters), "puzzles": puzzles, "candidates": candidates}
    print(json.dumps(value, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    local = sub.add_parser("basis", help="Aktuelle Motive und redaktionelle Bindungen aus dem Arbeitsbaum ausgeben")
    local.add_argument("--root", type=Path, default=Path.cwd())
    generator = sub.add_parser("build", help="Snapshot aus einem Git-Commit erzeugen")
    generator.add_argument("--commit", required=True)
    generator.add_argument("--output", type=Path, required=True, help="Neuer Ordner oder .zip-Datei")
    generator.add_argument("--kind", choices=("preview", "main"), default="preview")
    generator.add_argument("--base-url", default=None)
    args = parser.parse_args()
    if args.command == "basis":
        basis(args.root.absolute())
    else:
        base = args.base_url or (DEFAULT_BASE if args.kind == "main" else None)
        build_commit(args.commit, args.output, args.kind, base)


if __name__ == "__main__":
    main()
