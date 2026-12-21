"""Synthetic GitHub release and catalog-lease responses shared by tool tests."""
import copy
import hashlib
import subprocess
import threading
import urllib.parse

from tools.production_workspace import release_channel as channel


class MemoryGitHub(channel.GitHub):
    """Synthetic API only; records writes and supports lost upload responses."""
    def __init__(self, *, app=None):
        from tools.app_products import PW
        self.app = app or PW
        self.token = 'synthetic-source-read'
        self.distribution = None
        self.source = 'a' * 40
        repo = {'id': channel.REPOSITORY_ID, 'full_name': channel.REPOSITORY}
        self.run = {'workflow_id': 8, 'path': '.github/workflows/ci-modular.yml', 'name': 'Package CI',
                    'event': 'push', 'head_branch': 'main', 'head_sha': self.source, 'status': 'completed',
                    'conclusion': 'success', 'repository': repo, 'head_repository': copy.deepcopy(repo), 'run_attempt': 1}
        self.jobs = [{'name': n, 'status': 'completed', 'conclusion': 'success'} for n in ('docs', 'ci-required')]
        self.entries, self.blobs, self.tags, self.writes = [], {}, {}, []
        self.catalog_owner = None
        self.fail_upload = None
        self.change_main_after_upload = False

    def request(self, path, *, method='GET', value=None, raw=None, binary=False, upload=False):
        path = path.removeprefix(channel.PREFIX)
        parts = urllib.parse.urlsplit(path)
        route = parts.path
        query = urllib.parse.parse_qs(parts.query)
        ref = 'heads/' + channel.release_catalog.LOCK_BRANCH
        if route == '/git/ref/' + ref:
            return {'object': {'sha': self.catalog_owner}} if self.catalog_owner else None
        if route == '/git/refs' and method == 'POST' and value['ref'] == 'refs/' + ref:
            if self.catalog_owner:
                raise channel.RefAlreadyExists('Catalog ref already exists')
            self.catalog_owner = value['sha']
            return {'ref': value['ref']}
        if route == '/git/refs/' + ref and method == 'DELETE':
            assert self.catalog_owner
            self.catalog_owner = None
            return None
        if route == '':
            return {'id': channel.REPOSITORY_ID, 'full_name': channel.REPOSITORY, 'private': False}
        if method != 'GET':
            self.writes.append((method, route))
        if route == '/environments/' + self.app.environment:
            return {'name': self.app.environment, 'deployment_branch_policy':
                    {'protected_branches': False, 'custom_branch_policies': True}}
        if route == '/environments/' + self.app.environment + '/deployment-branch-policies':
            return {'branch_policies': [{'name': 'main', 'type': 'branch'}]}
        if route == '/actions/workflows/ci-modular.yml':
            return {'id': 8}
        if route == '/actions/runs/9':
            return copy.deepcopy(self.run)
        if route == f"/actions/runs/9/attempts/{self.run['run_attempt']}/jobs":
            return {'jobs': copy.deepcopy(self.jobs)}
        if route == '/git/ref/heads/main':
            return {'object': {'type': 'commit', 'sha': self.source}}
        if route == '/git/matching-refs/tags/pg-':
            return [{'ref': 'refs/tags/' + tag, 'object': {'type': 'commit', 'sha': sha}}
                    for tag, sha in self.tags.items() if tag.startswith('pg-')]
        if route.startswith('/git/ref/tags/'):
            sha = self.tags.get(route.removeprefix('/git/ref/tags/'))
            return {'object': {'type': 'commit', 'sha': sha}} if sha else None
        if route.startswith('/releases/assets/'):
            return self.blobs[int(route.rsplit('/', 1)[-1])]
        if route == '/releases':
            if method == 'GET':
                start = 100 * (int(query['page'][0]) - 1)
                return copy.deepcopy(self.entries[start:start + 100])
            entry = {**value, 'id': len(self.entries) + 1, 'assets': [], 'published_at': None, 'html_url': 'https://github.com/synthetic/release'}
            self.entries.append(entry)
            return copy.deepcopy(entry)
        match = __import__('re').fullmatch(r'/releases/(\d+)(/assets)?', route)
        if match:
            entry = next((r for r in self.entries if r['id'] == int(match[1])), None)
            if entry is None:
                return None
            if match[2]:
                if method == 'GET':
                    return copy.deepcopy(entry['assets'])
                name = query['name'][0]
                asset_id = len(self.blobs) + 1
                self.blobs[asset_id] = raw
                entry['assets'].append({'id': asset_id, 'name': name, 'state': 'uploaded',
                                        'size': len(raw), 'digest': 'sha256:' + channel.digest(raw)})
                if self.change_main_after_upload:
                    self.source = 'b' * 40
                if self.fail_upload == name:
                    self.fail_upload = None
                    raise RuntimeError('synthetic lost upload response')
                return channel.canonical(entry['assets'][-1])
            if method == 'PATCH':
                entry.update(value)
                if value.get('draft') is False:
                    entry['published_at'] = '2026-01-01T00:00:00Z'
                self.tags[entry['tag_name']] = entry['target_commitish']
            return copy.deepcopy(entry)
        raise AssertionError((method, path))


