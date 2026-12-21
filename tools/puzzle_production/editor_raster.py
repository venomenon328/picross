"""Current raster parsing, clues and independent proof-end validation."""
from copy import deepcopy

from pathlib import Path

import re

from .authoring_package import require, relative, sha

from .contract import canonical_bytes, digest, exact_keys, integer, Budget, load_json

from . import catalog_io as io, catalog_rating as rating, catalog_background as bg

from . import editor_image_source as images, reveal_source as reveal

def encoded(value):
    return canonical_bytes(value) + b"\n"

def parse(text, palette):
    require(isinstance(text, str) and len(text.encode("utf-8")) <= 65536, "Rastertext exceeds 64 KiB")
    text = text.replace("\r\n", "\n")
    lines = text.split("\n")
    if lines and lines[-1] == "": lines.pop()
    require(lines, "Zeile 1, Spalte 1: Raster fehlt")
    allowed = {0, *(row["id"] for row in palette)}
    matrix = []
    for y, line in enumerate(lines, 1):
        require(y <= 50, f"Zeile {y}, Spalte 1: höchstens 50 Rasterzeilen")
        tokens = line.split()
        require(tokens, f"Zeile {y}, Spalte 1: leere Rasterzeile")
        row = []
        for x, token in enumerate(tokens, 1):
            location = f"Zeile {y}, Spalte {x}: "
            require(x <= 50, location + "höchstens 50 Zellen je Zeile")
            require(re.fullmatch(r"[0-9]+", token), location + "nichtnegative Ganzzahl erwartet")
            normalized = token.lstrip("0") or "0"
            require(len(normalized) == 1, location + "unbekannte Palette-ID")
            value = int(normalized)
            require(value in allowed, location + "unbekannte Palette-ID")
            row.append(value)
        if matrix:
            require(len(row) == len(matrix[0]), f"Zeile {y}, Spalte {min(len(row),len(matrix[0]))+1}: abweichende Zeilenbreite")
        matrix.append(row)
    return matrix

def clues(line):
    result, previous = [], 0
    for color in line:
        if color:
            if color == previous: result[-1]["length"] += 1
            else: result.append({"length": 1, "color": color})
        previous = color
    return result

def definition(previous, matrix, *, palette=None):
    value = deepcopy(previous)
    value.update(width=len(matrix[0]), height=len(matrix), solution=matrix,
                 rows=[clues(row) for row in matrix], columns=[clues(row) for row in zip(*matrix)])
    if palette is not None:
        value["palette"] = palette
    if previous["solution"] != matrix or len(previous["palette"]) != len(value["palette"]):
        value["revision"] = integer(previous["revision"]+1, 1, 1000000, "new runtime revision")
    rating.definition(encoded(value))
    return value

def check_end(definition, proof):
    expected = [[["empty" if value == 0 else "c"+str(value)] for value in row] for row in definition["solution"]]
    require(proof.get("status") == "solved" and proof.get("final_domains") == expected,
            "Independently checked proof end differs from selected matrix")


def recolor(previous, updates):
    from .palette_quality import RGB
    require(isinstance(updates, list) and 1 <= len(updates) <= 8, "Expected 1..8 RGB updates")
    result = deepcopy(previous)
    colors = {item["id"]: item for item in result["palette"]}
    seen = set()
    for change in updates:
        exact_keys(change, {"id", "from", "to"})
        key = integer(change["id"], 1, 8, "palette ID")
        require(key in colors and key not in seen, f"Unknown or duplicate palette ID {key}")
        seen.add(key)
        for field in ("from", "to"):
            require(isinstance(change[field], str) and RGB.fullmatch(change[field]),
                    f"ID {key}: expected opaque #rrggbb")
        old = "#" + colors[key]["color"].lower()
        require(old == change["from"].lower(), f"ID {key}: previous RGB differs")
        if old != change["to"].lower():
            colors[key]["color"] = change["to"][1:].lower()
    return result


