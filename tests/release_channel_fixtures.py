"""Synthetic GitHub release and catalog-lease responses shared by tool tests."""
import copy
import urllib.parse

from tools.production_workspace import release_channel as channel


class MemoryGitHub(channel.GitHub):
    """Synthetic API only; records writes and supports lost upload responses."""
    def __init__(self, *, app=None):
        from tools.app_products import PW
        self.app = app or PW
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
        if route == '/actions/runs/9/attempts/1/jobs':
            return {'jobs': copy.deepcopy(self.jobs)}
        if route == '/git/ref/heads/main':
            return {'object': {'type': 'commit', 'sha': self.source}}
        if route.startswith('/git/ref/tags/'):
            sha = self.tags.get(route.rsplit('/', 1)[-1])
            return {'object': {'type': 'commit', 'sha': sha}} if sha else None
        if route.startswith('/releases/assets/'):
            return self.blobs[int(route.rsplit('/', 1)[-1])]
        if route == '/releases':
            if method == 'GET':
                start = 100 * (int(query['page'][0]) - 1)
                return copy.deepcopy(self.entries[start:start + 100])
            entry = {**value, 'id': len(self.entries) + 1, 'assets': [], 'html_url': 'https://github.com/synthetic/release'}
            self.entries.append(entry)
            return copy.deepcopy(entry)
        match = __import__('re').fullmatch(r'/releases/(\d+)(/assets)?', route)
        if match:
            entry = self.entries[int(match[1]) - 1]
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
                return b'{}'
            if method == 'PATCH':
                entry.update(value)
                self.tags[entry['tag_name']] = entry['target_commitish']
            return copy.deepcopy(entry)
        raise AssertionError((method, path))
