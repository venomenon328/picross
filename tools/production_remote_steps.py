"""Produce current raster offers or commit the adapter's exact product delivery."""
from copy import deepcopy
from pathlib import Path

from . import ci_production_plan as plans, production_git_workspace as ws, publish_git
from .puzzle_production import authoring_builder, categories, catalog_io as io, catalog_integration, current_authoring as current
from .puzzle_production import current_tools
from .puzzle_production.authoring_package import require
from .puzzle_production.contract import digest, exact_keys


def observations(draft, target, values):
    require(isinstance(values, list) and len(values) <= 128, 'Invalid visual observations')
    for value in values:
        exact_keys(value, current.findings.OBSERVATION)
        require(draft['format'] in current.findings.FORMATS, 'Structured observations require v3')
        row = {**deepcopy(value), 'target': target, 'content': current.findings.identity(draft, target), 'decision': None}
        existing = next((r for r in draft['findings'] if (r['target'], r['id']) == (target, row['id'])), None)
        if existing is None:
            draft['findings'].append(row)
        else:
            require({**existing, 'decision': None} == row, 'Existing finding changed during inspection')


def editorial(job, options, root, scratch):
    draft = deepcopy(job)
    require(draft['operation'] == 'production' and draft['selected']['raster'] is None, 'Raster choice already closed')
    if 'choice' in options:
        change = options['choice']
        candidate = change['candidate']
        motif = next((a for a in draft['assets'] if a['role'] == 'motif' and a['id'] == candidate), None)
        require(draft['state'] == 'motif_review' and draft['selected']['motif'] is None and motif and
                motif['file']['sha256'] == change['motif_sha256'], 'Different current motif offer')
        draft['selected']['motif'] = candidate
        draft['parameters']['approved'] = deepcopy(change['approved'])
        decision = {'scope': 'motif', **deepcopy(change['declaration'])}
        draft['decisions'].append(decision)
        decision['binding'] = current.binding(draft, 'motif')
        draft['state'] = 'motif_approved'
    else:
        change = options['assessment']
        candidate = change['candidate']
        raster = next((r for r in draft['rasters'] if r['id'] == candidate), None)
        require(draft['state'] in ('raster_review', 'raster_ready') and raster and
                raster['definition']['sha256'] == change['definition_sha256'] and
                raster['preview']['sha256'] == change['preview_sha256'], 'Different published raster')
        raster['review'].update(deepcopy(change['review']))
        if 'label' in change:
            raster['label'] = change['label']
        observations(draft, candidate, change['observations'])
        draft['state'] = 'raster_ready' if change['ready'] else 'raster_review'
    current.build({'format': current.REQUEST, 'record': draft, 'expected': io.checksum(current.encoded(job)),
                   'files': []}, scratch, root)
    return {'candidate': candidate, 'state': draft['state']}


