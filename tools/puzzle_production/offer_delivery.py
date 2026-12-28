"""Bound, temporary v4 review. Never copied to the product tree."""
from . import catalog_io as io, current_authoring as current, integration_input as inputs, raster_offers
from .authoring_package import require
from .catalog_integration import check_test_catalog
from .contract import digest


def fixture(root, job):
    from tools import production_git_workspace as ws
    check_test_catalog(root)
    require(ws.read_binding(root) is None and ws.git(root, 'rev-parse', 'HEAD') == job['source_commit'],
            'Wrong synthetic main generation or production workspace')


def source(root, job, raw):
    fixture(root, job)
    require(job.get('raster_flow') == current.OFFER_FLOW and job['format'] == current.findings.LOCAL_V5
            and job['state'] == 'editorially_approved' and job['test_only'] is True
            and current.encoded(job) == raw, 'Expected approved synthetic source')
    return dict(job=job['puzzle_id'], work_commit=job['source_commit'],
                record_sha256=io.checksum(raw))


def review(job, checked, put):
    require(job['state'] == 'editorially_approved' and job['format'] == current.findings.LOCAL_V5,
            'Approved offer required')
    # Preserve the closed proof chain, even for corrected historical sweep bases.
    for ref in current.references(job):
        put('basis-' + ref['sha256'], checked.bound(ref, 64 * current.LIMIT))
    return job


def verify(incoming, quality):
    job = io.json_bytes(incoming.bound(quality['review'], current.LIMIT), current.LIMIT)
    raw = current.encoded(job)
    pin = incoming.json(inputs.PW_SOURCE, 4096)
    require(pin['job'] == job['puzzle_id'] and pin['record_sha256'] == io.checksum(raw), 'Different source')
    current.validate(job, synthetic=True)
    refs = {ref['file']: ref for ref in current.references(job)}
    def read(name, limit):
        return incoming.read('basis-' + refs[name]['sha256'], limit)
    checked = raster_offers.reopen_checked(raw, pin['record_sha256'], read)
    manifest, files = current.delivery_files(job, checked)
    require(digest(manifest) == digest(incoming.value) and
            all(incoming.read(name, len(data)) == data for name, data in files.items()), 'Different offer evidence')
    incoming.exceptions(quality['exceptions'], candidate=job['selected']['raster'])


def reopen(directory, root, key, raw):
    job = io.json_bytes(raw, current.LIMIT)
    pin = source(root, job, raw)
    require(pin['job'] == key, 'Wrong PW source')
    checked = raster_offers.reopen_checked(raw, pin['record_sha256'], lambda n, limit: io.read(root, n, limit))
    incoming = inputs.Input(directory, offer_source=current.encoded(pin))
    return attach(incoming, root, checked, pin)


def attach(incoming, root, checked, pin):
    from tools.production_git_workspace import git
    job = checked.job
    key = job['puzzle_id']
    common = git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir')
    def target(directory):
        require(io.safe(directory, '.git').exists()
                and git(directory, 'rev-parse', '--path-format=absolute', '--git-common-dir') == common,
                'Foreign synthetic repository')
        head = git(directory, 'rev-parse', 'HEAD')
        if head != job['source_commit']:
            product_pin(root, job, head)
    incoming.offer_target = target
    def recheck():
        require(source(root, job, io.read(root, current.path(key), current.LIMIT)) == pin, 'Stale offer source')
        checked.recheck()
    incoming.recheck_source = recheck
    incoming.recheck()
    return incoming


def product_ref(job):
    return 'refs/pw-synthetic/' + job['puzzle_id']


