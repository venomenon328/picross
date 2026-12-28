"""Context work on an already closed synthetic raster offer. No live dispatch."""
from copy import deepcopy

from . import production_remote_steps as steps
from .production_offer_detail import declaration
from .puzzle_production import current_authoring as current, finding_decisions as findings, catalog_io as io
from .puzzle_production.authoring_package import require
from .puzzle_production.contract import digest, exact_keys, integer

COMMISSION = object()
PROFILE = 'picross-background-png2304x768-v1'
FINAL = ('final', 'integration')
EMPTY = ('none', 'standard')


def backgrounds(job):
    return {a['id']: a for a in job['assets'] if a['role'] == 'background'}


def binding(job, scope):
    selected = job['selected']['background']
    require(selected and 'context' in job['offer'], 'Missing background decision subject')
    if scope == 'background':
        context = {k: v for k, v in job['offer']['context'].items() if k != 'late_category'}
        return digest([job['puzzle_id'], job['offer']['handover'], selected,
                       backgrounds(job).get(selected), context])
    require(job['category_id'] and 'info' in job, 'Final selection needs category and editorial material')
    current.notes.ready(job['info'])
    # Bind the complete reduced selection, independent of registration and transport.
    body = {k: v for k, v in job.items() if k not in ('qualification', 'integration', 'state', 'decisions')}
    return digest([scope, body, [d for d in job['decisions'] if d['scope'] not in FINAL]])


def inspection(review, ground):
    require(set(review) == current.CRITERIA['background'] and
            all(r['timestamp_utc'] and r['result'] != 'nicht geprüft' and not r['accepted']
                and all(r[k].strip() for k in ('actor', 'method', 'reason')) for r in review.values()),
            'Explicit original and output inspections required')
    integer(ground, 0, 254, 'neutral non-white inspection ground')


def validate(job):
    ctx = job['offer']['context']
    require(isinstance(ctx, dict), 'Expected context evidence')
    exact_keys(ctx, {'initial', 'policy', 'grounds', 'corrections', 'retained'} | (ctx.keys() & {'late_category'}))
    if 'late_category' in ctx:
        require(ctx['late_category'] == job['category_id'] and job['category_id'], 'Different final category')
    integer(ctx['initial'], 0, job['budgets']['used']['image_corrections'], 'prior image use')
    policy = exact_keys(ctx['policy'], {'count', 'authority'})
    integer(policy['count'], 0, 20, 'context count')
    if policy['count'] != 3:
        declaration(policy['authority'])
    else:
        require(policy['authority'] is None, 'Unexpected count exception')
    assets = backgrounds(job)
    require(type(ctx['retained']) is bool and isinstance(ctx['corrections'], list), 'Wrong context history')
    used = ctx['initial']
    for row in ctx['corrections']:
        exact_keys(row, {'basis', 'change', 'continuing', 'rounds', 'original', 'replacement'})
        current.text(row['change'], 'correction')
        require(row['original'] != row['replacement'], 'Unchanged correction')
        used += integer(row['rounds'], 1, 2, 'correction rounds')
    require(used == job['budgets']['used']['image_corrections'] and used - ctx['initial'] <= 2,
            'Different context costs or correction limit reached')
    require(set(assets) == set(ctx['grounds']) and len(assets) <= 20 and
            len({a['file']['sha256'] for a in assets.values()}) == len(assets), 'Different context originals required')
    for key, asset in assets.items():
        require(key not in EMPTY and asset['profile'] == PROFILE, 'Expected HG31 context')
        ground = exact_keys(ctx['grounds'][key], {'original', 'output'})
        viewed = (asset['prepared'] or {}).get('inspection')
        inspection(viewed['original_review'] if viewed else asset['review'], ground['original'])
        if viewed:
            inspection(viewed['review'], ground['output'])
        else:
            require(ground['output'] is None, 'Missing output evidence')
    chosen = job['selected']['background']
    scopes = {d['scope'] for d in job['decisions']}
    require(('background' in scopes) == bool(chosen) and 'motif' not in scopes, 'Different actual selection')
    if chosen:
        require(ctx['retained'] and set(assets) == (set() if chosen in EMPTY else {chosen})
                and (chosen in EMPTY or (assets[chosen]['prepared'] or {}).get('inspection')),
                'Expected reduced inspected selection')
    else:
        require(len(assets) >= (1 if ctx['retained'] else policy['count']) and not scopes.intersection(FINAL),
                'Incomplete offer')
    phase = 'content_ready' if chosen else 'background_review'
    if set(FINAL) <= scopes:
        phase = 'registered' if job['integration'] else 'editorially_approved'
    require(job['state'] == phase, 'Different context readiness')


