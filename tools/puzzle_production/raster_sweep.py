"""PROD-SPEED-B (#1054), RASTER-CLEAN-A (#1105): deterministic raster sweep in an approved v2 corridor.

The sweep rasterizes every admissible import (size, method, threshold) of one motif,
optionally adds deterministically cleaned variants (small same-color areas and inner
holes merged into their dominant neighbor), drops cheap failures, screens the rest
with a small line-solver budget, ranks them by motif fidelity and certifies only the
best few with the regular current path: per size a faithful and a cleaned variant.
No model, no search over cells: repair (RP-5) stays an explicit actor operation.
"""
import math
import shutil
from collections import Counter
from copy import deepcopy
from pathlib import Path
from time import monotonic
from subprocess import TimeoutExpired

from . import authoring_inspection, images, palette_quality, solver
from .authoring_package import require
from .contract import Aborted, Budget, validate_logic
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
MAX_COUNT = 8
DEFAULT_COUNT = 6
CONTOUR_THRESHOLDS = (32, 64)
CLEAN_LEVELS = (1, 2)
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
            result.extend(('contour', t) for t in CONTOUR_THRESHOLDS)
        elif corridor['mode'] == 'mono':
            result.extend(('area', t) for t in sorted({min(254, max(1, threshold + d)) for d in (-32, 0, 32)}))
        else:
            # #1105: the dominant class per cell; the mean color of area invents a third
            # palette color at two-color edges. The threshold is unused in color.
            result.append(('majority', 128))
    return result


def clean_levels(corridor):
    """Cleaned variants change cells, so they need approved cell edits (#1105)."""
    return (0, *CLEAN_LEVELS) if corridor['derivation']['cell_edits'] else (0,)


def components(matrix):
    """4-connected same-value areas in row-major discovery order: (value, cells)."""
    h, w = len(matrix), len(matrix[0])
    seen = [[False] * w for _ in range(h)]
    found = []
    for y in range(h):
        for x in range(w):
            if seen[y][x]:
                continue
            value, stack, cells = matrix[y][x], [(y, x)], []
            seen[y][x] = True
            while stack:
                a, b = stack.pop()
                cells.append((a, b))
                for c, d in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                    if 0 <= c < h and 0 <= d < w and not seen[c][d] and matrix[c][d] == value:
                        seen[c][d] = True
                        stack.append((c, d))
            found.append((value, sorted(cells)))
    return found


def specks(matrix, empty='empty'):
    """Foreground areas of exactly one cell (a measure of stray cells)."""
    return sum(1 for value, cells in components(matrix) if value != empty and len(cells) == 1)


def clean(matrix, level):
    """Merge areas of at most ``level`` cells into their most frequent 4-neighbor value.

    Foreground areas merge anywhere; empty areas only as inner holes (not touching the
    raster edge). Smallest areas first, then position; ties prefer a foreground value,
    then the smaller ID. Deterministic and never adds a new value.
    """
    if not level:
        return matrix
    h, w = len(matrix), len(matrix[0])
    result = [row[:] for row in matrix]
    small = sorted(((v, c) for v, c in components(matrix) if len(c) <= level), key=lambda t: (len(t[1]), t[1][0]))
    for value, cells in small:
        if value == 'empty' and any(y in (0, h - 1) or x in (0, w - 1) for y, x in cells):
            continue
        if any(result[y][x] != value for y, x in cells):
            continue
        inside = set(cells)
        around = Counter(result[c][d] for a, b in cells for c, d in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1))
                         if 0 <= c < h and 0 <= d < w and (c, d) not in inside)
        if not around or value in around:
            continue  # An earlier merge joined this area to a larger one.
        target = min(around, key=lambda v: (-around[v], v == 'empty', v))
        for y, x in cells:
            result[y][x] = target
    return result


def fidelity(fine, matrix):
    """Share of agreeing non-empty subpixels of a SUBSAMPLE raster (padding-free)."""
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