def sweep(req, job, root, scratch):
    """#1054: screen, rank and certify several imports of one v2 corridor in one publication."""
    from .puzzle_production import images, raster_sweep
    from .production_remote_derivation import duplicate
    require(job['operation'] == 'production' and job['state'] in ('motif_approved', 'raster_review', 'raster_ready')
            and job['selected']['raster'] is None, 'Expected approved motif and an open raster choice')
    options = req['input']['sweep']
    motif = next((a for a in job['assets'] if a['id'] == job['selected']['motif'] and a['role'] == 'motif'), None)
    require(motif and motif['file']['sha256'] == options['motif_sha256'], 'Selected motif bytes changed')
    corridors = [p for p in job['parameters']['approved'] if p.get('format') == current.raster_parameters.FORMAT_V2]
    require(len(corridors) == 1, 'The sweep needs exactly one approved v2 corridor')
    used = max(job['budgets']['used']['raster_candidates'], len(job['rasters']))
    remaining = min(job['budgets']['limits']['raster_candidates'] - used, 20 - len(job['rasters']))  # record maximum
    flow = current.raster_inputs.active(job)
    if flow:
        # PW-RASTER-B: both sources share the eight-entry first round.
        counts = current.raster_inputs.sources(job)
        remaining = min(remaining, current.raster_inputs.FIRST_ROUND - counts['sweep'] - counts['direct'])
    require(remaining > 0, 'Candidate budget exhausted')
    normal, _, _ = images.normalize_bytes(io.read(root, motif['file']['file'], 32 * current.LIMIT),
                                          max_bytes=images.MAX_BYTES, max_axis=images.MAX_AXIS,
                                          max_pixels=images.MAX_PIXELS)
    output = scratch / 'sweep'
    summary = raster_sweep.run(normal, corridors[0], options['template'], output, puzzle_id=req['job'],
                               name=job['title'], count=min(options['count'], remaining), prefix=options['prefix'],
                               profile=options['profile'], existing_candidate=lambda d: duplicate(job, d, root),
                               taken=current.findings.subjects(job))
    if not summary['candidates']:
        return {'status': 'no-op', 'sweep': summary,
                'next': 'No admissible raster in the corridor. Change abstraction, size or palette.'}
    draft = deepcopy(job)
    files = []
    for candidate in summary['candidates']:
        row = {'id': candidate['id'], 'label': candidate['label'], 'review': {}, 'exceptions': []}
        for field, ref in candidate['files'].items():
            row[field] = None
            if ref is not None:
                name = f'content/authoring/{req["job"]}/data/{candidate["id"]}/{ref["file"]}'
                row[field] = {**ref, 'file': name}
                files.append({'path': name, 'source': f'{candidate["id"]}/{ref["file"]}',
                              'bytes': ref['bytes'], 'sha256': ref['sha256']})
        if flow:
            definition = io.json_bytes((output / candidate['id'] / candidate['files']['definition']['file']).read_bytes(),
                                       2 * current.LIMIT)
            row['origin'] = current.raster_inputs.origin(job, row, 'sweep', 0, current.raster_inputs.flow_palette(definition), [])
        draft['rasters'].append(row)
    draft['budgets']['used']['raster_candidates'] = used + len(summary['candidates'])
    draft['state'] = 'raster_review'
    current.build({'format': current.REQUEST, 'record': draft, 'expected': io.checksum(current.encoded(job)),
                   'files': files}, output, root)
    return {'sweep': {k: v for k, v in summary.items() if k != 'candidates'},
            'rasters': [{k: c[k] for k in ('id', 'label', 'width', 'height', 'method', 'threshold', 'clean', 'specks',
                                           'colors', 'score', 'status', 'certified')} for c in summary['candidates']],
            'next': 'Inspect the published rasters, proofs and previews before making visual judgments.'}


def direct(req, job, root, scratch):
    """PW-RASTER-B: certify one or two AI cell designs drawn directly from the selected reveal."""
    from .puzzle_production import raster_inputs as inputs
    options = req['input']['direct']
    require(inputs.active(job), 'Direct drafts require an activated raster job')
    reveal = current.findings.subjects(job).get(job['selected']['reveal'])
    require(reveal and reveal['file']['sha256'] == options['reveal_sha256'], 'Selected reveal bytes changed')
    checked = current.Checked(job, lambda name, limit: io.read(root, name, limit))
    ctx = inputs.design_context(job, options['option'], options['palette'])
    drafts = [{'id': d['id'], 'reveal': ctx['reveal'], 'context': ctx['context'], 'palette': ctx['palette'],
               'cells': d['cells'], 'protected': d['protected']} for d in options['drafts']]
    budgets = job['budgets']
    used = dict(budgets['used'], raster_candidates=max(budgets['used']['raster_candidates'], len(job['rasters'])))
    for _ in drafts:  # Admission check before any computation; charged below per started attempt.
        used = inputs.charge(used, 'direct', limits=budgets['limits'])
    results = inputs.direct(checked, options['option'], options['palette'], drafts, profile=options['profile'])
    draft = deepcopy(job)
    charged = dict(job['budgets']['used'], raster_candidates=max(job['budgets']['used']['raster_candidates'], len(job['rasters'])))
    files, report = [], []
    for given, result in zip(options['drafts'], results):
        if result['started']:
            charged = inputs.charge(charged, 'direct', limits=budgets['limits'])
        if 'error' in result:
            report.append({'id': given['id'], 'started': result['started'], 'error': result['error']})
            continue
        key = result['id']
        row = {'id': key, 'label': given['label'], 'review': {}, 'exceptions': [], 'origin': result['origin']}
        for field, raw in result['files'].items():
            name = {'preview': 'preview.png'}.get(field, field + '.json')
            path = f'content/authoring/{req["job"]}/data/{key}/{name}'
            source = scratch / key / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(raw)
            row[field] = current.content.ref(path, raw)
            files.append({'path': path, 'source': f'{key}/{name}', 'bytes': len(raw), 'sha256': io.checksum(raw)})
        require(current.raster_inputs.origin(job, row, 'direct', options['option'], options['palette'],
                                             given['protected']) == row['origin'], 'Direct draft changed after certification')
        draft['rasters'].append(row)
        report.append({'id': key, 'started': True, 'certified': True})
    if not any(r['started'] for r in results):
        return {'status': 'no-op', 'direct': report, 'next': 'No valid direct draft. Fix the reported inputs.'}
    draft['budgets']['used'] = charged
    if len(draft['rasters']) > len(job['rasters']):
        draft['state'] = 'raster_review'
    current.build({'format': current.REQUEST, 'record': draft, 'expected': io.checksum(current.encoded(job)),
                   'files': files}, scratch, root)
    return {'direct': report, 'sources': inputs.sources(draft),
            'next': 'Screen every new revision against the original reveal before any offer.'}


