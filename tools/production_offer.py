"""Isolated step 2 for synthetic PW-B v3 fixtures. No CLI, publisher or live dispatch."""
from base64 import b64decode, b64encode
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from . import production_remote as remote, production_remote_inspect as inspect
from .production_workspace.inbox_contract import uuid4_text
from .puzzle_production import catalog_io as io, current_authoring as current, images
from .puzzle_production import raster_inputs as inputs, raster_offers as offers, raster_sweep
from .puzzle_production.authoring_builder import authoring_writer, index_value
from .puzzle_production.authoring_build_contract import names
from .puzzle_production.authoring_package import require, sha
from .puzzle_production.contract import digest, exact_keys, integer

WIRE = 'pw-synthetic-offer/v1'


def _order(order, synthetic, *, published):
    require(synthetic is True, 'Explicit synthetic execution required')
    order = io.json_bytes(current.encoded(order), remote.LIMIT)
    exact_keys(order, {'test_only', 'raster_flow', 'request_id', 'puzzle_id', 'source', 'input'})
    require(order['test_only'] is True and order['raster_flow'] == current.OFFER_FLOW, 'Synthetic v2 order required')
    uuid4_text(order['request_id'])
    current.path(order['puzzle_id'])
    source = exact_keys(order['source'], {'main_commit', 'record_sha256', 'published_sha256'})
    remote.check_commit(source['main_commit'])
    sha(source['record_sha256'])
    if published:
        sha(source['published_sha256'])
    else:
        require(source['published_sha256'] is None, 'Expected a local order')
    data = order['input']
    require(isinstance(data, dict) and len(data) == 1, 'Expected a single operation')
    op, value = next(iter(data.items()))
    if op == 'design':
        exact_keys(value, {'palette'})
    elif op == 'direct':
        exact_keys(value, {'context', 'reveal_sha256', 'palette', 'drafts'})
        sha(value['context'])
        remote.validate_direct(dict(reveal_sha256=value['reveal_sha256'], palette=value['palette'],
                                    drafts=value['drafts'], option=0, profile='line'))
    elif op == 'assign':
        offers.check_assignment(value)
    elif op == 'sweep':
        exact_keys(value, {'slot', 'candidate', 'revision', 'binding', 'motif_sha256', 'template', 'count'})
        require(value['slot'] in ('A', 'B'), 'Expected template slot A or B')
        current.identifier(value['candidate'])
        integer(value['revision'], 1, 1000000, 'template revision')
        sha(value['binding'])
        remote.validate_sweep(_sweep_options(value))
    elif op in ('accept_subset', 'raise_budget'):
        fields = {'shortlist', 'subset_binding'} if op == 'accept_subset' else {'previous', 'limit'}
        exact_keys(value, fields | {'declaration'})
        declaration = exact_keys(value['declaration'], {'actor', 'statement', 'timestamp_utc'})
        current.human(declaration)
        require(declaration['actor'].strip() and declaration['statement'].strip(), 'Explicit declaration required')
        if op == 'accept_subset':
            sha(value['subset_binding'])
            require(isinstance(value['shortlist'], list) and 1 <= len(value['shortlist']) <= 6,
                    'Expected displayed shortlist')
            for key in value['shortlist']:
                current.identifier(key)
        else:
            integer(value['previous'], 0, 1000000, 'previous limit')
            integer(value['limit'], value['previous'] + 1, 1000000, 'approved higher limit')
    elif op in ('sheet', 'status'):
        exact_keys(value, set())
    elif op == 'screening':
        exact_keys(value, {'verdicts', 'sheet_sha256', 'actor', 'timestamp_utc'})
        sha(value['sheet_sha256'])
        require(isinstance(value['verdicts'], list), 'Expected verdicts')
        for verdict in value['verdicts']:
            exact_keys(verdict, {'candidate', 'revision', 'screening_revision', 'definition_sha256',
                                 'preview_sha256', 'outcome'})
            for field in ('revision', 'screening_revision'):
                integer(verdict[field], 1, 1000000, field)
        remote.validate_screening(_verdicts(value))
    else:
        require(op == 'shortlist' and isinstance(value, list) and len(value) <= 20, 'Expected explicit shortlist')
        for key in value:
            current.identifier(key)
    return order


