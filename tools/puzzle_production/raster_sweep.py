"""PROD-SPEED-B (#1054): deterministic raster sweep inside an approved v2 corridor.

The sweep rasterizes every admissible import (size, method, threshold) of one motif,
drops cheap failures, screens the rest with a small line-solver budget, ranks them
by motif fidelity and certifies only the best few with the regular current path.
No model, no search over cells: repair (RP-5) stays an explicit actor operation.
"""
import math
from copy import deepcopy
from pathlib import Path
from time import monotonic

from . import authoring_inspection, images, palette_quality, solver
from .authoring_package import require
from .contract import Budget, validate_logic
from .image_design import ID
from .raster_parameters import (FORMAT_V2, accepts, covers_import, frame_edges, frame_failures,
                                trim_axes, used_foreground, validate)

FORMAT = 'picross-raster-sweep-v1'
TEMPLATE_KEYS = {'source_id', 'origin', 'rights', 'briefing', 'working_mode', 'background', 'alpha_below', 'palette'}
MAX_RASTERS = 240
SCREEN_SECONDS = 300
SOLVE_SECONDS = 5
SOLVE_LINES = 50_000
SUBSAMPLE = 4
DISTANCE_WEIGHT = 0.005
MAX_COUNT = 6
CONTOUR_THRESHOLDS = (32, 64)
RANK = {'solved': 0, 'stalled': 1, 'aborted': 2}


def template_design(template, corridor):
    """Closed design template: everything except the per-import size, crop and variant."""
    require(isinstance(template, dict) and set(template) == TEMPLATE_KEYS,
            'Sweep template needs exactly ' + ', '.join(sorted(TEMPLATE_KEYS)))
    return images.validate_design({'format': 'picross-image-design-v1', **deepcopy(template),
                                   'width': 1, 'height': 1, 'crop': [0, 0, 1, 1], 'fit': 'contain',
                                   'mode': corridor['mode'], 'variants': [{'id': 'probe', 'method': 'area', 'threshold': 128}]})


def axis_values(c):
    if c['kind'] == 'exact':
        return [c['target']]
    return list(range(c['minimum'] or 1, min(c['maximum'] or 50, 50) + 1))


def sizes(corridor, box):
    """Import sizes near the content aspect ratio; each axis inside its constraint."""
    widths, heights = (axis_values(corridor['constraints'][a]) for a in ('width', 'height'))
    bw, bh = box[2] - box[0], box[3] - box[1]
    found = set()
    for w in widths:
        ideal = w * bh / bw
        found.update((w, h) for h in (math.floor(ideal), math.ceil(ideal)) if h in heights)
    for h in heights:
        ideal = h * bw / bh
        found.update((w, h) for w in (math.floor(ideal), math.ceil(ideal)) if w in widths)
    if not found:
        # The aspect ratio lies outside the range: contain plus trimming still fits it.
        found = {(w, min(heights, key=lambda h: (abs(h - w * bh / bw), h))) for w in widths}
    return sorted(found)


def otsu(normalized, design, box):
    composed = images.Image.alpha_composite(
        images.Image.new('RGBA', (box[2] - box[0], box[3] - box[1]), (*images.rgb(design['background']), 255)),
        normalized.crop(tuple(box))).convert('L')
    histogram = composed.histogram()
    total = sum(histogram)
    weighted = sum(i * n for i, n in enumerate(histogram))
    best, plateau, count, mass = -1.0, [127], 0, 0
    for t in range(255):
        count += histogram[t]
        mass += t * histogram[t]
        if count in (0, total):
            continue
        low, high = mass / count, (weighted - mass) / (total - count)
        between = count * (total - count) * (low - high) ** 2
        if between > best * (1 + 1e-9):
            best, plateau = between, [t]
        elif between >= best * (1 - 1e-9):
            plateau.append(t)
    # Two-tone motifs give a flat optimum between both tones: take its middle.
    return (plateau[0] + plateau[-1]) // 2 + 1


def variants(corridor, threshold):
    result = []
    for method in corridor['methods']:
        if method == 'contour':
            values = CONTOUR_THRESHOLDS
        elif corridor['mode'] == 'mono':
            values = sorted({min(254, max(1, threshold + d)) for d in (-32, 0, 32)})
        else:
            values = (128,)  # The color area path ignores the threshold.
        result.extend((method, t) for t in values)
    return result


