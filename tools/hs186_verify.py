"""Read native HK-A glyph layers and final board/teaching pixels independently."""
from __future__ import annotations

from io import BytesIO
import json
import math
from pathlib import Path

from p1_preflight import PreflightError, verify_sha256

SIZE = (900, 480)
CHECKED_SIZES = {"minimum": (1.25, 9.04), "narrow": (1.25, 10.20),
                 "small": (1.25, 16), "usual": (1.0, 24)}
LOW_GRADES = {"minimum": 1, "narrow": 2}
COLORS = ("ffffff", "f4eddd", "fff285", "b9e4f4", "b26249", "4776a0", "619b72", "17191b")
TOKENS = ("1", "8", "11", "17", "23", "40", "50", "8")
MATTE = (214, 34, 148)
ALTERNATE = (16, 95, 142)
LAYERS = {
    "background", "underlay", "underlay-alternate", "protection-open", "protection-filled",
    "fill", "open", "filled", "closed-number", "closed", "cross",
}
FINAL = ("open", "filled", "closed-number", "closed")


def require(ok, message):
    if not ok:
        raise PreflightError("HS186: " + message)


def luminance(rgb):
    linear = [v / 12.92 if v <= .04045 else ((v+.055)/1.055)**2.4
              for v in (channel/255 for channel in rgb)]
    return sum(v*w for v, w in zip(linear, (.2126, .7152, .0722)))


def contrast(light, dark):
    return (luminance(light)+.05) / (luminance(dark)+.05)


def mix(over, base, opacity):
    return tuple(round(src*opacity+dst*(1-opacity)) for src, dst in zip(over, base))


def distance(a, b):
    return max(abs(x-y) for x, y in zip(a, b))


def coverage(pixel, color):
    channel = max(range(3), key=lambda c: abs(color[c]-MATTE[c]))
    return (pixel[channel]-MATTE[channel]) / (color[channel]-MATTE[channel])


def pixels(image):
    return list(image.getdata())


def box(sample):
    x, y, w, h = sample['box']
    require(all(math.isfinite(v) for v in (x, y, w, h)) and w > 0 and h > 0,
            'nonempty finite native envelope')
    result = math.floor(x), math.floor(y), math.ceil(x+w), math.ceil(y+h)
    require(0 <= result[0] < result[2] <= SIZE[0] and 0 <= result[1] < result[3] <= SIZE[1],
            'envelope stays on the drawing surface')
    return result


def swatch_geometry(record, image_size):
    require(record['kind'] == 'fixed-swatch', 'explicit fixed drawing isolation')
    require(all(record[k] == list(SIZE) for k in ('client', 'root_viewport', 'render_size', 'board_size'))
            and image_size == SIZE, 'actual fixed swatch client/render/board/PNG dimensions')


