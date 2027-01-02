"""Shared v5 first-offer continuation. No live entry point or transport."""
from copy import deepcopy
from pathlib import Path

from . import production_offer as ops
from .puzzle_production import catalog_io as io, current_authoring as current, offer_delivery
from .puzzle_production import raster_inputs as inputs, raster_offers as offers
from .puzzle_production.authoring_build_contract import names
from .puzzle_production.authoring_builder import authoring_writer, index_value
from .puzzle_production.authoring_package import require
from .puzzle_production.contract import digest, exact_keys, integer


def _basis(order, predecessor, root, read, transport):
    source = order['source']
    published = source['published_sha256']
    require((transport is None) == (published is None), 'Different original route')
    fixture = order['test_only']
    ops._order(_operation(order, source, dict(status={})), fixture, managed=not fixture, published=published is not None)
    prior = ops._reopen(order, predecessor, source['record_sha256'], read,
                        published_sha256=published, transport=transport)
    job = prior.job
    require(job['format'] == current.findings.LOCAL_V5 and job['test_only'] is fixture
            and job['puzzle_id'] == order['puzzle_id'] and job['source_commit'] == source['main_commit']
            and job['state'] == 'reveal_review' and not job['blockers']
            and job['selected']['reveal'] and job['offer']['commission']
            and job['offer']['pair'] == [None, None] and not job['offer']['shortlist']
            and not any(a['role'] == 'motif' for a in job['assets'])
            and len(job['parameters']['approved']) == 1
            and job['parameters']['approved'][0]['derivation']['protected_features'],
            'Expected the commissioned private v5 direct predecessor')
    if fixture:
        offer_delivery.fixture(root, job)
    rows = job['rasters']
    require(len(rows) == 2 and all(r['origin']['kind'] == 'direct' and prior.offer_groups.get(r['id']) == 'direct'
            and r['proof'] and r['difficulty'] and prior._before_detail(r['id']) for r in rows)
            and len({inputs.matrix_key(prior.rasters[r['id']]['definition']) for r in rows}) == 2,
            'Expected two distinct certified direct drafts')
    require(all(read(n, len(raw)) == raw for n, raw in prior.raw.items()), 'Changed direct originals')
    return prior


def _operation(order, source, data):
    return {k: order[k] for k in ('request_id', 'test_only', 'raster_flow', 'puzzle_id')} | dict(source=source, input=data)


def _templates(prior, order, originals, stage, read):
    job = deepcopy(prior.job)
    del job['qualification']
    images = deepcopy(order['images'])
    require(isinstance(images, list) and len(images) == 2 and {i['slot'] for i in images} == {'A', 'B'},
            'Expected exactly A and B')
    offers.template_change(prior.job, job, dict(phase='motif', images=images,
                           image_corrections=order['image_corrections']), {'phase'})
    require(len(set(job['offer']['pair'])) == 2 and set(originals) == set(job['offer']['pair']),
            'Different A/B inventory')
    names([current.INDEX, current.path(job['puzzle_id']), *(r['file'] for r in current.references(job))])
    files, added = [], {}
    for item in images:
        asset = item['asset']
        ref = asset['file']
        raw = originals[asset['id']]
        path = ref['file']
        require(type(raw) is bytes and not any(part.startswith('.') for part in path.split('/'))
                and read(path, 32 * current.LIMIT, missing=True) is None
                and not any(f.get('decision') for f in item['findings'])
                and ops._stage(path, raw, stage, files) == ref, 'Different original or authority')
        added[path] = raw

    def combined(name, limit):
        return added[name] if name in added else read(name, limit)

    with current.qualification.operation(fresh=True):
        checked = current.Checked(job, combined, synthetic=job['test_only'], offer_writer=not job['test_only'])
    require(set(checked.offer_result['sources']) == {'direct', 'A', 'B'}, 'Expected distinct qualified templates')
    for item in images:
        asset = item['asset']
        key = current.qualification.key(job, asset, 'motif', [asset['file'], asset.get('profile')])
        require(checked.facts[key]['mime'] == 'image/png', 'Expected a PNG original')
        offers.check_template(checked, asset, item)
    for slot in 'AB':
        ops.raster_sweep.template_design(order['templates'][slot], job['parameters']['approved'][0])
    checked.recheck()
    current.check_transition(prior.job, job)
    return job, files


def _sweep(order, checked, slot, count):
    key = checked.offer_result['sources'][slot]
    asset = current.findings.subjects(checked.job)[key]
    return dict(sweep=dict(slot=slot, candidate=key, **asset['template'], motif_sha256=asset['file']['sha256'],
                           template=order['templates'][slot], count=count))


def _waiting(checked):
    return [r['id'] for r in checked.job['rasters'] if inputs.screening_state(checked.job, r) in ('fehlt', 'veraltet')]