def dispatch(root, directory, checked, op, request):
    """Run inside the offer writer. Preserve the exact product on lost reply."""
    from tools import production_git_workspace as ws, work_publish
    from .catalog_integration import Registration
    from .contract import exact_keys
    key = checked.job['puzzle_id']
    name = current.path(key)
    require(checked.job['state'] == 'editorially_approved', 'Explicit integration order required')
    directory = io.external(directory)
    if op == 'export':
        exact_keys(request, set())
        if not directory.exists():
            current.prepare_input(root, name, directory, synthetic=True)
    else:
        exact_keys(request, {'manifest_sha256'})
    incoming = inputs.open_input(directory, pw_root=root, job_id=key)
    manifest = io.checksum(incoming.raw['manifest.json'])
    if op == 'export':
        return dict(manifest_sha256=manifest)
    require(manifest == request['manifest_sha256'], 'Different exported combination')
    operation = Registration(incoming)
    plan = operation.run(root)
    require(plan['status'] == 'planned', 'Expected first registration')
    if op == 'plan':
        return plan
    ref = product_ref(checked.job)
    def existing():
        return ws.git(root, 'for-each-ref', '--format=%(objectname)', ref)
    commit = existing()
    if not commit:
        def publish(files):
            incoming.recheck()
            head = work_publish.metadata_commit(root, checked.job['source_commit'], files,
                                                'Synthetic registration ' + manifest)
            incoming.recheck()
            ws.git(root, 'update-ref', ref, head, '0' * 40)
            current.checkpoint('product')
            return head
        commit = operation.run(root, apply=True, commit_files=publish)['commit']
    require(existing() == commit and ws.git(root, 'show', '-s', '--format=%s', commit) ==
            'Synthetic registration ' + manifest, 'Different registration request')
    incoming.recheck()
    return dict(commit=commit, manifest_sha256=manifest)


def product_pin(root, job, commit):
    from tools.production_git_workspace import git
    require(git(root, 'rev-parse', 'HEAD') == job['source_commit']
            and git(root, 'for-each-ref', '--format=%(objectname)', product_ref(job)) == commit,
            'Wrong product or main generation')


def complete(root, directory, checked, request):
    from tools.production_workspace.sources import LocalSource, check_commit, git
    from tools.work_publish import metadata_commit
    from .catalog_integration import Registration
    from .contract import exact_keys
    exact_keys(request, {'commit', 'manifest_sha256'})
    commit = request['commit']
    check_commit(commit)
    job = checked.job
    product_pin(root, job, commit)
    incoming = inputs.open_input(directory, pw_root=root, job_id=job['puzzle_id'])
    require(io.checksum(incoming.raw['manifest.json']) == request['manifest_sha256']
            and git(root, 'show', '-s', '--format=%P', commit).decode().strip() == job['source_commit'],
            'Stale product generation or export')
    source_tree = LocalSource(root)
    def compare(files):
        from . import puzzle_record
        # Replay RI with the original registration instant, never the retry time.
        key = job['puzzle_id']
        path = puzzle_record.path(key)
        expected = puzzle_record.decode(files[path], key)
        actual = puzzle_record.decode(source_tree.read(commit, path, current.LIMIT), key)
        require(actual['added']['provenance']['kind'] == 'registration', 'Wrong registration provenance')
        expected['added'] = actual['added']
        files[path] = puzzle_record.encode(expected)
        runtime = current.content.RUNTIME
        registry = io.json_bytes(files[runtime], current.content.RUNTIME_LIMIT)
        registry['entries'] = [puzzle_record.runtime_row(expected) if row['id'] == key else row
                               for row in registry['entries']]
        files[runtime] = current.content.encoded(registry)
        tree = metadata_commit(root, job['source_commit'], files, '', commit_tree=lambda tree: tree)
        require(tree == git(root, 'rev-parse', commit + '^{tree}').decode().strip(), 'Different product tree')
        return commit
    Registration(incoming).run(root, apply=True, commit_files=compare)
    after = current.completed_record(checked, source_tree, commit, incoming)
    source_tree.recheck()
    incoming.recheck()
    product_pin(root, job, commit)
    del after['qualification']
    return after
