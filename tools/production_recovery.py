"""Rebind a published Step 5 delivery without repeating authoring or asset publication."""
from copy import deepcopy

from . import ci_production_plan as plans, production_git_workspace as ws
from . import production_remote_pr as prs, production_remote_reader as reader
from . import publish_git as git, work_publish as pw, work_refs
from .production_workspace.sources import GitSource
from .puzzle_production import catalog_integration, catalog_io as io, current_authoring as current
from .puzzle_production import current_delivery
from .puzzle_production.authoring_package import require

JOURNAL = 'pw-step5-recovery.json'


def predecessor_originals(api, req):
    def commit(oid):
        return api('git/commits/' + oid)
    options = req['input']
    origin = commit(options['origin_request'])
    require(len(origin['parents']) == 1, 'Expected one original invocation parent')
    return dict(origin=origin, origin_main=commit(origin['parents'][0]['sha']),
                work=commit(req['expected']), product=commit(options['product']))


def inspect(root, req, auth):
    from .production_remote import workflow
    expected, job, options = req['expected'], req['job'], req['input']
    identity = pw.api('')
    require(identity['id'] == reader.REPOSITORIES[req['repository']]
            and identity['full_name'] == req['repository'], 'Different recovery repository')
    report = pw.observe(root, 'publish', job, expected, req['repository'], auth)
    require(report['main'] == req['main'], 'Main advanced; bind a fresh recovery request')
    raw = pw.remote_record(expected, job)
    prior = pw.bound_record(raw, job)
    require(io.checksum(raw) == req['record_sha256'] and prior['operation'] == 'production'
            and prior['test_only'] is work_refs.FIXTURE and prior.get('qualification')
            and all(current.qualification.documented(row) for row in prior['qualification']['facts'].values()),
            'Expected the qualified published production record')
    original = predecessor_originals(pw.api, req)
    marker = reader.recovery_predecessor(req, prior, original)
    work = report['work_head']
    branch = 'refs/heads/' + prs.product_branch(job)
    head = git.remote_head(root, branch)
    slot = prs.lookup(job)
    pr = pw.api('pulls/' + str(slot['number'])) if slot else None
    merged = bool(pr and pr.get('merged'))
    replay = work != expected
    if replay:
        generation = reader.digest(req)
        published = pw.remote_record(work, job)
        record = pw.bound_record(published, job)
        product = record['integration']['commit']
        after = deepcopy(prior)
        after['integration']['commit'] = product
        product_commit = pw.api('git/commits/' + product)
        work_commit = pw.api('git/commits/' + work)
        require(current.encoded(after) == published and reader.owner(work_commit, work, expected) == generation
                and reader.owner(product_commit, product, req['main']) == generation
                and work_commit['message'] == product_commit['message']
                and reader.product_origin(product_commit, job) == (options['origin_request'], marker),
                'Different recovery successor')
    else:
        product = options['product']
        require(original['product']['parents'][0]['sha'] != req['main'] or merged,
                'Published product already uses this basis; continue the existing request')
    require(head == product or merged and head is None, 'Product ref changed outside recovery')
    if pr:
        reader.associated(req, pr, product, marker, merged=merged, repository_id=reader.REPOSITORIES[pw.REPO])
        require(options['pr'] == pr['number'] or replay and options['pr'] is None, 'Different expected PR slot')
    else:
        require(options['pr'] is None, 'Bound PR is missing')
    parent = expected if replay else original['work']['parents'][0]['sha']
    pw.verify_published_assets(root, job, parent, work, pw.remote_record(work, job))
    return {**report, 'request': reader.digest(req), 'record_sha256': req['record_sha256'],
            'tool_commit': req['tools'], 'product': product, 'marker': marker,
            'previous_base': original['product']['parents'][0]['sha'], 'pr': pr['number'] if pr else None,
            'merge_commit': pr['merge_commit_sha'] if merged else None,
            'worker': workflow('pw-remote.yml'), 'package_ci': workflow(prs.WORKFLOW)}


def product_diff(root, job, parent, product, *, initial=False):
    require(ws.git(root, 'show', '-s', '--format=%P', product) == parent, 'Different integration basis')
    def read(name, *, old=False, raw=False):
        data = git.git(root, 'show', (parent if old else product) + ':' + name)
        return data if raw else io.json_bytes(data, current.LIMIT * 8)
    plan = read(plans.PLAN_PATH)
    if initial and plan.get('format') == 'development-ci-plan/v1':
        # Older Step 5 writers supplied an issue plan. The delivery diff must
        # still satisfy today's closed production path and projection checks.
        plan = plans.package(job)
    plans.validate(plan, plans.changed_metadata(parent, product, root=root), prs.product_branch(job), read)


