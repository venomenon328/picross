"""Shared offer operations. Synthetic wire and managed PW entry stay separate."""
from base64 import b64decode, b64encode
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from . import production_offer_detail as detail
from . import production_remote as remote, production_remote_inspect as inspect
from .puzzle_production import catalog_io as io, current_authoring as current, images
from .puzzle_production import offer_changes as changes
from .puzzle_production import raster_inputs as inputs, raster_offers as offers, raster_sweep
from .puzzle_production.authoring_builder import authoring_writer, index_value
from .puzzle_production.authoring_build_contract import names
from .puzzle_production.authoring_package import require, sha, uuid4_text
from .puzzle_production.contract import digest, exact_keys, integer

WIRE = 'pw-synthetic-offer/v1'


def _order(order, synthetic, *, published, managed=False):
    require(synthetic is True and not managed or synthetic is False and managed
            and current.NEW_RASTER_FLOW == current.OFFER_FLOW, 'Explicit synthetic execution required')
    order = io.json_bytes(current.encoded(order), remote.LIMIT)
    exact_keys(order, {'test_only', 'raster_flow', 'request_id', 'puzzle_id', 'source', 'input'})
    require(order['test_only'] is synthetic and order['raster_flow'] == current.OFFER_FLOW, 'Synthetic v2 order required')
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
    if op == 'context':
        require(isinstance(value, dict) and len(value) == 1, 'Expected one context operation')
    elif managed and op == 'commission':
        exact_keys(value, {'choice', 'values'})
    elif op in ('detail', 'decide', 'exception'):
        detail.validate(op, value)
    elif op == 'parameters':
        changes.validate_parameters(value)
    elif op == 'palette':
        changes.validate_palette(value)
    elif op == 'diagnosis':
        exact_keys(value, {'source', 'uniqueness', 'max_nodes'})
        offers.validate_source(value['source'])
        require(type(value['uniqueness']) is bool, 'Explicit uniqueness request required')
        integer(value['max_nodes'], 0, 100000, 'diagnosis nodes')
    elif op == 'profile_check':
        offers.validate_profile(value)
    elif op == 'fixed':
        offers.validate_fixed(value)
    elif op == 'repair':
        offers.validate_repair(value)
    elif op in ('fixed_screening', 'fixed_shortlist', 'fixed_budget'):
        action = {'fixed_screening': 'screening', 'fixed_shortlist': 'shortlist', 'fixed_budget': 'raise_budget'}[op]
        exact_keys(value, {'source', action})
        offers.validate_source(value['source'])
        _order(dict(order, input={action: value[action]}), synthetic, published=published, managed=managed)
    elif op == 'design':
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


def worker(order, envelope, published, root, *, transport, synthetic=False, originals=None):
    """Verify the complete wire request before accessing the synthetic release."""
    expected = request(order, synthetic=synthetic)
    require(callable(transport) and envelope == expected, 'Different synthetic request or missing transport')
    received = io.json_bytes(envelope, remote.LIMIT)
    del received['format'], received['order_sha256']
    return _execute(received, published, root, transport, originals)


def local(order, predecessor, root, *, synthetic=False, originals=None):
    return _execute(_order(order, synthetic, published=False), predecessor, root, None, originals)


def _reopen(order, raw, expected, read, *, published_sha256=None, transport=None):
    if order['test_only']:
        return offers.reopen_checked(raw, expected, read, published_sha256=published_sha256, transport=transport)
    require(transport is None and published_sha256 is None and io.checksum(raw) == expected,
            'Use the exact hydrated work record')
    return offers.read_current(io.json_bytes(raw, current.LIMIT), read)


def bound_order(req, job):
    """The wire carries one named v2 operation, never a caller-supplied record or scope."""
    from . import work_publish
    data = exact_keys(req['input'], {'raster_flow', 'request_id', 'action'})
    require(current.NEW_RASTER_FLOW == data['raster_flow'] == job.get('raster_flow') == current.OFFER_FLOW
            and req['format'] == 'pw-remote-v2' and req['job'] == job['puzzle_id']
            and job['format'] == current.findings.PUBLISHED_V5 and job['test_only'] is False
            and req['repository'] == work_publish.REPO and not work_publish.work_refs.FIXTURE,
            'Reload the matching v2 worker, order and production record')
    draft = work_publish.local_record(job)
    source = dict(main_commit=job['source_commit'], record_sha256=io.checksum(current.encoded(draft)),
                  published_sha256=None)
    action = data['action']
    require(isinstance(action, dict) and len(action) == 1, 'Expected one offer action')
    if 'context' in action:
        require(req['operation'] == 'step4' and isinstance(action['context'], dict)
                and set(action['context']) <= {'prepare', 'assessment', 'decide', 'edit', 'suggest'},
                'Expected a context operation on the chosen revision')
    else:
        require(req['operation'] == 'step3' and not action.keys() & {'sheet', 'detail', 'design', 'status'},
                'Use original inspection for reads')
    order = dict(test_only=False, raster_flow=current.OFFER_FLOW, request_id=data['request_id'],
                 puzzle_id=req['job'], source=source, input=action)
    return _order(order, False, published=False, managed=True)


