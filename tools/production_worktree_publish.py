"""Recover the local half of a publication in its owned detached worktree."""
import os

from . import production_git_workspace as ws, publish_git as transport
from .production_workspace.sources import GitSource, check_commit
from .puzzle_production import catalog_io as io, current_authoring as current
from .puzzle_production.authoring_builder import write_new
from .puzzle_production.authoring_package import require
from .puzzle_production.contract import exact_keys

JOURNAL = 'pw-local-publish.json'
RECEIPT = 'pw-local-last-publish.json'


def previous_operation(root, job, expected):
    state = ws.gitdir(root)
    for filename in (JOURNAL, RECEIPT):
        raw = io.read(state, filename, 8192, missing=True)
        if raw:
            value = io.json_bytes(raw, 8192)
            if value['job'] == job and value['expected'] == expected and value['path'] == str(root):
                return value
            require(filename != JOURNAL, 'Resume the owning publish operation')
    return None


def abort_unpublished(root, job, expected, *, check_only):
    """Caller holds the managed job's authoring writer lock."""
    from . import work_publish as publisher
    from .production_worktree_resume import local_index

    check_commit(expected)
    owner = ws.read_binding(root)
    require(owner and owner['role'] == 'job' and owner['job'] == job and owner['branch'] is None,
            'Use the owned PW-LOCAL job worktree')
    state = ws.gitdir(root)
    require(io.external(ws.git(root, 'rev-parse', '--show-toplevel')) == root and
            io.external(ws.git(root, 'rev-parse', '--path-format=absolute', '--git-path', 'index')) == io.safe(state, 'index'),
            'Git worktree or index points outside the bound job')
    raw = io.read(state, JOURNAL, 8192, missing=True)
    require(raw is not None, 'No pending PW-LOCAL publication')
    value = exact_keys(io.json_bytes(raw, 8192),
                       {'path', 'job', 'expected', 'parent', 'draft', 'index', 'target', 'confirmed'})
    require(value['path'] == str(root) and value['job'] == job and value['expected'] == value['parent'] == expected,
            'Pending publication does not match the bound worktree and predecessor')
    require(value['target'] is None and value['confirmed'] is False,
            'Publication has a candidate or confirmation; resume the original transaction')
    name = current.path(job)

    def check_local():
        require(io.read(state, JOURNAL, 8192) == raw and ws.read_binding(root) == owner,
                'Local publication ownership changed')
        require(not publisher.pending_claim(state, job) and
                not io.safe(state, publisher.asset_journal_name(job)).exists(),
                'Private publication claim or asset journal remains; resume the original transaction')
        require(ws.git(root, 'rev-parse', '--abbrev-ref', 'HEAD') == 'HEAD' and
                ws.git(root, 'rev-parse', 'HEAD') == expected, 'Job HEAD differs from the detached predecessor')
        # Compare stage entries without write-tree, which can update the real index cache.
        local_index(root, expected, {}, {})
        draft = io.read(root, name, current.LIMIT)
        require(io.checksum(draft) == value['draft'] and
                io.file_hash(root, current.INDEX, 8 * current.LIMIT) == value['index'],
                'Local draft or authoring index changed since publication began')
        ws.check_work(root, job)
        return draft

    draft = current.validate(io.json_bytes(check_local(), current.LIMIT))
    require(draft['format'] not in current.PUBLISHED_FORMATS, 'Expected a local draft')
    for ref in current.references(draft):
        require(io.file_hash(root, ref['file'], ref['bytes']) == ref['sha256'],
                'Draft input differs from its bound bytes: ' + ref['file'])

    record = publisher.remote_record(expected, job)
    require(GitSource(root).read(expected, name, current.LIMIT) == record, 'Different pinned production record')
    published = publisher.bound_record(record, job)
    binding = published['work_release']
    origin = publisher.work_refs.asset_role(binding)
    require(publisher.work_refs.asset_role(draft.get('asset_origin')) == origin,
            'Draft and predecessor asset roles differ')
    if origin is not None:
        info = publisher.asset_api(origin, '')
        require(isinstance(info, dict) and info.get('full_name') == origin.repository and
                info.get('id') == origin.repository_id, 'Different asset repository identity')
    tag = 'work-prod-' + job
    tag_ref = 'refs/tags/' + tag
    work_ref = 'refs/heads/content/pw/' + job
    claim_ref = 'refs/heads/' + publisher.job_branch(job)

    def check_claims():
        require(transport.remote_head(root, claim_ref) is None and
                (origin is not None or transport.remote_head(root, 'refs/heads/' + publisher.release_catalog.LOCK_BRANCH) is None),
                'A remote publication claim is active; retry after it is resolved')

    def check_refs():
        require(transport.remote_head(root, work_ref) == expected, 'Remote work ref differs from the expected predecessor')
        require(publisher.asset_head(root, tag_ref, origin) == binding['anchor'], 'Remote work tag changed')

    check_claims()
    check_refs()
    release = publisher.owned_release(publisher.asset_api(origin, 'releases/' + str(binding['id'])), job)
    require(release.get('id') == binding['id'] and release.get('target_commitish') == binding['anchor'],
            'Bound work release generation changed')
    count = check_release_inventory(origin, release['id'], tag, published)
    check_refs()
    check_claims()
    check_local()
    if not check_only:
        io.safe(state, JOURNAL).unlink()
    return {'status': 'abortable' if check_only else 'aborted', 'job': job,
            'work_head': expected, 'release_id': release['id'], 'assets': count}


