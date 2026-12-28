"""Owner amendments and palette transformations in the isolated offer flow."""
from copy import copy, deepcopy

from . import current_authoring as current, editor_raster, raster_inputs as inputs
from . import raster_offers as offers, raster_parameters as params
from .authoring_package import require
from .contract import digest, exact_keys, integer

COMMISSION = object()


def fixed_fields(job, option):
    fields = offers.corridor_fields(option)
    return {k: fields[k] for k in set(job['offer']['commission']['fixed']) | {'protected_features'}}


def mandate(job):
    offer = job['offer']
    reveal = next(d for d in job['decisions'] if d['scope'] == 'reveal')
    return dict(reveal=current.identity(current.findings.subjects(job)[job['selected']['reveal']]),
                fixed_sha256=digest(fixed_fields(job, job['parameters']['approved'][0])),
                decision=digest(reveal), commission_revision=offer['commission']['revision'],
                context_revision=offer['context_revision'], previous=digest(job['parameters']['approved']))


def validate_parameters(value):
    exact_keys(value, {'source', 'approved', 'amendments', 'declaration'})
    exact_keys(value['source'], {'reveal', 'decision', 'commission_revision', 'context_revision', 'previous', 'fixed_sha256'})
    require(isinstance(value['amendments'], dict), 'Expected specific amendments')
    declaration = exact_keys(value['declaration'], {'actor', 'statement', 'timestamp_utc'})
    current.human(declaration)
    require(declaration['actor'].strip() and declaration['statement'].strip(), 'Explicit owner decision required')
    option = params.validate_v2(value['approved'])
    require(option['format'] == params.FORMAT_V2, 'Expected one v2 corridor')
    colors = option['constraints']['foreground_colors']
    require(all(v is None or v in ((1,) if option['mode'] == 'mono' else range(2, 9))
                for k, v in colors.items() if k != 'kind'), 'Conflicting color limits')
    features = option['derivation']['protected_features']
    require(len(features) == len(set(features)) and all(f.strip() for f in features), 'Distinct features required')


def legacy_stamp(job, data, asset):
    """Match a B2g sweep to evidence in its original corridor, never by ID alone."""
    token = offers._context(job)

    def matches(ref):
        return (ref and ref['id'] == data['source'] and ref['sha256'] == asset['file']['sha256']
                and ref['binding'] and data['context'] == digest(
                    [token, 'sweep', (ref['id'], ref['binding']), data['protected']]))

    live = offers.template_ref(asset)
    if matches(live):
        return live
    # Sibling rows from the same assessment can share the same evidence.
    plans = list(job['offer'].get('repair', {}).get('pins', []))
    for row in job['rasters']:
        if 'fixed' in row['origin']:
            plans.append(row['origin']['fixed'])
        if 'profile_check' in row:
            plans.append(row['profile_check'])
    for plan in plans:
        ref = plan['source']['template']
        if matches(ref):
            return ref
    # A reassessment may have changed only the revision. Check the original
    # and preceding revisions without scanning an unbounded revision range.
    for revision in {1, live['revision'] - 1}:
        if 0 < revision < live['revision']:
            ref = dict(live, revision=revision, binding=offers.template_binding(job, asset, revision))
            if matches(ref):
                return ref
    # No surviving evidence. Preserve the row as unavailable, never relabel it.
    return None


def change_parameters(job, value, order_pin):
    validate_parameters(value)
    require(digest(value['source']) == digest(mandate(job)), 'Stale or foreign mandate')
    offer = job['offer']
    before = offers.corridor_fields(job['parameters']['approved'][0])
    after = offers.corridor_fields(value['approved'])
    require(before != after, 'Unchanged corridor')
    protected = set(offer['commission']['fixed']) | {'protected_features'}
    amendments = {k: dict(before=before[k], after=after[k]) for k in protected if before[k] != after[k]}
    require(digest(value['amendments']) == digest(amendments),
            'Explicitly amend each changed fixed instruction and protection')
    draft = deepcopy(job)
    draft.pop('qualification', None)
    updated = draft['offer']
    # Preserve only contexts still named by origins, profile evidence or RP-5 pins.
    history = updated.setdefault('history', {})
    retained = {key for entry in history.values() for key in entry['rows']}
    rows = [r['id'] for r in job['rasters'] if r['id'] not in retained]
    token = offers._context(job)
    if rows or token in operation_contexts(job):
        # Earlier synthetic sweep rows have only the assessment digest in
        # their origin. Keep its explicit reference before reassessment.
        items = current.findings.subjects(job)
        stamps = {key: legacy_stamp(job, items[key]['origin'], items[items[key]['origin']['source']]) for key in rows
                  if items[key]['origin']['kind'] == 'sweep' and 'stamp' not in items[key]['origin']}
        history[token] = dict(rows=rows, stamps=stamps, revision=offer['context_revision'],
                              approval=offer.get('approval'), corridor=job['parameters']['approved'][0])
    updated.update(context_revision=offer['context_revision'] + 1,
                   selection_revision=offer['selection_revision'] + 1, shortlist=[], decision=None)
    draft['parameters']['approved'] = [value['approved']]
    updated['amendment'] = dict(order=order_pin, **{k: v for k, v in value.items() if k != 'approved'})
    updated['approval'] = digest([updated['amendment'], value['approved'], history])
    for row in draft['rasters']:
        if row.pop('screening', None):
            row['screening_revision'] += 1
    return draft