def screening(req, job, root, scratch):
    """PW-RASTER-B: short AI outcomes per revision. No budget, no selection, no essay."""
    from .puzzle_production import raster_inputs as inputs
    options = req['input']['screening']
    draft = deepcopy(job)
    screened = inputs.screen(draft, options['verdicts'], actor=options['actor'], timestamp_utc=options['timestamp_utc'])
    current.build({'format': current.REQUEST, 'record': draft, 'expected': io.checksum(current.encoded(job)),
                   'files': []}, scratch, root)
    states = {r['id']: inputs.screening_state(draft, r) for r in draft['rasters'] if 'origin' in r}
    return {'screened': screened, 'screening': states,
            'next': 'Present only eligible certified offers; the owner chooses in the PW.'}


def step3(req, job, root, scratch):
    if 'sweep' in req['input']:
        return sweep(req, job, root, scratch)
    if 'direct' in req['input']:
        return direct(req, job, root, scratch)
    if 'screening' in req['input']:
        return screening(req, job, root, scratch)
    if not {'choice', 'assessment', 'design'}.intersection(req['input']):
        from .production_remote_raster import execute
        return execute(req['input'], job, root, scratch)
    if 'design' not in req['input']:
        return editorial(job, req['input'], root, scratch)
    from .puzzle_production import images
    require(job['operation'] == 'production' and job['state'] in ('motif_approved', 'raster_review', 'raster_ready')
            and job['selected']['raster'] is None, 'Expected approved motif and an open raster choice')
    options = req['input']
    require(not current.raster_inputs.active(job), 'Activated raster jobs use the sweep and direct drafts')
    design = images.validate_design(options['design'])
    variant, = design['variants']
    motif = next((a for a in job['assets'] if a['id'] == job['selected']['motif'] and a['role'] == 'motif'), None)
    require(motif and motif['file']['sha256'] == options['motif_sha256'], 'Selected motif bytes changed')
    require(variant['id'] not in {r['id'] for r in job['rasters']}, 'Candidate ID already occupied')
    used = job['budgets']['used']['raster_candidates']
    require(max(used, len(job['rasters'])) < job['budgets']['limits']['raster_candidates'], 'Candidate budget exhausted')
    # A v2 corridor derives crop and trim from the motif bytes (#1054).
    normal, _, _ = images.normalize_bytes(io.read(root, motif['file']['file'], 32 * current.LIMIT),
                                          max_bytes=images.MAX_BYTES, max_axis=images.MAX_AXIS,
                                          max_pixels=images.MAX_PIXELS)
    design = current_tools.covered_design(normal, design, job['parameters']['approved'])
    design_file = scratch / 'design.json'
    design_file.write_bytes(current.encoded(design))
    output = scratch / 'candidates'
    from .production_remote_derivation import duplicate
    result = current_tools.image(io.safe(root, motif['file']['file']), design_file, output,
                                 puzzle_id=req['job'], name=job['title'], profile=options['profile'],
                                 existing_candidate=lambda definition: duplicate(job, definition, root))
    candidate, = result['candidates']
    if 'duplicate' in candidate:
        draft = deepcopy(job)
        draft['budgets']['used']['raster_candidates'] = max(used, len(job['rasters'])) + 1
        current.build({'format': current.REQUEST, 'record': draft, 'expected': io.checksum(current.encoded(job)),
                       'files': []}, scratch, root)
        return {'raster': candidate['duplicate'], 'outcome': 'duplicate'}
    row = {'id': candidate['id'], 'label': options['label'], 'review': {}, 'exceptions': []}
    files = []
    for field, ref in candidate['files'].items():
        row[field] = None
        if ref is not None:
            name = f'content/authoring/{req["job"]}/data/{candidate["id"]}/{ref["file"]}'
            row[field] = {**ref, 'file': name}
            files.append({'path': name, 'source': ref['file'], 'bytes': ref['bytes'], 'sha256': ref['sha256']})
    draft = deepcopy(job)
    draft['rasters'].append(row)
    draft['budgets']['used']['raster_candidates'] = max(used, len(job['rasters'])) + 1
    draft['state'] = 'raster_review'
    current.build({'format': current.REQUEST, 'record': draft, 'expected': io.checksum(current.encoded(job)),
                   'files': files}, output / candidate['id'], root)
    return {'raster': candidate['id'], 'certified': candidate['certified'], 'files': {k: row[k] for k in candidate['files']},
            'crop': result['crop'], 'trim': result['trim'],
            'next': 'Inspect the published raster, proof and preview before making a visual judgment.'}


