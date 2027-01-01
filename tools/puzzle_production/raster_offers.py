"""Initial offers, isolated evaluation and synthetic PW-B record binding."""
from collections import Counter, defaultdict

from . import current_authoring as current, raster_inputs as inputs
from .authoring_package import require
from .contract import Aborted, digest, exact_keys, integer


def _context(job):
    reveal = next(a for a in job['assets'] if a['id'] == job['selected']['reveal'])
    decision = next(d for d in job['decisions'] if d['scope'] == 'reveal')
    revision = [job['offer']['context_revision']] if job.get('raster_flow') == current.OFFER_FLOW else []
    if job.get('offer', {}).get('approval'):
        revision.append(job['offer']['approval'])
    return digest([*revision, job['puzzle_id'], job['source_commit'], job['title'], job['brief'],
                   current.identity(reveal), reveal['rights'], decision, job['parameters']['approved']])


def _findings(job, key):
    # Include the complete declaration as well as the observation, independent of list order.
    return sorted(digest(f) for f in job['findings'] if f['target'] == key)


def template_binding(job, asset, revision):
    """Bind the AI judgments to this template revision and design context."""
    integer(revision, 1, 1000000, 'template revision')
    fields = [_context(job), current.identity(asset), revision, asset['rights'], asset['review']]
    if job.get('raster_flow') == current.OFFER_FLOW:
        fields.append(_findings(job, asset['id']))
    return digest(fields)


def origin(job, row, kind, palette, protected, source=None, *, fixed=None, stamp=None):
    """Source is None or (immediate ID, template binding or parent origin binding)."""
    reveal = next(a for a in job['assets'] if a['id'] == job['selected']['reveal'])
    data = dict(kind=kind, source=source and source[0], reveal=current.identity(reveal),
                context=digest([_context(job), kind, source, protected]), option=0,
                palette=palette, protected=protected)
    if fixed is not None:
        data['fixed'] = fixed
    if stamp is not None:
        data['stamp'] = stamp
    return _seal(row, data)


def _seal(row, data):
    refs = [row[k] and row[k]['sha256'] for k in ('definition', 'preview', 'proof', 'difficulty')]
    return dict(data, binding=digest([row['id'], data, refs]))


def validate_source(source):
    exact_keys(source, {'candidate', 'revision', 'definition_sha256', 'matrix_sha256',
                        'proof_sha256', 'origin_sha256', 'parameters_sha256',
                        'reveal_sha256', 'template'} | (source.keys() & {'context_sha256', 'basis_sha256'}))
    current.identifier(source['candidate'])
    integer(source['revision'], 1, 1000000, 'revision')
    for key in source:
        if key.endswith('_sha256') and not (key == 'proof_sha256' and source[key] is None):
            current.ap.sha(source[key])
    stamp = source['template']
    if stamp is not None:
        exact_keys(stamp, {'id', 'revision', 'binding', 'sha256'})
        current.identifier(stamp['id'])
        integer(stamp['revision'], 1, 1000000, 'template revision')
        current.ap.sha(stamp['binding'])
        current.ap.sha(stamp['sha256'])


def validate_repair(plan):
    from tools import production_remote_raster as operations

    require(isinstance(plan, dict), 'Expected a repair plan')
    validate_source(plan['source'])
    exact_keys(plan, operations.FIELDS['repair'] | {'feature_cells', 'hypothesis'} | (plan.keys() & {'region', 'reserve'}))
    operations.validate_derivation('repair', plan)
    from . import raster_parameters
    raster_parameters.validate_search(plan['config'], 50, 50)
    current.text(plan['hypothesis'], 'hypothesis', 1024)
    if 'reserve' in plan:
        require(plan['reserve'] is True, 'Explicit reserve required')
    if plan['extra_changes_reason'] is not None:
        current.text(plan['extra_changes_reason'], 'additional changes rationale')
    if 'region' in plan:
        points = plan['region']
        require(isinstance(points, list) and 0 < len(points) <= 2500, 'Invalid repair region')
        for point in points:
            require(isinstance(point, list) and len(point) == 2, 'Invalid repair coordinate')
            for n in point:
                integer(n, 0, 49, 'repair coordinate')
        require(len(set(map(tuple, points))) == len(points), 'Duplicate repair coordinate')
    require('feature_cells' in plan and plan['rationale'].strip() and plan.get('hypothesis', '').strip(),
            'Map all features and state a concrete repair hypothesis and rationale')


def validate_fixed(plan):
    from tools import production_remote_raster as operations

    require(isinstance(plan, dict), 'Expected a fixed plan')
    exact_keys(plan, operations.FIELDS['fixed'] | {'feature_cells'} | (plan.keys() & {'protection'}))
    validate_source(plan['source'])
    operations.validate_derivation('fixed', plan)
    require(plan['rationale'].strip(), 'Describe the concrete fixed change')
    if 'protection' in plan:
        require(plan['protection']['actor'].strip() and plan['protection']['statement'].strip(),
                'Explicit protection declaration required')


def fixed_source(job, row, definition, *, stamp=None):
    data = row['origin']
    template = None
    if data['kind'] == 'correction':
        template = data['fixed']['source']['template']
    elif data['kind'] == 'sweep':
        template = template_ref(current.findings.subjects(job)[data['source']])
    if template:
        asset = current.findings.subjects(job)[template['id']]
        if stamp and data['kind'] == 'sweep':
            from .offer_changes import original
            context = original(job, row['id'])
            if _context(context) == _context(job):
                require(data['context'] == digest([_context(job), 'sweep', (asset['id'], stamp['binding']),
                                                   data['protected']]), 'Different historical template')
        live = template_ref(asset)
        template = stamp or live
        require(template['id'] == live['id'] and template['sha256'] == live['sha256']
                and (template == live or template['revision'] < live['revision']),
                'Different historical template')
    authority = {'context_sha256': _context(job)} if job['offer'].get('approval') else {}
    return dict(**authority, candidate=row['id'], revision=definition['revision'], origin_sha256=data['binding'],
                definition_sha256=row['definition']['sha256'], matrix_sha256=digest(definition['solution']),
                proof_sha256=row['proof'] and row['proof']['sha256'], template=template,
                reveal_sha256=data['reveal']['sha256'], parameters_sha256=digest(job['parameters']['approved']))


def mask_hash(source, cells, feature_cells):
    return current.io.checksum(current.encoded(dict(source=source, cells=cells, feature_cells=feature_cells)))


def _protection(plan, before, parent, features):
    cells, mapping = plan['cells'], plan['feature_cells']
    require(plan['mask_sha256'] == mask_hash(plan['source'], cells, mapping), 'Different protection mask')
    require([m['feature'] for m in mapping] == features, 'Map every approved feature in order')
    anchors = parent['protected']
    for i, item in enumerate(mapping):
        points = item['cells']
        require(all(x < before['width'] and y < before['height'] and cells[y][x] for x, y in points),
                'Feature coordinate must be protected')
        if anchors:
            require([anchors[i]['x'], anchors[i]['y']] in points, 'Missing protected origin anchor')
    if 'fixed' in parent:
        # Keep the entire protected area, including additional empty cells, after translation.
        prior = parent['fixed']
        l, t, r, b = prior.get('crop', [0, 0, before['width'], before['height']])
        require(all(not prior['cells'][y][x] or cells[y-t][x-l]
                    for y in range(t, b) for x in range(l, r)), 'Lost inherited protection')
        for old, new in zip(prior['feature_cells'], mapping):
            require(all([x-l, y-t] in new['cells'] for x, y in old['cells']), 'Lost inherited feature')
    if features and plan['crop'] != [0, 0, before['width'], before['height']]:
        require('protection' in plan, 'Declare protection for this source and crop mask')