def palette_view(data, raw, changed, *, candidate=None):
    from .palette_quality import assess
    matrix = [["c"+str(i) if i else "empty" for i in row] for row in data["solution"]]
    colors = [{"id": "c"+str(c["id"]), "rgb": "#"+c["color"]} for c in data["palette"]]
    identity = {"id": candidate or data["id"], "revision": data["revision"], "source_id": "pw" if candidate else "runtime",
                "normalized_sha256": io.checksum(raw)}
    return {"definition": data, "assessment": assess(matrix, colors, identity),
            "affected_cells": [[y, x] for y, row in enumerate(data["solution"], 1)
                               for x, key in enumerate(row, 1) if key in changed],
            "save": "preserved", "visual_review": "not_checked"}


def palette_target(previous, request):
    """Resolve all references once, from source cells into final numeric IDs."""
    from .palette_quality import RGB
    colors = request["colors"]
    require(isinstance(colors, list) and 1 <= len(colors) <= 8, "Expected 1..8 target colors")
    for key, rgb in enumerate(colors, 1):
        require(isinstance(rgb, str) and RGB.fullmatch(rgb), f"ID {key}: expected opaque #rrggbb")
    count = len(colors)
    height, width = previous["height"], previous["width"]
    mapping, cells, matrix = (request[k] for k in ("mapping", "cells", "matrix"))
    if matrix is None:
        require(isinstance(mapping, list) and len(mapping) == len(previous["palette"]),
                "Map every source ID to a target ID or explicit 0")
        targets = [0] + [integer(i, 0, count, f"Target for ID {k}") for k, i in enumerate(mapping, 1)]
        matrix = [[targets[i] for i in row] for row in previous["solution"]]
        require(isinstance(cells, list) and len(cells) <= width * height, "Invalid cell list")
        seen = set()
        for cell in cells:
            exact_keys(cell, {"row", "column", "id"})
            y = integer(cell["row"], 1, height, "row")
            x = integer(cell["column"], 1, width, f"Row {y}, column")
            require((y, x) not in seen, f"Duplicate cell {y}/{x}")
            seen.add((y, x))
            matrix[y-1][x-1] = integer(cell["id"], 0, count, f"Cell {y}/{x} ID")
    else:
        require(mapping is None and cells is None, "A complete matrix excludes mapping and cells")
        require(isinstance(matrix, list) and len(matrix) == height, "Wrong matrix height")
        for y, row in enumerate(matrix, 1):
            require(isinstance(row, list) and len(row) == width, f"Row {y}: wrong width")
            for x, key in enumerate(row, 1):
                integer(key, 0, count, f"Cell {y}/{x} ID")
    unused = set(range(1, count+1)) - {key for row in matrix for key in row}
    require(not unused, f"Assign or discard unused target IDs {sorted(unused)}")
    if matrix == previous["solution"] and count == len(previous["palette"]):
        return recolor(previous, [{"id": c["id"], "from": "#"+c["color"], "to": colors[c["id"]-1]}
                                  for c in previous["palette"]])
    palette = [{"id": i, "symbol": chr(64+i), "color": rgb[1:].lower()} for i, rgb in enumerate(colors, 1)]
    return definition(previous, matrix, palette=palette)


def transition_views(previous, raw, target, new_raw, old_mode, new_mode, *, candidates=(None, None)):
    before = palette_view(previous, raw, set(), candidate=candidates[0])
    after = palette_view(target, new_raw, set(), candidate=candidates[1])
    changed = []
    destinations = {c["id"]: set() for c in previous["palette"]}
    old_colors = {c["id"]: c["color"].lower() for c in previous["palette"]}
    new_colors = {c["id"]: c["color"].lower() for c in target["palette"]}
    for y, row in enumerate(previous["solution"], 1):
        for x, source in enumerate(row, 1):
            dest = target["solution"][y-1][x-1]
            destinations.setdefault(source, set()).add(dest)
            if source != dest or old_colors.get(source) != new_colors.get(dest):
                changed.append([y, x])
    before.update(mode=old_mode, affected_cells=changed, save="restart")
    after.update(mode=new_mode, affected_cells=changed, save="restart",
                 assignments=[{"from": i, "to": sorted(ids)} for i, ids in sorted(destinations.items())])
    return before, after
