"""Admit a fresh, budget-neutral PW continuation from positive Actions evidence."""
from datetime import datetime
import re

from . import production_remote as remote, production_remote_reader as reader, work_publish as pw
from .production_workspace.sources import check_commit
from .puzzle_production import catalog_io as io, current_authoring as current
from .puzzle_production.authoring_package import require
from .puzzle_production.contract import exact_keys

FORMAT = 'pw-step3-recovery/v1'
TERMINAL = 'PW-Preparation-Stopped: '
MARKER_LIMIT = 4096
LEGACY_TOOL = '8eb6c7dd24418dbf14a585583c82ad647a3ebf6a'
PATH = 'tools/production_remote_resume.py'
TRANSITION = frozenset({
    PATH, '.ci/package.json', 'docs/tools/PW_REMOTE.md', 'docs/tools/PRODUCTION_GIT_WORKSPACE.md',
    'tools/production_git_workspace.py', 'tools/production_remote.py', 'tools/production_remote_basis.py',
    'tools/production_remote_checkpoint.py', 'tools/production_remote_reader.py', 'tools/production_remote_status.py',
    'tools/production_workspace/payload.py', 'tools/work_publish.py',
    'tools/test_production_remote.py', 'tools/test_production_remote_reader.py', 'tools/test_work_publish.py',
})
WORKER = {'status': 'completed', 'conclusion': 'failure'}
PREFLIGHT = 'Read capabilities and trigger before image setup'
UPLOAD = 'Retain checked draft after acquisition timeout'
PAUSE = 'Pause until the bound worker is retried'
LEGACY_EARLY = 'Main or work ref changed; refresh pinned commits'
LEGACY_BLOCK = ('Prior worker mutation outcome unresolved. Preserve the request and its original private owner; '
                'verify work, product, release and claim before continuing.')


def eligible(req):
    return req['operation'] == 'step3' and set(req['input']) in ({'choice'}, {'parameters'})


def shape(binding, req):
    exact_keys(binding, {'format', 'ref', 'commit', 'main'})
    require(binding['format'] == FORMAT and eligible(req), 'Only choice and parameters can be continued')
    require(binding['ref'] == remote.prepare_request(req, 'execute')['ref'], 'Different original request ref')
    check_commit(binding['commit'])
    check_commit(binding['main'])
    return binding


def compatible(history, req, execution, basis, binding, protected):
    """Allow the addition of this recovery implementation once, on a single reviewed Main edge."""
    start = req['main']
    transition = None
    for oid in history.introduced(start, execution):
        tree, parents = history.commit(oid)
        before = history.commit(parents[0])[0]
        if (history.member(oid, PATH) is not None
                and all(history.member(parent, PATH) is None for parent in parents)):
            require(transition is None and len(parents) == 1, 'Ambiguous recovery tool transition')
            paths = set(history.changes(before, tree))
            require({PATH, 'tools/production_remote.py', 'tools/production_git_workspace.py'} <= paths
                    and paths <= TRANSITION and not paths & protected, 'Unapproved recovery tool transition')
            plan = io.json_bytes(history.read(oid, '.ci/package.json', 16384), 16384)
            require(plan['package'] == 'PUBLISH-B' and plan['issue'] == 'https://github.com/venomenon328/picross/issues/1051',
                    'Different recovery transition package')
            history.introduced(oid, binding['main'])
            transition = oid
    history.introduced(binding['main'], execution)
    if transition is None:
        return history.compatible(req, execution, basis, protected)
    history.compatible(req, history.commit(transition)[1][0], history.commit(transition)[1][0], protected)
    classes = {'recovery-transition'}
    for first, last in ((transition, binding['main']), (binding['main'], execution), (execution, basis)):
        for oid in history.introduced(first, last):
            _, parents = history.commit(oid)
            classes.update(history.classify(parents[0], oid, req, protected))
    return sorted(classes)


def original(req, binding, get):
    value, _ = remote.historical_request(binding['ref'], binding['commit'], get=get)
    require(value == {'mode': 'execute', 'request': req}, 'Different original execution envelope')


