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
PUBLISH_B = '56285441895c8a9476f314c44eeff012c203dd74'
PUBLISH_ISSUE = 'https://github.com/venomenon328/picross/issues/1051'
B2_TOOLS = (PATH, 'tools/production_remote_basis.py', 'tools/production_workspace/inbox_writer.py')
B2_PATHS = frozenset({
    *B2_TOOLS, '.ci/package.json', 'docs/PROJECT_PROFILE.md', 'docs/README.md', 'docs/tools/PW_REMOTE.md',
    'tools/production_workspace/Picross-Start.cmd', 'tools/test_production_remote.py', 'tools/test_production_inbox.py',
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
    """Check the introduction of recovery and its optional, separately bound B2 update."""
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
            require(plan['package'] == 'PUBLISH-B' and plan['issue'] == PUBLISH_ISSUE,
                    'Different recovery transition package')
            history.introduced(oid, binding['main'])
            transition = oid
    history.introduced(binding['main'], execution)
    if transition is None:
        return history.compatible(req, execution, basis, protected)
    history.compatible(req, history.commit(transition)[1][0], history.commit(transition)[1][0], protected)
    classes = {'recovery-transition'}
    seen_b2 = False
    for first, last in ((transition, binding['main']), (binding['main'], execution), (execution, basis)):
        for oid in history.introduced(first, last):
            tree, parents = history.commit(oid)
            parent = parents[0]
            if history.member(parent, PATH) != history.member(oid, PATH):
                # Only a recovery submitted after B2 can cross this edge. Never switch tools mid-attempt.
                require(not seen_b2 and transition == PUBLISH_B and first == transition and len(parents) == 1,
                        'Unexpected recovery tool change')
                paths = set(history.changes(history.commit(parent)[0], tree))
                require(paths == B2_PATHS and not paths & protected, 'Unapproved B2 paths')
                plan = io.json_bytes(history.read(oid, '.ci/package.json', 16384), 16384)
                require(plan['package'] == 'PW-PUBLISH-B2' and plan['issue'] == PUBLISH_ISSUE,
                        'Different B2 package')
                history.introduced(transition, parent)
                for path in B2_TOOLS:
                    require(history.member(transition, path) == history.member(parent, path)
                            and history.member(oid, path) == history.member(binding['main'], path)
                            == history.member(execution, path) and history.member(oid, path) is not None,
                            'Different B2 tool revision')
                seen_b2 = True
                continue
            classes.update(history.classify(parents[0], oid, req, protected))
    return sorted(classes)


def original(req, binding, get):
    value, _ = remote.historical_request(binding['ref'], binding['commit'], get=get)
    require(value == {'mode': 'execute', 'request': req}, 'Different original execution envelope')


def terminal_marker(execution, stage):
    proof = execution.proof()
    return {'format': 'pw-remote-preparation-stop/v2', 'job': 'worker', 'state': 'before-computation',
            'reason': 'main-admission-ended', 'stage': stage, 'binding': proof,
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


def check_basis(history, req, invocation, basis, recovery):
    protected = history.request_paths(req)
    if recovery is not None:
        compatible(history, req, invocation['execution'], basis, recovery, protected)
    else:
        history.compatible(req, invocation['execution'], basis, protected)


def execution_rows(req, invocation, messages, history, *, recovery=None, preflight=True):
    require(notices(messages, remote.INVOCATION_MARKER) == [invocation], 'Missing or different worker invocation')
    phases = notices(messages, 'PW-Execution: ')
    require([p['phase'] for p in phases] == (['request', 'preflight'] if preflight else ['request']),
            'Unexpected worker phase sequence')
    previous = None
    for row in phases:
        exact_keys(row, {'phase', 'binding'})
        proof = row['binding']
        require(current.encoded(proof) == current.encoded(reader.execution_binding(
            req, invocation['ref'], invocation['commit'], invocation, proof['basis'], recovery=recovery)),
            'Different prior execution proof')
        check_basis(history, req, invocation, proof['basis'], recovery)
        if previous is not None:
            history.introduced(previous, proof['basis'])
        previous = proof['basis']
    return phases[-1]['binding']


def classify_job(req, binding, run, job, invokes, history, log, earlier_failure, *, recovery=None):
    steps = job['steps']
    outcomes = {s['name']: s['conclusion'] for s in steps}
    require(len(steps) == len(outcomes) and {reader.PUBLISH_STEP, UPLOAD, PAUSE} <= outcomes.keys(),
            'Incomplete prior worker steps')
    if outcomes[UPLOAD] == 'success':
        from .production_remote_checkpoint import timeout_artifact

        ctx = {'request': remote.digest(req), 'commit': binding['commit'], 'run': invokes['worker'],
               'main': req['main'], 'repository_id': invokes['repository_id'], 'operation': 'timeout',
               'attempt': invokes['worker_attempt'], 'tool_commit': invokes['execution']}
        timeout_artifact(history.get, ctx, next(s for s in steps if s['name'] == UPLOAD))
        return 'checkpoint-required'
    require(outcomes[UPLOAD] == outcomes[PAUSE] == 'skipped', 'Unresolved checkpoint transfer')
    if outcomes[reader.PUBLISH_STEP] == 'skipped':
        return 'skipped'
    require(outcomes[reader.PUBLISH_STEP] == 'failure' and reader.matching_fields(job, WORKER)
            and outcomes.get(PREFLIGHT) == 'success', 'Prior writer outcome unresolved')
    messages = step_rows(log, job, reader.PUBLISH_STEP)
    terminal = notices(messages, TERMINAL)
    if terminal:
        tool = invokes['execution']
        require(len(terminal) == 1 and history.member(tool, PATH) is not None
                and all(history.member(tool, path) == history.member(binding['main'], path)
                        for path in (PATH, 'tools/production_remote.py', 'tools/production_git_workspace.py',
                                     'tools/work_publish.py', '.github/workflows/pw-remote.yml')),
                'Conflicting terminal preparation evidence or different evidence producer')
        observed, = terminal
        version = observed['format']
        if version == 'pw-remote-preparation-stop/v1':
            require(recovery is None, 'Legacy terminal marker cannot bind a technical recovery')
            stage, stage_field = 'workspace', {}
        else:
            require(version == 'pw-remote-preparation-stop/v2' and observed['stage'] in ('preflight', 'workspace'),
                    'Unknown terminal preparation stage')
            stage = observed['stage']
            stage_field = {'stage': stage}
        proof = execution_rows(req, invokes, messages, history, recovery=recovery, preflight=stage == 'workspace')
        stopped_basis = observed['binding']['basis']
        expected = {**proof, 'basis': stopped_basis}
        require(current.encoded(observed) == current.encoded({
            'format': version, 'job': 'worker', 'state': 'before-computation',
            'reason': 'main-admission-ended', 'binding': expected,
            'envelope_digest': binding['ref'].rsplit('/', 1)[1], **stage_field,
        }), 'Invalid terminal preparation evidence')
        history.introduced(proof['basis'], stopped_basis)
        check_basis(history, req, invokes, stopped_basis, recovery)
        phases = [i for i, line in enumerate(messages) if line.startswith('##[notice]PW-Execution: ')]
        terminals = [i for i, line in enumerate(messages) if line.startswith('##[notice]' + TERMINAL)]
        exits = [i for i, line in enumerate(messages) if line == '##[error]Process completed with exit code 1.']
        require(len(exits) == 1 and phases[-1] < terminals[0] < exits[0], 'Worker did not end after terminal evidence')
        return 'stopped'

    proof = execution_rows(req, invokes, messages, history, recovery=recovery)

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
    preflight_proof = execution_rows(req, invokes, preflight, history)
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


def request_history(req, binding, history, read_log, pushes, runs, *, recovery=None, active=None):
    from . import production_remote_status as status

    get = history.get
    branch = remote.request_name(binding['ref'])
    repo_id = status.repository(get)
    push_id = status.workflow_id(get, remote.TRIGGER_WORKFLOW)
    worker_id = status.workflow_id(get, remote.WORKFLOW)

    def push(row):
        return status.is_run(row, repo_id, remote.TRIGGER_WORKFLOW, push_id, 'push', branch, sha=binding['commit'])

    def worker(row):
        return (row['display_title'] == 'PW remote ' + branch
                and status.is_run(row, repo_id, remote.WORKFLOW, worker_id, 'workflow_run', 'main'))

    require(len(pushes) == 1 and push(pushes[0]), 'Prior request push is incomplete or ambiguous')
    trigger, = pushes
    require(trigger['status'] == 'completed' and trigger['conclusion'] == 'success',
            'Prior request push is still running or unconfirmed')
    trigger_path = f'actions/runs/{trigger["id"]}'
    require(runs and all(worker(run) for run in runs), 'Prior worker history is incomplete or foreign')

    covered, stops, checkpoints = set(), False, []
    active_seen = False
    for run in runs:
        base = f'actions/runs/{run["id"]}'
        if active and run['id'] == active['worker']:
            require(run['status'] == 'in_progress' and run['run_attempt'] == active['worker_attempt']
                    and run['head_sha'] == active['execution'] and trigger['id'] == active['trigger'],
                    'Active recovery invocation differs from Actions')
            number = remote.public_id(active['trigger_attempt'])
            require(number <= trigger['run_attempt'], 'Different active recovery trigger')
            # The worker's own Checkpoint.previous gate owns earlier attempts of this same run.
            covered.add(number)
            active_seen = True
        else:
            require(run['status'] == 'completed', 'Prior recovery worker is still running or unconfirmed')
            earlier_failure = False
            for number in range(1, run['run_attempt'] + 1):
                path = base + f'/attempts/{number}'
                attempt = get(path)
                require(worker(attempt) and reader.matching_fields(attempt, {
                    'id': run['id'], 'run_attempt': number, 'head_sha': run['head_sha'], 'status': 'completed'}),
                    'Different or nonterminal prior worker attempt')
                jobs = list(status.pages(get, path + '/jobs', 'jobs'))
                names = set()
                for job in jobs:
                    ident = status.row_id(job)
                    require(job['name'] in {'request', 'worker', 'result', 'acknowledge', 'continuation'}
                            and job['name'] not in names and reader.matching_fields(job, {
                                'run_id': run['id'], 'run_attempt': number, 'head_sha': run['head_sha'],
                                'status': 'completed',
                                'check_run_url': f'https://api.github.com/repos/{pw.REPO}/check-runs/{ident}'}),
                            'Different or nonterminal prior job')
                    names.add(job['name'])
                    if job['name'] != 'worker' or job['conclusion'] == 'skipped':
                        continue
                    log = rows(read_log(ident))
                    proofs = notices(step_rows(log, job, PREFLIGHT), remote.INVOCATION_MARKER)
                    require(len(proofs) == 1, 'Unknown prior worker invocation')
                    invoked, = proofs
                    origin_attempt = remote.public_id(invoked['trigger_attempt'])
                    expected = {'format': 'pw-request-invocation/v1', 'repository_id': repo_id,
                                'ref': binding['ref'], 'commit': binding['commit'], 'execution': run['head_sha'],
                                'trigger': trigger['id'], 'trigger_attempt': origin_attempt,
                                'worker': run['id'], 'worker_attempt': number}
                    require(current.encoded(invoked) == current.encoded(expected)
                            and origin_attempt <= trigger['run_attempt'], 'Foreign prior invocation')
                    covered.add(origin_attempt)
                    outcome = classify_job(req, binding, run, job, expected, history, log, earlier_failure,
                                           recovery=recovery)
                    if outcome == 'checkpoint-required':
                        checkpoints.append({'ref': binding['ref'], 'commit': binding['commit'],
                                            'worker': run['id'], 'attempt': number})
                    if outcome == 'stopped':
                        stops = earlier_failure = True
        require(status.glance(get(base)) == status.glance(run), 'Prior worker changed while checking evidence')
    require(active is None or active_seen, 'Active recovery worker is not visible in Actions')
    for number in range(1, trigger['run_attempt'] + 1):
        pushed = get(trigger_path + f'/attempts/{number}')
        require(push(pushed) and pushed['id'] == trigger['id'] and pushed['run_attempt'] == number
                and pushed['status'] == 'completed'
                and (pushed['conclusion'] == 'success') == (number in covered),
                'A prior push attempt has no matching checked worker')
    require(status.glance(get(trigger_path)) == status.glance(trigger), 'Prior trigger changed while checking evidence')
    require(recovery is not None or stops or checkpoints, 'No positive terminal preparation evidence')
    return checkpoints


def continuation_history(req, binding, history, read_log, *, active=None):
    """Bind the original and every indexed technical successor, including acknowledged refs."""
    from . import production_remote_status as status

    get = history.get
    original(req, binding, get)
    prefix = binding['ref'].rsplit('/', 1)[0] + '/'
    push_id = status.workflow_id(get, remote.TRIGGER_WORKFLOW)
    worker_id = status.workflow_id(get, remote.WORKFLOW)
    sources, pushes, runs = {}, {}, {}

    def add(ref, commit):
        remote.request_name(ref)
        check_commit(commit)
        sources.setdefault(ref, set()).add(commit)

    add(binding['ref'], binding['commit'])
    for row in status.pages(get, 'git/matching-refs/' + prefix.removeprefix('refs/')):
        require(row['ref'].startswith(prefix) and row['object']['type'] == 'commit', 'Unbound request ref inventory')
        add(row['ref'], row['object']['sha'])
    for row in status.pages(get, f'actions/workflows/{push_id}/runs', 'workflow_runs'):
        ref = 'refs/heads/' + row['head_branch']
        if ref.startswith(prefix):
            add(ref, row['head_sha'])
            pushes.setdefault((ref, row['head_sha']), []).append(row)
    for row in status.pages(get, f'actions/workflows/{worker_id}/runs', 'workflow_runs'):
        title_prefix = 'PW remote ' + prefix.removeprefix('refs/heads/')
        if row['display_title'].startswith(title_prefix):
            ref = 'refs/heads/' + row['display_title'].removeprefix('PW remote ')
            remote.request_name(ref)
            require(ref in sources, 'Prior worker has no attributable request commit')
            runs.setdefault(ref, []).append(row)

    checkpoints = []
    active_found = False
    for ref, commits in sources.items():
        for commit in sorted(commits):
            if (ref, commit) == (binding['ref'], binding['commit']):
                req_binding, recovery = binding, None
            else:
                value, _ = remote.historical_request(ref, commit, get=get)
                recovery = value.get('recovery')
                if recovery is None or recovery['ref'] != binding['ref']:
                    continue
                require(recovery['commit'] == binding['commit'] and value['request'] == req,
                        'Technical successor has a different original commit')
                req_binding = {'ref': ref, 'commit': commit, 'main': recovery['main']}
            require(len(commits) == 1, 'Prior request ref has conflicting commit generations')
            current_worker = active if active and (ref, commit) == (active['ref'], active['commit']) else None
            if current_worker:
                require(recovery == binding, 'Active recovery is bound to another original')
                active_found = True
            checkpoints.extend(request_history(req, req_binding, history, read_log, pushes.get((ref, commit), []),
                                               runs.get(ref, []), recovery=recovery, active=current_worker))
    require(active is None or active_found, 'Active technical request is missing from the ref and Actions inventory')
    if checkpoints:
        return {'state': 'checkpoint-required', 'checkpoints': checkpoints}
    return {'state': 'continuable'}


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
    evidence = continuation_history(execution.req, binding, execution.history, original_log, active=execution.invocation)
    require(evidence['state'] == 'continuable', 'Use the original bound checkpoint and worker attempt')
    fresh(execution.root, execution.req, auth, snapshot, product)
    execution.check()