def protected_token(crops, color, *, tight):
    # A pixel with identical light ink over two distinct mattes is an opaque
    # sample of the real underlay. Open and positive pixels are read after
    # compositing, including anti-aliasing and the actual canvas modulation.
    opaque = [i for i, (a, b) in enumerate(zip(crops['underlay'], crops['underlay-alternate']))
              if a == b and luminance(a) >= .8]
    require(opaque, 'opaque native underlay over both mattes')
    alphas = [coverage(pixel, color) for pixel in crops['fill']]
    core = [i for i in opaque if alphas[i] >= (.18 if tight else .48)]
    require(core and max(alphas) >= (.20 if tight else .65), 'nonempty original color interior')
    for i in core:
        require(distance(crops['fill'][i], mix(color, MATTE, alphas[i])) <= 2,
                'native standalone fill preserves source RGB')
    # Compare the normal board path with all measured layers on fully covered
    # underlay pixels. The separate proof cannot pass for a board that skips it.
    for normal, protection, alpha in (('open', 'protection-open', 1.0),
                                      ('filled', 'protection-filled', .60)):
        matched = {i for i in opaque if
                   distance(crops[normal][i], mix(color, crops[protection][i],
                                                  max(0, min(1, alphas[i]))*alpha)) <= (4 if tight else 3)}
        require(len(matched.intersection(core)) >= max(1, len(core)*.80),
                'native board uses original fill over protection')
        if tight:
            opaque = [i for i in opaque if i in matched]
    if tight:
        # At this grade the colored fill and edge can share a screen pixel.
        # Check both pairs on the opaque native layer and check the actual
        # composite above, where original RGB also contributes to that pixel.
        ratio_open, ratio_filled = max(
            ((contrast(crops['underlay'][i], crops['protection-open'][i]),
              contrast(crops['underlay'][i], crops['protection-filled'][i]))
             for i in opaque if distance(crops['protection-open'][i],
                                         crops['protection-filled'][i]) >= 12),
            key=min, default=(0, 0))
        require(min(ratio_open, ratio_filled) >= 4.5, 'tight native protection is below 4.5:1')
        return ratio_open, ratio_filled
    ring = [i for i in opaque if alphas[i] <= .20 and
            distance(crops['open'][i], mix(color, crops['protection-open'][i], max(0, alphas[i]))) <= 3 and
            distance(crops['filled'][i], mix(color, crops['protection-filled'][i], .6*max(0, alphas[i]))) <= 3]
    require(ring, 'actual board has visible protection outside the original fill')
    dark_points = [i for i in ring if contrast(crops['underlay'][i], crops['open'][i]) >= 4.5]
    # Use the same contour locations in both statuses. A separate minimum in
    # each image could accidentally measure a different, dark original fill.
    ratio_open = max((contrast(crops['underlay'][i], crops['open'][i]) for i in dark_points), default=0)
    ratio_filled = max((contrast(crops['underlay'][i], crops['filled'][i]) for i in dark_points), default=0)
    require(min(ratio_open, ratio_filled) >= 4.5, 'actual OPEN and positive protection is below 4.5:1')
    require(any(distance(crops['open'][i], crops['filled'][i]) >= 12 for i in dark_points),
            'the visible contour fades, including for white fill')
    require(any(alpha <= .10 and distance(light, MATTE) >= 35 and distance(light, protected) <= 22
                for alpha, light, protected in zip(alphas, crops['underlay'], crops['protection-open'])),
            'the glyph-near light rim is visible, including its antialiased edge')
    return ratio_open, ratio_filled


def cross_pixels(sample, cross, bounds):
    paths = sample['strokes']
    require(len(paths) == 2 and all(len(p) == 4 for p in paths)
            and paths[0][-1][0] > paths[0][0][0] and paths[0][-1][1] > paths[0][0][1]
            and paths[1][-1][0] < paths[1][0][0] and paths[1][-1][1] > paths[1][0][1],
            'two opposed whole-token diagonal strokes')
    left, top, right, bottom = bounds
    width = right-left
    # Probe four tips in the isolated X. Opposite slopes alone in metadata
    # would also accept a native path that drew just one of the diagonals.
    for path in paths:
        for px, py in (path[0], path[-1]):
            x, y = math.floor(px+sample['baseline'][0]), math.floor(py+sample['baseline'][1])
            near = (cross[(j-top)*width+i-left]
                    for j in range(max(top,y-1),min(bottom,y+2))
                    for i in range(max(left,x-1),min(right,x+2)))
            require(any(distance(pixel, MATTE) >= 20 for pixel in near), 'visible native X tip')