def terminal_marker(execution):
    proof = execution.proof()
    return {'format': 'pw-remote-preparation-stop/v1', 'job': 'worker', 'state': 'before-computation',
            'reason': 'main-admission-ended', 'binding': proof,
            'envelope_digest': proof['ref'].rsplit('/', 1)[1]}


def step_rows(log, job, name):
    """Read only the timestamp-bounded output of the named step in the original job."""
    matches = [s for s in job['steps'] if s['name'] == name]
    require(len(matches) == 1 and matches[0]['status'] == 'completed', 'Missing worker step evidence')
    start, end = (datetime.fromisoformat(matches[0][key].replace('Z', '+00:00'))
                  for key in ('started_at', 'completed_at'))
    require(start <= end, 'Invalid worker step interval')
    return [message for instant, message in log if start <= instant and instant.replace(microsecond=0) <= end]


def rows(raw):
    require(isinstance(raw, str) and 0 < len(raw.encode()) <= 8 * 1024**2, 'Missing or oversized worker log')
    # checkout emits this pinned multiline input as one logger record.
    raw = raw.replace('\r\n', '\n').replace('sparse-checkout: /tools/\n/content/difficulty-method.json\n'
                      '/content/categories.json\n/docs/difficulty/\n\n', 'sparse-checkout: /tools/\n', 1)
    result = []
    for line in raw.lstrip('\ufeff').splitlines():
        stamp, separator, message = line.partition(' ')
        require(separator and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}Z', stamp),
                'Incomplete original worker log')
        instant = datetime.fromisoformat(stamp[:-2] + '+00:00')
        require(not result or instant >= result[-1][0], 'Worker log chronology changed')
        result.append((instant, message))
    return result


def notices(messages, prefix):
    start = '##[notice]' + prefix
    return [io.json_bytes(message[len(start):].encode(), MARKER_LIMIT)
            for message in messages if message.startswith(start)]


def execution_rows(req, ref, commit, invocation, messages, history):
    require(notices(messages, remote.INVOCATION_MARKER) == [invocation], 'Missing or different worker invocation')
    phases = notices(messages, 'PW-Execution: ')
    require([p['phase'] for p in phases] == ['request', 'preflight'], 'Unexpected worker phase sequence')
    paths = history.request_paths(req)
    for row in phases:
        exact_keys(row, {'phase', 'binding'})
        proof = row['binding']
        require(proof == reader.execution_binding(req, ref, commit, invocation, proof['basis']),
                'Different original execution proof')
        history.compatible(req, invocation['execution'], proof['basis'], paths)
    history.introduced(phases[0]['binding']['basis'], phases[1]['binding']['basis'])
    return phases[-1]['binding']