def inspect_saved(raw, expected, read, action):
    """Read an exact local or published v5 source with the same evidence as the worker."""
    require(io.checksum(raw) == expected and isinstance(action, dict) and len(action) == 1,
            'Use one inspection on the current record hash')
    checked = offers.read_current(io.json_bytes(raw, current.LIMIT), read)
    name, data = next(iter(action.items()))
    if name == 'status' and data == {}:
        return detail.context(checked) if checked.job['selected']['raster'] else _report(checked, checked.offer_result)
    require(checked.job['selected']['reveal'] and not checked.job['selected']['raster'], 'No open raster order')
    if name == 'design':
        return _design(checked, exact_keys(data, {'palette'})['palette'])
    if name == 'sheet' and data == {}:
        sheet = _sheet(checked)
        return dict(sheet=sheet, sheet_sha256=io.checksum(sheet), **_report(checked, checked.offer_result))
    require(name == 'detail', 'Unknown inspection')
    detail.validate(name, data)
    key = data['candidate']
    shown = detail.display(checked, key)
    require(shown['revision'] == data['revision'], 'Different requested revision')
    files = detail.material(checked, key)
    checked.recheck()
    return dict(display=shown, originals=files, views=detail.views(files), pairs=detail.pairs(checked, key),
                diagnostics=checked.rasters[key]['diagnostics'], findings=checked.candidates[key]['findings'],
                instructions=checked.job['instructions'].get(key, []),
                review=current.findings.subjects(checked.job)[key]['review'])


def managed(req, original, root):
    """Local execute and remote worker meet here after the same publication preflight."""
    from . import production_git_workspace as ws, work_publish
    from .production_workspace.sources import GitSource
    key = req['job']
    owner = ws.read_binding(root)
    require(owner and owner['role'] == 'job' and owner['job'] == key
            and ws.git(root, 'rev-parse', 'HEAD') == req['expected'], 'Different worktree predecessor')
    raw = GitSource(root).read(req['expected'], current.path(key), current.LIMIT)
    require(io.checksum(raw) == req['record_sha256'], 'Different published predecessor')
    order = bound_order(req, work_publish.bound_record(raw, key))
    require(io.checksum(current.encoded(original)) == order['source']['record_sha256'], 'Changed hydrated job')
    answer = _execute(order, current.encoded(original), root, None)
    if answer['status'] in ('no-op', 'diagnosed'):
        return answer
    pin = io.file_hash(root, current.path(key), current.LIMIT)
    require(pin == answer['record_sha256'], 'Changed operation result')
    return dict(offer_status=answer['status'], offer_record_sha256=pin)


def publication_transition(root, publication, previous, draft):
    from . import production_git_workspace as ws, work_publish
    if publication and 'internal' in publication:
        from .production_internal_local import verify_publication
        verify_publication(root, publication, previous, draft)
        return
    if publication and 'offer_images' in publication:
        from .production_offer_context import COMMISSION
        request_id, source, phase, _ = publication['offer_images']
        db = Path(ws.read_binding(root)['store'])
        receipt = io.json_bytes(io.read(db, current.offer_receipt(previous['puzzle_id']), current.LIMIT), current.LIMIT)
        require(request_id == publication['id'] == receipt['request_id']
                and source['work_head'] == ws.git(root, 'rev-parse', 'HEAD')
                and source['record_sha256'] == io.checksum(current.encoded(previous))
                and receipt['order_sha256'] == digest(publication['offer_images'])
                and receipt['record_sha256'] == io.checksum(current.encoded(draft))
                and receipt['details'] == {'phase': phase}, 'Unbound image publication')
        before = work_publish.local_record(previous)
        token = (COMMISSION, digest(before), digest({k: v for k, v in draft.items() if k != 'qualification'}))
        if phase == 'info':
            require(current.notes.edit(before, draft['info']['draft']) ==
                    {k: v for k, v in draft.items() if k != 'qualification'}, 'Foreign editorial changes')
        if phase == 'reveal' and before['selected']['reveal']:
            token = offers.reveal_order(before, draft)
        elif 'handover' not in before['offer']:
            token = None
        current.check_transition(before, draft, detail_order=token)
        return
    req = publication.get('offer_request') if publication else None
    require(req and digest(req) == publication['id'] and req['expected'] == ws.git(root, 'rev-parse', 'HEAD')
            and req['record_sha256'] == io.checksum(current.encoded(previous)), 'Different publishing request')
    db = Path(ws.read_binding(root)['store'])
    receipt = None if req['operation'] == 'step5' else io.read(db, current.offer_receipt(req['job']), current.LIMIT)
    verify_result(req, previous, draft, receipt)
    if req['operation'] == 'step5':
        ws.check_product(root, req['job'], draft['integration']['commit'])


def verify_result(req, previous, draft, receipt):
    from . import work_publish
    from .puzzle_production import offer_repair
    before = work_publish.local_record(previous)
    if req['operation'] == 'step5':
        require(req['input'] == dict(raster_flow=current.OFFER_FLOW, action='integrate')
                and before['state'] == 'editorially_approved' and draft['state'] == 'registered'
                and draft == dict(before, integration=draft['integration'], state='registered', blockers=[]),
                'Integration may only record the verified product')
        return
    order = bound_order(req, previous)
    receipt = io.json_bytes(receipt, current.LIMIT)
    require(receipt['order_sha256'] == digest(order)
            and receipt['record_sha256'] == io.checksum(current.encoded(draft)), 'Different offer writer result')
    op, value = next(iter(order['input'].items()))
    options = {}
    if op in ('context', 'decide', 'exception'):
        from . import production_offer_context as context
        token = context.COMMISSION if op == 'context' else detail.COMMISSION
        options['detail_order'] = (token, digest(before), digest({k: v for k, v in draft.items() if k != 'qualification'}))
    elif op == 'profile_check':
        options['profile_order'] = value
    elif op == 'repair':
        options['repair_order'] = offer_repair.COMMISSION
    elif op in ('parameters', 'palette'):
        options['change_order'] = (changes.COMMISSION, order, receipt['details'])
    current.check_transition(before, draft, **options)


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
        require(key in checked.offer_groups and key in rows and verdict['revision'] == checked.rasters[key]['definition']['revision']
                and verdict['screening_revision'] == rows[key]['screening_revision'] + 1,
                'Different screening revision')
        rows[key]['screening_revision'] += 1
    inputs._screen(draft, **_verdicts(value))


def _charge(job, kind):
    budget = job['budgets']
    budget['used'] = inputs.charge(budget['used'], kind, limits=budget['limits'])


