"""Run one closed PW request using trusted main tools. The request is data, never a command."""
import argparse
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from time import monotonic

from . import work_refs, production_remote_delivery as delivery
from . import production_git_workspace as ws, production_remote_pr as prs, publish_git as git, work_publish as pw
from .production_workspace.sources import check_commit
from .puzzle_production import categories, catalog_io as io, current_authoring as current, github_rest, writer_wait
from .puzzle_production.authoring_package import require, sha
from .puzzle_production.contract import digest, exact_keys, integer

WORKFLOW = 'pw-remote.yml'
LIMIT = 60000
TOOLS = Path(__file__).resolve().parents[1]


def validate_approved(change, path):
    approved = change['approved']
    require(isinstance(approved, list) and 1 <= len(approved) <= 8,
            path + ': expected 1..8 approved parameter alternatives')
    for index, value in enumerate(approved):
        try:
            current.findings.validate_parameters({'proposed': [], 'approved': [value]})
        except (ValueError, KeyError, TypeError) as exc:
            detail = str(exc) if isinstance(exc, ValueError) else 'Invalid parameter field type'
            raise ValueError(f'{path}[{index}]: {detail}') from None


def validate_editorial(data):
    if 'choice' in data:
        change = exact_keys(data['choice'], {'candidate', 'motif_sha256', 'approved', 'declaration'})
        sha(change['motif_sha256'])
        decision = change['declaration']
        optional = {'crop_protection'} & decision.keys() if isinstance(decision, dict) else set()
        exact_keys(decision, {'actor', 'statement', 'timestamp_utc'} | optional)
        current.human(decision)
        if optional:
            protection = decision['crop_protection']
            require(isinstance(protection, dict) and 0 < len(protection) <= 20,
                    'input.choice.declaration.crop_protection: expected 1..20 mask bindings')
            for source, mask in protection.items():
                sha(source)
                sha(mask)
        validate_approved(change, 'input.choice.approved')
    else:
        assessment = data['assessment']
        # #1054: an assessment may replace an automatic sweep label with the visible motif features.
        optional = {'label'} if isinstance(assessment, dict) and 'label' in assessment else set()
        change = exact_keys(assessment, {'candidate', 'definition_sha256', 'preview_sha256', 'review',
                                         'observations', 'ready'} | optional)
        for key in ('definition_sha256', 'preview_sha256'):
            sha(change[key])
        current.findings.check_summaries(change['review'], current.CRITERIA['raster'])
        require(type(change['ready']) is bool and isinstance(change['observations'], list), 'Invalid raster inspection')
        if optional:
            current.text(change['label'], 'raster label', 512)
    current.identifier(change['candidate'])


SWEEP_TEMPLATE = {'source_id', 'origin', 'rights', 'briefing', 'working_mode', 'background', 'alpha_below', 'palette'}


def validate_sweep(sweep):
    """Closed raster-sweep input (#1054); Pillow-free, the worker re-checks the template."""
    s = exact_keys(sweep, {'motif_sha256', 'template', 'profile', 'count', 'prefix'})
    sha(s['motif_sha256'])
    require(s['profile'] in ('line', 'paired'), 'Unknown proof profile')
    integer(s['count'], 1, 8, 'sweep count')
    require(isinstance(s['prefix'], str) and re.fullmatch(r'[a-z][a-z0-9_]{0,23}', s['prefix']),
            'Sweep prefix must be a short lowercase ID without hyphen')
    require(isinstance(s['template'], dict) and set(s['template']) == SWEEP_TEMPLATE, 'Invalid sweep template')


def validate_direct(data):
    """PW-RASTER-B: closed direct-draft input; the worker binds reveal and context itself."""
    d = exact_keys(data, {'reveal_sha256', 'option', 'palette', 'profile', 'drafts'})
    sha(d['reveal_sha256'])
    integer(d['option'], 0, 7, 'approved corridor')
    require(d['profile'] in ('line', 'paired'), 'Unknown proof profile')
    require(isinstance(d['palette'], list) and 1 <= len(d['palette']) <= 8, 'Invalid direct palette')
    for entry in d['palette']:
        exact_keys(entry, {'id', 'rgb'})
    drafts = d['drafts']
    require(isinstance(drafts, list) and 1 <= len(drafts) <= 2, 'Expected one or two direct drafts')
    for draft in drafts:
        exact_keys(draft, {'id', 'label', 'cells', 'protected'})
        current.identifier(draft['id'])
        current.text(draft['label'], 'raster label', 512)
        require(isinstance(draft['cells'], list) and isinstance(draft['protected'], list) and len(draft['protected']) <= 64,
                'Invalid direct draft')
    require(len({x['id'] for x in drafts}) == len(drafts), 'Duplicate direct draft ID')


def validate_screening(data):
    s = exact_keys(data, {'verdicts', 'actor', 'timestamp_utc'})
    current.text(s['actor'], 'screening actor', 128)
    from .puzzle_production.authoring_package import timestamp
    timestamp(s['timestamp_utc'])
    require(isinstance(s['verdicts'], list) and 1 <= len(s['verdicts']) <= 20, 'Expected 1..20 screening outcomes')
    for verdict in s['verdicts']:
        exact_keys(verdict, {'candidate', 'definition_sha256', 'preview_sha256', 'outcome'})
        current.identifier(verdict['candidate'])
        sha(verdict['definition_sha256'])
        sha(verdict['preview_sha256'])
        require(verdict['outcome'] in current.raster_inputs.OUTCOMES, 'Unknown screening outcome')


