"""Disposable failure-observer for R01. Never stores original contents or authorization material."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name('probe_source.py')))['verify']()

import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unittest

PUB='tools.test_work_publish.WorkPublicationTests.'
CASES={
    'claim': [PUB+x for x in ('test_nested_catalog_failure_keeps_job_authority_for_exact_retry',
          'test_job_claim_binds_generation_secret_and_interrupted_release',
          'test_slow_catalog_read_and_late_push_never_admit_a_writer','test_late_unconfirmed_claim_preserves_foreign_ref_and_private_receipt',
          'test_competing_creation_and_ambiguous_or_failed_transport','test_nested_acquisition_has_one_deadline',
          'test_workspace_conflicts_and_sparse_namespace','test_first_external_publication_recovers_only_its_own_release',
          'test_upload_readback_conflict_resume_selection_and_retirement')],
    'recovery':[PUB+x for x in ('test_confirmed_p2_resumes_own_receipt_after_main_advance',
          'test_local_resume_finishes_owned_asset_cleanup_after_ref_push',
          'test_external_successors_resume_in_the_same_worktree','test_confirmed_p2_without_local_gh_recovers_and_closes_only_bound_job')]
          +['tools.test_production_remote.RequestRefTests.test_concurrent_product_create_rejects_both_atomic_ref_changes',
          'tools.test_production_final.FinalTests.test_first_commit_and_completion_survive_interruption',
          'tools.test_production_final.FinalTests.test_retirement_survives_restart_without_catalog']
}

def job_acquisition(events):
    from unittest.mock import patch
    from tools.test_work_publish import WorkPublicationTests, pub, guard, writer_wait
    fixture=WorkPublicationTests()
    fixture.setUp()
    try:
        job='pz-fault-claim'
        binding=pub.work_refs.EXTERNAL_ASSETS.binding()
        owner=dict(operation='retire',job=job,expected=fixture.main)
        ref='refs/heads/'+pub.job_branch(job)
        remote=guard.remote_head
        push=guard.publish
        path=pub.workspace.gitdir(fixture.root)/pub.job_claim_file(job)
        for delayed in (False,True):
            clock=[0]
            def lost(*args):
                push(*args)
                events.append(dict(event='job-create-applied-response-lost',ref=ref,nonce=args[2],delayed=delayed))
                if delayed: clock[0]=301
                raise guard.PushUnconfirmed('synthetic acquisition reply lost')
            reached=[]
            try:
                with patch.object(guard,'publish',lost),patch.object(writer_wait,'monotonic',lambda:clock[0]):
                    with pub.production_writer(fixture.root,fixture.main,owner,binding):
                        reached.append(True)
                        assert remote(fixture.root,ref)==json.loads(path.read_bytes())['nonce']
            except writer_wait.BusyTimeout:
                assert delayed
            assert bool(reached) != delayed and not path.exists()
            assert remote(fixture.root,ref) is None
            events.append(dict(event='exact-job-claim-resolved',delayed=delayed,admitted=bool(reached),remaining=None))
    finally:
        fixture.doCleanups()


def run(group,output):
    os.environ.pop('GITHUB_ACTIONS',None)
    events=[]
    names={'publish','publish_completion','delete_ref','remove_bound_release','delete_asset_tag','cleanup_obsolete',
           'verify_published_assets','finish_pushed_request','asset_catalog','upload','update_request','_push_refs',
           'check_live','hydrate','push_job','checkpoint','delayed_push','lost_release','interrupt','lost',
           'lost_lease','move_ref','publish_locked','finish','saved','_atomic','readback','race','lost_delete',
           'verify_candidates','finish_pair','before_delete','publisher_upload','advance_one','delayed_read'}
    def trace(frame,event,result):
        if event not in ('call','return'): return
        fn=frame.f_code.co_name
        if fn not in names: return
        mod=frame.f_globals.get('__name__','')
        if not mod.startswith(('tools.work_','tools.publish_git','tools.production_','tools.test_','tools.puzzle_production.current_authoring')):
            return
        loc=frame.f_locals
        row=dict(event=event,function=mod+'.'+fn)
        for k in ('job','expected','work','product','main','head','branch','ref','name','step','point','parent','boundary','nonce','tag','previous_product','actual'):
            v=loc.get(k)
            if isinstance(v,str) and len(v)<=140 and not any(c in v for c in ('\\',':','@')):
                row[k]=v
        for k in ('raw','data'):
            if isinstance(loc.get(k),bytes): row[k+'_sha256']=hashlib.sha256(loc[k]).hexdigest()
        if event=='return' and isinstance(result,str) and re.fullmatch('[a-f0-9]{40,64}',result): row['result']=result
        if 'updates' in loc and fn=='_push_refs': row['conditional_refs']=loc['updates']
        events.append(row)

    head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    cases=[]
    if group=="claim": job_acquisition(events)
    for case in CASES[group]:
        start=time.monotonic()
        first=len(events)
        sys.setprofile(trace)
        try:
            result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromName(case))
        finally:
            sys.setprofile(None)
        cases.append(dict(case=case,ok=result.wasSuccessful(),seconds=round(time.monotonic()-start,3),events=[first,len(events)]))
    output.write_text(json.dumps(dict(head=head,group=group,windows=sys.platform,cases=cases,events=events),indent=1),encoding='utf-8')
    assert all(c['ok'] for c in cases)

if __name__=='__main__':
    run(sys.argv[1],Path(sys.argv[2]))