def classify_job(req, binding, run, job, invokes, history, log, earlier_failure):
    steps = job['steps']
    outcomes = {s['name']: s['conclusion'] for s in steps}
    require(len(steps) == len(outcomes) and {reader.PUBLISH_STEP, UPLOAD, PAUSE} <= outcomes.keys(),
            'Incomplete prior worker steps')
    if outcomes[UPLOAD] == 'success':
        return 'checkpoint-required'
    require(outcomes[UPLOAD] == outcomes[PAUSE] == 'skipped', 'Unresolved checkpoint transfer')
    if outcomes[reader.PUBLISH_STEP] == 'skipped':
        return 'skipped'
    require(outcomes[reader.PUBLISH_STEP] == 'failure' and reader.matching_fields(job, WORKER)
            and outcomes.get(PREFLIGHT) == 'success', 'Prior writer outcome unresolved')
    messages = step_rows(log, job, reader.PUBLISH_STEP)
    proof = execution_rows(req, binding['ref'], binding['commit'], invokes, messages, history)
    terminal = notices(messages, TERMINAL)
    if terminal:
        tool = invokes['execution']
        require(len(terminal) == 1 and history.member(tool, PATH) is not None
                and all(history.member(tool, path) == history.member(binding['main'], path)
                        for path in (PATH, 'tools/production_remote.py', 'tools/production_git_workspace.py',
                                     'tools/work_publish.py', '.github/workflows/pw-remote.yml')),
                'Conflicting terminal preparation evidence or different evidence producer')
        observed, = terminal
        stopped_basis = observed['binding']['basis']
        expected = {**proof, 'basis': stopped_basis}
        require(observed == {'format': 'pw-remote-preparation-stop/v1', 'job': 'worker',
                             'state': 'before-computation', 'reason': 'main-admission-ended',
                             'binding': expected, 'envelope_digest': binding['ref'].rsplit('/', 1)[1]},
                'Invalid terminal preparation evidence')
        history.introduced(proof['basis'], stopped_basis)
        history.compatible(req, invokes['execution'], stopped_basis, history.request_paths(req))
        require('##[error]Process completed with exit code 1.' in messages, 'Worker did not end after terminal evidence')
        return 'stopped'

    # This one immutable tool revision ran the analysis-proven prepare/previous paths
    # on an ephemeral GitHub-hosted runner. Match the complete trusted step context.
    require(run['head_sha'] == LEGACY_TOOL and job['labels'] == ['ubuntu-24.04']
            and job['runner_group_name'] == 'GitHub Actions' and outcomes.get('Set up job') == 'success'
            and outcomes.get('Run actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1') == 'success'
            and outcomes.get('Install trusted image dependencies') == 'success'
            and sum(message == 'Hosted Compute Agent' for _, message in log) == 1
            and sum(message == 'Image: ubuntu-24.04' for _, message in log) == 1
            and sum(message == 'Cleaning up orphan processes' for _, message in log) == 1,
            'Unqualified historical runner or tool revision')
    preflight = step_rows(log, job, PREFLIGHT)
    preflight_proof = execution_rows(req, binding['ref'], binding['commit'], invokes, preflight, history)
    history.introduced(preflight_proof['basis'], proof['basis'])
    command = '##[group]Run python3 -B -m tools.production_remote worker --root "$RUNNER_TEMP" --auth GH_TOKEN'
    require(messages.count(command) == 1 and messages.count('##[error]Process completed with exit code 1.') == 1,
            'Missing historical worker command or terminal process result')
    errors = [m for m in messages if m.startswith('PW remote blocked ')]
    detail = LEGACY_BLOCK if earlier_failure else LEGACY_EARLY
    expected = ('PW remote blocked [operation]: ' + detail
                + '. Read the bound work and current attempt to establish what completed.')
    require(errors == [expected] and messages.index(command) < messages.index(expected)
            < messages.index('##[error]Process completed with exit code 1.'), 'Different historical abort path')
    return 'prior-gate' if earlier_failure else 'stopped'


