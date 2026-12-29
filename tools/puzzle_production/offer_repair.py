"""Bounded RP-5 admission, execution and derivation replay for synthetic offers."""
from copy import copy, deepcopy
from subprocess import TimeoutExpired
from time import monotonic

from . import catalog_rating, current_authoring as current, current_tools, editor_raster
from . import palette_gate, raster_inputs as inputs, raster_offers as offers, raster_parameters as params
from . import repair, verifier
from .authoring_package import require
from .contract import Aborted, Budget, digest, exact_keys, integer

COMMISSION = object()


def fingerprints(plan, prior, candidate=None):
    # A renamed output, a fresh proof, prose, or a wider authorization alone
    # cannot turn the same search on the same definition into a new experiment.
    area = sorted(plan.get('region') or open_cells(plan))
    # Retain the three ceilings and a justification marker even after a miss
    # loses its full order. The next commission covers this evidence too.
    limits = {key: plan['config'][key] for key in ('max_candidates', 'max_steps', 'max_changes')}
    limits['motivated'] = bool((plan['extra_changes_reason'] or '').strip())
    return dict(limits=limits, source=plan['source'], mask=offers.mask_identity(plan), candidate=candidate,
                commission=digest([prior, plan, candidate]),
                search=digest([plan['source']['definition_sha256'], plan['profile'], area, plan['config']]),
                hypothesis=digest(' '.join(plan['hypothesis'].casefold().split())))


def open_cells(plan):
    return [(x, y) for y, line in enumerate(plan['cells']) for x, locked in enumerate(line) if not locked]


def derivation(plan, definition, edits):
    base = {k: plan[k] for k in ('source', 'output', 'profile', 'label', 'rationale', 'cells',
                                 'feature_cells', 'mask_sha256')}
    return dict(base, crop=[0, 0, definition['width'], definition['height']], edits=edits,
                max_changes=plan['config']['max_changes'], search=plan)


def check_basis(checked, parent, plan):
    definition = checked.rasters[parent['id']]['definition']
    offers.fixed_definition(checked, parent, derivation(plan, definition, []))
    require(params.permissions(checked.job['parameters']['approved'][0])['cell_edits'], 'Cell repair not approved')
    proof = offers.proof_data(checked, parent['proof'])
    require(proof and proof['status'] in ('stalled', 'aborted'), 'Expected unresolved proof')
    # Unsolved proof and absent difficulty are the only expected technical gaps.
    gaps = checked.candidates[parent['id']]['technical']
    if not checked.rasters[parent['id']]['diagnostics']['qualification']['parameter_match'] or parent['proof'] != current.findings.subjects(checked.job)[parent['id']]['proof']:
        # Re-evaluate the retained original without replacing the live card.
        historical = copy(checked)
        historical.candidates = {}
        historical.rasters = {}
        gaps = historical.raster(parent, technical=True, ready=False)['missing']
    require(len(gaps) == 2 and not parent['difficulty'],
            'Resolve technical source issues first')
    require(plan['profile'] == 'paired' or not proof['profile']['id'].startswith('paired-'), 'Keep the paired source profile')
    config = params.validate_search(plan['config'], definition['width'], definition['height'])
    require(config['max_changes'] and config['max_candidates'] >= 2 and config['max_steps']
            and all(config[k] > 0 for k in ('search_lines', 'search_seconds', 'final_lines', 'final_seconds')),
            'Reserve a real search and separate final certification')
    space = set(open_cells(plan))
    require(space and ('region' not in plan or set(map(tuple, plan['region'])) <= space),
            'Expected an unprotected search region')
    return definition, proof


