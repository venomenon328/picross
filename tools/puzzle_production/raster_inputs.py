"""PW-RASTER-A. Internal synthetic inputs, no regular PW dispatch or choice."""
from copy import deepcopy
from pathlib import Path
from subprocess import TimeoutExpired
import tempfile

from . import authoring_package as ap, raster_parameters as params
from .contract import Aborted, digest, exact_keys, integer
from .image_design import ID, rgb

FORMAT = 'pw-raster-origin/v1'
LIMITS = dict(raster_candidates=20, repair_rounds=5, image_corrections=4)
REGULAR_ROUNDS = 4
DIRECT = 2
FIRST_ROUND = 8


def charge(used, action, *, reserve=False):
    """Charge once at admission, independently of the outcome. No implicit reset."""
    exact_keys(used, set(LIMITS))
    for key, limit in LIMITS.items():
        integer(used[key], 0, limit, key)
    result = dict(used)
    ap.require(action in ('direct', 'sweep', 'fixed', 'rp5', 'screen', 'image'), 'Unknown raster action')
    if action == 'image':
        result['image_corrections'] += 1
    elif action != 'screen':
        result['raster_candidates'] += 1
        if action == 'rp5':
            result['repair_rounds'] += 1
            ap.require(result['repair_rounds'] <= REGULAR_ROUNDS or reserve is True, 'Reserve round required')
    for key, limit in LIMITS.items():
        integer(result[key], 0, limit, key)
    return result


def context(job, option):
    """Stable across siblings. Never expose a motif or another raster to the designer."""
    from . import current_authoring as current
    ap.require(job['test_only'] is True and job['format'] in current.findings.FORMATS
               and job['operation'] == 'production' and job['state'] in ('motif_approved', 'raster_review')
               and job['selected']['raster'] is None, 'Expected synthetic step 3')
    approved = job['parameters']['approved']
    integer(option, 0, len(approved) - 1, 'approved corridor')
    corridor = approved[option]
    ap.require(corridor.get('format') == params.FORMAT_V2, 'Expected v2 corridor')
    assets = {a['id']: a for a in job['assets']}
    decisions = {d['scope']: d for d in job['decisions']}
    rights = []
    for role in ('reveal', 'motif'):
        asset = assets.get(job['selected'][role])
        ap.require(asset and asset['role'] == role and asset['rights'] and role in decisions
                   and decisions[role]['binding'] == current.binding(job, role), 'Missing approved image or rights')
        rights.append(asset['rights'])
    reveal = current.identity(assets[job['selected']['reveal']])
    binding = digest([job['puzzle_id'], job['source_commit'], job['title'], job['brief'], rights,
                      decisions['reveal'], decisions['motif'], option])
    return dict(reveal=reveal, context=binding, corridor=deepcopy(corridor))


def design_context(job, option, palette):
    from . import current_authoring as current
    ctx = context(current.validate(job), option)
    return {**ctx, 'palette': deepcopy(palette), 'context': digest([ctx['context'], job, palette])}


def matrix_key(definition):
    # Ignore label, revision and incidental palette numbering.
    colors = {p['id']: p['color'].lower() for p in definition['palette']}
    return digest([definition['width'], definition['height'], sorted(colors.values()),
                   [[colors.get(cell) for cell in row] for row in definition['solution']]])


def origin(job, row, kind, option, palette, protected, *, parent=None):
    """Seal result refs after generation, including the immediate correction basis."""
    ctx = context(job, option)
    data = dict(format=FORMAT, kind=kind, option=option, palette=palette, protected=protected,
                parent=parent, reveal=ctx['reveal'], context=ctx['context'])
    refs = [row[k]['sha256'] if row[k] else None for k in ('definition', 'preview', 'proof', 'difficulty')]
    return deepcopy(dict(data, binding=digest([row['id'], data, refs])))