def request(value):
    common = {'format', 'repository', 'job', 'operation', 'expected', 'record_sha256', 'tools', 'main', 'input'}
    require(isinstance(value, dict), 'Expected PW remote request')
    op = value.get('operation')
    if op == 'recover-step5':
        from .production_remote_reader import recovery_input
        require(value.get('repository') == pw.REPO and len(current.encoded(value)) <= LIMIT,
                'Different repository or oversized recovery request')
        return recovery_input(value)
    require(op in ('step3', 'step4', 'step5', 'status', 'retire', 'continue', *delivery.READS), 'Unknown PW operation')
    v2 = value.get('format') == delivery.WIRE_V2
    extra = {'product', 'pr'} if op in ('inspect-product', 'status', 'retire') else {'issue'} if op == 'step5' else set()
    if v2 and op in ('step3', 'step4') and 'delivery' in value:
        extra.add('delivery')
    exact_keys(value, common | extra)
    require((value['format'] == 'pw-remote-v1' and op != 'continue'
             or v2 and op in ('inspect', 'step3', 'step4', 'step5', 'continue'))
            and value['repository'] == pw.REPO, 'Different format or repository')
    require(len(current.encoded(value)) <= LIMIT, 'Oversized remote request')
    current.path(value['job'])
    for field in ('expected', 'tools', 'main'):
        check_commit(value[field])
    require(value['tools'] == value['main'], 'Worker tools must be the bound main revision')
    sha(value['record_sha256'])
    data = value['input']
    if 'product' in extra:
        check_commit(value['product'])
        integer(value['pr'], 1, 2**53-1, 'product PR')
    if op in delivery.READS:
        delivery.selectors(value)
    elif op in ('step3', 'step4') and isinstance(data, dict) and 'raster_flow' in data:
        from .production_workspace.inbox_contract import uuid4_text
        exact_keys(data, {'raster_flow', 'request_id', 'action'})
        require(v2 and data['raster_flow'] == current.OFFER_FLOW
                and isinstance(data['action'], dict) and len(data['action']) == 1
                and ('context' in data['action']) == (op == 'step4'),
                'Expected a single generation-bound offer operation')
        uuid4_text(data['request_id'])
    elif op == 'step3' and isinstance(data, dict) and set(data) in ({'choice'}, {'assessment'}):
        validate_editorial(data)
    elif op == 'step3' and isinstance(data, dict) and set(data) == {'sweep'}:
        validate_sweep(data['sweep'])
    elif op == 'step3' and isinstance(data, dict) and set(data) == {'direct'}:
        validate_direct(data['direct'])
    elif op == 'step3' and isinstance(data, dict) and set(data) == {'screening'}:
        validate_screening(data['screening'])
        require('delivery' not in value, 'A screening publishes no new original')
    elif op == 'step3' and isinstance(data, dict) and len(data) == 1:
        from .production_remote_raster import validate
        validate(data)
        require(v2 or 'protection' not in data.get('fixed', {}), 'Combined protection requires pw-remote-v2')
    elif op == 'step3':
        exact_keys(data, {'motif_sha256', 'design', 'profile', 'label'})
        sha(data['motif_sha256'])
        require(data['profile'] in ('line', 'paired'), 'Unknown proof profile')
        current.text(data['label'], 'raster label', 512)
        from .puzzle_production.image_design import validate_design
        try:
            design = validate_design(data['design'])
        except ValueError as exc:
            raise ValueError(f'input.design: {exc}') from exc
        require(len(design['variants']) == 1, 'One explicitly selected candidate per attempt')
        if 'delivery' in value:
            current.identifier(design['variants'][0]['id'])
    elif op == 'step4':
        require(isinstance(data, dict) and set(data) in ({'prepare'}, {'assessment'}), 'Expected background preparation or assessment')
        if 'prepare' in data:
            ids = data['prepare']
            require(isinstance(ids, list) and 0 < len(ids) <= 100, 'Expected offered background IDs')
            for candidate in ids:
                current.identifier(candidate)
            require(len(set(ids)) == len(ids), 'Duplicate background candidate')
        else:
            change = exact_keys(data['assessment'], {'candidate', 'original_sha256', 'sha256', 'profile', 'review', 'observations'})
            current.identifier(change['candidate'])
            sha(change['original_sha256'])
            sha(change['sha256'])
            current.findings.check_summaries(change['review'], current.CRITERIA['background'])
            require(isinstance(change['observations'], list), 'Invalid background observations')
    elif op == 'continue':
        exact_keys(data, {'kind', 'trigger', 'worker'})
        require(data['kind'] in ('publication', 'ci') and
                (data['trigger'] is None) == (data['worker'] is None), 'Invalid continuation source')
        if data['worker'] is not None:
            for key in ('trigger', 'worker'):
                integer(data[key], 1, 2**53-1, key + ' run')
    elif op == 'step5':
        if not v2 or value['issue'] is not None:
            integer(value['issue'], 1, 2**53-1, 'product issue')
        require(isinstance(data, dict), 'Expected finalization input')
        if 'raster_flow' in data:
            require(v2 and data == {'raster_flow': current.OFFER_FLOW, 'action': 'integrate'},
                    'Use the approved four-step integration request')
            return value
        optional = ({'finding_decisions', 'category_id'} if v2 else {'finding_decisions'}) & data.keys()
        if 'category_id' in optional:
            require(isinstance(data['category_id'], str) and categories.ID.fullmatch(data['category_id']),
                    'Invalid explicit final category')
        exact_keys(data, {'background', 'decisions'} | optional)
        declarations = data.get('finding_decisions', [])
        require(isinstance(declarations, list) and len(declarations) <= 128, 'Invalid finding declarations')
        seen = set()
        for row in declarations:
            exact_keys(row, {'target', 'id', 'expected', 'action', 'treatment', 'actor', 'timestamp_utc', 'statement'})
            sha(row['expected'])
            require(isinstance(row['target'], str) and isinstance(row['id'], str) and
                    (row['target'], row['id']) not in seen and row['action'] == 'accept', 'Invalid finding acceptance')
            seen.add((row['target'], row['id']))
            current.human(row)
        if data['background'] not in (None, 'none', 'standard'):
            current.identifier(data['background'])
        require(isinstance(data['decisions'], list) and len(data['decisions']) <= 3, 'Invalid final decisions')
        scopes = set()
        for d in data['decisions']:
            exact_keys(d, {'scope', 'actor', 'timestamp_utc', 'statement'} | ({'binding'} & d.keys()))
            require(d['scope'] in ('background', 'final', 'integration') and d['scope'] not in scopes,
                    'Unexpected final decision scope')
            scopes.add(d['scope'])
            if 'binding' in d:
                sha(d['binding'])
            current.human(d)
    else:
        exact_keys(data, set())
    if 'delivery' in value:
        delivery.result_selection(value)
    return value


def workflow(name):
    row = pw.api('actions/workflows/' + name)
    require(row['path'] == '.github/workflows/' + name and row['state'] == 'active'
            and type(row['id']) is int and row['id'] > 0, 'Required workflow unavailable: ' + name)
    return row['id']


def owner(commit, *, parent=None):
    row = pw.api('git/commits/' + commit)
    require(row['sha'] == commit and len(row['parents']) == 1 and
            (parent is None or row['parents'][0]['sha'] == parent), 'Different work or product generation')
    match = re.fullmatch(r'.+\n\nPW-Remote: ([a-f0-9]{64})\n?', row['message'])
    require(match, 'Commit is not bound to this remote operation')
    return match[1]


def verified_parent(req, product, execution):
    if execution is None:
        return req['main']
    _, parents = execution.history.commit(product)
    require(len(parents) == 1, 'Expected one product integration parent')
    parent, = parents
    if req['operation'] in ('status', 'inspect-product'):
        execution.history.check_product_parent(req, parent, execution.basis)
    else:
        execution.history.introduced(req['main'], parent)
        execution.history.introduced(parent, execution.basis)
    return parent


def definition_workspace(root, request_id, job, expected):
    """Preflight may inspect an existing owned tree, never prepare one."""
    area = io.safe(root, 'pw-' + request_id[:16])
    if not area.exists():
        return None
    store_root = local_request_root(root, area, request_id, create=False)
    base = io.safe(store_root, 'picross-production')
    data = io.safe(area if store_root == root else base, 'job-' + job)
    if not data.exists():
        return None
    owner = ws.read_binding(data)
    require(owner and owner['role'] == 'job' and owner['job'] == job and owner['branch'] is None
            and owner['store'] == str(base / 'objects.git') and ws.git(data, 'rev-parse', 'HEAD') == expected,
            'Different private definition workspace')
    return data


