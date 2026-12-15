"""START-PERF-A v1. Synthetic runtime data for private project copies only."""

from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
from random import Random

SEED = 1175
SIZES = (150, 510, 750)
SERVER = "http://127.0.0.1:1/start-perf"
ACCOUNT = "11750000-0000-4000-8000-000000000001"
SPACE = "precampaign-v1"
SHAPES = [(10, 10), (15, 20), (25, 25), (40, 30), (50, 50)]
COLORS = (1, 2, 4, 1, 6, 8)
PALETTE = "304860 af534b edb944 567447 76548a d27e59 447e89 977659".split()
CATEGORIES = ["Kreise", "Quadrate und Linien", "Muster"]


def mix(i):
    w, h = SHAPES[(i + i % 30 // 5) % 5]
    return dict(
        width=w,
        height=h,
        colors=COLORS[i // 5 % 6],
        category_id=f"group-{i // 10 % 3}",
        name=("Kreis", "Muster im Quadrat", "Linien und Bögen im Kreis")[i % 3]
        + f" {i:03}",
        level=None if i % 6 == 5 else f"L{i % 6 + 1}",
        added_at=None if i % 5 == 4 else f"2026-01-{i % 30 % 28 + 1:02}T12:00:00Z",
        state=("active", "completed", "replay", "active", "new")[i % 5],
        actions=(4, 0, 8, 24, 0)[i % 5],
    )


def hints(line):
    return [dict(color=c, length=len(list(run))) for c, run in groupby(line) if c]


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        (
            json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            + "\n"
        ).encode()
    )


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def images(root, key, i):
    from PIL import Image, ImageDraw

    # Distinct RGBA originals and physical preview files, no shared texture.
    img = Image.new("RGBA", (384, 384))
    draw = ImageDraw.Draw(img)
    rng = Random(SEED + i)
    for k in range(12):
        box = (k * 14, k * 14, 383 - k * 14, 383 - k * 14)
        draw.ellipse(box, fill=tuple(rng.randrange(32, 235) for _ in range(3)))
    source = f"art/content/{key}.png"
    img.save(root / source)
    profiles = []
    for label, size in (("ui100", 112), ("ui125", 140)):
        file = f"art/catalog/{key}-{label}.png"
        img.resize((size, size), Image.Resampling.LANCZOS).save(root / file)
        asset = dict(
            file=file, bytes=(root / file).stat().st_size, sha256=digest(root / file)
        )
        profiles.append(
            dict(profile=f"catalog-{label}-v1", width=size, height=size, asset=asset)
        )
    return source, dict(
        source_width=384,
        source_height=384,
        source_sha256=digest(root / source),
        profiles=profiles,
    )


def generate(root: Path, size: int):
    if size not in SIZES or (root / "data/registry.json").exists():
        raise ValueError("Expected new private project")
    for folder in ("art/content", "art/catalog", "data/content"):
        (root / folder).mkdir(parents=True)
    entries = []
    for i in range(size):
        spec = mix(i)
        w, h, count = spec["width"], spec["height"], spec["colors"]
        key = f"pz-sp-{i:03}"
        image, catalog = images(root, key, i)
        # Repeated horizontal bands with gaps, deterministic row/column clues.
        grid = [
            [
                0 if (x + y + i) % 7 == 0 else 1 + (x // 4 + y // 3 + i) % count
                for x in range(w)
            ]
            for y in range(h)
        ]
        palette = [
            dict(id=j + 1, color=PALETTE[j], symbol=chr(65 + j)) for j in range(count)
        ]
        path = f"data/content/{key}.json"
        write(
            root / path,
            dict(
                schema=2,
                revision=1,
                id=key,
                width=w,
                height=h,
                palette=palette,
                rows=list(map(hints, grid)),
                columns=list(map(hints, zip(*grid))),
                solution=grid,
                reveal=dict(
                    version=1,
                    definition_id=key,
                    name=spec["name"],
                    image="res://" + image,
                ),
            ),
        )
        level = spec["level"]
        difficulty = level and dict(
            method="picross-difficulty-orientation-v3",
            level=level,
            assessment_type="instrumented",
            confidence="medium",
            plausible_range=[level, level],
            r4_required=False,
        )
        entries.append(
            dict(
                id=key,
                key=key,
                save_slot=key,
                definition=path,
                visible=True,
                reveal=image,
                catalog_reveal=catalog,
                difficulty=difficulty,
                background=dict(status="none", asset=None, image_revision=1),
                name=spec["name"],
                category_id=spec["category_id"],
                added_at=spec["added_at"],
            )
        )
    write(
        root / "data/registry.json",
        dict(
            format="picross-runtime-registry-v9",
            entries=entries,
            categories=[
                dict(id=f"group-{i}", name=name, order=i + 1)
                for i, name in enumerate(CATEGORIES)
            ],
        ),
    )
