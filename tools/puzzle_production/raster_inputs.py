"""PW-RASTER-A/B. Direct and swept raster origins, AI screening and the job budget.

A prepared the internal library. B activates it for records that carry
``raster_flow`` (new PW orders only); older records keep their prior meaning.
"""
from copy import deepcopy
from pathlib import Path
from subprocess import TimeoutExpired
import tempfile

from . import authoring_package as ap, raster_parameters as params
from .contract import Aborted, digest, exact_keys, integer
from .image_design import ID, rgb

FORMAT = 'pw-raster-origin/v1'
FLOW = 'pw-raster/v1'
SCREENING = 'pw-raster-screening/v1'
OUTCOMES = ('Geeignet', 'Korrekturbedarf', 'Verwerfen')
SCREENING_MISSING = {'fehlt': 'KI-Sichtung fehlt', 'veraltet': 'KI-Sichtung veraltet',
                     'Korrekturbedarf': 'KI-Sichtung: Korrekturbedarf', 'Verwerfen': 'KI-Sichtung: Verwerfen'}
SOURCES = ('sweep', 'direct', 'correction')
LIMITS = dict(raster_candidates=20, repair_rounds=5, image_corrections=4)
REGULAR_ROUNDS = 4
DIRECT = 2
SWEEP = 6
FIRST_ROUND = 8


def active(job):
    """B: only records created by a new PW order carry the activation marker."""
    return job.get('raster_flow') == FLOW


def charge(used, action, *, reserve=False, limits=LIMITS):
    """Charge once at admission, independently of the outcome. No implicit reset.

    ``limits`` defaults to the technical maxima; a job passes its own bound limits.
    """
    exact_keys(used, set(LIMITS))
    exact_keys(limits, set(LIMITS))
    for key, limit in limits.items():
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
    for key, limit in limits.items():
        ap.require(result[key] <= limit, 'Raster budget exhausted: ' + key)
    return result


def context(job, option, *, open_step=False):
    """Stable across siblings. Never expose a motif or another raster to the designer.

    Bindings stay computable after the choice; only creation needs the open step.
    """
    from . import current_authoring as current
    ap.require((job['test_only'] is True or active(job)) and job['format'] in current.findings.FORMATS
               and job['operation'] == 'production', 'Expected synthetic or activated step 3')
    if open_step:
        ap.require(job['state'] in ('motif_approved', 'raster_review', 'raster_ready')
                   and job['selected']['raster'] is None, 'Expected an open raster choice')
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
    ctx = context(current.validate(job), option, open_step=True)
    return {**ctx, 'palette': deepcopy(palette), 'context': digest([ctx['context'], job, palette])}


def matrix_key(definition):
    # Ignore label, revision and incidental palette numbering.
    colors = {p['id']: p['color'].lower() for p in definition['palette']}
    # For diagnostic palettes equal RGB is possible on distinct logic IDs.
    # Canonical first-use numbering preserves their partition without depending
    # on arbitrary numeric IDs (including when two roles have the same RGB).
    numbering = {}
    matrix = [[0 if not cell else numbering.setdefault(cell, len(numbering) + 1)
               for cell in row] for row in definition['solution']]
    return digest([definition['width'], definition['height'], [colors[key] for key in numbering], matrix])