def fixed_definition(checked, row, plan):
    """Apply the exact same bounded transformation at admission and on checked originals."""
    from . import editor_raster, raster_parameters as params

    job = checked.job
    before = checked.rasters[row['id']]['definition']
    source = plan['source']
    require(source == fixed_source(job, row, before, stamp=source['template']), 'Different fixed source or corridor')
    option, = job['parameters']['approved']
    permissions = params.permissions(option)
    matrix = params.edit_rectangle(before['solution'], plan['cells'], plan['crop'], plan['edits'],
                                   permissions, plan['max_changes'], {p['id'] for p in before['palette']}, empty=0)
    _protection(plan, before, row['origin'], permissions['protected_features'])
    require(params.used_foreground(matrix) == params.used_foreground(before['solution']), 'Lost palette role')
    after = editor_raster.definition(before, matrix)
    params.result(option, dict(after, mode=option['mode']), matrix, empty=0)
    left, top, _, _ = plan['crop']
    anchors = [dict(p, x=p['x']-left, y=p['y']-top) for p in row['origin']['protected']]
    return after, anchors


def payload_path(job, key, field):
    name = 'preview.png' if field == 'preview' else field + '.json'
    return f'content/authoring/{job["puzzle_id"]}/data/{key}/{name}'


def validate_profile(plan):
    exact_keys(plan, {'source', 'profile', 'rationale'})
    validate_source(plan['source'])
    current.text(plan['rationale'], 'profile rationale')
    require(plan['profile'] in ('line', 'paired') and plan['rationale'].strip(),
            'Expected a profile and concrete rationale')


def proof_data(checked, ref):
    if ref is not None:
        return current.io.json_bytes(checked.bound(ref, 64 * current.LIMIT), 64 * current.LIMIT)


def profile_path(job, plan, field):
    return payload_path(job, plan['source']['candidate'], 'profile-' + digest(plan) + '-' + field)


def _with_proof(row, proof, difficulty=None):
    updated = dict(row, proof=proof, difficulty=difficulty)
    data = dict(row['origin'])
    del data['binding']
    updated['origin'] = _seal(updated, data)
    return updated


def needs_basis(job, source):
    def references(token):
        return all(token[k] == source[k] for k in ('candidate', 'origin_sha256', 'proof_sha256'))
    return (any(references(r['origin']['fixed']['source']) for r in job['rasters'] if 'fixed' in r['origin'])
            or any(references(pin['source']) for pin in job['offer'].get('repair', {}).get('pins', [])))


def profile_delta(previous, plan, proof, difficulty):
    """The entire allowed delta, also reconstructed for interrupted writes."""
    from copy import deepcopy

    draft = deepcopy(previous)
    draft.pop('qualification', None)
    source = plan['source']
    key = source['candidate']
    row = current.findings.subjects(draft)[key]
    require(not row['difficulty'] and source['origin_sha256'] == row['origin']['binding']
            and source['proof_sha256'] == (row['proof'] and row['proof']['sha256']),
            'Stale or already rated profile source')
    require(proof and proof['file'] == profile_path(previous, plan, 'proof')
            and (not difficulty or difficulty['file'] == profile_path(previous, plan, 'difficulty')),
            'Unbound profile output')
    if needs_basis(draft, source):
        row.setdefault('basis_proofs', []).append(row['proof'])
    row.update(_with_proof(row, proof, difficulty), profile_check=plan)
    require(row['origin']['binding'] != source['origin_sha256'], 'Unchanged evidence')
    row['review'].pop('Q-H03', None)
    draft['findings'] = [f for f in draft['findings'] if (f['target'], f['criterion']) != (key, 'Q-H03')]
    if row.pop('screening', None):
        row['screening_revision'] += 1
    if selection_changed(previous, draft):
        draft['offer']['selection_revision'] += 1
    return draft


def check_profile(checked, row):
    """Replay only historical originals still referenced by an immediate child."""
    from . import catalog_rating, verifier
    from .contract import Budget

    job = checked.job
    key = row['id']
    definition = checked.rasters[key]['definition']
    plan = row['profile_check']
    source = plan['source']
    old = _with_proof(row, {'sha256': source['proof_sha256']} if source['proof_sha256'] else None)
    from .offer_changes import at_source
    require(source == fixed_source(at_source(job, source), old, definition, stamp=source['template']), 'Different profile basis')
    proof = proof_data(checked, row['proof'])
    require(proof and proof['status'] in ('solved', 'stalled')
            and (proof['status'] == 'solved') == bool(row['difficulty'])
            and (proof['profile']['id'] == 'paired-lines-color' if plan['profile'] == 'paired'
                 else proof['profile']['id'] == 'full-line-color'),
            'Profile result differs from the commissioned check')
    for field in ('proof', 'difficulty'):
        if row[field]:
            require(row[field]['file'] == profile_path(job, plan, field), 'Different profile path')
    for ref in row.get('basis_proofs', []):
        historical = _with_proof(row, ref)
        pin = fixed_source(job, historical, definition, stamp=source['template'])
        require(needs_basis(job, pin),
                'Unreferenced historical evidence')
        if ref:
            puzzle = catalog_rating.definition(checked.bound(row['definition'], 2 * current.LIMIT))[1]
            original = proof_data(checked, ref)
            require(original['status'] in ('stalled', 'aborted')
                    and verifier.verify(puzzle, original, Budget(300, 1000000))['proof_verified'],
                    'Invalid historical proof')


def fixed_basis(parent, source):
    if parent['origin']['binding'] == source['origin_sha256']:
        return parent
    for ref in parent.get('basis_proofs', []):
        historical = _with_proof(parent, ref)
        if historical['origin']['binding'] == source['origin_sha256']:
            return historical
    raise ValueError('Missing fixed derivation basis')


def mask_identity(plan):
    # The plan hash still binds the exact source at execution. Siblings may
    # cite different proofs but must protect precisely the same cells.
    return digest([plan['cells'], plan['feature_cells']])


def check_mask(job, plan):
    key = plan['source']['candidate']
    mask = mask_identity(plan)
    for pin in job['offer'].get('repair', {}).get('pins', []):
        if pin['source']['candidate'] == key:
            require(pin['mask'] == mask, 'Changed repair protection')
    for row in job['rasters']:
        sibling = row['origin'].get('fixed')
        if sibling and sibling['source']['candidate'] == key:
            require(mask_identity(sibling) == mask, 'Changed bound protection mask')