def background_delta(options, job, root, scratch):
    """Store the exact derivatives first. Assessments refer to their saved bytes."""
    require(job['format'] in current.findings.FORMATS and job['operation'] == 'production'
            and job['state'] in ('background_review', 'content_ready'), 'Expected a current background offer')
    draft = deepcopy(job)
    selected = draft['selected']['background']
    offers = {a['id']: a for a in draft['assets'] if a['role'] == 'background'
              and selected in (None, a['id'])}
    files = []
    if 'prepare' in options:
        require(set(options['prepare']) == set(offers), 'Different background candidate inventory')
        for key in options['prepare']:
            asset = offers[key]
            if asset['prepared'] is not None:
                continue
            original = asset['file']
            source = io.safe(root, original['file'])
            require(current.content.ref(original['file'], io.read(root, original['file'], 32 * current.LIMIT))
                    == original, 'Background original changed')
            rendered = current.prepare_background(source, scratch / (key + '.png'), profile_id=asset['profile'])
            path = f'content/authoring/{draft["puzzle_id"]}/data/prepared/{key}/{rendered["sha256"]}.png'
            asset['prepared'] = {'original_sha256': original['sha256'], 'profile': asset['profile'], 'inspection': None,
                                 'file': {**rendered, 'file': path}}
            files.append({'path': path, 'source': rendered['file'], 'bytes': rendered['bytes'], 'sha256': rendered['sha256']})
    else:
        viewed = options['assessment']
        asset = offers.get(viewed['candidate'])
        require(asset and asset['prepared'] and viewed['profile'] == asset['profile']
                and viewed['original_sha256'] == asset['file']['sha256']
                and viewed['sha256'] == asset['prepared']['file']['sha256'], 'Different prepared background')
        require(set(viewed['review']) == current.CRITERIA['background']
                and all(r['timestamp_utc'] and r['result'] != 'nicht geprüft' for r in viewed['review'].values()),
                'Incomplete background assessment')
        original_review = (asset['prepared'].get('inspection') or {}).get('original_review', asset['review'])
        asset['prepared']['inspection'] = {'sha256': viewed['sha256'], 'review': deepcopy(viewed['review']),
                                           'original_review': deepcopy(original_review)}
        observations(draft, asset['id'], viewed['observations'])
        # Summary keeps the worse result for each criterion across the two images.
        order = ('erfüllt', 'Warnung', 'nicht erfüllt', 'nicht geprüft')
        for criterion, finding in viewed['review'].items():
            original = original_review.get(criterion)
            require(original and original['timestamp_utc'] and original['result'] != 'nicht geprüft',
                    'Original background assessment missing')
            if order.index(finding['result']) > order.index(original['result']):
                asset['review'][criterion] = deepcopy(finding)
    return draft, files, offers


def step4(req, job, root, scratch):
    draft, files, offers = background_delta(req['input'], job, root, scratch)
    if 'delivery' in req and not files and 'prepare' in req['input']:
        return {'status': 'no-op', 'backgrounds': list(offers)}
    current.build({'format': current.REQUEST, 'record': draft, 'expected': io.checksum(current.encoded(job)),
                   'files': files}, scratch, root)
    return {'backgrounds': list(offers)}


