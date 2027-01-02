"""One private local step 2 session. Only the isolated mirror supplies transports."""
import os
from pathlib import Path
from contextvars import ContextVar

from . import production_internal as core, production_remote as remote, production_offer as ops
from . import production_git_workspace as ws, work_publish as pw, publish_git as git
from .production_workspace.sources import GitSource, check_commit
from .puzzle_production import catalog_io as io, current_authoring as current, writer_wait
from .puzzle_production.authoring_builder import writer
from .puzzle_production.authoring_package import require, sha, uuid4_text
from .puzzle_production.catalog_integration import check_test_catalog
from .puzzle_production.contract import digest, exact_keys


_publishing = ContextVar('internal_publication', default=None)


def check_mirror(root):
    # No CLI switch, config or order can select these transports. All are
    # installed by the isolated test host before the first credential read.
    require(os.environ.get('GIT_ALLOW_PROTOCOL') == 'file'
            and git.REMOTE == str(root.parent / 'remote.git')
            and remote.TOOLS == root.parent / 'trusted'
            and root.name == 'run' and Path(git.REMOTE).is_dir()
            and all(getattr(fn, '__module__', None) != module.__name__ for module, fn in (
                (git, git.remote_head), (pw, pw.remote_record), (pw, pw.api), (pw, pw.asset_api), (pw, pw.asset_head), (pw, pw.upload),
                (current.work_assets, current.work_assets.get))), 'Internal offers require an isolated mirror')


def _receipt(db, job, session, pin):
    raw = io.read(db, current.offer_receipt(job), current.LIMIT)
    saved = io.json_bytes(raw, current.LIMIT)
    require(saved.pop('binding') == digest(saved) and saved['details']['session'] == session
            and saved['record_sha256'] == pin, 'Different private writer receipt')
    return saved


def verify_publication(data, publication, previous, draft):
    """Only the multi-step builder's exact completed result can cross this boundary."""
    check_mirror(data.parent.parent)
    intent = publication['internal']
    job = previous['puzzle_id']
    require(_publishing.get() == (data, digest(intent)), 'No active internal publication')
    pin = io.checksum(current.encoded(draft))
    saved = _receipt(ws.gitdir(data), job, intent['session'], pin)
    require(io.read(ws.gitdir(data), 'pw-remote-intent.json', 4096) == current.encoded(intent)
            and intent['id'] == publication['id'] and intent['draft_sha256'] == pin
            and intent['expected'] == ws.git(data, 'rev-parse', 'HEAD')
            and intent['published'] == io.checksum(current.encoded(previous))
            and intent['receipt'] == digest(saved), 'Unbound internal offer')
    before = pw.local_record(previous)
    # Each intermediate transition (including its selection revision) has
    # already passed check_transition in the builder. Do not collapse them
    # into a fictitious single revision or rewrite the consent binding.
    result = ops.offers.read_current(draft, lambda n, limit: io.read(data, n, limit))
    require(result.offer_result['ready'] and not draft['selected']['raster']
            and before['budgets']['limits'] == draft['budgets']['limits']
            and all(before[k] == draft[k] for k in ('selected', 'parameters', 'source_commit', 'asset_origin'))
            and before['offer']['commission'] == draft['offer']['commission'],
            'Expected the complete commissioned internal offer')


def _uploads(state, intent):
    # Pin a possible lost upload response by physical name before dispatch,
    # then bind its observed ID. Never adopt another same-name generation.
    path = 'internal-uploads.json'
    raw = io.read(state, path, current.LIMIT, missing=True)
    saved = io.json_bytes(raw, current.LIMIT) if raw else dict(intent=digest(intent), assets={})
    require(saved['intent'] == digest(intent), 'Different upload intent')
    assets = saved['assets']

    def bind(name, key):
        require(assets.get(name) in (None, key), 'Changed physical upload ID')
        assets[name] = key
        current._atomic(state, path, current.encoded(saved))

    return assets, bind