def operation_contexts(job):
    plans = [row['profile_check'] for row in job['rasters'] if 'profile_check' in row]
    plans.extend(job['offer'].get('repair', {}).get('pins', []))
    return {p['source'].get('context_sha256') for p in plans}


def historical(job, token):
    if token == offers._context(job):
        return job
    require(token in job['offer'].get('history', {}), 'Unknown historical authority')
    entry = job['offer']['history'][token]
    offer = dict(job['offer'], context_revision=entry['revision'], approval=entry['approval'])
    return dict(job, offer=offer, parameters=dict(proposed=[], approved=[entry['corridor']]))


def original(job, key):
    for token, entry in job['offer'].get('history', {}).items():
        if key in entry['rows']:
            return historical(job, token)
    return job


def at_source(job, source):
    if 'context_sha256' in source:
        return historical(job, source['context_sha256'])
    return original(job, source['candidate'])


def validate_history(job):
    offer = job['offer']
    amendment = exact_keys(offer['amendment'], {'source', 'amendments', 'declaration', 'order'})
    current.ap.sha(amendment['order'])
    option, = job['parameters']['approved']
    validate_parameters(dict({k: v for k, v in amendment.items() if k != 'order'}, approved=option))
    expected = mandate(job)
    previous = fixed_fields(job, option)
    for field, delta in amendment['amendments'].items():
        exact_keys(delta, {'before', 'after'})
        require(field in previous and digest(delta['after']) == digest(previous[field])
                and delta['before'] != delta['after'], 'Invalid fixed amendment')
        previous[field] = delta['before']
    expected['fixed_sha256'] = digest(previous)
    current.ap.sha(amendment['source']['previous'])
    expected.update(context_revision=offer['context_revision'] - 1, previous=amendment['source']['previous'])
    require(digest(expected) == digest(amendment['source']) and expected['previous'] != digest([option])
            and offer['approval'] == digest([amendment, option, offer['history']]), 'Invalid corridor decision')
    rows = {r['id'] for r in job['rasters']}
    contexts = operation_contexts(job)
    retired = set()
    revisions = set()
    for token, entry in offer['history'].items():
        exact_keys(entry, {'rows', 'stamps', 'revision', 'approval', 'corridor'})
        revision = integer(entry['revision'], 2, offer['context_revision'] - 1, 'historical revision')
        require(revision not in revisions, 'Repeated context')
        revisions.add(revision)
        if entry['approval'] is not None:
            current.ap.sha(entry['approval'])
        require(params.validate_v2(entry['corridor'])['format'] == params.FORMAT_V2, 'Expected historical v2')
        if revision == expected['context_revision']:
            require(expected['previous'] == digest([entry['corridor']])
                    and previous == fixed_fields(job, entry['corridor']), 'Different previous configuration')
        ids = entry['rows']
        # An empty entry was justified by a profile or RP-5 pin on the
        # verified open record. Only closure may retire the profile row.
        # Approval still covers the unmodified history, and retained pins
        # still replay against their exact token.
        require(isinstance(ids, list) and (ids or token in contexts or 'handover' in offer)
                and len(set(ids)) == len(ids) and (set(ids) <= rows or 'handover' in offer and not retired.intersection(ids))
                and token == offers._context(historical(job, token)), 'Invalid historical context')
        items = current.findings.subjects(job)
        # The immutable approval hashes the original ID lists and stamps.
        # After selection only retained chains still have payload rows.
        retired.update(ids)
        require(set(entry['stamps']) <= set(ids) and set(entry['stamps']).intersection(items) ==
                {k for k in ids if k in items and items[k]['origin']['kind'] == 'sweep'
                                         and 'stamp' not in items[k]['origin']}, 'Different historical stamps')
        rows.difference_update(ids)


def replay(checked, job):
    if checked.job is job:
        return checked
    view = copy(checked)
    view.job = job
    return view


def palette_source(job, row, definition, *, stamp=None):
    return dict(offers.fixed_source(job, row, definition, stamp=stamp),
                basis_sha256=offers._context(original(job, row['id'])))