def _sweep_options(value):
    return dict(motif_sha256=value['motif_sha256'], template=value['template'], profile='line',
                count=value['count'], prefix='sweep_' + value['slot'].lower())


def _verdicts(value):
    return dict(actor=value['actor'], timestamp_utc=value['timestamp_utc'],
                verdicts=[{k: v for k, v in row.items() if k not in ('revision', 'screening_revision')}
                          for row in value['verdicts']])


def request(order, *, synthetic=False):
    """Encode the commissioned operation. The receiver has its own trusted order."""
    order = _order(order, synthetic, published=True)
    raw = current.encoded(dict(format=WIRE, order_sha256=digest(order), **order))
    require(len(raw) <= remote.LIMIT, 'Oversized synthetic request')
    return raw


def worker(order, envelope, published, root, *, transport, synthetic=False):
    """Verify the complete wire request before accessing the synthetic release."""
    expected = request(order, synthetic=synthetic)
    require(callable(transport) and envelope == expected, 'Different synthetic request or missing transport')
    received = io.json_bytes(envelope, remote.LIMIT)
    del received['format'], received['order_sha256']
    return _execute(received, published, root, transport)


def local(order, predecessor, root, *, synthetic=False):
    return _execute(_order(order, synthetic, published=False), predecessor, root, None)


def _design(checked, palette):
    job = checked.job
    reveal = current.findings.subjects(job)[job['selected']['reveal']]
    corridor = job['parameters']['approved'][0]
    inputs.check_palette(corridor, palette)
    return dict(reveal=current.identity(reveal), palette=palette, corridor=deepcopy(corridor),
                context=digest([offers._context(job), palette]),
                original=checked.bound(reveal['file'], 32 * current.LIMIT))


def _sheet(checked):
    job = checked.job
    require(job['rasters'], 'No rasters to inspect')
    reveal = current.findings.subjects(job)[job['selected']['reveal']]
    members = [dict(candidate=r['id'], definition=r['definition'], label=r['label'])
               for r in sorted(job['rasters'], key=lambda r: r['id'])]
    return inspect.sweep_sheet(checked.bound(reveal['file'], 32 * current.LIMIT), members,
                               lambda ref: checked.bound(ref, 2 * current.LIMIT), title='Abschlussbild')


def _screen(checked, draft, value):
    require(io.checksum(_sheet(checked)) == value['sheet_sha256'], 'Different screening sheet')
    rows = {r['id']: r for r in draft['rasters']}
    for verdict in value['verdicts']:
        key = verdict['candidate']
        require(key in rows and verdict['revision'] == checked.rasters[key]['definition']['revision']
                and verdict['screening_revision'] == rows[key]['screening_revision'] + 1,
                'Different screening revision')
        rows[key]['screening_revision'] += 1
    inputs._screen(draft, **_verdicts(value))


def _charge(job, kind):
    budget = job['budgets']
    budget['used'] = inputs.charge(budget['used'], kind, limits=budget['limits'])


def _append(job, key, label, payload, stage, files, seal):
    row = dict(id=key, label=label, review={}, exceptions=[], screening_revision=0)
    for field, raw in payload.items():
        if raw is None:
            row[field] = None
            continue
        name = f'{key}/' + ('preview.png' if field == 'preview' else field + '.json')
        path = f'content/authoring/{job["puzzle_id"]}/data/{name}'
        source = f'payload-{len(files)}'
        (stage / source).write_bytes(raw)
        row[field] = current.content.ref(path, raw)
        files.append(dict(path=path, source=source, bytes=len(raw), sha256=io.checksum(raw)))
    row['origin'] = seal(row)
    job['rasters'].append(row)


def _direct(checked, job, value, stage, files):
    ctx = _design(checked, value['palette'])
    require(ctx['context'] == value['context'] and ctx['reveal']['sha256'] == value['reveal_sha256'],
            'Different direct design context')
    drafts = [dict(id=d['id'], cells=d['cells'], protected=d['protected'], palette=ctx['palette'],
                   reveal=ctx['reveal'], context=ctx['context']) for d in value['drafts']]

    def seal(row, anchors):
        return offers.origin(job, row, 'direct', ctx['palette'], anchors)

    results = inputs._certify_direct(checked, ctx, drafts, 'line', seal)
    report = []
    for draft, result in zip(value['drafts'], results):
        if result['started']:
            _charge(job, 'direct')
        report.append(dict(id=draft['id'], started=result['started'], error=result.get('error')))
        if 'error' not in result:
            _append(job, draft['id'], draft['label'], result['files'], stage, files,
                    lambda row: seal(row, draft['protected']))
            require(job['rasters'][-1]['origin'] == result['origin'], 'Changed direct evidence')
    return report


