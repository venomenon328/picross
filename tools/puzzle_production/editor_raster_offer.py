"""PE-PFLEGE-C (#1115): raster suggestions for an integrated puzzle, without a model.

The deterministic sweep of #1054/#1105 rasterizes the current (or a newly imported)
reveal image with the puzzle's fixed palette in a small size corridor around the
current raster. Cleaned variants merge stray cells and inner holes. Only rasters with
an independently verified complete deduction proof are offered; taking one over goes
through the regular editor raster plan, which proves and rates it again.
"""
from time import monotonic

from . import catalog_io as io, editor_raster as raster, images, raster_sweep as sweep
from .authoring_package import require
from .contract import Budget
from .editor_change import Inputs, checksum, operation, parsed_definition, selected, token
from .image_normalization import normalize_bytes
from .reveal_source import IMAGE_LIMIT
from .solver import solve
from .verifier import verify

FORMAT = "picross-pe-raster-offer-v1"
COUNT = 8
SECONDS = 90
MINIMUM = 5


def axis(size):
    """Around the current size: down to two thirds (simpler), up to two more lines."""
    return {"kind": "approximate", "target": size, "minimum": max(1, min(size, max(MINIMUM, size * 2 // 3))),
            "maximum": min(50, size + 2)}


def corridor(definition, mode):
    colors = len(definition["palette"])
    return {"format": "picross-raster-parameters-v2", "mode": mode, "methods": ["area"], "source_crop": None,
            "constraints": {"width": axis(definition["width"]), "height": axis(definition["height"]),
                            "foreground_colors": ({"kind": "exact", "target": 1, "minimum": None, "maximum": None}
                                                  if mode == "mono" else
                                                  {"kind": "approximate", "target": colors, "minimum": 2,
                                                   "maximum": colors})},
            "derivation": {"cell_edits": True, "protected_features": []}}


def template(definition, mode, image):
    ids = {row["id"]: "ink" if mode == "mono" else "c%d" % row["id"] for row in definition["palette"]}
    palette = [{"id": ids[row["id"]], "rgb": "#" + row["color"].lower()} for row in definition["palette"]]
    return {"background": "#%02x%02x%02x" % sweep.border_color(image), "alpha_below": 128, "mode": mode,
            "palette": palette}, {name: key for key, name in ids.items()}


def label(row, colors, total):
    parts = ["%d × %d" % (row["width"], row["height"]),
             "bereinigt (Stufe %d)" % row["clean"] if row["clean"] else "originalgetreu"]
    if total > 1:
        parts.append("%d von %d Farben" % (colors, total))
    parts.append("ohne Einzelzellen" if not row["specks"] else
                 "1 Einzelzelle" if row["specks"] == 1 else "%d Einzelzellen" % row["specks"])
    return " · ".join(parts)


def certified(definition):
    puzzle = parsed_definition(raster.encoded(definition))[1]
    proof = solve(puzzle, Budget())
    if not verify(puzzle, proof, Budget())["certified"]:
        return False
    raster.check_end(definition, proof)
    return True


@operation
def offer(root, identifier, expected, reveal=None, *, count=COUNT, seconds=SECONDS):
    """Certified raster suggestions. ``reveal`` are checked PNG bytes of a new reveal import."""
    started = monotonic()
    inputs = Inputs(root)
    _, cats, runtime = inputs.indices()
    require(expected == token(inputs.raw), "Catalog changed; reload")
    record, _ = selected(inputs, cats, runtime, identifier)
    raw = inputs.read(record["definition"]["file"], 2*1024*1024)
    definition = io.json_bytes(raw, 2*1024*1024)
    source = "current" if reveal is None else "import"
    if reveal is None:
        reveal = inputs.read(record["reveal"]["asset"]["file"], IMAGE_LIMIT)
        require(checksum(reveal) == record["reveal"]["asset"]["sha256"], "Reveal differs from its record")
    image = normalize_bytes(reveal, max_bytes=IMAGE_LIMIT, max_axis=8192, max_pixels=8_000_000)[0].convert("RGBA")
    design, back = template(definition, record["mode"], image)
    screening = sweep.screen(image, design, corridor(definition, record["mode"]), deadline=started + seconds)
    offers, rejected = [], 0
    for row in sweep.choose(screening["ranked"]):
        if len(offers) == count or row["status"] != "solved":
            break
        matrix = [[0 if value == "empty" else back[value] for value in line] for line in row["matrix"]]
        if matrix == definition["solution"]:
            continue
        candidate = raster.definition(definition, matrix)
        if not certified(candidate):
            rejected += 1
            continue
        colors = len({value for line in matrix for value in line} - {0})
        offers.append({"text": "\n".join(" ".join(map(str, line)) for line in matrix),
                       "width": row["width"], "height": row["height"], "clean": row["clean"],
                       "specks": row["specks"], "colors": colors, "score": row["score"],
                       "label": label(row, colors, len(definition["palette"]))})
    return {"format": FORMAT, "definition_sha256": checksum(raw), "source": source,
            "screened": screening["screened"], "solved": screening["solved"], "rejected": rejected,
            "seconds": round(monotonic() - started, 1), "candidates": offers}
