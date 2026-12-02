"""Branch-only Windows proof. The frozen launcher supplies the inspected product PYZ."""
import json
import os
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from uuid import uuid4

CHECKOUT = Path(sys.argv[1]).resolve()
OUTPUT = Path(sys.argv[2]).resolve()
# Only the synthetic fixture producer and test-only standard library are external.
# Frozen imports take precedence over every added search path.
sys.path.extend([str(CHECKOUT), *sys.argv[3:]])
from unittest.mock import patch
from tools import work_refs, work_publish as pw, publish_git as git
from tools.production_workspace import inbox_writer, final, final_writer as fw
from tools.puzzle_production import current_authoring as current, catalog_io as io
from tests.puzzle_production import test_current_authoring as fixtures
from tests.puzzle_production.current_fixtures import brief_job

JOB = 'pz-current'
ROLE = work_refs.external_assets()
CREDENTIAL = 'synthetic-offline'
FROZEN = getattr(sys, 'frozen', False)
GIT = fixtures.git


class Transport:
    """Closed Git/REST fixture. Work refs are real refs in a private bare repository."""
    def __init__(self, path, main, external):
        self.repo = path
        self.main = main
        self.role = ROLE if external else None
        self.release = None
        self.assets = {}
        self.protected_reads = 0
        self.build_oid = None
        self.origin_posts = 0
        self.tag = 'work-prod-' + JOB

    def git_io(self, root, *args, data=None, asset_origin=None):
        if asset_origin is not None:
            assert asset_origin == self.role == ROLE
            assert work_refs.asset_credential(ROLE) == CREDENTIAL
            assert args[:4] == ('ls-remote', '--refs', '--', 'https://github.com/' + ROLE.repository + '.git')
            ref = args[-1]
            assert ref in ('refs/heads/main', 'refs/tags/' + self.tag)
            exists = ref == 'refs/heads/main' or self.release is not None
            return (ROLE.anchor + '\t' + ref + '\n').encode() if exists else b''
        network = any(op in args for op in ('fetch', 'push', 'ls-remote'))
        local = [str(self.repo) if network and arg == git.REMOTE else arg for arg in args]
        if self.build_oid and args[0] in ('fetch', 'diff'):
            local = [self.main if arg == self.build_oid else arg for arg in local]
        if network:
            assert not any('://' in arg for arg in local)
        return subprocess.check_output(['git', '-C', str(root), *local], input=data, stderr=subprocess.PIPE)

    def metadata(self, origin):
        return dict(full_name=origin.repository if origin else pw.REPO,
                    id=origin.repository_id if origin else 1381196633,
                    private=False, permissions={'push': True})

    def request(self, path, method, *, value=None, data=None, upload=False, origin=None):
        assert pw.github_rest.publisher_token() == CREDENTIAL
        if origin:
            assert origin == self.role == ROLE and work_refs.asset_credential(origin) == CREDENTIAL
        if path == '':
            return self.metadata(origin)
        if path == 'git/ref/heads/main':
            return dict(ref='refs/heads/main', object=dict(type='commit', sha=self.main))
        if path == 'actions/permissions':
            self.protected_reads += 1
            return dict(enabled=True)
        if path == 'immutable-releases':
            return dict(enabled=False, enforced_by_owner=False)
        if path.startswith('git/commits/'):
            oid = path.split('/')[-1]
            if origin:
                assert oid == ROLE.anchor
                return dict(sha=oid)
            return dict(sha=oid, parents=[dict(sha=x) for x in GIT(self.repo, 'show', '-s', '--format=%P', oid).split()],
                        tree=dict(sha=GIT(self.repo, 'rev-parse', oid + '^{tree}')),
                        message=GIT(self.repo, 'show', '-s', '--format=%B', oid))
        if path == 'git/commits' and method == 'POST':
            assert not origin and value['parents'] == [self.main]
            self.origin_posts += 1
            oid = GIT(self.repo, 'commit-tree', value['tree'], '-p', self.main, '-m', value['message'])
            return dict(sha=oid)
        if path.startswith('pulls?'):
            return []
        if path.startswith('actions/workflows/'):
            return dict(id=8, state='active', path='.github/workflows/' + path.split('/')[-1])
        if path.startswith('releases?'):
            return [deepcopy(self.release)] if self.release and origin == self.role else []
        assert origin == self.role, (origin, path)
        if path == 'releases' and method == 'POST':
            assert self.release is None and value['tag_name'] == self.tag
            assert value['target_commitish'] == (ROLE.anchor if origin else self.main)
            if not origin:
                GIT(self.repo, 'update-ref', 'refs/tags/' + self.tag, self.main)
            self.release = dict(value, id=11, immutable=False, assets=[])
        elif path == 'releases/tags/' + self.tag and self.release is None:
            raise pw.github_rest.Failure('access', 'fixture 404', 404)
        elif path.startswith('releases/11/assets?') and upload:
            from urllib.parse import parse_qs
            name = parse_qs(path.partition('?')[2])['name'][0]
            aid = max(self.assets, default=100) + 1
            assert name == 'original-' + io.checksum(data)
            self.assets[aid] = data
            self.release['assets'].append(dict(id=aid, name=name, size=len(data), state='uploaded',
                                               label='picross-original:' + self.tag))
        elif path.startswith('releases/assets/') and method == 'DELETE':
            aid = int(path.rsplit('/', 1)[1])
            del self.assets[aid]
            self.release['assets'] = [row for row in self.release['assets'] if row['id'] != aid]
        elif path not in ('releases/11', 'releases/tags/' + self.tag):
            raise AssertionError((path, method))
        return deepcopy(self.release)

    def get(self, path, limit, *, binary=False, origin=None, anonymous=False):
        assert origin == self.role
        if path == '':
            result = self.metadata(origin)
        elif path == '/git/ref/tags/' + self.tag:
            result = dict(ref='refs/tags/' + self.tag, object=dict(type='commit', sha=ROLE.anchor))
        elif path.startswith('/releases/tags/' + self.tag):
            result = self.release
        elif binary:
            leaf = path.rsplit('/', 1)[1]
            asset, = [a for a in self.release['assets'] if leaf in (a['name'], str(a['id']))]
            return self.assets[asset['id']]
        else:
            raise AssertionError(path)
        return json.dumps(result).encode()