def reopen_choice(job):
    job['selected']['background'] = None
    job['state'] = 'background_review'
    job['decisions'] = [d for d in job['decisions'] if d['scope'] not in (*FINAL, 'background')]
    job['findings'] = [f for f in job['findings'] if f['target'] != findings.COMBINATION]


def intake(old, job, value, stage, files, source):
    from .production_offer import _stage
    exact_keys(value, {'images', 'policy', 'correction', 'rounds'})
    correction = value['correction']
    if correction is None:
        require('context' not in job['offer'] and len(value['images']) == value['policy']['count'] > 0,
                'Expected the entire initial context offer')
        job['offer']['context'] = dict(initial=job['budgets']['used']['image_corrections'],
                                       policy=value['policy'], grounds={}, corrections=[], retained=False)
    else:
        exact_keys(correction, {'basis', 'change', 'continuing'})
        current.text(correction['change'], 'correction')
        require(correction['basis'] in backgrounds(old) and len(value['images']) == 1
                and value['policy'] is None, 'One correction of an existing context required')
        reopen_choice(job)
    used = job['budgets']['used']
    used['image_corrections'] += integer(value['rounds'], int(correction is not None), 2 if correction else 0,
                                        'correction rounds')
    require(used['image_corrections'] <= job['budgets']['limits']['image_corrections'], 'Image budget exhausted')
    for image in value['images']:
        exact_keys(image, {'id', 'label', 'file', 'review', 'observations', 'rights', 'ground', 'profile'})
        key = image['id']
        current.identifier(key)
        require(key not in findings.subjects(job) and key not in EMPTY, 'Fresh context ID required')
        name = key + '.png'
        path = f"content/authoring/{job['puzzle_id']}/data/context/{name}"
        raw = io.read(source, name, 32 * current.LIMIT)
        require(image['file'] == current.content.ref(name, raw), 'Different commissioned original')
        info = current.image_info(raw, name, job)
        require(info['mime'] == 'image/png' and info['width'] == 3 * info['height'],
                'Correct the original format before preparing this offer')
        label = image['label']
        if correction:
            label = 'Korrektur von ' + correction['basis'] + ' · ' + label
        asset = dict(id=key, label=label, role='background', file=_stage(path, raw, stage, files),
                     rights=image['rights'], review=image['review'], profile=image['profile'], prepared=None)
        job['assets'].append(asset)
        steps.observations(job, key, image['observations'])
        job['offer']['context']['grounds'][key] = dict(original=image['ground'], output=None)
        if correction:
            original = backgrounds(old)[correction['basis']]['file']['sha256']
            job['offer']['context']['corrections'].append(dict(correction, rounds=value['rounds'],
                                                              original=original, replacement=image['file']['sha256']))
            findings.carry(old, job, correction['basis'], key, continuing=correction['continuing'])