def origin(job, row, kind, option, palette, protected, *, parent=None, palette_change=None):
    """Seal result refs after generation, including the immediate correction basis."""
    ctx = context(job, option)
    data = dict(format=FORMAT, kind=kind, option=option, palette=palette, protected=protected,
                parent=parent, reveal=ctx['reveal'], context=ctx['context'])
    if palette_change is not None:
        data['palette_change'] = deepcopy(palette_change)
    if 'correction_basis' in row:
        data['correction_basis'] = deepcopy(row['correction_basis'])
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
                                         'parent', 'reveal', 'context', 'binding'} | ({'palette_change', 'correction_basis'} & row['origin'].keys()))
        kind, parent = data['kind'], data['parent']
        ap.require(kind in ('direct', 'sweep', 'correction'), 'Unknown raster origin')
        direct += kind == 'direct'
        initial += kind in ('direct', 'sweep')
        ap.require(initial <= FIRST_ROUND, 'First round limit exceeded')
        # B: an activated sweep or correction draft may still lack evidence; it is never offered then.
        complete = row['proof'] and row['difficulty'] or active(job) and kind != 'direct'
        ap.require(direct <= DIRECT and complete, 'Direct limit or missing evidence')
        if 'screening' in row:
            validate_screening(job, row)
        if kind == 'correction':
            exact_keys(parent, {'id', 'definition_sha256'})
            current.identifier(parent['id'])
            prior = rows.get(parent['id'])
            ap.require(prior and prior is not row and parent['definition_sha256'] == prior['definition']['sha256'],
                       'Invalid correction source')
            source = prior.get('origin')
            ap.require(isinstance(source, dict) and source['option'] == data['option'],
                       'Missing correction origin or changed option')
            if 'palette_change' in data:
                change = exact_keys(data['palette_change'], {'source_palette', 'target', 'mask', 'mask_sha256', 'approved', 'feature_cells', 'pinned'})
                ap.require(active(job) and change['source_palette'] == source['palette'],
                           'Palette correction requires its actual source roles')
                params.validate_v2(change['approved'])
            else:
                ap.require(source['palette'] == data['palette'], 'Changed correction palette')
        else:
            ap.require(parent is None and 'palette_change' not in data, 'Unexpected correction source')
        if 'correction_basis' in row:
            ap.require(active(job) and row['id'] != job['selected']['raster']
                       and data.get('correction_basis') == row['correction_basis'], 'Invalid historical correction basis')
            params.validate_v2(row['correction_basis'])
        expected = origin(job, row, kind, data['option'], data['palette'], data['protected'], parent=parent,
                          palette_change=data.get('palette_change'))
        ap.require(data == expected, 'Stale raster origin')
        lineage(job['rasters'], row['id'])


def check_palette(corridor, palette, *, diagnostic=False):
    from .raster_sweep import palette_negative
    constraints = corridor['constraints']
    ap.require(isinstance(palette, list) and 1 <= len(palette) <= 8, 'Invalid palette')
    names, colors = [], set()
    for entry in palette:
        exact_keys(entry, {'id', 'rgb'})
        name = entry['id']
        ap.require(isinstance(name, str) and ID.fullmatch(name) and name != 'empty', 'Invalid palette role')
        names.append(name)
        colors.add(rgb(entry['rgb']))
    params.require_color_count(corridor['mode'], len(names))
    ap.require(names == sorted(set(names)) and (diagnostic or len(colors) == len(names))
               and (corridor['mode'] != 'mono' or names == ['ink'])
               and params.accepts(constraints['foreground_colors'], len(names))
               and (diagnostic or not palette_negative({'palette': palette}, set(names))), 'Invalid palette roles or contrast')
    return names