def check_fixed(checked, row, parent):
    from tools.production_remote_raster import correction_label

    plan = row['origin']['fixed']
    if 'search' in plan:
        from . import offer_repair
        offer_repair.check_successor(checked, parent, row, plan)
    if 'target' in plan:
        from .offer_changes import comparison
        expected = comparison(checked, parent, plan, plan['order_pin'])['after']['definition']
        anchors = parent['origin']['protected']
        require(row['origin']['palette'] == inputs.flow_palette(expected) and row['proof'],
                'Missing palette roles or proof')
        if 'profile_check' not in row:
            proof = proof_data(checked, row['proof'])
            require(proof['status'] in ('solved', 'stalled') and (proof['status'] == 'solved') == bool(row['difficulty']),
                    'Inconsistent palette result')
    else:
        expected, anchors = fixed_definition(checked, parent, plan)
    require(plan['output'] == row['id'] and row['label'] == correction_label(plan)
            and expected == checked.rasters[row['id']]['definition'] and anchors == row['origin']['protected'],
            'Different fixed successor, edit plan or shifted protection')
    fields = ('definition', 'preview') if 'profile_check' in row else ('definition', 'preview', 'proof', 'difficulty')
    for field in fields:
        if row[field]:
            require(row[field]['file'] == payload_path(checked.job, row['id'], field), 'Foreign fixed payload path')
    if row['proof'] and 'profile_check' not in row:
        proof = current.io.json_bytes(checked.bound(row['proof'], 64 * current.LIMIT), 64 * current.LIMIT)
        require(plan['profile'] == 'paired' or not proof['profile']['id'].startswith('paired-'),
                'Unexpected paired proof')


def _check(job, read, reveal, *, asset=None, row=None):
    # Reuse PW-B on one independent set of originals. Never invent a motif choice.
    assets = [reveal] if asset is None else [reveal, asset]
    rasters = [] if row is None else [row]
    targets = {item['id'] for item in assets + rasters}
    part = dict(job, assets=assets, rasters=rasters,
                findings=[f for f in job['findings'] if f['target'] in targets],
                instructions={k: v for k, v in job['instructions'].items() if k in targets})
    return current.Checked(part, read)


def _screen(row, data, screening, job):
    item = dict(row, origin=data)
    if screening is not None:
        item['screening'] = screening
        inputs.validate_screening_evidence(item)
    state = inputs.screening_state(job, item)
    require(state == 'Geeignet', 'Screening: ' + state)


_ERRORS = (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError, Aborted)


def evaluate(job, read, *, templates, origins, screenings, pair, shortlist, decision=None):
    """Check explicit source slots and candidate IDs. See PW-B for the input contract."""
    require('raster_flow' not in job, 'Use the checked record reader for versioned offers')
    return _evaluate(job, read, templates, origins, screenings, pair, shortlist, decision)


def _evaluate(job, read, templates, origins, screenings, pair, shortlist, decision, batch=None):
    require((job['format'] == current.findings.LOCAL or batch is not None and job['format'] == current.findings.LOCAL_V5) and job['operation'] == 'production'
            and job['state'] == 'reveal_review' and not job['blockers'] and job['selected']['reveal']
            and not any(job['selected'][k] for k in ('motif', 'raster', 'background')),
            'Expected an open local reveal context')
    require(len(job['parameters']['approved']) == 1, 'Expected one common corridor')
    corridor = job['parameters']['approved'][0]
    require(corridor.get('format') == current.raster_parameters.FORMAT_V2, 'Expected v2 corridor')
    current.raster_parameters.validate_v2(corridor)
    items = current.findings.subjects(job)
    # The checked v2 batch already enforces its authorized cumulative budget.
    require(len(items) == len(job['assets']) + len(job['rasters']) and (batch is not None or len(job['rasters']) <= 20),
            'Ambiguous candidate IDs or too many rasters')
    reveal = items[job['selected']['reveal']]
    require(reveal['role'] == 'reveal', 'Wrong reveal role')
    if batch is None:
        _check(job, read, reveal)
    require(isinstance(pair, (list, tuple)) and len(pair) == 2, 'Expected two explicit template slots')
    require(isinstance(shortlist, (list, tuple)), 'Expected explicit shortlist')
    for key in [*shortlist, *(k for k in pair if k is not None)]:
        current.identifier(key)
    rows = {r['id']: r for r in job['rasters']}
    errors, valid_templates, template_errors = {}, {}, {}
    groups, matrices, definitions = {}, {}, {}
    for key in sorted({k for k in pair if k is not None}):
        try:
            asset = items[key]
            require(asset['role'] == 'motif', 'Wrong template role')
            stamp = exact_keys(templates[key], {'revision', 'binding'})
            require(stamp['binding'] == template_binding(job, asset, stamp['revision']), 'Stale template evidence')
            checked = batch or _check(job, read, reveal, asset=asset)
            require(checked.qualified(key), 'Missing template qualification or Q-M evidence')
            valid_templates[key] = asset['file']['sha256']
        except _ERRORS as exc:
            template_errors[key] = str(exc)

    # A renamed original can occupy only its first explicit slot.
    slots = {}
    for slot, key in zip(('A', 'B'), pair):
        if key in valid_templates:
            first = slots.setdefault(valid_templates[key], slot)
            if first != slot and batch is not None:
                template_errors[key] = 'Duplicate original of slot ' + first

    from . import offer_changes as changes
    ancestry, palette_groups, checks, sweep_stamps = {}, {}, {}, {}

    def resolve(key, chain):
        if key in ancestry:
            return ancestry[key]
        require(key in rows and key not in chain, 'Missing or cyclic correction source')
        require(key in origins, 'Missing raster origin')
        row, data = rows[key], origins[key]
        require(not {'origin', 'screening', 'correction_basis', 'crop_diagnosis'} & row.keys(),
                'Expected a plain raster')
        kind, parent = data['kind'], data['source']
        basis_job = changes.original(batch.job, key) if batch else job
        option, = basis_job['parameters']['approved']
        source = None
        if kind == 'direct':
            group = None
        elif kind == 'sweep':
            require(parent in templates, 'Missing template')
            asset = items[parent]
            stamp = data.get('stamp') if batch else None
            if batch:
                if 'stamp' not in data:
                    stamp = (changes.legacy_stamp(basis_job, data, asset) if basis_job is batch.job else
                             batch.job['offer']['history'][_context(basis_job)]['stamps'][key])
                require(stamp, 'Missing original template evidence')
                sweep_stamps[key] = stamp
                exact_keys(stamp, {'id', 'revision', 'sha256', 'binding'})
                integer(stamp['revision'], 1, templates[parent]['revision'], 'source template revision')
                require(stamp['id'] == parent and stamp['sha256'] == asset['file']['sha256']
                        and (stamp == template_ref(asset) or stamp['revision'] < templates[parent]['revision']),
                        'Different template original')
            group = parent
            source = (parent, (stamp or templates[parent])['binding'])
        else:
            require(kind == 'correction', 'Unknown source kind')
            group = resolve(parent, chain | {key})
            basis = dict(rows[parent], origin=origins[parent])
            if batch:
                pin = data['fixed']['source']
                require((pin['template']['id'] if pin['template'] else None) == group, 'Wrong template ancestry')
                basis = fixed_basis(basis, pin)
            source = (parent, basis['origin']['binding'])
        expected = origin(basis_job, row, kind, data['palette'], data['protected'], source,
                          fixed=data.get('fixed') if batch else None, stamp=data.get('stamp') if batch else None)
        require(digest(data) == digest(expected), 'Stale or swapped origin')
        checked = batch or _check(job, read, reveal, row=row)
        result = checked.rasters[key]
        definition = result['definition']
        inputs.check_cells(option, definition['solution'], data['palette'], data['protected'],
                           direct=group is None and (not batch or kind == 'direct'),
                           anchors=group is None, diagnostic=True)
        colors = {i: p['rgb'][1:].lower() for i, p in enumerate(data['palette'], 1)}
        require(colors == {p['id']: p['color'].lower() for p in definition['palette']}
                and result['mode'] == option['mode'] and key not in checked.legacy_previews,
                'Wrong palette, mode or preview')
        if kind == 'correction':
            require(batch and 'target' in data['fixed'] or data['palette'] == origins[parent]['palette'], 'Changed correction palette')
            if batch is None:
                checked.rasters[parent] = {'definition': definitions[parent]}
                inputs.check_correction(checked, dict(row, origin=data),
                                        dict(rows[parent], origin=origins[parent]), corridor)
            else:
                check_fixed(changes.replay(checked, basis_job), dict(row, origin=data), basis)
            require(inputs.matrix_key(definition) != inputs.matrix_key(definitions[parent]), 'Unchanged correction')
        if batch:
            if 'profile_check' in row:
                check_profile(checked, dict(row, origin=data))
            elif kind != 'correction' and row['proof']:
                proof = proof_data(checked, row['proof'])
                require(proof['profile']['id'] == 'full-line-color' and proof['status'] != 'contradiction',
                        'Expected initial line evidence')
        # A retained basis needs no positive screening. Check each offer independently.
        definitions[key] = definition
        checks[key] = checked
        ancestry[key] = group
        return group

    def qualify(key):
        parent = resolve(key, set())
        row, data = rows[key], origins[key]
        definition = definitions[key]
        checked = checks[key]
        group = 'direct'
        if parent is not None:
            require(parent in valid_templates, 'Template: ' + template_errors.get(parent, 'Missing or foreign source'))
            group = slots[valid_templates[parent]]
            require(not batch or pair['AB'.index(group)] == parent, 'Unassigned template')
        if batch:
            prior, = changes.original(batch.job, key)['parameters']['approved']
            require(prior['derivation']['protected_features'] == corridor['derivation']['protected_features'],
                    'Different protected features')
            if parent is not None:
                root_id, root = key, data
                while root['kind'] == 'correction':
                    root_id = root['source']
                    root = origins[root_id]
                if changes.original(batch.job, root_id) is batch.job:
                    require(sweep_stamps[root_id] == template_ref(items[parent]), 'Stale template evidence')
                require(prior['source_crop'] == corridor['source_crop']
                        and set(prior['methods']) <= set(corridor['methods']), 'Different sweep permissions')
            direct = data['kind'] == 'direct'
            for axis in ('width', 'height'):
                constraint = corridor['constraints'][axis]
                require(current.raster_parameters.accepts(constraint, definition[axis]) if direct else
                        current.raster_parameters.accepts_final(corridor, axis, definition[axis]), 'Outside current size')
            palette_groups[key] = group
            inputs.check_cells(corridor, definition['solution'], data['palette'], data['protected'],
                               direct=direct, anchors=group == 'direct', diagnostic=True)
        groups[key] = group
        matrices[key] = inputs.matrix_key(definition)
        card = checked.candidates[key]
        try:
            require(not card['technical'], ', '.join(card['technical']))
            require(checked._before_detail(key), 'Blocking finding or missing certification')
            _screen(row, data, screenings.get(key), batch.job if batch else None)
        except _ERRORS as exc:
            errors[key] = str(exc)
        return group

    for key in sorted(rows):
        try:
            qualify(key)
        except _ERRORS as exc:
            errors[key] = str(exc)
    if batch:
        for pin in job['offer'].get('repair', {}).get('pins', []):
            source = pin['source']
            key = pin['candidate'] or source['candidate']
            resolve(key, set())
        batch.palette_groups = palette_groups
    eligible = {k: groups[k] for k in sorted(rows) if k not in errors}
    result = _composition(batch.job if batch else job, eligible, errors, matrices, origins, pair, shortlist, decision)
    if batch is None:
        return dict(result, template_errors=template_errors)
    batch.offer_groups = groups
    batch.resolved_sources = ancestry
    sources = {'direct': reveal['id']}
    for slot, key in zip(('A', 'B'), pair):
        if key in valid_templates and slots[valid_templates[key]] == slot:
            sources[slot] = key
    return dict(result, template_errors=template_errors, sources=sources)