def complete_category(draft, category):
    """An explicit missing-category decision leaves the creative selections unchanged."""
    require(draft['category_id'] is None, 'Category already bound')
    require(isinstance(category, str) and categories.ID.fullmatch(category), 'Invalid explicit final category')
    draft['category_id'] = category
    if 'info' in draft:
        draft['info']['subject'] = current.notes.subject(draft)
        draft['info']['generation'] += 1
    draft['decisions'] = [d for d in draft['decisions'] if d['scope'] not in ('final', 'integration')]


def final_decisions(req, job, *, partial=False):
    require(job['operation'] == 'production' and job['state'] in
            ('background_review', 'content_ready', 'editorially_approved'), 'Expected a selected raster for finalization')
    draft = deepcopy(job)
    if 'category_id' in req['input']:
        complete_category(draft, req['input']['category_id'])
    selection = req['input']['background']
    if selection is not None:
        require(draft['selected']['background'] in (None, selection), 'Changed prior background choice')
        draft['selected']['background'] = selection
    chosen = draft['selected']['background']
    if chosen not in (None, 'none', 'standard') and draft['format'] in current.findings.FORMATS:
        prepared = current.findings.subjects(draft)[chosen]['prepared']
        require(prepared and (prepared.get('inspection') or 'inspection' not in prepared and job['selected']['background'] == chosen),
                'Complete the prepared background assessment in step 4')
    for declaration in req['input'].get('finding_decisions', []):
        target, key = declaration['target'], declaration['id']
        require(target in (*draft['selected'].values(), current.findings.COMBINATION), 'Unselected finding')
        row = next((r for r in draft.get('findings', []) if (r['target'], r['id']) == (target, key)), None)
        require(row is not None and row['decision'] is None, 'Expected an existing undecided finding')
        current.findings.declare(row, **{k: v for k, v in declaration.items() if k not in ('target', 'id')})
    for choice in req['input']['decisions']:
        binding = current.binding(draft, choice['scope'])
        require(choice.get('binding', binding) == binding, 'Stale decision: ' + choice['scope'])
        choice = {**choice, 'binding': binding}
        existing = next((d for d in draft['decisions'] if d['scope'] == choice['scope']), None)
        require(existing in (None, choice), 'Changed prior decision')
        if existing is None:
            draft['decisions'].append(choice)
    if partial and not {'final', 'integration'} <= {d['scope'] for d in draft['decisions']}:
        return draft
    require(draft['selected']['background'] and {'background', 'final', 'integration'} <=
            {d['scope'] for d in draft['decisions']}, 'Actual final and integration decisions required')
    draft['state'] = 'editorially_approved'
    return draft


def finalize(req, job, root, scratch):
    draft = final_decisions(req, job)
    authoring_builder.finalize_background({'format': current.REQUEST, 'record': draft,
        'expected': io.checksum(current.encoded(job)), 'files': []}, scratch, root)
    return draft


def package(req):
    from .production_remote_reader import RECOVERY
    if req['format'] in ('pw-remote-v2', RECOVERY):
        return plans.package(req['job'])
    return {'format': 'development-ci-plan/v1', 'issue': f'https://github.com/{req["repository"]}/issues/{req["issue"]}',
            'package': 'Integration-' + req['job'], 'modules': [], 'purpose': 'Gewählte finale Rätseldaten registrieren.',
            'omitted': 'Reine Inhaltsintegration. Adapter und registrierte Lieferung im Produktionslauf geprüft.',
            'test_changes': [], 'core_change': None, 'evidence': {'mode': 'none', 'purpose': None, 'expires': None}}


def new_plan(root, basis, req):
    raw = current.encoded(package(req))
    path = plans.prepare_plan(lambda *args: publish_git.git(root, *args), basis, req['repository'], req['job'], raw)
    return path, raw


def verify_delivery(product, job, parent, commit, expected, *, repository):
    """Compare every committed change with the selected registration transaction."""
    changes = plans.changed_metadata(parent, commit, root=product)
    require(set(changes) == set(expected), 'Committed product paths differ from registration')
    # One local batch for the committed delivery and the plan's base reads; any
    # other object is read individually as before.
    batch = publish_git.blob_batch(product, [*(commit + ':' + name for name in expected),
                                             commit + ':' + categories.PATH, parent + ':' + plans.RUNTIME])
    def read(name, *, old=False, raw=False):
        spec = (parent if old else commit) + ':' + name
        data = batch[spec] if spec in batch else publish_git.git(product, 'show', spec)
        return data if raw else io.json_bytes(data, current.LIMIT * 8)
    for name, checksum in expected.items():
        require(io.checksum(read(name, raw=True)) == checksum, 'Committed delivery bytes differ: ' + name)
    plans.validate(read(plans.product_path(repository, job)), changes, plans.product_branch(job), read,
                   repository=repository)