def _sweep(checked, job, value, stage, files, sources):
    key = value['candidate']
    require(set(sources) == {'direct', 'A', 'B'} and sources[value['slot']] == key,
            'Expected two distinct qualified templates and the assigned slot')
    asset = current.findings.subjects(job)[key]
    require(asset['template'] == dict(revision=value['revision'], binding=value['binding'])
            and asset['file']['sha256'] == value['motif_sha256'], 'Different template original or assessment')
    prior = {inputs.matrix_key(checked.rasters[r['id']]['definition']): r['id']
             for r in job['rasters'] if r['origin']['kind'] == 'sweep' and r['origin']['source'] == key
             and r['origin'] == offers.origin(job, r, 'sweep', r['origin']['palette'], [],
                                              (key, asset['template']['binding']))}
    normal, _, _ = images.normalize_bytes(checked.bound(asset['file'], 32 * current.LIMIT),
                                          max_bytes=images.MAX_BYTES, max_axis=images.MAX_AXIS,
                                          max_pixels=images.MAX_PIXELS)
    output = stage / 'generated'
    options = _sweep_options(value)
    # Rank each template independently. A2 arbitrates cross-group duplicates
    # on the explicit shortlist, so A/B execution order cannot decide a winner.
    summary = raster_sweep.run(normal, job['parameters']['approved'][0], options['template'], output,
                               puzzle_id=job['puzzle_id'], name=job['title'], count=options['count'],
                               prefix=options['prefix'], taken=current.findings.subjects(job), prior_hits=prior)
    if not summary['candidates']:
        if summary['uncertified']:
            summary['reason'] = 'New hits failed certification or rating'
        elif summary['filtered'].get('time'):
            summary['reason'] = 'Sweep deadline reached without a new certified hit'
        elif summary['duplicates']:
            summary['reason'] = 'No solved alternative beyond previous hits'
        else:
            summary['reason'] = 'No admissible solved raster'
    for candidate in summary.pop('candidates'):
        payload = {field: ref and io.read(output, candidate['id'] + '/' + ref['file'], ref['bytes'])
                   for field, ref in candidate['files'].items()}
        palette = inputs.flow_palette(io.json_bytes(payload['definition'], 2 * current.LIMIT))
        _append(job, candidate['id'], candidate['label'], payload, stage, files,
                lambda row: offers.origin(job, row, 'sweep', palette, [], (key, asset['template']['binding'])))
        _charge(job, 'sweep')
    return summary


def _actions(job, result):
    if result['ready'] or job['blockers']:
        return []
    actions = []
    if result['remaining']:
        actions.append('direct')
        if {'A', 'B'} <= result['sources'].keys():
            actions.append('sweep')
    elif job['budgets']['limits']['raster_candidates'] < 1000000:
        actions.append('raise_budget')
    if job['rasters']:
        actions.append('screening')
    if result['eligible']:
        actions.append('shortlist')
    if result['subset_binding']:
        actions.append('accept_subset')
    return actions


def _decide(draft, result, op, value):
    require(op in _actions(draft, result), 'Owner decision unavailable')
    if op == 'accept_subset':
        require(value['shortlist'] == draft['offer']['shortlist']
                and value['subset_binding'] == result['subset_binding'], 'Different displayed subset')
        draft['offer']['decision'] = dict(scope='accept-subset', binding=value['subset_binding'],
                                          **value['declaration'])
    else:
        limits = draft['budgets']['limits']
        require(limits['raster_candidates'] == value['previous'], 'Different previous budget')
        limits['raster_candidates'] = value['limit']
        draft['decisions'] = [d for d in draft['decisions'] if d['scope'] != 'budget']
        draft['decisions'].append(dict(scope='budget', binding=current.binding(draft, 'budget'),
                                       **value['declaration']))