def check_cells(corridor, cells, palette, protected, *, direct, anchors=True, diagnostic=False):
    ap.require(isinstance(cells, list) and 1 <= len(cells) <= 50 and isinstance(cells[0], list)
               and 1 <= len(cells[0]) <= 50, 'Invalid matrix dimensions')
    w, h = len(cells[0]), len(cells)
    constraints = corridor['constraints']
    for axis, value in (('width', w), ('height', h)):
        ap.require(params.accepts(constraints[axis], value) if direct else params.accepts_final(corridor, axis, value),
                   'Outside approved size')
    names = check_palette(corridor, palette, diagnostic=diagnostic)
    for line in cells:
        ap.require(isinstance(line, list) and len(line) == w, 'Expected rectangular matrix')
        for cell in line:
            integer(cell, 0, len(names), 'cell ID')
    ap.require(params.used_foreground(cells) == set(range(1, len(names) + 1)), 'Unused foreground')
    ap.require(diagnostic or not params.frame_failures(params.frame_edges(cells)), 'Empty raster frame')
    features = corridor['derivation']['protected_features']
    if not anchors and protected == []:
        # B: an automatic sweep declares no anchors; the visual screening checks the features.
        return names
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
    if 'palette_change' in row['origin']:
        from .editor_raster import palette_target
        change = row['origin']['palette_change']
        approved = change['approved']
        expected = palette_target(before, change['target'])
        ap.require(expected != before, 'Palette correction must change the raster')
        expected['revision'] = before['revision'] + 1
        ap.require(expected == after and row['origin']['palette'] == flow_palette(after),
                   'Palette successor differs from declared transformation')
        params.result(approved, {**after, 'mode': params.corridor_mode(approved)}, after['solution'], empty=0)
        mask = change['mask']
        motif = next(a for a in checked.job['assets'] if a['id'] == checked.job['selected']['motif'])
        from . import current_authoring as current, catalog_io as io
        ap.require(io.checksum(current.encoded({'before_sha256': source['definition']['sha256'],
                                               'motif_sha256': motif['file']['sha256'], 'cells': mask})) == change['mask_sha256'], 'Changed palette protection mask')
        # Numeric IDs of every locked cell and of every origin anchor are immutable.
        params.crop_rectangle([0, 0, before['width'], before['height']], before['width'], before['height'],
                              mask, [], before['solution'], empty=0)
        features = approved['derivation']['protected_features']
        mapping = change['feature_cells']
        ap.require(change['pinned'] in (None, change['mask_sha256']), 'Unapproved palette protection mask')
        if mapping is not None or features and change['pinned'] is None:
            ap.require(isinstance(mapping, list) and sorted(item['feature'] for item in mapping) == sorted(features),
                       'Map every approved protected feature')
            for item in mapping:
                exact_keys(item, {'feature', 'cells'})
                ap.require(isinstance(item['cells'], list) and item['cells'], 'Empty feature coordinates')
                for x, y in item['cells']:
                    integer(x, 0, before['width'] - 1, 'protected column')
                    integer(y, 0, before['height'] - 1, 'protected row')
                    ap.require(mask[y][x], 'Feature coordinate must be protected')
        ap.require(before['solution'] == after['solution'] or approved['derivation']['cell_edits'],
                   'Palette cell edits not approved')
        ap.require(all(not locked or before['solution'][y][x] == after['solution'][y][x]
                       for y, line in enumerate(mask) for x, locked in enumerate(line)), 'Protected palette role changed')
        ap.require('crop_diagnosis' not in row, 'Palette correction cannot resize')
    elif 'crop_diagnosis' in row:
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
        corridor = row.get('correction_basis') or checked.job['parameters']['approved'][data['option']]
        flow = active(checked.job) and data['kind'] != 'direct'
        check_cells(corridor, definition['solution'], data['palette'], data['protected'], direct=data['kind'] == 'direct',
                    anchors=not flow, diagnostic='palette_change' in data)
        expected = {i: p['rgb'][1:].lower() for i, p in enumerate(data['palette'], 1)}
        ap.require(expected == {p['id']: p['color'].lower() for p in definition['palette']}
                   and result['mode'] == corridor['mode'] and row['id'] not in checked.legacy_previews
                   and (flow or 'correction_basis' in row or not checked.candidates[row['id']]['technical']), 'Raster differs from bound result')
        ap.require(key not in seen, 'Duplicate raster')
        seen.add(key)
    # Validate both endpoints before interpreting the source's protected coordinates.
    rows = {r['id']: r for r in checked.job['rasters']}
    for row in rows.values():
        data = row.get('origin')
        if data and data['kind'] == 'correction':
            check_correction(checked, row, rows[data['parent']['id']], row.get('correction_basis') or
                             checked.job['parameters']['approved'][data['option']])