def preflight(root, req, auth, *, publication_snapshot=None, execution=None, definitions=None):
    basis = execution.check() if execution else req['main']
    tool = execution.invocation['execution'] if execution else req['tools']
    op, job, expected = req['operation'], req['job'], req['expected']
    if op == 'recover-step5':
        from .production_recovery import inspect
        result = inspect(root, req, auth)
        result['tool_commit'] = tool
        return result
    if op in delivery.READS:
        from .production_remote_inspect import bound
        bound(root, req, execution=execution)
        return {'request': digest(req), 'work_head': expected, 'main': basis, 'operation': op}
    # Main, work, work tag, product and job lease of this preflight from one advertisement.
    product_ref, lock_ref = 'refs/heads/' + prs.product_branch(job), 'refs/heads/' + pw.job_branch(job)
    refs = pw.observed_refs(root, job, product_ref, lock_ref)
    observed_main = refs['refs/heads/main']
    if execution:
        execution.preparation_basis(basis, observed_main)
    else:
        pw.require_basis(observed_main, basis, 'Stale main or tool binding')
    operation = 'retire' if op == 'retire' else 'resume' if op == 'status' else 'publish'
    def check_main(git_main, rest_main):
        execution.preparation_basis(basis, git_main)
        execution.preparation_basis(basis, rest_main)

    observed = pw.observe(root, operation, job, expected, pw.REPO, auth, result_delivery='delivery' in req,
                          publication_snapshot=publication_snapshot, refs=refs,
                          **({'check_main': check_main} if execution else {}))
    if execution:
        execution.preparation_basis(basis, observed['main'])
    else:
        pw.require_basis(observed['main'], basis, 'Stale main')
    original = pw.pinned_record(expected, job)
    require(sha256(original).hexdigest() == req['record_sha256'], 'Pinned record hash differs')
    record = pw.bound_record(original, job)
    require(not work_refs.FIXTURE or work_refs.fixture_job(job) and record['test_only'] is True,
            'Expected the bound test-only fixture')
    if op in ('step3', 'step4'):
        if record.get('raster_flow') == current.OFFER_FLOW or 'raster_flow' in req['input']:
            from .production_offer import bound_order
            bound_order(req, record)
    if op == 'step5' and (record.get('raster_flow') == current.OFFER_FLOW or 'raster_flow' in req['input']):
        require(current.NEW_RASTER_FLOW == record.get('raster_flow') == req['input'].get('raster_flow')
                == current.OFFER_FLOW and record['state'] == 'editorially_approved' and not record['test_only']
                and not work_refs.FIXTURE, 'Use the approved v2 predecessor with its matching worker')
    work = observed['work_head']
    request_id = digest(req)
    product, lock = refs[product_ref], refs[lock_ref]
    ci = workflow(prs.WORKFLOW) if op not in ('step3', 'step4') else None
    worker = workflow(WORKFLOW)
    if op in ('step3', 'step4', 'step5') and work != expected:
        require(work and owner(work, parent=expected) == request_id, 'Work changed outside this request')
        record = pw.bound_record(pw.pinned_record(work, job), job)
    if op == 'step3' and {'design', 'sweep'}.intersection(req['input']):
        data = req['input'].get('sweep', req['input'])
        motif = next((a for a in record['assets'] if a['id'] == record['selected']['motif']), None)
        require(motif and motif['file']['sha256'] == data['motif_sha256'], 'Selected motif bytes changed')
    if op == 'step3' and 'direct' in req['input']:
        reveal = next((a for a in record['assets'] if a['id'] == record['selected']['reveal']), None)
        require(reveal and reveal['file']['sha256'] == req['input']['direct']['reveal_sha256'], 'Selected reveal bytes changed')
    if op == 'step3' and 'raster_flow' not in req['input'] and work == expected and not {'assessment', 'choice', 'design', 'sweep', 'direct', 'screening'}.intersection(req['input']):
        from .production_remote_raster import check_published
        def read_definition(ref):
            if 'asset' in ref:
                if definitions is None:
                    return current.work_assets.read(ref, 2 * current.LIMIT)
                data = definition_workspace(root, request_id, job, expected)
                with current.work_assets.local_originals(data, current.references(record), verified=definitions,
                                                         anchor=record['work_release']['anchor']):
                    return current.work_assets.read(ref, 2 * current.LIMIT)
            from .production_remote_inspect import read_git
            return read_git(expected, ref)

        if 'palette' in req['input'] or 'source' in req['input'].get('parameters', {}):
            require(product is None, 'Product already staged: check registration before palette work')
        check_published(req['input'], record, read_definition, preflight=True)
    if op == 'step5':
        if work == expected:
            chosen_category = req['input'].get('category_id', record['category_id'])
            require(chosen_category is not None, 'Category missing before finalization')
            require(isinstance(chosen_category, str) and categories.ID.fullmatch(chosen_category), 'Invalid category')
            if 'category_id' in req['input']:
                require(record['category_id'] is None, 'Category already bound')
        if record['format'] in current.findings.FORMATS:
            qualification = record.get('qualification')
            require(qualification is not None and all(current.qualification.documented(row)
                    for row in qualification['facts'].values()),
                    'Bound candidate qualification missing. Complete the affected production phase first.')
        if req['issue'] is not None:
            issue = pw.api('issues/' + str(req['issue']))
            require(issue['number'] == req['issue'] and 'pull_request' not in issue, 'Expected production issue')
        existing = prs.lookup(job)
        if work == expected:
            require(product is None and existing is None, 'Occupied product branch or PR')
        else:
            require(record['state'] == 'registered' and product == record['integration']['commit']
                    and owner(product, parent=verified_parent(req, product, execution)) == request_id, 'Different completed product')
            if existing:
                prs.associated(req, existing, product, request_id, basis=basis)
    if op in ('status', 'retire'):
        require(record['state'] == 'registered' and record['integration']['commit'] == req['product']
                and (product == req['product'] or op == 'retire' and product is None),
                'Work record and expected product generation differ')
        owner(req['product'], parent=verified_parent(req, req['product'], execution) if op == 'status' else None)
        pr_owner = prs.pr_owner(req)
        prs.associated(req, pw.api('pulls/' + str(req['pr'])), req['product'], pr_owner, merged=op == 'retire', basis=basis)
    return {**observed, 'auth_source': os.environ.get('PW_REMOTE_AUTH_KIND') or auth,
            'request': request_id, 'record_sha256': req['record_sha256'], 'tool_commit': tool,
            'product': product, 'worker': worker, 'package_ci': ci, 'job_lease': 'occupied' if lock else 'free',
            'transport': {'invocation': 'expected-new request ref; verify upstream push and Main worker',
                          'originals': 'bound Git and release assets; hashes checked at resume',
                          'refs': 'Git expected-ref push and readback', 'product_pr': 'GitHub REST; write unverified',
                          'ci': 'PR Package CI; actual attempt required', 'retirement': 'generation-bound release and Git refs'}}


@contextmanager
def measured(timings, key):
    start = monotonic()
    prior_wait = timings['wait'] or 0
    try:
        yield
    finally:
        waited = (timings['wait'] or 0) - prior_wait
        timings[key] = round((timings[key] or 0) + max(0, monotonic() - start - waited), 3)


def retire(root, req, auth, token, *, request_area=None):
    # A fresh process needs the pinned Git objects, even after the work ref was removed.
    base, db = ws.store_for(root, pw.REPO)
    ws.ensure_objects(db, req['expected'], req['main'])
    pr = pw.api('pulls/' + str(req['pr']))
    prs.associated(req, pr, req['product'], prs.pr_owner(req), merged=True)
    ws.git(db, 'merge-base', '--is-ancestor', pr['merge_commit_sha'], req['main'])
    require(git.remote_head(db, 'refs/heads/main') == req['main'], 'Refresh confirmed main before retirement')
    with ws.job_writer(db, req['job']):
        require(git.remote_head(db, 'refs/heads/content/pw/' + req['job']) in (req['expected'], None),
                'Work changed before retirement')
        data = ws.open_tree(request_area or base, db, 'job-' + req['job'], req['expected'], req['job'], 'job')
    return pw.finish(data, req['job'], req['expected'], auth=auth, token=token)


def run(root, req, auth, token, *, diagnose=False, recover_delivery=False, check_invocation=lambda: None, checkpoint=None, execution=None):
    request(req)
    require(req['operation'] != 'continue', 'Send the continuation to the Actions reader')
    require(not recover_delivery or 'delivery' in req, 'Recovery requires the original v2 request with delivery')
    tool = execution.invocation['execution'] if execution else req['tools']
    require(ws.git(TOOLS, 'rev-parse', 'HEAD') == tool and not ws.changes(TOOLS),
            'Execute from the clean, explicitly pinned trusted tool checkout')
    def check_tools():
        check_invocation()
        require(ws.git(TOOLS, 'rev-parse', 'HEAD') == tool and not ws.changes(TOOLS),
                'Tool checkout changed during acquisition')
    return _execute(root, req, auth, token, diagnose=diagnose, recover_delivery=recover_delivery,
                    check_invocation=check_tools, checkpoint=checkpoint, shared_workspace=False, execution=execution,
                    local_request=execution is None)


def local_step5(root, req, auth, token, check_invocation=None):
    request(req)
    require(req['format'] == delivery.WIRE_V2 and req['operation'] == 'step5',
            'Only bound Step 5 requests may use the installed writer')
    def check():
        if check_invocation is not None:
            check_invocation()
        pw.require_basis(git.remote_head(root, 'refs/heads/main'), req['main'], 'Main changed during acquisition')

    check()
    from . import production_final_prepare as preparation
    with preparation.writer(root, req):
        return _execute(root, req, auth, token, diagnose=False, recover_delivery=False,
                        check_invocation=check, checkpoint=None, shared_workspace='raster_flow' not in req['input'])


def validate_private_intent(intent, req, execution):
    exact_keys(intent, {'format', 'id', 'main', 'product', 'execution', 'expected', 'draft_sha256', 'release_sha256'})
    require(execution and intent['format'] == 'pw-remote-intent/v1' and intent['expected'] == req['expected']
            and intent['id'] == digest(req) and intent['execution'] == execution.proof(intent['main']),
            'Resume the original owner of the private intent')
    sha(intent['draft_sha256'])
    sha(intent['release_sha256'])
    execution.history.introduced(intent['main'], execution.check())