def panel(images, samples, *, tight=False):
    from PIL import Image, ImageChops

    require(images['filled'].tobytes() == images['closed-number'].tobytes(),
            'identical FILLED and CLOSED number and protection')
    counts = dict(tokens=0, markers=0, mono=0, ratios=[])
    white_by_slot = {}
    outside = {}
    for name, image in images.items():
        if name == 'background':
            continue
        base = (images['background'] if name in FINAL else
                Image.new('RGB', SIZE, ALTERNATE if name == 'underlay-alternate' else MATTE))
        outside[name] = ImageChops.difference(image, base)
    for sample in samples:
        bounds = box(sample)
        crops = {name: pixels(image.crop(bounds)) for name, image in images.items()}
        for difference in outside.values():
            difference.paste((0,0,0), bounds)
        if not sample['text'].isdecimal():
            require(crops['open'] == crops['filled'] == crops['closed']
                    and crops['open'] != crops['background'] and set(crops['cross']) == {MATTE}
                    and set(crops['underlay']) == {MATTE}, 'nonempty unchanged marker and no X')
            counts['markers'] += 1
            continue
        require(crops['open'] != crops['filled'] and crops['closed'] != crops['filled'],
                'visible fading and a separately visible CLOSED cross')
        cross_pixels(sample, crops['cross'], bounds)
        if sample['color_id'] == 0:
            require(set(crops['underlay']) == {MATTE}, 'monochrome remains unprotected')
            counts['mono'] += 1
            continue
        color = tuple(bytes.fromhex(sample['rgb']))
        counts['ratios'].append(protected_token(crops, color, tight=tight))
        counts['tokens'] += 1
        if sample['group'] == 'permutation':
            white_by_slot[sample['color_id']] = tuple(crops[k] for k in FINAL[:2])
    require(set(white_by_slot) == set(range(1, 9)), 'all eight physical palette slots are sampled')
    # Translating the counter circles by whole pixels can change AA rounding
    # by one RGB code value. The fill RGB is checked independently above.
    for proof in white_by_slot.values():
        require(all(len(actual) == len(reference) and
                    all(distance(a, b) <= 1 for a, b in zip(actual, reference))
                    for actual, reference in zip(proof, white_by_slot[1])),
                'identical critical white RGB and protection at all eight physical palette slots')
    require(all(im.getbbox() is None for im in outside.values()), 'native protection escapes the reported envelope')
    for index, a in enumerate(samples):
        ax, ay, aw, ah = a['box']
        for b in samples[index+1:]:
            bx, by, bw, bh = b['box']
            require(ax+aw <= bx+.001 or bx+bw <= ax+.001 or ay+ah <= by+.001 or by+bh <= ay+.001,
                    'dense neighboring envelopes do not overlap')
    return counts


def small_counters(images, dense):
    # Read the dark 8's two counters and the 0 in 40/50 from the final
    # number pixels. Both axes use the same specimens over different paper.
    for sample in dense:
        slot = sample['color_id']
        if slot not in (6, 7, 8):
            continue
        x, y = map(math.floor, sample['baseline'])
        for layer in ('open', 'filled'):
            image = images[layer]

            def light(dx, dy):
                return luminance(image.getpixel((x + dx, y + dy)))

            if slot == 8:
                upper, waist, lower = (max(light(dx, dy) for dx in (1, 2))
                                       for dy in (-4, -3, -2))
                require(min(upper, lower) - waist >= .07,
                        'two visible counters in the dark 8')
            else:
                require(light(5, -3) - max(light(4, -3), light(7, -3)) >= .20,
                        'visible zero counter in the two-digit token')


def changed_png(image, edit):
    from PIL import Image

    altered = image.copy()
    edit(altered)
    with BytesIO() as candidate:
        altered.save(candidate, format='PNG')
        return Image.open(BytesIO(candidate.getvalue())).convert('RGB')


def closed_counter_control(images, dense):
    sample = next(s for s in dense if s['color_id'] == 8 and s['axis'] == 'row')
    x, y = map(math.floor, sample['baseline'])

    def close_bottom_counter(image):
        for dx in (1, 2):
            image.putpixel((x + dx, y - 2), image.getpixel((x + dx, y - 3)))

    bad = dict(images, open=changed_png(images['open'], close_bottom_counter))
    try:
        small_counters(bad, dense)
    except PreflightError as exc:
        require('two visible counters' in str(exc), 'closed counter reaches the intended oracle')
    else:
        raise PreflightError('HS186 closed counter escaped the raster reader')


def negative_controls(images, samples):
    from PIL import Image

    slot = next(s for s in samples if s['group'] == 'permutation' and s['color_id'] == 7)
    bounds = box(slot)
    controls = []
    halo = images['underlay'].crop(bounds)
    def replace_slot(image):
        # Preserve the actual white fill while removing its light/dark layers.
        fill = pixels(images['fill'].crop(bounds))
        color = (255,255,255)
        crop = images['background'].crop(bounds)
        crop.putdata([mix(color, base, coverage(pixel, color)) for pixel, base in zip(fill, pixels(crop))])
        image.paste(crop, bounds[:2])
    def translucent(image):
        image.paste(Image.blend(halo, Image.new('RGB', halo.size, ALTERNATE), 0.06), bounds[:2])
    variants = (
        ('missing protection outside old slots', 'open', replace_slot, 'native board uses original fill over protection'),
        ('translucent underlay', 'underlay-alternate', translucent, 'opaque native underlay'),
        ('unfaded CLOSED number', 'closed-number', lambda image: image.paste(images['open']),
         'identical FILLED and CLOSED'),
        ('missing CLOSED cross', 'closed', lambda image: image.paste(images['filled']), 'separately visible CLOSED cross'),
        ('protection outside measured hull', 'underlay', lambda image: image.putpixel((3,3), (255,249,235)),
         'native protection escapes'),
    )
    for label, layer, edit, expected in variants:
        bad = {**images, layer: changed_png(images[layer], edit)}
        try:
            panel(bad, samples)
        except PreflightError as exc:
            require(expected in str(exc), 'negative control reached the intended oracle: '+str(exc))
            controls.append(label)
        else:
            raise PreflightError('HS186 negative control escaped: '+label)
    return controls


