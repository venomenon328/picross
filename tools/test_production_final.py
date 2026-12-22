"""Local authority, exact delivery and resumable PR boundaries."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
import threading
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools import production_remote_steps as steps, production_final_prepare as prep
from tools.production_workspace import final, final_writer as fw
from tests.puzzle_production.current_fixtures import brief_job

JOB = 'pz-final-unit'
MAIN, WORK, PRODUCT, ORIGIN = (c * 40 for c in 'abcd')


def operation(scope, job_id=JOB):
    job = brief_job(job_id, MAIN)
    job = fw.current.upgrade(job)
    job.update(format=fw.current.findings.PUBLISHED, work_release={'id': 42, 'anchor': MAIN},
               state='background_review', qualification={'facts': {}}, test_only=False)
    return fw.decision(job_id, job, MAIN, WORK, '1' * 64, 'none', scope, 'gh', {})


@contextmanager
def live_refs(read):
    """Mock single and bundled remote ref reads with the same ref function."""
    with (patch.object(fw.git, 'remote_head', side_effect=read) as single,
          patch.object(fw.git, 'remote_heads', side_effect=lambda root, *refs, **_: tuple(read(root, ref) for ref in refs))):
        yield single


class FinalTests(unittest.TestCase):
    def test_start_during_another_writer_binds_only_the_current_selection(self):
        from tools.production_workspace.server import Service
        with tempfile.TemporaryDirectory() as tmp:
            repository = Mock(state=Path(tmp), remote='https://github.com/venomenon328/picross')
            service = Service(repository)
            controller = service.final = final.Final(service)
            wait = controller.stop.wait
            controller.stop.wait = lambda _: wait(.02)
            record = fw.current.upgrade(brief_job(JOB, MAIN))
            record.update(format=fw.current.findings.PUBLISHED, state='background_review',
                          qualification={'facts': {}}, test_only=False)
            service.current = dict(snapshot='new', completion=dict(main_commit=MAIN), remote_confirmed=True,
                                   categories=[{'id': 'test'}])
            service.snapshots['new'] = ['selection']
            service.jobs['selection'] = dict(puzzle_id=JOB, source='remote', ref='content/pw/'+JOB,
                commit=WORK, current_view=True, _record=record, _projection={'record': {'sha256': '1'*64}})
            body = dict(jid='selection', snapshot='new', scope='draft', auth='env', background='none', findings='{}')
            other = 'pz-other'
            controller.orders[other] = operation('integrate')
            controller.orders[other]['request']['job'] = other
            controller.orders[other]['automatic'] = True
            controller.running.add(other)
            reading, release, admit_b = threading.Event(), threading.Event(), threading.Event()

            def advance(op, save):
                if op['request']['job'] == other:
                    op['pr'] = 7  # Not yet a confirmed checkpoint.
                    reading.set()
                    if not release.wait(10):
                        raise RuntimeError('test writer timed out')
                elif not admit_b.wait(10):
                    raise RuntimeError('second admission not observed')
                op.update(step='draft', pr=7)
                save()

            controller.writer.advance = advance
            with patch.object(service, 'detail', return_value={'facts': {}}):
                controller.start_worker()
                try:
                    self.assertTrue(reading.wait(8))
                    self.assertIn(other, service.active_jobs)
                    self.assertFalse(service.start_job(other, lambda _: self.fail('Duplicate writer')))
                    with self.assertRaisesRegex(ValueError, 'veraltet'):
                        controller.action('start', {**body, 'snapshot': 'old'})
                    controller.action('start', body)
                    saved = final.Final(service)
                    self.assertIsNone(saved.orders[other]['pr'])
                    self.assertEqual(saved.running, {JOB, other})
                    op = saved.orders[JOB]
                    self.assertFalse(op['message'])
                    self.assertEqual((op['auth'], op['execution']['scope'], op['request']['expected']),
                                     ('env', 'draft', WORK))
                    with self.assertRaisesRegex(ValueError, 'besteht bereits'):
                        controller.action('start', body)
                    admit_b.set()
                    for _ in range(80):
                        if any(row['job'] == JOB and not row['running'] for row in controller.view):
                            break
                        threading.Event().wait(.1)
                    self.assertEqual(final.Final(service).orders[JOB]['step'], 'draft')
                    self.assertIn(other, service.active_jobs)
                finally:
                    release.set()
                    service.begin_stop()
                    controller.thread.join(10)
                    service.drain_jobs()
                with self.assertRaisesRegex(ValueError, 'beendet'):
                    controller.action('start', body)

    def test_nested_local_contention_ends_only_on_the_held_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            service = Mock()
            service.repository.state = root
            op = operation('draft')
            op['automatic'] = True
            fw.current._atomic(root, final.STATE, fw.current.encoded({JOB: op}))
            controller = final.Final(service)
            first, second = root / ('final-'+JOB+'.lock'), root / 'authoring-builder.lock'
            def advance(op, save):
                with fw.ws.writer(first, wait=True), fw.ws.writer(second, wait=True):
                    op.update(step='draft', pr=7)
                    save()
            with fw.ws.writer(second):
                for _ in range(3):
                    controller.writer.advance = advance
                    controller.advance(JOB)
                    controller = final.Final(service)  # Resource identity survives a restart.
                    events = [msg for _, msg in controller.orders[JOB]['events']]
                    self.assertEqual(len(events), 1)
                    self.assertIn('Wartet auf lokalen', events[0])
                    self.assertNotIn(str(root), (root/final.STATE).read_text(encoding='utf-8'))
            controller.writer.advance = advance
            controller.advance(JOB)
            events = [msg for _, msg in controller.orders[JOB]['events']]
            self.assertEqual(sum('Schreibzugriff erhalten' in msg for msg in events), 1)
            self.assertEqual(controller.orders[JOB]['step'], 'draft')

    def test_final_ci_boundary_main_change_stop_and_inflight_merge(self):
        from tools.production_workspace.server import Service
        for draft in (True, False):
            for change in (('main', 'stop', 'product') if draft else ('main', 'stop', 'drain', 'product')):
                with self.subTest(draft=draft, change=change), tempfile.TemporaryDirectory() as tmp:
                    service = Service(Mock(state=Path(tmp)))
                    op = operation('integrate')
                    op.update(step='ci', automatic=True, pr=7, work=WORK, product=PRODUCT)
                    authority = deepcopy(op['execution'])
                    fw.current._atomic(Path(tmp), final.STATE, fw.current.encoded({JOB: op}))
                    controller = service.final = final.Final(service)
                    base, product = [MAIN], [PRODUCT]
                    repo = dict(full_name=fw.pw.REPO, id=fw.reader.REPOSITORIES[fw.pw.REPO])
                    pr = dict(number=7, node_id='P', state='open', draft=draft, merged=False,
                              mergeable=True, mergeable_state='clean',
                              head=dict(ref=fw.prs.product_branch(JOB), sha=PRODUCT, repo=repo),
                              base=dict(ref='main', sha=MAIN, repo=repo),
                              body=fw.reader.marker(JOB, fw.reader.digest(op['request'])))
                    api_calls = []
                    def api(path, method='GET', value=None):
                        api_calls.append((path, method))
                        if method == 'PUT':
                            self.assertEqual((change, value), ('drain', dict(sha=PRODUCT, merge_method='squash')))
                            service.begin_stop()
                            pr.update(merged=True, state='closed', merged_at='now', merge_commit_sha='f'*40)
                        return deepcopy(pr)
                    def boundary():
                        if change == 'stop':
                            service.begin_stop()
                        elif change == 'main':
                            base[0] = 'e'*40
                        elif change == 'product':
                            # After the start observation; only the fresh merge gate can see it.
                            product[0] = 'e'*40
                    def rules(*args):
                        if rules_spy.call_count == 2:
                            boundary()
                        return {}
                    def ci(*args, **kwargs):
                        if draft:
                            boundary()
                        return dict(status='checks-passed', attempt=1)
                    def head(db, ref):
                        return base[0] if ref.endswith('/main') else WORK if '/pw/' in ref else product[0]
                    controller.writer.advance = lambda op, save: controller.writer._advance(op, save, Path(tmp), None)
                    with (live_refs(head), patch.object(fw.git, 'git'),
                          patch.object(fw.ws, 'git') as ancestry, patch.object(fw.prs, 'lookup', return_value=pr),
                          patch.object(fw.pw, 'api', side_effect=api), patch.object(fw.remote, 'workflow'),
                          patch.object(fw.prs, 'ci_status', side_effect=ci), patch.object(fw, 'delivery_note'),
                          patch.object(fw, 'verify_generation'), patch.object(fw.final_pr, 'receipt'), patch.object(fw.github_rest, 'ready_for_review') as ready,
                          patch.object(fw.final_pr, 'merge_rules', side_effect=rules) as rules_spy):
                        controller.advance(JOB)
                        ready.assert_not_called()
                        if change == 'product':
                            self.assertTrue(all(method == 'GET' for _, method in api_calls))
                            self.assertIn('Produktref verändert', controller.view[0]['diagnosis']['cause'])
                            continue
                        self.assertEqual(final.Final(service).running, {JOB})
                        self.assertEqual(controller.orders[JOB]['execution'], authority)
                        if change == 'drain':
                            self.assertEqual(api_calls[-2:], [('pulls/7/merge','PUT'), ('pulls/7','GET')])
                        else:
                            self.assertTrue(all(method == 'GET' for _,method in api_calls))
                        if change == 'main':
                            self.assertIn(JOB, controller.poll_after)
                            ancestry.assert_called_with(Path(tmp), 'merge-base', '--is-ancestor', MAIN, base[0])
                            op = controller.orders[JOB]
                            op['origin'] = ORIGIN
                            origin = dict(sha=ORIGIN, parents=[dict(sha=MAIN)],
                                          message=fw.origin_message(op['request'], authority))
                            with (patch.object(fw.pw, 'api', side_effect=lambda path: origin if 'commits/' in path else pr),
                                  patch.object(fw.pw, 'remote_record', return_value=b'record'),
                                  patch.object(fw.recovery, 'inspect', return_value={'fresh': True}) as inspect,
                                  patch.object(fw.recovery, 'execute', return_value=dict(work='1'*40, head='2'*40)) as execute):
                                controller.advance(JOB)
                                inspect.assert_called_once()
                                self.assertEqual(execute.call_args.args[2], {'fresh': True})
                            saved = final.Final(service).orders[JOB]
                            self.assertEqual((saved['base'],saved['product'],saved['ci']), (base[0],'2'*40,None))
                            self.assertEqual(saved['execution'], authority)

    def test_scheduled_rounds_ci_and_restart_keep_authority(self):
        from tools.puzzle_production import writer_wait
        with tempfile.TemporaryDirectory() as tmp:
            service = Mock()
            service.start_job = lambda job, advance: advance(job)
            service.repository.state = Path(tmp)
            jobs = {JOB: operation('integrate'), 'pz-other': operation('draft')}
            for job, op in jobs.items():
                op['request']['job'] = job
                op.update(automatic=True)
            fw.current._atomic(Path(tmp), final.STATE, fw.current.encoded(jobs))
            controller = final.Final(service)
            ticks, attempts, now = [], [], [0]
            def advance(op, save):
                job = op['request']['job']
                attempts.append(job)
                if job != JOB:
                    op.update(step='draft', pr=8)
                elif now[0] <= 915:
                    with writer_wait.observe(check=lambda: None, timings={}), writer_wait.acquisition(writer_wait.REMOTE) as (busy, _):
                        busy()
                elif now[0] <= 1830:
                    op.update(step='ci', ci={'status': 'pending', 'attempt': 2}, pr=9)
                    save()
                    return 'wait'
                else:
                    op.update(step='done', merge=MAIN)
                save()
            def tick(_):
                if len(ticks) == 7:
                    return True
                ticks.append(True)
                now[0] += 305
                return False
            controller.stop.wait = tick
            controller.writer.advance = advance
            with patch.object(final, 'monotonic', lambda: now[0]):
                controller.run()
            self.assertEqual(attempts[:3], [JOB, 'pz-other', JOB])
            restored = final.Final(service)
            self.assertFalse(restored.running)
            rows = {r['job']: r for r in restored.view}
            self.assertEqual(rows[JOB]['step'], 'done')
            self.assertEqual(rows['pz-other']['step'], 'draft')
            self.assertEqual((rows[JOB]['merge'], rows[JOB]['scope']), (MAIN, 'integrate'))
            self.assertEqual((rows['pz-other']['pr'], rows['pz-other']['scope']), (8, 'draft'))
            lines = [text for _, text in rows[JOB]['events']]
            self.assertEqual(sum('andere Veröffentlichung' in line for line in lines), 1)
            self.assertTrue(any('Versuch 2' in line for line in lines))
            self.assertFalse(any('andere Veröffentlichung' in line for _, line in rows['pz-other']['events']))

    def test_blocked_error_is_private_and_never_automatically_restarted(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = Mock()
            service.repository.state = Path(tmp)
            op = operation('draft')
            op.update(automatic=True)
            fw.current._atomic(Path(tmp), final.STATE, fw.current.encoded({JOB: op}))
            controller = final.Final(service)
            controller.writer.advance = Mock(side_effect=RuntimeError('synthetic-secret'))
            controller.advance(JOB)
            restored = final.Final(service)
            self.assertTrue(restored.view[0]['resume'])
            self.assertFalse(restored.running)
            self.assertIn('Diagnose', restored.view[0]['message'])
            self.assertNotIn(b'synthetic-secret', (Path(tmp)/final.STATE).read_bytes())
            self.assertEqual(restored.orders[JOB]['request'], op['request'])

    def test_timing_uses_job_events_and_excludes_external_error_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            controller = final.Final(Mock(repository=Mock(state=root)))
            controller.orders[JOB] = dict(operation('draft'), automatic=True)
            controller.running.add(JOB)
            controller.started[JOB] = final.monotonic()
            def fail(op, save):
                with fw.writer_wait.measure('Kompatibilität'):
                    fw.writer_wait.count('Timeout-REST-GET')
                    raise TimeoutError('secret/private')
            controller.writer.advance = fail
            controller.advance(JOB)
            raw = (root / final.STATE).read_text(encoding='utf-8')
            self.assertIn('Kompatibilität 1/', raw)
            self.assertIn('Timeout-REST-GET 1', raw)
            self.assertNotIn('secret/private', raw)
            self.assertLessEqual(len(controller.orders[JOB]['events']), final.HISTORY)

    def test_delivery_proof_is_versioned_and_never_grants_a_write(self):
        op = operation('integrate')
        op.update(pr=7, work=WORK, product=PRODUCT, origin=ORIGIN)
        req = op['request']
        cache = {}
        ci = dict(status='pending', run=8, attempt=1, test_merge=MAIN)
        def note():
            return fw.delivery_note(Path('.'), req, op, ci, None, cache)
        with (patch.object(fw, 'delivery_proof', return_value=({}, 'proof')) as proof,
              patch.object(fw, 'asset_generation', return_value='first') as generation):
            first = note()
            self.assertEqual(note(), first)
            ci.update(attempt=2, test_merge=WORK)
            self.assertNotEqual(note(), first)
            proof.assert_called_once()
            generation.return_value = 'changed'
            with self.assertRaisesRegex(ValueError, 'Originalgeneration'):
                note()
            for row, key in ((op, 'work'), (op, 'base'), (op, 'product'), (req, 'record_sha256')):
                proof.reset_mock()
                row[key] = 'f' * len(row[key])
                note()
                proof.assert_called_once()
            with patch.object(fw, 'delivery_proof', return_value=({}, 'new')) as new:
                self.assertTrue(note().startswith('new'))
                new.assert_called_once()

    def test_registered_resume_reads_attempt_through_ready_and_merge(self):
        for missing in ('steps', 'test merge'):
            with self.subTest(missing=missing):
                self.check_registered_resume(missing)

    def check_registered_resume(self, missing):
        from tools.test_production_remote_reader import observation
        data, _ = observation()
        repo = {'id': fw.reader.REPOSITORIES[fw.pw.REPO], 'full_name': fw.pw.REPO}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            service = Mock(repository=Mock(state=root), stopping=False, lock=threading.RLock())
            op = operation('integrate')
            op.update(step='ci', pr=3, work=WORK, product=PRODUCT, origin=ORIGIN, automatic=False)
            req = op['request']
            pr = deepcopy(data['pr'])
            pr.update(body=fw.reader.marker(JOB, fw.reader.digest(req)), draft=True, node_id='P',
                      mergeable_state='clean', merged=False)
            pr['head'].update(ref=fw.prs.product_branch(JOB), sha=PRODUCT, repo=repo)
            pr['base'].update(sha=MAIN, repo=repo)
            merge = pr['merge_commit_sha']
            run = dict(data['ci']['run'], head_sha=PRODUCT, head_branch=pr['head']['ref'],
                       repository=repo, head_repository=repo, status='queued', conclusion=None)
            jobs = fw.reader.pages(data['ci']['jobs'], 'jobs')
            for job in jobs:
                job['head_sha'] = PRODUCT
            step = dict(name=f'PR 3 / {PRODUCT} / {MAIN} / {merge}', status='completed', conclusion='success')
            jobs[0]['steps'] = [] if missing == 'steps' else [step]
            writes = []

            def api(path, method='GET', value=None):
                if method == 'PUT':
                    self.assertEqual((path, value), ('pulls/3/merge', dict(sha=PRODUCT, merge_method='squash')))
                    writes.append('merge')
                    pr.update(state='closed', merged=True, merged_at='now', merge_commit_sha='f'*40)
                    raise OSError('synthetic-secret')
                if path.startswith('actions/workflows/19/runs?'):
                    return dict(total_count=1, workflow_runs=[run.copy()])
                if path in ('actions/runs/77', 'actions/runs/77/attempts/2'):
                    return run.copy()
                if path.startswith('actions/runs/77/attempts/2/jobs?'):
                    return dict(total_count=len(jobs), jobs=deepcopy(jobs))
                if path == 'git/commits/' + merge:
                    if pr['mergeable'] is None:
                        raise fw.github_rest.Failure('access', 'synthetic', 404)
                    return dict(sha=merge, parents=[dict(sha=MAIN), dict(sha=PRODUCT)])
                if path == 'git/commits/' + ORIGIN:
                    return dict(sha=ORIGIN, parents=[dict(sha=MAIN)], message=fw.origin_message(req, op['execution']))
                self.assertEqual(path, 'pulls/3')
                return deepcopy(pr)

            def ready(_):
                writes.append('ready')
                pr['draft'] = False
                raise OSError('synthetic-secret')

            def controller():
                ctrl = final.Final(service)
                ctrl.writer.advance = lambda op, save: ctrl.writer._advance(op, save, root, None)
                return ctrl

            fw.current._atomic(root, final.STATE, fw.current.encoded({JOB: op}))
            ctrl = controller()
            with (patch.object(final.Final, 'start_worker'), patch.object(fw.pw, 'api', side_effect=api),
                  live_refs(lambda _, ref: MAIN if ref.endswith('/main') else
                            WORK if '/pw/' in ref else PRODUCT), patch.object(fw.prs, 'lookup', return_value=pr),
                  patch.object(fw.remote, 'workflow', return_value=19), patch.object(fw, 'delivery_note'),
                  patch.object(fw, 'verify_generation'), patch.object(fw.final_pr, 'receipt') as receipt, patch.object(fw.final_pr, 'merge_rules', return_value={}) as rules,
                  patch.object(fw.github_rest, 'ready_for_review', side_effect=ready)):
                ctrl.action('resume', {'job': JOB})
                for status in ('queued', 'in_progress'):
                    run['status'] = status
                    ctrl.advance(JOB)
                    self.assertEqual(ctrl.orders[JOB]['ci']['status'], 'pending')
                unchanged = receipt.call_count
                ctrl.advance(JOB)
                self.assertEqual(receipt.call_count, unchanged)
                run.update(status='completed', conclusion='success')
                if missing == 'test merge':
                    pr.update(mergeable=None, merge_commit_sha=None, mergeable_state='unknown')
                count = receipt.call_count
                for index in range(final.FOLLOWUPS + 1):
                    if missing == 'test merge':
                        pr['merge_commit_sha'] = merge if index % 2 else None
                    ctrl = controller()
                    ctrl.advance(JOB)
                    self.assertEqual(receipt.call_count, count)
                    self.assertEqual(bool(ctrl.running), index < final.FOLLOWUPS)
                self.assertEqual(writes, [])
                detail = controller().view[0]['diagnosis']
                self.assertEqual((detail['phase'],detail['exception'],detail['attempt']), ('CI-Validierung','CIIncomplete',2))
                self.assertIn('production_remote_reader.gate:', detail['site'])
                self.assertIn('Testmerge' if missing == 'test merge' else 'Checkout', detail['cause'])
                ctrl.action('resume', {'job': JOB})
                if missing == 'test merge':
                    pr['merge_commit_sha'] = None
                ctrl.advance(JOB)
                self.assertEqual(writes, [])
                self.assertEqual(receipt.call_count, count)
                self.assertIn(JOB, ctrl.running)
                pr.update(mergeable=True, merge_commit_sha=merge, mergeable_state='clean')
                jobs[0]['steps'] = [step]
                ctrl.advance(JOB)
                self.assertEqual(writes, ['ready'])
                ctrl = controller()
                ctrl.advance(JOB)
                self.assertEqual(writes, ['ready', 'merge'])
                self.assertEqual({call.args[1]['draft'] for call in rules.call_args_list}, {True, False})
                self.assertTrue(ctrl.running)
                self.assertEqual(ctrl.orders[JOB]['execution'], op['execution'])
                self.assertNotIn(b'synthetic-secret', (root/final.STATE).read_bytes())

    def test_diagnoses_are_private_bounded_and_job_specific(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            service = Mock(repository=Mock(state=root))
            op = operation('draft')
            op.update(automatic=True)
            fw.current._atomic(root, final.STATE, fw.current.encoded({JOB:op}))
            ctrl = final.Final(service)
            secret = 'synthetic-secret'
            failures = [final.InvalidInput('Ungültige lokale Operationsbindung.'), RuntimeError(secret),
                        final.subprocess.CalledProcessError(19, secret, stderr=secret),
                        fw.github_rest.Failure('access', secret, 403)] * 3
            for error in failures:
                ctrl.running.add(JOB)
                ctrl.writer.advance = Mock(side_effect=error)
                ctrl.advance(JOB)
            saved = final.Final(service)
            history = saved.orders[JOB]['diagnoses']
            self.assertEqual(len(history), 8)
            self.assertEqual(len({entry['id'] for entry in history}), 8)
            self.assertEqual(history[-4]['exception'], 'InvalidInput')
            self.assertIn('Repository', history[-4]['cause'])
            self.assertEqual(history[-2]['code'], 19)
            self.assertEqual((history[-1]['code'],history[-1]['http']), ('access',403))
            self.assertEqual(saved.view[0]['diagnosis'], history[-1])
            self.assertIn(history[-1]['id'], saved.view[0]['message'])
            self.assertNotIn(secret, str(saved.view))
            self.assertNotIn(secret.encode(), (root/final.STATE).read_bytes())

    def test_stop_declines_new_acquisition_but_keeps_auto_permission(self):
        from tools.puzzle_production import writer_wait
        with tempfile.TemporaryDirectory() as tmp:
            service = Mock()
            service.repository.state = Path(tmp)
            op = operation('draft')
            op.update(automatic=True)
            fw.current._atomic(Path(tmp), final.STATE, fw.current.encoded({JOB: op}))
            controller = final.Final(service)
            def stop_before_claim(*args):
                controller.stop.set()
                with writer_wait.acquisition(writer_wait.REMOTE):
                    self.fail('new claim after stop')
            controller.writer.advance = stop_before_claim
            controller.advance(JOB)
            self.assertEqual(final.Final(service).running, {JOB})

    def test_external_final_start_and_restart_bind_the_original_generation(self):
        from tools import work_refs
        job = fw.current.upgrade(brief_job(JOB, MAIN))
        record = dict(job, format=fw.current.findings.PUBLISHED_V4, state='background_review',
                      work_release=dict(id=42, **work_refs.external_assets().binding()), test_only=False,
                      qualification={'format': fw.current.qualification.FORMAT, 'facts': {}})
        checksum = fw.io.checksum(fw.current.encoded(record))
        op = fw.decision(JOB, record, MAIN, WORK, checksum, 'none', 'draft', 'env', {})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            service = Mock()
            service.repository.state = root
            fw.current._atomic(root, final.STATE, fw.current.encoded({JOB: op}))
            controller = final.Final(service)
            saved = controller.orders[JOB]
            self.assertEqual(saved, op)
            with (patch.object(fw.pw, 'select_token', return_value='synthetic-local'),
                  patch.dict('os.environ', {'GITHUB_ACTIONS': 'false'}),
                  patch.object(fw.pw, 'api', return_value=dict(full_name=fw.pw.REPO,
                               id=1381196633, permissions={'push': True})),
                  patch.object(fw.ws, 'store_for', return_value=(root, root)),
                  patch.object(fw.git, 'remote_heads', return_value=(MAIN, WORK, None)),
                  patch.object(fw.pw, 'remote_record', return_value=fw.current.encoded(record)),
                  patch.object(fw, 'compatible'), patch.object(fw, 'original') as mutation,
                  patch.object(fw.pw, 'check_asset_access') as access):
                def stop_at_verified_role(db, origin):
                    self.assertEqual((db, origin), (root, work_refs.external_assets()))
                    self.assertEqual(work_refs.asset_credential(origin), 'synthetic-local')
                    raise ConnectionError('synthetic interruption')
                access.side_effect = stop_at_verified_role
                with self.assertRaisesRegex(ConnectionError, 'synthetic interruption'):
                    controller.writer.advance(saved, controller.save)
                access.assert_called_once()
                mutation.assert_not_called()
            self.assertEqual(final.Final(service).orders[JOB], op)

    def test_explicit_decision_reuses_bound_declarations(self):
        req = operation('draft')['request']
        self.assertEqual([d['scope'] for d in req['input']['decisions']], ['background', 'final', 'integration'])
        with self.assertRaises(ValueError):
            operation('merge if green')
        approved = fw.current.upgrade(brief_job(JOB, MAIN))
        approved.update(format=fw.current.findings.PUBLISHED, state='editorially_approved',
                        qualification={'facts': {}}, test_only=False)
        approved['selected']['background'] = 'none'
        approved['decisions'] = req['input']['decisions']
        def repeat():
            return fw.decision(JOB, approved, MAIN, WORK, '1'*64, 'none', 'integrate', 'env', {})
        self.assertEqual(repeat()['request']['input']['decisions'], [])
        self.assertEqual(repeat()['execution']['scope'], 'integrate')
        approved['title'] += ' neu'
        with self.assertRaisesRegex(ValueError, 'Veraltete Erklärung'):
            repeat()

    def test_explicit_category_completion_rebinds_only_final_declarations(self):
        record = fw.current.upgrade(brief_job(JOB, MAIN))
        record.update(format=fw.current.findings.PUBLISHED, category_id=None, state='background_review',
                      qualification={'facts': {}}, test_only=False)
        old = fw.decision(JOB, record, MAIN, WORK, '1'*64, 'none', 'draft', 'gh', {})
        new = fw.decision(JOB, record, MAIN, WORK, '1'*64, 'none', 'draft', 'gh', {}, 'mythen-fantasie')
        self.assertIsNone(record['category_id'])
        result = steps.final_decisions(new['request'], record)
        self.assertEqual(result['category_id'], 'mythen-fantasie')
        self.assertEqual(result['selected'], {**record['selected'], 'background': 'none'})
        self.assertEqual(fw.current.binding(result, 'background'), old['request']['input']['decisions'][0]['binding'])
        self.assertNotEqual(fw.current.binding(result, 'final'), old['request']['input']['decisions'][1]['binding'])
        with self.assertRaisesRegex(ValueError, 'Category already bound'):
            steps.final_decisions(new['request'], {**record, 'category_id': 'test'})
        with self.assertRaisesRegex(ValueError, 'Stale decision'):
            steps.final_decisions({**new['request'], 'input': {**new['request']['input'], 'category_id': 'test'}}, record)

    def test_paused_replacement_only_after_exact_unpublished_rebind(self):
        for occupied in (False, True):
            with self.subTest(occupied=occupied), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                op = operation('draft')
                req = deepcopy(op['request'])
                replacement = operation('integrate')
                op.update(origin=ORIGIN, replacement=replacement, events=[['t', 'original']], automatic=True)
                evidence = dict(sha=ORIGIN, parents=[dict(sha=MAIN)], message=fw.origin_message(req, op['execution']))
                def head(_, ref):
                    return MAIN if ref.endswith('main') else WORK if '/pw/' in ref else PRODUCT if occupied else None
                with (live_refs(head), patch.object(fw.pw, 'api', return_value=evidence),
                      patch.object(prep, 'predecessor'), patch.object(fw, 'compatible'),
                      patch.object(fw.prs, 'lookup', return_value=None), patch.object(prep, 'writer'),
                      patch.object(prep, 'rebind') as rebind):
                    writer = fw.Writer(root)
                    save = Mock()
                    if occupied:
                        with self.assertRaisesRegex(ValueError, 'nicht eindeutig'):
                            writer._advance(op, save, root, None)
                        rebind.assert_not_called()
                        save.assert_not_called()
                        self.assertEqual(op['origin'], ORIGIN)
                    else:
                        writer._advance(op, save, root, None)
                        rebind.assert_called_once()
                        save.assert_called_once()
                        self.assertNotIn('replacement', op)
                        self.assertIsNone(op['origin'])
                        self.assertEqual(op['events'], [['t', 'original']])
                        self.assertEqual(op['execution']['scope'], 'integrate')

    def test_replacement_does_not_overwrite_original_pair_published_in_race(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            op = operation('draft')
            req = deepcopy(op['request'])
            op.update(origin=ORIGIN, replacement=operation('integrate'), automatic=True)
            evidence = dict(sha=ORIGIN, parents=[dict(sha=MAIN)], message=fw.origin_message(req, op['execution']))
            successor = 'e'*40
            def head(_, ref):
                return MAIN if ref.endswith('main') else successor if '/pw/' in ref else PRODUCT
            with (live_refs(head), patch.object(fw.pw, 'api', return_value=evidence),
                  patch.object(fw.remote, 'owner', return_value=fw.reader.digest(req)),
                  patch.object(fw.pw, 'remote_record'),
                  patch.object(fw.pw, 'bound_record', return_value=dict(state='registered', integration={'commit': PRODUCT})),
                  patch.object(prep, 'rebind') as rebind):
                fw.Writer(root)._advance(op, Mock(), root, None)
                rebind.assert_not_called()
                self.assertNotIn('replacement', op)
                self.assertEqual(op['execution']['scope'], 'draft')
                self.assertEqual(op['request'], req)
                self.assertEqual(op['origin'], ORIGIN)

    def test_explicit_category_resume_preserves_old_decisions_and_applies_only_to_exact_generation(self):
        job, work, category = fw.CATEGORY_AMENDMENT
        record = fw.current.upgrade(brief_job(job, MAIN))
        record.update(format=fw.current.findings.PUBLISHED, category_id=None, state='background_review',
                      qualification={'facts': {}}, test_only=False)
        op = fw.decision(job, record, MAIN, work, '1' * 64, 'none', 'integrate', 'gh', {})
        original = deepcopy(op)
        with tempfile.TemporaryDirectory() as tmp:
            service = Mock()
            service.repository.state = Path(tmp)
            service.inbox = None
            service.stopping = False
            service.lock = threading.RLock()
            controller = final.Final(service)
            controller.orders[job] = deepcopy(op)
            controller.save_view()
            self.assertEqual(controller.view[0]['resume_category'], category)
            with patch.object(controller, 'start_worker'):
                controller.action('resume', {'job': job})
            saved = final.Final(service).orders[job]
            self.assertEqual(saved['category_amendment']['category_id'], category)
            catalog = dict(format='picross-categories-v1',
                           categories=[dict(id=category, name='Mythen & Fantasie', order=1)])
            replacement = fw.category_replacement(saved, record, MAIN, catalog)
            self.assertEqual(replacement['execution']['scope'], original['execution']['scope'])
            self.assertEqual(replacement['request']['record_sha256'], original['request']['record_sha256'])
            self.assertEqual(replacement['request']['input']['finding_decisions'],
                             original['request']['input']['finding_decisions'])
            self.assertEqual(replacement['request']['input']['decisions'][0], original['request']['input']['decisions'][0])
            self.assertEqual(steps.final_decisions(replacement['request'], record)['category_id'], category)
            self.assertIsNone(record['category_id'])
            self.assertEqual(steps.final_decisions(replacement['request'], record)['selected'],
                             steps.final_decisions(original['request'], record)['selected'])
            with self.assertRaisesRegex(ValueError, 'Unknown category_id'):
                fw.category_replacement(saved, record, MAIN, dict(catalog, categories=[]))
            for changed in ({'job': JOB}, {'expected': WORK}, {'input': {**op['request']['input'], 'category_id': 'test'}}):
                self.assertIsNone(fw.resume_category({**saved, 'request': {**saved['request'], **changed}}))
            self.assertIsNone(fw.resume_category({**saved, 'product': PRODUCT}))
            self.assertIsNone(fw.resume_category({**saved, 'step': 'pull'}))

    def test_atomic_completion_last_basis_check_distinguishes_foreign_refs(self):
        successor, newer = 'e'*40, 'f'*40
        for main, work, product, exception in (
                (newer, WORK, PRODUCT, fw.pw.BasisAdvanced),
                (MAIN, newer, PRODUCT, fw.git.RefConflict),
                (newer, WORK, newer, fw.git.RefConflict)):
            with self.subTest(main=main, work=work, product=product):
                def ref(_, name):
                    return main if name.endswith('/main') else work if '/pw/' in name else product
                with (patch.object(fw.git, 'git', side_effect=[WORK.encode(), MAIN.encode()]) as command,
                      patch.object(fw.git, 'check_range'), live_refs(ref),
                      self.assertRaises(exception)):
                    fw.git.publish_completion(Path('.'), JOB, successor, WORK, ORIGIN, MAIN, previous_product=PRODUCT)
                self.assertEqual(command.call_count, 2)  # No push on any mismatch.

    def test_basis_exception_requires_confirmed_fast_forward(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            op = operation('draft')
            for actual in (MAIN, 'e'*40):
                with (self.subTest(actual=actual), patch.object(fw.pw, 'select_token', return_value='synthetic'),
                      patch.object(fw.pw, 'api', return_value=dict(full_name=fw.pw.REPO,
                                   id=fw.reader.REPOSITORIES[fw.pw.REPO], permissions={'push': True})),
                      patch.object(fw.ws, 'store_for', return_value=(root, root)),
                      patch.object(fw.Writer, '_advance', side_effect=fw.pw.BasisAdvanced('Main changed')),
                      patch.object(fw.git, 'remote_head', return_value=actual),
                      patch.object(fw.git, 'git'), patch.object(fw.ws, 'git')):
                    with self.assertRaises(fw.pw.BasisAdvanced if actual == MAIN else fw.MainChanged):
                        fw.Writer(root).advance(op, Mock())

    def test_substituted_committed_bytes_block_before_completion(self):
        with patch('tools.ci_production_plan.changed_metadata', return_value={'game/file': ('000000','100644','A')}), \
             patch.object(fw.git, 'blob_batch', return_value={PRODUCT + ':game/file': b'other'}), \
             patch.object(fw.git, 'git', return_value=b'other'):
            with self.assertRaisesRegex(ValueError, 'bytes differ'):
                steps.verify_delivery(Path('.'), JOB, MAIN, PRODUCT, {'game/file': fw.io.checksum(b'approved')},
                                      repository=fw.pw.REPO)

    def test_retired_job_is_rejected_for_both_final_scopes(self):
        for scope in ('draft', 'integrate'):
            with self.subTest(scope=scope), self.assertRaisesRegex(ValueError, 'ID is reserved'):
                fw.check_scope(fw.work_refs.RETIRED_JOB, scope)

    def test_pr_scope_and_ci_gate(self):
        for job, scope in ((JOB, 'draft'), (JOB, 'integrate')):
            with self.subTest(job=job, scope=scope):
                op = operation(scope, job)
                op.update(origin=ORIGIN, step='pull', work=WORK, product=PRODUCT)
                req = op['request']
                repo = {'full_name': fw.pw.REPO, 'id': fw.reader.REPOSITORIES[fw.pw.REPO]}
                pr = {'number': 7, 'state': 'open', 'draft': True, 'merged': False,
                      'head': {'ref': fw.prs.product_branch(job), 'sha': PRODUCT, 'repo': repo},
                      'base': {'ref': 'main', 'sha': MAIN, 'repo': repo},
                      'body': fw.reader.marker(job, fw.reader.digest(req))}
                origin = {'sha': ORIGIN, 'parents': [{'sha': MAIN}],
                          'message': fw.origin_message(req, op['execution'])}
                def read(path, *args):
                    self.assertFalse(args, 'Unexpected remote mutation')
                    return origin if path == 'git/commits/'+ORIGIN else deepcopy(pr)
                with patch.object(fw.pw, 'api', side_effect=read), patch.object(fw.prs, 'lookup', return_value=pr), \
                     live_refs(lambda _, ref: MAIN if ref.endswith('main')
                               else PRODUCT if 'integrate-' in ref else WORK), \
                     patch.object(fw, 'delivery_note', return_value='Lieferung'), \
                     patch.object(fw.final_pr, 'receipt'), patch.object(fw.remote, 'workflow', return_value=17), \
                     patch.object(fw.prs, 'ci_status', return_value={'status':'checks-incomplete'}):
                    writer = fw.Writer(Path('.'))
                    writer._advance(op, Mock(), Path('.'), None)
                    self.assertEqual(op['step'], 'draft-note' if scope == 'draft' else 'ci')
                    if scope == 'draft':
                        writer._advance(op, Mock(), Path('.'), None)
                        self.assertEqual(op['step'], 'draft')
                    with self.assertRaisesRegex(ValueError, 'Befugnis' if scope == 'draft' else 'Pflichtprüfung'):
                        writer._advance(op, Mock(), Path('.'), None)
                    pr['head']['sha'] = 'e'*40
                    with self.assertRaisesRegex(ValueError, 'Foreign product PR'):
                        writer._advance(op, Mock(), Path('.'), None)

    def test_unpublished_main_change_keeps_declarations_across_restart(self):
        for competing in (False, True):
            with self.subTest(competing=competing), tempfile.TemporaryDirectory() as tmp:
                service = Mock()
                service.repository.state = Path(tmp)
                op = operation('draft')
                op['origin'] = ORIGIN
                req = deepcopy(op['request'])
                new_main = 'e'*40
                origin = dict(sha=ORIGIN, parents=[dict(sha=MAIN)], message=fw.origin_message(req, op['execution']))
                fw.current._atomic(Path(tmp), final.STATE, fw.current.encoded({JOB:op}))
                controller = final.Final(service)
                def head(_, ref):
                    if ref.endswith('main'):
                        return new_main
                    if '/pw/' in ref:
                        return WORK
                    return PRODUCT if competing else None
                with (live_refs(head), patch.object(fw.pw, 'api', return_value=origin),
                      patch.object(prep, 'predecessor'), patch.object(fw, 'compatible'), patch.object(fw.git, 'git'),
                      patch.object(fw.ws, 'git'), patch.object(fw.prs, 'lookup', return_value=None),
                      patch.object(prep, 'writer'), patch.object(prep, 'rebind') as rebind, patch.object(fw.remote, 'owner', return_value='foreign')):
                    if competing:
                        with self.assertRaisesRegex(ValueError, 'nicht bestätigt'):
                            controller.writer._advance(controller.orders[JOB], controller.save, Path(tmp), None)
                        rebind.assert_not_called()
                    else:
                        controller.writer._advance(controller.orders[JOB], controller.save, Path(tmp), None)
                        rebind.assert_called_once()
                saved = final.Final(service).orders[JOB]
                self.assertEqual(saved['request'], req if competing else {**req, 'main':new_main, 'tools':new_main})
                self.assertEqual(saved['execution'], op['execution'])
                self.assertEqual(saved['origin'], ORIGIN if competing else None)

    def test_first_commit_and_completion_survive_interruption(self):
        from tools.test_production_remote import RemoteTests, fixtures
        case = RemoteTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        f = case.f
        f.input = fixtures.make(f.work/'final-input')
        f.incoming = fw.io.json_bytes((f.input/'manifest.json').read_bytes(), fw.current.LIMIT)
        f.job = fixtures.with_info(f.job)
        f.publish()
        f.approved()
        expected = fw.pw.push_job(f.root, case.job, None)
        req = case.req('step5', expected, {'background':'none', 'decisions':[]}, issue=None, format='pw-remote-v2')
        local = lambda: fw.remote.local_step5(case.area, req, 'env', 'synthetic-token', lambda: None)
        with patch.object(fw.current, 'complete', side_effect=ConnectionError('interrupt after commit')):
            with self.assertRaisesRegex(ConnectionError, 'after commit'):
                local()
        _, db, data = prep.layout(case.area, req)
        commit = prep.saved(data, req)['product']
        path = steps.plans.product_path(req['repository'], case.job)
        self.assertEqual(fw.git.git(db, 'show', commit + ':' + path), fw.current.encoded(steps.package(req)))
        self.assertEqual(fw.ws.git(db, 'show', '-s', '--format=%P', commit), case.main)
        with patch.object(fw.pw, 'push_job', side_effect=ConnectionError('interrupt before push')):
            with self.assertRaisesRegex(ConnectionError, 'before push'):
                local()
        self.assertEqual(prep.saved(data, req)['completion']['record']['integration']['commit'], commit)
        # End a publisher process after it has claimed its journal but before the atomic push.
        with patch.object(fw.git, 'publish_completion', side_effect=ConnectionError('interrupt with journal')):
            with self.assertRaisesRegex(ConnectionError, 'with journal'):
                local()
        private = fw.ws.gitdir(data)
        self.assertTrue((private / prep.publication.JOURNAL).exists())
        fixtures.git(f.root, 'commit', '--allow-empty', '-qm', 'independent main advance')
        case.main = fixtures.git(f.root, 'rev-parse', 'HEAD')
        fixtures.git(f.root, 'push', str(case.repo), case.main + ':refs/heads/main')
        with fw.pw.publisher_auth('env', 'synthetic-token'), fw.current.qualification.operation():
            prep.rebind(case.area, req, case.main)
        self.assertFalse((private / prep.publication.JOURNAL).exists())
        req = {**req, 'main': case.main, 'tools': case.main}
        with patch.object(fw.pw, 'push_job', side_effect=ConnectionError('new basis')):
            with self.assertRaisesRegex(ConnectionError, 'new basis'):
                local()
        commit = prep.saved(data, req)['product']
        path = steps.plans.product_path(req['repository'], case.job)
        self.assertEqual(fw.git.git(db, 'show', commit + ':' + path), fw.current.encoded(steps.package(req)))
        self.assertEqual(fw.ws.git(db, 'show', '-s', '--format=%P', commit), case.main)
        with patch.object(fw.current, 'complete', side_effect=AssertionError('repeated completion')):
            def interrupt(point):
                if point == 'head':
                    raise ConnectionError('pair already published')
            with patch.object(prep.publication, 'checkpoint', side_effect=interrupt):
                with self.assertRaisesRegex(ConnectionError, 'pair already published'):
                    local()
            with patch.object(fw.pw, 'push_job', side_effect=AssertionError('repeated push')):
                self.assertEqual(local()['head'], commit)
                self.assertEqual(local()['head'], commit)
        self.assertIsNone(prep.saved(data, req))

    def test_missing_category_can_finalize_original_published_assets(self):
        from tools.test_production_remote import RemoteTests, fixtures
        case = RemoteTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        f = case.f
        f.input = fixtures.make(f.work/'final-input')
        f.incoming = fw.io.json_bytes((f.input/'manifest.json').read_bytes(), fw.current.LIMIT)
        f.job['category_id'] = None
        f.job = fixtures.with_info(f.job)
        f.publish()
        f.approved()
        expected = fw.pw.push_job(f.root, case.job, None)
        raw = fw.pw.remote_record(expected, case.job)
        record = fw.pw.bound_record(raw, case.job)
        prior = case.req('step5', expected, {'background':'none', 'decisions':[]}, issue=None, format='pw-remote-v2')
        with self.assertRaisesRegex(ValueError, 'Category missing'):
            fw.remote.local_step5(case.area, prior, 'env', 'synthetic-token', lambda: None)
        # Reproduce the legacy local private state after approval failed in the registry.
        with fw.pw.publisher_auth('env', 'synthetic-token'), fw.current.qualification.operation():
            with self.assertRaisesRegex(ValueError, 'Invalid category'):
                prep.prepare(case.area, prior, 'env', 'synthetic-token', lambda: None)
            prep.rebind(case.area, prior, case.main)
        with (patch.object(fw.work_refs, 'FIXTURE', True),
              patch.object(fw, 'CATEGORY_AMENDMENT', (case.job, expected, 'test'))):
            old = fw.decision(case.job, record, case.main, expected, fw.io.checksum(raw), 'none',
                              'draft', 'env', {})
            old['category_amendment'] = dict(category_id='test', actor='PW-Nutzer',
                                             timestamp_utc='2026-12-20T12:00:00Z')
            catalog = fw.io.json_bytes((f.root / 'content/categories.json').read_bytes(), fw.categories.MAX_BYTES)
            op = fw.category_replacement(old, record, case.main, catalog)
        result = fw.remote.local_step5(case.area, op['request'], 'env', 'synthetic-token', lambda: None)
        completed = fw.pw.bound_record(fw.pw.remote_record(result['work'], case.job), case.job)
        self.assertEqual(completed['category_id'], 'test')
        self.assertEqual(completed['info']['subject']['category_id'], 'test')
        self.assertEqual(completed['info']['draft'], record['info']['draft'])
        self.assertEqual(completed['selected'], record['selected'])
        self.assertEqual(completed['info']['generation'], record['info']['generation'] + 1)

    def test_effective_rules_require_fresh_access_and_actual_gates(self):
        rules = fw.final_pr
        req = dict(repository=fw.pw.REPO, main=MAIN)
        pr = dict(node_id='P', number=5, head=dict(sha=PRODUCT), merge_commit_sha=WORK)
        ci = dict(head=PRODUCT, base=MAIN, test_merge=WORK)
        api = {'branches/main': dict(name='main', commit=dict(sha=MAIN), protected=False,
                   protection=dict(required_status_checks=dict(contexts=[], checks=[]))),
               'rules/branches/main?per_page=100&page=1': []}
        gate = dict(id='P', number=5, repository=dict(nameWithOwner=fw.pw.REPO), baseRefName='main',
                    headRefOid=PRODUCT, baseRefOid=MAIN, mergeable='MERGEABLE', mergeStateStatus='CLEAN',
                    reviewDecision=None, baseRef=dict(branchProtectionRule=None))
        def get(path):
            v = api[path]
            if isinstance(v, Exception):
                raise v
            return v
        with (patch.object(fw.github_rest,'pull_gate',return_value=dict(data=dict(node=gate))),
              patch.object(fw.pw,'api',side_effect=get)):
            self.assertFalse(rules.merge_rules(req, pr, ci)['protected'])
            key = 'rules/branches/main?per_page=100&page=1'
            api[key] = PermissionError('403')
            with self.assertRaises(PermissionError):
                rules.merge_rules(req, pr, ci)
            api['branches/main']['protected'] = True
            api[key] = [dict(type='pull_request', parameters=dict(required_approving_review_count=1))]
            with self.assertRaisesRegex(ValueError, 'Freigabe'):
                rules.merge_rules(req, pr, ci)
            gate['reviewDecision'] = 'APPROVED'
            api[key].append(dict(type='required_status_checks', parameters=dict(required_status_checks=[
                dict(context='additional',integration_id=5)])))
            with patch.object(rules,'check_context',return_value=[False]):
                with self.assertRaisesRegex(ValueError, 'additional'):
                    rules.merge_rules(req, pr, ci)
            api[key][0]['parameters']['required_review_thread_resolution'] = True
            threads = dict(id='P', baseRefOid=MAIN, headRefOid=PRODUCT,
                           reviewThreads=dict(nodes=[dict(isResolved=False)], pageInfo=dict(hasNextPage=False)))
            with patch.object(fw.github_rest, 'review_threads', return_value=dict(data=dict(node=threads))):
                with self.assertRaisesRegex(ValueError, 'Reviewdiskussion'):
                    rules.merge_rules(req, pr, ci)
            api[key][0]['parameters']['required_review_thread_resolution'] = False
            with patch.object(rules,'check_context',return_value=[True]):
                self.assertEqual(rules.merge_rules(req, pr, ci)['checks'], ['additional'])

    def test_comment_readback_after_lost_create_or_update(self):
        op = operation('integrate')
        op.update(pr=7, origin=ORIGIN, product=PRODUCT, merge=WORK)
        req = op['request']
        repo = dict(full_name=fw.pw.REPO, id=fw.reader.REPOSITORIES[fw.pw.REPO])
        pr = dict(number=7, state='closed', merged=True, merged_at='2026-01-01', merge_commit_sha=WORK,
                  head=dict(ref=fw.prs.product_branch(JOB), sha=PRODUCT, repo=repo),
                  base=dict(ref='main', sha=MAIN, repo=repo), body=fw.reader.marker(JOB,fw.reader.digest(req)))
        comments = []
        writes = []
        def api(path, method='GET', value=None):
            if path == 'pulls/7':
                return pr
            if method == 'GET':
                self.assertEqual(path, 'issues/7/comments?per_page=100&page=1')
                return deepcopy(comments)
            writes.append(method)
            if method == 'POST':
                self.assertEqual(path, 'issues/7/comments')
                comments.append(dict(id=9,user=dict(login='writer'),body=value['body']))
            else:
                self.assertEqual(path, 'issues/comments/9')
                comments[0]['body'] = value['body']
            raise ConnectionError('lost response')
        with patch.object(fw.pw, 'api', side_effect=api), patch.object(fw.github_rest, 'viewer_login', return_value='writer'):
            for body in ('remaining release 41', 'retirement complete'):
                fw.final_pr.receipt(req, op, 'closure', body)
                fw.final_pr.receipt(req, deepcopy(op), 'closure', body)
                self.assertEqual(len(comments), 1)
                self.assertTrue(comments[0]['body'].endswith(body))
        self.assertEqual(writes, ['POST','PATCH'])

    def test_retirement_survives_restart_without_catalog(self):
        op = operation('integrate')
        op.update(step='retire', work=WORK, product=PRODUCT, merge='f'*40, pr=7, origin=ORIGIN)
        with tempfile.TemporaryDirectory() as tmp:
            service = Mock()
            service.repository.state = Path(tmp)
            fw.current._atomic(Path(tmp), final.STATE, fw.current.encoded({JOB:op}))
            controller = final.Final(service)
            row, = controller.view
            self.assertTrue(row['resume'])
            self.assertEqual(row['step'], 'retire')
            self.assertIn('Integriert',row['label'])
            origin = dict(sha=ORIGIN, parents=[dict(sha=MAIN)], message=fw.origin_message(op['request'], op['execution']))
            with live_refs(lambda _, ref: MAIN), patch.object(fw.pw, 'api', return_value=origin), \
                 patch.object(fw.pw, 'observe', return_value=dict(work_head=None, tag_anchor=None, release_id=None)), \
                 patch.object(fw.final_pr, 'receipt') as receipt, patch.object(fw.remote, 'retire', side_effect=[OSError('offline'), 'closed']) as retire:
                with self.assertRaises(OSError):
                    controller.writer._advance(controller.orders[JOB], controller.save, Path(tmp), None)
                for step in ('retire-note', 'retire', 'close-note'):
                    restored = final.Final(service)
                    self.assertEqual(restored.orders[JOB]['step'], step)
                    self.assertEqual(restored.view[0]['step'], step)
                    restored.writer._advance(restored.orders[JOB], restored.save, Path(tmp), None)
                self.assertGreaterEqual(receipt.call_count, 2)
                self.assertEqual(restored.orders[JOB]['step'], 'done')
                self.assertEqual(final.Final(service).view[0]['step'], 'done')
                self.assertEqual(retire.call_count, 2)