def direct(checked, option, palette, drafts, *, profile='line'):
    """One or two independent drafts. Return only measured files, never caller evidence.

    Each result names ``started``: true once the draft passed its input checks. A started
    attempt is charged once, even when it ends as a duplicate or without a certified proof.
    """
    job = checked.job
    ctx = design_context(job, option, palette)
    ap.require(not job['blockers'] and isinstance(drafts, list) and 1 <= len(drafts) <= DIRECT,
               'Expected one or two direct drafts without blockers')
    existing = sum(r.get('origin', {}).get('kind') == 'direct' for r in job['rasters'])
    initial = sum(r.get('origin', {}).get('kind') in ('direct', 'sweep') for r in job['rasters'])
    ap.require(initial + len(drafts) <= FIRST_ROUND and len(job['rasters']) + len(drafts) <= 20,
               'Raster capacity exceeded')
    ap.require(existing + len(drafts) <= DIRECT, 'Too many direct drafts')
    return _certify_direct(checked, ctx, drafts, profile,
                           lambda row, points: origin(job, row, 'direct', option, palette, points))


def _certify_direct(checked, ctx, drafts, profile, seal):
    from . import current_authoring as current, current_tools, raster_sweep
    job, palette = checked.job, ctx['palette']
    taken = set(current.findings.subjects(job))
    # In v2 only the explicit shortlist arbitrates between different sources.
    existing = checked.rasters.keys()
    if job.get('raster_flow') == current.OFFER_FLOW:
        existing = [r['id'] for r in job['rasters'] if r['origin']['kind'] == 'direct']
    seen = {matrix_key(checked.rasters[k]['definition']) for k in existing}
    corridor = ctx['corridor']
    results = []
    checked.recheck()
    for draft in drafts:
        started = False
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
            started = True
            design = dict(width=w, height=h, mode=corridor['mode'], palette=palette)
            values = ['empty', *names]
            matrix = [[values[cell] for cell in line] for line in cells]
            definition = raster_sweep.definition_from_cells(job['puzzle_id'], job['title'], design, matrix)
            identity = matrix_key(definition)
            if identity in seen:
                failure = dict(error='Duplicate raster', started=started)
                if job.get('raster_flow') == current.OFFER_FLOW:
                    failure['duplicate'] = True
                results.append(failure)
                continue
            seen.add(identity)
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / 'result'
                result = current_tools.raster(definition, output, mode=design['mode'], profile=profile)
                if job.get('raster_flow') == current.OFFER_FLOW:
                    status = result['status']
                    ap.require(status in ('solved', 'stalled', 'aborted') and result['files']['proof']
                               and result['certified'] == bool(result['files']['difficulty']) == (status == 'solved'),
                               'Invalid direct proof or rating')
                else:
                    ap.require(result['certified'] and result['files']['difficulty'], 'Incomplete proof or rating')
                files = {k: ref and (output / ref['file']).read_bytes() for k, ref in result['files'].items()}
            data = seal({'id': key, **result['files']}, draft['protected'])
            results.append(dict(id=key, origin=data, files=files, started=True))
        except TimeoutExpired:
            results.append(dict(error='Raster certification timed out', started=started))
        except Aborted as exc:
            reason = str(exc) if job.get('raster_flow') == current.OFFER_FLOW else ''
            results.append(dict(error=reason or 'Raster certification aborted', started=started))
        except OSError as exc:
            if job.get('raster_flow') != current.OFFER_FLOW:
                raise
            results.append(dict(error='Certification I/O failed: ' + type(exc).__name__, started=started))
        except ValueError as exc:
            results.append(dict(error=str(exc), started=started))
    checked.recheck()
    return results


def flow_palette(definition):
    """B: origin roles of a generated raster in definition ID order (mono ``ink``, else c1..c8)."""
    entries = sorted(definition['palette'], key=lambda p: p['id'])
    ap.require([p['id'] for p in entries] == list(range(1, len(entries) + 1)), 'Unexpected palette numbering')
    if len(entries) == 1 and definition.get('mode', 'mono') == 'mono':
        return [{'id': 'ink', 'rgb': '#' + entries[0]['color'].lower()}]
    return [{'id': f'c{p["id"]}', 'rgb': '#' + p['color'].lower()} for p in entries]