def screen(normalized, template, corridor, *, deadline, known=None):
    """All admissible imports and cleaned variants, filtered and solved with a small budget, best first."""
    box = images.content_box(normalized, template['background'], template['alpha_below'], corridor['source_crop'])
    trim = trim_axes(corridor)
    threshold = otsu(normalized, template, box)
    combos = [(w, h, m, t) for w, h in sizes(corridor, box) for m, t in variants(corridor, threshold)]
    if len(combos) > MAX_RASTERS:
        step = len(combos) / MAX_RASTERS
        combos = [combos[math.floor(i * step)] for i in range(MAX_RASTERS)]
    levels = clean_levels(corridor)
    source, masks = normalized.crop(tuple(box)), {}

    def raster(design, method, value):
        if method != 'majority':
            return images.rasterize(normalized, design, {'id': 'sweep', 'method': method, 'threshold': value})
        if value not in masks:  # One pixel classification serves every size.
            masks[value] = images.class_masks(source, design, value)
        return images.majority(masks[value], design)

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
        raw, fine = raster(design, method, value), None
        for level in levels:
            cleaned = clean(raw, level)
            matrix = images.trim_empty(cleaned, trim) if trim else cleaned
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
            # Exclude prior hits before solver work and before choosing the
            # best variant per size/level, even for a one-row continuation.
            if known is not None and known(actual, matrix):
                skip('previous')
                continue
            puzzle = validate_logic(images.logic_from_matrix(matrix, actual))
            proof = solver.solve(puzzle, Budget(SOLVE_SECONDS, SOLVE_LINES))
            status = proof['status']
            if known is not None and status == 'aborted':
                skip(proof['reason'])
            if status not in RANK:
                skip(status)
                continue
            if fine is None:
                fine = raster({**design, 'width': w * SUBSAMPLE, 'height': h * SUBSAMPLE}, method, value)
            score = fidelity(fine, cleaned)
            ranked.append({'width': actual['width'], 'height': actual['height'], 'import': [w, h], 'method': method,
                           'threshold': value, 'clean': level, 'specks': specks(matrix), 'status': status,
                           'score': round(score, 6),
                           'rank_value': round(score - DISTANCE_WEIGHT * distance(corridor, actual['width'], actual['height']), 6),
                           'design': design, 'actual': actual, 'matrix': matrix})
    ranked.sort(key=lambda r: (RANK[r['status']], -r['rank_value'], r['width'], r['height'], r['method'],
                               r['threshold'], r['clean']))
    return {'box': box, 'trim': trim, 'otsu': threshold, 'screened': len(combos), 'filtered': filtered,
            'solved': sum(r['status'] == 'solved' for r in ranked), 'ranked': ranked, 'levels': levels}


def choose(ranked):
    """Offer order: sizes by their best row, each with its best row per clean level.

    The caller takes the first ``count``. Only solved rows are offered; without any,
    the best stalled row is the single draft for profile_check or repair.
    """
    solved = [r for r in ranked if r['status'] == 'solved']
    if not solved:
        return ranked[:1]
    groups = {}
    for row in solved:
        group = groups.setdefault((row['width'], row['height']), {})
        group.setdefault(row['clean'], row)
    # Groups and their rows keep rank order, because rows were inserted best first.
    return [row for group in groups.values() for row in group.values()]


def label(row, rank):
    mode = 'Monochrom' if row['design']['mode'] == 'mono' else 'Farbig'
    kind = f"bereinigt {row['clean']}" if row['clean'] else 'originalgetreu'
    return f"{row['width']} × {row['height']} · {mode} · Sweep {rank} · {kind}"