def check_successor(checked, parent, child, fixed):
    plan = fixed['search']
    definition, _ = check_basis(checked, parent, plan)
    technical = checked.candidates[child['id']]['technical']
    if not checked.rasters[child['id']]['diagnostics']['qualification']['parameter_match']:
        historical = copy(checked)
        historical.candidates, historical.rasters = {}, {}
        technical = historical.raster(child, technical=True, ready=False)['missing']
    require(fixed == derivation(plan, definition, fixed['edits']) and fixed['edits']
            and child['proof'] and child['difficulty'] and 'profile_check' not in child
            and not technical,
            'Expected a changed, certified repair')
    require(not params.frame_failures(params.frame_edges(checked.rasters[child['id']]['definition']['solution'])),
            'Repair needs a clean frame')
    key = inputs.matrix_key(checked.rasters[child['id']]['definition'])
    for row in checked.job['rasters']:
        if row['id'] == child['id']:
            break
        require(inputs.matrix_key(checked.rasters[row['id']]['definition']) != key, 'Duplicate repair matrix')
    if 'region' in plan:
        area = set(map(tuple, plan['region']))
        require(all((e['x'], e['y']) in area for e in fixed['edits']), 'Edit outside repair region')
    proof = offers.proof_data(checked, child['proof'])
    editor_raster.check_end(checked.rasters[child['id']]['definition'], proof)


def check_round(job, number, pin, order):
    # All hits and the last round retain their order. Only the last round
    # can reach the reserve, and repeat checks use every hypothesis hash.
    if order is not None:
        inputs.check_round(job, order, number)
    limits = exact_keys(pin['limits'], {'max_candidates', 'max_steps', 'max_changes', 'motivated'})
    integer(limits['max_candidates'], 2, 128, 'candidate limit')
    integer(limits['max_steps'], 1, 1024, 'proposal limit')
    integer(limits['max_changes'], 1, 2500, 'edit limit')
    require(type(limits['motivated']) is bool, 'Expected an edit justification marker')
    require(number <= 5 and (number > 1 or limits['max_candidates'] <= 64 and limits['max_steps'] <= 512),
            'Repair round exceeds its candidate or proposal limit')
    require(limits['max_changes'] <= 2 or number > 1 and limits['motivated'],
            'Motivate extra edits before a later search')


def charge(job, plan, candidate=None):
    count = job['budgets']['used']['repair_rounds'] + 1
    prior = job['offer'].get('repair', {}).get('pins', [])
    pin = fingerprints(plan, prior, candidate)
    check_round(job, count, pin, plan)
    require(all(pin['search'] != old['search'] and (count < 3 or pin['hypothesis'] != old['hypothesis'])
                for old in prior), 'Repeated search or hypothesis')
    job['budgets']['used'] = inputs.charge(job['budgets']['used'], 'rp5', reserve=plan.get('reserve', False),
                                          limits=job['budgets']['limits'])
    job['offer']['selection_revision'] += 1
    job['offer']['repair'] = dict(order=plan, plan=digest(plan), pins=[*prior, pin])


def check_delta(previous, job, commission):
    require(previous and commission is COMMISSION, 'Expected commissioned search')
    expected = deepcopy(previous)
    expected.pop('qualification', None)
    summary = job['offer']['repair']
    result = summary['result']
    charge(expected, summary['order'], result.get('candidate'))
    expected['offer']['repair']['result'] = result
    if 'candidate' in result:
        require(len(job['rasters']) == len(previous['rasters']) + 1, 'Expected one new repair')
        child = job['rasters'][-1]
        require(child['id'] == result['candidate'] == summary['order']['output']
                and child['origin']['fixed']['search'] == summary['order']
                and not child['review'] and not child['exceptions'] and not child['screening_revision']
                and 'screening' not in child, 'Different commissioned successor')
        expected['rasters'].append(child)
    require(digest(expected) == digest({k: v for k, v in job.items() if k != 'qualification'}),
            'Different repair delta')