def validate_origins(job):
    from . import current_authoring as current
    rows = {r['id']: r for r in job['rasters']}
    direct = initial = 0
    for row in rows.values():
        if 'origin' not in row:
            continue
        data = exact_keys(row['origin'], {'format', 'kind', 'option', 'palette', 'protected',
                                         'parent', 'reveal', 'context', 'binding'})
        kind, parent = data['kind'], data['parent']
        ap.require(kind in ('direct', 'sweep', 'correction'), 'Unknown raster origin')
        direct += kind == 'direct'
        initial += kind in ('direct', 'sweep')
        ap.require(initial <= FIRST_ROUND, 'First round limit exceeded')
        ap.require(direct <= DIRECT and row['proof'] and row['difficulty'], 'Direct limit or missing evidence')
        if kind == 'correction':
            exact_keys(parent, {'id', 'definition_sha256'})
            current.identifier(parent['id'])
            prior = rows.get(parent['id'])
            ap.require(prior and prior is not row and parent['definition_sha256'] == prior['definition']['sha256'],
                       'Invalid correction source')
            source = prior.get('origin')
            ap.require(isinstance(source, dict) and all(source.get(k) == data[k] for k in ('option', 'palette')),
                       'Missing correction origin or changed corridor or palette')
        else:
            ap.require(parent is None, 'Unexpected correction source')
        expected = origin(job, row, kind, data['option'], data['palette'], data['protected'], parent=parent)
        ap.require(data == expected, 'Stale raster origin')


def check_cells(corridor, cells, palette, protected, *, direct):
    from .raster_sweep import palette_negative
    ap.require(isinstance(cells, list) and 1 <= len(cells) <= 50 and isinstance(cells[0], list)
               and 1 <= len(cells[0]) <= 50, 'Invalid matrix dimensions')
    w, h = len(cells[0]), len(cells)
    constraints = corridor['constraints']
    for axis, value in (('width', w), ('height', h)):
        ap.require(params.accepts(constraints[axis], value) if direct else params.accepts_final(corridor, axis, value),
                   'Outside approved size')
    ap.require(isinstance(palette, list) and 1 <= len(palette) <= 8, 'Invalid palette')
    names, colors = [], set()
    for entry in palette:
        exact_keys(entry, {'id', 'rgb'})
        name = entry['id']
        ap.require(isinstance(name, str) and ID.fullmatch(name) and name != 'empty', 'Invalid palette role')
        names.append(name)
        colors.add(rgb(entry['rgb']))
    params.require_color_count(corridor['mode'], len(names))
    ap.require(names == sorted(set(names)) and len(colors) == len(names)
               and (corridor['mode'] != 'mono' or names == ['ink'])
               and params.accepts(constraints['foreground_colors'], len(names))
               and not palette_negative({'palette': palette}, set(names)), 'Invalid palette roles or contrast')
    for line in cells:
        ap.require(isinstance(line, list) and len(line) == w, 'Expected rectangular matrix')
        for cell in line:
            integer(cell, 0, len(names), 'cell ID')
    ap.require(params.used_foreground(cells) == set(range(1, len(names) + 1)), 'Unused foreground')
    ap.require(not params.frame_failures(params.frame_edges(cells)), 'Empty raster frame')
    features = corridor['derivation']['protected_features']
    ap.require(isinstance(protected, list) and len(protected) == len(features), 'Missing feature protection')
    for feature, point in zip(features, protected):
        exact_keys(point, {'feature', 'x', 'y', 'value'})
        integer(point['x'], 0, w - 1, 'protected column')
        integer(point['y'], 0, h - 1, 'protected row')
        integer(point['value'], 0, len(names), 'protected ID')
        ap.require(point['feature'] == feature and cells[point['y']][point['x']] == point['value'],
                   'Protected feature changed')
    return names


def check_correction(checked, row, source, corridor):
    before = checked.rasters[source['id']]['definition']
    after = checked.rasters[row['id']]['definition']
    protected = source['origin']['protected']
    if 'crop_diagnosis' in row:
        # Checked.current_raster already verified the full rectangle, mask and edits.
        crop = row['crop_diagnosis']
        ap.require(crop['before']['sha256'] == source['definition']['sha256']
                   and crop['parameters_sha256'] == digest(corridor)
                   and 'crop' in checked.rasters[row['id']]['diagnostics'], 'Wrong correction crop basis')
        left, top, _, _ = crop['rectangle']
        protected = [dict(p, x=p['x'] - left, y=p['y'] - top) for p in protected]
    else:
        ap.require((before['width'], before['height']) == (after['width'], after['height']),
                   'Correction resize requires verified crop')
        ap.require(corridor['derivation']['cell_edits'] or before['solution'] == after['solution'],
                   'Cell edits not approved')
    ap.require(row['origin']['protected'] == protected, 'Changed correction protection')