def sources(job):
    """Count raster rows per origin kind (sweep, direct, correction)."""
    counts = dict.fromkeys(SOURCES, 0)
    for row in job['rasters']:
        kind = row.get('origin', {}).get('kind')
        if kind in counts:
            counts[kind] += 1
    return counts


def screening_binding(job, row):
    """Bind one screening to the exact raster, palette, reveal and approved context."""
    data = row['origin']
    preview = row['preview'] and row['preview']['sha256']
    fields = [row['id'], row['definition']['sha256'], preview, data['palette'], data['reveal'],
              data['context'], data['option']]
    if 'screening_revision' in row:
        fields.extend([row['screening_revision'], data['binding']])
        if job and job.get('offer', {}).get('approval'):
            from .raster_offers import _context, _source_template, current
            fields.extend([_context(job), _source_template(current.findings.subjects(job), row)])
    return digest(fields)


def validate_screening(job, row):
    ap.require(active(job) and 'origin' in row, 'Screening requires an activated raster origin')
    validate_screening_evidence(row)


def validate_screening_evidence(row):
    from .authoring_package import sha, string, timestamp
    value = exact_keys(row['screening'], {'format', 'outcome', 'binding', 'actor', 'timestamp_utc'} |
                       ({'invalidated'} & row['screening'].keys()))
    ap.require('invalidated' not in value or value['invalidated'] is True, 'Invalid screening invalidation')
    ap.require(value['format'] == SCREENING and value['outcome'] in OUTCOMES, 'Invalid raster screening')
    sha(value['binding'])
    string(value['actor'], 'screening actor', 128)
    timestamp(value['timestamp_utc'])


def screening_state(job, row):
    """``Geeignet``, ``Korrekturbedarf``, ``Verwerfen``, ``fehlt`` or ``veraltet``."""
    value = row.get('screening')
    if value is None:
        return 'fehlt'
    if 'correction_basis' in row or value.get('invalidated'):
        return 'veraltet'
    if value['binding'] != screening_binding(job, row):
        return 'veraltet'
    return value['outcome']


def screening_missing(job, row):
    state = screening_state(job, row)
    return [] if state == 'Geeignet' else [SCREENING_MISSING[state]]


def screen(job, verdicts, *, actor, timestamp_utc):
    """Record one outcome per named revision. Costs no budget and never selects."""
    ap.require(active(job) and job['operation'] == 'production' and job['selected']['raster'] is None
               and job['state'] in ('raster_review', 'raster_ready'), 'Expected open activated raster offers')
    return _screen(job, verdicts, actor, timestamp_utc)


def _screen(job, verdicts, actor, timestamp_utc):
    ap.require(isinstance(verdicts, list) and 0 < len(verdicts) <= 20, 'Expected 1..20 screening outcomes')
    rows = {r['id']: r for r in job['rasters']}
    seen = set()
    for verdict in verdicts:
        exact_keys(verdict, {'candidate', 'definition_sha256', 'preview_sha256', 'outcome'})
        key = verdict['candidate']
        row = rows.get(key)
        ap.require(row is not None and 'origin' in row and 'correction_basis' not in row and key not in seen, 'Unknown or duplicate screened raster')
        seen.add(key)
        preview = row['preview'] and row['preview']['sha256']
        ap.require(verdict['definition_sha256'] == row['definition']['sha256'] and verdict['preview_sha256'] == preview,
                   'Screened raster changed')
        ap.require(verdict['outcome'] in OUTCOMES, 'Unknown screening outcome')
        row['screening'] = dict(format=SCREENING, outcome=verdict['outcome'], binding=screening_binding(job, row),
                                actor=actor, timestamp_utc=timestamp_utc)
        validate_screening_evidence(row)
    return sorted(seen)


