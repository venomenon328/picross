"""Temporary ISO-C original. Run against the product checkout on Windows or Linux."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name('probe_source.py')))['verify']()

import argparse
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
import json
import multiprocessing as mp
import os
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from tools import work_publish as pw, work_refs
from tools.production_workspace import release_channel
from tools.puzzle_production import writer_wait, work_assets, github_rest
from tests.puzzle_production.current_fixtures import checkout, brief_job

git, ws, current = pw.transport, pw.workspace, pw.current
A, B = 'pz-isolation-c-a', 'pz-isolation-c-b'


def local(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *map(str, args)]).decode().strip()


def inventory(path):
    return dict((name, oid) for oid, name in (line.split() for line in local(path, 'show-ref').splitlines()))


def actor(mode, home, main, anchor, state, held, release):
    home = Path(home)
    work, assets = str(home / 'work.git'), str(home / 'assets.git')
    area = home / ('second-store' if mode in ('collide', 'stale', 'legacy') else 'store')
    area.mkdir(exist_ok=True)
    job = B if mode == 'B' else A
    external = work_refs.AssetOrigin('synthetic/assets', 813, anchor)
    real_git = git.git
    def mark(event, **fields):
        state.events.append(dict(process=os.getpid(), actor=mode, event=event, **fields))

    def backed_git(root, *args, asset_origin=None, **kw):
        if asset_origin:
            assert asset_origin == external
            assert 'https://github.com/synthetic/assets.git' in args
            args = [assets if arg == 'https://github.com/synthetic/assets.git' else arg for arg in args]
        assert not any(isinstance(v, str) and v.startswith('https://') for v in args)
        result = real_git(root, *args, **kw)
        if 'push' in args:
            mark('git-push', destination='assets' if asset_origin else 'work', refspec=args[-1])
        return result

    def work_api(path, method='GET', value=None):
        assert method == 'GET'
        if path == '':
            return dict(full_name=pw.REPO, id=pw.pr_reader.REPOSITORIES[pw.REPO], permissions={'push': True})
        if path == 'git/ref/heads/main':
            return dict(ref='refs/heads/main', object=dict(type='commit', sha=local(work, 'rev-parse', 'main')))
        if path.startswith('git/commits/'):
            oid = path.split('/')[-1]
            return dict(sha=oid, parents=[dict(sha=x) for x in local(work, 'show', '-s', '--format=%P', oid).split()],
                        message=local(work, 'show', '-s', '--format=%B', oid))
        if path.startswith('pulls?'):
            return []
        raise AssertionError('Off-scope game API: ' + path)

    def asset_api(origin, path, method='GET', value=None):
        assert origin == external and work_refs.asset_credential(origin) == 'synthetic-' + mode
        if path == '':
            return dict(full_name=external.repository, id=813, private=False, permissions={'push': True})
        if path == 'actions/permissions': return {'enabled': True}
        if path == 'git/commits/' + anchor: return {'sha': anchor}
        if path == 'immutable-releases': return {'enabled': False, 'enforced_by_owner': False}
        with state.lock:
            rows = dict(state.releases)
            if path.startswith('releases?'): return list(rows.values())
            if path == 'releases' and method == 'POST':
                tag = value['tag_name']
                assert tag not in rows
                row = dict(value, id=10 + len(rows), immutable=False, assets=[])
                state.releases[tag] = row
                local(assets, 'update-ref', 'refs/tags/' + tag, anchor, '0'*40)
                mark('release-created', tag=tag, generation=row['id'])
                return row
            if path.startswith('releases/tags/'):
                row = rows.get(path.split('/')[-1])
            elif path.startswith('releases/'):
                row = next((r for r in rows.values() if str(r['id']) == path.split('/')[-1]), None)
            else: raise AssertionError(path)
            if not row: raise github_rest.Failure('access', 'synthetic authenticated absence', 404)
            return deepcopy(row)

    def upload(ident, tag, name, data, *, origin):
        assert origin == external
        with state.lock:
            row = state.releases[tag]
            assert row['id'] == ident and name not in {a['name'] for a in row['assets']}
            asset = dict(id=100 + len(state.originals), name=name, label='picross-original:'+tag,
                         state='uploaded', size=len(data))
            state.originals[tag+'/'+name] = data
            row['assets'].append(asset)
            state.releases[tag] = row
            mark('upload-applied', id=asset['id'], tag=tag, sha256=sha256(data).hexdigest())
        if job == A and mode == 'A':
            mark('A-holds-upload-response')
            held.set()
            assert release.wait(240), 'barrier timed out'
            raise ConnectionError('synthetic uploaded original response lost')

    def read_original(path, limit, *, binary=False, origin=None, anonymous=False):
        assert origin == external and not anonymous
        if binary:
            tag, name = path.split('/')[-2:]
            raw = state.originals[tag+'/'+name]
            assert len(raw) <= limit
            mark('original-readback', tag=tag, sha256=sha256(raw).hexdigest())
            return raw
        if path.startswith('/git/ref/tags/'):
            ref='refs/tags/'+path.split('/')[-1]
            return current.encoded(dict(ref=ref, object=dict(type='commit', sha=local(assets,'rev-parse',ref))))
        return current.encoded(asset_api(origin, path.lstrip('/')))

    def graph(query, variables):
        assert variables == dict(owner='venomenon328', name='picross', tag='work-prod-'+job)
        return {'data': {'repository': dict(databaseId=pw.pr_reader.REPOSITORIES[pw.REPO],
                    nameWithOwner=pw.REPO, viewerPermission='WRITE', release=None)}}

    with ExitStack() as stack:
        for obj, key, val in [(git,'REMOTE',work),(git,'CLEAN_MAIN',main),(git,'git',backed_git),
                (work_refs,'EXTERNAL_ASSETS',external),(pw,'api',work_api),(pw,'asset_api',asset_api),
                (pw,'remote_record',lambda oid, j: git.git(work,'show',oid+':'+current.path(j))),
                (pw,'upload',upload),(work_assets,'get',read_original),(github_rest,'_graph',graph)]:
            stack.enter_context(patch.object(obj,key,val))
        stack.enter_context(patch.dict(os.environ, GITHUB_ACTIONS='false'))
        token = 'synthetic-'+mode
        if mode in ('collide', 'stale', 'legacy'):
            with pw.publisher_auth('env',token):
                _, db = ws.store_for(area, pw.REPO)
                git.git(db,'fetch','--no-tags','--no-write-fetch-head','--',work,main)
                legacy = dict(operation='retire',job='pz-legacy-c',expected=main)
                if mode == 'legacy':
                    with pw.production_writer(db, main, legacy, dict(id=19,anchor=main)):
                        mark('legacy-holds-job-and-catalog')
                        held.set()
                        assert release.wait(240)
                        mark('legacy-releases-after-external-readback')
                    return
                if mode == 'collide':
                    with writer_wait.cooperative():
                        try:
                            with pw.production_writer(db, main, legacy, dict(id=19,anchor=main)):
                                raise AssertionError('legacy entered an occupied app catalog')
                        except writer_wait.Contended:
                            mark('legacy-denied-by-app-catalog')
                    for kind in ('publish','recovery','remove'):
                        own = dict(operation=kind,job=A,expected=main,draft='0'*64)
                        with writer_wait.cooperative():
                            try:
                                with pw.production_writer(db,main,own,external.binding()):
                                    raise AssertionError('concurrent writer admitted')
                            except writer_wait.Contended:
                                mark('same-job-denied', operation=kind, expected=main, held=local(work,'rev-parse','refs/heads/'+pw.job_branch(A)))
                    # Attempt the real CLI first-publish entry from a different store.
                    before=(inventory(work),inventory(assets),dict(state.releases),dict(state.originals))
                    tree=Path(ws.prepare(area,A,main,main,None)['job'])
                    foreign_draft=current.new_draft(current.upgrade(brief_job(A,main)))
                    foreign_draft['brief'] += ' Independent activation.'
                    current.build(dict(format=current.REQUEST,record=foreign_draft,expected=None,files=[]),tree,tree)
                    with writer_wait.cooperative():
                        try:
                            pw.push_job(tree,A,None,token=token)
                        except (writer_wait.Contended,ValueError) as err:
                            assert isinstance(err,writer_wait.Contended) or 'release' in str(err).lower(),str(err)
                            mark('competing-CLI-first-publish-denied',reason=str(err))
                        else: raise AssertionError('foreign first activation admitted')
                    assert before==(inventory(work),inventory(assets),dict(state.releases),dict(state.originals))
                    return
                try:
                    ws.prepare(area, A, main, main, None)
                except ValueError as exc:
                    assert 'work ref changed' in str(exc)
                    mark('stale-first-ref-denied')
                    return
                raise AssertionError('stale generation reopened')
        with pw.publisher_auth('env',token):
            paths=ws.prepare(area,job,main,main,None)
            tree=Path(paths['job'])
            draft=current.new_draft(current.upgrade(brief_job(job,main)))
            from io import BytesIO
            from PIL import Image
            out=BytesIO()
            Image.new('RGB',(64,64),'red' if job==A else 'blue').save(out,format='PNG')
            payload=out.getvalue()
            source=home / mode
            source.mkdir()
            (source/'input.png').write_bytes(payload)
            ref=current.content.ref('content/authoring/'+job+'/input.png',payload)
            draft['assets'].append(dict(id='own-input',role='input',label='Synthetic input',file=ref,rights=None,review={}))
            current.build(dict(format=current.REQUEST,record=draft,expected=None,
                         files=[dict(path=ref['file'],source='input.png',bytes=ref['bytes'],sha256=ref['sha256'])]),source,tree)
            if mode=='A':
                try:
                    pw.push_job(tree,job,None,token=token)
                except ConnectionError as exc:
                    assert str(exc)=='synthetic uploaded original response lost'
                else:
                    raise AssertionError('lost upload response did not interrupt publication')
                assert git.remote_head(tree,'refs/heads/content/pw/'+job) is None
                saved=ws.gitdir(tree)/pw.asset_journal_name(job)
                persisted=json.loads(saved.read_bytes())
                mark('after-upload-before-CAS',journal_sha256=sha256(saved.read_bytes()).hexdigest(),
                     pending_draft_sha256=sha256((tree/current.path(job)).read_bytes()).hexdigest(),
                     release_id=state.releases['work-prod-'+job]['id'],work=None)
            head=pw.push_job(tree,job,None,token=token)
            raw=git.git(work,'show',head+':'+current.path(job))
            rec=pw.bound_record(raw,job)
            assert git.remote_head(tree,'refs/heads/content/pw/'+job)==head
            assert work_assets.read(next(iter(current.references(rec))),pw.MIB)==payload
            assert ws.git(tree,'rev-parse','HEAD')==head
            mark('published-and-verified', head=head,record=sha256(raw).hexdigest(),common=paths['store'],tree=tree.name,
                 sha256=sha256(payload).hexdigest(),release_id=rec['work_release']['id'])


def probe(output):
    from types import SimpleNamespace
    ctx=mp.get_context('spawn')
    with tempfile.TemporaryDirectory() as tmp, ctx.Manager() as manager:
        home=Path(tmp)
        seed=checkout(home/'seed')
        local(seed,'init','-q','-b','main')
        local(seed,'config','user.name','synthetic')
        local(seed,'config','user.email','synthetic@example.invalid')
        (seed/'.gitignore').write_text('/content/authoring/pz-*/**\n!/content/authoring/pz-*/current/\n!/content/authoring/pz-*/current/record.json\n')
        local(seed,'add','.')
        local(seed,'commit','-qm','Synthetic work basis')
        main=local(seed,'rev-parse','HEAD')
        work,assets=home/'work.git',home/'assets.git'
        local(seed,'clone','-q','--bare',seed,work)
        (seed/'asset-anchor').write_text('Synthetic asset anchor')
        local(seed,'add','asset-anchor')
        local(seed,'commit','-qm','Synthetic asset basis')
        anchor=local(seed,'rev-parse','HEAD')
        local(seed,'clone','-q','--bare',seed,assets)
        local(work,'update-ref','refs/heads/unrelated',main)
        local(assets,'update-ref','refs/tags/work-prod-pz-foreign',anchor)
        state=SimpleNamespace(events=manager.list(),releases=manager.dict(),originals=manager.dict(),lock=manager.RLock())
        foreign='work-prod-pz-foreign'
        state.releases[foreign]=dict(id=78,tag_name=foreign,assets=[dict(id=95,name='foreign-original')])
        state.originals[foreign+'/foreign-original']=b'foreign original'
        held,release=ctx.Event(),ctx.Event()
        children=[]
        def start(mode, entered=held, leave=release):
            proc=ctx.Process(target=actor,args=(mode,home,main,anchor,state,entered,leave))
            proc.start()
            children.append(proc)
            return proc
        def join(proc):
            proc.join(240)
            assert proc.exitcode==0,(proc.pid,proc.exitcode)
        # Real app publisher holds the legacy catalog for the complete external pair.
        class AppGit:
            def request(self,path,method='GET',value=None):
                key='refs/heads/'+release_channel.release_catalog.LOCK_BRANCH
                if method=='GET':
                    oid=inventory(work).get(key)
                    return {'object': {'sha':oid}} if oid else None
                if method=='POST': return local(work,'update-ref',key,value['sha'],'0'*40)
                if method=='DELETE': return local(work,'update-ref','-d',key,main)
                raise AssertionError(method)
        before=dict(work=inventory(work),assets=inventory(assets),releases=dict(state.releases),
                    originals={k:sha256(v).hexdigest() for k,v in state.originals.items()})
        try:
            with release_channel.app_catalog_writer(AppGit(),main):
                a=start('A')
                assert held.wait(240),'A did not enter upload'
                claim=local(work,'rev-parse','refs/heads/'+pw.job_branch(A))
                join(start('collide'))
                join(start('B'))
                assert a.is_alive() and not release.is_set()
                assert local(work,'rev-parse','refs/heads/'+pw.job_branch(A))==claim
                assert local(work,'rev-parse','refs/heads/'+release_channel.release_catalog.LOCK_BRANCH)==main
                assert [e['actor'] for e in state.events if e['event']=='published-and-verified']==['B']
                state.events.append(dict(actor='observer',event='B-readback-before-A-release',process=os.getpid(),claim=claim))
            legacy_entered,legacy_leave=ctx.Event(),ctx.Event()
            legacy=start('legacy',legacy_entered,legacy_leave)
            try:
                assert legacy_entered.wait(240)
                release.set()
                join(a)
                assert legacy.is_alive() and not legacy_leave.is_set()
            finally:
                legacy_leave.set()
            join(legacy)
            join(start('stale'))
            result=dict(work=inventory(work),assets=inventory(assets),releases=dict(state.releases),
                        originals={k:sha256(v).hexdigest() for k,v in state.originals.items()})
            assert result['work']==dict(before['work'],**{'refs/heads/content/pw/'+e['actor'].replace('A',A).replace('B',B):e['head']
                       for e in state.events if e['event']=='published-and-verified'})
            assert result['assets']==dict(before['assets'],**{'refs/tags/work-prod-'+j:anchor for j in (A,B)})
            assert sum(e['event']=='upload-applied' and e['actor']=='A' for e in state.events)==1
            assert result['releases'][foreign]==before['releases'][foreign]
            assert result['originals'][foreign+'/foreign-original']==before['originals'][foreign+'/foreign-original']
            events=list(state.events)
            for event in events:
                if 'common' in event:
                    assert event.pop('common')==str(home/'store/picross-production/objects.git')
                    event['common']='store/picross-production/objects.git'
            output.write_text(json.dumps(dict(head=local(Path.cwd(),'rev-parse','HEAD'),events=events,
                                        before=before,after=result),indent=2),encoding='utf-8')
        finally:
            release.set()
            for proc in children:
                proc.join(10)
                if proc.is_alive():
                    proc.terminate()
                    proc.join()


if __name__=='__main__':
    probe(Path(sys.argv[1]))