def attempt_history(req, binding, history, read_log):
    from . import production_remote_status as status

    get = history.get
    original(req, binding, get)
    repo_id = status.repository(get)
    branch = remote.request_name(binding['ref'])
    push_id = status.workflow_id(get, remote.TRIGGER_WORKFLOW)
    worker_id = status.workflow_id(get, remote.WORKFLOW)

    def push(row):
        return status.is_run(row, repo_id, remote.TRIGGER_WORKFLOW, push_id, 'push', branch, sha=binding['commit'])

    def worker(row):
        return (row['display_title'] == 'PW remote ' + branch
                and status.is_run(row, repo_id, remote.WORKFLOW, worker_id, 'workflow_run', 'main'))

    pushes = list(status.pages(get, f'actions/workflows/{push_id}/runs', 'workflow_runs',
                               branch=branch, head_sha=binding['commit'], event='push'))
    require(len(pushes) == 1 and push(pushes[0]), 'Original push history is incomplete or ambiguous')
    trigger, = pushes
    require(trigger['status'] == 'completed' and trigger['conclusion'] == 'success',
            'Original push is still running or unconfirmed')
    trigger_path = f'actions/runs/{trigger["id"]}'
    runs = [row for row in status.pages(get, f'actions/workflows/{worker_id}/runs', 'workflow_runs',
                                      event='workflow_run', branch='main')
            if row['display_title'] == 'PW remote ' + branch]
    require(runs and all(worker(run) and run['status'] == 'completed' for run in runs),
            'Original worker history is incomplete or still running')

    covered, stops, checkpoint = set(), [], False
    for run in runs:
        base = f'actions/runs/{run["id"]}'
        earlier_failure = False
        for number in range(1, run['run_attempt'] + 1):
            path = base + f'/attempts/{number}'
            attempt = get(path)
            require(worker(attempt) and reader.matching_fields(attempt, {
                'id': run['id'], 'run_attempt': number, 'head_sha': run['head_sha'], 'status': 'completed'}),
                'Different or nonterminal original attempt')
            jobs = list(status.pages(get, path + '/jobs', 'jobs'))
            names = set()
            for job in jobs:
                ident = status.row_id(job)
                require(job['name'] in {'request', 'worker', 'result', 'acknowledge', 'continuation'}
                        and job['name'] not in names and reader.matching_fields(job, {
                            'run_id': run['id'], 'run_attempt': number, 'head_sha': run['head_sha'],
                            'status': 'completed',
                            'check_run_url': f'https://api.github.com/repos/{pw.REPO}/check-runs/{ident}'}),
                        'Different or nonterminal original job')
                names.add(job['name'])
                if job['name'] != 'worker' or job['conclusion'] == 'skipped':
                    continue
                log = rows(read_log(ident))
                proofs = notices(step_rows(log, job, PREFLIGHT), remote.INVOCATION_MARKER)
                require(len(proofs) == 1, 'Unknown original worker invocation')
                invoked, = proofs
                origin_attempt = remote.public_id(invoked['trigger_attempt'])
                expected = {'format': 'pw-request-invocation/v1', 'repository_id': repo_id,
                            'ref': binding['ref'], 'commit': binding['commit'], 'execution': run['head_sha'],
                            'trigger': trigger['id'], 'trigger_attempt': origin_attempt,
                            'worker': run['id'], 'worker_attempt': number}
                require(invoked == expected and origin_attempt <= trigger['run_attempt'], 'Foreign original invocation')
                covered.add(origin_attempt)
                outcome = classify_job(req, binding, run, job, expected, history, log, earlier_failure)
                checkpoint |= outcome == 'checkpoint-required'
                if outcome == 'stopped':
                    stops.append(ident)
                    earlier_failure = True
        require(status.glance(get(base)) == status.glance(run), 'Original worker changed while checking evidence')
    for number in range(1, trigger['run_attempt'] + 1):
        pushed = get(trigger_path + f'/attempts/{number}')
        require(push(pushed) and pushed['id'] == trigger['id'] and pushed['run_attempt'] == number
                and pushed['status'] == 'completed' and (pushed['conclusion'] != 'success' or number in covered),
                'An original push attempt has no checked worker')
    require(status.glance(get(trigger_path)) == status.glance(trigger), 'Original trigger changed while checking evidence')
    require(stops or checkpoint, 'No positive terminal preparation evidence')
    return 'checkpoint-required' if checkpoint else 'continuable'


def free_product(root, job):
    from . import production_remote_pr as prs, publish_git as git

    require(git.remote_head(root, 'refs/heads/' + prs.product_branch(job)) is None and prs.lookup(job) is None,
            'Product or PR slot is occupied')


def fresh(root, req, auth, snapshot, product):
    from . import production_recovery, publish_git as git

    job, expected = req['job'], req['expected']
    require(product is None, 'Product slot was occupied at preflight')
    free_product(root, job)
    raw = pw.remote_record(expected, job)
    require(io.checksum(raw) == req['record_sha256'], 'Original record bytes changed')
    record = pw.bound_record(raw, job)
    source = {}
    report = pw.observe(root, 'resume', job, expected, req['repository'], auth, publication_snapshot=source)
    require(source == snapshot and report['work_head'] == expected
            and git.remote_head(root, 'refs/heads/' + pw.job_branch(job)) is None,
            'Work, product, release or job claim changed during recovery')
    production_recovery.check_assets(record, source, job)


def admit(execution, auth, snapshot, product):
    from .production_remote_continuation import original_log

    binding = execution.recovery
    require(remote.git.remote_head(execution.root, binding['ref']) == binding['commit'],
            'Original request changed; read its current ref')
    state = attempt_history(execution.req, binding, execution.history, original_log)
    require(state == 'continuable', 'Use the original bound checkpoint and worker attempt')
    fresh(execution.root, execution.req, auth, snapshot, product)
    execution.check()
