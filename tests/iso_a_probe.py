"""One-time ISO-A-T01/T02 diagnostic, retained through R01 only."""
from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import os

if __name__ == '__main__':
    os.environ['PICROSS_PW_REMOTE_TEST'] = '1'
    # The test runner is local to this process, even on Actions.
    os.environ.pop('GITHUB_ACTIONS', None)

from tools import production_remote as remote, production_remote_reader as reader
from tools import publish_git as git, work_publish as pw, work_refs
from tools.puzzle_production import current_authoring as current, github_rest, work_assets
from tools.test_production_remote import RemoteTests
from tests.puzzle_production.test_current_authoring import decide, git as local_git


def trace(event, **facts):
    print(json.dumps(dict(event=event, **facts), sort_keys=True), flush=True)


class TwoOrigins(unittest.TestCase):
    def setUp(self):
        self.case = c = RemoteTests()
        c.setUp()
        self.addCleanup(c.doCleanups)
        self.job = c.job
        workflow = c.f.root / reader.WORKFLOW_PATH
        workflow.parent.mkdir(parents=True, exist_ok=True)
        workflow.write_text('name: Synthetic Package CI\n', encoding='utf-8')
        local_git(c.f.root, 'add', reader.WORKFLOW_PATH)
        local_git(c.f.root, 'commit', '-qm', 'Fixture CI workflow')
        c.main = local_git(c.f.root, 'rev-parse', 'HEAD')
        local_git(c.f.root, 'push', str(c.repo), c.main + ':refs/heads/main')
        local_git(c.toolbox,'pull','--ff-only')
        c.f.job['source_commit'] = c.main
        seed = c.f.work / 'anchor'
        seed.mkdir()
        local_git(seed, 'init', '-qb', 'main')
        local_git(seed, 'commit', '--allow-empty', '-qm', 'Asset root')
        self.repo = c.f.work / 'assets.git'
        subprocess.run(['git', 'clone', '--bare', '-q', str(seed), str(self.repo)], check=True)
        self.origin = work_refs.AssetOrigin('synthetic/assets', 813, local_git(seed, 'rev-parse', 'HEAD'))
        self.enterContext(patch.object(work_refs, 'EXTERNAL_ASSETS', self.origin))
        self.enterContext(patch.object(reader, 'EXTERNAL_ASSET_ORIGIN',
                                     (self.origin.repository, self.origin.repository_id, self.origin.anchor)))
        self.enterContext(patch.object(work_refs, 'asset_credential', return_value='asset-fixture'))
        self.enterContext(patch.object(work_refs, 'fixture_job', lambda job: job == self.job))
        self.enterContext(patch.object(work_refs, 'FIXTURE', True))
        self.release = None
        self.bytes = {}
        self.sequence = 100
        self.tag = 'work-prod-' + self.job
        self.lost_upload = False
        self.lost_cleanup = False
        self.publish_pair = git.publish_completion
        self.original_git = git.git
        self.enterContext(patch.object(git, 'git', self.git))
        self.enterContext(patch.object(pw, 'api', self.work_api))
        # Restore the real publisher upload path. Only the network terminals
        # and the read-only raw download are backed by synthetic inventories.
        self.enterContext(patch.object(pw, 'upload', REAL_UPLOAD))
        self.enterContext(patch.object(pw, 'request', self.request))
        self.enterContext(patch.object(work_assets, 'get', self.read))
        c.fixture.repository.update(id=reader.REPOSITORIES[pw.REPO])
        self.foreign = b'work-origin-only'
        c.fixture.release = dict(id=11, tag_name=self.tag, target_commitish=c.main, assets=[
            dict(id=101, name='original-foreign', state='uploaded', size=len(self.foreign))])
        c.fixture.assets[101] = self.foreign
        self.game_inventory = deepcopy(c.fixture.release)
        local_git(c.repo, 'update-ref', 'refs/tags/' + self.tag, c.main)
        trace('initial', game=c.main, asset=self.origin.binding(), foreign=self.game_inventory)

    def git(self, root, *args, data=None, asset_origin=None):
        if asset_origin is not None:
            self.assertEqual(asset_origin, self.origin)
            url = 'https://github.com/' + self.origin.repository + '.git'
            self.assertIn(url, args)
            self.assertIn(args[0], ('ls-remote', 'push'))
            args = tuple(str(self.repo) if a == url else a for a in args)
        elif git.REMOTE in args:
            self.assertNotIn('refs/tags/' + self.tag, args, 'Asset tag requested from game')
        return self.original_git(root, *args, data=data)

    def work_api(self, path, method='GET', value=None):
        if path.startswith(('releases', 'immutable-releases', 'git/ref/tags')):
            raise AssertionError('Asset operation reached game: ' + path)
        row = self.case.api(path, method, value)
        if path == '' and isinstance(row, dict):
            row.update(id=reader.REPOSITORIES[pw.REPO], default_branch='main')
        if path.startswith('pulls/') and row:
            row['draft'] = True
            row['head']['sha'] = local_git(self.case.repo, 'rev-parse', 'refs/heads/' + row['head']['ref'])
            row['base']['sha'] = self.case.main
            for side in ('base', 'head'):
                row[side]['repo']['id'] = reader.REPOSITORIES[pw.REPO]
        return row

    def request(self, path, method, *, value=None, data=None, upload=False, origin=None):
        self.assertEqual(origin, self.origin)
        bits = urlsplit(path)
        key = bits.path
        if key == '':
            return {'id': origin.repository_id, 'full_name': origin.repository}
        if key == 'git/commits/' + origin.anchor:
            return {'sha': origin.anchor}
        if key == 'immutable-releases':
            return {'enabled': False}
        if key == 'releases/tags/' + self.tag:
            if self.release:
                return deepcopy(self.release)
            raise github_rest.Failure('access', 'Missing tag release', 404)
        if key == 'releases' and method == 'GET':
            return [deepcopy(self.release)] if self.release else []
        if key == 'releases' and method == 'POST':
            self.assertIsNone(self.release)
            self.assertEqual((value['tag_name'], value['target_commitish'], value['make_latest']),
                             (self.tag, origin.anchor, 'false'))
            local_git(self.repo, 'update-ref', 'refs/tags/' + self.tag, origin.anchor, '0' * 40)
            self.release = dict(value, id=11, assets=[], immutable=False,
                                url='https://api.github.com/repos/synthetic/assets/releases/11')
        elif key == 'git/ref/tags/' + self.tag:
            return dict(ref='refs/tags/' + self.tag, object=dict(type='commit', sha=local_git(self.repo,'rev-parse','refs/tags/'+self.tag)),
                        url='https://api.github.com/repos/synthetic/assets/git/refs/tags/' + self.tag)
        elif key == 'releases/11/assets' and method == 'GET':
            return deepcopy(self.release['assets'])
        elif key == 'releases/11' and self.release is None:
            raise github_rest.Failure('access', 'Missing bound release', 404)
        elif key == 'releases/11' and method == 'DELETE':
            self.release = None
            self.bytes.clear()
        elif key == 'releases/11/assets' and upload:
            self.sequence += 1
            query = parse_qs(bits.query)
            self.release['assets'].append(dict(id=self.sequence, size=len(data), state='uploaded',
                                               name=query['name'][0], label=query['label'][0]))
            self.bytes[self.sequence] = data
            if self.lost_upload:
                self.lost_upload = False
                raise ConnectionError('lost upload response')
        elif key.startswith('releases/assets/') and method == 'DELETE':
            identity = int(key.split('/')[-1])
            self.release['assets'] = [r for r in self.release['assets'] if r['id'] != identity]
            del self.bytes[identity]
            if self.lost_cleanup:
                self.lost_cleanup = False
                raise ConnectionError('lost cleanup response')
        elif key != 'releases/11':
            raise AssertionError('Unknown asset endpoint: ' + path)
        if method != 'GET':
            trace('asset mutation', method=method, path=key, hashes={i: sha256(b).hexdigest() for i,b in self.bytes.items()})
        return deepcopy(self.release)

    def read(self, path, limit, *, binary=False, origin=None):
        self.assertEqual(origin, self.origin)
        if path == '':
            return current.encoded(dict(id=origin.repository_id, full_name=origin.repository, private=False))
        if path.startswith('/git/ref/tags/'):
            ref = 'refs/tags/' + self.tag
            return current.encoded(dict(ref=ref, object=dict(type='commit', sha=local_git(self.repo,'rev-parse',ref))))
        if binary:
            name = path.split('/')[-1]
            row, = [a for a in self.release['assets'] if a['name'] == name]
            return self.bytes[row['id']]
        self.assertEqual(path.split('?')[0], '/releases/tags/' + self.tag)
        return current.encoded(self.release)

    def lost_pair(self,*args,**kwargs):
        self.publish_pair(*args,**kwargs)
        raise ConnectionError('Lost atomic pair response')

    def original_delivery(self, work):
        from datetime import datetime, timedelta, timezone
        from zipfile import ZipFile
        from tools import production_remote_delivery as delivery, production_remote_inspect as inspect
        c = self.case
        req = dict(c.req('inspect', work, {'items':[dict(role='reveal', candidate='offer')]}),format='pw-remote-v2')
        with pw.publisher_auth('env'):
            raw, record, release = inspect.bound(c.toolbox, req)
            ctx = delivery.context(req, c.main, 21, 1, 20, 1)
            staged = c.f.work / 'delivered'
            result = inspect.stage(req, record, ctx, staged, lambda ref: work_assets.read(ref,current.LIMIT),
                                   lambda: inspect.bound(c.toolbox,req))
        archive = c.f.work / 'delivered.zip'
        with ZipFile(archive,'w') as bundle:
            for path in staged.iterdir():
                bundle.write(path,path.name)
        now = datetime.now(timezone.utc)
        row = dict(id=29, name=result['artifact'], expired=False, created_at=now.isoformat(),
                   expires_at=(now+timedelta(days=1)).isoformat(), size_in_bytes=archive.stat().st_size,
                   digest='sha256:'+sha256(archive.read_bytes()).hexdigest(),
                   workflow_run=dict(id=21, head_sha=c.main, head_branch='main', repository_id=ctx['repository_id'],
                                     head_repository_id=ctx['repository_id']))
        manifest = delivery.verify_archive(archive,row,ctx,req,raw,artifact_id=29,now=now)
        self.assertEqual(manifest['format'],'pw-remote-delivery-v3')
        self.assertEqual(manifest['release'],record['work_release'])
        self.assertEqual((staged/'offer--reveal.png').read_bytes(), self.bytes[101])
        trace('original delivery', sha256=row['digest'], files=manifest['files'], release=manifest['release'])

    def continuation(self, request, report, invocation):
        from tools import production_remote_continuation as collector
        from tools.test_production_remote_reader import connector_observation, MAIN, HEAD, JOB, MERGE, INPUT, REQUEST, WORK
        c, job = self.case, self.job
        sample = connector_observation()
        work, head = report['work'], report['head']
        # Service metadata for the synthetic Actions runs uses the exact Git
        # objects produced above. Commit trees, contents and diff come from Git.
        merge = local_git(c.repo, 'commit-tree', local_git(c.repo,'rev-parse',head+'^{tree}'),
                          '-p',c.main,'-p',head,'-m','Synthetic CI test merge')
        tokens = {MAIN:c.main, HEAD:head, JOB:job, MERGE:merge, INPUT:request['expected'],
                  REQUEST:invocation, WORK:work}
        def translate(value):
            if isinstance(value, dict):
                return {k: translate(v) for k,v in value.items()}
            if isinstance(value, list):
                return [translate(v) for v in value]
            if isinstance(value, str):
                for k,v in tokens.items():
                    value = value.replace(k,v)
                return value.replace('PR 3 /', 'PR 2 /')
            return value
        evidence = translate(sample['step5_worker'])
        marker = remote.envelope(request,'execute')[0]
        evidence['trigger']['head_branch'] = marker
        for row in (evidence['run'], evidence['attempt']):
            row['display_title'] = 'PW remote ' + marker
        lines = []
        for line in evidence['log'].splitlines():
            stamp, body = line.split(' ',1)
            row = json.loads(body)
            row.update(request=reader.digest(request), record_sha256=request['record_sha256'])
            if 'published_record_sha256' in row:
                row.update(operation=request['operation'], status=report['status'],
                           published_record_sha256=report['published_record_sha256'])
            lines.append(stamp + ' ' + reader.canonical(row))
        ci = translate(sample['ci'])
        def api(path):
            exact = {'actions/runs/20':evidence['trigger'], 'actions/runs/21':evidence['run'],
                     'actions/runs/21/attempts/2':evidence['attempt'],
                     'actions/runs/21/attempts/2/jobs?per_page=100&page=1':evidence['jobs'][0],
                     'actions/workflows/ci-modular.yml':dict(id=19,path=reader.WORKFLOW_PATH,state='active')}
            if path in exact:
                return exact[path]
            if path.startswith('contents/'):
                name, oid = path[len('contents/'):].split('?ref=')
                raw = git.git(c.repo,'show',oid+':'+name)
                return dict(type='file', path=name, encoding='base64', content=b64encode(raw).decode(),
                            size=len(raw), sha=reader.blob_id(raw), url='https://api.github.com/repos/'+pw.REPO+'/'+path)
            if path.startswith('git/ref/'):
                ref = path.removeprefix('git/ref/')
                return dict(ref='refs/'+ref, object=dict(type='commit',sha=local_git(c.repo,'rev-parse','refs/'+ref)))
            if path.startswith('compare/'):
                rows = local_git(c.repo,'diff','--name-status',c.main,head).splitlines()
                return dict(base_commit=dict(sha=c.main), merge_base_commit=dict(sha=c.main), total_commits=1,
                            commits=[dict(sha=head)], files=[dict(filename=r.split('\t')[1],
                            status='added' if r[0]=='A' else 'modified') for r in rows])
            row = self.work_api(path)
            if path == 'pulls/2':
                row['merge_commit_sha'] = merge
            return row
        context, data = collector.collect(api, pw.REPO, c.main, job, 21, 2, source=(20,21),
                                          read_log=lambda _: '\n'.join(lines)+'\n')
        result = reader.evaluate_originals(data,context)
        self.assertEqual(result['work'],work)
        self.assertEqual(reader.continuation_format(data),'pw-remote-continuation-v4')
        if c.pr:
            result = reader.evaluate_originals(dict(data,ci=ci), dict(context,kind='ci'))
            self.assertEqual(result['ci']['status'],'checks-passed')
        for change in (dict(asset_repository=dict(id=814,full_name=self.origin.repository)),
                       dict(work_tag={**data['work_tag'], 'url':'https://api.github.com/repos/'+pw.REPO+'/git/refs/tags/'+self.tag})):
            with self.assertRaises(ValueError):
                reader.evaluate_originals({**data,**change},context)
        completion = data['completion_record']
        for field in ('decisions', 'budgets'):
            changed = pw.bound_record(c.read_record(work, job), job)
            if field == 'decisions':
                changed[field].pop()
            else:
                changed[field]['used']['raster_candidates'] += 1
            raw = current.encoded(changed)
            contents = dict(completion, size=len(raw), sha=reader.blob_id(raw),
                            content=b64encode(raw).decode())
            with self.assertRaisesRegex(ValueError, 'approved record'):
                reader.evaluate_originals(dict(data, completion_record=contents), context)
        trace('independent reader', result=result, originals_sha256=reader.digest(data))

    def test_transport(self):
        c, job = self.case, self.job
        f = c.f
        from tests.puzzle_production.current_fixtures import make
        f.input = make(f.work / 'current-method', identifier=job, method='picross-difficulty-0.4')
        f.incoming = json.loads((f.input / 'manifest.json').read_bytes())
        f.job = current.external_draft(current.upgrade(f.job))
        f.publish()
        first = pw.push_job(f.root, job, None)
        self.assertFalse(self.bytes)
        f.job.update(state='reveal_review', assets=[f.asset('offer', 'reveal')])
        from io import BytesIO
        from PIL import Image
        image = BytesIO()
        Image.new('RGBA', (16, 16), (90, 50, 70, 255)).save(image, format='PNG')
        f.job['assets'][0]['file'] = f.file('first.png', image.getvalue())
        f.publish()
        self.lost_upload = True
        with self.assertRaisesRegex(ConnectionError, 'lost upload'):
            pw.push_job(f.root, job, first)
        self.assertEqual(local_git(c.repo, 'rev-parse', 'refs/heads/content/pw/' + job), first)
        work = pw.push_job(f.root, job, first)
        record = pw.bound_record(c.read_record(work, job), job)
        self.assertEqual(len(self.bytes), 1)
        ref = record['assets'][0]['file']
        self.assertEqual(work_assets.read(ref, current.LIMIT), self.bytes[101])
        self.assertNotEqual(self.foreign, self.bytes[101])
        wrong_id = dict(record['work_release'], id=record['work_release']['id'] + 1)
        with self.assertRaises(ValueError):
            current.validate(dict(record, work_release=wrong_id))
        with patch.object(work_refs, 'EXTERNAL_ASSETS', None), self.assertRaises(ValueError):
            pw.push_job(f.root, job, work)
        self.assertEqual(local_git(c.repo, 'rev-parse', 'refs/heads/content/pw/' + job), work)
        trace('first original', work=work, game_id=101, game_sha256=sha256(self.foreign).hexdigest(),
              asset_id=101, asset_sha256=ref['sha256'])
        self.original_delivery(work)
        area = f.work / 'resume'
        area.mkdir()
        locations = remote.ws.prepare(area, job, c.main, c.main, work, originals=True)
        f.root = Path(locations['job'])
        f.job = json.loads((f.root / current.path(job)).read_bytes())
        self.assertEqual(f.job['asset_origin'], self.origin.binding())
        self.assertEqual((f.root / ref['file']).read_bytes(), self.bytes[101])
        local_build = f.publish
        def publish_offer():
            nonlocal work
            local_build()
            if self.lost_cleanup:
                with self.assertRaisesRegex(ConnectionError, 'lost cleanup'):
                    pw.push_job(f.root, job, work)
            work = pw.push_job(f.root, job, work)
            pw.resume(f.root, job, work)
            f.job = json.loads((f.root / current.path(job)).read_bytes())
        self.lost_cleanup = True
        f.publish = publish_offer
        f.raster_ready()
        f.job['selected']['raster'] = 'raster-a'
        decide(f.job, 'raster')
        f.job['state'] = 'background_review'
        f.publish()
        approved = work
        trace('generation', empty=first, approved=approved, refs=local_git(c.repo,'show-ref'))
        f.job['selected']['background'] = 'none'
        for scope in ('background', 'final', 'integration'):
            decide(f.job, scope)
        legacy = dict(f.job, format=current.findings.LOCAL)
        del legacy['asset_origin']
        for decision in f.job['decisions']:
            scope = decision['scope']
            self.assertEqual(current.binding(f.job, scope), current.binding(legacy, scope))
        req = dict(c.req('step5', approved, {'background':'none', 'decisions': f.job['decisions']}, issue=None),
                   format='pw-remote-v2')
        req['input']['decisions'] = [d for d in f.job['decisions'] if d['scope'] in ('background','final','integration')]
        invocation = remote.submit(c.toolbox, req, 'execute')['commit']
        # Resume the validated timeout checkpoint on a new worker. The
        # fixture intercepts only its two Actions endpoints and exact ZIP.
        game_api = c.api
        def game_read(path, *args):
            if path.startswith(('releases','git/ref/tags/')):
                raise AssertionError('Asset request reached checkpoint game adapter')
            return game_api(path,*args)
        with patch.object(c, 'api', side_effect=game_read):
            fresh, checkpoint, transferred = c.timeout_attempts(req)
            self.assertEqual(transferred['asset_origin'],self.origin.binding())
            with patch.object(git, 'publish_completion', side_effect=self.lost_pair), self.assertRaises(ConnectionError):
                c.execute(req,fresh,checkpoint=checkpoint)
        # The legacy helper installs two test patches on the case stack. The
        # synthetic Actions readback above is complete. Route subsequent game
        # reads through our strict adapter again.
        self.enterContext(patch.object(pw, 'api', self.work_api))
        replay_area = f.work / 'pair-readback-worker'
        replay_area.mkdir()
        report = c.execute(req, replay_area)
        product, completed = report['head'], report['work']
        trace('step5', work=completed, product=product, invocation=invocation)
        for i in range(2):
            c.main = local_git(c.repo, 'commit-tree', local_git(c.repo,'rev-parse', c.main+'^{tree}'),
                               '-p', c.main, '-m', 'Independent Main ' + str(i))
            local_git(c.repo, 'update-ref', 'refs/heads/main', c.main)
            local_git(c.toolbox, 'pull', '--ff-only')
            prior = pw.bound_record(c.read_record(completed,job),job)
            request = dict(c.req('recover-step5', completed, dict(origin_request=invocation, product=product,
                               pr=2 if c.pr else None), issue=None), format=reader.RECOVERY)
            recovery_invocation = remote.submit(c.toolbox,request,'execute')['commit']
            report = c.execute(request)
            product, completed = report['head'], report['work']
            after = pw.bound_record(c.read_record(completed,job),job)
            prior['integration']['commit'] = product
            self.assertEqual(after, prior)
            self.assertEqual(c.execute(request)['work'], completed)
            self.continuation(request, report, recovery_invocation)
            if not c.pr:
                with self.assertRaises(ConnectionError):
                    c.api('pulls', 'POST', report['draft_pr'])
            trace('pair recovery', work=completed, product=product, basis=c.main, origin=after['work_release'])
        local_git(c.repo, 'update-ref', 'refs/heads/main', product, c.main)
        local_git(c.toolbox, 'pull', '--ff-only')
        with patch.object(pw, 'delete_asset_tag', side_effect=ConnectionError('interrupted retirement')):
            with self.assertRaisesRegex(ConnectionError, 'interrupted retirement'):
                pw.finish(c.toolbox, job, completed)
        self.assertIsNone(self.release)
        self.assertEqual(local_git(c.repo, 'rev-parse', 'refs/heads/content/pw/' + job), completed)
        self.assertEqual(local_git(self.repo, 'rev-parse', 'refs/tags/' + self.tag), self.origin.anchor)
        self.assertEqual(pw.finish(c.toolbox, job, completed),'closed')
        self.assertEqual(c.fixture.release, self.game_inventory)
        self.assertEqual(c.fixture.assets, {101: self.foreign})
        self.assertEqual(local_git(c.repo,'rev-parse','refs/tags/'+self.tag), local_git(c.repo,'rev-parse',first+'^'))
        self.assertFalse(self.bytes)
        trace('retired', work_refs=local_git(c.repo, 'show-ref'), asset_refs=local_git(self.repo, 'show-ref'),
              foreign=self.game_inventory)


REAL_UPLOAD = pw.upload


if __name__ == '__main__':
    trace('runner', os=platform.platform(), head=local_git(Path.cwd(), 'rev-parse', 'HEAD'))
    unittest.main(defaultTest='TwoOrigins', verbosity=2)