def check_release_inventory(origin, release_id, tag, published):
    """Compare every asset page, including starter uploads, with the published record."""
    from . import work_publish as publisher

    expected = {(r['asset']['asset_id'], 'original-' + r['sha256'], r['bytes'])
                for r in current.references(published) if 'asset' in r}
    require(len({key[0] for key in expected}) == len(expected), 'Conflicting asset bindings in published record')
    seen = set()
    # A GitHub release holds at most 1,000 assets. A full tenth page needs a final empty read.
    for page in range(1, 12):
        rows = publisher.asset_api(origin, f'releases/{release_id}/assets?per_page=100&page={page}')
        require(isinstance(rows, list) and len(rows) <= 100, 'Invalid release inventory page')
        for row in rows:
            require(isinstance(row, dict) and type(row.get('id')) is int and
                    isinstance(row.get('name'), str) and type(row.get('size')) is int,
                    'Invalid release asset metadata')
            key = row['id'], row['name'], row['size']
            require(key in expected and key not in seen and row.get('state') == 'uploaded' and
                    row.get('label') == 'picross-original:' + tag and
                    row.get('digest') in (None, 'sha256:' + row['name'].removeprefix('original-')),
                    'Release inventory has an extra, incomplete or changed asset; resume the original transaction')
            seen.add(key)
        if len(rows) < 100:
            require(seen == expected, 'Release inventory is missing a bound asset')
            return len(seen)
    raise ValueError('Release inventory has no terminating page')


def recover(root, job, expected, main, check_refs):
    """Complete only the already-pushed local publication owned by this job."""
    from . import work_publish as publisher
    state = ws.gitdir(root)
    value = io.json_bytes(io.read(state, JOURNAL, 8192), 8192)
    prior = value.get('expected')
    target = value.get('target')
    require(expected is not None and target is not None and previous_operation(root, job, prior) == value,
            'Own publication pending; retry its original publisher command and read back the work ref')
    check_commit(target)
    parent = check_commit(value['parent'])
    require(ws.git(root, 'show', '-s', '--format=%B', target) == 'Publish current ' + job and
            ws.git(root, 'show', '-s', '--format=%P', target) == parent and (prior is None or parent == prior),
            'Bound remote or Inbox publication pending; retry its original request')
    if target != expected:
        from .production_worktree_resume import published_history
        require(value['confirmed'], 'Unconfirmed publication pending; retry its original publisher command')
        published_history(root, job, target, expected)
    check_refs()
    with current.qualification.operation():
        operation = Publication(root, job, prior, main, target)
        if not operation.value['confirmed']:
            owner = {'operation': 'publish', 'job': job, 'expected': prior, 'draft': value['draft']}
            raw = operation.source.read(prior or target, current.path(job))
            binding = publisher.bound_record(raw, job)['work_release']
            if prior is None:
                origin = publisher.work_refs.asset_role(binding)
                binding = origin.binding() if origin else None
            with publisher.production_writer(root, main, owner, binding):
                check_refs()
                operation.verify()
                publisher.finish_pushed_request(operation, main, remote_request=False)
        check_refs()
        return operation.finish(target)


def checkpoint(step):
    """Interruption boundary for the managed publisher."""


