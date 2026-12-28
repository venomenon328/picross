"""One revision of a synthetic offer, through the context boundary."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from .puzzle_production import current_authoring as current, finding_decisions as findings
from .puzzle_production import raster_offers as offers, catalog_io as io
from .puzzle_production.authoring_package import require, sha
from .puzzle_production.contract import digest, exact_keys, integer

COMMISSION = object()


def declaration(value):
    exact_keys(value, {'actor', 'statement', 'timestamp_utc'})
    current.human(value)
    require(value['actor'].strip() and value['statement'].strip(), 'Explicit declaration required')


def validate(op, value):
    fields = {'candidate', 'revision'}
    if op == 'decide':
        fields |= {'display', 'assessment', 'decisions', 'choice'}
        require(isinstance(value.get('decisions'), list), 'Expected finding decisions')
        require(value.get('choice') or value.get('assessment') or value['decisions'], 'Empty decision')
    if op == 'exception':
        fields |= {'criterion', 'evidence', 'declaration', 'definition_sha256'}
    exact_keys(value, fields)
    current.identifier(value['candidate'])
    integer(value['revision'], 1, 1000000, 'raster revision')


def validate_inspection(row):
    inspection = exact_keys(row['inspection'], {'basis', 'views', 'pairs', 'revoked'})
    sha(inspection['basis'])
    required = {'definition', 'preview', 'reveal', 'proof', 'difficulty', 'grid', 'small', 'cells_clues'}
    origin = row['origin']
    if origin['kind'] == 'sweep' or origin.get('fixed', {}).get('source', {}).get('template'):
        required.add('template')
    for value in exact_keys(inspection['views'], required).values():
        sha(value)
    for field in ('definition', 'preview', 'proof', 'difficulty'):
        require(row[field] and inspection['views'][field] == row[field]['sha256'], 'Changed inspected source')
    require(inspection['views']['reveal'] == origin['reveal']['sha256'], 'Changed inspected reveal')
    exact_keys(row['review'], current.CRITERIA['raster'])
    require(isinstance(inspection['revoked'], dict), 'Expected revocation bindings')
    for binding, when in inspection['revoked'].items():
        sha(binding)
        current.ap.timestamp(when)


def original_chain(job, key):
    items = findings.subjects(job)
    chain = []
    while key is not None:
        require(key in items and key not in chain, 'Broken detail ancestry')
        chain.append(key)
        key = items[key].get('origin', {}).get('source')
    return chain


def basis(job, key):
    items = findings.subjects(job)
    chain = original_chain(job, key)
    row = items[key]
    return digest([offers._context(job), job['raster_flow'], key, row['screening_revision'],
                   row.get('screening'), [items[k].get('origin') or offers.template_ref(items[k]) for k in chain],
                   [row[k]['sha256'] for k in ('definition', 'preview', 'proof', 'difficulty')]])


def display(checked, key):
    job, result = checked.job, checked.offer_result
    offer = job['offer']
    items = findings.subjects(job)
    listed = key in offer['shortlist'] and (result['complete'] or result['subset_binding'])
    if not listed:
        # Keep a previously inspected draft addressable for PW-FIND only.
        # An empty display cannot authorize a choice or consent.
        row = items.get(key, {})
        require(not job['blockers'] and key in checked.resolved_sources and row.get('inspection')
                and row['inspection']['basis'] == basis(job, key) and not checked.candidates[key]['technical']
                and offers.inputs.screening_state(job, row) == 'Geeignet', 'Expected offer or current inspection')
        parent = checked.resolved_sources[key]
        if parent is not None:
            asset = items[parent]
            stamp = asset['template']
            require(checked.qualified(parent) and asset['file']['sha256'] == row['inspection']['views']['template']
                    and offers.template_binding(job, asset, stamp['revision']) == stamp['binding'],
                    'Different inspected template')
    members = [dict(id=k, group=result['eligible'][k], origin=items[k]['origin']['binding'],
                    revision=checked.rasters[k]['definition']['revision']) for k in offer['shortlist']] if listed else []
    return dict(candidate=key, revision=checked.rasters[key]['definition']['revision'],
                basis=basis(job, key), record_sha256=io.checksum(current.encoded(job)),
                selection_revision=offer['selection_revision'], selection=offers._selection(job),
                members=members, pair=offer['pair'], subset_binding=result['subset_binding'] if listed else None)


def material(checked, key):
    from PIL import Image, ImageDraw
    from .production_remote_inspect import cells_clues
    job = checked.job
    items = findings.subjects(job)
    row = items[key]
    definition = checked.rasters[key]['definition']
    refs = {k: row[k] for k in ('definition', 'proof', 'difficulty', 'preview')}
    refs['reveal'] = items[job['selected']['reveal']]['file']
    last = items[original_chain(job, key)[-1]]
    if 'template' in last:
        refs['template'] = last['file']
    files = {k: checked.bound(ref, 64 * current.LIMIT) for k, ref in refs.items()}
    w, h = definition['width'], definition['height']
    with Image.open(BytesIO(files['preview'])) as preview:
        grid = preview.convert('RGBA')
        draw = ImageDraw.Draw(grid)
        for i in range(w + 1):
            draw.line((12*i, 0, 12*i, 12*h), '#888888')
        for i in range(h + 1):
            draw.line((0, 12*i, 12*w, 12*i), '#888888')
        for name, image in [('grid', grid), ('small', preview.resize((w, h), Image.Resampling.NEAREST))]:
            out = BytesIO()
            image.save(out, format='PNG')
            files[name] = out.getvalue()
    with TemporaryDirectory() as tmp:
        files['cells_clues'] = cells_clues(files['definition'], Path(tmp))
    with Image.open(BytesIO(files['cells_clues'])) as sheet:
        left = max(1, *map(len, definition['rows']))
        top = max(1, *map(len, definition['columns']))
        require(sheet.format == 'PNG' and sheet.size == (3*((left+w)*24+8), (top+h)*38+16),
                'Missing inspection panels')
        sheet.load()
        for pitch, y in ((24, 0), (14, (top+h)*24+8)):
            panels = [sheet.crop((x, y, x+(left+w)*pitch+8, y+(top+h)*pitch+8))
                      for x in range(0, sheet.width, sheet.width//3)]
            require(len({p.tobytes() for p in panels}) == 3, 'Missing clue states')
    return files


def views(files):
    return {k: io.checksum(v) for k, v in files.items()}


def pairs(checked, key):
    return [':'.join(map(str, p['ids'])) for p in
            checked.rasters[key]['diagnostics']['qualification']['palette_pairs']]


def assess(before, job, key, report, evidence, palette):
    row = findings.subjects(job)[key]
    successor = row['origin']['kind'] == 'correction' and 'inspection' not in row
    optional = {'continuing'} & report.keys() if successor else set()
    exact_keys(report, {'review', 'observations', 'views', 'pairs', 'inspected'} | optional)
    require(report['inspected'] is True and report['views'] == evidence, 'Different or uninspected originals')
    review = report['review']
    exact_keys(review, current.CRITERIA['raster'])
    findings.check_summaries(review, current.CRITERIA['raster'])
    require(len({v['reason'].strip() for v in review.values()}) == len(review), 'Criterion-specific reasons required')
    for item in review.values():
        require(item['timestamp_utc'] and all(item[k].strip() for k in ('actor', 'reason', 'method')),
                'Actual review required')
    exact_keys(report['pairs'], set(palette))
    for observation in report['pairs'].values():
        require(current.text(observation, 'pair observation').strip(), 'Missing pair observation')
    prior = row.get('inspection', {})
    same_basis = prior.get('basis') == basis(job, key)
    job['findings'] = [f for f in job['findings'] if f['target'] != key]
    for f in report['observations']:
        exact_keys(f, findings.OBSERVATION)
        entry = dict(f, target=key, content=findings.identity(job, key), decision=None)
        job['findings'].append(entry)
    revoked = prior.get('revoked', {})
    if same_basis:
        previous = {findings.binding(f): f for f in before['findings'] if f['target'] == key}
        for entry in job['findings']:
            if entry['target'] != key:
                continue
            binding = findings.binding(entry)
            old = previous.get(binding)
            if old and (not findings.effective(old) or old['decision']['source'] is None):
                entry['decision'] = old['decision']
            elif match := findings.equivalent(before, job, key, entry):
                entry['decision'] = dict(match['decision'], binding=binding)
    row.update(review=review, inspection=dict(basis=basis(job, key), views=evidence, pairs=report['pairs'],
                                             revoked=revoked))
    if successor:
        continuing = report.get('continuing', [])
        require(isinstance(continuing, list) and all(isinstance(t, str) for t in continuing),
                'Expected continuing treatment texts')
        findings.carry(before, job, row['origin']['source'], key,
                       continuing=continuing, first_inspection=True)
    findings.validate(job, current.CRITERIA)


def refresh_dependents(job, key):
    """Follow existing transfers only. Lost coverage cannot return implicitly."""
    pending = [key]
    while pending:
        source = pending.pop()
        for row in job['findings']:
            decision = row['decision']
            if not decision or not decision['source'] or decision['source']['target'] != source:
                continue
            current_decision = findings.covered_decision(job, job, source, row)
            if decision != current_decision:
                row['decision'] = current_decision
                pending.append(row['target'])


def retention(job, key):
    keep = {job['selected']['reveal'], *original_chain(job, key)}
    # Every charged search must still replay, including misses and old hits.
    for pin in job['offer'].get('repair', {}).get('pins', []):
        keep.update(original_chain(job, pin['candidate'] or pin['source']['candidate']))
    return keep


def raster_scope(job):
    """Recover the immutable selection before any context operation."""
    base = deepcopy(job)
    context = base['offer'].pop('context', None)
    if context:
        if 'late_category' in context:
            base['category_id'] = None
        base['budgets']['used']['image_corrections'] = context['initial']
        base['assets'] = [a for a in base['assets'] if a['role'] != 'background']
        keep = findings.subjects(base)
        base['findings'] = [f for f in base['findings'] if f['target'] in keep]
        base['instructions'] = {k: v for k, v in base['instructions'].items() if k in keep}
        base['selected']['background'] = None
        base.update(state='background_review', integration=None)
    base.pop('info', None)
    base.pop('qualification', None)
    return base


def decision_binding(job, scope='raster'):
    if job['format'] in current.PUBLISHED_FORMATS:
        from .work_publish import local_record
        job = local_record(job)
    if scope == 'raster':
        base = raster_scope(job)
        decisions = base.pop('decisions')
        return digest([base, [d for d in decisions if d['scope'] in ('reveal', 'budget')]])
    from .production_offer_context import binding
    return binding(job, scope)


def close(job, shown, choice, consent):
    key = shown['candidate']
    offer = job['offer']
    keep = retention(job, key)
    final = offers._selection(job)
    for field in ('rasters', 'assets'):
        job[field] = [r for r in job[field] if r['id'] in keep]
    job['findings'] = [r for r in job['findings'] if r['target'] in keep]
    job['instructions'] = {k: v for k, v in job['instructions'].items() if k in keep}
    offer.update(pair=[k if k in keep else None for k in offer['pair']], shortlist=[], decision=None,
                 handover=dict(display=shown, consent=consent, final=final))
    job['selected']['raster'] = key
    job['state'] = 'background_review'
    job['decisions'].append(dict(scope='raster', binding=decision_binding(job), **choice['declaration']))


def check_context(checked, result):
    job = checked.job
    key = job['selected']['raster']
    offer = job['offer']
    record = exact_keys(offer['handover'], {'display', 'consent', 'final'})
    shown = exact_keys(record['display'], {'candidate', 'revision', 'basis', 'record_sha256', 'selection_revision',
                                            'selection', 'members', 'pair', 'subset_binding'})
    for field in ('selection', 'record_sha256'):
        sha(shown[field])
    sha(record['final'])
    require(key == shown['candidate'] and checked.qualified(key) and key in result['eligible']
            and checked.rasters[key]['definition']['revision'] == shown['revision']
            and not offer['shortlist'] and not offer['decision'] and not job['blockers']
            and set(findings.subjects(raster_scope(job))) == retention(job, key),
            'Invalid context selection')
    row = findings.subjects(job)[key]
    require(shown['basis'] == basis(job, key) == row['inspection']['basis'], 'Different inspected raster')
    exact_keys(row['inspection']['pairs'], set(pairs(checked, key)))
    require(offer['selection_revision'] in (shown['selection_revision'], shown['selection_revision'] + 1),
            'Wrong selection revision')
    members = shown['members']
    ids = [r['id'] for r in members]
    groups = [r['group'] for r in members]
    require(len(ids) == len(set(ids)) and key in ids and set(groups) <= {'direct', 'A', 'B'}
            and all(groups.count(g) <= 2 for g in groups), 'Invalid original composition')
    chosen = members[ids.index(key)]
    require(chosen == dict(id=key, revision=shown['revision'], origin=row['origin']['binding'],
                           group=result['eligible'][key]), 'Different selected member')
    consent = record['consent']
    if len(ids) == 6:
        require(consent is None and shown['subset_binding'] is None, 'Unexpected subset')
    else:
        bound = digest(['accept-subset', shown['pair'], raster_scope(job)['budgets'], sorted([m['id'], m['origin']] for m in members)])
        require(not result['remaining'] and consent and consent['scope'] == 'accept-subset'
                and consent['binding'] == shown['subset_binding'] ==
                digest([bound, shown['selection_revision'], shown['selection']]), 'Different accepted subset')
        current.human(consent)


def context(checked):
    job = checked.job
    key = job['selected']['raster']
    items = findings.subjects(job)
    row = items[key]
    facts = checked.rasters[key]
    definition = facts['definition']
    chain = original_chain(job, key)
    refs = [items[k] for k in [job['selected']['reveal'], *chain]]
    return dict(state=job['state'], selected=job['selected'], actions=[], used=job['budgets']['used'],
                handover=job['offer']['handover'], decisions=job['decisions'], parameters=job['parameters'],
                chain=refs, originals={r['file']: checked.raw[r['file']] for r in current.references(
                    dict(job, assets=[r for r in refs if 'role' in r], rasters=[r for r in refs if 'origin' in r]))},
                aspect=[definition['width'], definition['height']], mode=facts['mode'], palette=definition['palette'],
                difficulty=facts['difficulty'], proof=offers.proof_data(checked, row['proof']),
                findings=job['findings'], info=job.get('info'), integration=job['integration'],
                briefing=dict(raster=definition, commission=job['offer']['commission'],
                              reveal=refs[0], brief=job['brief']),
                backgrounds={a['id']: dict(asset=a, card=checked.candidates[a['id']],
                                           original=checked.raw[a['file']['file']],
                                           output=checked.raw[a['prepared']['file']['file']] if a['prepared'] else None,
                                           ground=job['offer']['context']['grounds'][a['id']])
                             for a in job['assets'] if a['role'] == 'background'},
                instructions=job['instructions'])


def update(checked, value):
    old = checked.job
    key = value['candidate']
    shown = display(checked, key)
    require(shown == value['display'] and shown['revision'] == value['revision'], 'Different displayed candidate')
    draft = deepcopy(old)
    del draft['qualification']
    row = findings.subjects(draft)[key]
    if value['assessment'] is not None:
        require(shown['members'], 'Only finding decisions on a blocked draft')
        assess(old, draft, key, value['assessment'], views(material(checked, key)), pairs(checked, key))
    observed = {r['id']: r for r in draft['findings'] if r['target'] == key}
    applied, errors = [], []
    for decision in value['decisions']:
        exact_keys(decision, {'id', 'expected', 'action', 'treatment', 'actor', 'timestamp_utc', 'statement'})
        name = decision['id']
        try:
            require(name in observed and name not in applied, 'Unknown or repeated finding')
            target = deepcopy(observed[name])
            findings.declare(target, **{k: v for k, v in decision.items() if k != 'id'})
            from datetime import datetime
            require(row.get('inspection', {}).get('basis') == shown['basis'], 'Missing current finding evidence')
            revoked = row['inspection']['revoked']
            stamp = decision['timestamp_utc']
            prior = revoked.get(decision['expected'])
            require(not prior or datetime.fromisoformat(stamp) > datetime.fromisoformat(prior), 'Revoked declaration')
            findings.transition(old, dict(draft, findings=[target]))
            if decision['action'] == 'revoke':
                revoked[decision['expected']] = stamp
            observed[name].update(target)
            applied.append(name)
        except ValueError as exc:
            errors.append(str(exc))
    refresh_dependents(draft, key)
    offer = draft['offer']
    if offers.selection_changed(old, draft) or row.get('inspection') != findings.subjects(old)[key].get('inspection'):
        offer['selection_revision'] += 1
        offer['decision'] = None
    choice = value['choice']
    if choice is not None:
        try:
            require(shown['members'], 'No current selectable offer')
            exact_keys(choice, {'candidate', 'revision', 'display_sha256', 'accept_subset', 'declaration'})
            declaration(choice['declaration'])
            require(key == choice['candidate'] and choice['revision'] == shown['revision']
                    and choice['display_sha256'] == digest(shown), 'Different owner choice')
            consent = None
            if choice['accept_subset'] is not None:
                require(shown['subset_binding'] and choice['accept_subset'] == shown['subset_binding'],
                        'Different subset decision')
                consent = dict(scope='accept-subset', binding=shown['subset_binding'], **choice['declaration'])
            elif shown['subset_binding']:
                require(checked.offer_result['subset_accepted'], 'Missing subset decision')
                consent = old['offer']['decision']
            require(row.get('inspection', {}).get('basis') == shown['basis'], 'Missing current inspection')
            if value['assessment'] is None:
                require(views(material(checked, key)) == row['inspection']['views'], 'Changed detail views')
            require(all(row['review'][k]['result'] != 'nicht geprüft' for k in current.CRITERIA['raster']),
                    'Incomplete assessment')
            errors.extend('Open finding: ' + name for name, f in observed.items() if not findings.effective(f))
        except ValueError as exc:
            errors.append(str(exc))
        if not errors:
            close(draft, shown, choice, consent)
    return draft, dict(applied=applied, errors=errors)


def exception(checked, value, stage, files):
    from .production_offer import _stage
    key = value['candidate']
    draft = deepcopy(checked.job)
    del draft['qualification']
    row = findings.subjects(draft)[key]
    facts = checked.rasters[key]
    diagnostics = facts['diagnostics']
    allowed = {'palette:' + ':'.join(map(str, pair['ids']))
               for pair in diagnostics['qualification']['palette_pairs'] if pair['status'] == 'negative'}
    if 'frame' in diagnostics:
        allowed.add('frame')
    declaration(value['declaration'])
    criterion = value['criterion']
    require(key in checked.offer_groups and criterion in allowed and not any(e['criterion'] == criterion for e in row['exceptions'])
            and value['definition_sha256'] == row['definition']['sha256']
            and value['revision'] == facts['definition']['revision'], 'Invalid or duplicate technical exception')
    raw = current.text(value['evidence'], 'exception evidence').encode()
    require(raw.strip(), 'Missing exception evidence')
    path = offers.payload_path(draft, key, 'exception-' + digest(value))
    row['exceptions'].append(dict(criterion=criterion, candidate_id=key, revision=value['revision'],
                                  definition_sha256=value['definition_sha256'], **value['declaration'],
                                  evidence=_stage(path, raw, stage, files)))
    if offers.selection_changed(checked.job, draft):
        draft['offer']['selection_revision'] += 1
        draft['offer']['decision'] = None
    return draft, {}