def local_request_root(root, area, req_id, *, create):
    """Resolve the exact request before opening either store. Never convert an old one."""
    from .puzzle_production.authoring_builder import publish_directory, write_new

    marker = ws.request_marker(root, req_id)
    if create and not area.exists():
        with tempfile.TemporaryDirectory(dir=root, prefix='.pw-request-') as tmp:
            stage = Path(tmp) / 'request'
            stage.mkdir(mode=0o700)
            write_new(stage / 'request-id', req_id.encode())
            write_new(stage / 'shared-store.json', marker)
            (stage / 'tmp').mkdir()
            try:
                publish_directory(stage, area)
            except FileExistsError:
                pass
    require(io.read(area, 'request-id', 64, missing=True) == req_id.encode(),
            'Original private request directory required')
    legacy = io.safe(area, 'picross-production')
    saved = io.read(area, 'shared-store.json', 4096, missing=True)
    if saved is None:
        require(legacy.is_dir() and not io.safe(area, 'tmp').exists(), 'Unclear private request store')
        return area
    require(saved == marker and not legacy.exists() and io.safe(area, 'tmp').is_dir(),
            'Conflicting private request store')
    return root


def _execute(root, req, auth, token, *, diagnose, recover_delivery, check_invocation, checkpoint,
             shared_workspace, execution=None, local_request=False):
    times = dict.fromkeys(('queue', 'bootstrap', 'fetch_originals', 'computation', 'publication', 'ci', 'wait'))
    def check_source():
        check_invocation()
        if execution is None and not shared_workspace:
            pw.require_basis(git.remote_head(root, 'refs/heads/main'), req['main'], 'Main changed during acquisition')

    with ExitStack() as locks, pw.publisher_auth(auth, token), current.qualification.operation(), writer_wait.observe(check=check_source, timings=times):
        with measured(times, 'fetch_originals'):
            definitions = {} if local_request and not diagnose else None
            snapshot = {} if execution or checkpoint else None
            def inspect_sources():
                if snapshot is not None:
                    snapshot.clear()
                return preflight(root, req, auth, publication_snapshot=snapshot, execution=execution,
                                 definitions=definitions)

            report = execution.prepare(inspect_sources, 'preflight') if execution else inspect_sources()
            if execution:
                report['execution_binding'] = execution.record('preflight')
        if diagnose:
            return {**report, 'seconds': times}
        require(req['operation'] not in delivery.READS, 'Submit a bound Actions request for binary delivery')
        job, expected, op = req['job'], req['expected'], req['operation']
        req_id = report['request']
        result = {'request': req_id, 'repository': pw.REPO, 'job': job, 'operation': op, 'expected': expected,
                  'main': report['main'], 'tools': report.get('tool_commit', req['tools']),
                  'record_sha256': req['record_sha256'], 'seconds': times}
        if execution:
            result['execution_binding'] = execution.proof()
        if op == 'recover-step5':
            from .production_recovery import execute
            proof = execution.record('publication', report['main']) if execution else None
            recovered = execute(root, req, report, auth, check_source)
            if execution and recovered.get('published_record_sha256'):
                result['execution_binding'] = proof
            return {**result, **recovered}
        if op == 'status':
            pr = pw.api('pulls/' + str(req['pr']))
            marker = prs.pr_owner(req)
            prs.associated(req, pr, req['product'], marker, basis=report['main'])
            with measured(times, 'ci'):
                result.update(prs.ci_status(req, pr, report['package_ci'],
                                            recovered=marker != owner(req['product'], parent=verified_parent(req, req['product'], execution)),
                                            basis=report['main'] if execution else None))
            return result
        # The private local root may recover its own nonce. A fresh runner cannot claim a remote lease.
        recovery = execution.recovery if execution else None
        technical_id = execution.invocation['ref'].rsplit('/', 1)[1] if recovery else req_id
        area = root if shared_workspace else io.safe(root, 'pw-' + technical_id[:16])
        if recovery:
            from . import production_remote_resume as continuation
            if report['work_head'] == expected:
                require(not area.exists(), 'Private recovery workspace already exists; use its original owner')
                require(execution.invocation['worker_attempt'] == 1 or checkpoint is not None,
                        'Recovery retry requires its bound checkpoint reader')
                continuation.admit(execution, auth, snapshot, report['product'])
        replay_delivery = 'delivery' in req and report['work_head'] != expected
        replay_recovery = bool(recovery and report['work_head'] != expected)
        store_root = area
        request_area = None
        create = not (recover_delivery or replay_delivery or replay_recovery)
        request_store = None
        if not shared_workspace and (create or recover_delivery or area.exists()):
            if local_request:
                store_root = local_request_root(root, area, req_id, create=create)
                if store_root == root:
                    request_area = area
            else:
                if create:
                    try:
                        area.mkdir(mode=0o700)
                    except FileExistsError:
                        pass
                    else:
                        from .puzzle_production.authoring_builder import write_new
                        write_new(area / 'request-id', req_id.encode())
                        if execution:
                            execution.fresh_workspace = True
                require(io.read(area, 'request-id', 64, missing=recover_delivery) == req_id.encode()
                        and not io.safe(area, 'shared-store.json').exists(),
                        'Original private request directory required')
            # Repeats of one remote request share its staged input and integration tree.
            # Cover computation, intent, pair publication and final local readback together.
            _, request_store = ws.store_for(store_root, pw.REPO)
            locks.enter_context(ws.job_writer(request_store, job))
            check_source()
            require(git.remote_head(request_store, 'refs/heads/content/pw/' + job) == report['work_head'],
                    'Work changed while waiting for the local request writer')
        if op == 'retire':
            with measured(times, 'publication'):
                check_invocation()
                if execution:
                    execution.record('publication', req['main'])
                status = retire(store_root, req, auth, token, request_area=request_area)
            return {**result, 'status': status, 'next': 'Retirement verified against confirmed main.'}
        work, product = report['work_head'], report['product']
        replay_step5 = op == 'step5' and req['format'] == delivery.WIRE_V2 and work != expected
        # A confirmed offer changes its release by design. Preflight verified
        # the request and parent. Only a pending journal needs the old intent.
        replay_offer = (op in ('step3', 'step4') and req['input'].get('raster_flow') == current.OFFER_FLOW
                        and work != expected)
        replay = replay_delivery or replay_step5 or replay_recovery or replay_offer
        intent = None
        local_preparation = shared_workspace and work == expected
        if shared_workspace:
            from . import production_final_prepare as preparation
        if local_preparation:
            with writer_wait.measure('Vorbereitung'):
                data, intent = preparation.prepare(area, req, auth, token, check_source)
        elif shared_workspace and replay:
            preparation.finish_pair(area, req, req['main'], work, product)
        elif not recovery and request_store is not None:
            data = io.safe(request_area or request_store.parent, 'job-' + job)
            if local_request:
                locks.enter_context(pw.request_reads(data, expected, req['record_sha256'], definitions))
            if data.exists():
                binding = ws.read_binding(data)
                require(binding and binding['role'] == 'job' and binding['job'] == job and Path(binding['store']) == request_store,
                        'Foreign local operation directory')
                state = ws.gitdir(data)
                pending = (state / pw.JOURNAL).exists()
                if not replay or pending:
                    raw = io.read(state, 'pw-remote-intent.json', 4096, missing=not pending or not replay)
                    if raw:
                        intent = io.json_bytes(raw, 4096)
                        if 'format' in intent:
                            validate_private_intent(intent, req, execution)
                        else:
                            exact_keys(intent, {'id', 'main', 'product'})
                            require(intent['main'] == req['main'], 'Different legacy intent basis')
                        require(intent['id'] == req_id
                                and (op == 'step5' or intent['product'] is None), 'Different private operation intent')
        require(not recover_delivery or replay_delivery and intent,
                'Resume the pushed successor with its original private intent and pending publisher journal')
        if intent:
            if execution:
                execution.effect('mutation')
            product = intent['product']
            if product is not None and not local_preparation:
                ws.check_product(data, job, product)
            with measured(times, 'publication'):
                check_invocation()
                if execution:
                    execution.record('publication', intent['main'])
                publication = {**intent, 'recover_pushed': True} if replay else intent
                if 'raster_flow' in req['input']:
                    publication = {**publication, 'offer_request': req}
                if execution and product is not None and not replay:
                    publication = {**publication, 'record_pair': execution.record_pair}
                with writer_wait.measure('Publikation'):
                    work = pw.push_job(data, job, expected, auth=auth, token=token,
                                       remote_request=publication)
        elif work == expected:
            if execution:
                require(report['job_lease'] == 'free', 'Job claim is occupied; resolve it with the original private owner')
            saved = checkpoint.previous() if checkpoint else None
            with measured(times, 'bootstrap'):
                def open_workspace():
                    basis = execution.check() if execution else req['main']
                    return ws.prepare(store_root, job, result['tools'], basis, expected, request_area=request_area,
                                      integration=prs.product_branch(job) if op == 'step5' else None,
                                      **({'remote_basis': execution.preparation_basis} if execution else {}))

                paths = execution.prepare(open_workspace, 'workspace') if execution else open_workspace()
                basis = paths['main']
            data = Path(paths['job'])
            with measured(times, 'fetch_originals'):
                pw.resume(data, job, expected, auth=auth, token=token)
            original = io.json_bytes(io.read(data, current.path(job), current.LIMIT), current.LIMIT)
            check_source()
            if execution:
                from .production_recovery import check_assets
                fresh = {}
                observed = pw.observe(root, 'resume', job, expected, req['repository'], auth,
                                      publication_snapshot=fresh)
                require(fresh == snapshot and observed['work_head'] == expected
                        and git.remote_head(root, 'refs/heads/' + prs.product_branch(job)) == product
                        and git.remote_head(root, 'refs/heads/' + pw.job_branch(job)) is None,
                        'Work, product, release or job claim changed; verify the original transaction before continuing')
                check_assets(pw.bound_record(pw.pinned_record(expected, job), job), fresh, job)
                check_source()
            if execution:
                execution.effect('checkpoint' if saved else 'computation')
            if saved:
                check_source()
                product = checkpoint.restore(saved, data, paths, original)
            else:
                from . import production_remote_steps as steps
                with measured(times, 'computation'), tempfile.TemporaryDirectory(dir=paths['temporary']) as tmp:
                    if op in ('step3', 'step4') and 'raster_flow' in req['input']:
                        from .production_offer import managed
                        result.update(managed(req, original, data))
                    elif op == 'step3':
                        result.update(steps.step3(req, original, data, Path(tmp)))
                    elif op == 'step4':
                        result.update(steps.step4(req, original, data, Path(tmp)))
                    else:
                        product = steps.step5(req, req_id, original, data, Path(paths['integration']), Path(tmp), basis=basis)
            if recovery:
                draft = current.saved(io.json_bytes(io.read(data, current.path(job), current.LIMIT), current.LIMIT))
                require(draft['budgets'] == original['budgets']
                        and {row['id'] for row in draft['rasters']} <= {row['id'] for row in original['rasters']},
                        'Recovery must preserve all budgets and cannot create rasters')
            if execution:
                execution.effect('result')
            if result.get('status') in ('no-op', 'diagnosed'):
                check_invocation()
                require(preflight(root, req, auth, execution=execution, definitions=definitions)['work_head'] == expected,
                        'Read-only raster source changed')
                return {**result, 'work': expected}
            with measured(times, 'publication'):
                check_invocation()
                deadline = monotonic() + writer_wait.LIMIT
                while True:
                    if execution:
                        publish_basis = execution.check()
                        if op == 'step5' and publish_basis != basis:
                            from .production_remote_steps import reproject
                            product = reproject(req, data, paths, product, publish_basis)
                        basis = publish_basis
                    intent = {'id': req_id, 'main': basis, 'product': product if op == 'step5' else None}
                    if execution:
                        if recovery:
                            continuation.admit(execution, auth, snapshot, None)
                        execution.effect('mutation')
                        intent.update(format='pw-remote-intent/v1', execution=execution.record('publication', basis),
                                      expected=expected, draft_sha256=io.checksum(io.read(data, current.path(job), current.LIMIT)),
                                      release_sha256=digest(snapshot['release']))
                        result.update(main=basis, execution_binding=intent['execution'])
                    state = ws.gitdir(data)
                    current._atomic(state, 'pw-remote-intent.json', current.encoded(intent))
                    publication = {**intent, 'release_sha256': digest(snapshot['release'])} if checkpoint else intent
                    if op in ('step3', 'step4', 'step5') and 'raster_flow' in req['input']:
                        publication = {**publication, 'offer_request': req}
                    if recovery:
                        publication = {**publication, 'before_release': lambda: continuation.free_product(data, job)}
                    if execution and op == 'step5':
                        publication = {**publication, 'record_pair': execution.record_pair}
                    try:
                        work = pw.push_job(data, job, expected, auth=auth, token=token, remote_request=publication)
                        break
                    except pw.BasisAdvanced:
                        if execution is None:
                            raise
                        latest = execution.check()
                        require(latest != basis and monotonic() < deadline, 'Admission ended; preserve the private draft')
                        require(not pw.pending_claim(state, job) and not (state / pw.asset_journal_name(job)).exists()
                                and git.remote_head(data, 'refs/heads/content/pw/' + job) == expected
                                and io.file_hash(data, current.path(job), current.LIMIT) == intent['draft_sha256'],
                                'Publication ownership or mutation outcome unresolved')
                        prior = pw.previous_operation(data, job, expected)
                        if prior:
                            require(not prior['target'] and not prior['confirmed'] and prior['parent'] == expected
                                    and prior['draft'] == intent['draft_sha256']
                                    and prior['index'] == io.file_hash(data, current.INDEX, 8 * current.LIMIT),
                                    'Original private journal required')
                            (state / pw.JOURNAL).unlink()
                    except writer_wait.BusyTimeout:
                        if checkpoint is None:
                            raise
                        checkpoint.mark_required()
                        check_source()
                        name = checkpoint.save(data, intent, publication['release_sha256'])
                        check_source()
                        return {**result, 'status': 'timeout', 'checkpoint': name,
                                'next': 'Within retention, rerun the failed worker jobs of this same Actions run.'}
        require(git.remote_head(root, 'refs/heads/content/pw/' + job) == work and
                owner(work, parent=expected) == req_id, 'Work publication not confirmed')
        published = pw.pinned_record(work, job)
        if local_preparation:
            preparation.finish_pair(area, req, req['main'], work, product)
        pw.verify_published_assets(root, job, expected, work, published, local_request=local_request)
        result.update(work=work, published_record_sha256=sha256(published).hexdigest(), status='published',
                      next='Inspect the published raster offer.')
        if 'delivery' in req:
            prior = pw.bound_record(pw.pinned_record(expected, job), job)
            record = pw.bound_record(published, job)
            result['deliver'] = delivery.result_available(req, prior, record)
        if op == 'step3' and 'choice' in req['input']:
            result['next'] = 'Read the approved motif and parameters for the raster design.'
        if op == 'step3' and 'assessment' in req['input']:
            result['next'] = 'Read the published assessments and present the current offers or inspection drafts.'
        if op == 'step3' and {'sweep', 'direct'}.intersection(req['input']) and current.raster_inputs.active(pw.bound_record(published, job)):
            result['next'] = 'Screen every new revision against the original reveal (screening-sheet) before any offer.'
        if op == 'step3' and 'screening' in req['input']:
            result['next'] = 'Present only eligible certified offers; the owner chooses in the PW.'
        if op == 'step3' and 'select' in req['input']:
            result['next'] = 'Continue with background offers in step 4.'
        if op == 'step4':
            result['next'] = ('Inspect the bound original and prepared PNG of each candidate.'
                              if 'prepare' in req['input'] else 'Read the current background assessments.')
        if op in ('step3', 'step4') and 'raster_flow' in req['input']:
            result['next'] = ('Check the confirmed context revision and outstanding decisions.' if op == 'step4'
                              else 'Reopen this record in PW. Check current evidence before making the next choice.')
        if op == 'step5':
            completed = pw.bound_record(published, job)
            require(completed['state'] == 'registered' and completed['integration']['commit'] == product,
                    'Published Completion does not bind the product commit')
            if execution:
                execution.check()
            parent = verified_parent(req, product, execution)
            observed_product, observed_main = git.remote_heads(root, 'refs/heads/' + prs.product_branch(job),
                                                               'refs/heads/main')
            require(observed_product == product and
                    owner(product, parent=parent) == req_id, 'Product publication not confirmed on bound basis')
            if execution is None:
                pw.require_basis(observed_main, parent, 'Main changed after publication')
            if execution and replay_step5 and intent is None:
                result.update(main=execution.basis, execution_binding=execution.record('publication-readback'))
            if execution and parent != execution.basis:
                return {**result, 'status': 'recovery-required', 'head': product, 'product_parent': parent,
                        'next': 'Read back the committed pair and use recover-step5 with the original request commit.'}
            with measured(times, 'publication'):
                check_invocation()
                if req['format'] == delivery.WIRE_V2:
                    metadata = prs.draft_metadata(req, req_id)
                    pr = prs.product_pr(req, product, req_id, actor=True, basis=parent)
                    return {**result, 'status': 'pr-bound' if pr else 'pr-ready', 'head': product,
                            'pr': pr['number'] if pr else None, 'draft_pr': metadata,
                            'next': 'Read the published generation and bind the product PR through the connector.'}
                try:
                    _, db = ws.store_for(store_root, pw.REPO)
                    pr = prs.create_bound(db, req, work, product, req_id, completed['work_release'], basis=parent)
                except github_rest.Failure as exc:
                    if exc.status != 403 or os.environ.get('PW_REMOTE_AUTH_KIND') != 'workflow-token':
                        raise
                    return {**result, 'status': 'pr-access-required', 'head': product,
                            'next': 'The invoking actor must repeat this request with its authorized PR identity.'}
            with measured(times, 'ci'):
                result.update(prs.ci_status(req, pr, report['package_ci'], basis=parent if execution else None))
        return result