def fidelity(normalized, design, variant, matrix):
    """Share of agreeing non-empty subpixels at SUBSAMPLE resolution (padding-free)."""
    fine = images.rasterize(normalized, {**design, 'width': design['width'] * SUBSAMPLE,
                                         'height': design['height'] * SUBSAMPLE}, variant)
    agree = union = 0
    for y, row in enumerate(fine):
        cells = matrix[y // SUBSAMPLE]
        for x, value in enumerate(row):
            cell = cells[x // SUBSAMPLE]
            if value != 'empty' or cell != 'empty':
                union += 1
                agree += value == cell
    return agree / union if union else 0.0


def distance(corridor, width, height):
    total = 0
    for axis, size in (('width', width), ('height', height)):
        c = corridor['constraints'][axis]
        if c['kind'] != 'exact' and c['target'] is not None:
            total += abs(size - c['target'])
    return total


def palette_negative(design, used):
    colors = [p['rgb'] for p in design['palette'] if p['id'] in used]
    for i, a in enumerate(colors):
        for b in colors[i + 1:]:
            qa, qb = palette_quality.quantized_oklab(a), palette_quality.quantized_oklab(b)
            if palette_quality.pair_status(sum((x - y) ** 2 for x, y in zip(qa, qb))) == 'negative':
                return True
    return False


def screen(normalized, template, corridor, *, deadline):
    """All admissible imports, filtered and solved with a small budget, best first."""
    box = images.content_box(normalized, template['background'], template['alpha_below'], corridor['source_crop'])
    trim = trim_axes(corridor)
    threshold = otsu(normalized, template, box)
    combos = [(w, h, m, t) for w, h in sizes(corridor, box) for m, t in variants(corridor, threshold)]
    if len(combos) > MAX_RASTERS:
        step = len(combos) / MAX_RASTERS
        combos = [combos[math.floor(i * step)] for i in range(MAX_RASTERS)]
    filtered, seen, ranked = {}, set(), []
    skip = lambda reason: filtered.__setitem__(reason, filtered.get(reason, 0) + 1)
    for w, h, method, value in combos:
        if monotonic() > deadline:
            skip('time')
            continue
        design = {**template, 'width': w, 'height': h, 'crop': box, 'fit': 'contain'}
        if trim:
            design['trim'] = trim
        variant = {'id': 'sweep', 'method': method, 'threshold': value}
        design['variants'] = [variant]
        require(covers_import(corridor, design, method), 'Sweep import outside the v2 corridor')
        raw = images.rasterize(normalized, design, variant)
        matrix = images.trim_empty(raw, trim) if trim else raw
        used = used_foreground(matrix, 'empty')
        counts = (1,) if corridor['mode'] == 'mono' else range(2, 9)
        if len(used) not in counts or not accepts(corridor['constraints']['foreground_colors'], len(used)):
            skip('colors')
            continue
        key = (len(matrix[0]), len(matrix), tuple(map(tuple, matrix)))
        if key in seen:
            skip('duplicate')
            continue
        seen.add(key)
        numeric = [[0 if v == 'empty' else 1 for v in row] for row in matrix]
        if frame_failures(frame_edges(numeric)):
            skip('frame')
            continue
        if corridor['mode'] == 'color' and palette_negative(design, used):
            skip('palette')
            continue
        actual = {**design, 'width': len(matrix[0]), 'height': len(matrix),
                  'palette': [p for p in design['palette'] if p['id'] in used]}
        puzzle = validate_logic(images.logic_from_matrix(matrix, actual))
        status = solver.solve(puzzle, Budget(SOLVE_SECONDS, SOLVE_LINES))['status']
        if status not in RANK:
            skip(status)
            continue
        score = fidelity(normalized, design, variant, raw)
        ranked.append({'width': actual['width'], 'height': actual['height'], 'import': [w, h], 'method': method,
                       'threshold': value, 'status': status, 'score': round(score, 6),
                       'rank_value': round(score - DISTANCE_WEIGHT * distance(corridor, actual['width'], actual['height']), 6),
                       'design': design, 'actual': actual, 'matrix': matrix})
    ranked.sort(key=lambda r: (RANK[r['status']], -r['rank_value'], r['width'], r['height'], r['method'], r['threshold']))
    return {'box': box, 'trim': trim, 'otsu': threshold, 'screened': len(combos), 'filtered': filtered,
            'solved': sum(r['status'] == 'solved' for r in ranked), 'ranked': ranked}


def label(row, rank):
    mode = 'Monochrom' if row['design']['mode'] == 'mono' else 'Farbig'
    return f"{row['width']} × {row['height']} · {mode} · Sweep {rank}"


def contact_sheet(normalized, box, rows, path, cell=12, height=240):
    """One PNG: the cropped motif, then each chosen raster with grid and label (local review aid)."""
    from PIL import ImageDraw
    Image = images.Image
    motif = normalized.crop(tuple(box))
    motif = motif.resize((max(1, round(motif.width * height / motif.height)), height), Image.Resampling.LANCZOS)
    backdrop = Image.new('RGBA', motif.size, (255, 255, 255, 255))
    tiles = [(Image.alpha_composite(backdrop, motif).convert('RGB'), 'Motiv')]
    for row, text in rows:
        colors = {'empty': (255, 255, 255), **{p['id']: images.rgb(p['rgb']) for p in row['actual']['palette']}}
        w, h = row['actual']['width'], row['actual']['height']
        tile = Image.new('RGB', (w * cell + 1, h * cell + 1), (200, 200, 200))
        draw = ImageDraw.Draw(tile)
        for y, line in enumerate(row['matrix']):
            for x, value in enumerate(line):
                draw.rectangle((x * cell + 1, y * cell + 1, (x + 1) * cell - 1, (y + 1) * cell - 1), fill=colors[value])
        tiles.append((tile, text))
    gap, caption = 16, 18
    sheet = Image.new('RGB', (sum(t.width for t, _ in tiles) + gap * (len(tiles) + 1),
                              max(t.height for t, _ in tiles) + caption + 2 * gap), (255, 255, 255))
    draw, x = ImageDraw.Draw(sheet), gap
    for tile, text in tiles:
        sheet.paste(tile, (x, gap))
        draw.text((x, gap + tile.height + 4), text, fill=(0, 0, 0))
        x += tile.width + gap
    sheet.save(path, format='PNG')


def run(normalized, corridor, template, output, *, puzzle_id, name, count, prefix, profile='line',
        existing_candidate=None, taken=(), sheet=None):
    """Screen, rank and certify. Writes one current result directory per chosen candidate.

    ``sheet`` optionally names a contact-sheet PNG outside ``output``.
    """
    from . import current_tools

    corridor = validate(corridor)
    require(corridor['format'] == FORMAT_V2, 'The sweep needs an approved picross-raster-parameters-v2 corridor')
    require(1 <= count <= MAX_COUNT and isinstance(prefix, str) and ID.fullmatch(prefix) and '-' not in prefix
            and len(prefix) <= 24, 'Invalid sweep count or prefix')
    template = {k: v for k, v in template_design(template, corridor).items() if k in TEMPLATE_KEYS | {'format', 'mode'}}
    started = monotonic()
    screening = screen(normalized, template, corridor, deadline=started + SCREEN_SECONDS)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    candidates, duplicates, rank, chosen = [], [], 0, []
    for row in screening['ranked']:
        # Solved rows come first. Only without any solved one does the best stalled draft enter.
        if len(candidates) == count or row['status'] != 'solved' and candidates:
            break
        if any((c['width'], c['height']) == (row['width'], row['height']) for c in candidates):
            continue
        identifier = f'{prefix}-{rank + 1}'
        require(identifier not in taken, 'Sweep candidate ID already occupied: ' + identifier)
        logic = images.logic_from_matrix(row['matrix'], row['actual'])
        definition, _ = authoring_inspection.definition({'puzzle_id': puzzle_id}, row['actual'], row['matrix'], logic,
                                                        name, 1, puzzle_id + '.png')
        duplicate = existing_candidate(definition) if existing_candidate is not None else None
        if duplicate is not None:
            duplicates.append(duplicate)
            continue
        result = current_tools.raster(definition, output / identifier, mode=corridor['mode'], profile=profile)
        rank += 1
        candidates.append({'id': identifier, 'label': label(row, rank), 'width': row['width'], 'height': row['height'],
                           'import': row['import'], 'method': row['method'], 'threshold': row['threshold'],
                           'score': row['score'], 'screen_status': row['status'], **result})
        chosen.append((row, f"{identifier}  {row['width']}x{row['height']}  {result['status']}"))
        if row['status'] != 'solved':
            break
    if sheet is not None and chosen:
        contact_sheet(normalized, screening['box'], chosen, sheet)
    summary = {'format': FORMAT, 'status': 'produced' if candidates else 'none', 'crop': screening['box'],
               'trim': screening['trim'], 'otsu': screening['otsu'], 'screened': screening['screened'],
               'filtered': screening['filtered'], 'solved': screening['solved'],
               'duplicates': duplicates, 'seconds': round(monotonic() - started, 3),
               'ranking': [{k: r[k] for k in ('width', 'height', 'import', 'method', 'threshold', 'status', 'score')}
                           for r in screening['ranked'][:12]],
               'candidates': candidates}
    return summary
