"""Closed approval corridor for regular fixed raster work (#596/C).

v1 approves up to eight exact imports. v2 (#1054) approves a size range: any import
size inside the constraints, cropped to the motif's content box, with empty outer
lines always trimmed on non-exact axes. The v2 minimum binds the import size, not
the trimmed end raster.
"""
import math
from copy import deepcopy
from .authoring_package import require, string
from .contract import digest, exact_keys, integer

FORMAT = 'picross-raster-parameters-v1'
FORMAT_V2 = 'picross-raster-parameters-v2'
FORMATS = (FORMAT, FORMAT_V2)
IMPORT_KEYS = {'width', 'height', 'mode', 'foreground_colors', 'method', 'fit', 'actual_crop'}
V2_KEYS = {'format', 'constraints', 'mode', 'methods', 'source_crop', 'derivation'}
SIDES = ('left', 'top', 'right', 'bottom')
AXIS_SIDES = {'width': ('left', 'right'), 'height': ('top', 'bottom')}
METHODS = ('area', 'contour')  # approval vocabulary; area also covers majority (#1105)


def is_corridor(value):
    return isinstance(value, dict) and value.get('format') in FORMATS


def corridor_mode(p):
    return p['mode'] if p['format'] == FORMAT_V2 else p['imports'][0]['mode']


def trim_axes(p):
    """Axes whose empty outer lines are always removed (v2 only, never exact axes)."""
    if p['format'] != FORMAT_V2:
        return []
    return [axis for axis in ('width', 'height') if p['constraints'][axis]['kind'] != 'exact']


def permissions(p):
    """Derivation permissions in the v1 shape for crop and edit checks."""
    if p['format'] == FORMAT:
        return p['derivation']
    sides = {side for axis in trim_axes(p) for side in AXIS_SIDES[axis]}
    return {**p['derivation'], 'empty_edge_crop': [side for side in SIDES if side in sides]}


def accepts_final(p, key, value):
    """End-raster check. A v2 minimum on a non-exact axis binds only the import."""
    c = p['constraints'][key]
    if p['format'] == FORMAT_V2 and key in AXIS_SIDES and c['kind'] != 'exact':
        return c['maximum'] is None or value <= c['maximum']
    return accepts(c, value)


def covers_import(p, design, method):
    """True when a v2 corridor approves this import design.

    The caller sets ``design['crop']`` to the motif content box (``images.auto_design``).
    """
    require(p['format'] == FORMAT_V2, 'Import coverage by size range requires v2')
    # #1105: an approved area method also covers majority; both assign cells by area,
    # and the corridor approves sizes, mode and colors, not the assignment rule.
    approved = method in p['methods'] or method == 'majority' and 'area' in p['methods']
    return (design['mode'] == p['mode'] and approved and
            all(accepts(p['constraints'][axis], design[axis]) for axis in AXIS_SIDES) and
            accepts(p['constraints']['foreground_colors'], len(design['palette'])) and
            list(design.get('trim', [])) == trim_axes(p))


def require_color_count(mode, count):
    require(mode in ('mono', 'color'), 'Explicit production mode must be mono or color')
    if mode == 'mono':
        integer(count, 1, 1, 'Mono foreground color count')
    else:
        integer(count, 2, 8, 'Color foreground color count')


def used_foreground(matrix, empty=0):
    return {cell for row in matrix for cell in row if cell != empty}


def frame_edges(matrix):
    return dict(left=any(row[0] for row in matrix), right=any(row[-1] for row in matrix),
                top=any(matrix[0]), bottom=any(matrix[-1]))


def frame_failures(edges):
    return [axis for axis, sides in (('width', ('left', 'right')), ('height', ('top', 'bottom')))
            if not any(edges[side] for side in sides)]