PREFIX = 'work-prod-control/remote/'
TITLE = 'PW remote request v1'


REF_PATTERN = r'refs/heads/' + PREFIX + r'pz-[a-z0-9][a-z0-9-]{0,59}/[0-9a-f]{64}'
TRIGGER_WORKFLOW = 'work-growth.yml'
INVOCATION_MARKER = 'PW-Invocation: '
BLOCK_MARKER = 'PW-Request-Blocked: '


class RequestBlocked(ValueError):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


def request_name(ref):
    require(isinstance(ref, str) and re.fullmatch(REF_PATTERN, ref), 'Expected the complete remote request ref')
    return ref.removeprefix('refs/heads/')


def encode_envelope(value):
    name = PREFIX + value['request']['job'] + '/' + digest(value)
    message = TITLE + '\n\n' + current.encoded(value).decode().rstrip('\n')
    require(len(message.partition('\n\n')[2].encode()) <= LIMIT, 'Oversized request envelope')
    return name, message


def prepare_request(req, mode, *, recovery=None):
    """Deterministic, stdlib-only validation and Git Data inputs. Performs no I/O."""
    request(req)
    require(mode in ('preflight', 'execute') and (req['operation'] != 'continue' or mode == 'execute'),
            'Invalid request mode')
    value = {'mode': mode, 'request': req}
    parent = req['main']
    if recovery is not None:
        from .production_remote_resume import shape
        require(mode == 'execute', 'Recovery envelopes are execute requests')
        value['recovery'] = shape(recovery, req)
        parent = recovery['main']
    name, message = encode_envelope(value)
    return {'envelope': value, 'ref': 'refs/heads/' + name,
            'envelope_digest': name.rsplit('/', 1)[1], 'request_digest': digest(req),
            'commit_message': message, 'parent_sha': parent, 'tools': parent,
            'work': req['expected'], 'record_sha256': req['record_sha256']}