def _composition(job, eligible, errors, matrices, origins, pair, shortlist, decision):
    counts = Counter()
    conflicts = {}
    same = defaultdict(list)
    for key, n in sorted(Counter(shortlist).items()):
        if key not in eligible:
            conflicts[key] = errors.get(key, 'Unknown candidate')
        elif n > 1:
            conflicts[key] = 'Repeated ID'
        else:
            same[matrices[key]].append(key)
    for keys in same.values():
        if len(keys) > 1:
            conflicts.update(dict.fromkeys(keys, 'Duplicate matrix'))
        else:
            counts[eligible[keys[0]]] += 1
    missing = {k: max(0, 2 - counts[k]) for k in ('direct', 'A', 'B')}
    for key in shortlist:
        if key not in conflicts and counts[eligible[key]] > 2:
            conflicts[key] = 'Too many candidates in group ' + eligible[key]
    valid = bool(shortlist) and not conflicts
    complete = valid and not any(missing.values())
    budget = job['budgets']
    remaining = budget['limits']['raster_candidates'] - budget['used']['raster_candidates']
    binding = None
    accepted = False
    if valid and not complete and remaining == 0:
        binding = digest(['accept-subset', pair, budget, [[k, origins[k]['binding']] for k in sorted(shortlist)]])
        if job.get('raster_flow') == current.OFFER_FLOW:
            binding = digest([binding, job['offer']['selection_revision'], _selection(job)])
        if decision is not None:
            try:
                exact_keys(decision, {'scope', 'binding', 'actor', 'statement', 'timestamp_utc'})
                current.human(decision)
                accepted = decision['scope'] == 'accept-subset' and decision['binding'] == binding
            except _ERRORS:
                pass
    return dict(eligible=eligible, rejected=errors, conflicts=conflicts, missing=missing,
                remaining=remaining, complete=complete, subset_binding=binding, subset_accepted=accepted)


def decision_binding(job, scope):
    offer = job['offer']
    key = [current.OFFER_FLOW, job['puzzle_id'], job['source_commit'], scope]
    if 'handover' in offer and scope in ('raster', 'background', 'final', 'integration'):
        from tools.production_offer_detail import decision_binding as selected_binding
        return selected_binding(job, scope)
    if scope == 'budget':
        return digest([*key, job['budgets']['limits']])
    require(scope == 'reveal' and job['selected']['reveal'], 'Only reveal and budget decisions are allowed')
    return reveal_binding(job, job['selected']['reveal'], offer['commission'])


def reveal_binding(job, key, commission):
    """The owner can bind the choice on the unchosen record before AI configuration."""
    asset = current.findings.subjects(job).get(key)
    require(asset and asset['role'] == 'reveal', 'Unknown reveal original')
    return digest([current.OFFER_FLOW, job['puzzle_id'], job['source_commit'], 'reveal', job['title'],
                   job['brief'], current.identity(asset), asset['rights'], commission])


def corridor_fields(corridor):
    return dict(corridor['constraints'], mode=corridor['mode'], methods=corridor['methods'],
                source_crop=corridor['source_crop'], **corridor['derivation'])