def crop_rectangle(crop, width, height, mask, permitted, matrix, *, empty):
    require(isinstance(mask, list) and len(mask) == height and
            all(isinstance(row, list) and len(row) == width and all(type(v) is bool for v in row)
                for row in mask), 'Full boolean protection mask required')
    require(isinstance(crop, list) and len(crop) == 4, 'Cell crop must be one rectangle')
    for value in crop:
        integer(value, 0, 50, 'cell crop')
    left, top, right, bottom = crop
    require(0 <= left < right <= width and 0 <= top < bottom <= height, 'Invalid cell crop rectangle')
    removed = dict(zip(SIDES, (left, top, width - right, height - bottom)))
    require(all(not count or side in permitted for side, count in removed.items()), 'Unapproved empty-edge crop')
    for y, row in enumerate(matrix):
        for x, value in enumerate(row):
            if not (left <= x < right and top <= y < bottom):
                require(value == empty and not mask[y][x], 'Crop removes nonempty or protected reference cell')
    return removed


def edit_rectangle(matrix, mask, crop, edits, permissions, max_changes, colors, *, empty):
    """Apply the same original-coordinate checks to import and current definitions."""
    w, h = len(matrix[0]), len(matrix)
    crop_rectangle(crop, w, h, mask, permissions['empty_edge_crop'], matrix, empty=empty)
    l, t, r, b = crop
    require(isinstance(edits, list) and len(edits) <= max_changes, 'Fixed change budget exceeded')
    require(not edits or permissions['cell_edits'], 'Cell edits not approved')
    allowed = {empty, *colors}
    seen, result = set(), deepcopy(matrix)
    for edit in edits:
        exact_keys(edit, {'x', 'y', 'before', 'after'})
        x, y = integer(edit['x'], 0, w - 1, 'x'), integer(edit['y'], 0, h - 1, 'y')
        require((x, y) not in seen and l <= x < r and t <= y < b, 'Duplicate or cropped edit coordinate')
        seen.add((x, y))
        require(not mask[y][x], 'Protected cell edit')
        require(type(edit['before']) is type(empty) and type(edit['after']) is type(empty) and
                   edit['before'] == matrix[y][x] and edit['after'] in allowed and edit['after'] != edit['before'],
                   'Wrong before, palette value or no-op edit')
        result[y][x] = edit['after']
    return [row[l:r] for row in result[t:b]]


def constraint(value):
    c = exact_keys(value, {'kind', 'target', 'minimum', 'maximum'})
    require(c['kind'] in ('exact', 'approximate', 'open'), 'Unknown constraint kind')
    if c['kind'] == 'open':
        require(c['target'] is None, 'Open constraint has no target')
    else:
        integer(c['target'], 1, 50, 'constraint target')
    for key in ('minimum', 'maximum'):
        if c[key] is not None:
            integer(c[key], 1, 50, key)
    lo, hi = c['minimum'] or 1, c['maximum'] or 50
    require(lo <= hi and (c['target'] is None or lo <= c['target'] <= hi), 'Conflicting constraint bounds')
    return c


def accepts(c, value):
    return ((c['kind'] != 'exact' or value == c['target']) and
            (c['minimum'] is None or value >= c['minimum']) and
            (c['maximum'] is None or value <= c['maximum']))


def validate_features(d):
    require(type(d['cell_edits']) is bool, 'Invalid cell edit permission')
    require(isinstance(d['protected_features'], list) and len(d['protected_features']) <= 64, 'Invalid protected features')
    for feature in d['protected_features']:
        string(feature, 'protected feature')


def validate_v2(value):
    p = exact_keys(value, V2_KEYS)
    exact_keys(p['constraints'], {'width', 'height', 'foreground_colors'})
    for c in p['constraints'].values():
        constraint(c)
    require(p['mode'] in ('mono', 'color'), 'Explicit production mode must be mono or color')
    counts = (1,) if p['mode'] == 'mono' else range(2, 9)
    require(any(accepts(p['constraints']['foreground_colors'], n) for n in counts),
            'Foreground color constraint does not fit the mode')
    methods = p['methods']
    require(isinstance(methods, list) and methods and len(set(methods)) == len(methods) and
            all(m in METHODS for m in methods), 'Expected distinct area/contour methods')
    crop = p['source_crop']
    if crop is not None:
        require(isinstance(crop, list) and len(crop) == 4, 'Invalid source crop')
        for n in crop:
            integer(n, 0, 8192, 'source crop')
        require(crop[0] < crop[2] and crop[1] < crop[3], 'Empty source crop')
    validate_features(exact_keys(p['derivation'], {'cell_edits', 'protected_features'}))
    return p


