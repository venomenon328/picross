"""Temporary review probe. Only the authenticated external writer boundary is synthetic."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name('probe_source.py')))['verify']()

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from uuid import uuid4

from tools.production_workspace import runtime, repository, final, inbox
from tools.production_workspace.instance import StateLock, control
from tools.puzzle_production import catalog_io, writer_wait, github_rest
from tools import work_publish as pw
from tools.test_production_final import operation
from tools.test_production_inbox import InboxTests
from tests.puzzle_production.current_fixtures import checkout


def git(root, *args, data=None):
    return subprocess.check_output(['git', '-C', str(root), *args], input=data).decode().strip()


def scenario(kinds):
    events = []
    held, release = threading.Event(), threading.Event()
    a, b = 'pz-service-a', 'pz-service-b'
    fixtures = []
    try:
        for _ in kinds:
            fixture = InboxTests()
            fixture.setUp()
            fixtures.append(fixture)
        home = fixtures[0].root
        repo = checkout(home/'catalog')
        git(repo,'init','-q','-b','main')
        git(repo,'config','user.name','Synthetic')
        git(repo,'config','user.email','synthetic@example.invalid')
        git(repo,'add','.')
        git(repo,'commit','-qm','Synthetic source')
        main = git(repo,'rev-parse','HEAD')
        state = home/'workshop'
        repository.configure(repo,state)
        lock = StateLock(state)
        assert lock.acquire()
        app = runtime.Runtime(lock,'synthetic-review',no_browser=True)
        app.start(port=0)
        service = app.service
        ic = service.inbox = inbox.Inbox(service)
        fc = service.final = final.Final(service)
        ic.data['folder'] = {'directory':str(home/'input'),'id':'fixture'}
        def mark(job,event,**facts):
            events.append(dict(job=job,event=event,thread=threading.get_ident(),**facts))
        def external(job,raw):
            credential='synthetic-'+job
            budget=48 if job==a else 90
            with pw.publisher_auth('env',credential), catalog_io.budget(budget), writer_wait.acquisition(writer_wait.REMOTE,job) as (_,acquired):
                deadline = catalog_io._deadline.get()
                def verify_context():
                    assert github_rest.publisher_token()==credential
                    assert pw.work_refs.asset_credential(pw.work_refs.EXTERNAL_ASSETS)==credential
                    assert catalog_io._deadline.get()==deadline
                verify_context()
                acquired()
                blob=git(repo,'hash-object','-w','--stdin',data=raw)
                ref='refs/pw-synthetic/'+job
                if job==b:
                    assert held.wait(25)
                git(repo,'update-ref',ref,blob,'0'*40)
                mark(job,'writer-applied',blob=blob,sha256=hashlib.sha256(raw).hexdigest())
                if job==a:
                    mark(job,'response-held')
                    held.set()
                    assert release.wait(50)
                verify_context()
                assert git(repo,'rev-parse',ref)==blob
                original=subprocess.check_output(['git','-C',str(repo),'cat-file','blob',blob])
                assert original==raw
                mark(job,'writer-readback',blob=blob,context='same credential and deadline')
                return blob
        def incoming(order,request,stage,save):
            writer_wait.validate()
            assert order['puzzle_id']==request['record']['puzzle_id']
            item,=request['files']
            raw=(stage/item['source']).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==item['sha256']
            return dict(head=external(order['puzzle_id'],raw))
        def concluding(op,save):
            job=op['request']['job']
            assert op['execution']['scope']=='draft'
            raw=final.current.encoded(op['request'])
            external(job,raw)
            op.update(step='draft',pr=7 if job==a else 8)
            save()
        ic.writer.publish=incoming
        fc.writer.advance=concluding
        for job,kind,f in zip((a,b),kinds,fixtures):
            if kind=='Inbox':
                rename=lambda obj: json.loads(json.dumps(obj).replace('pz-current',job))
                order,value=rename(f.order),rename(f.value)
                value['request']['record']['source_commit']=main
                order['source']['main_commit']=main
                value['source']['main_commit']=main
                folder=f.folder
                order['folder']=dict(directory=str(folder),id=job)
                ic.data['orders'][job]=order
                raw=f.png
                if job==b:
                    from PIL import Image
                    from io import BytesIO
                    pixels=Image.open(BytesIO(raw)).convert('RGBA')
                    pixels.putpixel((1,1),(255,0,0,255))
                    png=BytesIO()
                    pixels.save(png,format='PNG')
                    raw=png.getvalue()
                    item=value['request']['record']['assets'][0]['file']
                    item.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
                    value['request']['files'][0].update(bytes=item['bytes'],sha256=item['sha256'])
                (folder/f.manifest).write_bytes(inbox.current.encoded(value))
                (folder/f.filename).write_bytes(raw)
            else:
                op=operation('draft',job)
                op['automatic']=True
                fc.orders[job]=op
                fc.running.add(job)
        ic.save()
        fc.save()
        def checkpoint(job, kind):
            if kind=='Inbox':
                return json.loads((state/inbox.STATE).read_bytes())['orders'][job]['step']
            return json.loads((state/final.STATE).read_bytes())[job]['step']
        try:
            ic.start()
            fc.start_worker()
            assert held.wait(25), (ic.view,fc.view)
            assert not service.start_job(a,lambda _: (_ for _ in ()).throw(AssertionError('duplicate job')))
            until=time.monotonic()+30
            terminal='done' if kinds[1]=='Inbox' else 'draft'
            while checkpoint(b,kinds[1])!=terminal and time.monotonic()<until:
                time.sleep(.04)
            assert checkpoint(b,kinds[1])==terminal, (ic.view,fc.view,events)
            assert not release.is_set() and a in service.active_jobs
            mark(b,'persisted-before-A-release',step=terminal)
            status=service.status()
            assert 'update' in status
            assert control(app.metadata,'identify')
            app.request_stop()
            contender=StateLock(state)
            assert not contender.acquire()
            assert not app.stopped.is_set() and control(app.metadata,'identify')
            assert not service.start_job('pz-new',lambda _:None)
            mark(a,'stop-waits-with-port-and-lock')
            release.set()
            assert app.stopped.wait(25) and not app.error, app.error
            assert checkpoint(a,kinds[0])==('done' if kinds[0]=='Inbox' else 'draft')
            assert contender.acquire()
            contender.close()
            mark(a,'drained-and-instance-released')
            return dict(routes=kinds,events=events,states={kind+'-'+job:checkpoint(job,kind) for job,kind in zip((a,b),kinds)})
        finally:
            release.set()
            app.request_stop()
            assert app.stopped.wait(30)
    finally:
        for f in reversed(fixtures):
            f.doCleanups()


if __name__=='__main__':
    os.environ.pop('GITHUB_ACTIONS',None)
    output=Path(sys.argv[1])
    results=[]
    for kinds in (('Inbox','Inbox'),('FINAL','FINAL'),('Inbox','FINAL')):
        result=scenario(kinds)
        print(json.dumps(result),flush=True)
        results.append(result)
    output.write_text(json.dumps(dict(head=git(Path.cwd(),'rev-parse','HEAD'),runs=results),indent=2),encoding='utf-8')