def decide(job, value, root):
    exact_keys(value, {'background', 'decisions', 'finding_decisions'} | ({'observations', 'category_id'} & value.keys()))
    if 'category_id' in value:
        from .production_workspace.sources import git
        from .puzzle_production import categories
        require(job['format'] == findings.LOCAL_V5 and job['selected']['background'] and
                not value['finding_decisions'] and not value.get('observations'), 'Expected final category decision')
        category = value['category_id']
        catalog = io.read(root, categories.PATH, categories.MAX_BYTES)
        require(catalog == git(root, 'show', job['source_commit'] + ':' + categories.PATH), 'Changed category catalog')
        categories.lookup(io.json_bytes(catalog, categories.MAX_BYTES), category)
        steps.complete_category(job, category)
        job['offer']['context']['late_category'] = category
    choice = value['background']
    if choice is not None:
        require(job['selected']['background'] is None, 'Already chosen')
        if 'context' not in job['offer']:
            require(choice in EMPTY, 'Missing context offers')
            evidence = next((d for d in value['decisions'] if d['scope'] == 'background'), None)
            require(evidence, 'Explicit early waiver required')
            authority = {k: evidence[k] for k in ('actor', 'statement', 'timestamp_utc')}
            job['offer']['context'] = dict(initial=job['budgets']['used']['image_corrections'],
                                           policy=dict(count=0, authority=authority), grounds={}, corrections=[], retained=False)
        else:
            require(all((a['prepared'] or {}).get('inspection') for a in backgrounds(job).values()),
                    'Review all offered originals and outputs first')
        job['selected']['background'] = choice
    selected = job['selected']['background']
    if value.get('observations'):
        require(selected, 'Combination needs a selection')
        steps.observations(job, findings.COMBINATION, value['observations'])
        job['decisions'] = [d for d in job['decisions'] if d['scope'] not in FINAL]
    actions = value['finding_decisions']
    require(isinstance(actions, list) and len({(a['target'], a['id']) for a in actions}) == len(actions),
            'Duplicate finding decision')
    for action in actions:
        target = action['target']
        require(target in backgrounds(job) and selected in (None, target) or
                target == findings.COMBINATION and selected, 'Unexpected finding subject')
        row = next((f for f in job['findings'] if (f['target'], f['id']) == (target, action['id'])), None)
        require(row, 'Unknown finding')
        findings.declare(row, **{k: v for k, v in action.items() if k not in ('id', 'target')})
        job['decisions'] = [d for d in job['decisions'] if d['scope'] not in FINAL]
        if selected and not findings.effective(row) and target == selected:
            require(choice is None and not value['decisions'] and len(actions) == 1, 'Revoke the chosen finding separately')
            reopen_choice(job)
            return job
    if not selected:
        require(not value['decisions'], 'Selection required')
        return job
    require(selected in EMPTY or selected in backgrounds(job), 'Unknown context')
    job['assets'] = [a for a in job['assets'] if a['role'] != 'background' or a['id'] == selected]
    keep = set(findings.subjects(job)) | {findings.COMBINATION}
    job['findings'] = [r for r in job['findings'] if r['target'] in keep]
    job['instructions'] = {k: v for k, v in job['instructions'].items() if k in keep}
    ctx = job['offer']['context']
    ctx['retained'] = True
    ctx['grounds'] = {k: v for k, v in ctx['grounds'].items() if k == selected}
    job['state'] = 'content_ready'
    prior = {d['scope'] for d in job['decisions']}
    decisions = value['decisions']
    for d in decisions:
        require(d['scope'] in ('background', *FINAL) and d['scope'] not in prior, 'Duplicate or foreign authority')
        declaration({k: d[k] for k in ('actor', 'statement', 'timestamp_utc')})
        prior.add(d['scope'])
    if prior.intersection(FINAL):
        require(all(findings.effective(f) for f in job['findings'] if f['target'] == findings.COMBINATION),
                'Resolve outstanding combination findings first')
    options = dict(background=None, decisions=sorted(decisions, key=lambda d: d['scope'] != 'background'))
    return steps.final_decisions({'input': options}, job, partial=True)


def update(checked, value, root, stage, files, source):
    from .production_offer import _stage
    old = checked.job
    job = deepcopy(old)
    del job['qualification']
    require(isinstance(value, dict) and len(value) == 1, 'Expected one context action')
    op, data = next(iter(value.items()))
    if op == 'complete':
        from .puzzle_production import offer_delivery
        job = offer_delivery.complete(root, source, checked, data)
    elif op == 'images':
        require(source is not None, 'Supply bound original files')
        intake(old, job, data, stage, files, io.external(source))
    elif op in ('prepare', 'assessment'):
        require(not job['selected']['background'] and backgrounds(job), 'Expected open context')
        if op == 'assessment':
            exact_keys(data, {'candidate', 'profile', 'original_sha256', 'sha256', 'review', 'observations', 'ground'})
            key = data['candidate']
            require(key in backgrounds(job) and not (backgrounds(job)[key]['prepared'] or {}).get('inspection'),
                    'Expected unassessed output')
            job['offer']['context']['grounds'][key]['output'] = data['ground']
        else:
            require(isinstance(data, list) and len(data) == len(backgrounds(job)), 'Prepare entire offer')
        job, rendered, _ = steps.background_delta(value, job, root, stage)
        for ref in rendered:
            _stage(ref['path'], io.read(stage, ref['source'], ref['bytes']), stage, files)
    elif op == 'decide':
        job = decide(job, data, root)
    elif op in ('edit', 'suggest'):
        require('info' in job, 'No editorial component')
        if op == 'edit':
            job = current.notes.edit(job, data)
        else:
            job['info'] = current.notes.suggest(job, data)
            if job['info'] != old['info']:
                job['decisions'] = [d for d in job['decisions'] if d['scope'] not in FINAL]
                if job['selected']['background']:
                    job['state'] = 'content_ready'
    else:
        raise ValueError('Unknown context operation')
    return job, {}