def recovery_message(req, report):
    return (f"Recover {req['job']} {req['input']['origin_request']} {report['marker']}\n\n"
            f"PW-Remote: {reader.digest(req)}")


def verify_candidates(data, req, report, record, work, head):
    expected, job = req['expected'], req['job']
    ws.check_commit(work)
    ws.check_commit(head)
    source = GitSource(data)
    message = recovery_message(req, report)
    name = current.path(job)
    require(ws.git(data, 'show', '-s', '--format=%P', work) == expected
            and all(ws.git(data, 'show', '-s', '--format=%B', oid) == message for oid in (work, head))
            and plans.changed_metadata(expected, work, root=data) == {name: ('100644', '100644', 'M')},
            'Different candidate work, product or operation binding')
    product_diff(data, job, req['main'], head)
    require(current_delivery.same(current_delivery.from_source(source, head, job), record['integration']['result']),
            'Recovered delivery differs from Completion')
    after = deepcopy(record)
    after['integration']['commit'] = head
    require(source.read(work, name) == current.encoded(after), 'Recovery changed the approved record')


def candidates(data, target, req, report, record):
    expected, job = req['expected'], req['job']
    old = req['input']['product']
    source = GitSource(data)
    product_diff(data, job, report['previous_base'], old, initial=True)
    result = record['integration']['result']
    changes = catalog_integration.confirmed_registration(target, source, old, record, result)
    changes[plans.PLAN_PATH] = current.encoded(plans.package(job))
    message = recovery_message(req, report)
    head = pw.metadata_commit(data, req['main'], changes, message)
    after = deepcopy(record)
    after['integration']['commit'] = head
    work = pw.metadata_commit(data, expected, {current.path(job): current.encoded(after)}, message)
    return work, head