def render_sheet(motif, entries, *, max_width=1600, title='Motivvorlage'):
    """#1105: one PNG for a visual choice: the motif, then each raster with grid and caption.

    ``motif`` is an RGBA image or None; ``entries`` are (current definition, caption).
    ``title`` names the first image; the PW-RASTER-B screening sheet starts with the original reveal.
    One image replaces a preview per candidate, so a chat review stays cheap.
    """
    from PIL import ImageDraw
    Image = images.Image
    largest = max([max(d['width'], d['height']) for d, _ in entries] + [1])
    cell = 12 if largest <= 25 else 9 if largest <= 35 else 7
    tiles = []
    if motif is not None:
        height = max(120, min(320, largest * cell))
        motif = motif.resize((max(1, round(motif.width * height / motif.height)), height), Image.Resampling.LANCZOS)
        tiles.append((Image.alpha_composite(Image.new('RGBA', motif.size, (255, 255, 255, 255)), motif).convert('RGB'),
                      title))
    for definition, caption in entries:
        colors = {0: (255, 255, 255), **{p['id']: tuple(bytes.fromhex(p['color'])) for p in definition['palette']}}
        w, h = definition['width'], definition['height']
        tile = Image.new('RGB', (w * cell + 1, h * cell + 1), (200, 200, 200))
        draw = ImageDraw.Draw(tile)
        for y, line in enumerate(definition['solution']):
            for x, value in enumerate(line):
                draw.rectangle((x * cell + 1, y * cell + 1, (x + 1) * cell - 1, (y + 1) * cell - 1), fill=colors[value])
        for k in range(0, max(w, h) + 1, 5):  # Five-cell guides, as on paper.
            if k <= w:
                draw.line((k * cell, 0, k * cell, h * cell), fill=(120, 120, 120))
            if k <= h:
                draw.line((0, k * cell, w * cell, k * cell), fill=(120, 120, 120))
        tiles.append((tile, caption))
    gap, caption_height = 14, 30
    rows, row, width = [], [], gap
    for tile in tiles:
        if row and width + tile[0].width + gap > max_width:
            rows.append(row)
            row, width = [], gap
        row.append(tile)
        width += tile[0].width + gap
    rows.append(row)
    total = (max(sum(t.width for t, _ in r) + gap * (len(r) + 1) for r in rows),
             sum(max(t.height for t, _ in r) + caption_height + gap for r in rows) + gap)
    result = Image.new('RGB', total, (255, 255, 255))
    draw, y = ImageDraw.Draw(result), gap
    for r in rows:
        x = gap
        for tile, text in r:
            result.paste(tile, (x, y))
            draw.multiline_text((x, y + tile.height + 3), text, fill=(0, 0, 0), spacing=2)
            x += tile.width + gap
        y += max(t.height for t, _ in r) + caption_height + gap
    return result


def caption(identifier, definition, label_text):
    """Two short lines: ID and size, then variant, color count and stray cells."""
    kind = label_text.rsplit(' · ', 1)[-1] if 'Sweep' in label_text else ''
    stray = specks(definition['solution'], empty=0)
    return (f"{identifier} · {definition['width']} x {definition['height']}\n"
            f"{kind + ' · ' if kind else ''}{len(definition['palette'])} F · {stray} Einzelz.")


def border_color(normalized):
    """White when the motif has transparency (that is its background), else the most frequent border color."""
    from collections import Counter
    if normalized.getchannel('A').getextrema()[0] < 128:
        return (255, 255, 255)
    w, h = normalized.size
    points = {(x, y) for x in range(w) for y in (0, h - 1)} | {(x, y) for y in range(h) for x in (0, w - 1)}
    votes = Counter(normalized.getpixel(xy)[:3] for xy in points)
    return votes.most_common(1)[0][0]


def motif_palette(normalized, background, count):
    """The ``count`` most frequent opaque colors that differ clearly from the background and each other."""
    small = normalized.copy()
    small.thumbnail((256, 256))
    colors = sorted(((n, c) for n, c in small.getcolors(256 * 256) if c[3] >= 128), reverse=True)
    picked = []
    for _, color in colors:
        rgb = color[:3]
        if all(sum((a - b) ** 2 for a, b in zip(rgb, other)) > 48 ** 2 for other in [background, *picked]):
            picked.append(rgb)
        if len(picked) == count:
            break
    return [{'id': f'c{i + 1}', 'rgb': '#%02x%02x%02x' % rgb} for i, rgb in enumerate(picked)]


def fine_share(normalized, box, columns, design):
    """Share of motif foreground thinner than one cell at ``columns`` cells per content width (#1105)."""
    from PIL import ImageFilter
    scale = 8 * columns / (box[2] - box[0])  # 8 px per cell
    size = (max(1, round((box[2] - box[0]) * scale)), max(1, round((box[3] - box[1]) * scale)))
    masks = images.class_masks(normalized.crop(tuple(box)), design, 128)
    foreground = images.ImageChops.invert(masks[0]).resize(size, images.Image.Resampling.BOX).point(lambda v: 255 if v >= 128 else 0)
    opened = foreground.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(9))
    total = foreground.histogram()[255]
    lost = images.ImageChops.subtract(foreground, opened).histogram()[255]
    return lost / total if total else 0.0