class DistributionGitHub(MemoryGitHub):
    """Independent target inventory. API and Git writes share a stand-in origin."""
    def __init__(self, app, *, git_root=None):
        super().__init__(app=app)
        self.token = 'synthetic-' + app.key + '-contents'
        self.distribution = app.distribution
        self.repository_id = self.distribution.repository_id
        self.git_root = git_root
        self.commits = {}
        self.reservations = {}
        self.tree = self.git('rev-parse', 'HEAD^{tree}') if git_root else 'd' * 40
        self.lock = threading.Lock()
        self.journal = []
        self.failure = None

    def git(self, *args):
        return subprocess.check_output(
            ['git', '-c', 'user.email=synthetic@example.invalid', '-c', 'user.name=Distribution Test', *args],
            cwd=self.git_root, text=True, stderr=subprocess.PIPE).strip()

    def asset(self, row):
        raw = super().asset(row)
        name = row['name']
        if self.failure == ('DOWNLOAD', name):
            self.failure = None
            self.journal.append(('lost', 'DOWNLOAD', name))
            raise RuntimeError('Synthetic failed binary readback')
        return raw

    def request(self, path, *, method='GET', value=None, raw=None, binary=False, upload=False):
        prefix = channel.repository_prefix(self)
        assert path == prefix or path.startswith(prefix + '/'), (self.app.key, method, path)
        route = path.removeprefix(prefix)
        assert not route.startswith(('/actions/', '/environments/')), route
        with self.lock:
            result = self._request(route, method=method, value=value, raw=raw, binary=binary, upload=upload)
            if method != 'GET':
                self.journal.append((method, route, value if value is not None else channel.digest(raw) if raw else None))
                if self.failure == (method, route):
                    self.failure = None
                    self.journal.append(('lost', method, route))
                    raise RuntimeError('Synthetic lost mutation response')
            return result

    def _request(self, route, *, method, value, **options):
        anchor = self.distribution.anchor
        if not route:
            return {'full_name': self.distribution.repository, 'id': self.repository_id, 'private': False}
        if route.startswith('/releases?') and method == 'GET' and self.token is None:
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(route).query)
            start = 100 * (int(query['page'][0]) - 1)
            visible = [row for row in self.entries if not row['draft']]
            return copy.deepcopy(visible[start:start + 100])
        if route.startswith('/git/matching-refs/') and method == 'GET':
            namespace = 'refs/' + route.removeprefix('/git/matching-refs/')
            assert namespace in ('refs/tags/', channel.RESERVATION_PREFIX)
            if not self.git_root:
                refs = self.tags if namespace == 'refs/tags/' else self.reservations
                return [{'ref': namespace + name, 'object': {'sha': sha, 'type': 'commit'}}
                        for name, sha in refs.items()]
            rows = self.git('for-each-ref', '--format=%(refname) %(objectname) %(objecttype)', namespace).splitlines()
            return [{'ref': ref, 'object': {'sha': sha, 'type': kind}}
                    for ref, sha, kind in (row.split() for row in rows)]
        if route.startswith('/git/ref/' + channel.RESERVATION_PREFIX.removeprefix('refs/')) and method == 'GET':
            ref = 'refs/' + route.removeprefix('/git/ref/')
            sha = self.reservations.get(ref.removeprefix(channel.RESERVATION_PREFIX))
            return {'ref': ref, 'object': {'sha': sha, 'type': 'commit'}} if sha else None
        if route.startswith('/git/commits/') and method == 'GET':
            sha = route.rsplit('/', 1)[-1]
            return {'sha': anchor, 'tree': {'sha': self.tree}, 'parents': []} if sha == anchor else self.commits.get(sha)
        if route == '/git/commits' and method == 'POST':
            assert value['parents'] == [anchor] and value['tree'] == self.tree
            sha = (self.git('commit-tree', self.tree, '-p', anchor, '-m', value['message']) if self.git_root
                   else hashlib.sha1(value['message'].encode()).hexdigest())
            commit = {'sha': sha, 'message': value['message'], 'tree': {'sha': self.tree}, 'parents': [{'sha': anchor}]}
            self.commits[sha] = commit
            return commit
        if route == '/git/refs' and method == 'POST':
            ref = value['ref']
            for namespace, refs in (('refs/tags/', self.tags), (channel.RESERVATION_PREFIX, self.reservations)):
                if ref.startswith(namespace):
                    assert value['sha'] == anchor
                    name = ref.removeprefix(namespace)
                    if name in refs:
                        raise channel.RefAlreadyExists('Existing distribution ref')
                    if self.git_root:
                        self.git('update-ref', ref, anchor, '0' * 40)
                    refs[name] = anchor
                    return {'ref': ref}
            if self.catalog_owner is None and self.git_root:
                self.git('update-ref', ref, value['sha'], '0' * 40)
        if route.startswith('/git/refs/') and method == 'DELETE' and self.git_root:
            self.git('update-ref', '-d', 'refs/' + route.removeprefix('/git/refs/'), self.catalog_owner)
        result = super().request(channel.PREFIX + route, method=method, value=value, **options)
        if route.startswith('/git/ref/') and method == 'GET' and result:
            result['ref'] = 'refs/' + route.removeprefix('/git/ref/')
            result['object']['type'] = 'commit'
        return result