def envelope(req, mode):
    prepared = prepare_request(req, mode)
    return request_name(prepared['ref']), prepared['commit_message']


def submit(root, req, mode, *, recovery=None):
    prepared = prepare_request(req, mode, recovery=recovery)
    ref, message, parent = (prepared[k] for k in ('ref', 'commit_message', 'parent_sha'))
    name = request_name(ref)
    existing = git.remote_head(root, ref)
    if existing is None:
        require(git.remote_head(root, 'refs/heads/main') == parent, 'Request main changed')
        if recovery:
            git.git(root, 'fetch', '--no-tags', '--no-write-fetch-head', '--', git.REMOTE, parent)
        tree = ws.git(root, 'rev-parse', parent + '^{tree}')
        candidate = git.git(root, 'commit-tree', tree, '-p', parent, data=message.encode()).decode().strip()
        git.publish(root, name, candidate, None)
    else:
        candidate = existing
    value, _ = historical_request(ref, candidate)
    require(value == prepared['envelope'] and git.remote_head(root, ref) == candidate,
            'Different published request or ref')
    return {'status': 'submitted', 'ref': name, 'commit': candidate, 'request': digest(req),
            'next': 'Read request-status with the full ref and commit.'}


def historical_request(ref, source, *, get=None):
    """Check immutable request origin, independently of live refs and input validity."""
    name = request_name(ref)
    check_commit(source)
    get = get if get is not None else pw.api
    commit = get('git/commits/' + source)
    require(commit['sha'] == source and len(commit['parents']) == 1, 'Expected one request origin parent')
    main = commit['parents'][0]['sha']
    check_commit(main)
    parent = get('git/commits/' + main)
    tree = parent['tree']['sha']
    check_commit(tree)
    require(parent['sha'] == main and commit['tree']['sha'] == tree, 'Request tree differs from its origin tree')
    title, separator, body = commit['message'].partition('\n\n')
    require(title == TITLE and separator and len(body.encode()) <= LIMIT, 'Invalid request envelope')
    value = io.json_bytes(body.encode(), LIMIT)
    optional = {'recovery'} if isinstance(value, dict) and 'recovery' in value else set()
    exact_keys(value, {'mode', 'request'} | optional)
    req = value['request']
    parent = req.get('main') if isinstance(req, dict) else None
    if optional:
        prepared = prepare_request(req, value['mode'], recovery=value['recovery'])
        require(value == prepared['envelope'], 'Different recovery envelope')
        parent = prepared['parent_sha']
    require(isinstance(req, dict) and parent == main and req.get('repository') == pw.REPO
            and req.get('job') == name.split('/')[-2], 'Different request origin, repository or job')
    canonical_name, canonical_message = encode_envelope(value)
    require(canonical_name == name and commit['message'].rstrip('\n') == canonical_message,
            'Request digest or canonical envelope differs')
    return value, tree


class PreparationStopped(ValueError):
    """The finite compatible Main preparation budget ended before handing off to a writer."""

    def __init__(self, stage):
        super().__init__('Main preparation admission ended; recheck the bound attempt')
        self.stage = stage


class WorkerExecution:
    """One trusted workflow attempt. A check can advance the phase basis, never its tools or owner."""
    def __init__(self, root, req, invocation, *, acknowledged=False, recovery=None):
        from .production_remote_basis import History
        self.root, self.req, self.invocation = root, req, invocation
        self.history = History(pw.api)
        self.acknowledged = acknowledged
        self.recovery = recovery
        self.basis = None
        self.classes = []
        self.last_phase = None
        self.fresh_workspace = False
        self.effects = 'preparation'
        self.preparation_deadline = monotonic() + writer_wait.LIMIT
        self.preparation_retries = 0

    def prepare(self, operation, stage):
        while True:
            try:
                return operation()
            except ws.PreparationBasisChanged:
                self.preparation_retries += 1
                if self.preparation_retries >= 8 or monotonic() >= self.preparation_deadline:
                    raise PreparationStopped(stage) from None

    def preparation_basis(self, expected, observed):
        check_commit(observed)
        self.check_basis(observed)
        if observed != expected:
            raise ws.PreparationBasisChanged('Compatible Main advance during preparation')

    def check(self):
        inv = self.invocation
        if self.acknowledged:
            require(git.remote_head(self.root, inv['ref']) is None, 'Expected acknowledged publication')
        elif git.remote_head(self.root, inv['ref']) != inv['commit']:
            raise RequestBlocked('request_changed', 'Request withdrawn or replaced')
        if self.recovery:
            require(git.remote_head(self.root, self.recovery['ref']) == self.recovery['commit'],
                    'Original request ref changed')
        return self.check_basis()

    def check_basis(self, observed=None):
        inv, req = self.invocation, self.req
        require(ws.git(TOOLS, 'rev-parse', 'HEAD') == inv['execution'] and not ws.changes(TOOLS),
                'Worker checkout differs from the trusted execution revision')
        if observed is None:
            observed = git.remote_head(self.root, 'refs/heads/main')
        check_commit(observed)
        if observed != self.basis:
            try:
                paths = self.history.request_paths(req)
                self.classes = self.compatible(observed, paths)
                if self.basis and observed != self.basis:
                    self.history.introduced(self.basis, observed)
            except github_rest.Failure:
                raise
            except (TypeError, KeyError, ValueError) as exc:
                raise RequestBlocked('main_changed', f'Main comparison {req["main"]} / {inv["execution"]} / '
                                     f'{observed}: {exc}') from exc
            self.basis = observed
        return self.basis

    def compatible(self, basis, protected):
        invocation = self.invocation
        if self.recovery:
            from . import production_remote_resume as recovery
            recovery.original(self.req, self.recovery, self.history.get)
            return recovery.compatible(self.history, self.req, invocation['execution'], basis, self.recovery, protected)
        return self.history.compatible(self.req, invocation['execution'], basis, protected)

    def effect(self, phase):
        self.effects = phase
        from .production_remote_resume import eligible
        if eligible(self.req):
            self.record(phase)

    def record(self, phase, basis=None):
        value = self.proof(basis)
        self.last_phase = {'phase': phase, 'binding': value}
        print('::notice::PW-Execution: ' + json.dumps({'phase': phase, 'binding': value},
                                                      sort_keys=True, separators=(',', ':')))
        return value

    def record_failure(self, action, mode, exc):
        value = git.diagnostics.failure(exc)
        if self.last_phase is None or not git.diagnostics.for_request(
                value, self.req, self.last_phase['binding'], action=action, mode=mode, phase=self.last_phase['phase']):
            return
        marker = {'format': 'pw-remote-publication-failure/v1', 'action': action,
                  **self.last_phase, 'diagnostic': value}
        raw = git.diagnostics.encoded(marker)
        if len(raw) <= git.diagnostics.LIMIT:
            print('::notice::' + git.diagnostics.MARKER + raw, flush=True)

    def proof(self, basis=None, *, attempt=None):
        from .production_remote_reader import execution_binding
        inv = self.invocation if attempt is None else {**self.invocation, 'worker_attempt': attempt}
        return execution_binding(self.req, inv['ref'], inv['commit'], inv, basis or self.basis, recovery=self.recovery)

    def record_pair(self, basis, work, product):
        from .production_remote_reader import PAIR_MARKER
        candidate = {'format': 'pw-step5-candidate/v1', 'binding': self.proof(basis), 'work': work, 'product': product}
        print('::notice::' + PAIR_MARKER + json.dumps(candidate, sort_keys=True, separators=(',', ':')), flush=True)