def validate_summary(job):
    summary = exact_keys(job['offer']['repair'], {'order', 'plan', 'pins', 'result'})
    plan = summary['order']
    offers.validate_repair(plan)
    pins = summary['pins']
    result = summary['result']
    require(isinstance(result, dict), 'Expected a repair result')
    retired = job['offer'].get('retired_rounds', 0)
    require(isinstance(pins, list) and 1 <= len(pins) <= 5 and len(pins) + retired == job['budgets']['used']['repair_rounds']
            and summary['plan'] == digest(plan)
            and pins[-1] == fingerprints(plan, pins[:-1], result.get('candidate')), 'Wrong repair binding')
    for pin in pins:
        exact_keys(pin, {'limits', 'search', 'hypothesis', 'source', 'mask', 'commission', 'candidate'})
        offers.validate_source(pin['source'])
        current.ap.sha(pin['mask'])
        current.ap.sha(pin['commission'])
        current.ap.sha(pin['search'])
        current.ap.sha(pin['hypothesis'])
    # Successors are appended in charge order. Misses have no row.
    children = [row for row in job['rasters'] if 'search' in row['origin'].get('fixed', {})]
    hits = [(i, pin) for i, pin in enumerate(pins, 1) if pin['candidate'] is not None]
    require(len(children) == len(hits), 'Uncharged or missing repair successor')
    orders = {len(pins): plan}
    for child, (number, pin) in zip(children, hits):
        order = child['origin']['fixed']['search']
        offers.validate_repair(order)
        orders[number] = order
        require(pin == fingerprints(order, pins[:number-1], child['id']) and child['id'] == order['output'],
                'Different charged repair successor')
    for number, pin in enumerate(pins, 1):
        check_round(job, number + retired, pin, orders.get(number))
    require(len({p['search'] for p in pins}) == len(pins)
            and all(pin['hypothesis'] not in {p['hypothesis'] for p in pins[:i]} for i, pin in enumerate(pins) if i + retired >= 2),
            'Duplicate repair plan or hypothesis')
    found = result.get('outcome') == 'found'
    exact_keys(result, {'outcome', 'reason', 'candidates', 'proposals', 'search', 'final', 'selected'}
               | ({'candidate'} if found else set()))
    require(result['outcome'] in ('aborted', 'budget_exhausted', 'duplicate', 'found')
            and type(result['selected']) is bool and (not found or result['selected'] and result['candidate'] == plan['output'])
            and (result['reason'] is None) == found, 'Invalid repair outcome')
    if not found:
        current.text(result['reason'], 'repair reason')
        require(result['reason'].strip() and (result['outcome'] != 'duplicate' or result['selected']),
                'Missing reason or duplicate without a hit')
    config = plan['config']
    integer(result['candidates'], 0 if result['outcome'] == 'aborted' else 1, config['max_candidates'], 'started evaluations')
    integer(result['proposals'], 0, config['max_steps'], 'proposals')
    require(result['candidates'] <= result['proposals'] + 1 and
            (result['selected'] or result['outcome'] in ('aborted', 'budget_exhausted'))
            and (result['outcome'] != 'budget_exhausted' or not result['selected'])
            and (not found or result['candidates'] >= 2 and result['final']['lines'] > 0),
            'Inconsistent repair selection or counts')
    for phase in ('search', 'final'):
        usage = exact_keys(result[phase], {'seconds', 'lines', 'pair_work', 'pair_peak_records'})
        integer(usage['lines'], 0, config[phase + '_lines'], 'line evaluations')
        integer(usage['pair_work'], 0, 20000000, 'pair work')
        integer(usage['pair_peak_records'], 0, 250000, 'peak records')
        require(type(usage['seconds']) in (float, int) and usage['seconds'] >= 0, 'Invalid elapsed time')


def check_summary(checked):
    from .offer_changes import at_source, replay
    job = checked.job
    summary = job['offer']['repair']
    items = current.findings.subjects(job)
    for pin in summary['pins'][:-1]:
        source = pin['source']
        key = source['candidate']
        require(key in checked.rasters, 'Missing search basis')
        parent = offers.fixed_basis(items[key], source)
        definition = checked.rasters[key]['definition']
        require(source == offers.fixed_source(at_source(job, source), parent, definition, stamp=source['template']),
                'Different charged repair basis')
    plan = summary['order']
    source = plan['source']
    check_basis(replay(checked, at_source(job, source)), offers.fixed_basis(items[source['candidate']], source), plan)


def usage(budget, started):
    return dict(seconds=round(monotonic() - started, 6), lines=budget.lines,
                pair_work=budget.pair_work, pair_peak_records=budget.pair_peak_records)