def _stage(path, raw, stage, files):
    source = f'payload-{len(files)}'
    (stage / source).write_bytes(raw)
    files.append(dict(path=path, source=source, bytes=len(raw), sha256=io.checksum(raw)))
    return current.content.ref(path, raw)


def _append(job, key, label, payload, stage, files, seal):
    row = dict(id=key, label=label, review={}, exceptions=[], screening_revision=0)
    for field, raw in payload.items():
        if raw is None:
            row[field] = None
            continue
        path = offers.payload_path(job, key, field)
        row[field] = _stage(path, raw, stage, files)
    row['origin'] = seal(row)
    job['rasters'].append(row)


def _direct(checked, job, value, stage, files, *, classify=False):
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
        row = dict(id=draft['id'], started=result['started'], error=result.get('error'))
        if classify and 'error' in result:
            row['failure'] = ('invalid' if not result['started'] else
                              'duplicate' if result.get('duplicate') else 'technical')
        report.append(row)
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
                                              (key, asset['template']['binding']), stamp=r['origin'].get('stamp'))}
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
        try:
            payload = {field: ref and io.read(output, candidate['id'] + '/' + ref['file'], ref['bytes'])
                       for field, ref in candidate['files'].items()}
            palette = inputs.flow_palette(io.json_bytes(payload['definition'], 2 * current.LIMIT))
            _append(job, candidate['id'], candidate['label'], payload, stage, files,
                    lambda row: offers.origin(job, row, 'sweep', palette, [], (key, asset['template']['binding']),
                                               stamp=offers.template_ref(asset)))
            _charge(job, 'sweep')
        except OSError as exc:
            raise raster_sweep.SweepStopped(candidate['id'], candidate['files']['definition']['sha256'], exc) from None
    return summary


def _fixed_basis(checked, source):
    key = source['candidate']
    require(key in checked.offer_groups, 'Missing or stale correction source')
    row = current.findings.subjects(checked.job)[key]
    definition = checked.rasters[key]['definition']
    require(source == offers.fixed_source(checked.job, row, definition), 'Different fixed source or corridor')
    return row


def _diagnose(checked, value):
    from .production_remote_derivation import diagnose
    from .puzzle_production import catalog_rating

    row = _fixed_basis(checked, value['source'])
    proof = offers.proof_data(checked, row['proof'])
    require(proof and proof['status'] != 'contradiction', 'Expected a consistent bound proof')
    puzzle = catalog_rating.definition(checked.bound(row['definition'], 2 * current.LIMIT))[1]
    result = diagnose(value, puzzle, proof)
    search = result.get('uniqueness')
    if search:
        require(search['status'] != 'no_solution', 'Search contradicts the source matrix')
        search.update(certified=False, witnesses_verified=len(search['witnesses']))
    return result


def _profile_result(plan, proof, outcome):
    return dict(source=plan['source'], requested=plan['profile'], outcome=outcome,
                proof_status=proof['status'], profile=proof['profile'], reason=proof['reason'],
                certified=proof['status'] == 'solved')


def _profile(checked, plan, stage, files):
    from subprocess import TimeoutExpired
    from .puzzle_production import current_tools
    from .puzzle_production.contract import Aborted

    row = _fixed_basis(checked, plan['source'])
    old = offers.proof_data(checked, row['proof'])
    if plan['profile'] == 'paired':
        require(old and old['status'] in ('solved', 'stalled'), 'Confirm the line baseline first')
    if old:
        require(old['status'] != 'contradiction', 'Contradictory source proof')
        if (old['status'] == 'solved' and row['difficulty'] or
                old['status'] == 'stalled' and (plan['profile'] == 'line' or old['profile']['id'].startswith('paired-'))):
            return None, _profile_result(plan, old, 'reused')
    output = stage / 'profile'
    raw = checked.bound(row['definition'], 2 * current.LIMIT)
    try:
        result = current_tools.raster(raw, output, mode=checked.rasters[row['id']]['mode'],
                                      profile=plan['profile'], check_baseline=True)
    except (Aborted, TimeoutExpired, OSError, ValueError) as exc:
        reason = str(exc) if isinstance(exc, (Aborted, ValueError)) else type(exc).__name__
        return None, dict(source=plan['source'], requested=plan['profile'], outcome='aborted',
                          certified=False, reason=reason or type(exc).__name__)
    require(result['status'] != 'contradiction', 'Profile contradicts the source matrix')
    if result['status'] == 'aborted':
        return None, _profile_result(plan, result, 'aborted')
    refs = {}
    for field in ('proof', 'difficulty'):
        ref = result['files'][field]
        if ref:
            data = io.read(output, ref['file'], ref['bytes'])
            require(io.checksum(data) == ref['sha256'], 'Changed profile output')
            path = offers.profile_path(checked.job, plan, field)
            refs[field] = _stage(path, data, stage, files)
    draft = offers.profile_delta(checked.job, plan, refs['proof'], refs.get('difficulty'))
    return draft, _profile_result(plan, result, 'updated')


def _check_profile_result(checked, saved, plan, details):
    old = _fixed_basis(checked, plan['source'])
    row = current.findings.subjects(saved.job)[old['id']]
    current.check_transition(checked.job, saved.job, profile_order=plan)
    proof = offers.proof_data(saved, row['proof'])
    require(old['id'] in saved.offer_groups and details == dict(profile_check=_profile_result(plan, proof, 'updated')),
            'Different saved profile result')


