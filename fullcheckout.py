"""T01 shared-index and multi-job retirement probes using separate Windows processes."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name('probe_source.py')))['verify']()

import hashlib
import json
import multiprocessing as mp
import os
import sys
from unittest.mock import patch
from tools.puzzle_production import current_authoring as cur, writer_wait
from tests.puzzle_production.test_current_authoring import CurrentAuthoringTests, git
from tests.puzzle_production.current_fixtures import brief_job

def build(root, base, entered, release, events):
    job='pz-parallel-full'
    draft=cur.new_draft(cur.upgrade(brief_job(job,base)))
    write=cur._create
    def held_write(root,name,raw):
        write(root,name,raw)
        if name.endswith('.current-operation.json'):
            events.append(dict(event='builder-holds-shared-index',pid=os.getpid(),journal_sha256=hashlib.sha256(raw).hexdigest()))
            entered.set()
            assert release.wait(90)
    with patch.object(cur,'_create',held_write):
        cur.build(dict(format=cur.REQUEST,record=draft,expected=None,files=[]),root,root)
    events.append(dict(event='full-builder-published',pid=os.getpid(),record_sha256=hashlib.sha256((root/cur.path(job)).read_bytes()).hexdigest()))

def retire(root,product,held,ready,release,events):
    assert held.wait(90)
    ids=['pz-unused-full','pz-current']
    with writer_wait.cooperative():
        try:
            cur.retire(root,ids,product)
        except writer_wait.Contended:
            events.append(dict(event='multijob-retire-excluded',pid=os.getpid(),jobs=ids))
        else:
            raise AssertionError('multi-job transaction crossed live full-checkout writer')
    ready.set()
    assert release.wait(90)
    result=cur.retire(root,ids,product)
    assert result['status']=='retired' and cur.path('pz-current') in result['retired']
    assert all(n.startswith('content/authoring/pz-current/') for n in result['retired'])
    events.append(dict(event='multijob-retired',pid=os.getpid(),selected=ids,removed=result['retired']))

if __name__=='__main__':
    ctx=mp.get_context('spawn')
    f=CurrentAuthoringTests()
    f.setUp()
    try:
        product,initial=f.registered()
        root=f.root
        before=(root/cur.INDEX).read_bytes()
        untouched=hashlib.sha256((root/'game/data/registry.json').read_bytes()).hexdigest()
        with ctx.Manager() as manager:
            events=manager.list()
            held,ready,leave,second=map(lambda _:ctx.Event(),range(4))
            a=ctx.Process(target=build,args=(root,f.base,held,leave,events))
            b=ctx.Process(target=retire,args=(root,product,held,ready,second,events))
            a.start()
            b.start()
            try:
                assert ready.wait(75)
                leave.set()
                a.join(60)
                assert a.exitcode==0
                second.set()
                b.join(60)
                assert b.exitcode==0
            finally:
                leave.set()
                second.set()
                for proc in (a,b):
                    proc.join(5)
                    if proc.is_alive():
                        proc.terminate()
                        proc.join()
            after=(root/cur.INDEX).read_bytes()
            assert [r['puzzle_id'] for r in json.loads(after)['entries']]==['pz-parallel-full']
            last=next(e for e in events if e['event']=='full-builder-published')
            assert hashlib.sha256((root/cur.path('pz-parallel-full')).read_bytes()).hexdigest()==last['record_sha256']
            assert untouched==hashlib.sha256((root/'game/data/registry.json').read_bytes()).hexdigest()
            result=dict(head=git(Path.cwd(),'rev-parse','HEAD'),events=list(events),main=product,work=initial,
                        before=json.loads(before),after=json.loads(after),sha256=[hashlib.sha256(x).hexdigest() for x in (before,after)],foreign_registry_sha256=untouched)
            Path(sys.argv[1]).write_text(json.dumps(result,indent=2),encoding='utf-8')
    finally:
        f.doCleanups()