def run(checked, draft, plan, stage, files, root):
    from tools.production_offer import _append, _fixed_basis, names
    from tools.production_remote_raster import correction_label

    parent = _fixed_basis(checked, plan['source'])
    key = plan['output']
    require(key not in current.findings.subjects(draft), 'Occupied repair ID')
    directory = f'content/authoring/{draft["puzzle_id"]}/data/{key}'
    names([*(r['file'] for r in current.references(draft)), directory + '/definition.json'])
    require(not current.io.safe(root, directory).exists(), 'Occupied repair directory')
    offers.check_mask(draft, plan)
    definition, proof = check_basis(checked, parent, plan)
    puzzle = catalog_rating.definition(checked.bound(parent['definition'], 2 * current.LIMIT))[1]
    require(verifier.verify(puzzle, proof, Budget(300, 1000000))['proof_verified'], 'Invalid source proof')
    charge(draft, plan)
    config = plan['config']
    matrix = definition['solution']
    colors = [dict(id='c' + str(p['id']), rgb='#' + p['color']) for p in definition['palette']]
    design = dict(source_id=parent['id'], width=definition['width'], height=definition['height'],
                  mode='color', palette=colors)
    wire = [['c' + str(v) if v else 'empty' for v in line] for line in matrix]
    palette = {p['id'] for p in colors}
    cert = None if plan['profile'] == 'line' else dict(
        profile='paired-lines-color', max_pair_work=20000000, max_pair_records=250000)
    mask = plan['cells']
    if 'region' in plan:
        allowed = set(map(tuple, plan['region']))
        mask = [[(x, y) not in allowed for x in range(definition['width'])] for y in range(definition['height'])]
    start = monotonic()
    budget = Budget(config['search_seconds'], config['search_lines'])
    status, reason, selected, frontier, history, attempts = repair.explore(
        wire, design, mask, proof['final_domains'], config, budget, stage, cert,
        admissible=lambda trial: params.used_foreground(trial, 'empty') == palette)
    result = dict(outcome=status, reason=reason, selected=selected is not None, proposals=len(attempts),
                  candidates=len(history) + sum(a['outcome'] == 'evaluation_aborted' for a in attempts),
                  search=usage(budget, start), final=dict(seconds=0, lines=0, pair_work=0, pair_peak_records=0))
    draft['offer']['repair']['result'] = result
    if selected is None:
        return result

    changed = [[0 if v == 'empty' else int(v[1:]) for v in line] for line in frontier.states[selected]['matrix']]
    edits = [dict(x=x, y=y, before=matrix[y][x], after=v)
             for y, line in enumerate(changed) for x, v in enumerate(line) if matrix[y][x] != v]
    if not edits:
        return finish(result, 'aborted', 'unchanged_reference')
    fixed = derivation(plan, definition, edits)
    after, anchors = offers.fixed_definition(checked, parent, fixed)
    identity = inputs.matrix_key(after)
    if any(inputs.matrix_key(row['definition']) == identity for row in checked.rasters.values()):
        return finish(result, 'duplicate', 'existing_matrix')
    start = monotonic()
    final = Budget(config['final_seconds'], config['final_lines'])
    output = stage / 'final'
    try:
        if params.frame_failures(params.frame_edges(changed)):
            return finish(result, 'aborted', 'final_frame')
        palette_gate.early(frontier.states[selected]['matrix'], dict(design, source_id=key), budget=final)
        certified = current_tools.raster(after, output, mode=checked.rasters[parent['id']]['mode'],
                                         profile=plan['profile'], final_budget=final)
        if not certified['certified']:
            return finish(result, 'aborted', 'final_' + certified['status'])
        payload = {field: current.io.read(output, ref['file'], ref['bytes'])
                   for field, ref in certified['files'].items()}
        final.check()
    except (Aborted, ValueError, TimeoutExpired, OSError) as exc:
        return finish(result, 'aborted', 'final_' + (str(exc) if isinstance(exc, (Aborted, ValueError))
                                                        else type(exc).__name__))
    finally:
        result['final'] = usage(final, start)
    data = parent['origin']
    _append(draft, key, correction_label(plan), payload, stage, files,
            lambda row: offers.origin(draft, row, 'correction', data['palette'], anchors,
                                      (parent['id'], data['binding']), fixed=fixed))
    result['candidate'] = key
    pins = draft['offer']['repair']['pins']
    pins[-1] = fingerprints(plan, pins[:-1], key)
    return result


def finish(result, outcome, reason):
    result.update(outcome=outcome, reason=reason)
    return result