def motif_preview(normalized, corridor):
    """#1105, step 2: the motif rasterized at the target and minimum corridor size, before approval.

    No certification and no record change: a fast view of how much detail survives.
    Returns (image, rows) with one row per shown size.
    """
    corridor = validate(corridor)
    require(corridor['format'] == FORMAT_V2, 'The motif preview needs a picross-raster-parameters-v2 corridor')
    background = border_color(normalized)
    color = corridor['constraints']['foreground_colors']
    count = 1 if corridor['mode'] == 'mono' else color['target'] or color['maximum'] or 4
    palette = ([{'id': 'ink', 'rgb': '#202020'}] if corridor['mode'] == 'mono' else
               motif_palette(normalized, background, min(8, count)))
    require(palette and (corridor['mode'] == 'mono' or len(palette) >= 2), 'The motif has too few distinct colors')
    template = {'background': '#%02x%02x%02x' % background, 'alpha_below': 128, 'mode': corridor['mode'], 'palette': palette}
    box = images.content_box(normalized, template['background'], 128, corridor['source_crop'])
    trim = trim_axes(corridor)
    width = corridor['constraints']['width']
    # The target (else the maximum) and the minimum: where detail is scarcest.
    first = min(50, width['target'] or width['maximum'] or width['minimum'] or 20)
    columns = [first] + ([width['minimum']] if width['kind'] != 'exact' and width['minimum']
                         and width['minimum'] < first else [])
    rows, entries = [], []
    threshold = otsu(normalized, template, box)
    for w in columns:
        h = min(50, max(1, round(w * (box[3] - box[1]) / (box[2] - box[0]))))
        if corridor['constraints']['height']['kind'] == 'exact':
            h = corridor['constraints']['height']['target']
        design = {**template, 'width': w, 'height': h, 'crop': box, 'fit': 'contain'}
        method = 'majority' if corridor['mode'] == 'color' else 'area'
        raw = images.rasterize(normalized, design, {'id': 'preview', 'method': method, 'threshold': threshold})
        matrix = images.trim_empty(raw, trim) if trim else raw
        share = fine_share(normalized, box, w, design)
        used = used_foreground(matrix, 'empty')
        mapping = {'empty': 0, **{p['id']: i + 1 for i, p in enumerate(palette)}}
        definition = {'width': len(matrix[0]), 'height': len(matrix),
                      'palette': [{'id': mapping[p['id']], 'color': p['rgb'][1:]} for p in palette if p['id'] in used],
                      'solution': [[mapping[v] for v in line] for line in matrix]}
        stray = specks(matrix)
        rows.append({'width': definition['width'], 'height': definition['height'], 'colors': len(used),
                     'specks': stray, 'fine_share': round(share, 4)})
        entries.append((definition, f"{definition['width']} x {definition['height']} · {len(used)} F\n"
                                    f"{stray} Einzelz. · {round(share * 100)} % unter 1 Zelle"))
    return render_sheet(normalized.crop(tuple(box)), entries), rows


def definition_from_cells(puzzle_id, name, design, matrix):
    logic = images.logic_from_matrix(matrix, design)
    definition, _ = authoring_inspection.definition({'puzzle_id': puzzle_id}, design, matrix, logic,
                                                    name, 1, puzzle_id + '.png')
    return definition


class SweepStopped(ValueError):
    """Safe at the worker boundary. Never include OS text or file names."""

    def __init__(self, identifier, definition_sha256, error):
        group = identifier.rsplit('-', 1)[0]
        super().__init__(f'Technical sweep stop group={group} candidate={identifier} '
                         f'definition_sha256={definition_sha256} {self._error(error)}')

    @staticmethod
    def _error(error):
        codes = ''.join(f' {key}={value}' for key in ('errno', 'winerror')
                        if type(value := getattr(error, key, None)) is int)
        return type(error).__name__ + codes

    def cleanup_failed(self, scope, error, *, pending=False):
        # The worker prints str(exc), which excludes Python exception notes.
        action = '. Resolve temporary residue before explicit resume' if pending else ''
        self.args = (f'{self}. {scope} cleanup failed ({self._error(error)}){action}',)