def _commission(job, corridor):
    mandate = exact_keys(job['offer']['commission'], {'step', 'fixed', 'open', 'revision'})
    integer(mandate['step'], 2, 2, 'commissioned step')
    integer(mandate['revision'], 1, 1000000, 'commission revision')
    fixed, free = mandate['fixed'], mandate['open']
    actual = corridor_fields(corridor)
    require(isinstance(fixed, dict) and isinstance(free, list) and all(isinstance(k, str) for k in free)
            and len(set(free)) == len(free) and not set(free).intersection(fixed)
            and set(free).union(fixed) == set(actual), 'Identify each fixed and open parameter once')
    if 'approval' in job['offer']:
        from .offer_changes import validate_history
        validate_history(job)
        return
    require(all(digest(v) == digest(actual[k]) for k, v in fixed.items()), 'Changed fixed parameter')


def validate_record(job):
    """Closed synthetic v3/v5 fields. All references remain standard PW-B refs."""
    offer = exact_keys(job['offer'], {'commission', 'context_revision', 'selection_revision',
                                      'pair', 'shortlist', 'decision'} | ({'repair', 'handover', 'context', 'retired_rounds'} & job['offer'].keys())
                                      | ({'approval', 'amendment', 'history'} if 'approval' in job['offer'] else set()))
    for field in ('context_revision', 'selection_revision'):
        integer(offer[field], 1, 1000000, field)
    closed = 'handover' in offer
    require((job['state'] in current.PHASES[6:] if closed else job['state'] == 'reveal_review')
            and bool(job['selected']['raster']) == closed and job['selected']['motif'] is None
            and not job['parameters']['proposed'], 'Invalid synthetic offer phase')
    if 'context' in offer:
        from tools.production_offer_context import validate
        require(closed, 'Missing raster choice')
        validate(job)
    else:
        require(not job['selected']['background'] and (not closed or job['state'] == 'background_review'),
                'Missing context evidence')
    pair, shortlist = offer['pair'], offer['shortlist']
    require(isinstance(pair, list) and len(pair) == 2 and isinstance(shortlist, list)
            and len(shortlist) <= 20, 'Expected explicit slots A/B and shortlist')
    for key in [*shortlist, *(k for k in pair if k is not None)]:
        current.identifier(key)
    decision = offer['decision']
    if decision is not None:
        exact_keys(decision, {'scope', 'binding', 'actor', 'statement', 'timestamp_utc'})
        current.human(decision)
        current.ap.sha(decision['binding'])
        require(decision['scope'] == 'accept-subset', 'Expected subset statement')
    options = job['parameters']['approved']
    if job['selected']['reveal'] is None:
        require('approval' not in offer and not options and offer['commission'] is None and not job['rasters']
                and not shortlist and pair == [None, None] and decision is None
                and all(a['role'] != 'motif' for a in job['assets']), 'Reveal choice and commission required')
    else:
        require(len(options) == 1 and options[0].get('format') == current.raster_parameters.FORMAT_V2,
                'One configured v2 corridor required')
        _commission(job, options[0])
    for asset in job['assets']:
        require(asset['role'] != 'background' or 'context' in offer, 'No background phase in synthetic offers')
        if asset['role'] == 'motif':
            stamp = exact_keys(asset['template'], {'revision', 'binding'})
            integer(stamp['revision'], 1, 1000000, 'template revision')
            if stamp['binding'] is not None:
                current.ap.sha(stamp['binding'])
    masks = {}
    subjects = current.findings.subjects(job)
    for finding in job['findings']:
        decision = finding['decision']
        origin = subjects.get(finding['target'], {}).get('origin')
        if origin and decision and decision['source']:
            source = decision['source']['target']
            require(origin.get('kind') == 'correction' and origin.get('source') == source
                    and decision == current.findings.covered_decision(job, job, source, finding),
                    'Unresolved inherited raster decision')
    for row in job['rasters']:
        require('origin' in row and not {'last_repair', 'crop_diagnosis', 'correction_basis'} & row.keys(),
                'Expected a first-offer origin')
        require(isinstance(row['origin'], dict), 'Expected a raster origin')
        data = exact_keys(row['origin'], {'kind', 'source', 'reveal', 'context', 'option',
                                          'palette', 'protected', 'binding'} |
                          ({'fixed'} if row['origin'].get('kind') == 'correction' else set()) |
                          ({'stamp'} if row['origin'].get('kind') == 'sweep' and 'stamp' in row['origin'] else set()))
        if data['kind'] == 'correction':
            plan = data['fixed']
            if 'target' in plan:
                from .offer_changes import validate_palette
                validate_palette(plan, stored=True)
            elif 'search' in plan:
                validate_repair(plan['search'])
                validate_fixed({k: v for k, v in plan.items() if k != 'search'})
            else:
                validate_fixed(plan)
            current.identifier(data['source'])
            mask = mask_identity(plan)
            require(masks.setdefault(data['source'], mask) == mask, 'Changed bound protection mask')
        if 'profile_check' in row:
            validate_profile(row['profile_check'])
        if 'basis_proofs' in row:
            refs = row['basis_proofs']
            require('profile_check' in row and isinstance(refs, list) and 1 <= len(refs) <= 2
                    and len({digest(ref) for ref in refs}) == len(refs), 'Invalid fixed evidence')
        require(data['kind'] in inputs.SOURCES, 'Unknown raster source')
        if data['kind'] == 'direct':
            require(data['source'] is None, 'Direct raster has a template')
        else:
            current.identifier(data['source'])
        integer(data['option'], 0, 0, 'common corridor')
        reveal = exact_keys(data['reveal'], {'id', 'bytes', 'sha256'})
        current.identifier(reveal['id'])
        integer(reveal['bytes'], 1, 32 * current.LIMIT, 'reveal bytes')
        for value in (reveal['sha256'], data['binding'], data['context']):
            current.ap.sha(value)
        for field, keys, maximum in [('palette', {'id', 'rgb'}, 8), ('protected', {'feature', 'x', 'y', 'value'}, 64)]:
            require(isinstance(data[field], list) and len(data[field]) <= maximum, 'Invalid ' + field)
            for entry in data[field]:
                exact_keys(entry, keys)
                if field == 'palette':
                    current.text(entry['id'], 'palette role', 64)
                    current.text(entry['rgb'], 'palette color', 7)
                else:
                    current.text(entry['feature'], 'protected feature')
                    for key in ('x', 'y', 'value'):
                        integer(entry[key], 0, 49 if key != 'value' else 8, key)
        integer(row['screening_revision'], int('screening' in row), 1000000, 'screening revision')
        if 'screening' in row:
            inputs.validate_screening_evidence(row)
        if 'inspection' in row:
            from tools.production_offer_detail import validate_inspection
            validate_inspection(row)
        for exception in row['exceptions']:
            if exception['criterion'] == 'frame' or exception['criterion'].startswith('palette:'):
                require(exception.get('candidate_id') == row['id']
                        and exception['definition_sha256'] == row['definition']['sha256'],
                        'New frame exception requires explicit current candidate and definition' if exception['criterion'] == 'frame'
                        else 'Palette exception requires explicit current candidate and definition')

    if 'retired_rounds' in offer:
        integer(offer['retired_rounds'], 1, 5, 'retired repair rounds')
        require(offer['context_revision'] >= 3 and job['budgets']['used']['image_corrections'] > 0
                and job['budgets']['used']['repair_rounds'] <= 5, 'Expected a reopened reveal with charged searches')
    if 'repair' in offer:
        from . import offer_repair
        offer_repair.validate_summary(job)
    else:
        require(job['budgets']['used']['repair_rounds'] == offer.get('retired_rounds', 0)
                and not any('search' in r['origin'].get('fixed', {}) for r in job['rasters']),
                'Missing repair charges')
    pins = offer.get('repair', {}).get('pins', [])
    misses = sum(pin['candidate'] is None for pin in pins)
    require(job['budgets']['used']['raster_candidates'] >= len(job['rasters']) + misses + offer.get('retired_rounds', 0),
            'Uncharged raster candidates or repair attempts')
    for pin in pins:
        key = pin['source']['candidate']
        require(masks.setdefault(key, pin['mask']) == pin['mask'], 'Changed repair protection')


