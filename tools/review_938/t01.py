"""Owned REC-A-T01/T03 local scenario. Use real Git and synthetic asset transport."""
import json
import os
import platform
import subprocess
from copy import deepcopy
from pathlib import Path
import sys
from unittest.mock import patch

root = Path(os.environ.get('RECOVERY_SOURCE', Path(__file__).parent / '.work-938')).resolve()
sys.path.insert(0, str(root))
os.chdir(root)
from tools.test_production_remote import RemoteTests, RequestRefTests, fixtures, remote, git, pw, current
from tools import work_refs, production_remote_reader as reader
from tests.puzzle_production.current_fixtures import make, brief_job
from tools.puzzle_production import catalog_integration, catalog_profiles, catalog_added
from tools import production_worktree_resume, production_recovery


class Independent(fixtures.CurrentAuthoringTests):
    def file(self, name, raw):
        ref = super().file(name, raw)
        ref['file'] = ref['file'].replace('/pz-current/', '/pz-independent/')
        return ref

    def request(self):
        name = current.path('pz-independent')
        used = {r['file'] for r in current.references(self.job)}
        files = []
        for key, raw in self.payload.items():
            path = 'content/authoring/pz-independent/data/' + key
            if path in used:
                files.append(dict(path=path, source=key, bytes=len(raw), sha256=fixtures.io.checksum(raw)))
        return dict(format=current.REQUEST, record=deepcopy(self.job),
                    expected=fixtures.io.checksum(fixtures.io.read(self.root, name, current.LIMIT, missing=True)), files=files)

    def publish(self):
        fixtures.authoring_builder.build(self.request(), self.sources, self.work, self.root)
        self.job = json.loads((self.root/current.path('pz-independent')).read_bytes())

    def raster_ready(self):
        # Use the same synthetic authoring sequence with its own file assertions.
        self.job['assets'] = [self.asset('reveal-a','reveal')]
        self.job['state'] = 'reveal_review'
        self.publish()
        self.job['selected']['reveal'] = 'reveal-a'
        fixtures.decide(self.job, 'reveal')
        self.job['assets'].append(self.asset('motif-a', 'motif'))
        self.job['state'] = 'motif_review'
        self.publish()
        spec = dict(width=3, height=3, mode='mono', foreground_colors=1,
                    size_constraint='exact', foreground_color_constraint='exact')
        self.job['parameters'] = {'proposed':[spec], 'approved':[spec]}
        self.job['selected']['motif'] = 'motif-a'
        fixtures.decide(self.job, 'motif')
        self.job['state'] = 'raster_review'
        self.publish()
        definition = json.loads((self.input/'definition.json').read_bytes())
        raster = dict(id='raster-a', label='Independent synthetic raster', exceptions=[],
                      review=fixtures.judgment(current.CRITERIA['raster']),
                      preview=self.file('raster.png', current.raster_preview(definition,mode='mono')))
        for key in ('definition','proof','difficulty'):
            raster[key] = self.file(key+'.json', (self.input/self.incoming[key]['file']).read_bytes())
        self.job.update(state='raster_ready', rasters=[raster])
        self.publish()