def _inventory(record, snapshot, draft=None, uploads=None):
    rows = snapshot['release'][1]
    expected = {r['asset']['asset_id']: r for r in current.references(record) if 'asset' in r}
    allowed = {'original-' + r['sha256']: r['bytes'] for r in current.references(draft)} if draft else {}
    require(len({row[0] for row in rows}) == len({row[1] for row in rows}) == len(rows),
            'Duplicate original identity')
    observed = {}
    for key, name, size, state, label, checksum in rows:
        if key in expected:
            ref = expected.pop(key)
            require((name, size, state) == ('original-' + ref['sha256'], ref['bytes'], 'uploaded')
                    and checksum in (None, 'sha256:' + ref['sha256']), 'Changed predecessor original')
        else:
            observed[name] = key
            require(name in allowed and uploads and name in uploads and uploads[name] in (None, key)
                    and label == 'picross-original:work-prod-' + record['puzzle_id']
                    and (state, size) in (('uploaded', allowed[name]), ('starter', 0)),
                    'Unexpected release asset')
    require(not expected, 'Missing predecessor original')
    require(all(key is None or observed.get(name) == key for name, key in (uploads or {}).items()),
            'Missing confirmed upload')


def _retry_state(area, identity):
    raw = io.read(area, 'stop.json', 4096, missing=True)
    if raw is None:
        return None
    saved = io.json_bytes(raw, 4096)
    require(saved['request'] == identity, 'Different stopped request')
    return saved


def _replay(data, order, originals, pin):
    job = order['puzzle_id']
    if originals is not None:
        core.check_originals(order, originals)
    require(not io.safe(data, f'content/authoring/{job}/.current-operation.json').exists(),
            'Interrupted private operation')
    receipt = _receipt(ws.gitdir(data), job, digest(order), pin)
    raw = io.read(data, current.path(job), current.LIMIT)
    return ops._reopen(order, raw, pin, lambda n, limit: io.read(data, n, limit)), receipt


def _advance(area, data, order, predecessor, originals, response, identity, retry, reserve):
    saved = _retry_state(area, identity)
    job = order['puzzle_id']
    if saved and 'result' not in saved:
        require(saved['response'] == digest(response), 'Different stopped input')
        if retry == saved.get('parent'):
            _replay(data, order, originals, saved['record_sha256'])
            return dict(need='technical-stop', retry=digest(saved), **saved)
        require(retry == digest(saved), 'Expected explicit retry binding')
    elif retry is not None:
        require(saved and saved['retry'] == retry and saved['response'] == digest(response),
                'No matching stopped sweep')
        # A consumed token can only read its own still-current result.
        checked, receipt = _replay(data, order, originals, saved['result'])
        require(digest(receipt) == saved['receipt'], 'Superseded retry result')
        return core._answer(checked, saved['result'], receipt['details'])
    try:
        answer = core._continue(order, predecessor, data, originals, None, response, reserve=reserve)
    except ops.raster_sweep.SweepStopped as exc:
        pin = io.file_hash(data, current.path(job), current.LIMIT)
        saved = dict(request=identity, response=digest(response), record_sha256=pin, reason=str(exc), parent=retry)
        current._atomic(area, 'stop.json', current.encoded(saved))
        return dict(need='technical-stop', retry=digest(saved), **saved)
    if retry is not None:
        pin = answer['record_sha256']
        receipt = _receipt(ws.gitdir(data), job, digest(order), pin)
        result = dict(request=identity, response=digest(response), retry=retry, result=pin, receipt=digest(receipt))
        current._atomic(area, 'stop.json', current.encoded(result))
    return answer


def _reservation(db, data, req, identity):
    # The caller holds the job lock. Only the UUID can race across jobs.
    markers = ['internal-' + digest(key) for key in (req['request_id'], (req['job'], req['expected']))]

    def check():
        for name in markers:
            value = io.read(db, name, 64, missing=True)
            if value is not None:
                require(value == identity.encode(), 'Conflicting private request')
                require(data.exists(), 'Missing private worktree')

    def reserve():
        with writer(io.safe(db, markers[0] + '.lock'), wait=True):
            check()
            # Claim the UUID first. An interruption leaves a complete,
            # replayable owner and never fences the losing predecessor.
            for name in markers:
                if io.read(db, name, 64, missing=True) is None:
                    current._atomic(db, name, identity.encode())

    check()
    return markers, reserve