def exercise(external):
    case = fixtures.CurrentAuthoringTests()
    if FROZEN:
        # Generation of the input raster is a source-side fixture producer task.
        with patch.object(fixtures, 'make', return_value=OUTPUT.parent / 'input'):
            case.setUp()
    else:
        case.setUp()
    with ExitStack() as stack:
        stack.callback(case.doCleanups)
        state = case.work / 'state'
        state.mkdir()
        # Two data-only Git revisions represent the candidate and its synthetic main.
        for name in ('content/difficulty-method.json', 'game/data/background-capability.json'):
            target = case.root / name
            target.write_bytes((CHECKOUT / name).read_bytes())
        main = fixtures.commit(case.root, 'Synthetic main')
        bare = case.work / 'remote.git'
        subprocess.run(['git', 'clone', '-q', '--bare', str(case.root), str(bare)], check=True)
        server = Transport(bare, main, external)
        raw_record = lambda oid, job: fw.GitSource(bare).read(oid, current.path(job))
        stack.enter_context(patch.object(git, 'git', server.git_io))
        stack.enter_context(patch.object(pw, 'remote_record', raw_record))
        stack.enter_context(patch.object(git, 'CLEAN_MAIN', case.base))
        stack.enter_context(patch.object(pw, 'request', server.request))
        stack.enter_context(patch.object(pw.work_assets, 'get', server.get))
        # Historical tool/cutover OIDs map to the synthetic Git graph at its I/O boundary.
        original_git = fw.ws.git
        def historical(db, *args):
            if args[:3] == ('merge-base', '--is-ancestor', 'd63f0465263f072d3965e813a60bb806eb51872e'):
                args = (*args[:2], case.base, *args[3:])
            return original_git(db, *args)
        stack.enter_context(patch.object(fw.ws, 'git', historical))
        if FROZEN:
            from tools.production_workspace import runtime
            server.build_oid = runtime.build_id()
            assert server.build_oid == GIT(CHECKOUT, 'rev-parse', 'HEAD')
        writer = inbox_writer.Writer(state)
        writer.check_access()
        if not FROZEN:
            case.input = fixtures.make(case.work / 'method04', method='picross-difficulty-0.4')
        case.incoming = json.loads((case.input / 'manifest.json').read_bytes())
        case.job = current.upgrade(brief_job(JOB, main))
        case.job['test_only'] = False
        # The isolated admission window closes before the next import or FINAL.
        assert work_refs.EXTERNAL_NEW_JOBS is False
        with patch.object(work_refs, 'EXTERNAL_NEW_JOBS', external):
            case.job = current.new_draft(case.job)
            first_asset = case.asset('reveal-a', 'reveal')
            case.job.update(state='reveal_review', assets=[first_asset])
            order = dict(puzzle_id=JOB, phase='reveal', intent='offer', step='scan', request_id=str(uuid4()),
                         limits=case.job['budgets']['limits'], brief=case.job['brief'], test_only=False,
                         source=dict(main_commit=main, work_head=None, record_sha256=None))
            first = writer.publish(order, case.request(), case.sources, lambda: None)
        first_record = pw.bound_record(raw_record(first['head'], JOB), JOB)
        binding = dict(id=11, **ROLE.binding()) if external else dict(id=11, anchor=main)
        assert first_record['work_release'] == binding
        case.job = pw.local_record(first_record)
        case.job.pop('qualification', None)
        second_asset = case.asset('reveal-b', 'reveal')
        case.job['assets'].append(second_asset)
        request = case.request()
        request.update(expected=first['record_sha256'], files=[f for f in request['files'] if f['path'] == second_asset['file']['file']])
        order.update(step='scan', request_id=str(uuid4()), source=dict(main_commit=main, work_head=first['head'],
                                                                      record_sha256=first['record_sha256']))
        second = inbox_writer.Writer(state).publish(order, request, case.sources, lambda: None)
        assert GIT(bare, 'rev-parse', second['head'] + '^') == first['head']
        second_record = pw.bound_record(raw_record(second['head'], JOB), JOB)
        assert second_record['work_release'] == binding and second_record['assets'][0] == first_record['assets'][0]
        assert second_record['format'] == (current.findings.PUBLISHED_V4 if external else current.findings.PUBLISHED)
        for ref in current.references(second_record):
            assert io.checksum(pw.work_assets.read(ref, current.LIMIT)) == ref['sha256']
        # Prepare a qualified predecessor through the fixture's normal series of local builds.
        case.root = writer.bound_work(fw.ws.store_for(writer.root, pw.REPO)[1], order)
        pw.resume(case.root, JOB, second['head'])
        case.job = pw.local_record(second_record)
        approved = second['head']
        build_phase = case.publish
        def publish_phase():
            nonlocal approved
            build_phase()
            approved = pw.push_job(case.root, JOB, approved)
            pw.resume(case.root, JOB, approved)
        case.publish = publish_phase
        with pw.publisher_auth('env'):
            case.approved()
        raw = raw_record(approved, JOB)
        record = pw.bound_record(raw, JOB)
        assert record['work_release'] == binding
        service = SimpleNamespace(repository=SimpleNamespace(state=state))
        ctl = final.Final(service)
        op = fw.decision(JOB, record, main, approved, io.checksum(raw), 'none', 'draft', 'env', {})
        ctl.orders[JOB] = op
        ctl.save()

        class PowerLoss(Exception):
            pass

        def persisted():
            ctl.save()
            if op['origin']:
                raise PowerLoss()

        try:
            ctl.writer.advance(op, persisted)
        except PowerLoss:
            pass
        recovered = final.Final(service)
        saved = deepcopy(recovered.orders[JOB])
        assert saved['origin'] and saved['step'] == 'publish' and saved['product'] is None
        recovered.writer.advance(recovered.orders[JOB], recovered.save)
        done = final.Final(service).orders[JOB]
        assert done['step'] == 'pull' and done['origin'] == saved['origin'] and server.origin_posts == 1
        assert done['request'] == saved['request'] and done['execution'] == saved['execution']
        result = pw.bound_record(raw_record(done['work'], JOB), JOB)
        assert result['work_release'] == binding and result['state'] == 'registered'
        assert GIT(bare, 'rev-parse', 'refs/heads/content/integrate-' + JOB) == result['integration']['commit'] == done['product']
        assert GIT(bare, 'rev-parse', 'refs/heads/content/pw/' + JOB) == done['work']
        repository = ROLE.repository if external else pw.REPO
        release_row = dict(server.release, url='https://api.github.com/repos/' + repository + '/releases/11')
        tag_row = dict(url='https://api.github.com/repos/' + repository + '/git/refs/tags/' + server.tag)
        originals = dict(asset_repository=dict(full_name=repository, id=ROLE.repository_id)) if external else {}
        for generation in (first_record, second_record, record, result):
            assert fw.reader.asset_repository(generation, pw.REPO, originals, tag_row, release_row, binding['anchor']) == repository
        assert bool(server.protected_reads) == external
        return dict(independent_reader=repository, generations_checked=4,format=result['format'], binding=binding, protected_reads=server.protected_reads,
                    import_first=first, import_continued=second, continued_with_new_jobs=False,
                    final_predecessor=approved, persisted_origin=saved['origin'], resumed_origin=done['origin'],
                    origin_creations=server.origin_posts, final_step=done['step'], final_state=result['state'],
                    work=done['work'], product=done['product'])


env = dict(GH_TOKEN=CREDENTIAL, GITHUB_TOKEN='', GITHUB_ACTIONS='false', GIT_ALLOW_PROTOCOL='file',
           GIT_TERMINAL_PROMPT='0', GIT_AUTHOR_NAME='Fixture', GIT_COMMITTER_NAME='Fixture',
           GIT_AUTHOR_EMAIL='fixture@example.invalid', GIT_COMMITTER_EMAIL='fixture@example.invalid')
with patch.dict(os.environ, env):
    scenarios = [exercise(external) for external in (True, False)]
modules = [work_refs, pw, current, inbox_writer, final, fw, fw.remote, fw.reader, fw.preparation, pw.work_assets]
if FROZEN:
    for module in modules:
        assert Path(module.__file__).is_relative_to(sys._MEIPASS) and type(module.__loader__).__name__ == 'PyiFrozenLoader', module
OUTPUT.write_text(json.dumps(dict(frozen=FROZEN, scenarios=scenarios, modules=[m.__name__ for m in modules]), indent=2) + '\n', encoding='utf-8')
