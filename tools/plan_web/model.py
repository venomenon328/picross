"""Read the registered inventory and validate the editorial planning data."""
import hashlib
from io import BytesIO
import json
from pathlib import PurePosixPath
import re

from tools.puzzle_production import catalog_io, catalog_profiles, catalog_rating, categories, puzzle_record

from . import publication, raster

IDEAS = "docs/production/MOTIF_IDEAS.md"
PLAN = "tools/plan_web/chapters.json"
WORKFLOW = ".github/workflows/plan-web.yml"
REPOSITORY = "https://github.com/venomenon328/picross"
ID = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
SHA256 = re.compile(r"[a-f0-9]{64}")
MODES = {"monochrom": "mono", "farbig": "color"}
RATINGS = {"passend", "denkbar"}
PLAN_FORMAT = "picross-plan-web-v2"
# Before KAMP-P: chapter-star groups instead of roles and miles, assessments without familiarity.
FORMER_PLAN_FORMAT = "picross-plan-web-v1"
ROLES = ("start", "junction", "way", "goal", "master")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, names, context):
    require(isinstance(value, dict) and value.keys() == set(names.split()), f"Felder: {context}")
    return value


def text(value, context):
    require(isinstance(value, str) and value and value == value.strip(), f"Text fehlt: {context}")
    return value


def count(value, upper, context, *, minimum=1):
    require(type(value) is int and minimum <= value <= upper, f"Ungültige Zahl: {context}")
    return value


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def puzzle_basis(row):
    """Editorial identity, independent of presentation and puzzle mechanics."""
    return digest(["puzzle-motif-v2", row["id"], row["name"], row["category"]])


def read_ref(root, ref, expected, limit):
    fields(ref, "file bytes sha256", expected)
    require(ref["file"] == expected, f"Fremde Referenz: {ref['file']} statt {expected}")
    count(ref["bytes"], limit, expected)
    raw = catalog_io.read(root, expected, limit)
    require(len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"],
            f"Dateibindung stimmt nicht: {expected}")
    return raw


def dimensions(width, height, identifier):
    return {"width": count(width, 100, identifier), "height": count(height, 100, identifier)}