def _need(checked, state):
    result = checked.offer_result
    if result['ready']:
        return 'ready'
    if state.get('halt'):
        return 'blocked'
    if _waiting(checked):
        return 'screening'
    if not state['listed'] and result['eligible']:
        return 'shortlist'
    if result['remaining']:
        return 'direct'
    return 'accept_subset' if result['subset_binding'] else 'exhausted'


def _answer(checked, pin, state):
    result = checked.offer_result
    report = ops._report(checked, result)
    need = _need(checked, state)
    if need == 'screening':
        sheet = ops._sheet(checked)
        report.update(sheet=sheet, sheet_sha256=io.checksum(sheet), pending=_waiting(checked))
    checked.recheck()
    report.pop('source_actions')
    report.update(record_sha256=pin, need=need, actions=[need] if need in
                  ('screening', 'shortlist', 'accept_subset', 'direct') else [],
                  recommendation=report['shortlist'][0] if result['ready'] else None,
                  halt=dict(state['halt'], at=pin) if state.get('halt') else None,
                  decision_needed=need == 'accept_subset')
    if 'direct_failure' in state:
        report['direct_failure'] = state['direct_failure']
    return report


def _validate_response(checked, action, state):
    op, value = next(iter(action.items()))
    require(op == _need(checked, state) and op in
            ('screening', 'shortlist', 'accept_subset', 'direct'), 'Unexpected continuation')
    if op == 'screening':
        ids = [row['candidate'] for row in value['verdicts']]
        require(ids and len(set(ids)) == len(ids) and set(ids) <= set(_waiting(checked)), 'Unexpected screening')
    if op == 'direct':
        require(len(value['drafts']) <= checked.offer_result['missing']['direct'], 'Too many replacements')
    if op == 'shortlist':
        require(value, 'Expected explicit recommendation first')
        draft = deepcopy(checked.job)
        draft['offer']['shortlist'] = value
        preview = current.Checked(draft, checked.read, synthetic=draft['test_only'],
                                  offer_writer=not draft['test_only']).offer_result
        require(not preview['conflicts'], 'Ineligible or duplicate shortlist')
    return op, value


def _next(order, checked, state, response, call, pin, stage):
    remaining = checked.offer_result['remaining']
    action = None
    if response is not None and state['call'] != call:
        require(not state['batches'] or not remaining, 'Resume the pending automatic sweeps first')
        require(response['at'] == pin, 'Stale private response')
        action = response['input']
        require('sweep' not in action, 'Automatic sweeps only')
        state['call'] = call
    elif remaining and state['batches']:
        batch = state['batches'].pop(0)
        action = _sweep(order, checked, batch['slot'], min(remaining, batch['count']))
    elif remaining and not state.get('halt') and not _waiting(checked):
        result = checked.offer_result
        gaps = result['missing'] if state['listed'] else {
            k: max(0, 2 - list(result['eligible'].values()).count(k)) for k in 'AB'}
        slot = next((k for k in 'AB' if gaps[k]), None)
        if slot:
            action = _sweep(order, checked, slot, min(remaining, gaps[slot]))
    if action is None:
        return None
    source = dict(order['source'], record_sha256=pin, published_sha256=None)
    fixture = order['test_only']
    validated = ops._order(_operation(order, source, action), fixture, managed=not fixture, published=False)['input']
    if 'sweep' in validated:
        op, value = 'sweep', validated['sweep']
    else:
        op, value = _validate_response(checked, validated, state)
    draft, files, details = ops._prepare(checked, checked.offer_result, op, value, stage, classify_direct=True)
    state.pop('direct_failure', None)
    if op == 'direct' and not files:
        # Keep the displayed list. A duplicate spends an attempt, an invalid
        # input spends none. Both wait for an explicit, newly bound response.
        failures = details['direct']
        if any(row['failure'] == 'technical' for row in failures):
            state['halt'] = dict(reason=failures)
        else:
            state['direct_failure'] = failures
    elif op == 'sweep' and not files:
        state['halt'] = dict(slot=value['slot'], reason=details['sweep']['reason'])
        state['batches'] = []
    elif op != 'accept_subset':
        state['listed'] = op == 'shortlist'
    return draft, files, action


def run(order, predecessor, root, *, synthetic=False, originals=None, transport=None, response=None):
    """Continue to the next judgment, conflict, exhaustion or verified offer.

    The trusted order always names the original direct predecessor. Later
    responses additionally pin the private record. Only the builder writes.
    """
    require(synthetic is True and isinstance(order, dict) and order.get('test_only') is True, 'Explicit private test required')
    return _continue(order, predecessor, root, originals, transport, response)


def check_originals(order, originals):
    require(isinstance(originals, dict) and len(originals) == 2 and
            set(originals) == {i['asset']['id'] for i in order['images']} and
            all(type(raw) is bytes for raw in originals.values()) and
            all(io.checksum(originals[i['asset']['id']]) == i['asset']['file']['sha256']
                for i in order['images']), 'Changed A/B bytes')