def verify(directory: Path, *, write=True) -> dict:
    from PIL import Image

    def read(file):
        path = directory/file['file']
        verify_sha256(path,file['sha256'])
        with Image.open(path) as image:
            require(image.size == SIZE and list(image.size) == file['image_size'], 'native PNG size')
            return image.convert('RGB')

    report = json.loads((directory/'hs-native.json').read_text(encoding='utf-8'))
    records = report['records']
    require(report['font_sha256'] == '4031afdb556558ffdecd48488fd1ae7eee857e804f4622ac5154cc7bb0c4cb23',
            'actual selected font bytes')
    require(not report['failures'] and report['display'] != 'headless' and report['renderer'], 'native success')
    require(len(records) == len(CHECKED_SIZES)
            and {r['name']: (r['ui'],r['cell']) for r in records} == CHECKED_SIZES, 'exact native swatch sizes')
    summaries = {}
    controls = []
    for record in records:
        require(record['stable'] and record['fs'] > 0, 'redraw/zoom/fresh-session pixel identity')
        samples = record['samples']
        dense = [s for s in samples if s['group'] == 'dense' and s['text'].isdecimal() and s['color_id'] > 0]
        require(len(samples) == 32 and len(dense) == 16 and
                {(s['axis'],s['color_id'],s['rgb'],s['text']) for s in dense} ==
                {(axis, i+1, rgb, text) for axis in ('row','column')
                 for i,(rgb,text) in enumerate(zip(COLORS,TOKENS))},
                'whole-token and original palette coverage on both axes')
        require(set(record['files']) == LAYERS, 'every unmodified native layer is present')
        images = {layer: read(file) for layer, file in record['files'].items()}
        swatch_geometry(record, images['open'].size)
        tight = record['name'] in LOW_GRADES
        if tight:
            require(record['fs'] == LOW_GRADES[record['name']], 'smallest valid fit grades are exercised')
        counts = panel(images, samples, tight=tight)
        if record['name'] == 'small':
            require(record['fs'] == 6, 'the counter probe uses the review raster grade')
            small_counters(images, dense)
            closed_counter_control(images, dense)
            controls.append('closed lower counter of the dark 8')
        require(counts['markers'] == 5 and counts['mono'] == 1 and counts['tokens'] == 26,
                'nonempty color, mono and marker specimens')
        mixed = [s for s in samples if s['group'] == 'mixed']
        require(len(mixed) == 2 and any(len(set(pixels(images['background'].crop(box(s))))) > 1 for s in mixed),
                'native specimen crosses changing underprint')
        ratios = counts.pop('ratios')
        summaries[record['name']] = dict(fs=record['fs'], pitch=record['pitch'],
            contrast_open=min(pair[0] for pair in ratios), contrast_filled_closed=min(pair[1] for pair in ratios),
            contrast_sample='opaque-layer' if tight else 'composited-contour',
            **counts)
        if record['name'] == 'usual':
            controls.extend(negative_controls(images, samples))
    help_image = read(report['help'])
    a, b = [help_image.crop((x-22,98,x+22,142)) for x in (130,230)]
    require(len(set(pixels(a))) > 12 and a.tobytes() == b.tobytes(), 'real HelpExample draws the same protected white 8')
    result = dict(status='success', swatches=summaries, negative_controls=controls, renderer=report['renderer'])
    if write:
        (directory/'hs-acceptance.json').write_text(json.dumps(result,indent=2)+'\n', encoding='utf-8')
    return result