class Publication:
    def __init__(self, root, job, expected, main, remote):
        self.root = root
        self.state = ws.gitdir(root)
        self.job = job
        self.name = current.path(job)
        self.expected = expected
        self.source = GitSource(root)
        require(ws.git(root, 'rev-parse', '--abbrev-ref', 'HEAD') == 'HEAD', 'Job worktree must remain detached')
        pending = io.read(self.state, JOURNAL, 8192, missing=True)
        raw = io.read(root, self.name, current.LIMIT)
        if pending:
            self.value = io.json_bytes(pending, 8192)
            require(self.value['job'] == job and self.value['expected'] == expected
                    and self.value['path'] == str(root), 'Resume the owning publish operation')
            check_commit(self.value['parent'])
            if self.target:
                check_commit(self.target)
            require(remote in (expected, self.target), 'Different remote publication; preserve the local operation')
        else:
            parent = expected or main
            ws.check_work(root, job)
            require(remote == expected and ws.git(root, 'rev-parse', 'HEAD') == parent
                    and ws.git(root, 'write-tree') == ws.git(root, 'rev-parse', parent + '^{tree}'),
                    'Stale worktree, Git index or expected remote SHA')
            self.value = {'path': str(root), 'job': job, 'expected': expected, 'parent': parent,
                          'draft': io.checksum(raw), 'index': io.file_hash(root, current.INDEX, 8 * current.LIMIT),
                          'target': None, 'confirmed': False}
            write_new(self.state / JOURNAL, current.encoded(self.value))
        self.verify()

    @property
    def target(self):
        return self.value['target']

    def verify(self):
        require(io.json_bytes(io.read(self.state, JOURNAL, 8192), 8192) == self.value,
                'Local publication journal changed')
        parent = self.value['parent']
        heads = {parent}
        drafts = {self.value['draft']}
        indices = {self.value['index']}
        if self.target:
            heads.add(self.target)
            drafts.add(io.checksum(self.source.read(self.target, self.name, current.LIMIT)))
            indices.add(io.checksum(self.source.read(self.target, current.INDEX, 8 * current.LIMIT)))
        # HEAD and the trees of the allowed heads from one read-only rev-parse.
        head, *trees = ws.git(self.root, 'rev-parse', 'HEAD', *(h + '^{tree}' for h in sorted(heads))).splitlines()
        require(head in heads and ws.git(self.root, 'write-tree') in trees, 'Foreign local HEAD or staged files')
        require(io.file_hash(self.root, self.name, current.LIMIT) in drafts and
                io.file_hash(self.root, current.INDEX, 8 * current.LIMIT) in indices,
                'Foreign local record or index during publication')
        ws.check_work(self.root, self.job, resumed=True)

    def save(self):
        current._atomic(self.state, JOURNAL, current.encoded(self.value))

    def bind(self, target):
        if self.target:
            require(ws.git(self.root, 'rev-parse', target + '^{tree}') ==
                    ws.git(self.root, 'rev-parse', self.target + '^{tree}'), 'Different publication candidate')
            return self.target
        self.verify()
        self.value['target'] = target
        self.save()
        return target

    def finish(self, target):
        require(self.target == target, 'Publication does not match the owned local transaction')
        self.value['confirmed'] = True
        self.save()
        checkpoint('readback')
        self.verify()
        root = self.root
        if ws.git(root, 'rev-parse', 'HEAD') != target:
            ws.git(root, 'update-ref', '--no-deref', 'HEAD', target, self.value['parent'])
        checkpoint('head')
        self.verify()
        entries = transport.git(root, 'ls-tree', '-z', target, '--', self.name, current.INDEX)
        require(len(entries.rstrip(b'\0').split(b'\0')) == 2, 'Missing published metadata')
        transport.git(root, 'update-index', '-z', '--index-info', data=entries)
        checkpoint('index')
        self.verify()
        for name, limit in ((self.name, current.LIMIT), (current.INDEX, 8 * current.LIMIT)):
            raw = self.source.read(target, name, limit)
            if io.read(root, name, limit) != raw:
                current._atomic(root, name, raw)
            require(io.read(root, name, limit) == raw, 'Published metadata readback differs')
            checkpoint('record' if name == self.name else 'authoring-index')
        require(ws.git(root, 'write-tree') == ws.git(root, 'rev-parse', target + '^{tree}'),
                'Local Git index differs from publication')
        require(io.read(self.state, JOURNAL, 8192) == current.encoded(self.value), 'Local owner changed')
        os.replace(self.state / JOURNAL, self.state / RECEIPT)
        return target