def _report(checked, result):
    job = checked.job
    cards = {}
    for row in job['rasters']:
        key = row['id']
        facts = checked.rasters[key]
        definition = facts['definition']
        cards[key] = dict(origin=row['origin'], width=definition['width'], height=definition['height'],
                          mode=facts['mode'], colors=len(definition['palette']),
                          difficulty=facts['difficulty'] and facts['difficulty']['rating'],
                          certified=facts['diagnostics']['qualification']['certified'],
                          screening=inputs.screening_state(job, row), revision=definition['revision'],
                          screening_revision=row['screening_revision'],
                          definition_sha256=row['definition']['sha256'], preview_sha256=row['preview']['sha256'])
    shortlist = job['offer']['shortlist']
    valid = [key for key in shortlist if key in result['eligible'] and key not in result['conflicts']]
    return dict(**_source_report(checked), offer=result, candidates=cards, shortlist=shortlist,
                valid=valid, used=job['budgets']['used'], limits=job['budgets']['limits'],
                actions=_actions(job, result),
                decision_needed=not job['blockers'] and not result['ready'] and result['remaining'] == 0,
                state=job['state'], selected=job['selected'])


def _source_report(checked):
    job = checked.job
    templates = {}
    for asset in job['assets']:
        if asset['role'] != 'motif':
            continue
        stamp = asset['template']
        reason = None
        if stamp['binding'] is None:
            reason = 'Missing assessment'
        elif stamp['binding'] != offers.template_binding(job, asset, stamp['revision']):
            reason = 'Stale assessment'
        elif not checked.qualified(asset['id']):
            reason = 'Incomplete Q-M evidence'
        templates[asset['id']] = dict(reference=offers.template_ref(asset), blocker=reason)
    remaining = job['budgets']['limits']['image_corrections'] - job['budgets']['used']['image_corrections']
    available = {t['reference']['sha256'] for t in templates.values() if not t['blocker']}
    source_actions = ['add_template']
    if templates:
        source_actions.append('reassess')
        if remaining:
            source_actions.append('correct_template')
    if len(available) >= 2:
        source_actions.append('assign')
    return dict(templates=templates, pair=offers.pair_refs(job), selection_revision=job['offer']['selection_revision'],
                source_actions=[] if job['blockers'] else source_actions, image_corrections_remaining=remaining,
                image_blocker=None if remaining else 'Image correction limit reached. New authority required.')


def _execute(order, predecessor, root, transport):
    source = order['source']
    pin = source['record_sha256']
    path = current.path(order['puzzle_id'])

    def read(name, limit):
        return io.read(root, name, limit)

    checked = offers.reopen_checked(predecessor, pin, read, published_sha256=source['published_sha256'],
                                    transport=transport)
    job = checked.job
    require(job['puzzle_id'] == order['puzzle_id'] and job['source_commit'] == source['main_commit']
            and job['offer']['commission'], 'Expected the commissioned first offer')
    result = offers._checked_result(checked, job)
    op, value = next(iter(order['input'].items()))

    def recheck():
        checked.recheck()
        if transport is not None:
            for name, raw in checked.raw.items():
                require(read(name, len(raw)) == raw, 'Different local mirror original')

    recheck()
    if op in ('design', 'sheet', 'status'):
        require(io.checksum(read(path, current.LIMIT)) == pin, 'Stale inspection')
        if op == 'status':
            return _report(checked, result)
        require(not job['blockers'], 'Resolve job blockers before inspection')
        if op == 'design':
            return _design(checked, value['palette'])
        sheet = _sheet(checked)
        return dict(sheet=sheet, sheet_sha256=io.checksum(sheet), **_report(checked, result))

    require(not job['blockers'] and (not result['ready'] or op == 'assign'), 'Blocked or ready offer')
    root = io.external(root)
    with authoring_writer(root, [order['puzzle_id']]) as db:
        return _mutate(order, checked, result, root, db, read, recheck)