def reproject(req, data, paths, previous, basis):
    """Project the already qualified product bytes into a fresh verified first-integration tree."""
    from .production_workspace.sources import GitSource
    from . import production_recovery as recovery, work_publish as pw
    from .puzzle_production import current_delivery
    job = req['job']
    target, db = Path(paths['integration']), Path(paths['store'])
    name = current.path(job)
    raw = io.read(data, name, current.LIMIT)
    draft = current.saved(io.json_bytes(raw, current.LIMIT))
    require(draft['state'] == 'registered' and draft['integration']['commit'] == previous,
            'Different qualified completion before reprojection')
    source = GitSource(db)
    parent = ws.git(db, 'show', '-s', '--format=%P', previous)
    recovery.product_diff(db, job, parent, previous, request=req)
    publish_git.git(db, 'fetch', '--no-tags', '--', publish_git.REMOTE, basis)
    ws.git(db, 'merge-base', '--is-ancestor', parent, basis)
    clean = ws.recovery_target(db.parent, db, job, basis)
    result = draft['integration']['result']
    files = catalog_integration.confirmed_registration(clean, source, previous, draft, result)
    path, files_raw = new_plan(db, basis, req)
    files[path] = files_raw
    message = 'Integrate ' + job + '\n\nPW-Remote: ' + digest(req)
    candidate = pw.metadata_commit(db, basis, files, message)
    recovery.product_diff(db, job, basis, candidate, request=req)
    require(current_delivery.from_source(source, candidate, job) == result, 'Reprojected delivery differs')
    require(ws.git(target, 'rev-parse', 'HEAD') == previous and not ws.changes(target)
            and io.read(data, name, current.LIMIT) == raw, 'Private draft or product changed')
    ws.git(target, 'reset', '--keep', candidate)
    ws.check_product(data, job, candidate)
    draft['integration']['commit'] = candidate
    current._atomic(data, name, current.encoded(draft))
    return candidate


def step5(req, request_id, job, root, product, scratch, *, basis=None):
    basis = basis or req['main']
    plan_path, raw = new_plan(product, basis, req)
    require(io.read(product, plan_path, current.LIMIT, missing=True) is None, 'Uncommitted package plan exists')
    offer = job.get('raster_flow') == current.OFFER_FLOW
    if offer:
        require(req['input'] == dict(raster_flow=current.OFFER_FLOW, action='integrate')
                and job['state'] == 'editorially_approved', 'Missing approved offer or integration order')
    else:
        finalize(req, job, root, scratch)
    name = current.path(req['job'])
    exported = scratch / 'export'
    operation = catalog_integration.Registration(current.prepare_input(root, name, exported, bind_worktree=offer))
    plan = operation.run(product)
    require(plan['status'] == 'planned' and not ws.changes(product), 'Expected new registration and a clean read-only plan')
    registered = operation.run(product, apply=True)
    require(registered['status'] == 'registered' and registered['changes'] == plan['changes'],
            'Fresh registration differs from selected plan')
    paths = {r['path'] for r in plan['changes']}
    require(all(n.startswith(('game/', 'content/')) and not n.startswith('content/authoring/') for n in paths),
            'Unexpected product path')
    target = io.safe(product, plan_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    authoring_builder.write_new(target, raw)
    paths.add(plan_path)
    ws.git(product, 'add', '--sparse', '--', *sorted(paths))
    staged = publish_git.git(product, 'diff', '--cached', '--no-renames', '--name-only', '-z').split(b'\0')[:-1]
    require({n.decode() for n in staged} == paths, 'Staged product differs from the planned delivery')
    ws.git(product, 'commit', '--no-gpg-sign', '-qm', 'Integrate ' + req['job'] + '\n\nPW-Remote: ' + request_id)
    commit = ws.git(product, 'rev-parse', 'HEAD')
    require(ws.git(product, 'show', '-s', '--format=%P', commit) == basis and not ws.changes(product),
            'Committed product differs from the bound worktree')
    if req['format'] == 'pw-remote-v2':
        expected = {**operation.delivery_hashes, plan_path: io.checksum(raw)}
        verify_delivery(product, req['job'], basis, commit, expected, repository=req['repository'])
    current.complete(root, name, commit, current_input=exported)
    return commit