def check_round(job, change, round_number):
    """B: rounds 3 and 4 need a new hypothesis, round 5 the explicit reserve."""
    from . import current_authoring as current
    if not active(job) and job.get('raster_flow') != current.OFFER_FLOW:
        ap.require('hypothesis' not in change and 'reserve' not in change, 'Round fields require an activated job')
        return
    # Round two ceilings (tool maxima, motivated extra changes) keep applying unchanged.
    # The hypothesis enters the plan hash, so an identical plan cannot run twice.
    if round_number >= 3:
        ap.require(isinstance(change.get('hypothesis'), str) and change['hypothesis'].strip(),
                   'Round 3 or later needs a new hypothesis')
    ap.require(round_number <= REGULAR_ROUNDS or change.get('reserve') is True, 'Reserve round required')


def resealed(old, new):
    """B: an origin may only refresh its context or evidence hashes, never its source facts."""
    keep = lambda o: {k: v for k, v in o.items() if k not in ('binding', 'context', 'correction_basis')}
    return isinstance(old, dict) and isinstance(new, dict) and keep(old) == keep(new)


def lineage(rows, key):
    """The selected correction and every immediate original needed to verify it."""
    by_id = {r['id']: r for r in rows}
    keep = set()
    while key is not None:
        ap.require(key in by_id and key not in keep, 'Missing or cyclic correction lineage')
        keep.add(key)
        parent = by_id[key].get('origin', {}).get('parent')
        key = parent['id'] if parent else None
    return keep


def rebind(job, read_definition, *, previous=None):
    """Re-seal current rows; retain colour-incompatible bases under their old approval.

    A historical basis is never offered or screened. A colour-only corridor transition
    can therefore preserve the original bytes and yield a separately qualified successor.
    """
    if not active(job):
        return []
    retired = []
    approved = job['parameters']['approved']
    for row in job['rasters']:
        data = row.get('origin')
        if not data:
            continue
        try:
            corridor = approved[data['option']]
            ap.require(corridor.get('format') == params.FORMAT_V2, 'Expected v2 corridor')
            solution = read_definition(row['definition'])['solution']
            kwargs = dict(direct=data['kind'] == 'direct', anchors=data['kind'] == 'direct',
                          diagnostic='palette_change' in data)
            try:
                check_cells(corridor, solution, data['palette'], data['protected'], **kwargs)
                row.pop('correction_basis', None)
            except ValueError:
                old = row.get('correction_basis') or (previous or [])[data['option']]
                # Preserve only a genuinely colour-incompatible original, not an
                # unrelated invalid size/protection/permission transition.
                comparable = deepcopy(corridor)
                comparable['mode'] = old['mode']
                comparable['constraints']['foreground_colors'] = old['constraints']['foreground_colors']
                ap.require(comparable != corridor, 'Not a colour corridor change')
                # The actual original must still fit the new geometry and anchors.
                # Other explicit permission changes (e.g. allow recolouring cells)
                # govern the new successor, never retroactively the original.
                check_cells(comparable, solution, data['palette'], data['protected'], **kwargs)
                check_cells(old, solution, data['palette'], data['protected'], **kwargs)
                row['correction_basis'] = deepcopy(old)
        except (ValueError, IndexError):
            retired.append(row['id'])
    changed = True
    while changed:
        orphans = [r['id'] for r in job['rasters'] if r['id'] not in retired
                   and (r.get('origin') or {}).get('parent') and r['origin']['parent']['id'] in retired]
        retired.extend(orphans)
        changed = bool(orphans)
    job['rasters'] = [r for r in job['rasters'] if r['id'] not in retired]
    for row in job['rasters']:
        data = row.get('origin')
        if data:
            row['origin'] = origin(job, row, data['kind'], data['option'], data['palette'], data['protected'],
                                   parent=data['parent'], palette_change=data.get('palette_change'))
            if 'screening' in row and (data['context'] != row['origin']['context']
                                      or data.get('correction_basis') != row.get('correction_basis')):
                row['screening']['invalidated'] = True
    return retired