def execute(root, req, report, auth, check):
    job, expected, main = req['job'], req['expected'], req['main']
    base, db = ws.store_for(root, pw.REPO)
    old = req['input']['product']
    work, head = report['work_head'], report['product']
    git.git(db, 'fetch', '--no-tags', '--no-write-fetch-head', '--', git.REMOTE, main, expected, old, work, head)
    ws.git(db, 'merge-base', '--is-ancestor', report['previous_base'], main)
    source = GitSource(db)
    record = pw.bound_record(source.read(expected, current.path(job)), job)
    current.qualification._published(record)
    current.Checked(record, lambda name, limit: source.read(expected, name, limit))
    delivery = current_delivery.from_source(source, old, job)
    require(current_delivery.same(delivery, record['integration']['result']), 'Different confirmed product')
    if job in source.puzzle_ids(main):
        require(current_delivery.same(current_delivery.from_source(source, main, job), delivery),
                'Different delivery occupies the same ID on Main')
        merge = report['merge_commit']
        if merge:
            ws.git(db, 'merge-base', '--is-ancestor', merge, main)
            require(current_delivery.same(current_delivery.from_source(source, merge, job), delivery),
                    'Different merged delivery')
        check()
        return dict(status='integrated', main=main, head=head, work=work, pr=report['pr'], merge_commit=merge,
                    next='Verify the owning merged PR and existing retirement authority.')
    require(not report['merge_commit'], 'Merged PR delivery missing on Main')
    with ws.writer(base / 'administration.lock', wait=True), ws.writer(db / 'authoring-builder.lock', wait=True):
        data = io.safe(base, 'job-' + job)
        if data.exists():
            binding = ws.read_binding(data)
            require(binding and binding['role'] == 'job' and binding['job'] == job and binding['branch'] is None,
                    'Foreign job worktree')
            state = ws.gitdir(data)
            require(not (state / pw.JOURNAL).exists(), 'Resume the original private publication journal')
            local = ws.git(data, 'rev-parse', 'HEAD')
            require(local in (expected, work) or not ws.changes(data), 'Unsecured local job work')
            if local not in (expected, work):
                from .production_worktree_resume import resume
                resume(data, job, work, originals=False, check_refs=check)
        else:
            data = ws.open_tree(base, db, 'job-' + job, work, job, 'job')
        ws.check_work(data, job)
        local = ws.git(data, 'rev-parse', 'HEAD')
        require(io.read(data, current.path(job), current.LIMIT) == source.read(local, current.path(job)),
                'Local record contains unpublished work')
        state = ws.gitdir(data)
        intent = {'format': 'pw-recovery-journal-v1', 'request': reader.digest(req),
                  'expected': expected, 'previous_product': old, 'main': main}
        pending = io.read(state, JOURNAL, 8192, missing=True)
        if pending:
            saved = io.json_bytes(pending, 8192)
            reader.closed(saved, set(intent) | {'work', 'head'}, 'Unexpected recovery journal')
            require(reader.matching_fields(saved, intent), 'Resume the owning recovery request')
        lease_owner = dict(operation='publish', job=job, expected=expected, draft=intent['request'])
        pw.check_catalog_owner(data, lease_owner)
        if work == expected:
            # A detached integration view of Main shares the job's object store.
            # The user's existing product checkout and its index are never reset.
            target = ws.recovery_target(base, db, job, main)
            if pending:
                work, head = saved['work'], saved['head']
            else:
                work, head = candidates(data, target, req, report, record)
            verify_candidates(data, req, report, record, work, head)
            if not pending:
                current._atomic(state, JOURNAL, current.encoded({**intent, 'work': work, 'head': head}))
            with pw.catalog_writer(data, main, owner=lease_owner):
                check()
                fresh = inspect_locked(data, req, report)
                require(fresh == expected, 'Published predecessor changed under lease')
                git.publish_completion(data, job, work, expected, head, main, previous_product=old)
        elif pending:
            require((work, head) == (saved['work'], saved['head']), 'Different published recovery')
            if (state / pw.CATALOG_OWNER).exists():
                with pw.catalog_writer(data, main, owner=lease_owner):
                    check()
        if report['work_head'] != expected:
            verify_candidates(data, req, report, record, work, head)
        check()
        verified = inspect(root, req, auth)
        require((verified['work_head'], verified['product']) == (work, head), 'Recovery readback changed')
        from .production_worktree_resume import resume
        def recheck():
            check()
            require(git.remote_head(data, 'refs/heads/content/pw/' + job) == work and
                    git.remote_head(data, 'refs/heads/' + prs.product_branch(job)) == head,
                    'Recovery generation changed during local readback')
        resume(data, job, work, originals=False, check_refs=recheck)
        if (state / JOURNAL).exists():
            (state / JOURNAL).unlink()
    return dict(status='pr-bound' if verified['pr'] else 'pr-ready', head=head, work=work, pr=verified['pr'],
                draft_pr=prs.draft_metadata(req, report['marker']),
                published_record_sha256=io.checksum(pw.remote_record(work, job)),
                next='Read the current PR slot and collect fresh Package CI.')


def inspect_locked(root, req, report):
    """Recheck mutable inputs after acquisition without claiming our own lease again."""
    snapshot = {}
    observed = pw.observe(root, 'resume', req['job'], req['expected'], req['repository'], 'recovery',
                          publication_snapshot=snapshot)
    require(observed['main'] == req['main'] and observed['release_id'] == report['release_id']
            and observed['tag_anchor'] == report['tag_anchor']
            and git.remote_head(root, 'refs/heads/' + prs.product_branch(req['job'])) == req['input']['product'],
            'Recovery predecessor changed under lease')
    prior = pw.bound_record(pw.remote_record(req['expected'], req['job']), req['job'])
    expected_assets = {(r['asset']['asset_id'], 'original-' + r['sha256'], r['bytes'])
                       for r in current.references(prior) if 'asset' in r}
    require({tuple(a[:3]) for a in snapshot['release'][1]} == expected_assets and
            all(a[3] == 'uploaded' and a[4] == 'picross-original:work-prod-' + req['job']
                and a[5] in (None, 'sha256:' + a[1].removeprefix('original-')) for a in snapshot['release'][1]),
            'Published original generation changed')
    slot = prs.lookup(req['job'])
    require((slot['number'] if slot else None) == report['pr'], 'Product PR slot changed')
    if slot:
        reader.associated(req, pw.api('pulls/' + str(slot['number'])), req['input']['product'], report['marker'],
                          repository_id=reader.REPOSITORIES[pw.REPO])
    return observed['work_head']