def verify_live_request(root, ref, source, main, value, *, execution=None):
    req, mode = value['request'], value['mode']
    try:
        prepare_request(req, mode, recovery=value.get('recovery'))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        detail = str(exc) if isinstance(exc, ValueError) else 'Invalid request field type or shape'
        raise RequestBlocked('input_schema', detail) from None
    if git.remote_head(root, ref) != source:
        raise RequestBlocked('request_changed', 'Request withdrawn or replaced; read the exact ref and attempt')
    observed = git.remote_head(root, 'refs/heads/main')
    if execution is not None:
        execution.check()
    elif 'recovery' in value or req['main'] != main or observed != main:
        raise RequestBlocked('main_changed', f'Request main is stale: origin {req["main"]}, '
                             f'execution {main}, current Main {observed}. Recheck source bindings')
    return req, mode


def verify_request(root, name, source, main):
    ref = 'refs/heads/' + name
    check_commit(main)
    value, _ = historical_request(ref, source)
    return verify_live_request(root, ref, source, main, value)


def confirm_worker_result(root, req, result, execution):
    basis = execution.check()
    if 'published_record_sha256' in result:
        head = result['work']
        raw = pw.pinned_record(head, req['job'])
        require(io.checksum(raw) == result['published_record_sha256'], 'Different published record at acknowledgment')
        pw.verify_published_assets(root, req['job'], req['expected'], head, raw)
        product = result.get('head')
        if product:
            require(git.remote_head(root, 'refs/heads/' + prs.product_branch(req['job'])) == product
                    and pw.bound_record(raw, req['job'])['integration']['commit'] == product,
                    'Product pair changed before acknowledgment')
            if result['status'] in ('pr-ready', 'pr-bound') and result['main'] != basis:
                result.update(status='recovery-required', product_parent=result['main'],
                              next='Use recover-step5 with the confirmed pair and original request commit.')
    elif req['operation'] != 'retire':
        observed = git.remote_head(root, 'refs/heads/content/pw/' + req['job'])
        require(observed == result.get('work_head', req['expected']), 'Work changed before acknowledgment')
    execution.record('acknowledgment', basis)


def public_id(value):
    return integer(value, 1, 2**53 - 1, 'public Actions identity')


def event_request(root, *, report_invocation=False, with_execution=False):
    require(os.environ.get('GITHUB_EVENT_NAME') == 'workflow_run' and os.environ.get('GITHUB_REPOSITORY') == pw.REPO
            and os.environ.get('GITHUB_REF') == 'refs/heads/main'
            and os.environ.get('GITHUB_WORKFLOW_REF') == f'{pw.REPO}/.github/workflows/{WORKFLOW}@refs/heads/main',
            'Trusted default-branch worker required')
    event = io.json_bytes(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes(), 1024 * 1024)
    run = event['workflow_run']
    main = os.environ['GITHUB_SHA']
    check_commit(main)
    repository_id = delivery.REPOSITORIES[pw.REPO]
    require(event['action'] == 'completed' and all(
            row['full_name'] == pw.REPO and row['id'] == repository_id
            for row in (event['repository'], run['repository'], run['head_repository']))
            and run['path'] == '.github/workflows/' + TRIGGER_WORKFLOW and run['event'] == 'push'
            and run['conclusion'] == 'success' and main == os.environ['GITHUB_WORKFLOW_SHA'], 'Unexpected worker trigger')
    ref, source = 'refs/heads/' + run['head_branch'], run['head_sha']
    value, _ = historical_request(ref, source)
    invocation = {'format': 'pw-request-invocation/v1', 'repository_id': repository_id,
                      'ref': ref, 'commit': source, 'trigger': public_id(run['id']),
                      'trigger_attempt': public_id(run['run_attempt']),
                      'worker': public_id(int(os.environ['GITHUB_RUN_ID'])),
                      'worker_attempt': public_id(int(os.environ['GITHUB_RUN_ATTEMPT'])), 'execution': main}
    execution = WorkerExecution(root, value['request'], invocation, recovery=value.get('recovery'))
    if report_invocation:
        print('::notice::' + INVOCATION_MARKER + json.dumps(invocation, sort_keys=True, separators=(',', ':')))
    try:
        req, mode = verify_live_request(root, ref, source, main, value, execution=execution)
        execution.record('request')
    except RequestBlocked as exc:
        if report_invocation:
            print('::notice::' + BLOCK_MARKER + exc.kind)
        raise
    result = req, mode, ref, source
    return (*result, execution) if with_execution else result