def difficulty(value, identifier):
    require(value is not None, f"Fehlende Bewertung: {identifier}")
    try:
        projection = catalog_rating.project_rating(value["rating"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"Ungültige Bewertung: {identifier}: {error}") from error
    require(projection["level"] in {"L1", "L2", "L3", "L4", "L5"}, f"Ungültige Bewertung: {identifier}")
    return projection["level"]


def read_background(root, identifier, record, images):
    value = fields(record["background"], "status image_revision asset", identifier)
    status = value["status"]
    require(status in ("selected", "none", "standard"), f"Ungültiger Hintergrundstatus: {identifier}")
    if status != "selected":
        require(value["asset"] is None, f"Unerwartete Hintergrundquelle: {identifier}")
        return {"status": status, "file": None, "width": None, "height": None}
    name = f"{identifier}.png"
    raw = read_ref(root, value["asset"], f"game/art/backgrounds/{name}", publication.BACKGROUND_LIMIT)
    (width, height), _ = publication.background_png(BytesIO(raw), name)
    target = f"backgrounds/{name}"
    images[target] = raw
    return {"status": status, "file": target, "width": width, "height": height}


def read_inventory(root, category_ids, *, backgrounds=False):
    result = {}
    images = {}
    for identifier in sorted(puzzle_record.inventory(root)):
        record_path = puzzle_record.path(identifier)
        raw_record = catalog_io.read(root, record_path, puzzle_record.LIMIT)
        try:
            record = puzzle_record.decode(raw_record, identifier)
        except ValueError as error:
            raise ValueError(f"Ungültiger Rätselrecord {identifier}: {error}") from error
        level = difficulty(record["difficulty"], identifier)
        definition_path = record["definition"]["file"]
        require(PurePosixPath(definition_path).parent.as_posix() == "game/data/content"
                and definition_path.endswith(".json"), f"Ungültiger Definitionspfad: {identifier}")
        definition = catalog_io.json_bytes(read_ref(root, record["definition"], definition_path, 2 * 1024**2), 2 * 1024**2)
        require(definition["id"] == identifier and record["category_id"] in category_ids, f"Fremde Rätseldaten: {identifier}")
        require(type(record["visible"]) is bool and record["mode"] in MODES.values(), f"Sichtbarkeit oder Modus: {identifier}")
        # The campaign derives miles from the palette, the report from the mode.
        require((record["mode"] == "color") == (len(definition["palette"]) > 1), f"Modus und Palette widersprechen sich: {identifier}")
        profiles = [entry for entry in record["reveal"]["catalog"]["profiles"] if entry["profile"] == "catalog-ui100-v1"]
        require(len(profiles) == 1, f"Fehlendes oder mehrdeutiges Katalogprofil: {identifier}")
        preview_path = f"images/{identifier}.png"
        preview_ref = profiles[0]["asset"]
        preview = read_ref(root, preview_ref, f"game/art/catalog/{identifier}-ui100.png", 32 * 1024**2)
        catalog_profiles.validate_png(profiles[0], preview)
        images[preview_path] = preview
        size = dimensions(definition["width"], definition["height"], identifier)
        grid_path = f"grids/{identifier}.png"
        images[grid_path] = raster.render(definition, identifier, **size)
        row = {
            "id": identifier, "name": text(record["name"], identifier), "category": record["category_id"],
            "mode": record["mode"], **size,
            "visible": record["visible"], "difficulty": level,
            "preview": preview_path, "grid": grid_path, "source": record_path, "definition": definition_path,
        }
        row["basis"] = puzzle_basis(row)
        if backgrounds:
            row["background"] = read_background(root, identifier, record, images)
        result[identifier] = row
    return result, images


def read_candidates(root, category_ids):
    # The Markdown table is authoritative. A backslash can protect a pipe in a cell.
    result = {}
    category_id = None
    table = False
    for number, line in enumerate((root / IDEAS).read_text(encoding="utf-8").splitlines(), 1):
        context = f"{IDEAS}:{number}"
        if line.startswith("## "):
            category_id, table = None, False
        elif line.startswith("<!-- category:"):
            match = re.fullmatch(r"<!-- category: ([a-z0-9-]+) -->", line)
            require(match and match[1] in category_ids, f"Unbekannte Kategorie: {context}")
            category_id = match[1]
        elif line.startswith("|"):
            require(category_id and line.endswith("|"), f"Tabelle ohne Kategorie oder Abschluss: {context}")
            cells = [cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", line[1:-1])]
            if cells == ["ID", "Motiv", "Rastergröße", "Typ", "Zusätzlicher Motivhinweis"]:
                table = True
                continue
            if cells == ["---"] * 5:
                require(table, f"Tabellenkopf fehlt: {context}")
                continue
            require(table and len(cells) == 5, f"Ungültige Kandidatenzeile: {context}")
            identifier, name, size, mode, hint = cells
            require(identifier.startswith("idee-") and ID.fullmatch(identifier) and identifier not in result,
                    f"Ungültige oder doppelte Kandidaten-ID: {context}")
            match = re.fullmatch(r"([1-9][0-9]*) × ([1-9][0-9]*)", size)
            require(match and mode in MODES, f"Ungültige Maße oder Variante: {context}")
            row = {
                "id": identifier, "name": text(name, context), "category": category_id,
                "mode": MODES[mode], **dimensions(int(match[1]), int(match[2]), context),
                "hint": text(hint, context), "difficulty": None, "source": f"{IDEAS}#L{number}",
            }
            row["basis"] = digest([row[key] for key in ("name", "category", "hint", "width", "height", "mode")])
            result[identifier] = row
        elif table and line.strip():
            table = False
    require(result, f"Keine offizielle Kandidatentabelle gefunden: {IDEAS}")
    return result


def check_targets(value):
    targets = fields(value, "regular master roles miles", "Planungsziele")
    for group in ("regular", "master"):
        count(targets[group], 1000, group)
    roles = fields(targets["roles"], " ".join(ROLES), "Wegrollen")
    miles = fields(targets["miles"], "1 2 3", "Meilenziele")
    for group in (roles, miles):
        for key, number in group.items():
            count(number, 1000, f"Planungsziel {key}")
    require(roles["master"] == targets["master"] and sum(roles.values()) == targets["regular"] + targets["master"],
            "Wegrollen weichen von Zielen ab")
    require(sum(miles.values()) == sum(roles.values()), "Meilenziele weichen von Zielen ab")


def chapter_data(plan, *, former=False):
    """Chapter bindings. `former` reads a plan integrated before KAMP-P, whose retired targets no longer apply."""
    fields(plan, "format targets chapters produced", PLAN)
    require(plan["format"] == (FORMER_PLAN_FORMAT if former else PLAN_FORMAT), f"Unbekannte Version: {PLAN}")
    if not former:
        check_targets(plan["targets"])
    require(isinstance(plan["chapters"], list) and plan["chapters"], "Kapitel fehlen")
    chapters = {}
    for chapter in plan["chapters"]:
        fields(chapter, "id name kind scope", "Kapitel")
        identifier = text(chapter["id"], "Kapitel-ID")
        require(ID.fullmatch(identifier) and identifier not in chapters, f"Ungültige oder doppelte Kapitel-ID: {identifier}")
        text(chapter["name"], identifier)
        text(chapter["scope"], identifier)
        require(chapter["kind"] in ("geographic", "bonus"), f"Unbekannte Kapitelart: {identifier}")
        chapters[identifier] = digest(chapter)
    return chapters


def assessment(value, identifier, motif_basis, chapters, *, former=False):
    names = "basis chapter_basis outcome note matches preferred"
    fields(value, names if former else names + " familiarity", identifier)
    familiarity = value.get("familiarity")
    require(familiarity in publication.FAMILIARITY, f"Bekanntheit: {identifier}")
    require(isinstance(value["basis"], str) and SHA256.fullmatch(value["basis"]), f"Motivbindung: {identifier}")
    require(value["outcome"] in ("assessed", "unresolved", "no_fit"), f"Redaktionsstatus: {identifier}")
    if value["outcome"] == "assessed":
        require(value["note"] is None, f"Begründungen stehen je Kapitel: {identifier}")
    else:
        text(value["note"], identifier)
    require(isinstance(value["matches"], list), f"Kapitelbeziehungen: {identifier}")
    refs = set()
    for match in value["matches"]:
        fields(match, "chapter strength reason", identifier)
        chapter = match["chapter"]
        require(isinstance(chapter, str) and chapter in chapters and chapter not in refs,
                f"Unbekanntes oder doppeltes Kapitel bei {identifier}: {chapter}")
        require(match["strength"] in RATINGS, f"Eignungsstufe: {identifier}")
        text(match["reason"], identifier)
        refs.add(chapter)
    require(bool(refs) == (value["outcome"] == "assessed"), f"Status und Kapitelbeziehungen widersprechen sich: {identifier}")
    current = {key: chapters[key] for key in refs} if refs else {"all": digest(chapters)}
    bindings = value["chapter_basis"]
    require(isinstance(bindings, dict) and bindings.keys() == current.keys()
            and all(isinstance(item, str) and SHA256.fullmatch(item) for item in bindings.values()),
            f"Kapitelbindung: {identifier}")
    status = value["outcome"] if value["basis"] == motif_basis and bindings == current else "stale"
    return {key: value[key] for key in ("note", "matches")} | {"status": status, "familiarity": familiarity}


def annotate(rows, assessments, chapters, kind):
    require(isinstance(assessments, dict), f"Beurteilungsmap fehlt: {kind}")
    extra = assessments.keys() - rows.keys()
    require(not extra, f"Unbekannte Kennungen in {kind}: {', '.join(sorted(extra))}")
    for identifier, row in rows.items():
        row["assessment"] = (assessment(assessments[identifier], identifier, row["basis"], chapters)
                             if identifier in assessments
                             else {"status": "unreviewed", "note": None, "matches": [], "familiarity": None})


def link_produced(puzzles, candidates, links):
    require(isinstance(links, dict), "Verknüpfungen müssen nach Kandidaten-ID geführt werden")
    require(not links.keys() - candidates.keys(), "Verknüpfung enthält unbekannte Kandidaten-ID")
    for identifier, row in candidates.items():
        row["produced"] = None
        if identifier in links:
            link = fields(links[identifier], "puzzle_id reason candidate_basis puzzle_basis", identifier)
            require(link["puzzle_id"] in puzzles, f"Verknüpfung zu unbekanntem Rätsel: {identifier}")
            text(link["reason"], identifier)
            for key in ("candidate_basis", "puzzle_basis"):
                require(isinstance(link[key], str) and SHA256.fullmatch(link[key]), f"Verknüpfungsbindung: {identifier}")
            puzzle = puzzles[link["puzzle_id"]]
            row["produced"] = {
                "id": puzzle["id"], "name": puzzle["name"], "reason": link["reason"],
                "stale": (row["basis"], puzzle["basis"]) != (link["candidate_basis"], link["puzzle_basis"]),
            }


def inputs(root, *, backgrounds=False):
    category_list = categories.ordered(categories.load(root / categories.PATH))
    ids = {category["id"] for category in category_list}
    puzzles, images = read_inventory(root, ids, backgrounds=backgrounds)
    return category_list, puzzles, read_candidates(root, ids), images


def read_plan(root):
    limit = 32 * 1024**2
    return catalog_io.json_bytes(catalog_io.read(root, PLAN, limit), limit)


def read_assessments(root, kind):
    limit = 32 * 1024**2
    return catalog_io.json_bytes(catalog_io.read(root, f"tools/plan_web/{kind}.json", limit), limit)


def compile_data(root):
    category_list, puzzles, candidates, images = inputs(root, backgrounds=True)
    plan = read_plan(root)
    chap = chapter_data(plan)
    annotate(puzzles, read_assessments(root, "puzzles"), chap, "puzzles")
    annotate(candidates, read_assessments(root, "candidates"), chap, "candidates")
    link_produced(puzzles, candidates, plan["produced"])
    for row in [*puzzles.values(), *candidates.values()]:
        del row["basis"]
    return {
        "categories": category_list, "chapters": plan["chapters"], "targets": plan["targets"],
        "puzzles": list(puzzles.values()), "candidates": list(candidates.values()),
    }, images