def _source_template(items, row):
    # Follow the retained chain even for a rejected draft. Evaluation reports invalid origins.
    seen = set()
    while 'origin' in row and row['id'] not in seen:
        seen.add(row['id'])
        origin = row['origin']
        row = items.get(origin['source'], {})
        if origin['kind'] == 'sweep':
            return row.get('template')
    return None


def add_images(job, order):
    templates = order['phase'] == 'motif'
    images = order['images']
    require(isinstance(images, list) and 0 < len(images) <= 100, 'Expected original images')
    for item in sorted(images, key=lambda row: row['asset']['id']):
        exact_keys(item, {'asset', 'findings'} | ({'slot', 'preview_sha256', 'binding'} if templates else set()))
        asset = item['asset']
        exact_keys(asset, {'id', 'role', 'label', 'file', 'rights', 'review'})
        key = asset['id']
        require(asset['role'] == order['phase'] and asset['file']['file'].endswith('.png')
                and current.own(job['puzzle_id'], asset['file']['file'])
                and key not in current.findings.subjects(job)
                and all(a['file']['file'].casefold() != asset['file']['file'].casefold() for a in job['assets']),
                'Expected a distinct new original')
        require(isinstance(item['findings'], list) and all(f['target'] == key for f in item['findings']),
                'Foreign assessment')
        if templates:
            for finding in item['findings']:
                source = (finding.get('decision') or {}).get('source')
                require(not source or ('correction' in order and source['target'] == order['correction']['id']),
                        'Finding requires the commissioned correction basis')
        job['findings'].extend(item['findings'])
        if templates:
            if item['slot'] is not None:
                require('assignment' not in order and 'correction' not in order,
                        'Use unassigned images with an explicit pair or correction')
                slot = ('A', 'B').index(item['slot'])
                require(job['offer']['pair'][slot] is None, 'Template slot occupied')
                job['offer']['pair'][slot] = key
            require(item['binding'] == template_binding(job, asset, 1), 'Foreign template evidence')
            asset = dict(asset, template=dict(revision=1, binding=item['binding']))
        job['assets'].append(asset)


def _template_basis(job, ref):
    exact_keys(ref, {'id', 'revision', 'sha256', 'binding'})
    current.identifier(ref['id'])
    asset = current.findings.subjects(job).get(ref['id'])
    require(asset and asset.get('role') == 'motif' and digest(ref) == digest(template_ref(asset)),
            'Different template basis')
    return asset


def template_change(previous, job, order, keys):
    fields = order.keys() - keys
    require(fields and fields <= {'images', 'assignment', 'correction', 'reassess', 'image_corrections'}
            and keys <= order.keys(), 'Expected a template operation')
    used = job['budgets']['used']
    limit = job['budgets']['limits']['image_corrections']
    if 'reassess' in order:
        require(fields == {'reassess'}, 'Reassess one retained original separately')
        item = exact_keys(order['reassess'], {'previous', 'review', 'findings', 'binding', 'preview_sha256'})
        asset = _template_basis(job, item['previous'])
        key = asset['id']
        require(isinstance(item['findings'], list) and all(f['target'] == key for f in item['findings']),
                'Foreign assessment')
        job['findings'] = [f for f in job['findings'] if f['target'] != key] + item['findings']
        asset['review'] = item['review']
        revision = asset['template']['revision'] + 1
        require(item['binding'] == template_binding(job, asset, revision), 'Expected next template assessment')
        asset['template'] = dict(revision=revision, binding=item['binding'])
    else:
        if 'image_corrections' in order:
            require('images' in order, 'No image charge for assignment')
            total = order['image_corrections']
            require(type(total) is int and total <= limit, 'Image correction limit reached. New authority required.')
            integer(total, used['image_corrections'], limit, 'cumulative image corrections')
            used['image_corrections'] = total
        if 'correction' in order:
            asset = _template_basis(previous, order['correction'])
            require(previous['budgets']['used']['image_corrections'] < limit,
                    'Image correction limit reached. New authority required.')
            require(used['image_corrections'] > previous['budgets']['used']['image_corrections']
                    and isinstance(order.get('images'), list) and len(order['images']) <= 1,
                    'Charge actual correction rounds and supply at most one successor')
            if order['images']:
                new = order['images'][0]['asset']
                prefix = f"Korrektur von {asset['id']} · "
                require(new['file']['sha256'] != asset['file']['sha256']
                        and new['label'].startswith(prefix) and new['label'][len(prefix):].strip(),
                        'Expected changed bytes and immediate correction label')
            else:
                require('assignment' not in order, 'Failed correction cannot replace a source')
        if 'images' in order and not ('correction' in order and order['images'] == []):
            add_images(job, order)
        if 'assignment' in order:
            assign(previous, job, order['assignment'])
    if selection_changed(previous, job):
        job['offer']['selection_revision'] += 1


def check_template(checked, asset, item, *, reassess=False):
    """Check the original and the target/minimum rendering against the assessment."""
    from tools.production_remote_inspect import motif_raster
    from . import catalog_io as io

    key = asset['id']
    png = checked.bound(asset['file'], 32 * current.LIMIT)
    require(checked.qualified(key) if not reassess else not checked.candidates[key]['missing'],
            'Incomplete template assessment')
    preview = motif_raster(png, checked.job['parameters']['approved'][0])
    require(io.checksum(preview) == item['preview_sha256'], 'Different template preview')


def template_ref(asset):
    return dict(id=asset['id'], sha256=asset['file']['sha256'], **asset['template'])


def pair_refs(job):
    items = current.findings.subjects(job)
    return [template_ref(items[key]) if 'template' in items.get(key, {}) else key
            for key in job['offer']['pair']]


def check_assignment(value):
    exact_keys(value, {'previous', 'pair', 'assessment'})
    for field in ('previous', 'pair'):
        refs = value[field]
        require(isinstance(refs, list) and len(refs) == 2, 'Expected ordered A/B references')
        for ref in refs:
            if ref is None and field == 'previous':
                continue
            exact_keys(ref, {'id', 'revision', 'binding', 'sha256'})
            current.identifier(ref['id'])
            integer(ref['revision'], 1, 1000000, 'template revision')
            current.ap.sha(ref['sha256'])
            if field == 'pair' or ref['binding'] is not None:
                current.ap.sha(ref['binding'])
    assessment = exact_keys(value['assessment'], {'actor', 'statement', 'timestamp_utc'})
    current.human(assessment)
    require(assessment['actor'].strip() and assessment['statement'].strip(),
            'Describe the visual differences of the two abstractions')