def _continue(order, predecessor, root, originals, transport, response, *, reserve=None):
    order = io.json_bytes(current.encoded(order), 4 * current.LIMIT)
    exact_keys(order, {'test_only', 'raster_flow', 'request_id', 'source', 'puzzle_id', 'images',
                       'templates', 'extra', 'image_corrections'})
    exact_keys(order['templates'], {'A', 'B'})
    require(isinstance(order['extra'], list) and len(order['extra']) <= 20, 'Expected additional sweep batches')
    for batch in order['extra']:
        exact_keys(batch, {'slot', 'count'})
        require(batch['slot'] in ('A', 'B'), 'Expected A or B')
        integer(batch['count'], 1, 8, 'extra attempts')
    session = digest(order)
    key = order['puzzle_id']
    root = io.external(root)
    path = current.path(key)
    receipt = current.offer_receipt(key)
    if response is not None:
        response = io.json_bytes(current.encoded(response), current.LIMIT)
        exact_keys(response, {'at', 'input'})
    call = digest([session, response])

    def read(name, limit, **kw):
        return io.read(root, name, limit, **kw)

    if not order['test_only']:
        from .production_internal_local import check_mirror
        check_mirror(root.parent.parent)
        require(reserve is not None, 'Expected a bound local session')
    prior = _basis(order, predecessor, root, read, transport)
    if originals is not None:
        check_originals(order, originals)
        originals = dict(originals)
    with authoring_writer(root, [key]) as store:
        db = store if order['test_only'] else ops.remote.ws.gitdir(root)
        raw = read(path, current.LIMIT)
        index = index_value(read(current.INDEX, 8 * current.LIMIT))
        require(any(row['record'] == path and row['puzzle_id'] == key for row in index['entries']),
                'Missing current index entry')
        pending = read(f'content/authoring/{key}/.current-operation.json', current.JOURNAL_LIMIT, missing=True)
        last = io.read(db, receipt, current.LIMIT, missing=True)
        saved = io.json_bytes(last, current.LIMIT) if last else {}
        first = io.checksum(raw) == order['source']['record_sha256'] and pending is None
        if first:
            require(not saved or order['test_only'] and saved.get('record_sha256') == io.checksum(raw), 'Conflicting predecessor receipt')
            require(originals is not None and response is None, 'Supply A/B originals before continuation')
            state = dict(session=session, call=call, listed=False,
                         batches=[dict(slot=k, count=2) for k in 'AB'] + order['extra'])
            if not order['test_only']:
                state['responses'] = []
            checked = prior
        elif pending is None:
            require(saved.get('binding') == digest({k: v for k, v in saved.items() if k != 'binding'})
                    and saved['details'].get('session') == session, 'Different private operation')
            state = saved['details']
            checked = ops._reopen(order, raw, saved['record_sha256'], read)
            if not order['test_only'] and response in state['responses']:
                response = None
        else:
            journal = io.json_bytes(pending, current.JOURNAL_LIMIT)
            sealed = io.read(db, receipt + '.pending', current.LIMIT, missing=True)
            require(sealed is not None, 'Unsealed private operation')
            token = io.json_bytes(sealed, current.LIMIT)
            require(isinstance(token, list) and len(token) == 2 and token[1] == io.checksum(pending), 'Changed private journal')
            state = journal['recovery']['receipt']['details']
            require(state.get('session') == session and state['call'] == call, 'Repeat the exact interrupted input')
            before = current.encoded(journal['before'])
            checked = ops._reopen(order, before, io.checksum(before), read)

        while True:
            pin = io.checksum(current.encoded(checked.job))
            with ops._OfferStage(dir=None if order['test_only'] else root.parent / 'tmp') as tmp:
                stage = Path(tmp)
                if pending:
                    draft, files, recovery = ops._resume(pending, token[0], checked.job, raw, stage)
                else:
                    if first:
                        step = (*_templates(checked, order, originals, stage, read), None)
                        if reserve:
                            reserve()
                    else:
                        step = _next(order, checked, state, response, call, pin, stage)
                    if step is None:
                        return _answer(checked, pin, state)
                    draft, files, action = step
                    if not order['test_only'] and action and 'sweep' not in action:
                        state['responses'].append(response)
                    recovery = dict(receipt=dict(order_sha256=digest([session, pin, action, state]),
                                    request_id=order['request_id'], details=state), files=files,
                                    payload=ops._recovery_payload(stage, files, draft,
                                                                  sweep=action is not None and 'sweep' in action))
                checked.recheck()
                require(read(path, current.LIMIT) == raw, 'Concurrent private predecessor')
                built = current._build_locked(dict(format=current.REQUEST, expected=pin, record=draft, files=files),
                                              stage, root, synthetic=order['test_only'], recovery=recovery,
                                              receipt_root=store, seal_receipt=True)
            raw = read(path, current.LIMIT)
            checked = ops._reopen(order, raw, built['record_sha256'], read)
            require(checked.offer_result == built['offer'], 'Different private offer')
            pending, first = None, False
