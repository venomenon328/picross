"""Render a solved grid from its stored definition as a standalone PNG."""

import re
import struct
import zlib

from .publication import GRID_CELL_PIXELS as CELL
SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _chunk(kind, data):
    payload = kind + data
    return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload))


def render(definition, identifier, *, width, height):
    palette = {0: bytes.fromhex("ffffff")}
    entries = definition.get("palette")
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"Fehlende Rasterpalette: {identifier}")
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"Ungültige Rasterpalette: {identifier}")
        index, color = entry.get("id"), entry.get("color")
        if (type(index) is not int or index < 1 or index in palette
                or not isinstance(color, str) or not re.fullmatch(r"[a-fA-F0-9]{6}", color)):
            raise ValueError(f"Ungültige Rasterpalette: {identifier}")
        palette[index] = bytes.fromhex(color)

    solution = definition.get("solution")
    if not isinstance(solution, list) or len(solution) != height:
        raise ValueError(f"Ungültige Rasterhöhe: {identifier}")

    line = bytes.fromhex("cbd9d5")
    border = b"\0" + line * (width * CELL + 1)
    scanlines = [border]
    for row in solution:
        if not isinstance(row, list) or len(row) != width:
            raise ValueError(f"Ungültige Rasterbreite: {identifier}")
        if any(type(cell) is not int or cell not in palette for cell in row):
            raise ValueError(f"Ungültige Rasterzelle: {identifier}")
        pixels = line.join(palette[cell] * (CELL - 1) for cell in row)
        scanlines.extend([b"\0" + line + pixels + line] * (CELL - 1))
        scanlines.append(border)

    header = struct.pack(">IIBBBBB", width * CELL + 1, height * CELL + 1, 8, 2, 0, 0, 0)
    return (SIGNATURE + _chunk(b"IHDR", header)
            + _chunk(b"IDAT", zlib.compress(b"".join(scanlines))) + _chunk(b"IEND", b""))