def _prepare(checked, result, op, value, stage):
    job = checked.job
    path = current.path(job['puzzle_id'])
    draft = deepcopy(job)
    del draft['qualification']
    files, details = [], {}
    if op in ('direct', 'sweep'):
        count = len(value['drafts']) if op == 'direct' else value['count']
        require(count <= result['remaining'], 'Insufficient raster budget')
        if op == 'direct':
            names([d['id'] + '/definition.json' for d in value['drafts']])
            details['direct'] = _direct(checked, draft, value, stage, files)
        else:
            details['sweep'] = _sweep(checked, draft, value, stage, files, result['sources'])
    elif op == 'assign':
        offers.assign(job, draft, value)
        require(all(checked.qualified(key) for key in draft['offer']['pair']), 'Incomplete template evidence')
    elif op in ('accept_subset', 'raise_budget'):
        _decide(draft, result, op, value)
    elif op == 'screening':
        _screen(checked, draft, value)
    else:
        require(set(value) <= checked.rasters.keys(), 'Unknown shortlist ID')
        draft['offer']['shortlist'] = value
    if offers.selection_changed(job, draft):
        draft['offer']['selection_revision'] += 1
    names([current.INDEX, path, *(r['file'] for r in current.references(draft))])
    current.check_transition(job, draft)
    return draft, files, details


def _resume(pending, identity, job, before, stage):
    # Restore only numbered stage files. The builder checks their references,
    # the complete request hash, transition, record and index before writing.
    journal = io.json_bytes(pending, 20 * current.LIMIT)
    recovery = journal.get('recovery')
    require(recovery and recovery['receipt']['order_sha256'] == identity,
            'Another current operation requires its identical order')
    prior = current.encoded(job)
    require(current.encoded(journal['before']) == prior and before in (prior, current.encoded(journal['after'])),
            'Different offer predecessor or interrupted record')
    draft = deepcopy(journal['after'])
    del draft['qualification']
    files = recovery['files']
    require(len(files) == len(recovery['payload']), 'Incomplete offer recovery')
    for i, (item, data) in enumerate(zip(files, recovery['payload'])):
        require(item['source'] == f'payload-{i}', 'Unexpected recovery source')
        raw = b64decode(data, validate=True)
        require(io.checksum(raw) == item['sha256'], 'Changed offer recovery payload')
        (stage / item['source']).write_bytes(raw)
    return draft, files, recovery


def _mutate(order, checked, result, root, db, read, recheck):
    # Hold the builder writer from admission through readback. The journal wins
    # even after the record or the completion receipt has already been installed.
    key = order['puzzle_id']
    pin = order['source']['record_sha256']
    path = current.path(key)
    identity = digest(order)
    pending = io.read(root, f'content/authoring/{key}/.current-operation.json', 20 * current.LIMIT, missing=True)
    before = read(path, current.LIMIT)
    recheck()
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        if pending is not None:
            draft, files, recovery = _resume(pending, identity, checked.job, before, stage)
            details = recovery['receipt']['details']
            if 'assign' in order['input']:
                expected = _prepare(checked, result, 'assign', order['input']['assign'], stage)
                require((draft, files, details) == expected, 'Different interrupted assignment')
        else:
            raw = io.read(db, current.offer_receipt(key), current.LIMIT, missing=True)
            receipt = io.json_bytes(raw, current.LIMIT) if raw is not None else None
            if receipt and receipt['order_sha256'] == identity:
                index = index_value(read(current.INDEX, 8 * current.LIMIT))
                require(any(row['record'] == path for row in index['entries']), 'Missing saved offer index entry')
                saved = offers.reopen_checked(before, receipt['record_sha256'], read)
                fresh = offers._checked_result(saved, saved.job)
                return dict(status='reused', record_sha256=receipt['record_sha256'],
                            **receipt['details'], **_report(saved, fresh))
            require(io.checksum(before) == pin, 'Stale offer order')
            op, value = next(iter(order['input'].items()))
            draft, files, details = _prepare(checked, result, op, value, stage)
            recovery = dict(receipt=dict(order_sha256=identity, details=details), files=files,
                            payload=[b64encode(io.read(stage, item['source'], item['bytes'])).decode('ascii')
                                     for item in files])
        recheck()
        require(read(path, current.LIMIT) == before, 'Offer record changed during preparation')
        built = current._build_locked(dict(format=current.REQUEST, expected=pin, record=draft, files=files),
                                      stage, root, synthetic=True, recovery=recovery, receipt_root=db)
    saved = offers.reopen_checked(read(path, current.LIMIT), built['record_sha256'], read)
    fresh = offers._checked_result(saved, saved.job)
    require(fresh == built['offer'], 'Different saved offer')
    return dict(status=built['status'], record_sha256=built['record_sha256'], **details, **_report(saved, fresh))