def run(normalized, corridor, template, output, *, puzzle_id, name, count, prefix, profile='line',
        existing_candidate=None, taken=(), sheet=None, prior_hits=None):
    """Screen, rank and certify. Writes one current result directory per chosen candidate.

    ``sheet`` optionally names a contact-sheet PNG outside ``output``.
    For synthetic v2 supply ``prior_hits`` (matrix key to ID, empty on first
    pass) to skip known matrices and keep at most one diagnostic fallback.
    """
    from . import current_tools

    corridor = validate(corridor)
    require(corridor['format'] == FORMAT_V2, 'The sweep needs an approved picross-raster-parameters-v2 corridor')
    require(1 <= count <= MAX_COUNT and isinstance(prefix, str) and ID.fullmatch(prefix) and '-' not in prefix
            and len(prefix) <= 24, 'Invalid sweep count or prefix')
    template = {k: v for k, v in template_design(template, corridor).items() if k in TEMPLATE_KEYS | {'format', 'mode'}}
    started = monotonic()
    duplicates = []

    def known(design, matrix):
        from .raster_inputs import matrix_key
        key = matrix_key(definition_from_cells(puzzle_id, name, design, matrix))
        if key not in prior_hits:
            return False
        duplicates.append(prior_hits[key])
        return True

    screening = screen(normalized, template, corridor, deadline=started + SCREEN_SECONDS,
                       known=known if prior_hits is not None else None)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    candidates, uncertified, chosen = [], 0, []
    occupied = {key.lower() for key in taken} if prior_hits is not None else set()
    rank = 1
    choices = choose(screening['ranked'])
    failures = []
    if prior_hits is not None and screening['solved']:
        choices.extend([r for r in screening['ranked'] if r['status'] == 'stalled'][:1])
    for row in choices:
        if len(candidates) == count:
            break
        if prior_hits is not None:
            if row['status'] != 'solved' and (candidates or row['status'] != 'stalled'):
                break
            while f'{prefix}-{rank}' in occupied:
                rank += 1
        identifier = f'{prefix}-{rank}'
        require(identifier not in taken, 'Sweep candidate ID already occupied: ' + identifier)
        definition = definition_from_cells(puzzle_id, name, row['actual'], row['matrix'])
        duplicate = existing_candidate(definition) if existing_candidate is not None else None
        if duplicate is not None:
            duplicates.append(duplicate)
            continue
        try:
            result = current_tools.raster(definition, output / identifier, mode=corridor['mode'], profile=profile,
                                          **({'check_baseline': True} if prior_hits is not None else {}))
        except OSError as exc:
            if prior_hits is None:
                raise
            # This call exclusively created output. A move may already have
            # succeeded, and earlier ranks in this batch are provisional too.
            from . import catalog_io, current_authoring
            pin = catalog_io.checksum(current_authoring.encoded(definition))
            stop = SweepStopped(identifier, pin, exc)
            try:
                shutil.rmtree(output)
            except OSError as cleanup:
                stop.cleanup_failed('Sweep output', cleanup)
            raise stop from None
        except (Aborted, ValueError, TimeoutExpired) as exc:
            if prior_hits is None:
                raise
            failures.append(str(exc) if isinstance(exc, (Aborted, ValueError)) else type(exc).__name__)
            uncertified += 1
            continue
        if prior_hits is not None and result['status'] != row['status']:
            failures.append(result.get('reason') or result['status'])
            uncertified += 1
            shutil.rmtree(output / identifier)
            continue
        if row['status'] == 'solved' and (not result['certified'] or
                                          (prior_hits is not None and not result['files']['difficulty'])):
            # #1105: an offer always has an independently verified complete proof.
            shutil.rmtree(output / identifier)
            uncertified += 1
            continue
        candidates.append({'id': identifier, 'label': label(row, rank), 'width': row['width'], 'height': row['height'],
                           'import': row['import'], 'method': row['method'], 'threshold': row['threshold'],
                           'clean': row['clean'], 'specks': row['specks'], 'colors': len(row['actual']['palette']),
                           'score': row['score'], 'screen_status': row['status'], **result})
        rank += 1
        chosen.append((definition, caption(identifier, definition, candidates[-1]['label'])))
    if sheet is not None and chosen:
        motif = normalized.crop(tuple(screening['box']))
        render_sheet(motif, chosen).save(sheet, format='PNG')
    summary = {'format': FORMAT, 'status': 'produced' if candidates else 'none', 'crop': screening['box'],
               'trim': screening['trim'], 'otsu': screening['otsu'], 'screened': screening['screened'],
               'filtered': screening['filtered'], 'solved': screening['solved'],
               'duplicates': duplicates, 'uncertified': uncertified, 'seconds': round(monotonic() - started, 3),
               'ranking': [{k: r[k] for k in ('width', 'height', 'import', 'method', 'threshold', 'clean', 'specks',
                                              'status', 'score')}
                           for r in screening['ranked'][:12]],
               'candidates': candidates}
    if prior_hits is not None:
        summary['failures'] = failures
    return summary
