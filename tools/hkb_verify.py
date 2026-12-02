"""Independent pixel checks for the compact HZ-Kontur-B native layer matrix."""
from __future__ import annotations

from collections import deque
from pathlib import Path

from hs186_verify import ALTERNATE, MATTE, coverage, distance, luminance, protected_token, require


COLORS = ("fff285", "ffffff", "19294e", "17191b", "737373", "747474", "fff285")
TOKENS = ("8", "68", "9", "40", "8", "8", "40")
GRADES = (9, 20)
LAYERS = ("fill", "underlay", "alternate", "protect-open", "protect-filled", "open", "filled")
PAPER = (255, 249, 235)
CELL = (96, 32)
SIZE = (900, 480)


def support(samples):
    points = [(i % CELL[0], i // CELL[0]) for i, value in enumerate(samples) if value > .12]
    require(points, "HKB nonempty glyph layer")
    return min(x for x, _ in points), min(y for _, y in points), max(x for x, _ in points), max(y for _, y in points)


def counter_components(alpha):
    width, height = CELL
    background = {i for i, value in enumerate(alpha) if value <= .40}
    while background:
        start = background.pop()
        component = {start}
        queue = deque([start])
        touches_edge = False
        while queue:
            i = queue.popleft()
            x, y = i % width, i // width
            if x in (0, width - 1) or y in (0, height - 1):
                touches_edge = True
            for neighbor in (i - 1 if x else -1, i + 1 if x + 1 < width else -1, i - width, i + width):
                if neighbor in background:
                    background.remove(neighbor)
                    component.add(neighbor)
                    queue.append(neighbor)
        if not touches_edge:
            yield component


def verify(directory: Path) -> dict:
    from PIL import Image, ImageChops

    images = {}
    for layer in LAYERS:
        with Image.open(directory / f"hkb-{layer}.png") as original:
            require(original.size == SIZE, "HKB fixed layer dimensions")
            images[layer] = original.convert("RGB")
    outside = {layer: ImageChops.difference(image, Image.new("RGB", SIZE, ALTERNATE if layer == "alternate" else MATTE))
               for layer, image in images.items()}
    counters = 0
    strongest = {}
    ratios = []
    margins = []
    for font in range(3):
        for style in range(3):
            for grade_index, grade in enumerate(GRADES):
                for i, (token, rgb) in enumerate(zip(TOKENS, COLORS)):
                    color = tuple(bytes.fromhex(rgb))
                    x, y = (font * 3 + style) * CELL[0], (grade_index * len(TOKENS) + i) * CELL[1]
                    bounds = (x, y, x + CELL[0], y + CELL[1])
                    crops = {layer: list(image.crop(bounds).getdata()) for layer, image in images.items()}
                    for frame in outside.values():
                        frame.paste((0, 0, 0), bounds)
                    crops.update({
                        "underlay-alternate": crops["alternate"],
                        "protection-open": crops["protect-open"],
                        "protection-filled": crops["protect-filled"],
                    })
                    try:
                        ratios.extend(protected_token(crops, color, tight=grade < 12))
                        require(crops["open"] != crops["filled"], "HKB visible OPEN/FILLED difference")
                        require(crops["fill"] == list(images["fill"].crop(
                            (font * 3 * CELL[0], y, (font * 3 + 1) * CELL[0], y + CELL[1])).getdata()),
                            "HKB exact unchanged original glyph across styles")
                        if style:
                            alpha = [coverage(pixel, color) for pixel in crops["fill"]]
                            light = [coverage(pixel, PAPER) for pixel in crops["underlay"]]
                            a, b = support(alpha), support(light)
                            grow = (a[0] - b[0], a[1] - b[1], b[2] - a[2], b[3] - a[3])
                            # At 1:1, the edges can cross a neighbouring pixel
                            # centre at different phases. Allow a one-pixel
                            # opposite-edge difference, not a directional shift.
                            require(min(grow) >= 0 and max(grow) <= 3 and
                                    abs(grow[0] - grow[2]) <= 1 and abs(grow[1] - grow[3]) <= 1,
                                    f"HKB centred light stroke, margins={grow}")
                            margins.append(grow)
                            if grade >= 20 and rgb in ("fff285", "ffffff"):
                                holes = [hole for hole in counter_components(alpha) if len(hole) > 1]
                                require(len(holes) >= sum({"0": 1, "6": 1, "8": 2}.get(c, 0) for c in token),
                                        "HKB original digit counters are resolved")
                                for hole in holes:
                                    require(any(crops["protect-open"][p] == crops["underlay"][p] or
                                                distance(crops["protect-open"][p], MATTE) <= 35 or
                                                luminance(crops["protect-open"][p]) >= .52 for p in hole),
                                            "HKB inner stroke leaves a visible counter centre")
                                counters += len(holes)
                            if grade == 20 and rgb == "ffffff":
                                strongest[(font, style)] = sum(max(0, light_alpha - coverage(pixel, PAPER))
                                    for light_alpha, pixel in zip(light, crops["protect-open"]))
                    except Exception as exc:
                        raise ValueError(f"HKB font={font} style={style} grade={grade} token={token} rgb={rgb}: {exc}") from exc
    for layer, difference in outside.items():
        require(difference.getbbox() is None, f"HKB {layer} has no ink outside sample slots")
    for font in range(3):
        require(strongest[(font, 2)] > 1.06 * strongest[(font, 1)],
                f"HKB bold stroke has more rendered dark coverage for font {font}")
    return {"combinations": 9, "glyph_samples": 3 * 3 * len(GRADES) * len(TOKENS),
            "counter_centres": counters, "max_side_difference_px": max(
                max(abs(a - c), abs(b - d)) for a, b, c, d in margins),
            "contrast_minimum": min(ratios)}
