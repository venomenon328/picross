"""Prove and record the closure of one canonical PW request."""
from datetime import datetime
import os
from pathlib import Path
import re
import subprocess

from . import production_remote as remote, production_remote_delivery as delivery
from .production_remote import receipt_ref
from . import production_remote_reader as reader, production_remote_resume as recovery
from . import production_remote_status as status, work_publish as pw
from .production_remote_basis import History
from .production_workspace.sources import check_commit
from .puzzle_production import catalog_io as io, current_authoring as current, writer_wait
from .puzzle_production.authoring_package import require, sha
from .puzzle_production.contract import exact_keys

OPERATION = 'close-request'
FORMAT = 'pw-remote-close/v1'
RECEIPT = 'pw-remote-closed/v1'
TITLE = 'PW remote closure receipt v1'
LIMIT = 16384
MAX_ATTEMPTS = 32
MAX_LINEAGE = 16
REASONS = {'request-gate', 'budget-neutral-stop', 'published'}
PRODUCER = '56285441895c8a9476f314c44eeff012c203dd74'
PRODUCER_PATHS = ('.github/workflows/pw-remote.yml', 'tools/production_remote.py',
                  'tools/production_remote_resume.py', 'tools/production_git_workspace.py',
                  'tools/production_remote_checkpoint.py', 'tools/work_publish.py',
                  'tools/puzzle_production/writer_wait.py', 'tools/publish_git.py')


def source_shape(value):
    exact_keys(value, {'ref', 'commit'})
    remote.request_name(value['ref'])
    check_commit(value['commit'])
    return value


def authorization(value):
    exact_keys(value, {'actor', 'actor_id', 'scope', 'timestamp_utc'})
    require(isinstance(value['actor'], str) and
            re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}(?:\[bot\])?', value['actor'])
            and value['scope'] == OPERATION, 'Invalid closure authority')
    remote.public_id(value['actor_id'])
    utc(value['timestamp_utc'])
    return value