def _preview(checked, plan, root, order, *, retry=False):
    key = plan['source']['candidate']
    require(key in checked.palette_groups, 'Invalid palette basis')
    row = current.findings.subjects(checked.job)[key]
    require(plan['source'] == changes.palette_source(checked.job, row, checked.rasters[key]['definition']),
            'Stale palette source')
    view = changes.comparison(checked, row, plan, changes.order_pin(order))
    expected = changes.preview_pin(order, view['plan_hash'])
    require(plan['plan_sha256'] in (None, expected), 'Stale palette preview')
    if plan['plan_sha256'] is None:
        view['plan_hash'] = expected
    if not retry:
        _free_output(checked.job, plan['output'], root)
    if view['before']['definition'] != view['after']['definition']:
        require(checked.offer_result['remaining'], 'Raster budget exhausted')
        require(checked.job['offer']['selection_revision'] < 1000000, 'Selection revision exhausted')
        require(len(current.encoded(checked.job)) + len(current.encoded(plan)) < current.LIMIT,
                'Insufficient record capacity for palette plan')
        require(len(checked.facts) < current.qualification.MAX_FACTS, 'No capacity for palette qualification')
        refs = list(current.references(checked.job))
        require(len(refs) + 4 <= 2048 and sum(r['bytes'] for r in refs)
                + len(current.encoded(view['after']['definition'])) < current.DATA_LIMIT,
                'No capacity for palette result')
    return view


def _free_output(draft, key, root):
    require(key not in current.findings.subjects(draft), 'Occupied correction ID')
    directory = f'content/authoring/{draft["puzzle_id"]}/data/{key}'
    names([*(r['file'] for r in current.references(draft)),
           *(offers.payload_path(draft, key, field) for field in ('definition', 'preview', 'proof', 'difficulty'))])
    require(not io.safe(root, directory).exists(), 'Occupied correction path')