def assign(previous, job, value):
    """The trusted AI comparison covers this ordered pair, never a choice of raster."""
    check_assignment(value)
    require(value['previous'] == pair_refs(previous), 'Different previous template pair')
    pair = value['pair']
    require(pair != value['previous'] and pair[0]['sha256'] != pair[1]['sha256'],
            'Expected a changed pair of distinct originals')
    items = current.findings.subjects(job)
    for ref in pair:
        asset = items.get(ref['id'])
        require(asset and asset.get('role') == 'motif' and template_ref(asset) == ref
                and template_binding(job, asset, ref['revision']) == ref['binding'],
                'Foreign or stale template reference')
    job['offer']['pair'] = [r['id'] for r in pair]


def selection_changed(before, after):
    # Keep existing B1 consent digests stable. A changed assigned stamp also
    # expires consent when no raster from that slot made the shortlist.
    return _selection(before) != _selection(after) or pair_refs(before) != pair_refs(after)


def _selection(job):
    offer = job['offer']
    items = current.findings.subjects(job)
    rows = []
    for key in sorted(offer['shortlist']):
        row = items.get(key, {})
        if 'inspection' in row:
            rows.append(row['inspection'])
            if key in job['instructions']:
                rows.append(job['instructions'][key])
        rows.append([key, row.get('origin'), row.get('screening'), row.get('review'),
                     current.qualification.content_identity(row.get('exceptions')),
                     _findings(job, key), _source_template(items, row)])
    return digest([offer['context_revision'], offer['pair'], job['budgets'], rows])


def _change(previous, job, field, changed):
    expected = previous[field] + int(changed)
    require(job[field] == expected, 'Expected ' + field + ' ' + str(expected))


REVEAL_CORRECTION = object()


def reopened_offer(previous):
    old = previous['offer']
    offer = dict(commission=None, context_revision=old['context_revision'] + 1,
                 selection_revision=old['selection_revision'] + 1, pair=[None, None], shortlist=[], decision=None)
    # The old searches depend on discarded rasters. Their cost survives the new basis.
    rounds = previous['budgets']['used']['repair_rounds']
    if rounds:
        offer['retired_rounds'] = rounds
    return offer


def reveal_order(previous, job):
    return REVEAL_CORRECTION, digest(previous), digest({k: v for k, v in job.items() if k != 'qualification'})


def transition(previous, job, *, profile_order=None, repair_order=None, change_order=None, detail_order=None):
    require(job.get('raster_flow') == current.OFFER_FLOW and (not previous or
            previous.get('raster_flow') == current.OFFER_FLOW), 'Cannot change raster flow')
    offer = job['offer']
    validate_record(job)
    if detail_order and detail_order[0] is REVEAL_CORRECTION:
        require(previous and previous['selected']['reveal'] and not previous['integration']
                and not previous['test_only'] and not previous['blockers'] and not job['selected']['reveal']
                and detail_order == reveal_order(previous, job) and offer == reopened_offer(previous),
                'Different commissioned reveal correction')
        return
    require(offer.get('retired_rounds') == (previous and previous['offer'].get('retired_rounds')),
            'Changed retired repair charges')
    if detail_order is not None:
        from tools.production_offer_context import COMMISSION as context_order
        if detail_order[0] is context_order:
            require(previous and 'handover' in previous['offer'] and previous['state'] != 'registered'
                    and detail_order[1:] == (digest(previous), digest({k: v for k, v in job.items() if k != 'qualification'})),
                    'Different commissioned context delta')
            return
        from tools.production_offer_detail import COMMISSION
        require(previous and previous['state'] == 'reveal_review' and
                detail_order == (COMMISSION, digest(previous), digest({k: v for k, v in job.items() if k != 'qualification'})),
                'Different commissioned detail delta')
        if 'handover' in offer and 'approval' in previous['offer']:
            # The open record must justify empty contexts before their
            # profile-only alternatives disappear. Never re-sign history.
            from .offer_changes import validate_history
            validate_history(previous)
            require(all(offer.get(k) == previous['offer'][k] for k in ('history', 'approval', 'amendment')),
                    'Changed historical authority at selection')
        return
    if 'handover' in offer or previous and 'handover' in previous['offer']:
        require(previous == job, 'Closed context or missing commissioned choice')
        return
    if repair_order is None:
        require(offer.get('repair') == (previous and previous['offer'].get('repair'))
                and job['budgets']['used']['repair_rounds'] == (previous['budgets']['used']['repair_rounds'] if previous else 0),
                'Uncommissioned repair or changed rounds')
    else:
        from . import offer_repair
        offer_repair.check_delta(previous, job, repair_order)
    if not previous:
        require(not job['selected']['reveal'] and offer['context_revision'] == offer['selection_revision'] == 1,
                'Start with unchosen reveal originals')
        return
    require(previous['puzzle_id'] == job['puzzle_id'] and previous['source_commit'] == job['source_commit']
            and job['test_only'] is previous['test_only'], 'Changed offer job identity')
    if profile_order is not None:
        validate_profile(profile_order)
        target = current.findings.subjects(job)[profile_order['source']['candidate']]
        expected = profile_delta(previous, profile_order, target['proof'], target['difficulty'])
        require(digest(expected) == digest({k: v for k, v in job.items() if k != 'qualification'}),
                'Different commissioned profile transition')
    old = previous['offer']
    if change_order is not None:
        from .offer_changes import check_delta
        require(not repair_order and not profile_order, 'Single operation only')
        check_delta(previous, job, change_order)
    else:
        require(all(offer.get(k) == old.get(k) for k in ('approval', 'amendment', 'history'))
                and (not old['commission'] or (job['parameters'] == previous['parameters']
                     and offer['context_revision'] == old['context_revision'])),
                'Corridor change requires explicit owner order')
    require(not old['commission'] or offer['commission'], 'Cannot discard the commissioned step')
    if offer['commission']:
        if old['commission']:
            changed = decision_binding(previous, 'reveal') != decision_binding(job, 'reveal')
            _change(old['commission'], offer['commission'], 'revision', changed)
        else:
            require(offer['commission']['revision'] == 1, 'Expected initial commission')
        _change(old, offer, 'context_revision', not old['commission'] or _context(previous) != _context(job))
    else:
        require(offer['context_revision'] == old['context_revision'], 'Unexpected context revision')
    if offer['decision'] and offer['decision'] != old['decision']:
        require(not previous['blockers'] and not job['blockers'], 'Resolve blockers before consent')
    withdrawn = old['decision'] is not None and offer['decision'] is None
    _change(old, offer, 'selection_revision', withdrawn or selection_changed(previous, job))
    before = previous['budgets']
    for key, used in before['used'].items():
        require(job['budgets']['used'][key] >= used and job['budgets']['limits'][key] >= before['limits'][key],
                'Cannot reset or shorten offer budget')
    if before['limits'] != job['budgets']['limits']:
        require(any(d['scope'] == 'budget' for d in job['decisions']), 'Budget increase needs authorization')
    prior = current.findings.subjects(previous)
    items = current.findings.subjects(job)
    require(prior.keys() <= items.keys(), 'Retain originals until choice')
    for key, item in prior.items():
        new = items[key]
        require(item.get('role') == new.get('role'), 'Changed candidate role')
        if item.get('role') == 'motif':
            changed = (any(item[k] != new[k] for k in ('review', 'rights'))
                       or current.identity(item) != current.identity(new)
                       or _findings(previous, key) != _findings(job, key))
            _change(item['template'], new['template'], 'revision',
                    changed or item['template'] != new['template'])
        elif 'origin' in item:
            require(item.get('inspection') == new.get('inspection') and
                    (not item.get('inspection') or item['review'] == new['review'] and
                     _findings(previous, key) == _findings(job, key)), 'Commissioned inspection required')
            _change(item, new, 'screening_revision', item.get('screening') != new.get('screening'))
            if profile_order and key == profile_order['source']['candidate']:
                continue
            require(all(item.get(k) == new.get(k) for k in ('profile_check', 'basis_proofs')),
                    'Uncommissioned profile evidence')
            require(all(current.qualification.content_identity(item[k]) == current.qualification.content_identity(new[k])
                        for k in ('definition', 'preview', 'proof', 'difficulty')), 'New raster revision needs a new ID')
    added = [r for r in job['rasters'] if r['id'] not in prior]
    require(job['budgets']['used']['raster_candidates'] >= before['used']['raster_candidates'] + len(added),
            'Charge each new attempt')
    for row in added:
        require('inspection' not in row and 'profile_check' not in row and 'basis_proofs' not in row, 'Profile requires a predecessor')
        require(row['screening_revision'] == int('screening' in row), 'Expected initial screening revision')
        data = row['origin']
        if data['kind'] == 'correction':
            require(('target' in data['fixed']) == (change_order is not None), 'Uncommissioned palette change')
            require(('search' in data['fixed']) == (repair_order is not None), 'Different correction operation')
            require('origin' in prior.get(data['source'], {}), 'Expected retained immediate correction basis')