def run(t):
    print('system', platform.platform(), 'source', fixtures.git(root, 'rev-parse', 'HEAD'), flush=True)
    f = t.f
    workspace = remote.ws
    job_b = workspace.prepare(t.area, t.job, t.main, t.main, None)
    job_a = workspace.prepare(t.area, 'pz-independent', t.main, t.main, None)
    assert job_a['store'] == job_b['store'] and job_a['job'] != job_b['job']
    print('worktrees', job_a['job'], job_b['job'], 'common', job_a['store'], 'base', t.main, flush=True)
    f.root = Path(job_b['job'])
    f.input = make(f.work/'qualified', method='picross-difficulty-0.4')
    f.incoming = json.loads((f.input/'manifest.json').read_bytes())
    f.job = current.upgrade(f.job)
    f.approved()
    initial = pw.push_job(f.root, t.job, None)
    request = dict(t.req('step5', initial, {'background': None, 'decisions': []}, issue=None), format='pw-remote-v2')
    submitted = remote.submit(t.toolbox, request, 'execute')
    published = t.execute(request)
    print('published', json.dumps(published), flush=True)
    before = pw.bound_record(t.read_record(published['work'], t.job), t.job)
    saved_release = t.fixture.release
    other = Independent()
    other.root, other.work = Path(job_a['job']), f.work/'independent'
    other.work.mkdir()
    other.sources = other.work/'sources'
    other.sources.mkdir()
    other.payload = {}
    other.input = make(other.work/'input', identifier='pz-independent', method='picross-difficulty-0.4')
    other.incoming = json.loads((other.input/'manifest.json').read_bytes())
    other.job = current.upgrade(brief_job('pz-independent', t.main))
    other.approved()
    t.fixture.release = None
    t.job = 'pz-independent'
    approved_a = pw.push_job(other.root, t.job, None)
    req_a = dict(t.req('step5', approved_a, {'background':None,'decisions':[]}, issue=None), format='pw-remote-v2')
    pub_a = t.execute(req_a)
    print('independent published', json.dumps(pub_a), flush=True)
    fixtures.git(t.toolbox, 'fetch', str(t.repo), pub_a['head'])
    fixtures.git(t.toolbox, 'merge', '--squash', 'FETCH_HEAD')
    fixtures.git(t.toolbox, 'commit', '-qm', 'Synthetic independent registration')
    t.main = fixtures.git(t.toolbox, 'rev-parse', 'HEAD')
    fixtures.git(t.toolbox, 'push', str(t.repo), t.main + ':refs/heads/main')
    t.job = 'pz-current'
    t.fixture.release = saved_release
    req = dict(t.req('recover-step5', published['work'], dict(origin_request=submitted['commit'],
                    product=published['head'], pr=None), issue=None), format=reader.RECOVERY)
    t.fixture.repository['id'] = reader.REPOSITORIES[pw.REPO]
    with (patch.object(work_refs, 'FIXTURE', True), patch.object(work_refs, 'TEST_JOB', t.job),
          patch.object(work_refs, 'TEST_ID', t.fixture.repository['id']),
          patch.object(catalog_profiles, 'render_profiles', side_effect=AssertionError('rederived profiles')),
          patch.object(catalog_added, 'registration', side_effect=AssertionError('reissued registration time'))):
        marker = f.root/'independent-local-note.txt'
        marker.write_bytes(b'unknown local work')
        with t.assertRaisesRegex(ValueError, 'Unsecured|Unknown staged'):
            t.execute(req)
        assert marker.read_bytes() == b'unknown local work'
        assert git.remote_head(f.root, 'refs/heads/content/pw/'+t.job) == published['work']
        marker.unlink()
        print('dirty worktree blocked, bytes and refs preserved', flush=True)
        real = git.git
        def lose(root, *args, **kwargs):
            output = real(root, *args, **kwargs)
            if '--atomic' in args and any('content/integrate-' in arg for arg in args):
                raise git.PushUnconfirmed('Synthetic transport disconnected after push')
            return output
        def crash(step):
            if step == 'head':
                raise InterruptedError('Injected loss after local head update')
        # First align B to its original published completion before exercising recovery.
        ws = remote.ws
        ws.prepare(t.area, t.job, t.main, t.main, published['work'])
        with (patch.object(git, 'git', side_effect=lose), patch.object(production_worktree_resume, 'checkpoint', side_effect=crash),
              t.assertRaisesRegex(InterruptedError, 'after local head')):
            t.execute(req)
        reached = t.execute(req)
        assert reached['status'] == 'pr-ready'
        after = pw.bound_record(t.read_record(reached['work'], t.job), t.job)
        assert after == {**before, 'integration': {**before['integration'], 'commit': reached['head']}}
        source = remote.ws.GitSource(t.repo)
        from tools.puzzle_production import current_delivery
        assert current_delivery.same(current_delivery.from_source(source, reached['head'], 'pz-independent'),
                                     current_delivery.from_source(source, t.main, 'pz-independent'))
        assert t.execute(req)['work'] == reached['work']
        print('recovered', json.dumps(reached), flush=True)
        print('before recovery', json.dumps(before['integration']), flush=True)
        print('after recovery', json.dumps(after['integration']), flush=True)
        print('work record decisions, qualification and budgets preserved', json.dumps(before['decisions']), flush=True)
        print('independent delivery', json.dumps(current_delivery.from_source(source, t.main, 'pz-independent')), flush=True)
        print('original and successor records match except integration.commit', flush=True)
        print('release generation', json.dumps(saved_release), flush=True)
        print('second job worktree still owned', workspace.read_binding(other.root)['job'], flush=True)
        def advance(label):
            fixtures.git(t.toolbox, 'commit', '--allow-empty', '-qm', label)
            t.main = fixtures.git(t.toolbox, 'rev-parse', 'HEAD')
            fixtures.git(t.toolbox, 'push', str(t.repo), t.main + ':refs/heads/main')
        def fresh(result, pr=None):
            return dict(t.req('recover-step5', result['work'], dict(origin_request=submitted['commit'],
                        product=result['head'], pr=pr), issue=None), format=reader.RECOVERY)
        advance('Another independent base change')
        with (patch.object(git, 'publish_completion', side_effect=InterruptedError('before double push')),
              t.assertRaisesRegex(InterruptedError, 'before double push')):
            t.execute(fresh(reached))
        advance('Main advances again before the interrupted push')
        latest = t.execute(fresh(reached))
        assert latest['work'] != reached['work'] and latest['head'] != reached['head']
        assert not (workspace.gitdir(f.root) / production_recovery.JOURNAL).exists()
        assert current_delivery.same(current_delivery.from_source(source, latest['head'], t.job),
                                     before['integration']['result'])
        fixtures.git(t.toolbox, 'fetch', str(t.repo), latest['head'])
        fixtures.git(t.toolbox, 'merge', '--squash', 'FETCH_HEAD')
        fixtures.git(t.toolbox, 'commit', '-qm', 'Confirmed synthetic integration of second job')
        t.main = fixtures.git(t.toolbox, 'rev-parse', 'HEAD')
        fixtures.git(t.toolbox, 'push', str(t.repo), t.main + ':refs/heads/main')
        assert t.execute(fresh(latest))['merge_commit'] is None
        merged_at = '2026-11-30T12:00:00Z'
        info = dict(full_name=pw.REPO, id=reader.REPOSITORIES[pw.REPO])
        t.pr = dict(number=2, state='closed', merged=True, merged_at=merged_at,
                    body=reader.marker(t.job,reader.digest(request)), merge_commit_sha=t.main,
                    head=dict(repo=info,ref=reader.product_branch(t.job),sha=latest['head']),
                    base=dict(repo=info,ref='main',sha=t.main))
        integrated = t.execute(fresh(latest, 2))
        assert integrated['status'] == 'integrated' and integrated['merge_commit'] == t.main
        assert git.remote_head(f.root, 'refs/heads/content/pw/'+t.job) == latest['work']
        print('repeat after new basis', json.dumps(latest), flush=True)
        print('verified merge with separate retirement', json.dumps(integrated), flush=True)


t = RemoteTests()
try:
    t.setUp()
    run(t)
    original_git = fixtures.git
    def trace(repo, *args):
        result = original_git(repo, *args)
        if args[0] in ('update-ref','rev-parse') and any('refs/heads/content/' in arg for arg in args):
            print('two-ref race fixture', *args, result, flush=True)
        return result
    with patch.object(fixtures, 'git', side_effect=trace):
        RequestRefTests().test_concurrent_product_create_rejects_both_atomic_ref_changes()
    print('both one-sided races rejected; exact two-ref readback after response loss', flush=True)
finally:
    t.doCleanups()