def check_results(checked):
    seen = {matrix_key(checked.rasters[r['id']]['definition'])
            for r in checked.job['rasters'] if 'origin' not in r}
    for row in checked.job['rasters']:
        if 'origin' not in row:
            continue
        result = checked.rasters[row['id']]
        definition = result['definition']
        key = matrix_key(definition)
        data = row['origin']
        corridor = checked.job['parameters']['approved'][data['option']]
        check_cells(corridor, definition['solution'], data['palette'], data['protected'], direct=data['kind'] == 'direct')
        expected = {i: p['rgb'][1:].lower() for i, p in enumerate(data['palette'], 1)}
        ap.require(expected == {p['id']: p['color'].lower() for p in definition['palette']}
                   and result['mode'] == corridor['mode'] and row['id'] not in checked.legacy_previews
                   and not checked.candidates[row['id']]['technical'], 'Raster differs from bound result')
        ap.require(key not in seen, 'Duplicate raster')
        seen.add(key)
    # Validate both endpoints before interpreting the source's protected coordinates.
    rows = {r['id']: r for r in checked.job['rasters']}
    for row in rows.values():
        data = row.get('origin')
        if data and data['kind'] == 'correction':
            check_correction(checked, row, rows[data['parent']['id']], checked.job['parameters']['approved'][data['option']])


def direct(checked, option, palette, drafts, *, profile='line'):
    """One or two independent drafts. Return only measured files, never caller evidence."""
    from . import current_authoring as current, current_tools, raster_sweep
    job = checked.job
    ctx = design_context(job, option, palette)
    ap.require(not job['blockers'] and isinstance(drafts, list) and 1 <= len(drafts) <= DIRECT,
               'Expected one or two direct drafts without blockers')
    existing = sum(r.get('origin', {}).get('kind') == 'direct' for r in job['rasters'])
    initial = sum(r.get('origin', {}).get('kind') in ('direct', 'sweep') for r in job['rasters'])
    ap.require(initial + len(drafts) <= FIRST_ROUND and len(job['rasters']) + len(drafts) <= 20,
               'Raster capacity exceeded')
    ap.require(existing + len(drafts) <= DIRECT, 'Too many direct drafts')
    taken = set(current.findings.subjects(job))
    seen = {matrix_key(r['definition']) for r in checked.rasters.values()}
    corridor = ctx['corridor']
    results = []
    checked.recheck()
    for draft in drafts:
        try:
            exact_keys(draft, {'id', 'reveal', 'context', 'palette', 'cells', 'protected'})
            key = draft['id']
            current.identifier(key)
            ap.require(key not in taken, 'Occupied draft ID')
            taken.add(key)
            ap.require(digest(draft['reveal']) == digest(ctx['reveal']) and draft['context'] == ctx['context']
                       and draft['palette'] == palette, 'Wrong reveal, context or palette')
            cells = draft['cells']
            names = check_cells(corridor, cells, palette, draft['protected'], direct=True)
            w, h = len(cells[0]), len(cells)
            rw, rh = checked.image_sizes[ctx['reveal']['id']]
            ap.require(2*w <= rw and 2*h <= rh, 'Reveal too small')
            design = dict(width=w, height=h, mode=corridor['mode'], palette=palette)
            values = ['empty', *names]
            matrix = [[values[cell] for cell in line] for line in cells]
            definition = raster_sweep.definition_from_cells(job['puzzle_id'], job['title'], design, matrix)
            identity = matrix_key(definition)
            ap.require(identity not in seen, 'Duplicate raster')
            seen.add(identity)
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / 'result'
                result = current_tools.raster(definition, output, mode=design['mode'], profile=profile)
                ap.require(result['certified'] and result['files']['difficulty'], 'Incomplete proof or rating')
                files = {k: (output / ref['file']).read_bytes() for k, ref in result['files'].items()}
            data = origin(job, {'id': key, **result['files']}, 'direct', option, palette, draft['protected'])
            results.append(dict(id=key, origin=data, files=files))
        except TimeoutExpired:
            results.append(dict(error='Raster certification timed out'))
        except Aborted:
            results.append(dict(error='Raster certification aborted'))
        except ValueError as exc:
            results.append(dict(error=str(exc)))
    checked.recheck()
    return results