def _workspace(root, db, area, data, req, identity, raw, work, originals, response):
    job, expected, main = req['job'], req['expected'], req['main']
    markers, reserve = _reservation(db, data, req, identity)
    require(remote.local_request_root(root, area, identity, create=work == expected) == root,
            'Shared local request required')
    saved = io.read(area, 'order.json', 4 * current.LIMIT, missing=True)
    if saved is None:
        require(work == expected and not data.exists() and response is None and originals is not None,
                'Start with both original templates')
        current._atomic(area, 'order.json', current.encoded(req))
    else:
        require(saved == current.encoded(req), 'Changed internal request')
    if not data.exists():
        require(work == expected, 'Missing original local workspace')
        ws.prepare(root, job, main, main, expected, request_area=area)
    binding = ws.read_binding(data)
    require(binding and binding['role'] == 'job' and binding['job'] == job
            and binding['store'] == str(db) and GitSource(data).read(expected, current.path(job)) == raw,
            'Different local workspace or predecessor')
    state = ws.gitdir(data)
    if (state / current.offer_receipt(job)).exists() or (state / (current.offer_receipt(job) + '.pending')).exists():
        require(all(io.read(db, name, 64) == identity.encode() for name in markers),
                'Missing local operation binding')
    return state, reserve


def execute(root, request, *, originals=None, response=None, retry=None):
    """Use regular v5 data in an isolated PW-LOCAL mirror. No remote wire."""
    root = io.external(root)
    check_mirror(root)
    check_test_catalog(remote.TOOLS)
    req = io.json_bytes(current.encoded(request), 4 * current.LIMIT)
    exact_keys(req, {'job', 'main', 'expected', 'record_sha256', 'request_id', 'raster_flow',
                     'images', 'templates', 'extra', 'image_corrections'})
    job, main, expected = req['job'], req['main'], req['expected']
    current.path(job)
    check_commit(main)
    check_commit(expected)
    sha(req['record_sha256'])
    uuid4_text(req['request_id'])
    require(req['raster_flow'] == current.NEW_RASTER_FLOW == current.OFFER_FLOW
            and not pw.work_refs.FIXTURE, 'Expected current v2 tools')
    identity = digest(req)
    area = io.safe(root, 'pw-' + identity[:16])
    data = io.safe(area, 'job-' + job)
    _, db = ws.store_for(root, pw.REPO)

    def check():
        check_mirror(root)
        require(ws.git(remote.TOOLS, 'rev-parse', 'HEAD') == main and not ws.changes(remote.TOOLS)
                and git.remote_head(db, 'refs/heads/main') == main, 'Stale internal tools or main')

    with (pw.publisher_auth('env', 'synthetic-token'), current.qualification.operation(),
          writer_wait.observe(check=check, timings={}), ws.job_writer(db, job),
          pw.request_reads(data, expected, req['record_sha256'], {})):
        check()
        snapshot = {}
        report = pw.observe(root, 'publish', job, expected, pw.REPO, 'env', publication_snapshot=snapshot)
        work = report['work_head']
        raw = pw.pinned_record(expected, job)
        previous = pw.bound_record(raw, job)
        require(io.checksum(raw) == req['record_sha256'] and report['main'] == main
                and previous['format'] == current.findings.PUBLISHED_V5 and not previous['test_only']
                and previous.get('raster_flow') == current.OFFER_FLOW
                and pw.work_refs.asset_role(previous['work_release']) == pw.work_refs.external_assets(),
                'Different original offer or origin')
        predecessor = current.encoded(pw.local_record(previous))
        order = {k: req[k] for k in ('request_id', 'raster_flow', 'images', 'templates', 'extra', 'image_corrections')}
        order.update(test_only=False, puzzle_id=job, source=dict(main_commit=previous['source_commit'],
                     record_sha256=io.checksum(predecessor), published_sha256=None))
        if work != expected:
            require(remote.owner(work, parent=expected) == identity, 'Foreign work successor')
        if retry is not None:
            require(data.exists(), 'No matching stopped sweep')
        state, reserve = _workspace(root, db, area, data, req, identity, raw, work, originals, response)
        prior = pw.previous_operation(data, job, expected)
        intent_raw = io.read(state, 'pw-remote-intent.json', 4096, missing=True)
        lease = git.remote_head(db, 'refs/heads/' + pw.job_branch(job))
        require(not lease or prior and pw.pending_claim(state, job), 'Unresolved publication lease')
        base = dict(id=identity, main=main, product=None, expected=expected,
                    published=req['record_sha256'], session=digest(order))
        if intent_raw is None:
            require(work == expected and not prior and ws.git(data, 'rev-parse', 'HEAD') == expected,
                    'Missing publication intent')
            _inventory(previous, snapshot)
            if io.read(data, current.path(job), current.LIMIT) == raw:
                pw.resume(data, job, expected, token='synthetic-token')
            answer = _advance(area, data, order, predecessor, originals, response, identity, retry, reserve)
            check()
            require(git.remote_head(db, 'refs/heads/content/pw/' + job) == expected, 'Concurrent work change')
            if answer['need'] != 'ready':
                return dict(answer, status='private', request=identity, expected=expected,
                            published_sha256=req['record_sha256'])
            pin = answer['record_sha256']
            receipt = _receipt(state, job, base['session'], pin)
            intent = dict(base, draft_sha256=pin, receipt=digest(receipt))
            current._atomic(state, 'pw-remote-intent.json', current.encoded(intent))
        else:
            if retry is not None:
                saved = _retry_state(area, identity)
                require(saved and saved.get('retry') == retry and saved['response'] == digest(response)
                        and work != expected and not (state / pw.JOURNAL).exists(),
                        'Retry cannot advance publication')
            intent = io.json_bytes(intent_raw, 4096)
            require(intent == dict(base, draft_sha256=intent['draft_sha256'], receipt=intent['receipt']),
                    'Different publication intent')
            receipt = _receipt(state, job, base['session'], intent['draft_sha256'])
            require(intent['receipt'] == digest(receipt)
                    and (response is None or response in receipt['details']['responses']),
                    'Changed response after completion')
            if originals is not None:
                core.check_originals(order, originals)
        if work == expected or (state / pw.JOURNAL).exists():
            uploads, bind = _uploads(state, intent)
            if work == expected:
                draft = io.json_bytes(io.read(data, current.path(job), current.LIMIT), current.LIMIT)
                _inventory(previous, snapshot, draft if prior and
                           (state / pw.asset_journal_name(job)).exists() else None, uploads)
            else:
                _inventory(pw.bound_record(pw.pinned_record(work, job), job), snapshot)
            check()
            publication = dict(intent, internal=intent, recover_pushed=work != expected, bind_upload=bind,
                               release_sha256=digest(snapshot['release']))
            token = _publishing.set((data, digest(intent)))
            try:
                work = pw.push_job(data, job, expected, token='synthetic-token', remote_request=publication)
            finally:
                _publishing.reset(token)
        check()
        return _readback(root, data, job, expected, work, identity, intent)