def checked_offer(checked):
    """Derive structural source groups and eligibility from this Checked batch only."""
    checked.offer_groups = {}
    checked.resolved_sources = {}
    checked.palette_groups = {}
    job = checked.job
    offer = job['offer']
    if not job['selected']['reveal'] or job['blockers']:
        return dict(ready=False, complete=False, subset_accepted=False, subset_binding=None,
                    eligible={}, rejected={}, conflicts={}, sources={}, template_errors={}, missing=dict(direct=2, A=2, B=2),
                    remaining=job['budgets']['limits']['raster_candidates'] - job['budgets']['used']['raster_candidates'],
                    blockers=job['blockers'] or ['Reveal choice and commission required'])
    rows = job['rasters']
    plain = [{k: v for k, v in r.items() if k not in ('origin', 'screening')} for r in rows]
    context = 'handover' in offer
    source = dict(job, state='reveal_review', selected=dict(job['selected'], raster=None, background=None)) if context else job
    result = _evaluate(dict(source, rasters=plain), checked.read,
                       {a['id']: a['template'] for a in job['assets'] if a['role'] == 'motif'},
                       {r['id']: r['origin'] for r in rows},
                       {r['id']: r['screening'] for r in rows if 'screening' in r},
                       offer['pair'], offer['shortlist'], offer['decision'], batch=checked)
    if 'repair' in offer:
        from . import offer_repair
        offer_repair.check_summary(checked)
    if context:
        from tools.production_offer_detail import check_context
        check_context(checked, result)
        return dict(ready=False, selected=job['selected']['raster'], state=job['state'])
    return dict(result, ready=result['complete'] or result['subset_accepted'], blockers=[])


def _checked_result(checked, previous):
    job, result = checked.job, checked.offer_result
    offer = job['offer']
    if previous:
        if job['offer'].get('approval'):
            prior = current.findings.subjects(previous)
            for row in job['rasters']:
                key = row['id']
                if row.get('screening') and row['screening'] != prior.get(key, {}).get('screening'):
                    require(key in checked.offer_groups and inputs.screening_state(job, row) != 'veraltet',
                            'Stale or incompatible screening')
        newly_listed = set(offer['shortlist']) - set(previous['offer']['shortlist'])
        for row in job['rasters']:
            if row['id'] in newly_listed and ('fixed' in row['origin'] or job['offer'].get('approval')):
                require(row['id'] in result['eligible'] and row['id'] not in result['conflicts'],
                        'List only a distinct, qualified and freshly screened correction')
    if offer['decision'] and offer['decision'] != previous['offer']['decision']:
        require(result['subset_accepted'] and previous['offer']['selection_revision'] == offer['selection_revision']
                and _selection(previous) == _selection(job),
                'Consent requires an exhausted, previously displayed valid subset')
    return result


def read_current(record, read):
    """Check all production originals before displaying a v2 shortlist."""
    from tools.work_publish import local_record
    from . import current_qualification as qualification, work_assets
    current.validate(record, offer_reader=True)
    require(record.get('raster_flow') == current.OFFER_FLOW, 'Expected v2 offer')
    job = record
    external = {}
    if record['format'] in current.PUBLISHED_FORMATS:
        releases = {}
        for ref in current.references(record):
            if 'asset' in ref:
                external[ref['file']] = work_assets.read(ref, 64 * current.LIMIT, releases=releases)
        job = local_record(record)

    def original(name, limit):
        return external[name] if name in external else read(name, limit)

    with qualification.operation(fresh=True):
        checked = current.Checked(job, original, offer_reader=True)
    require(digest(checked.facts) == digest(job['qualification']['facts']), 'Different saved qualification')
    current.check_transition(job, job)
    checked.recheck()
    return checked


def reopen(raw, expected, read, *, published_sha256=None):
    """Recheck a pinned builder result, including synthetic published originals."""
    checked = reopen_checked(raw, expected, read, published_sha256=published_sha256)
    return _checked_result(checked, checked.job)


def reopen_checked(raw, expected, read, *, published_sha256=None, transport=None):
    """Return the same verified local inputs for a subsequent synthetic transition."""
    from tools.work_publish import local_record
    from . import catalog_io as io, work_assets, current_qualification as qualification

    require(io.checksum(raw) == (expected if published_sha256 is None else published_sha256),
            'Different saved record')
    job = current.validate(io.json_bytes(raw, current.LIMIT), synthetic=True)
    require(job.get('raster_flow') == current.OFFER_FLOW and 'qualification' in job, 'Expected saved synthetic record')
    if job['format'] in current.PUBLISHED_FORMATS:
        require(published_sha256 is not None, 'Pin both published and builder records')
        if job['format'] in current.findings.V5:
            require(callable(transport) and transport is not work_assets.get, 'Synthetic original transport required')
        published = job
        job = local_record(published)
        require(io.checksum(current.encoded(job)) == expected, 'Different hydrated record')
        releases, originals = {}, {}
        for ref in current.references(published):
            if 'asset' in ref:
                originals[ref['file']] = work_assets._read(
                    ref, 64 * current.LIMIT, work_assets.get if transport is None else transport, releases=releases)
        def hydrated(name, limit):
            return originals[name] if name in originals else read(name, limit)
    else:
        require(published_sha256 is None, 'Expected published transport')
        hydrated = read
    with qualification.operation(fresh=True):
        checked = current.Checked(job, hydrated, synthetic=True)
    require(digest(checked.facts) == digest(job['qualification']['facts']), 'Different saved qualification')
    current.check_transition(job, job)
    checked.recheck()
    return checked