def validate(value):
    if isinstance(value, dict) and value.get('format') == FORMAT_V2:
        return validate_v2(value)
    p = exact_keys(value, {'format', 'constraints', 'imports', 'derivation'})
    require(p['format'] == FORMAT, 'Unsupported raster parameters')
    exact_keys(p['constraints'], {'width', 'height', 'foreground_colors'})
    for c in p['constraints'].values():
        constraint(c)
    imports = p['imports']
    require(isinstance(imports, list) and 1 <= len(imports) <= 8, 'Expected 1..8 explicit imports')
    seen, modes = set(), set()
    for entry in imports:
        exact_keys(entry, IMPORT_KEYS)
        require(digest(entry) not in seen, 'Duplicate import')
        seen.add(digest(entry))
        for axis in ('width', 'height'):
            integer(entry[axis], 1, 50, axis)
        require_color_count(entry['mode'], entry['foreground_colors'])
        modes.add(entry['mode'])
        for key, c in p['constraints'].items():
            require(accepts(c, entry[key]), 'Import outside constraint: ' + key)
        require(entry['method'] in ('area', 'contour') and entry['fit'] in ('exact', 'contain'), 'Invalid import method/fit')
        crop = entry['actual_crop']
        require(isinstance(crop, list) and len(crop) == 4, 'Invalid image crop')
        for n in crop:
            integer(n, 0, 8192, 'image crop')
        require(crop[0] < crop[2] and crop[1] < crop[3], 'Empty image crop')
    require(len(modes) == 1, 'Mixed modes in corridor')
    d = exact_keys(p['derivation'], {'cell_edits', 'empty_edge_crop', 'protected_features'})
    validate_features(d)
    sides = d['empty_edge_crop']
    require(isinstance(sides, list) and all(s in SIDES for s in sides) and len(sides) == len(set(sides)), 'Invalid crop permissions')
    for axis, forbidden in (('width', {'left', 'right'}), ('height', {'top', 'bottom'})):
        require(p['constraints'][axis]['kind'] != 'exact' or not forbidden.intersection(sides), 'Exact axis forbids crop permission')
    return p


def import_entry(design, matrix, variant):
    return {**{k: design[k] for k in ('width', 'height', 'mode', 'fit')},
            'foreground_colors': len(used_foreground(matrix, 'empty')),
            'method': next(v['method'] for v in design['variants'] if v['id'] == variant),
            'actual_crop': design['crop']}


def result(p, design, matrix, *, empty='empty'):
    values = {'width': design['width'], 'height': design['height'],
              'foreground_colors': len(used_foreground(matrix, empty))}
    for axis in ('width', 'height'):
        integer(values[axis], 1, 50, axis)
    require_color_count(design['mode'], values['foreground_colors'])
    for key in p['constraints']:
        require(accepts_final(p, key, values[key]), 'Final raster outside constraint: ' + key)


def binding(approved, approval):
    require(isinstance(approved, list) and len(approved) == 1, 'New corridor requires exactly one approval object')
    p = validate(approved[0])
    require(digest(p) == digest(approval.get('parameters')), 'Motif approval corridor differs')
    return p


def validate_search(config, width, height):
    c = exact_keys(config, {"max_changes", "max_steps", "max_candidates", "search_seconds",
                               "final_seconds", "search_lines", "final_lines", "seed", "order", "operators"})
    for name, low, high in (("max_changes", 0, width * height),
                            ("max_steps", 0, 1024), ("max_candidates", 1, 128),
                            ("search_lines", 0, 1_000_000), ("final_lines", 0, 1_000_000),
                            ("seed", 0, 2**32 - 1)):
        integer(c[name], low, high, name)
    for name, high in (("search_seconds", 600), ("final_seconds", 120)):
        require(type(c[name]) in (int, float) and math.isfinite(c[name]) and 0 <= c[name] <= high,
                f"{name} must be finite in 0..{high}")
    require(c["order"] == "seeded-frontier-v1" and c["operators"] == ["single-cell"],
            "Unsupported search order/operators")
    return c