def validate_palette(plan, *, stored=False):
    from tools import production_remote_raster as operations

    exact_keys(plan, operations.FIELDS['palette'] | {'feature_cells'} | ({'order_pin'} if stored else set()))
    require(isinstance(plan['source'], dict), 'Expected palette source')
    source = dict(plan['source'])
    current.ap.sha(source.pop('basis_sha256', None))
    offers.validate_source(source)
    operations.validate_derivation('palette', plan)
    require(plan['rationale'].strip(), 'Describe the palette change')
    if stored:
        current.ap.sha(plan['order_pin'])
        current.ap.sha(plan['plan_sha256'])


def comparison(checked, parent, plan, order_pin):
    job = checked.job
    source = plan['source']
    before = checked.rasters[parent['id']]['definition']
    require(source == palette_source(job, parent, before, stamp=source['template']), 'Different palette basis')
    require(digest(plan['expected_palette']) == digest(before['palette']), 'Different original palette')
    option, = job['parameters']['approved']
    rect = [0, 0, before['width'], before['height']]
    params.crop_rectangle(rect, *rect[2:], plan['cells'], [], before['solution'], empty=0)
    offers._protection(dict(plan, crop=rect), before, parent['origin'], option['derivation']['protected_features'])
    offers.check_mask(job, plan)
    proof = offers.proof_data(checked, parent['proof'])
    require(not proof or plan['profile'] == 'paired' or not proof['profile']['id'].startswith('paired-'),
            'Keep the paired source profile')
    after = editor_raster.palette_target(before, plan['target'])
    mode = 'mono' if len(after['palette']) == 1 else 'color'
    require(mode == option['mode'], 'Approve the target mode separately')
    params.result(option, dict(after, mode=mode), after['solution'], empty=0)
    require(before['solution'] == after['solution'] or option['derivation']['cell_edits'], 'Cell edits not approved')
    require(all(not locked or before['solution'][y][x] == after['solution'][y][x]
                for y, line in enumerate(plan['cells']) for x, locked in enumerate(line)), 'Protected palette role changed')
    if after != before:
        after['revision'] = integer(before['revision'] + 1, 1, 1000000, 'palette revision')
    raw = checked.bound(parent['definition'], 2 * current.LIMIT)
    views = editor_raster.transition_views(before, raw, after, current.encoded(after),
                                           checked.rasters[parent['id']]['mode'], mode,
                                           candidates=(parent['id'], plan['output']))
    for view in views:
        view.update(save='unregistered')
    clean = dict(plan, plan_sha256=None)
    clean.pop('order_pin', None)
    binding = digest(['pw-offer-palette/v1', order_pin, offers._context(job), clean, *views])
    if 'order_pin' in plan:
        require(plan['plan_sha256'] == binding, 'Different retained comparison')
    return dict(id=job['puzzle_id'], plan_hash=binding, before=views[0], after=views[1])


def order_pin(order):
    # Hydration is a transport property. Persist the same semantic plan on both
    # paths, but require the transport-specific preview and receipt at admission.
    return digest([order['request_id'], order['puzzle_id'], order['raster_flow'], order['test_only'],
                   order['source']['record_sha256'], order['source']['main_commit']])


def preview_pin(order, comparison_pin):
    return digest([comparison_pin, order['source']['published_sha256']])


def check_delta(previous, job, commission):
    marker, order, details = commission
    require(marker is COMMISSION and previous and order['source']['record_sha256'] ==
            current.io.checksum(current.encoded(previous)), 'Expected exact offer predecessor')
    op, value = next(iter(order['input'].items()))
    if op == 'parameters':
        expected = change_parameters(previous, value, order_pin(order))
        require(details == {'parameters': mandate(expected)}, 'Different parameter result')
    else:
        require(op == 'palette' and value['plan_sha256'], 'Expected palette apply')
        expected = deepcopy(previous)
        del expected['qualification']
        result = details['palette']
        require(set(details) == {'palette'} and result['started'] is True, 'Missing palette charge')
        budgets = expected['budgets']
        budgets['used'] = inputs.charge(budgets['used'], 'fixed', limits=budgets['limits'])
        expected['offer']['selection_revision'] += 1
        expected['offer']['decision'] = None
        if result['outcome'] in ('solved', 'stalled'):
            row = job['rasters'][-1]
            plan = row['origin']['fixed']
            require(row['id'] == value['output'] == result['candidate']
                    and plan == dict(value, order_pin=order_pin(order), plan_sha256=plan['plan_sha256'])
                    and preview_pin(order, plan['plan_sha256']) == value['plan_sha256']
                    and row['proof'] and bool(row['difficulty']) == (result['outcome'] == 'solved')
                    and not row['review'] and not row['exceptions'] and not row['screening_revision']
                    and 'screening' not in row, 'Different palette successor')
            expected['rasters'].append(row)
        else:
            require(result['outcome'] in ('duplicate', 'aborted') and 'candidate' not in result,
                    'Invalid palette outcome')
    require(digest(expected) == digest({k: v for k, v in job.items() if k != 'qualification'}),
            'Different commissioned offer transition')