def _readback(root, data, job, expected, work, identity, intent):
    confirmed = pw.previous_operation(data, job, expected)
    require(confirmed and confirmed['confirmed'] and confirmed['target'] == work
            and confirmed['draft'] == intent['draft_sha256']
            and remote.owner(work, parent=expected) == identity, 'Unconfirmed work successor')
    published = pw.pinned_record(work, job)
    record = pw.bound_record(published, job)
    require(io.checksum(current.encoded(pw.local_record(record))) == intent['draft_sha256'],
            'Published record differs from private offer')
    require(GitSource(data).read(work, current.path(job)) == published
            and ws.git(data, 'rev-parse', 'HEAD') == work, 'Different published Git bytes')
    pin = io.checksum(published)
    result = ops.inspect_saved(published, pin, lambda n, limit: GitSource(data).read(work, n, limit),
                               dict(status={}))
    pw.verify_published_assets(root, job, expected, work, published, local_request=True)
    require(result['offer']['ready'] and result['valid'] == result['shortlist']
            and result['valid'] and not result['selected']['raster'], 'Offer readback incomplete')
    require(git.remote_head(data, 'refs/heads/' + pw.job_branch(job)) is None,
            'Unresolved publication lease')
    result.update(status='published', need='ready', recommendation=result['valid'][0],
                  request=identity, expected=expected, work=work, published_sha256=pin,
                  record_sha256=intent['draft_sha256'])
    return result