def _fixed(checked, draft, plan, stage, files, root, *, preview=None):
    from subprocess import TimeoutExpired
    from .production_remote_raster import correction_label
    from .puzzle_production import current_tools
    from .puzzle_production.contract import Aborted

    key = plan['output']
    if preview:
        parent = current.findings.subjects(draft)[plan['source']['candidate']]
        after = preview['after']['definition']
        anchors = parent['origin']['protected']
        palette = inputs.flow_palette(after)
    else:
        parent = _fixed_basis(checked, plan['source'])
        _free_output(draft, key, root)
        offers.check_mask(draft, plan)
        after, anchors = offers.fixed_definition(checked, parent, plan)
        palette = parent['origin']['palette']
    data = parent['origin']
    if after == checked.rasters[parent['id']]['definition']:
        return dict(started=False, outcome='no-op')
    require(checked.offer_result['remaining'], 'Raster budget exhausted. A shortfall needs a budget decision.')
    _charge(draft, 'fixed')
    if preview:
        draft['offer']['decision'] = None
    identity = inputs.matrix_key(after)
    for candidate, facts in checked.rasters.items():
        if inputs.matrix_key(facts['definition']) == identity:
            return dict(started=True, outcome='duplicate', duplicate=candidate)
    output = stage / 'fixed'
    try:
        result = current_tools.raster(after, output, mode=draft['parameters']['approved'][0]['mode'],
                                      profile=plan['profile'], check_baseline=True)
        if result['status'] not in ('solved', 'stalled'):
            return dict(started=True, outcome='aborted', reason=result['status'])
        payload = {field: ref and io.read(output, ref['file'], ref['bytes'])
                   for field, ref in result['files'].items()}
        if preview:
            _check_palette_files(draft, after, plan, result, payload)
    except TimeoutExpired:
        return dict(started=True, outcome='aborted', reason='Certification timed out')
    except OSError as exc:
        return dict(started=True, outcome='aborted', reason=f'Certification I/O failed ({type(exc).__name__})')
    except (Aborted, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        return dict(started=True, outcome='aborted', reason=str(exc) or type(exc).__name__)
    _append(draft, key, correction_label(plan), payload, stage, files,
            lambda row: offers.origin(draft, row, 'correction', palette, anchors,
                                      (parent['id'], data['binding']), fixed=plan))
    return dict(started=True, outcome=result['status'], candidate=key, certified=result['certified'])


def _check_palette_files(job, after, plan, result, payload):
    from .puzzle_production import catalog_rating, current_rating, editor_raster, verifier
    from .puzzle_production.contract import Budget

    exact_keys(payload, {'definition', 'preview', 'proof', 'difficulty'})
    for field, raw_file in payload.items():
        ref = result['files'][field]
        require((ref is None and field == 'difficulty') or ref == current.content.ref(ref['file'], raw_file),
                'Different generated palette payload')
    mode = job['parameters']['approved'][0]['mode']
    raw = current.encoded(after)
    require(payload['definition'] == raw and payload['preview'] == current.raster_preview(after, mode=mode),
            'Different palette definition or preview')
    proof = io.json_bytes(payload['proof'], 64 * current.LIMIT)
    solved = result['status'] == 'solved'
    verified = verifier.verify(catalog_rating.definition(raw)[1], proof, Budget(300, 1000000))
    require(proof['status'] == result['status'] and verified['proof_verified']
            and verified['certified'] is result['certified'] is solved and bool(payload['difficulty']) == solved
            and (plan['profile'] == 'paired' or proof['profile']['id'] == 'full-line-color'),
            'Inconsistent palette evidence')
    if solved:
        editor_raster.check_end(after, proof)
        rating = io.json_bytes(payload['difficulty'], 8 * current.LIMIT, integer_digits=io.RATING_INTEGER_DIGITS)
        require(current_rating.validate(rating, definition_bytes=raw, active=True)['production_mode'] == mode,
                'Invalid palette rating')


def _fixed_followup(checked, draft, op, value):
    row = _fixed_basis(checked, value['source'])
    key = row['id']
    require('fixed' in row['origin'] and key not in draft['offer']['shortlist'],
            'Expected an unlisted fixed successor')
    if op == 'fixed_screening':
        screening = value['screening']
        require([v['candidate'] for v in screening['verdicts']] == [key], 'Inspect only this correction')
        _screen(checked, draft, screening)
        return
    eligible = checked.offer_result['eligible']
    old, new = draft['offer']['shortlist'], value['shortlist']
    require(key in eligible and key in new and len(set(new)) == len(new) and set(new) - set(old) == {key},
            'Expected one freshly qualified successor')
    removed = set(old) - set(new)
    require(len(removed) <= 1 and all(checked.offer_groups.get(k) == eligible[key] for k in removed),
            'Replace only within the same source group')
    if checked.offer_result['ready']:
        require(len(removed) == 1, 'Keep the other ready candidates')
    draft['offer']['shortlist'] = new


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
    require(op in _actions(draft, result) or (op == 'fixed_budget' and result['subset_accepted']), 'Owner decision unavailable')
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
        proof = offers.proof_data(checked, row['proof'])
        cards[key] = dict(proof_status=proof['status'] if proof else 'missing', profile=proof and proof['profile'],
                          reason=proof and proof['reason'], technical=checked.candidates[key]['technical'],
                          origin=row['origin'], width=definition['width'], height=definition['height'],
                          mode=facts['mode'], colors=len(definition['palette']),
                          difficulty=facts['difficulty'] and facts['difficulty']['rating'],
                          certified=facts['diagnostics']['qualification']['certified'],
                          screening=inputs.screening_state(job, row), revision=definition['revision'],
                          screening_revision=row['screening_revision'],
                          definition_sha256=row['definition']['sha256'], preview_sha256=row['preview']['sha256'])
    sources = {r['id']: offers.fixed_source(job, r, checked.rasters[r['id']]['definition'])
               for r in job['rasters'] if r['id'] in checked.offer_groups}
    shortlist = job['offer']['shortlist']
    valid = [key for key in shortlist if key in result['eligible'] and key not in result['conflicts']]
    recent = job['offer'].get('repair')
    palette_sources = {r['id']: changes.palette_source(job, r, checked.rasters[r['id']]['definition'])
                       for r in job['rasters'] if r['id'] in checked.palette_groups}
    return dict(**_source_report(checked), parameter_source=changes.mandate(job),
                corridor=job['parameters']['approved'][0], palette_sources=palette_sources, offer=result,
                candidates=cards, fixed_sources=sources, shortlist=shortlist,
                **({'last_search': recent['result']} if recent else {}),
                valid=valid, used=job['budgets']['used'], limits=job['budgets']['limits'],
                actions=_actions(job, result),
                decision_needed=not job['blockers'] and not result['ready'] and result['remaining'] == 0,
                state=job['state'], selected=job['selected'])


def comparison(checked):
    """PW reads the same eligibility, source and budget calculation as the worker."""
    result = checked.offer_result
    report = _report(checked, result)
    members = report['shortlist'] if result['ready'] or result['subset_binding'] else []
    return dict(offer=result, members=members, candidates=report['candidates'],
                used=report['used'], limits=report['limits'], actions=report['actions'],
                displays={key: detail.display(checked, key) for key in members})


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


def _decision(order, predecessor, root, transport, read, originals):
    """Retry even after the first retired original is gone. Never replay a choice."""
    from .work_publish import local_record
    source = order['source']
    key = order['puzzle_id']
    path = current.path(key)
    pin = source['record_sha256']
    identity = digest(order)
    op, value = next(iter(order['input'].items()))
    require(io.checksum(predecessor) == (source['published_sha256'] or pin), 'Different predecessor')
    old = current.validate(io.json_bytes(predecessor, current.LIMIT),
                           synthetic=order['test_only'], offer_reader=not order['test_only'])
    if transport is not None:
        old = local_record(old)
    from . import production_offer_context as context
    is_context = op == 'context'
    if is_context and order['test_only']:
        from .puzzle_production import offer_delivery
        offer_delivery.fixture(root, old)
    require(old.get('raster_flow') == current.OFFER_FLOW and
            (old['state'] in current.PHASES[6:9] and 'handover' in old['offer'] if is_context else old['state'] == 'reveal_review')
            and old['puzzle_id'] == key and old['source_commit'] == source['main_commit']
            and not old['blockers'] and io.checksum(current.encoded(old)) == pin, 'Wrong decision authority')
    receipt = current.offer_receipt(key)
    with authoring_writer(root, [key]) as db, TemporaryDirectory() as tmp:
        stage = Path(tmp)
        before = read(path, current.LIMIT)
        index = index_value(read(current.INDEX, 8 * current.LIMIT))
        require(any(row['record'] == path and row['puzzle_id'] == key for row in index['entries']),
                'Missing current index entry')
        pending = io.read(root, f'content/authoring/{key}/.current-operation.json', current.JOURNAL_LIMIT, missing=True)
        if is_context and order['test_only']:
            ticket = offer_delivery.reserve(db, order)
            if 'complete' in value:
                if transport is not None and io.checksum(before) != pin:
                    _reopen(order, predecessor, pin, read, published_sha256=source['published_sha256'],
                                          transport=transport)
                offer_delivery.check_completion(root, originals, old, value['complete'], db)
        if pending is not None:
            require(io.read(db, receipt + '.pending', current.LIMIT) == current.encoded([identity, io.checksum(pending)]),
                    'Different sealed decision')
            draft, files, recovery = _resume(pending, identity, old, before, stage)
            details = recovery['receipt']['details']
        else:
            raw = io.read(db, receipt, current.LIMIT, missing=True)
            last = io.json_bytes(raw, current.LIMIT) if raw else {}
            if last.get('request_id') == order['request_id']:
                require(last['order_sha256'] == identity and
                        last['binding'] == digest({k: v for k, v in last.items() if k != 'binding'}),
                        'Different request or receipt')
                saved = _reopen(order, before, last['record_sha256'], read)
                return _answer(saved, 'reused', last['record_sha256'], last['details'])
            require(io.checksum(before) == pin, 'Stale decision')
        if io.checksum(before) == pin:
            checked = _reopen(order, predecessor, pin, read, published_sha256=source['published_sha256'],
                                            transport=transport)
            if pending is None:
                files = []
                if is_context and value.keys() & {'export', 'plan', 'register', 'preview'}:
                    checked.recheck()
                    require(all(read(n, len(raw)) == raw for n, raw in checked.raw.items()), 'Changed mirror originals')
                    operation, args = next(iter(value.items()))
                    if operation == 'preview':
                        draft = deepcopy(old)
                        del draft['qualification']
                        proposed = context.decide(draft, args, root)
                        candidate = current.Checked(proposed, read, synthetic=True)
                        current.check_transition(old, proposed, detail_order=(context.COMMISSION, digest(old), digest(proposed)))
                        candidate.recheck()
                        return detail.context(candidate)
                    return offer_delivery.dispatch(root, originals, checked, operation, args, db, ticket)
                if is_context:
                    draft, details = context.update(checked, value, root, stage, files, originals)
                elif op == 'decide':
                    draft, details = detail.update(checked, value)
                else:
                    draft, details = detail.exception(checked, value, stage, files)
                recovery = dict(receipt=dict(order_sha256=identity, request_id=order['request_id'], details=details),
                                files=files, payload=[b64encode(io.read(stage, f['source'], f['bytes'])).decode('ascii')
                                                      for f in files])
            if transport is not None:
                _reopen(order, predecessor, pin, read, published_sha256=source['published_sha256'],
                                      transport=transport)
            checked.recheck()
            require(all(read(n, len(raw)) == raw for n, raw in checked.raw.items()), 'Changed mirror originals')
        built = current._build_locked(dict(format=current.REQUEST, expected=pin, record=draft, files=files),
                                      stage, root, synthetic=order['test_only'], recovery=recovery, receipt_root=db,
                                      detail_order=(context.COMMISSION if is_context else detail.COMMISSION, digest(old), digest(draft)))
        saved = _reopen(order, read(path, current.LIMIT), built['record_sha256'], read)
        return _answer(saved, built['status'], built['record_sha256'], details)


def _answer(saved, status, pin, details):
    result = detail.context(saved) if saved.job['selected']['raster'] else _report(saved, saved.offer_result)
    return dict(status=status, record_sha256=pin, **details, **result)


def _execute(order, predecessor, root, transport, originals=None):
    source = order['source']
    pin = source['record_sha256']
    path = current.path(order['puzzle_id'])

    def read(name, limit):
        return io.read(root, name, limit)

    if order['input'].keys() & {'decide', 'exception', 'context'}:
        return _decision(order, predecessor, io.external(root), transport, read, originals)
    checked = _reopen(order, predecessor, pin, read, published_sha256=source['published_sha256'],
                                    transport=transport)
    job = checked.job
    require(job['puzzle_id'] == order['puzzle_id'] and job['source_commit'] == source['main_commit']
            and (job['offer']['commission'] or 'commission' in order['input']),
            'Expected the commissioned first offer')
    result = offers._checked_result(checked, job)
    op, value = next(iter(order['input'].items()))
    if order['test_only'] and job['format'] in current.findings.V5:
        from .puzzle_production import offer_delivery
        offer_delivery.fixture(root, job)
        if job['integration']:
            offer_delivery.product_pin(root, job, job['integration']['commit'])

    def recheck():
        checked.recheck()
        if transport is not None:
            for name, raw in checked.raw.items():
                require(read(name, len(raw)) == raw, 'Different local mirror original')

    recheck()
    if job['selected']['raster']:
        require(op == 'status', 'Context boundary is read-only')
    if op == 'diagnosis' or op == 'palette' and value['plan_sha256'] is None:
        def stable():
            require(io.read(root, f'content/authoring/{job["puzzle_id"]}/.current-operation.json',
                            current.JOURNAL_LIMIT, missing=True) is None and io.checksum(read(path, current.LIMIT)) == pin,
                    'Interrupted or stale diagnosis source')
            recheck()
        # Keep the journal, record and originals in one publication interval.
        with authoring_writer(io.external(root), [order['puzzle_id']]):
            stable()
            if op == 'palette':
                require(not job['blockers'], 'Blocked offer')
                answer = dict(status='diagnosed', palette=_preview(checked, value, root, order))
            else:
                answer = _diagnose(checked, value)
            stable()
            return answer
    if op in ('design', 'sheet', 'status', 'detail'):
        with authoring_writer(io.external(root), [order['puzzle_id']]):
            recheck()
            require(io.read(root, f'content/authoring/{job["puzzle_id"]}/.current-operation.json',
                            current.JOURNAL_LIMIT, missing=True) is None
                    and io.checksum(read(path, current.LIMIT)) == pin, 'Pending or stale inspection')
            if op == 'status':
                return detail.context(checked) if job['selected']['raster'] else _report(checked, result)
            if op == 'detail':
                key = value['candidate']
                shown = detail.display(checked, key)
                require(value['revision'] == shown['revision'], 'Different requested revision')
                files = detail.material(checked, key)
                if transport is not None:
                    _reopen(order, predecessor, pin, read, published_sha256=source['published_sha256'],
                                          transport=transport)
                recheck()
                require(io.checksum(read(path, current.LIMIT)) == pin, 'Changed inspection source')
                return dict(display=shown, card=_report(checked, result)['candidates'][key],
                            originals=files, views=detail.views(files), pairs=detail.pairs(checked, key),
                            diagnostics=checked.rasters[key]['diagnostics'], findings=checked.candidates[key]['findings'],
                            instructions=job['instructions'].get(key, []),
                            review=current.findings.subjects(job)[key]['review'])
            require(not job['blockers'], 'Resolve job blockers before inspection')
            if op == 'design':
                return _design(checked, value['palette'])
            sheet = _sheet(checked)
            return dict(sheet=sheet, sheet_sha256=io.checksum(sheet), **_report(checked, result))

    # Re-screen only the affected internal rows. Keep a ready shortlist intact.
    refresh = op == 'screening' and all(
        v['candidate'] not in job['offer']['shortlist'] and
        'profile_check' in current.findings.subjects(job).get(v['candidate'], {})
        for v in value['verdicts'])
    require(not job['blockers'] and (not result['ready'] or refresh or op in (
            'parameters', 'palette', 'profile_check', 'repair', 'assign', 'fixed', 'fixed_screening', 'fixed_shortlist', 'fixed_budget')), 'Blocked or ready offer')
    root = io.external(root)
    with authoring_writer(root, [order['puzzle_id']]) as db:
        return _mutate(order, checked, result, root, db, read, recheck)


def _prepare(checked, result, op, value, stage, root=None, *, classify_direct=False):
    job = checked.job
    path = current.path(job['puzzle_id'])
    draft = deepcopy(job)
    del draft['qualification']
    files, details = [], {}
    if op == 'commission':
        from .production_workspace.inbox_contract import _commission
        require(not job['selected']['reveal'] and checked.qualified(value['choice']['id']),
                'Select a fully qualified reveal once')
        _commission(draft, value['choice'], value['values'])
        draft['info'] = current.notes.suggest(draft, draft['info']['draft'])
        current.check_transition(job, draft)
        return draft, files, details
    if op == 'profile_check':
        draft, details['profile_check'] = _profile(checked, value, stage, files)
        return draft, files, details
    if op == 'repair':
        from .puzzle_production import offer_repair
        details['repair'] = offer_repair.run(checked, draft, value, stage, files, root)
        current.check_transition(job, draft, repair_order=offer_repair.COMMISSION)
        return draft, files, details
    if op == 'fixed':
        details['fixed'] = _fixed(checked, draft, value, stage, files, root)
    elif op in ('fixed_screening', 'fixed_shortlist'):
        _fixed_followup(checked, draft, op, value)
    elif op == 'fixed_budget':
        _fixed_basis(checked, value['source'])
        require(result['subset_accepted'], 'Expected an exhausted accepted subset')
        _decide(draft, result, op, value['raise_budget'])
    elif op in ('direct', 'sweep'):
        count = len(value['drafts']) if op == 'direct' else value['count']
        require(count <= result['remaining'], 'Insufficient raster budget')
        if op == 'direct':
            names([d['id'] + '/definition.json' for d in value['drafts']])
            details['direct'] = _direct(checked, draft, value, stage, files, classify=classify_direct)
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
        require(set(value) <= checked.offer_groups.keys(), 'Unknown or incompatible shortlist ID')
        draft['offer']['shortlist'] = value
    if offers.selection_changed(job, draft):
        draft['offer']['selection_revision'] += 1
    names([current.INDEX, path, *(r['file'] for r in current.references(draft))])
    current.check_transition(job, draft)
    return draft, files, details


def _check_fixed_resume(checked, plan, draft, files, details):
    """Only the ordered row and its single charge may differ after interruption."""
    expected = deepcopy(checked.job)
    del expected['qualification']
    result = details['fixed']
    if result['started']:
        _charge(expected, 'fixed')
        expected['offer']['selection_revision'] += 1
    if 'candidate' in result:
        row = draft['rasters'][-1]
        require(result['started'] and result['candidate'] == row['id'] == plan['output']
                and row['origin'].get('fixed') == plan and not row['review'] and not row['exceptions']
                and not row['screening_revision'], 'Different interrupted correction')
        expected['rasters'].append(row)
        paths = {row[k]['file'] for k in ('definition', 'preview', 'proof', 'difficulty') if row[k]}
        require(paths == {f['path'] for f in files}, 'Different interrupted correction files')
    else:
        require(not files, 'Unexpected correction payload')
    require(digest(expected) == digest(draft), 'Different interrupted correction state')


def _resume(pending, identity, job, before, stage):
    # Restore only numbered stage files. The builder checks their references,
    # the complete request hash, transition, record and index before writing.
    journal = io.json_bytes(pending, current.JOURNAL_LIMIT)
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


def _verify_change(checked, draft, order, details, root):
    changes.check_delta(checked.job, draft, (changes.COMMISSION, order, details))
    if 'palette' in order['input']:
        plan = order['input']['palette']
        view = _preview(checked, plan, root, order, retry=True)
        target = view['after']['definition']
        require(target != view['before']['definition'], 'Unchanged palette charge')
        duplicate = next((k for k, r in checked.rasters.items()
                          if inputs.matrix_key(r['definition']) == inputs.matrix_key(target)), None)
        result = details['palette']
        if duplicate:
            require(result == dict(started=True, outcome='duplicate', duplicate=duplicate), 'Different duplicate')
        elif result['outcome'] == 'aborted':
            exact_keys(result, {'started', 'outcome', 'reason'})
            current.text(result['reason'], 'abort reason')
        else:
            require(result == dict(started=True, outcome=result['outcome'], candidate=plan['output'],
                                   certified=result['outcome'] == 'solved'), 'Different palette receipt')


class _OfferStage(TemporaryDirectory):
    """Keep the original candidate diagnostic if removing this stage also fails."""

    def __exit__(self, exc_type, exc, tb):
        try:
            return super().__exit__(exc_type, exc, tb)
        except OSError as cleanup:
            if not isinstance(exc, raster_sweep.SweepStopped):
                raise
            exc.cleanup_failed('Temporary stage', cleanup, pending=True)
            return False  # Propagate the original stop. Never reuse this stage.


def _recovery_payload(stage, files, draft, *, sweep):
    payload = []
    for item in files:
        try:
            raw = io.read(stage, item['source'], item['bytes'])
        except OSError as exc:
            if sweep:
                for row in draft['rasters']:
                    if any(row[k] and row[k]['file'] == item['path']
                           for k in ('definition', 'preview', 'proof', 'difficulty')):
                        raise raster_sweep.SweepStopped(row['id'], row['definition']['sha256'], exc) from None
            raise
        payload.append(b64encode(raw).decode('ascii'))
    return payload


def _mutate(order, checked, result, root, db, read, recheck):
    # Hold the builder writer from admission through readback. The journal wins
    # even after the record or the completion receipt has already been installed.
    key = order['puzzle_id']
    pin = order['source']['record_sha256']
    path = current.path(key)
    identity = digest(order)
    from .puzzle_production import offer_repair
    op, value = next(iter(order['input'].items()))
    change = op in ('palette', 'parameters')
    repair = order['input'].get('repair')
    profile = order['input'].get('profile_check')
    pending = io.read(root, f'content/authoring/{key}/.current-operation.json', current.JOURNAL_LIMIT, missing=True)
    before = read(path, current.LIMIT)
    recheck()
    with _OfferStage() as tmp:
        stage = Path(tmp)
        if pending is not None:
            if profile or repair or change:
                seal = io.read(db, current.offer_receipt(key) + '.pending', current.LIMIT)
                require(seal == current.encoded([identity, io.checksum(pending)]), 'Changed commissioned journal')
            draft, files, recovery = _resume(pending, identity, checked.job, before, stage)
            details = recovery['receipt']['details']
            if op == 'fixed':
                _check_fixed_resume(checked, value, draft, files, details)
            elif op in ('assign', 'fixed_screening', 'fixed_shortlist', 'fixed_budget'):
                expected = _prepare(checked, result, op, value, stage)
                require((draft, files, details) == expected, 'Different interrupted ' + op)
        else:
            raw = io.read(db, current.offer_receipt(key), current.LIMIT, missing=True)
            receipt = io.json_bytes(raw, current.LIMIT) if raw is not None else None
            if receipt and ('request_id' in receipt or 'binding' in receipt):
                exact_keys(receipt, {'request_id', 'order_sha256', 'record_sha256', 'details', 'binding'})
                require(receipt['binding'] == digest({k: v for k, v in receipt.items() if k != 'binding'}),
                        'Changed offer receipt')
                require(receipt['request_id'] != order['request_id'] or receipt['order_sha256'] == identity,
                        'Request ID already used')
            if receipt and receipt['order_sha256'] == identity:
                index = index_value(read(current.INDEX, 8 * current.LIMIT))
                require(any(row['record'] == path for row in index['entries']), 'Missing saved offer index entry')
                saved = _reopen(order, before, receipt['record_sha256'], read)
                if change:
                    require(receipt.get('request_id') == order['request_id'], 'Missing change receipt binding')
                    _verify_change(checked, saved.job, order, receipt['details'], root)
                if repair:
                    exact_keys(receipt, {'order_sha256', 'record_sha256', 'details'})
                    offer_repair.check_delta(checked.job, saved.job, offer_repair.COMMISSION)
                    require(saved.job['offer']['repair']['order'] == repair
                            and receipt['details'] == {'repair': saved.job['offer']['repair']['result']},
                            'Different saved repair order or result')
                if profile:
                    _check_profile_result(checked, saved, profile, receipt['details'])
                fresh = offers._checked_result(saved, saved.job)
                return dict(status='reused', record_sha256=receipt['record_sha256'],
                            **receipt['details'], **_report(saved, fresh))
            require(io.checksum(before) == pin, 'Stale offer order')
            if repair:
                require(not receipt or receipt['order_sha256'] != identity, 'Stale repair receipt')
            if change:
                files = []
                pin_header = changes.order_pin(order)
                if op == 'parameters':
                    draft = changes.change_parameters(checked.job, value, pin_header)
                    details = dict(parameters=changes.mandate(draft))
                else:
                    preview = _preview(checked, value, root, order)
                    draft = deepcopy(checked.job)
                    del draft['qualification']
                    stored = dict(value, order_pin=pin_header, plan_sha256=preview['plan_hash'])
                    outcome = _fixed(checked, draft, stored, stage, files, root, preview=preview)
                    details = dict(palette=outcome)
                    if not outcome['started']:
                        draft = None
                    else:
                        draft['offer']['selection_revision'] += 1
            else:
                draft, files, details = _prepare(checked, result, op, value, stage, root)
            if draft is None:
                recheck()
                require(read(path, current.LIMIT) == before, 'Stale profile result')
                return dict(status='no-op', record_sha256=pin, **details, **_report(checked, result))
            recovery = dict(receipt=dict(order_sha256=identity, details=details), files=files,
                            payload=_recovery_payload(stage, files, draft, sweep=op == 'sweep'))
        if change and pending is not None:
            _verify_change(checked, draft, order, details, root)
        if repair:
            require(draft['offer']['repair']['order'] == repair, 'Different prepared repair')
        recheck()
        require(read(path, current.LIMIT) == before, 'Offer record changed during preparation')

        def publish():
            return current._build_locked(dict(format=current.REQUEST, expected=pin, record=draft, files=files),
                                         stage, root, synthetic=order['test_only'], recovery=recovery, receipt_root=db,
                                         fixed_order=order['input'].get('fixed'), profile_order=profile,
                                         repair_order=offer_repair.COMMISSION if repair else None,
                                         change_order=(changes.COMMISSION, order, details) if change else None)

        try:
            built = publish()
        except current.OfferCapacityError as exc:
            # Only a fresh result can be discarded. The builder checks the full
            # qualification, original bytes and encoded journal before any write.
            if pending is not None or op != 'palette' or 'candidate' not in details['palette']:
                raise
            draft['rasters'].pop()
            files = []
            details = dict(palette=dict(started=True, outcome='aborted', reason=str(exc)))
            recovery = dict(receipt=dict(order_sha256=identity, details=details), files=[], payload=[])
            built = publish()
    saved = _reopen(order, read(path, current.LIMIT), built['record_sha256'], read)
    fresh = offers._checked_result(saved, saved.job)
    require(fresh == built['offer'], 'Different saved offer')
    return dict(status=built['status'], record_sha256=built['record_sha256'], **details, **_report(saved, fresh))
