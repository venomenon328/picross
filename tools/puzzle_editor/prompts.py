"""PE-PFLEGE-D (#1115): lean maintenance prompts for ChatGPT or Codex.

A prompt names the target, the puzzle, the bound main commit with file links, the
owner's wish and the image norm; image output follows PE §18.1, then returns by
normal file import (or pasting the raster text). No production record, no Drive inbox: a
maintenance change is a single PE edit, checked and saved like any other.
"""
from datetime import datetime, timezone
from pathlib import PureWindowsPath
import re

from .settings import DEFAULT_CODEX_WORK_ROOT, valid_work_root

from tools.puzzle_production import editor_raster
from tools.puzzle_production.authoring_package import require
from tools.puzzle_production.contract import exact_keys

REPOSITORY = "venomenon328/picross"
TARGETS = ("reveal", "background", "raster")
WISH_LIMIT = 4000


def shown(identifier, value):
    """The puzzle as the editor shows it (unsaved raster text included), checked for the prompt."""
    exact_keys(value, {"name", "category", "reveal", "background", "palette", "raster"})
    for key in ("name", "category"):
        require(isinstance(value[key], str) and 0 < len(value[key]) <= 128, "Ungültige Rätselangabe")
    for key in ("reveal", "background"):
        require(value[key] is None and key == "background" or isinstance(value[key], str) and
                re.fullmatch(r"art/[A-Za-z0-9_/.-]{1,200}\.(png|svg)", value[key]) and ".." not in value[key],
                "Ungültiger Bildpfad")
    require(isinstance(value["palette"], list) and 1 <= len(value["palette"]) <= 8 and
            all(isinstance(row, dict) and type(row.get("id")) is int and 1 <= row["id"] <= 9 and
                isinstance(row.get("color"), str) and re.fullmatch(r"[0-9a-fA-F]{6}", row["color"])
                for row in value["palette"]), "Ungültige Palette")
    palette = [{"id": row["id"], "color": row["color"]} for row in value["palette"]]
    matrix = editor_raster.parse(value["raster"], palette)
    return {"id": identifier, "name": value["name"], "category": value["category"], "reveal": value["reveal"],
            "background": value["background"], "palette": palette, "width": len(matrix[0]), "height": len(matrix),
            "raster": "\n".join(" ".join(map(str, row)) for row in matrix)}


def links(commit):
    ref = commit or "main"
    return (f"https://github.com/{REPOSITORY}/blob/{ref}",
            f"https://raw.githubusercontent.com/{REPOSITORY}/{ref}")


def build(target, puzzle, commit, wish, *, codex_work_root=DEFAULT_CODEX_WORK_ROOT):
    """``puzzle`` as returned by :func:`shown`."""
    require(target in TARGETS, "Unbekanntes Ziel")
    require(isinstance(wish, str) and wish.strip() and len(wish) <= WISH_LIMIT,
            "Bitte den Änderungswunsch beschreiben (höchstens 4000 Zeichen).")
    require(commit is None or isinstance(commit, str) and len(commit) == 40, "Ungültiger main-Stand")
    blob, raw = links(commit)
    reveal = f"{raw}/game/{puzzle['reveal']}"
    size = f"{puzzle['width']} × {puzzle['height']}"
    lines = [f"Repository {REPOSITORY}, Stand main {commit or '(aktuell)'}. Pflege des integrierten Rätsels "
             f"„{puzzle['name']}“ ({puzzle['id']}, Kategorie {puzzle['category']}, Raster {size}). "
             "Kein Produktionsdurchlauf: nur das genannte Teil ändern, alles andere bleibt."]
    if target in ("reveal", "background"):
        require(valid_work_root(codex_work_root), "Ungültiger lokaler Arbeitsordner für Codex.")
        require(re.fullmatch(r"pz-[a-z0-9][a-z0-9-]{0,59}", puzzle["id"]), "Ungültige Rätsel-ID")
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        filename = f"{puzzle['id']}_{target}_{timestamp}.png"
        output = PureWindowsPath(codex_work_root) / "pe" / puzzle["id"] / filename
        lines += [f"Lies für die Bildablage verbindlich nur §18.1: https://github.com/{REPOSITORY}/blob/main/docs/tools/PUZZLE_EDITOR.md#181-pe-image-files",
                  f"Lokaler Arbeitsordner für Codex: {codex_work_root}\nAusgabepfad: {output}"]
    if target == "reveal":
        lines += [f"Ziel: neues Abschlussbild nach der Bildnorm {blob}/docs/production/images/REVEAL.md.",
                  f"Aktuelles Abschlussbild: {reveal}",
                  "Wunsch: " + wish.strip(),
                  "Liefere genau eine PNG-Datei: echte Transparenz außerhalb des Motivs, "
                  "höchstens 8192 px je Achse und 8 Mio. Pixel, mindestens 2 px je Rasterzelle. "
                  "Ich lege sie im PE als Abschlussbild ab; Raster und Hintergrund bleiben unverändert."]
    elif target == "background":
        current = f"{raw}/game/{puzzle['background']}" if puzzle["background"] else "keiner (Kategoriestandard)"
        lines += [f"Ziel: neues Hintergrundbild nach der Bildnorm {blob}/docs/production/images/BACKGROUND.md.",
                  f"Abschlussbild als Motivkontext: {reveal}",
                  f"Aktueller Hintergrund: {current}",
                  "Wunsch: " + wish.strip(),
                  "Liefere genau eine RGBA-PNG-Datei mit exakt 2304 × 768 Pixeln (bei Bedarf mit Python "
                  "skaliert), transparent außerhalb der Zeichnung. Ich lege sie im PE als eigenes "
                  "Hintergrundbild ab; Raster und Abschlussbild bleiben unverändert."]
    else:
        palette = ", ".join(f"{row['id']} = #{row['color']}" for row in puzzle["palette"])
        lines += [f"Ziel: angepasstes Lösungsraster nach der Bildnorm {blob}/docs/production/images/RASTER.md.",
                  f"Abschlussbild: {reveal}",
                  f"Palette (unveränderlich): 0 = leer, {palette}.",
                  "Aktuelles Raster, Zeilen von oben, Zellen durch Leerzeichen getrennt:",
                  "```\n" + puzzle["raster"] + "\n```",
                  "Wunsch: " + wish.strip(),
                  "Antworte mit genau einem Codeblock im selben Format: nur die Palette-IDs, alle Zeilen "
                  "gleich lang, höchstens 50 × 50. Das Raster muss allein mit Zeilen- und Spaltenlogik "
                  "eindeutig lösbar sein; der PE beweist das beim Prüfen und lehnt sonst ab. Ich füge den "
                  "Block im PE als Rastertext ein; Bilder und Hintergrund bleiben unverändert."]
    return "\n\n".join(lines)