def utc(value):
    require(isinstance(value, str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', value),
            'Expected an exact UTC timestamp')
    return datetime.fromisoformat(value)


def generation(value):
    exact_keys(value, {'work', 'record_sha256'})
    check_commit(value['work'])
    sha(value['record_sha256'])


def lineage(value, reason):
    require(isinstance(value, list) and (1 <= len(value) <= MAX_LINEAGE if reason == 'published' else not value),
            'Invalid result lineage for closure reason')
    for row in value:
        generation(row)
    require(len({row['work'] for row in value}) == len(value), 'Duplicate work generation')


def shape(req):
    exact_keys(req, {'format', 'repository', 'job', 'operation', 'main', 'tools', 'input'})
    require(req['format'] == FORMAT and req['repository'] == pw.REPO and req['operation'] == OPERATION
            and req['tools'] == req['main'] and len(current.encoded(req)) <= LIMIT, 'Invalid closure order')
    check_commit(req['main'])
    current.path(req['job'])
    data = exact_keys(req['input'], {'target', 'origin', 'envelope_digest', 'request_digest', 'reason',
                                     'authority', 'lineage'})
    for source in (data['target'], data['origin']):
        require(source_shape(source)['ref'].split('/')[-2] == req['job'], 'Different closure job')
    sha(data['request_digest'])
    require(data['envelope_digest'] == data['target']['ref'].rsplit('/', 1)[1], 'Different target envelope digest')
    require(data['reason'] in REASONS, 'Unknown closure reason')
    authorization(data['authority'])
    lineage(data['lineage'], data['reason'])
    return req


def identity(target, get, *, verify_origin=True):
    value, tree = remote.historical_request(target['ref'], target['commit'], get=get)
    req = value['request']
    require(req.get('operation') != OPERATION, 'A closure order acknowledges only itself')
    original = value.get('recovery')
    origin = {key: original[key] for key in ('ref', 'commit')} if original else target
    if original and verify_origin:
        recovery.original(req, original, get)
    return value, tree, origin


def prepare(ref, commit, instruction, get):
    exact_keys(instruction, {'reason', 'authority', 'lineage'})
    target = source_shape({'ref': ref, 'commit': commit})
    value, _, origin = identity(target, get)
    main = status.ref_head(get, 'refs/heads/main')
    req = shape({'format': FORMAT, 'repository': pw.REPO, 'job': value['request']['job'],
                 'operation': OPERATION, 'main': main, 'tools': main,
                 'input': {'target': target, 'origin': origin, 'envelope_digest': ref.rsplit('/', 1)[1],
                           'request_digest': remote.digest(value['request']), **instruction}})
    return remote.prepare_request(req, 'execute')


def execution_shape(inv):
    exact_keys(inv, {'format', 'ref', 'commit', 'execution', 'repository_id', 'trigger', 'trigger_attempt',
                     'worker', 'worker_attempt'})
    require(inv['format'] == 'pw-request-invocation/v1' and inv['repository_id'] == reader.REPOSITORIES[pw.REPO],
            'Different closure execution identity')
    source_shape({key: inv[key] for key in ('ref', 'commit')})
    check_commit(inv['execution'])
    for key in ('trigger', 'trigger_attempt', 'worker', 'worker_attempt'):
        remote.public_id(inv[key])


def effectless(reason, outcomes):
    allowed = {'request-gate'} if reason == 'request-gate' else {'stopped', 'prior-gate', 'request-gate'}
    required = 'stopped' if reason == 'budget-neutral-stop' else 'request-gate'
    require(outcomes <= allowed and required in outcomes, 'Different evidence class for effectless closure')


def message(value):
    exact_keys(value, {'format', 'repository', 'repository_id', 'target', 'origin', 'envelope_digest',
                       'request_digest', 'reason', 'authority', 'execution', 'attempts', 'lineage', 'successor'})
    require(value['format'] == RECEIPT and value['repository'] == pw.REPO
            and value['repository_id'] == reader.REPOSITORIES[pw.REPO] and value['reason'] in REASONS,
            'Different closure receipt format, repository or reason')
    source_shape(value['target'])
    source_shape(value['origin'])
    require(value['envelope_digest'] == value['target']['ref'].rsplit('/', 1)[1], 'Different envelope digest')
    sha(value['request_digest'])
    authorization(value['authority'])
    execution_shape(value['execution'])
    job = value['target']['ref'].split('/')[-2]
    require(value['origin']['ref'].split('/')[-2] == value['execution']['ref'].split('/')[-2] == job,
            'Different receipt job')
    lineage(value['lineage'], value['reason'])
    attempts = value['attempts']
    require(isinstance(attempts, list) and 1 <= len(attempts) <= MAX_ATTEMPTS, 'Invalid closure attempt inventory')
    outcomes = set()
    published = []
    seen = set()
    for row in attempts:
        exact_keys(row, {'invocation', 'job_id', 'outcome'})
        inv = row['invocation']
        execution_shape(inv)
        remote.public_id(row['job_id'])
        key = inv['worker'], inv['worker_attempt']
        require(key not in seen and inv['ref'].split('/')[-2] == job
                and row['outcome'] in ('request-gate', 'stopped', 'prior-gate', 'published', 'readback'),
                'Invalid or repeated receipt attempt')
        seen.add(key)
        outcomes.add(row['outcome'])
        if row['outcome'] == 'published':
            published.append({key: inv[key] for key in ('ref', 'commit')})
    require(attempts == sorted(attempts, key=attempt_key)
            and any(row['invocation']['ref'] == value['target']['ref']
                    and row['invocation']['commit'] == value['target']['commit'] for row in attempts),
            'Unordered or incomplete receipt inventory')
    if value['reason'] == 'published':
        require(len(published) == 1 and value['successor'] ==
                (None if published[0] == value['origin'] else published[0]), 'Different published successor')
    else:
        effectless(value['reason'], outcomes)
        require(value['successor'] is None, 'Effectless closure has no successor')
    result = TITLE + '\n\n' + current.encoded(value).decode().removesuffix('\n')
    require(len(result.encode()) <= LIMIT, 'Oversized closure receipt')
    return result


def attempt_key(row):
    inv = row['invocation']
    return inv['ref'], inv['worker'], inv['worker_attempt']


def read_receipt(ref, commit, get, *, target_head=None):
    """Validate immutable evidence without requiring retained Actions logs."""
    control = receipt_ref(ref)
    head = status.ref_head(get, control)
    if head is None:
        return None
    receipt = status.commit_row(get, head)
    parents = receipt['parents']
    require(len(parents) == 1 and (commit is None or parents[0]['sha'] == commit), 'Different receipt parent')
    target = {'ref': ref, 'commit': parents[0]['sha']}
    title, separator, body = receipt['message'].partition('\n\n')
    require(title == TITLE and separator, 'Different receipt title')
    value = io.json_bytes(body.encode(), LIMIT)
    require(message(value) == receipt['message'].removesuffix('\n') and value['target'] == target,
            'Different canonical receipt')
    original, tree, origin = identity(target, get, verify_origin=False)
    require(receipt['tree']['sha'] == tree and value['origin'] == origin
            and value['request_digest'] == remote.digest(original['request']), 'Different receipt tree or origin')
    inv = value['execution']
    req = shape({'format': FORMAT, 'repository': pw.REPO, 'job': original['request']['job'], 'operation': OPERATION,
                 'main': inv['execution'], 'tools': inv['execution'],
                 'input': {key: value[key] for key in ('target', 'origin', 'envelope_digest', 'request_digest',
                                                       'reason', 'authority', 'lineage')}})
    require(remote.prepare_request(req, 'execute')['ref'] == inv['ref'], 'Different bound closure order')
    require(target_head is None and status.ref_head(get, ref) is None
            and status.ref_head(get, control) == head, 'Closure refs conflict or changed during readback')
    return {'state': 'already_closed', 'receipt_ref': control, 'receipt_commit': head, 'receipt': value,
            'guard_release_pending': guard_pending(get, req['job'], inv['ref']),
            'effect': 'published' if value['reason'] == 'published' else 'not_executed'}


def guard_pending(get, job, order_ref):
    marker = 'PW-Closure-Guard: ' + order_ref.rsplit('/', 1)[1]
    for branch in (pw.job_branch(job), pw.release_catalog.LOCK_BRANCH):
        guard = status.ref_head(get, 'refs/heads/' + branch)
        if guard and marker in status.commit_row(get, guard)['message'].splitlines():
            return True
    return False


class Evidence:
    """Use B's complete source inventory and classify each completed attempt for C."""

    def __init__(self, data, history, read_log, main):
        self.data, self.history, self.read_log, self.main = data, history, read_log, main
        self.attempts = []
        self.creation = None
        self.checked_producers = set()

    def check_actor(self, trigger):
        actor = trigger['actor']
        auth = self.data['authority']
        require(remote.public_id(actor['id']) == auth['actor_id'] and actor['login'].lower() == auth['actor'].lower(),
                'Request belongs to a different original push actor')

    def producer(self, tool):
        # B and its narrow legacy path were reviewed on immutable revisions.
        self.history.introduced(tool, self.main)
        if tool in (PRODUCER, recovery.LEGACY_TOOL):
            return True
        def matches(base):
            return all(self.history.member(tool, path) == self.history.member(base, path) for path in PRODUCER_PATHS)

        if matches(PRODUCER):
            return True
        # Find C's installed, single-parent introduction on the producer's actual
        # Main history. The current tool files need not match that historical edge.
        path = 'tools/production_remote_close.py'
        if self.history.member(tool, path) is None:
            return False
        introductions = []
        for oid in self.history.introduced(PRODUCER, tool):
            _, parents = self.history.commit(oid)
            if self.history.member(oid, path) is not None and all(self.history.member(p, path) is None for p in parents):
                require(len(parents) == 1, 'Ambiguous closure producer introduction')
                plan = io.json_bytes(self.history.read(oid, '.ci/package.json', LIMIT), LIMIT)
                require(plan['package'] == 'PW-PUBLISH-C'
                        and plan['issue'] == 'https://github.com/venomenon328/picross/issues/1051',
                        'Different closure producer package')
                introductions.append(oid)
        return len(introductions) == 1 and matches(introductions[0])

    def invocation(self, req, binding, run, trigger, job, step):
        log = recovery.rows(self.read_log(status.row_id(job)))
        messages = recovery.step_rows(log, job, step)
        proofs = recovery.notices(messages, remote.INVOCATION_MARKER)
        require(len(proofs) == 1, 'Missing original invocation in the bound job step')
        inv, = proofs
        execution_shape(inv)
        require(inv == {'format': 'pw-request-invocation/v1', 'repository_id': reader.REPOSITORIES[pw.REPO],
                        'ref': binding['ref'], 'commit': binding['commit'], 'execution': run['head_sha'],
                        'trigger': trigger['id'], 'trigger_attempt': inv['trigger_attempt'],
                        'worker': run['id'], 'worker_attempt': run['run_attempt']}
                and inv['trigger_attempt'] <= trigger['run_attempt'], 'Foreign closure attempt invocation')
        return inv, log, messages

    def gate(self, req, binding, run, trigger, jobs, technical):
        job = jobs['request']
        failed = [s['name'] for s in job['steps'] if s['conclusion'] == 'failure']
        require(run['conclusion'] == job['conclusion'] == 'failure' and len(failed) == 1 and failed[0] in status.GATE_STEPS
                and all(j['conclusion'] == 'skipped' for name, j in jobs.items() if name != 'request'),
                'No terminal request-gate evidence')
        inv, log, messages = self.invocation(req, binding, run, trigger, job, failed[0])
        blocks = [line for _, line in log if line.startswith('##[notice]' + remote.BLOCK_MARKER)]
        block = '##[notice]' + remote.BLOCK_MARKER + 'input_schema'
        end = '##[error]Process completed with exit code 1.'
        require(blocks == [block] and block in messages and messages.count(end) == 1
                and messages.index(block) < messages.index(end)
                and not recovery.notices(messages, 'PW-Execution: '), 'No positive historical input-gate rejection')
        original, _ = remote.historical_request(binding['ref'], binding['commit'], get=self.history.get)
        try:
            remote.prepare_request(req, original['mode'], recovery=technical)
        except (ValueError, KeyError, TypeError, AttributeError):
            return inv, job, 'request-gate'
        raise ValueError('Historical input can now enter the writer; closure requires a settled execution')

    def published(self, req, binding, inv, messages, technical):
        require(self.data['reason'] == 'published', 'Prior writer completed; an effectless closure is unavailable')
        expected = self.data['lineage'][0]
        require(recovery.notices(messages, remote.INVOCATION_MARKER) == [inv], 'Missing bound writer invocation')
        phases = recovery.notices(messages, 'PW-Execution: ')
        names = [row['phase'] for row in phases]
        require(names[:2] == ['request', 'preflight']
                and any(phase in names for phase in ('publication', 'publication-readback', 'acknowledgment')),
                'No bound publication phase')
        for row in phases:
            exact_keys(row, {'phase', 'binding'})
            proof = row['binding']
            require(proof == reader.execution_binding(req, binding['ref'], binding['commit'], inv,
                                                      proof['basis'], recovery=technical),
                    'Different published execution binding')
            recovery.check_basis(self.history, req, inv, proof['basis'], technical)
        results = []
        for line in messages:
            if line.startswith('{') and '"published_record_sha256":' in line:
                row = io.json_bytes(line.encode(), remote.LIMIT)
                require(row['work'] == expected['work'] and row['published_record_sha256'] == expected['record_sha256']
                        and row['status'] in ('published', 'pr-ready', 'pr-bound', 'recovery-required',
                                              'pr-access-required', 'ci-confirmed', 'ci-pending', 'ci-failed'),
                        'Different confirmed worker result')
                results.append(row)
        require(len(results) == 1, 'Missing unique confirmed worker result')
        if 'publication' in names:
            require(self.creation is None, 'More than one attempt claims to publish this result')
            self.creation = {key: inv[key] for key in ('ref', 'commit')}
            return 'published'
        return 'readback'

    def attempt(self, req, binding, run, rows, trigger, technical, earlier_failure):
        tool = run['head_sha']
        if tool not in self.checked_producers:
            require(self.producer(tool), 'Unknown historical worker entry point or publisher guard')
            self.checked_producers.add(tool)
        jobs = {row['name']: row for row in rows}
        require(set(jobs) == {'request', 'worker', 'result', 'acknowledge', 'continuation'},
                'Incomplete historical worker job inventory')
        worker = jobs['worker']
        if jobs['request']['conclusion'] == 'failure':
            inv, job, outcome = self.gate(req, binding, run, trigger, jobs, technical)
        else:
            require(jobs['request']['conclusion'] == 'success' and worker['conclusion'] in ('success', 'failure'),
                    'Prior worker did not end on a provable path')
            inv, log, _ = self.invocation(req, binding, run, trigger, worker, recovery.PREFLIGHT)
            job = worker
            if worker['conclusion'] == 'success':
                require(status.step_evidence(worker, reader.PUBLISH_STEP) == 'confirmed',
                        'Missing completed publisher step')
                outcome = self.published(req, binding, inv, recovery.step_rows(log, worker, reader.PUBLISH_STEP),
                                         technical)
            else:
                require(recovery.eligible(req), 'Prior writer outcome needs its original owner or checkpoint')
                outcome = recovery.classify_job(req, binding, run, worker, inv, self.history, log, earlier_failure,
                                                recovery=technical, producer=self.producer)
                require(outcome in ('stopped', 'prior-gate'), 'Use the original owner or retained checkpoint')
        self.attempts.append({'invocation': inv, 'job_id': job['id'], 'outcome': outcome})
        require(len(self.attempts) <= MAX_ATTEMPTS, 'Closure attempt inventory exceeds the receipt bound')
        return [(inv, outcome)]

    def push_attempt(self, attempt, path):
        jobs = list(status.pages(self.history.get, path + '/jobs', 'jobs'))
        require(len(jobs) == 1, 'Incomplete request push jobs')
        job, = jobs
        ident = status.row_id(job)
        require(reader.matching_fields(job, {
            'name': 'outgoing', 'run_id': attempt['id'], 'run_attempt': attempt['run_attempt'],
            'head_sha': attempt['head_sha'], 'status': 'completed', 'conclusion': attempt['conclusion'],
            'check_run_url': f'https://api.github.com/repos/{pw.REPO}/check-runs/{ident}'}),
            'Different historical request push job')
        if attempt['conclusion'] == 'success':
            require(status.step_evidence(job, 'Inspect outgoing commit metadata') == 'confirmed',
                    'Missing outgoing request check')


def sources(req, history):
    """Bind the live work, release/assets, product and PR without any mutation."""
    get = history.get
    status.repository(get)
    target = req['input']['target']
    original, _, origin = identity(target, get)
    prior = original['request']
    require(origin == req['input']['origin'] and remote.digest(prior) == req['input']['request_digest'],
            'Different domain origin or digest')
    job = req['job']
    work_ref = 'refs/heads/content/pw/' + job
    work = status.ref_head(get, work_ref)
    require(work is not None, 'Current work generation unavailable')
    raw = history.read(work, current.path(job), current.LIMIT)
    record = pw.bound_record(raw, job)
    release, assets, required = status.release_evidence(get, prior, record)
    require(assets.keys() == required.keys(), 'Publisher assets remain open or unbound')
    from . import production_recovery, production_remote_pr as prs, work_refs
    from urllib.parse import parse_qsl

    product = status.ref_head(get, 'refs/heads/' + prs.product_branch(job))
    endpoint, _, query = reader.pr_query(pw.REPO, job).partition('?')
    pr = reader.pr_slot(list(status.pages(get, endpoint, **dict(parse_qsl(query)))))
    require(status.ref_head(get, work_ref) == work, 'Work generation changed during closure evidence')
    signature = pw.release_signature(release, work_refs.asset_role(record['work_release']))
    production_recovery.check_assets(record, {'release': signature}, job)
    return original, record, (work, io.checksum(raw), signature, product, pr)


def certify(req, history, source, read_log):
    original, record, (work, record_hash, _, product, pr) = source
    data = req['input']
    target = data['target']
    prior = original['request']
    target_ref = target['ref']
    get = history.get
    require(status.ref_head(get, target_ref) == target['commit'], 'Target request is absent or changed')
    require(status.ref_head(get, receipt_ref(target_ref)) is None, 'Closure receipt already occupies its ref')
    evidence = Evidence(data, history, read_log, req['main'])
    recovery.continuation_history(prior, {**data['origin'], 'main': req['main']}, history, read_log, closure=evidence)
    if data['reason'] == 'published':
        require(evidence.creation is not None, 'No positively bound publisher completion')
        history_lineage(history, prior, data['lineage'], work, record_hash)
        if product is not None or pr is not None:
            require(record['state'] == 'registered' and record['integration']['commit'] == product and product is not None,
                    'Different or unsettled product generation')
            if pr:
                reader.product_pr_identity(prior, pr, product, remote.digest(prior), status.repository(get))
    else:
        effectless(data['reason'], {row['outcome'] for row in evidence.attempts})
        require(work == prior['expected'] and record_hash == prior['record_sha256'] and product is None and pr is None,
                'Work, record or product has changed since the request')
        if data['reason'] == 'budget-neutral-stop':
            require(recovery.eligible(remote.request(prior)), 'Only choice and parameters can close on B evidence')
    successor = None if evidence.creation == data['origin'] else evidence.creation
    return sorted(evidence.attempts, key=attempt_key), successor


def history_lineage(history, req, rows, work, record_hash):
    """Check each actual successor record and edge through the current Work generation."""
    require(rows[-1] == {'work': work, 'record_sha256': record_hash}, 'Lineage does not bind current work')
    path = current.path(req['job'])
    parent = req['expected']
    before_bytes = history.read(parent, path, current.LIMIT)
    before = pw.bound_record(before_bytes, req['job'])
    for index, row in enumerate(rows):
        oid = row['work']
        after_bytes = history.read(oid, path, current.LIMIT)
        require(io.checksum(after_bytes) == row['record_sha256']
                and history.commit(oid)[1] == (parent,), 'Different lineage record or immediate predecessor')
        if index == 0:
            delivery.publication(req, status.commit_row(history.get, parent), status.commit_row(history.get, oid),
                                 before_bytes, after_bytes)
        after = pw.bound_record(after_bytes, req['job'])
        require(before['work_release'] == after['work_release']
                and before['operation'] == after['operation'] and before['test_only'] == after['test_only']
                and history.member(parent, path) != history.member(oid, path),
                'Unproven production transition in the stated lineage')
        current.check_transition(before, after)
        before, parent = after, oid


def verify_authority(req, execution):
    inv = execution.invocation
    data = req['input']
    trigger = execution.history.get(f'actions/runs/{inv["trigger"]}/attempts/{inv["trigger_attempt"]}')
    workflow = status.workflow_id(execution.history.get, remote.TRIGGER_WORKFLOW)
    require(status.is_run(trigger, inv['repository_id'], remote.TRIGGER_WORKFLOW, workflow, 'push',
                          remote.request_name(inv['ref']), sha=inv['commit'])
            and trigger['id'] == inv['trigger'] and trigger['run_attempt'] == inv['trigger_attempt']
            and trigger['status'] == 'completed' and trigger['conclusion'] == 'success'
            and utc(data['authority']['timestamp_utc']) <= utc(trigger['created_at']),
            'Closure order was not submitted by a bound push')
    Evidence(data, execution.history, None, req['main']).check_actor(trigger)


def preview(req, get, read_log):
    target = req['input']['target']
    cached = read_receipt(target['ref'], target['commit'], get)
    if cached:
        check_receipt_order(cached, req['input'])
        return cached
    history = History(get)
    require(status.ref_head(get, 'refs/heads/main') == req['main'], 'Closure order needs current Main')
    require(status.ref_head(get, 'refs/heads/' + pw.job_branch(req['job'])) is None,
            'Job claim is occupied; resolve it with its original private owner')
    source = sources(req, history)
    attempts, successor = certify(req, history, source, read_log)
    require(sources(req, history) == source and status.ref_head(get, 'refs/heads/main') == req['main']
            and status.ref_head(get, 'refs/heads/' + pw.job_branch(req['job'])) is None,
            'Sources changed while previewing closure')
    return {'state': 'eligible', 'target': target, 'reason': req['input']['reason'],
            'attempts': attempts, 'successor': successor}


def check_receipt_order(receipt, data):
    require(all(receipt['receipt'][key] == value for key, value in data.items()),
            'Existing receipt records a different closure order')


def worker_root(temporary):
    configured = Path(os.environ.get('PW_CLOSURE_ROOT', ''))
    require(os.name == 'posix' and os.environ.get('RUNNER_ENVIRONMENT') == 'self-hosted' and configured.is_absolute(),
            'Private persistent closure worker required')
    root = io.external(configured)
    checkout = io.external(remote.TOOLS)
    temporary = io.external(temporary)
    require(not any(root.is_relative_to(path) or path.is_relative_to(root) for path in (temporary, checkout)),
            'Closure storage must be outside the runner temp and checkout')
    marker = f'pw-closure-store/v1 {reader.REPOSITORIES[pw.REPO]}\n'.encode()
    require(root.is_dir(), 'Private closure storage is unavailable')
    info = root.stat()
    require(info.st_uid == os.getuid() and info.st_mode & 0o077 == 0
            and io.read(root, 'pw-closure-store', 128) == marker,
            'Private closure storage is unavailable or has a different owner')
    return root


def resume(db, journal, data, execution):
    """Reconcile the existing dispatch and leases without starting another closure."""
    ref, expected = (data['target'][key] for key in ('ref', 'commit'))
    control = receipt_ref(ref)
    candidate = journal['candidate']
    readback = pw.closure_readback(db, ref, control)
    response = journal['response']
    dispatch = {'none': 'not_sent', 'unknown': 'unconfirmed', 'refused': 'begun', 'success': 'begun'}[response]
    result = {'state': 'unconfirmed', 'dispatch': dispatch, 'response': response,
              'readback': readback, 'guard_release_pending': True}
    if readback['receipt'] == {'state': 'present', 'sha': candidate} and readback['target']['state'] == 'absent':
        try:
            confirmed = read_receipt(ref, expected, execution.history.get)
            require(confirmed and confirmed['receipt_commit'] == candidate, 'Closure readback changed')
            check_receipt_order(confirmed, data)
        except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
            return result
        result.update(confirmed, dispatch='begun')
    else:
        if any(row['state'] == 'unreadable' for row in readback.values()):
            return result
        same_target = readback['receipt']['state'] == 'absent' and readback['target']['sha'] == expected
        safe_to_release = candidate is None or response == 'refused'
        if not same_target:
            result['state'] = 'conflict'
        elif safe_to_release:
            result['state'] = 'unchanged'
        if not safe_to_release:
            return result
    try:
        execution.check_closure_readback()
        pw.release_closure_claims(db, journal['owner'])
        require(not guard_pending(execution.history.get, journal['owner']['job'], journal['order']['ref']),
                'Closure guard release remains unresolved')
        if result['state'] == 'already_closed':
            confirmed = read_receipt(ref, expected, execution.history.get)
            require(confirmed and confirmed['receipt_commit'] == candidate and not confirmed['guard_release_pending'],
                    'Closure or release readback changed')
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        return {**result, 'guard_release_pending': True}
    return {**result, 'guard_release_pending': False}


def execute(root, req, execution, read_log):
    """Keep admission, guarded readback and guard release as distinct outcomes."""
    verify_authority(req, execution)
    _, db = remote.ws.store_for(root, pw.REPO)
    state = remote.ws.gitdir(db)
    with remote.ws.job_writer(state, req['job']):
        return execute_locked(db, state, req, execution, read_log)


def execute_locked(db, state, req, execution, read_log):
    get = execution.history.get
    data = req['input']
    target = data['target']
    ref, expected = target['ref'], target['commit']
    control = receipt_ref(ref)
    inv = execution.invocation
    order = {k: inv[k] for k in ('ref', 'commit', 'repository_id', 'execution', 'trigger', 'trigger_attempt', 'worker')}
    name = 'pw-closure-' + req['job'] + '.json'
    file = io.safe(state, name)
    raw = io.read(state, name, 8192, missing=True)
    if raw is not None:
        journal = exact_keys(io.json_bytes(raw, 8192), {'format', 'order', 'owner', 'candidate', 'response'})
        require(journal['format'] == 'pw-closure-private/v1' and journal['order'] == order,
                'Closure requires its original private worker run')
        owner = exact_keys(journal['owner'], {'operation', 'job', 'expected', 'closure', 'repository_id',
                                             'assets', 'request_id', 'product'})
        require(owner['operation'] == OPERATION and owner['job'] == req['job'] and owner['product'] is None
                and owner['closure'] == inv['ref'].rsplit('/', 1)[1] and owner['request_id'] == inv['commit']
                and owner['repository_id'] == inv['repository_id'], 'Different private closure owner')
        candidate = journal['candidate']
        require(journal['response'] in (('none',) if candidate is None else ('unknown', 'refused', 'success')),
                'Different private closure dispatch state')
        if candidate is not None:
            check_commit(candidate)
        result = resume(db, journal, data, execution)
        if not result['guard_release_pending']:
            file.unlink()
        return result

    target_head = status.ref_head(get, ref)
    prior = read_receipt(ref, expected, get, target_head=target_head)
    if prior:
        check_receipt_order(prior, data)
        return prior
    require(target_head == expected, 'Request ref missing or changed; no matching confirmed receipt')
    require(not io.safe(state, pw.job_claim_file(req['job'])).exists(),
            'Previous closure or publisher is unresolved; read its original private state')
    source = sources(req, execution.history)
    original, record, snapshot = source
    git = remote.git
    main = execution.check()
    git.git(db, 'fetch', '--no-tags', '--no-write-fetch-head', '--', git.REMOTE, main, expected)
    owner = {'operation': OPERATION, 'job': req['job'], 'expected': original['request']['expected'],
             'closure': inv['ref'].rsplit('/', 1)[1]}
    binding = record['work_release']
    journal = {'format': 'pw-closure-private/v1', 'order': order,
               'owner': pw.job_owner(owner, binding, request=inv['commit'])}

    def save(candidate, response):
        updated = {**journal, 'candidate': candidate, 'response': response}
        current._atomic(state, name, current.encoded(updated))
        journal.update(updated)
        if os.name == 'posix':
            directory = os.open(state, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)

    save(None, 'none')
    result = None

    def retain():
        return journal['candidate'] is not None and (result is None or result['state'] == 'unconfirmed'
               or result['state'] == 'conflict' and journal['response'] != 'refused')

    try:
        with writer_wait.checking(execution.check), pw.production_writer(
                db, main, owner, binding, request=inv['commit'], retain=retain):
            current_state = status.ref_head(get, ref)
            existing = read_receipt(ref, expected, get, target_head=current_state)
            if existing:
                check_receipt_order(existing, data)
                result = existing
            else:
                require(current_state == expected, 'Target request changed while waiting for the guard')
                fresh = History(get)
                require(sources(req, fresh) == source, 'Work, record, release, assets or PR changed during acquisition')
                attempts, successor = certify(req, fresh, source, read_log)
                receipt = {'format': RECEIPT, 'repository': pw.REPO, 'repository_id': reader.REPOSITORIES[pw.REPO],
                           **data, 'execution': execution.invocation, 'attempts': attempts, 'successor': successor}
                raw = message(receipt)
                tree = fresh.commit(expected)[0]
                candidate = git.git(db, '-c', 'user.name=PW writer', '-c', 'user.email=pw@users.noreply.github.com',
                                    'commit-tree', tree, '-p', expected, data=raw.encode()).decode().strip()
                verify_authority(req, execution)
                require(sources(req, fresh)[2] == snapshot, 'Closure sources changed before dispatch')
                result = pw.close_request_refs(db, ref, expected, control, candidate, raw,
                                               before_push=lambda: save(candidate, 'unknown'))
                if result['response'] in ('refused', 'success'):
                    save(candidate, result['response'])
                if result['state'] == 'closed':
                    result.update(receipt_ref=control, receipt_commit=candidate, receipt=receipt,
                                  effect='published' if data['reason'] == 'published' else 'not_executed')
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        if journal['candidate'] is None and not io.safe(state, pw.job_claim_file(req['job'])).exists():
            file.unlink()
        if result is None:
            raise
        return {**result, 'guard_release_pending': True}
    if not retain():
        file.unlink()
    if result['state'] == 'already_closed':
        confirmed = read_receipt(ref, expected, get)
        require(confirmed and confirmed['receipt_commit'] == result['receipt_commit'], 'Closure readback changed')
        check_receipt_order(confirmed, data)
        return confirmed
    return {**result, 'guard_release_pending': retain()}