def worker_setup(req, mode, result):
    images = (mode == 'execute' and req['operation'] != 'status'
              and not (('delivery' in req or req['operation'] == 'step5'
                        and req['format'] == delivery.WIRE_V2)
                       and result['work_head'] != req['expected']))
    setup = {'images': str(images).lower()}
    if (images and req['operation'] == 'step3' and req['input'].get('raster_flow') == current.OFFER_FLOW
            and 'decide' in req['input']['action']):
        from .production_remote_view import cache_key
        setup['editor_key'] = cache_key(req['repository'])
    return setup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('preflight', 'execute', 'recover', 'submit', 'worker', 'worker-preflight',
                                          'asset-role', 'route', 'inspect-stage', 'inspect-verify', 'inspect-ack',
                                          'prepare-request', 'request-status', 'request-diagnose',
                                          'prepare-recovery', 'submit-recovery'))
    parser.add_argument('--root', type=Path, default=Path.cwd(), help='Existing private work root for this actor')
    parser.add_argument('--auth', choices=pw.AUTH_SOURCES, default='env')
    parser.add_argument('--diagnose-only', action='store_true', help='Submit a read-only capability request')
    parser.add_argument('--ref', help='Full refs/heads/work-prod-control/remote/... ref')
    parser.add_argument('--commit', help='Observed request commit SHA')
    parser.add_argument('--trigger', type=int, help='Known push run ID to check')
    parser.add_argument('--worker', type=int, help='Known worker run ID to check')
    parser.add_argument('--observation', type=Path, help='Optional redacted caller observation JSON')
    args = parser.parse_args()
    execution = None
    try:
        if args.action == 'prepare-request':
            req = io.json_bytes(sys.stdin.buffer.read(LIMIT + 1), LIMIT)
            print(json.dumps(prepare_request(req, 'preflight' if args.diagnose_only else 'execute'), sort_keys=True))
            return
        token = pw.select_token(args.auth)
        for key in github_rest.TOKEN_NAMES:
            os.environ.pop(key, None)
        if args.action in ('request-status', 'request-diagnose'):
            from .production_remote_status import request_status, diagnose_request
            with pw.publisher_auth(args.auth, token):
                hints = {'trigger': args.trigger, 'worker': args.worker}
                if args.action == 'request-status':
                    report = request_status(args.ref, args.commit, **hints)
                else:
                    req = io.json_bytes(sys.stdin.buffer.read(LIMIT + 1), LIMIT)
                    observation = io.json_bytes(args.observation.read_bytes(), 16384) if args.observation else None
                    report = diagnose_request(req, 'preflight' if args.diagnose_only else 'execute',
                                              commit=args.commit, observation=observation, **hints)
            print(json.dumps(report, sort_keys=True))
            return
        root = io.external(args.root)
        require(root.is_dir(), 'Existing private work root required')
        with pw.publisher_auth(args.auth, token):
            if args.action in ('prepare-recovery', 'submit-recovery'):
                from . import production_remote_resume as continuation
                value, _ = historical_request(args.ref, args.commit)
                req = request(value['request'])
                require(value['mode'] == 'execute' and 'recovery' not in value, 'Expected original execution request')
                main = git.remote_head(root, 'refs/heads/main')
                recovery = {'format': continuation.FORMAT, 'ref': args.ref, 'commit': args.commit, 'main': main}
                if args.action == 'submit-recovery':
                    pw.repository_check(pw.REPO)
                    result = submit(TOOLS, req, 'execute', recovery=recovery)
                else:
                    result = prepare_request(req, 'execute', recovery=recovery)
            elif args.action not in ('preflight', 'execute', 'recover', 'submit'):
                req, mode, ref, source, execution = event_request(root, report_invocation=True, with_execution=True)
                if args.action == 'asset-role':
                    role = pw.published_asset_role(req['expected'], req['job'], checksum=req['record_sha256'])
                    outputs({'external': str(role is not None).lower()})
                    return
                diagnose = args.action == 'worker-preflight' or mode == 'preflight'
                check_invocation = execution.check
                if args.action == 'route' or args.action.startswith('inspect-'):
                    from . import production_remote_inspect as inspect
                    require(ws.git(TOOLS, 'rev-parse', 'HEAD') == execution.invocation['execution'] and not ws.changes(TOOLS),
                            'Clean pinned tool checkout required')
                    if args.action == 'route':
                        if req['operation'] == 'continue':
                            require(mode == 'execute', 'Continuation is already read-only')
                            outputs({'route': 'continue'})
                            print(json.dumps({'route': 'continue'}, sort_keys=True))
                            return
                        reading = req['operation'] in delivery.READS
                        if reading:
                            _, record, _ = inspect.bound(root, req, execution=execution)
                        result = {'route': 'read' if reading else 'write', 'mode': mode}
                        if reading and mode == 'execute':
                            result['artifact'] = delivery.artifact_name(inspect.github_context(req, source))
                            derived = {spec['derive'] for spec in delivery.sources(req, record)}
                            result['images'] = str(bool(derived - {None})).lower()
                            result['cells'] = str('cells-clues' in derived).lower()
                            if result['cells'] == 'true':
                                from .production_remote_view import cache_key
                                result['editor_key'] = cache_key(req['repository'])
                        outputs(result)
                    else:
                        result = inspect.process(args.action, root, req, mode, ref, source, check_invocation, execution=execution)
                        if args.action == 'inspect-stage' and 'delivery' in req:
                            outputs({'artifact': result['artifact']})
                    print(json.dumps(result, sort_keys=True))
                    return
                require(req['operation'] not in (*delivery.READS, 'continue'), 'Reader request sent to the product writer')
                checkpoint = None
                if (args.action == 'worker' and not diagnose
                        and req['operation'] in ('step3', 'step4', 'step5')):
                    from .production_remote_checkpoint import Checkpoint
                    checkpoint = Checkpoint(root, req, source, int(os.environ['GITHUB_RUN_ID']),
                                            int(os.environ['GITHUB_RUN_ATTEMPT']),
                                            execution=execution, mark_required=lambda: outputs({'timeout_required': 'true'}))
                result = run(root, req, args.auth, token, diagnose=diagnose, check_invocation=check_invocation,
                             checkpoint=checkpoint, execution=execution)
                if args.action == 'worker-preflight':
                    outputs(worker_setup(req, mode, result))
                elif result.get('status') == 'timeout':
                    outputs({'checkpoint': result['checkpoint']})
                else:
                    handoff = result.get('deliver', False)
                    if handoff:
                        cells = any(i['role'] == 'cells-clues' for i in req['delivery'])
                        sheet = any(i['role'] in ('sweep-sheet', 'screening-sheet', 'motif-raster') for i in req['delivery'])
                        values = {'deliver': 'true', 'cells': str(cells).lower(), 'images': str(sheet).lower()}
                        if cells:
                            from .production_remote_view import cache_key
                            values['editor_key'] = cache_key(req['repository'])
                        outputs(values)
                        result['next'] = 'Publication confirmed. Verify delivery in this run or rerun the bound request.'
                    else:
                        confirm_worker_result(root, req, result, execution)
                        pw.delete_ref(TOOLS, ref, source)
                        result['request_ref_removed'] = True
                        if (mode == 'execute' and (req['operation'] == 'recover-step5'
                                or req['operation'] == 'step5' and req['format'] == delivery.WIRE_V2)
                                and result.get('status') in ('pr-ready', 'pr-bound')):
                            outputs({'continuation': 'true'})
                        if 'delivery' in req and mode == 'execute':
                            result['next'] = 'No requested result was published. Inspect an existing candidate separately.'
            else:
                req = request(io.json_bytes(sys.stdin.buffer.read(LIMIT + 1), LIMIT))
                if args.action == 'submit':
                    pw.repository_check(pw.REPO)
                    result = submit(TOOLS, req, 'preflight' if args.diagnose_only else 'execute')
                else:
                    require(req['operation'] != 'continue' and (args.action != 'execute' or 'delivery' not in req),
                            'Submit result delivery through Actions')
                    result = run(root, req, args.auth, token, diagnose=args.action == 'preflight',
                                 recover_delivery=args.action == 'recover')
        print(json.dumps(result, sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        if (isinstance(exc, PreparationStopped) and args.action == 'worker' and mode == 'execute' and execution
                and execution.effects == 'preparation'
                and (exc.stage == 'preflight' or exc.stage == 'workspace' and execution.fresh_workspace)):
            from .production_remote_resume import TERMINAL, eligible, terminal_marker
            if eligible(execution.req):
                print('::notice::' + TERMINAL + current.encoded(terminal_marker(execution, exc.stage)).decode().strip(), flush=True)
        diagnostic = git.diagnostics.failure(exc)
        if diagnostic is not None:
            if execution is None:
                print(git.diagnostics.encoded(diagnostic), flush=True)
            else:
                execution.record_failure(args.action, mode, exc)
        message = ('Git publication failed; check the bound diagnostic' if diagnostic is not None
                   else str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
        if isinstance(exc, RequestBlocked):
            phase, next_step = exc.kind, {
                'input_schema': 'Correct the input against the current contract before any new submission',
                'main_changed': 'Read the original and current source bindings before deciding how to continue',
                'request_changed': 'Read the exact request ref and current attempt',
            }[exc.kind]
        elif isinstance(exc, github_rest.Failure) or isinstance(exc, (OSError, subprocess.SubprocessError)):
            phase, next_step = 'access_or_transport', 'Check the reported operation and use readback to establish its outcome'
        elif args.action in ('prepare-request', 'submit'):
            phase, next_step = 'preparation_or_submission', 'Confirm the last successful phase and check the bound request'
        else:
            phase, next_step = 'operation', 'Read the bound work and current attempt to establish what completed'
        parser.exit(1, f'PW remote blocked [{phase}]: {message}. {next_step}.\n')


def outputs(values):
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
        for key, value in values.items():
            print(key + '=' + value, file=out)


if __name__ == '__main__':
    main()
