"""Bounded regressions for the activated Drive receiver."""
from copy import deepcopy
from io import BytesIO
import json
import subprocess
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import threading
from uuid import uuid4

from PIL import Image
from tests.puzzle_production.current_fixtures import brief_job
from tools.production_workspace import inbox_contract as contract, inbox_files as files
from tools.production_workspace.inbox import Inbox
from tools.puzzle_production import current_authoring as current, current_content as content


class TemplateIntakeTests(unittest.TestCase):
    def test_internal_originals(self):
        from tests.puzzle_production.test_current_authoring import OfferIntakeTests
        from tools import production_internal as core
        c = OfferIntakeTests()
        c.setUp()
        self.addCleanup(c.doCleanups)
        root = c.root('pair')
        order, raw, png = c.internal_order(root)
        for field in ('rights', 'preview', 'hash', 'judgment', 'revision', 'slot', 'same'):
            images = deepcopy(order['images'])
            item = images[0]
            asset = item['asset']
            data = png
            if field == 'rights':
                asset['rights']['usage_basis'] = ''
            elif field == 'preview':
                item['preview_sha256'] = '0' * 64
            elif field == 'hash':
                asset['file']['sha256'] = '0' * 64
            elif field == 'judgment':
                del asset['review']['Q-M02']
            elif field == 'slot':
                item['slot'] = 'B'
            elif field == 'same':
                data = dict(png, A=png['B'])
                asset['file'] = content.ref(asset['file']['file'], data['A'])
                item['preview_sha256'] = images[1]['preview_sha256']
            item['binding'] = c.offers.template_binding(json.loads(raw), asset, 2 if field == 'revision' else 1)
            with self.subTest(field=field), self.assertRaises(ValueError):
                core.run(dict(order, images=images), raw, root, synthetic=True, originals=data)
            if field != 'same':
                with self.subTest(inbox=field), self.assertRaises(ValueError):
                    c.local(root, c.order(raw, images=images), raw)
            self.assertEqual((root/c.path).read_bytes(), raw)
        with self.assertRaises(ValueError):
            core.run(order, raw, root, originals=png)
        for change in (dict(test_only=False), dict(record=json.loads(raw)), dict(raster_flow='pw-raster/v1'),
                       dict(raster_flow=None), dict(puzzle_id='pz-other')):
            with self.assertRaises(ValueError):
                core.run(dict(order, **change), raw, root, synthetic=True, originals=png)

    def test_bound_correction_and_assignment(self):
        from tests.puzzle_production.test_current_authoring import OfferIntakeTests
        c = OfferIntakeTests()
        c.setUp()
        self.addCleanup(c.doCleanups)
        root = c.root('intake')
        c.start_offer(root)
        c.templates(root)
        report = c.execute_offer(root, status={})
        basis = report['pair'][0]
        raw = (root/c.path).read_bytes()
        failed = c.order(raw, correction=basis, images=[], image_corrections=2)
        c.local(root, failed, raw)
        raw = (root/c.path).read_bytes()
        image = c.extra(raw)
        image['asset']['label'] = 'Korrektur von A · Wider bird'
        ref = dict(id='C', sha256=image['asset']['file']['sha256'], revision=1, binding=image['binding'])
        assignment = dict(c.assignment(report, 'A', 'B'), pair=[ref, report['pair'][1]])
        order = c.order(raw, correction=basis, images=[image], image_corrections=4, assignment=assignment)
        for invalid in (dict(order, image_corrections=1), dict(order, image_corrections=5),
                        dict(order, correction=dict(basis, revision=2)), dict(order, images=[dict(image, slot='A')])):
            with self.assertRaises(ValueError):
                c.local(root, invalid, raw)
        delivery = c.delivery(order, raw)
        forged = deepcopy(delivery)
        forged['request']['record']['offer']['pair'].reverse()
        with self.assertRaises(ValueError):
            c.receive(root, order, raw, forged)
        self.assertEqual(raw, (root/c.path).read_bytes())
        c.receive(root, order, raw, delivery)
        self.assertEqual(c.receive(root, order, raw, delivery)['status'], 'reused')
        with self.assertRaises(ValueError):
            c.receive(root, order, raw, c.delivery(order, raw))
        saved = c.execute_offer(root, status={})
        self.assertEqual(saved['pair'], assignment['pair'])
        self.assertEqual(saved['templates']['A']['reference'], basis)
        self.assertEqual(saved['used']['image_corrections'], 4)
        self.assertTrue(saved['image_blocker'])
        raw = (root/c.path).read_bytes()
        with self.assertRaisesRegex(ValueError, 'limit reached'):
            c.local(root, c.order(raw, correction=ref, images=[], image_corrections=4), raw)
        update = c.reassessment(raw, 'C')
        for field in ('binding', 'preview_sha256'):
            with self.assertRaises(ValueError):
                c.local(root, c.order(raw, reassess=dict(update, **{field: '0'*64})), raw)


class InboxTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / 'input'
        self.folder.mkdir()
        state = self.root / 'state'
        state.mkdir()
        self.service = SimpleNamespace(repository=SimpleNamespace(state=state), lock=threading.RLock(), active_jobs={})
        self.inbox = Inbox(self.service)
        self.inbox.data['folder'] = {'directory': str(self.folder), 'id': 'fixture'}
        # These fixtures cover the legacy order format; the v4 first delivery is covered separately.
        self.enterContext(patch.object(current.work_assets.work_refs, 'EXTERNAL_NEW_JOBS', False))
        job = current.upgrade(brief_job('pz-current', 'a'*40))
        job['state'] = 'reveal_review'
        img = Image.new('RGBA', (10, 10))
        img.putpixel((5, 5), (0, 0, 0, 255))
        stream = BytesIO()
        img.save(stream, format='PNG')
        self.png = stream.getvalue()
        delivery = str(uuid4())
        self.filename = delivery + '--1.png'
        self.manifest = delivery + '.json'
        ref = content.ref('content/authoring/pz-current/data/reveal.png', self.png)
        job['assets'].append({'id': 'one', 'role': 'reveal', 'label': 'Original', 'file': ref, 'review': {}, 'rights': None})
        self.order = {'request_id': str(uuid4()), 'puzzle_id': job['puzzle_id'], 'phase': 'reveal', 'intent': 'offer',
                      'source': {'main_commit': job['source_commit'], 'work_head': None, 'record_sha256': None},
                      'limits': deepcopy(job['budgets']['limits']), 'brief': job['brief'], 'test_only': True,
                      'step': 'scan', 'files': {}, 'status': ''}
        self.value = {'format': contract.FORMAT, 'repository': contract.REPOSITORY, 'delivery_id': delivery,
                      **{k: self.order[k] for k in ('request_id','puzzle_id','phase','source')},
                      'request': {'format': current.REQUEST, 'record': job, 'expected': None,
                                  'files': [{'path': ref['file'], 'source': self.filename,
                                             'bytes': ref['bytes'], 'sha256': ref['sha256']}]}}
        self.inbox.data['orders'][job['puzzle_id']] = self.order

    def deliver(self):
        (self.folder / self.manifest).write_bytes(current.encoded(self.value))

    def test_first_incomplete_offer_records_exhausted_budget(self):
        from tests.puzzle_production.current_fixtures import checkout
        from tests.puzzle_production.test_current_authoring import judgment

        root = checkout(self.root / 'checkout')
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        request = self.value['request']
        request['record']['budgets']['used']['image_corrections'] = 2
        request['record']['assets'][0].update(
            rights=dict.fromkeys(('author', 'usage_basis', 'source', 'changes'), 'Synthetic test'),
            review=judgment(current.CRITERIA['reveal']))
        self.inbox.save()
        self.deliver()
        (self.folder / self.filename).write_bytes(self.png)

        resumed = Inbox(self.service)
        order = resumed.data['orders']['pz-current']
        self.assertEqual(order['source'], self.order['source'])
        received = resumed.receive(order, self.folder)['request']
        contract.delta(order, received, None)
        built = current.build(received, resumed.stage(order), root)

        stored = current.validate(json.loads((root / built['record']).read_bytes()))
        self.assertEqual(stored['budgets'], request['record']['budgets'])
        self.assertEqual(stored['state'], 'reveal_review')
        self.assertIsNone(stored['selected']['reveal'])
        self.assertEqual(stored['decisions'], [])
        original, = stored['assets']
        self.assertEqual((root / original['file']['file']).read_bytes(), self.png)
        fact, = stored['qualification']['facts'].values()
        self.assertEqual((fact['mime'], fact['missing']), ('image/png', []))
        self.assertTrue(current.Checked(stored, lambda name, limit: contract.io.read(root, name, limit))
                        .qualified(original['id']))

    def test_wait_preserves_staged_order_and_rechecks_authority(self):
        from tools.puzzle_production import writer_wait
        self.deliver()
        (self.folder / self.filename).write_bytes(self.png)
        def waiting(order, request, stage, save):
            with writer_wait.acquisition(writer_wait.REMOTE) as (busy, _):
                busy()
        self.inbox.writer.publish = waiting
        with patch.object(writer_wait, 'LIMIT', 0):
            self.inbox.advance(self.order)
        self.assertIn('belegt/Timeout', self.order['status'])
        self.assertEqual((self.inbox.stage(self.order) / self.filename).read_bytes(), self.png)
        self.assertEqual(self.order['source'], self.value['source'])
        self.assertTrue(self.order['paused'])

        def revoked(order, request, stage, save):
            from tools.production_workspace.inbox import STATE
            path = self.inbox.root / STATE
            state = json.loads(path.read_bytes())
            state['orders'].pop(order['puzzle_id'])
            path.write_bytes(current.encoded(state))
            writer_wait.validate()
            self.fail('revoked order admitted')
        self.inbox.writer.publish = revoked
        self.order['paused'] = False
        self.inbox.advance(self.order)
        self.assertNotIn(self.order['puzzle_id'], Inbox(self.service).data['orders'])
        self.assertEqual((self.inbox.stage(self.order) / self.filename).read_bytes(), self.png)

    def test_arrival_restart_and_exact_snapshot(self):
        self.deliver()
        with self.assertRaises(files.Waiting):
            self.inbox.receive(self.order, self.folder)
        with (self.folder / self.filename).open('wb') as f:
            f.write(self.png[:8])
        with self.assertRaises(files.Waiting):
            self.inbox.receive(self.order, self.folder)
        restarted = Inbox(self.service)
        order = restarted.data['orders']['pz-current']
        (self.folder / self.filename).write_bytes(self.png)
        v = restarted.receive(order, self.folder)
        contract.delta(order, v['request'], None)
        (self.folder / self.filename).write_bytes(b'x'*len(self.png))
        self.assertEqual((restarted.stage(order)/self.filename).read_bytes(), self.png)
        with self.assertRaises(ValueError):
            restarted.receive(order, self.folder)
        with self.assertRaises(ValueError):
            files.retire(self.folder, self.filename, order['files'][self.filename])
        self.assertTrue((self.folder / self.filename).exists())

    def prepare_service(self):
        self.service.repository.remote = 'https://github.com/venomenon328/picross.git'
        self.service.repository.local = SimpleNamespace(root=self.root / 'git')
        self.service.operation = threading.Lock()
        self.service.acquire_operation = self.service.operation.acquire
        self.service.status = Mock(return_value={'snapshot': 'snapshot', 'remote_confirmed': True,
                                                'completion': {'main_commit': 'a' * 40}})
        repo = self.service.removal = Mock()
        repo.main_state.return_value = {'commit': 'a' * 40, 'registered': False, 'revisions': []}
        repo.remote_head.return_value = None
        repo.availability.return_value = None
        self.inbox.writer.check_access = Mock()
        probe = patch.object(type(self.inbox.writer), 'check_first')
        self.first_probe = self.enterContext(probe)

    def new_start(self):
        draft = str(uuid4())
        return {'snapshot': 'snapshot', 'jid': '', 'draft_id': draft, 'first': contract.first_order(draft), 'action': 'continue',
                'candidate': '', 'expected': '', 'findings': '{}',
                'inputs': {'brief': 'Fuchs', 'notes': 'Im Profil', 'parameters': '', 'context': '',
                           'feedback': '', 'reference': '', 'grid': ['Breite: exakt 17 Zellen.']}}

    def loopback_probe(self, mode, *args):
        from tools.production_workspace.server import Server
        self.service.stopping = False
        self.service.final = None
        self.service.secret = 'test-session'
        self.service.workers = threading.BoundedSemaphore(4)
        self.service.image_workers = threading.BoundedSemaphore(2)
        self.service.inbox = self.inbox
        server = Server(self.service)
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.02})
        thread.start()
        try:
            probe = Path(__file__).parent / 'production_workspace/check_ui_loading.cjs'
            result = subprocess.run(['node', str(probe), server.origin, self.service.secret, '[]', mode, *args],
                                    cwd=probe.parents[2], timeout=25, capture_output=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return json.loads(result.stdout.strip())
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def prompt_data(self, prompt, label):
        return json.JSONDecoder().raw_decode(prompt.split(label + ': ', 1)[1])[0]

    def assert_producer_binding(self, order):
        prompt = order['prompt']
        binding = self.prompt_data(prompt, 'Auftragsbindung')
        for key in ('request_id', 'puzzle_id', 'phase', 'intent', 'source'):
            self.assertEqual(binding[key], order[key])
        self.assertEqual(self.prompt_data(prompt, 'Drive-Eingang'),
                         {'root_id': order['folder']['id'], 'child': order['child']})
        main_url = 'https://github.com/venomenon328/picross/blob/' + order['source']['main_commit']
        self.assertIn(main_url + '/AGENTS.md', prompt)
        self.assertIn(main_url + '/docs/production/cards/GEMEINSAM.md', prompt)
        self.assertIn('PW weder starten noch steuern', prompt)
        self.assertIn(main_url + '/docs/tools/PW_IMPORT.md', prompt)
        self.assertIn('IMPORT-02/03/04/07', prompt)
        head = order['source']['work_head']
        if head:
            self.assertIn('https://github.com/venomenon328/picross/blob/' + head +
                          '/content/authoring/' + order['puzzle_id'] + '/current/record.json', prompt)
            self.assertNotIn('limits', binding)
        else:
            self.assertIsNone(binding['source']['record_sha256'])
            self.assertNotIn('/current/record.json', prompt)
            self.assertEqual(binding['limits'], order['limits'])
        self.assertNotIn(str(order['folder']['directory']), prompt)
        for unwanted in ('HANDOFF', 'MODEL_SELECTION', 'Draft-PR', 'Squash-Merge', 'trashed=false', 'Ergebnisseiten'):
            self.assertNotIn(unwanted, prompt)
        return binding

    def test_new_producer_prompt_preserves_bound_brief_limits_and_native_reference(self):
        self.prepare_service()
        reference = {'name': 'Fuchs – Vorlage.png', 'bytes': len(self.png),
                     'sha256': contract.io.checksum(self.png)}
        for supplied, image_only in (('', False), (reference, False), (reference, True)):
            with self.subTest(reference=bool(supplied)):
                body = self.new_start()
                if image_only:
                    body['inputs']['brief'] = ''
                body['inputs'].update(notes='Rückenlinie „A“ erhalten.\nZweite Zeile bleibt.', reference=supplied)
                job = self.inbox.action('start', body)['started']
                order = self.inbox.data['orders'][job]
                projected = self.assert_producer_binding(order)
                # New jobs bind v2 and the regular limits before the first record.
                self.assertEqual(set(projected), {'request_id', 'puzzle_id', 'phase', 'intent', 'source', 'brief', 'limits',
                                                  'raster_flow'})
                self.assertEqual(order['limits'], {'raster_candidates': 20, 'repair_rounds': 5, 'image_corrections': 4})
                self.assertEqual(projected['raster_flow'], current.OFFER_FLOW)
                self.assertEqual(projected['brief'], order['brief'])
                self.assertEqual(projected['source']['work_head'], None)
                if supplied:
                    self.assertEqual(self.prompt_data(order['prompt'], 'Native Referenzanlage'), supplied)
                else:
                    self.assertNotIn('Native Referenzanlage:', order['prompt'])
                # The projection must use already bound values, never its own defaults or text cleanup.
                binding = {key: order[key] for key in ('request_id', 'puzzle_id', 'phase', 'intent', 'target',
                           'source', 'brief', 'choice', 'declarations', 'limits')}
                binding = deepcopy(binding)
                binding.update(brief='  Gebundener Text\n\nmit Randabstand.  ',
                               limits={'raster_candidates': 4, 'repair_rounds': 1, 'image_corrections': 3})
                before = deepcopy(binding)
                projected = self.prompt_data(contract.producer_prompt('fixture', binding, supplied), 'Auftragsbindung')
                self.assertEqual(projected['brief'], binding['brief'])
                self.assertEqual(projected['limits'], binding['limits'])
                self.assertEqual(binding, before)

    def test_normal_copy_handshake_through_loopback(self):
        self.prepare_service()
        self.inbox.data['orders'].clear()
        self.inbox.save()
        copied = self.loopback_probe('inbox')
        order, = Inbox(self.service).data['orders'].values()
        self.assertEqual(copied, order['prompt'])
        self.assertEqual(order['puzzle_id'], contract.first_order(order['draft_id'])['puzzle_id'])
        self.assertNotIn(str(self.folder), order['prompt'])
        self.assert_producer_binding(order)

    def test_v2_local_copy_through_loopback(self):
        self.test_normal_copy_handshake_through_loopback()
        order, = Inbox(self.service).data['orders'].values()
        self.assertEqual(order['raster_flow'], current.OFFER_FLOW)
        self.assertIn('V2_1.md', order['prompt'])

    def test_local_v2_context_receipt_and_restart(self):
        self.prepare_service()
        self.inbox.data.update(folder=None, orders={})
        job, head = 'pz-current', 'b' * 40
        record = deepcopy(self.value['request']['record'])
        record.update(format=current.findings.PUBLISHED_V5, test_only=False, state='background_review',
                      source_commit='d' * 40, raster_flow=current.OFFER_FLOW,
                      offer=dict(handover=dict(display=dict(candidate='skyline', revision=2))))
        record['selected'].update(reveal='blue', raster='skyline')
        self.service.selected = Mock(return_value=dict(puzzle_id=job, commit=head, _record=record,
                                     _projection=dict(record=dict(sha256='c' * 64))))
        self.service.removal.remote_head.return_value = head
        body = self.new_start()
        body.pop('first')
        body.update(transport='local', action='resume', jid='row', draft_id='')
        body['inputs'].update(brief='', notes='', grid=[], context='Wolken')
        with patch.dict(record['offer'], context={}):
            with self.assertRaisesRegex(ValueError, 'Rasterrevision'):
                self.inbox.action('start', body)
        self.inbox.action('start', body)
        restarted = Inbox(self.service)
        order = restarted.data['orders'][job]
        self.assertEqual(order['source']['main_commit'], 'a' * 40)
        self.assertNotEqual(record['source_commit'], order['source']['main_commit'])
        self.assertIn('Raster skyline, Revision 2', order['prompt'])
        self.assertIn('Wolken', order['prompt'])
        self.assertIn(str(restarted.root / 'inbox-local' / order['request_id'] / job), order['prompt'])
        self.assertNotIn('Drive-Eingang:', order['prompt'])
        self.assertEqual(restarted.action('start', body)['started'], job)
        self.assertEqual(restarted.data['orders'][job], order)
        restarted.data['folder'] = dict(id='remote')
        del body['transport']
        with self.assertRaisesRegex(ValueError, 'gebundenen Eingang'):
            restarted.action('start', body)

    def test_legacy_copy_through_loopback(self):
        self.prepare_service()
        self.inbox.data['orders'].clear()
        body = self.new_start()
        binding = dict(raster_flow=current.raster_inputs.FLOW, limits=dict(current.raster_inputs.LIMITS))
        self.inbox.data['drafts'][body['draft_id']] = 'pz-old'
        self.inbox.data['cancelled_bindings']['pz-old'] = binding
        body['first'] = contract.first_order(body['draft_id'], 'pz-old', binding)
        self.inbox.action('start', body)
        copied = self.loopback_probe('inbox', 'copy-bound')
        self.assertIn('SCHRITT_1.md', copied)
        self.assertEqual(copied, Inbox(self.service).data['orders']['pz-old']['prompt'])

    def test_producer_prompt_keeps_complete_new_choice_and_finding_declaration(self):
        self.prepare_service()
        self.inbox.data['orders'].clear()
        record = deepcopy(self.value['request']['record'])
        record.update(format=current.findings.PUBLISHED, test_only=False)
        finding = {'target': 'one', 'content': current.findings.identity(record, 'one'), 'id': 'edge',
                   'criterion': 'Q-B03', 'rule': 'edge-quality', 'properties': 'Synthetische Kontur',
                   'context': 'Linke Kante', 'effect': 'Ein Strich bleibt offen', 'extent': 'Ein Detail',
                   'description': 'Synthetischer Kantenbefund', 'method': 'Synthetische Sichtung',
                   'actor': 'Prüfer', 'timestamp_utc': '2026-11-27T09:00:00Z', 'result': 'Warnung', 'decision': None}
        record['findings'] = [finding]
        key = current.findings.binding(finding)
        self.service.removal.remote_head.return_value = 'b' * 40
        self.service.selected = Mock(return_value={'puzzle_id': 'pz-current', 'commit': 'b' * 40,
            '_record': record, '_projection': {'record': {'sha256': 'c' * 64}}})
        self.service.detail = Mock(return_value={'facts': {'candidates': {'one': {
            'missing': [], 'findings': [{'binding': key, 'eligible': True, 'decision': None}]}}}})
        treatment = 'Kontur „A“ bewusst erhalten.\nKeine zusätzliche Linie.'
        body = self.new_start()
        body.pop('first')
        body.update(jid='row', draft_id='', candidate='one',
                    findings=json.dumps({key: {'accepted': True, 'treatment': treatment}}))
        body['inputs'].update(brief='', notes='', parameters='Ohren und Schweif erhalten.',
            grid=['Breite: ungefähr 18 Zellen.', 'Höhe: bisherigen Wunsch ausdrücklich aufheben.'])
        self.inbox.action('start', body)
        order = self.inbox.data['orders']['pz-current']
        projected = self.assert_producer_binding(order)
        self.assertEqual(projected['choice'], order['choice'])
        self.assertEqual(projected['declarations'], order['declarations'])
        self.assertEqual(projected['declarations'][key]['treatment'], treatment)
        self.assertEqual(set(projected['declarations'][key]),
                         {'binding', 'action', 'treatment', 'actor', 'timestamp_utc', 'statement', 'source'})
        self.assertEqual(projected['brief'], order['brief'])
        self.assertNotIn(record['brief'], order['prompt'])
        self.assertNotIn('target', projected)

    def test_resume_current_image_offer_through_loopback(self):
        from tests.puzzle_production.test_current_authoring import decide

        self.prepare_service()
        job, head = 'pz-current', 'b' * 40
        base = deepcopy(self.value['request']['record'])

        def asset(ident, role, color):
            stream = BytesIO()
            Image.new('RGBA', (10, 10), color).save(stream, format='PNG')
            ref = content.ref(f'content/authoring/{job}/data/{ident}.png', stream.getvalue())
            return {'id': ident, 'role': role, 'label': ident, 'file': ref, 'review': {}, 'rights': None}

        for role, action in [('reveal', 'resume-close'), ('motif', 'resume'), ('motif', 'resume-close'),
                             ('reveal', 'assessment'), ('motif', 'assessment')]:
            with self.subTest(role=role, action=action):
                previous = deepcopy(base)
                previous['test_only'] = False
                if action == 'assessment':
                    previous['budgets']['used']['image_corrections'] = 1
                state = previous['state'] = contract.PHASES[role]
                if role == 'motif':
                    previous['selected']['reveal'] = 'one'
                    decide(previous, 'reveal')
                previous['assets'].append(asset('existing', role, 'teal'))
                record = {**previous, 'format': current.findings.PUBLISHED}
                record_hash = contract.io.checksum(current.encoded(record))
                source = {'id': 'row', 'puzzle_id': job, 'revision': 'current', 'commit': head,
                          'source': 'remote', 'ref': 'content/pw/' + job}
                self.service.status.return_value.update(mode='remote', jobs=[source], errors=[], motifs=[
                    {'puzzle_id': job, 'current_job': 'row', 'notes': [], 'versions': [{'sources': ['row']}]}])
                self.service.selected = Mock(return_value={**source, '_record': record,
                    '_projection': {'record': {'sha256': record_hash}}})
                self.service.removal.remote_head.return_value = head
                assets = [{'id': a['id'], 'role': a['role'], 'caption': a['label']} for a in previous['assets']]
                self.service.detail = Mock(return_value={**source, 'branch': source['ref'],
                    'title': 'Fuchs', 'assets': assets,
                    'revision': 'current', 'source_url': 'https://github.com/venomenon328/picross/tree/' + head,
                    'record': {'file': f'content/authoring/{job}/current/record.json'},
                    'facts': {'state': state, 'authoring_version': '0.8.0', 'originals': {'record': record},
                              'published': {**previous['parameters'], 'brief': {'text': previous['brief']}},
                              'blockers': [], 'candidates': {
                        a['id']: {'missing': ['Prüfung offen'] if role == 'motif' and a['role'] == 'motif' else [],
                                  'findings': []} for a in assets}},
                    'offers': [{'id': a['id'], 'kind': role, 'asset_ids': [a['id']], 'label': a['caption']}
                               for a in assets if a['role'] == role]})
                self.service.picture = Mock(return_value=(self.png, 'image/png'))
                receipt = {**self.order, 'phase': role, 'step': 'done', 'result': {'head': head},
                           'source': {**self.order['source'], 'work_head': 'd' * 40}, 'child': job}
                self.inbox.data['orders'][job] = receipt
                self.inbox.save()

                copied = self.loopback_probe('inbox-resume', action)
                order = Inbox(self.service).data['orders'][job]
                self.assertEqual(copied, order['prompt'])
                projected = self.assert_producer_binding(order)
                self.assertFalse({'choice', 'declarations', 'brief'} & projected.keys())
                self.assertNotEqual(order['request_id'], receipt['request_id'])
                self.assertEqual(order['source'], {'main_commit': 'a' * 40, 'work_head': head, 'record_sha256': record_hash})
                expected_intent = 'assessment' if action == 'assessment' else 'offer'
                self.assertEqual((order['intent'], order['phase'], order['child']), (expected_intent, role, job))
                self.assertEqual(order['folder']['id'], 'fixture')
                self.assertIsNone(order['choice'])
                self.assertEqual(order['declarations'], {})
                self.assertEqual(order['brief'], '')
                if action == 'assessment':
                    if role == 'motif':
                        self.assertIn('Bewerte die Motivvorlage existing', copied)
                        self.assertNotIn('Motivvorlagen gemäß', copied)
                    self.assertEqual(order['target'], 'existing')
                    self.assertEqual(order['inputs'], {'brief': '', 'notes': '', 'parameters': '', 'context': '',
                                                       'feedback': '', 'reference': '', 'grid': []})
                    request = {'format': current.REQUEST, 'record': deepcopy(previous),
                               'expected': record_hash, 'files': []}
                    contract.delta(order, request, previous)
                    for field in ('brief', 'assets', 'budgets', 'selected', 'decisions'):
                        self.assertEqual(request['record'][field], previous[field])
                    for change in ('brief', 'budgets', 'assets'):
                        with self.subTest(unauthorized=change):
                            altered = deepcopy(request)
                            if change == 'brief':
                                altered['record']['brief'] += '\nUngesendeter Wunsch'
                            elif change == 'budgets':
                                altered['record']['budgets']['used']['image_corrections'] += 1
                            else:
                                altered['record']['assets'][-1]['file']['sha256'] = 'c' * 64
                            with self.assertRaisesRegex(ValueError, 'Recorddelta|Bewertung ändert Original'):
                                contract.delta(order, altered, previous)
                    continue
                if role == 'motif':
                    self.assertIn('noch ausstehenden Motivvorlagen gemäß Karte 2', copied)
                delivery = deepcopy(previous)
                new = asset('addition', role, 'purple')
                delivery['assets'].append(new)
                delivery_id = str(uuid4())
                ref = new['file']
                request = {'format': current.REQUEST, 'record': delivery, 'expected': record_hash,
                           'files': [{'path': ref['file'], 'source': delivery_id + '--1.png',
                                      'sha256': ref['sha256'], 'bytes': ref['bytes']}]}
                manifest = {'format': contract.FORMAT, 'repository': contract.REPOSITORY,
                            'delivery_id': delivery_id, 'request': request,
                            **{key: order[key] for key in ('request_id', 'puzzle_id', 'phase', 'source')}}
                accepted = contract.envelope(current.encoded(manifest), delivery_id + '.json', order)
                contract.delta(order, accepted['request'], previous)
                with patch.dict(delivery, {'assets': [a for a in delivery['assets'] if a['id'] != 'existing']}):
                    with self.assertRaisesRegex(ValueError, 'bestehende Variante entfernen'):
                        contract.delta(order, request, previous)
                with patch.dict(delivery, {'decisions': [] if role == 'motif' else [{'scope': 'reveal'}]}):
                    with self.assertRaisesRegex(ValueError, 'Recorddelta'):
                        contract.delta(order, request, previous)

                if role == 'reveal':
                    self.inbox.action('cancel', {k: order[k] for k in ('request_id', 'puzzle_id')})
                    copied = self.loopback_probe('inbox-resume', 'continue')
                    followup = Inbox(self.service).data['orders'][job]
                    self.assertEqual(copied, followup['prompt'])
                    self.assertEqual(followup['phase'], 'motif')
                    self.assertEqual(followup['choice']['id'], 'one')
                    self.assertEqual(followup['choice']['decision']['scope'], 'reveal')
                    self.assertIn('Kontur für die Motivvorlage erhalten', followup['brief'])
                    projected = self.assert_producer_binding(followup)
                    self.assertEqual(projected['choice'], followup['choice'])
                    self.assertEqual(projected['brief'], followup['brief'])
                    self.assertIn('Motivvorlagen gemäß Karte 2', copied)
                    with patch.object(contract, 'producer_prompt', side_effect=AssertionError('Reactivated')):
                        self.assertEqual(self.loopback_probe('inbox-resume', 'copy-bound'), copied)
                    self.assertEqual(Inbox(self.service).data['orders'][job], followup)

    def test_first_start_checks_identity_and_recovers_lost_response(self):
        self.prepare_service()
        body = self.new_start()
        job = body['first']['puzzle_id']
        with patch.dict(body['first'], puzzle_id='pz-other'), self.assertRaises(ValueError):
            self.inbox.action('start', body)
        with patch.object(current, 'NEW_RASTER_FLOW', current.raster_inputs.FLOW), self.assertRaises(ValueError):
            self.inbox.action('start', body)
        self.first_probe.side_effect = ValueError('occupied')
        with self.assertRaisesRegex(ValueError, 'occupied'):
            self.inbox.action('start', body)
        self.assertNotIn(job, self.inbox.data['orders'])
        self.first_probe.side_effect = None
        save = self.inbox.save
        def lost():
            save()
            raise ConnectionError()
        with patch.object(self.inbox, 'save', lost), self.assertRaises(ConnectionError):
            self.inbox.action('start', body)
        receipt = deepcopy(Inbox(self.service).data['orders'][job])
        self.assertEqual(self.inbox.action('start', body)['started'], job)
        self.assertEqual(self.inbox.data['orders'][job], receipt)
        body['inputs']['brief'] = 'Zweiter Tab'
        with self.assertRaises(ValueError):
            self.inbox.action('start', body)
        self.assertEqual(Inbox(self.service).data['orders'][job], receipt)

    def test_start_preserves_concurrent_checkpoint(self):
        from concurrent.futures import ThreadPoolExecutor
        pool = self.enterContext(ThreadPoolExecutor(max_workers=1))
        self.prepare_service()
        self.order['folder'] = self.inbox.data['folder']
        other = self.order['puzzle_id']
        atomic = current._atomic

        def checkpoint(actor, order):
            order.update(advanced)
            actor.save()

        def during_admission(*args):
            with patch.object(Inbox, 'advance', checkpoint):
                pool.submit(self.inbox.advance_job, other).result(timeout=5)
            self.assertEqual(Inbox(self.service).data['orders'][other], advanced)

        advanced = deepcopy(self.order)
        advanced.update(step='stage', status='Original geprüft', files={self.filename: {'bytes': len(self.png)}})
        initial = deepcopy(self.inbox.data)
        for replace, committed in ((False, False), (True, False), (False, True), (True, True)):
            with self.subTest(replace=replace, committed=committed):
                body = self.new_start()
                job = body['first']['puzzle_id']
                self.inbox.data = deepcopy(initial)
                self.inbox.save()
                if replace:
                    self.inbox.action('start', body)
                    body['expected'] = self.inbox.data['orders'][job]['request_id']
                    body['inputs']['brief'] = 'Neuer Auftrag'
                previous = deepcopy(self.inbox.data)
                previous['orders'][other] = advanced

                def write(root, name, raw):
                    if json.loads(raw)['orders'].get(job) == previous['orders'].get(job):
                        return atomic(root, name, raw)
                    if committed:
                        atomic(root, name, raw)
                    raise ConnectionError('lost')

                with patch.object(self.inbox.writer, 'check_first', during_admission), \
                        patch.object(current, '_atomic', write), self.assertRaisesRegex(ConnectionError, 'lost'):
                    self.inbox.action('start', body)
                saved = Inbox(self.service)
                self.assertEqual(saved.data['orders'][other], advanced)
                self.assertEqual(self.inbox.data, saved.data)
                self.assertCountEqual(self.inbox.view['orders'], saved.view['orders'])
                self.assertEqual(self.inbox.view['drafts'], saved.view['drafts'])
                if committed:
                    self.assertNotEqual(saved.data['orders'][job]['request_id'], body['expected'])
                    self.assertEqual(self.inbox.action('start', body)['started'], job)
                else:
                    self.assertEqual(saved.data, previous)
                self.inbox.save()
                self.assertEqual(Inbox(self.service).data, saved.data)

    def test_start_lost_before_admission_requires_fresh_inbox(self):
        self.prepare_service()
        self.inbox.save()
        scenario = dict(body=self.new_start(), offline=True)
        storage = self.loopback_probe('inbox-unconfirmed', json.dumps(scenario))
        self.inbox = Inbox(self.service)
        self.loopback_probe('inbox-unconfirmed', json.dumps(dict(scenario, storage=storage, restarted=True)))
        self.assertNotIn(scenario['body']['draft_id'], self.inbox.data['drafts'])

    def test_unreadable_start_result_requires_reload(self):
        from tools.production_workspace import inbox
        self.prepare_service()
        self.enterContext(patch.object(type(self.inbox.writer), 'check_access'))
        initial = deepcopy(self.inbox.data)
        atomic, read = current._atomic, inbox.io.read
        for replace in (False, True):
            for divergent in (False, True):
                with self.subTest(replace=replace, divergent=divergent):
                    self.inbox = Inbox(self.service)
                    self.inbox.data = deepcopy(initial)
                    self.inbox.save()
                    body = self.new_start()
                    job = body['first']['puzzle_id']
                    if replace:
                        self.inbox.action('start', body)
                        body['expected'] = self.inbox.data['orders'][job]['request_id']
                        body['inputs']['brief'] = 'Neuer Auftrag'
                    previous = deepcopy(self.inbox.data)
                    exchanged = False

                    def lost(*args):
                        nonlocal exchanged
                        atomic(*args)
                        exchanged = True
                        raise ConnectionError('lost')

                    def unconfirmed(root, name, maximum, **kwargs):
                        if exchanged and name == inbox.STATE:
                            if divergent:
                                return b'unexpected bytes'
                            raise OSError('unreadable')
                        return read(root, name, maximum, **kwargs)

                    with patch.object(current, '_atomic', lost), patch.object(inbox.io, 'read', unconfirmed):
                        blocked = self.loopback_probe('inbox-unconfirmed', json.dumps({'body': body, 'replace': replace}))
                    self.assertTrue(exchanged)
                    self.assertEqual(self.inbox.data, previous)
                    self.assertTrue(self.inbox.reload_required)
                    with self.assertRaises(inbox.InboxUnconfirmed):
                        self.inbox.confirmed_view()
                    with self.assertRaises(inbox.InboxUnconfirmed):
                        self.inbox.save()
                    with self.assertRaises(inbox.InboxUnconfirmed):
                        self.inbox.action('start', body)
                    resumed = Inbox(self.service)
                    receipt = deepcopy(resumed.data['orders'][job])
                    self.assertNotEqual(receipt['request_id'], body['expected'])
                    self.inbox = resumed
                    self.assertEqual(self.loopback_probe('inbox-unconfirmed', json.dumps(
                        {'body': body, 'recovered': receipt['request_id'], 'storage': blocked['storage']})), receipt['prompt'])
                    self.assertEqual(resumed.data['orders'][job], receipt)
                    self.assertEqual(Inbox(self.service).data, resumed.data)

    def test_first_binding_survives_replacement_cancel_and_restart(self):
        self.prepare_service()
        for marker in (None, current.raster_inputs.FLOW, current.OFFER_FLOW):
            body = self.new_start()
            job = 'pz-old-' + body['draft_id'][:8]
            binding = dict(limits=dict(current.raster_inputs.LIMITS))
            if marker:
                binding['raster_flow'] = marker
            self.inbox.data['drafts'][body['draft_id']] = job
            self.inbox.data['cancelled_bindings'][job] = binding
            body['first'] = contract.first_order(body['draft_id'], job, binding)
            self.assertEqual(self.inbox.action('start', body)['started'], job)
            order = self.inbox.data['orders'][job]
            self.assertEqual(order.get('raster_flow'), marker)
            limits = dict(raster_candidates=4, repair_rounds=1, image_corrections=3)
            order['limits'] = deepcopy(limits)
            body['first']['binding'] = dict(binding, limits=limits)
            body['expected'] = order['request_id']
            body['inputs']['brief'] = 'Neue Bindung'
            self.inbox.action('start', body)
            order = self.inbox.data['orders'][job]
            self.assertEqual(order.get('raster_flow'), marker)
            self.assertEqual(order['limits'], limits)
            self.inbox.action('cancel', dict(puzzle_id=job, request_id=order['request_id']))
            self.inbox = Inbox(self.service)
            self.inbox.writer.check_access = Mock()
            body['expected'] = self.inbox.data['generations'][job]
            self.assertEqual(self.inbox.action('start', body)['started'], job)
            projected = self.assert_producer_binding(self.inbox.data['orders'][job])
            self.assertEqual(projected.get('raster_flow'), marker)
            self.assertEqual(projected['limits'], limits)

    def test_root_change_draft_identity_and_legacy_operation(self):
        self.prepare_service()
        body = self.new_start()
        stored_text = 'Vor dem Vorlagenwechsel gespeicherter Auftrag.\nFuchs – Quelle und Ziel bleiben gebunden.\n'
        with patch.object(contract, 'producer_prompt', return_value=stored_text):
            self.inbox.action('start', body)
        job = body['first']['puzzle_id']
        order = self.inbox.data['orders'][job]
        source = deepcopy(order['source'])
        self.assertFalse(self.inbox.advance(order))
        self.assertIn('synchronisierten Rätselordner', order['status'])
        self.assertFalse((self.folder / job).exists())
        other = self.root / 'other'
        other.mkdir()
        self.inbox.action('configure', {'directory': str(other), 'folder_id': 'other'})
        resumed = Inbox(self.service)
        resumed.writer.check_access = Mock()
        with patch.object(contract, 'producer_prompt', side_effect=AssertionError('Stored request was regenerated')):
            resumed.action('start', body)
            self.inbox = resumed
            self.assertEqual(self.loopback_probe('inbox', 'copy-bound'), stored_text)
        self.assertEqual(resumed.data['orders'][job]['request_id'], order['request_id'])
        self.assertEqual(resumed.data['orders'][job]['source'], source)
        self.assertEqual(resumed.data['orders'][job]['prompt'], stored_text)
        self.assertEqual(resumed.data['orders']['pz-current']['folder']['directory'], str(self.folder))
        self.assertEqual(resumed.data['orders'][job]['folder']['directory'], str(self.folder))
        body['inputs']['brief'] = 'Neuer Titel'
        with self.assertRaisesRegex(ValueError, 'inzwischen geändert'):
            resumed.action('start', body)
        body['expected'] = order['request_id']
        resumed.action('start', body)
        replacement = resumed.data['orders'][job]
        self.assertNotEqual(replacement['request_id'], order['request_id'])
        self.assertEqual(replacement['folder']['directory'], str(other))
        self.assertNotEqual(replacement['prompt'], stored_text)
        self.assert_producer_binding(replacement)
        second = resumed.action('start', self.new_start())['started']
        self.assertNotEqual(second, job)
        (other / second).write_text('kein Ordner')
        with self.assertRaisesRegex(ValueError, 'kein Verzeichnis'):
            files.destination(replacement['folder'], second)

    def test_bound_route_uses_the_actual_candidate_and_state(self):
        self.prepare_service()
        self.inbox.data['orders'].clear()
        record = deepcopy(self.value['request']['record'])
        record.update(format=current.findings.PUBLISHED, test_only=False)
        body = self.new_start()
        body.pop('first')
        body.update(jid='row', draft_id='', candidate='one')
        body['inputs'].update(brief='', notes='', grid=[])
        self.service.removal.remote_head.return_value = 'b' * 40
        self.service.selected = Mock(return_value={'puzzle_id': 'pz-current', 'commit': 'b' * 40,
            '_record': record, '_projection': {'record': {'sha256': 'c' * 64}}})
        self.service.detail = Mock(return_value={'facts': {'candidates': {
            'one': {'missing': [], 'findings': []}, 'grid': {'missing': [], 'findings': []}}}})
        for state, action, target, role in [('reveal_review', 'resume', 'one', 'reveal'),
                ('reveal_review', 'assessment', 'one', 'reveal'),
                ('reveal_review', 'continue', 'one', 'motif'), ('raster_review', 'continue', 'grid', 'background'),
                ('background_review', 'rework', 'one', 'reveal')]:
            record['state'] = state
            record['rasters'] = [{'id': 'grid'}]
            record['selected']['reveal'] = 'one' if state in ('raster_review', 'background_review') else None
            body.update(action=action, candidate=target, findings='{"local-draft": {}}' if action == 'resume' else '{}')
            body['inputs']['feedback'] = 'Kontur ändern' if action == 'rework' else ''
            self.inbox.action('start', body)
            order = self.inbox.data['orders']['pz-current']
            self.assertEqual(order['phase'], role)
            self.assertEqual(order['child'], 'pz-current')
            self.assertEqual(order['choice']['id'] if order['choice'] else order['target'],
                             '' if action == 'resume' else target)
            projected = self.assert_producer_binding(order)
            self.assertIn('Schritt ' + {'reveal': '1', 'motif': '2', 'background': '4'}[role], order['prompt'])
            if action == 'assessment':
                self.assertEqual(projected['target'], target)
                self.assertIn('unveränderten Originalbytes', order['prompt'])
                self.assertIn('ohne neue Bildbytes', order['prompt'])
                self.assertNotIn('Originale,', order['prompt'])
                self.assertNotIn('choice', projected)
            elif action == 'rework':
                self.assertEqual(projected['target'], target)
                self.assertEqual(projected['brief'], order['brief'])
                self.assertIn('Korrektur von one ·', order['prompt'])
                self.assertIn('["one", "Original"]', order['prompt'])
                self.assertIn('zeigt sie zur Wahl', order['prompt'])
                self.assertNotIn('choice', projected)
            elif role == 'motif':
                self.assertEqual(projected['choice'], order['choice'])
                self.assertIn('Motivvorlagen gemäß Karte 2', order['prompt'])
                self.assertIn('genau einem gemeinsamen vollständigen Korridorvorschlag picross-raster-parameters-v2', order['prompt'])
                self.assertIn('/docs/production/cards/SCHRITT_2.md', order['prompt'])
            if role == 'background':
                self.assertIn('Nach bestätigtem Import am veröffentlichten Nachfolger', order['prompt'])
                self.assertIn('/docs/tools/PW_REMOTE.md#reviewing-originals-in-chatgpt', order['prompt'])
                self.assertIn('Original und fertige Ausgabe tatsächlich sichten', order['prompt'])
                self.assertIn('qualifizierte Hintergrundangebot veröffentlichen (Wahl im PW)', order['prompt'])
            body['expected'] = order['request_id']

    def test_only_exact_native_attachment_can_enter_first_reveal(self):
        request = self.value['request']
        source = deepcopy(request['record']['assets'][0])
        source.update(id='ref', role='input', label='Vorlage')
        stream = BytesIO()
        Image.new('RGB', (4, 4), 'blue').save(stream, format='PNG')
        source['file'] = content.ref('content/authoring/pz-current/data/reference.png', stream.getvalue())
        request['record']['assets'].append(source)
        reference = {'name': 'Vorlage.png', 'bytes': source['file']['bytes'], 'sha256': source['file']['sha256']}
        self.order['inputs'] = {'reference': reference}
        request['files'].append({'path': source['file']['file'], 'source': self.value['delivery_id'] + '--2.png',
                                 'bytes': reference['bytes'], 'sha256': reference['sha256']})
        contract.reference_binding(reference)
        contract.envelope(current.encoded(self.value), self.manifest, self.order)
        contract.delta(self.order, request, None)
        reveal = request['record']['assets'][0]['file']
        with patch.dict(reveal, {'sha256': reference['sha256']}), self.assertRaisesRegex(ValueError, 'Bildangebot'):
            contract.envelope(current.encoded(self.value), self.manifest, self.order)
        reference['sha256'] = 'f' * 64
        with self.assertRaises(ValueError):
            contract.envelope(current.encoded(self.value), self.manifest, self.order)
        with self.assertRaises(ValueError):
            contract.delta(self.order, request, None)
        self.order['inputs']['reference'] = ''
        with self.assertRaises(ValueError):
            contract.envelope(current.encoded(self.value), self.manifest, self.order)

    def inbox_remote(self, *, editorial=False):
        from contextlib import nullcontext
        from tests.puzzle_production.current_fixtures import checkout
        from tools import production_git_workspace as ws, publish_git as git, work_publish as publisher
        from tools.puzzle_production import catalog_io as io, work_assets

        remote = checkout(self.root / 'remote')
        def commit(message):
            ws.git(remote, 'add', '.')
            ws.git(remote, '-c', 'user.email=fixture@example.invalid', '-c', 'user.name=Fixture', 'commit', '-qm', message)
            return ws.git(remote, 'rev-parse', 'HEAD')

        ws.git(remote, 'init', '-q', '-b', 'main')
        ws.git(remote, 'config', 'core.autocrlf', 'false')
        main = commit('main')
        tag = 'work-prod-' + self.order['puzzle_id']
        ws.git(remote, 'tag', tag, main)
        release = {'id': 1, 'tag_name': tag, 'target_commitish': main, 'prerelease': True, 'draft': False,
                   'immutable': False, 'body': 'Picross production job ' + self.order['puzzle_id'], 'assets': []}
        job = self.order['puzzle_id']
        ws.git(remote, 'switch', '-qc', 'content/pw/' + job)
        path = remote / current.path(job)
        path.parent.mkdir(parents=True)
        if editorial:
            from tests.puzzle_production.test_current_authoring import with_info
            record = with_info(brief_job(job, main))
        else:
            record = current.upgrade(brief_job(job, main))
        record.update(format=current.findings.PUBLISHED, work_release={'id': 1, 'anchor': main},
                      test_only=editorial and publisher.work_refs.FIXTURE)
        path.write_bytes(current.encoded(record))
        index = {'format': 'picross-authoring-index-v1',
                 'entries': [{'puzzle_id': job, 'revision': 'current', 'record': current.path(job)}]}
        (remote / current.INDEX).write_bytes(current.encoded(index))
        expected = commit('prior work')
        self.order['source'].update(main_commit=main, work_head=expected, record_sha256=io.checksum(path.read_bytes()))
        self.value['request']['expected'] = self.order['source']['record_sha256']
        # Only the transport endpoints are substituted. Refs, commits, ownership
        # bindings, locks, local drafts, staged originals and receipts use disk.
        original_git = git.git
        def local_git(root, *args, **kwargs):
            if 'fetch' in args or 'ls-remote' in args:
                args = tuple(str(remote) if arg == git.REMOTE else arg for arg in args)
            return original_git(root, *args, **kwargs)
        def read_record(head, puzzle_id):
            return original_git(remote, 'show', head + ':' + current.path(puzzle_id))
        self.inbox.writer.root.mkdir()
        self.service.operation = threading.Lock()
        self.service.acquire_operation = self.service.operation.acquire
        self.enterContext(patch.object(git, 'git', side_effect=local_git))
        self.enterContext(patch.object(publisher, 'publisher_auth', return_value=nullcontext()))
        self.enterContext(patch.object(publisher, 'remote_record', side_effect=read_record))
        self.enterContext(patch.object(work_assets, 'get', return_value=current.encoded(release)))
        return path, record, commit, read_record

    def test_info_restart_rejects_late_delivery_on_previous_head(self):
        from tests.puzzle_production.test_current_authoring import judgment
        from tools import work_publish as publisher
        from tools.puzzle_production import catalog_io as io

        job = self.order['puzzle_id']
        path, record, commit, read_record = self.inbox_remote(editorial=True)
        source = deepcopy(self.order['source'])
        main, expected = source['main_commit'], source['work_head']
        self.order['test_only'] = record['test_only']
        previous = publisher.local_record(record)
        offer = self.value['request']['record']
        offer.update(source_commit=main, info=deepcopy(previous['info']), test_only=record['test_only'])
        offer['assets'][0].update(rights=dict.fromkeys(('author', 'usage_basis', 'source', 'changes'), 'Synthetic'),
                                  review=judgment(current.CRITERIA['reveal']))
        late = current.encoded(self.value)
        request = contract.envelope(late, self.manifest, self.order)['request']
        contract.delta(self.order, request, previous)
        # Prove the same payload builds against the hydrated predecessor before moving the ref.
        control = self.root / 'control'
        subprocess.run(['git', 'clone', '-q', str(self.root / 'remote'), str(control)], check=True)
        local = current.encoded(previous)
        (control / current.path(job)).write_bytes(local)
        (self.folder / self.filename).write_bytes(self.png)
        current.build(dict(request, expected=io.checksum(local)), self.folder, control)
        self.assertEqual(json.loads((control / current.path(job)).read_bytes())['state'], 'reveal_review')
        self.inbox.action('cancel', dict(puzzle_id=job, request_id=self.order['request_id']))

        row = dict(id='row', source='remote', ref='content/pw/' + job, current_view=True, puzzle_id=job,
                   commit=expected, _record=record, _projection=dict(record=dict(sha256=source['record_sha256'])))
        self.service.repository.remote = 'https://github.com/venomenon328/picross.git'
        self.service.final = None
        self.service.selected = Mock(return_value=row)
        self.service.status = Mock(return_value=dict(remote_confirmed=True, completion=dict(main_commit=main),
                                                     jobs=[row], motifs=[dict(puzzle_id=job, current_job='row')]))
        manual = dict(kind='fiction', text='Die Wolkenmaus schläft tagsüber im Mondlicht.',
                      sources=[dict(title='Wolkenatlas', locator='S. 3', claim='Schlaf am Tag'),
                               dict(title='Mondbuch', locator='Kap. 2', claim='Mondlicht')],
                      exception='Kurzes synthetisches Beispiel.')
        self.assertNotEqual(manual['text'], offer['info']['draft']['text'])
        self.inbox.action('edit', dict(puzzle_id=job, jid='row', snapshot='initial', expected=expected,
                                       draft=manual))
        request_id = self.inbox.data['orders'][job]['request_id']
        resumed = Inbox(self.service)
        order = resumed.data['orders'][job]
        self.assertEqual((order['request_id'], order['phase'], order['step']), (request_id, 'info', 'edit'))
        self.assertEqual(order['source'], source)
        self.assertEqual(order['edit'], manual)

        def push(work, key, parent, **kwargs):
            self.assertEqual((key, parent), (job, expected))
            local = work / current.path(job)
            built = json.loads(local.read_bytes())
            built.update(format=record['format'], work_release=record['work_release'])
            path.write_bytes(current.encoded(built))
            head = commit('manual text')
            subprocess.run(['git', '-C', str(work), 'fetch', '-q', str(self.root / 'remote'), head], check=True)
            return head

        self.service.start_refresh = Mock()
        with patch.object(publisher, 'push_job', side_effect=push) as publish:
            resumed.advance_job(job)
            saved = Inbox(self.service).data['orders'][job]
            self.assertEqual(saved['step'], 'done', saved['status'])
            head = saved['result']['head']
            self.assertNotEqual(head, expected)
            raw = read_record('HEAD', job)
            self.assertEqual(io.checksum(raw), saved['result']['record_sha256'])
            self.assertEqual(publisher.bound_record(raw, job)['info']['draft'], manual)
            row['commit'] = head
            resumed.action('acknowledge', dict(puzzle_id=job, request_id=request_id))

            # Replay the original envelope through intake and the writer without reactivating the cancelled order.
            (self.folder / self.manifest).write_bytes(late)
            received = resumed.receive(self.order, self.folder)
            self.assertEqual(received['request'], request)
            with self.assertRaisesRegex(ValueError, 'Arbeitsbranch ist fortgeschritten'):
                resumed.writer.publish(self.order, received['request'], resumed.stage(self.order), resumed.save)
            publish.assert_called_once()
            after = read_record('HEAD', job)
            self.assertEqual(after, raw)
            self.assertEqual(publisher.bound_record(after, job)['info']['draft'], manual)

    def test_persisted_build_can_rebind_but_unknown_publish_cannot(self):
        from tools import production_git_workspace as ws, work_publish as publisher
        from tools.production_worktree_publish import JOURNAL
        from tools.puzzle_production import catalog_io as io

        path, record, commit, _ = self.inbox_remote()
        job = self.order['puzzle_id']
        main = self.order['source']['main_commit']
        expected = self.order['source']['work_head']
        self.deliver()
        (self.folder / self.filename).write_bytes(self.png)
        self.inbox.receive(self.order, self.folder)
        binding = {k: self.order[k] for k in ('puzzle_id', 'request_id')}
        with patch.object(publisher, 'push_job') as push:
            paths = ws.prepare(self.inbox.writer.root, job, main, main, expected, inbox=True)
            work = Path(paths['job'])
            foreign = work / 'unsaved.txt'
            foreign.write_text('local changes')
            record.update(brief=record['brief'] + ' changed elsewhere')
            path.write_bytes(current.encoded(record))
            successor = commit('competing work')
            # A publish receipt with an uncertain response stays resumable only.
            self.order.update(step='publish', draft_sha256='a' * 64)
            self.inbox.save()
            resumed = Inbox(self.service)
            order = resumed.data['orders'][job]
            resumed.advance(order)
            self.assertEqual((order['step'], order['paused']), ('publish', True))
            with self.assertRaises(ValueError):
                resumed.action('cancel', binding)
            # The failed cancel rolled back the transaction. Observe the durable order.
            resumed = Inbox(self.service)
            order = resumed.data['orders'][job]
            # Even a saved build must respect a publication journal.
            order.update(step='build', paused=False)
            journal = ws.gitdir(work) / JOURNAL
            journal.write_bytes(current.encoded({'job': job, 'path': str(work), 'expected': expected}))
            resumed.save()
            resumed = Inbox(self.service)
            order = resumed.data['orders'][job]
            resumed.advance(order)
            self.assertEqual((order['step'], order['paused']), ('build', True))
            journal.unlink()
            resumed.action('retry', binding)
            resumed.advance(order)
            self.assertEqual(order['step'], 'stale')
            self.assertIn(successor, order['status'])
            resumed = Inbox(self.service)
            resumed.action('cancel', binding)
            self.assertNotIn(job, resumed.data['orders'])
            self.service.repository.remote = 'https://github.com/venomenon328/picross.git'
            self.service.status = Mock(return_value={'snapshot': 'fresh', 'remote_confirmed': True,
                                                    'completion': {'main_commit': main}})
            repo = self.service.removal = Mock()
            repo.main_state.return_value = {'commit': main, 'registered': False, 'revisions': []}
            repo.remote_head.return_value = successor
            repo.availability.return_value = None
            self.service.selected = Mock(return_value={'puzzle_id': job, 'commit': successor, '_record': record,
                '_projection': {'record': {'sha256': io.checksum(path.read_bytes())}}})
            inputs = dict.fromkeys(('notes', 'parameters', 'context', 'brief', 'feedback', 'reference'), '')
            resumed.writer.check_access = Mock()
            resumed.action('start', {'snapshot': 'fresh', 'jid': 'row', 'draft_id': '', 'action': 'resume',
                            'candidate': '', 'expected': resumed.data['generations'][job],
                            'findings': '{}', 'inputs': {**inputs, 'grid': []}})
            replacement = resumed.data['orders'][job]
            self.assertNotEqual(replacement['request_id'], order['request_id'])
            self.assertEqual(replacement['source']['work_head'], successor)
            self.assertEqual(replacement['abandoned_work'], {'leaf': work.name, 'parent': expected})
            next_paths = ws.prepare(resumed.writer.root, job, main, main, replacement['source']['work_head'],
                                    inbox=True, abandoned=replacement['abandoned_work'])
            new_work = Path(next_paths['job'])
            self.assertNotEqual(work, new_work)
            self.assertEqual(ws.git(new_work, 'rev-parse', 'HEAD'), successor)
            self.assertEqual(foreign.read_text(), 'local changes')
            self.assertEqual((resumed.stage(order) / self.filename).read_bytes(), self.png)
            self.assertEqual((self.folder / self.filename).read_bytes(), self.png)

            # A new, explicitly bound successor reuses the clean active writer.
            record['brief'] += ' And one more remote revision.'
            path.write_bytes(current.encoded(record))
            latest = commit('next external revision')
            latest_paths = ws.prepare(resumed.writer.root, job, main, main, latest, originals=True, inbox=True)
            self.assertEqual(latest_paths['job'], str(new_work))
            self.assertEqual(latest_paths['store'], paths['store'])
            self.assertEqual(ws.git(new_work, 'rev-parse', 'HEAD'), latest)
            self.assertEqual(ws.git(new_work, 'write-tree'), ws.git(new_work, 'rev-parse', latest + '^{tree}'))
            self.assertEqual((new_work / current.path(job)).read_bytes(), current.encoded(publisher.local_record(record)))
            self.assertEqual(foreign.read_bytes(), b'local changes')
            push.assert_not_called()

    def test_duplicate_delivery_and_manifest_mutation(self):
        self.deliver()
        (self.folder / self.filename).write_bytes(self.png)
        self.inbox.receive(self.order, self.folder)
        second = self.folder / (str(uuid4()) + '.json')
        second.write_bytes(current.encoded(self.value))
        with self.assertRaisesRegex(ValueError, 'mehrere'):
            self.inbox.receive(self.order, self.folder)
        second.unlink()
        (self.folder / self.manifest).write_bytes(current.encoded(self.value) + b' ')
        with self.assertRaisesRegex(ValueError, 'Lieferkennung'):
            self.inbox.receive(self.order, self.folder)

    def test_closed_request_no_injected_authority(self):
        raw = current.encoded(self.value)
        for invalid in (raw.replace(b'"format":', b'"format":"old","format":', 1),
                        raw.replace(self.filename.encode(), b'../link.png'), raw.replace(b'"reveal"', b'"motif"', 1)):
            with self.assertRaises(ValueError):
                contract.envelope(invalid, self.manifest, self.order)
        request = deepcopy(self.value['request'])
        request['record']['budgets']['limits']['repair_rounds'] += 1
        with self.assertRaises(ValueError):
            contract.delta(self.order, request, None)

    def test_waiting_order_keeps_source_binding_after_budget_contract_update(self):
        from contextlib import nullcontext
        from tools.production_workspace import inbox_writer as writer

        request = self.value['request']
        request['record']['budgets']['used']['image_corrections'] = 2
        source = deepcopy(self.order['source'])
        main = 'b' * 40
        self.deliver()
        (self.folder / self.filename).write_bytes(self.png)
        received = self.inbox.receive(self.order, self.folder)['request']
        self.inbox.writer.root.mkdir()

        with patch.object(writer.publisher, 'publisher_auth', return_value=nullcontext()), \
             patch.object(writer.ws, 'store_for', return_value=(None, self.root)), \
             patch.object(writer.ws, 'prepare', return_value={'job': self.root}), \
             patch.object(writer.git, 'remote_head', side_effect=[main, None] * 13 + [main, 'c' * 40]), \
             patch.object(writer.git, 'git') as git, patch.object(writer, 'GitSource') as git_source, \
             patch.object(writer.deliveries, 'registered_ids', return_value=set()), \
             patch.object(current, 'build', side_effect=ValueError('builder reached')) as build:
            git_source.return_value.read.return_value = None
            clarified = (b':100644 100644 4573b0d872443737f771261ec2305bef2ef00fcc '
                         b'8fe7dd048b1dc5b318c41bc3714852f26ac3e158 M\0docs/tools/PW_IMPORT.md\0')
            ui_blob = b'86449648233ed6fd453cd3019655f00ee4b1560a'
            from_913 = clarified.replace(b'8fe7dd048b1dc5b318c41bc3714852f26ac3e158', ui_blob)
            from_914 = from_913.replace(b'4573b0d872443737f771261ec2305bef2ef00fcc',
                                        b'8fe7dd048b1dc5b318c41bc3714852f26ac3e158')
            motif = clarified.replace(b'docs/tools/PW_IMPORT.md', b'docs/production/MOTIF_IDEAS.md')
            for rules in (motif.replace(b'100644 100644', b'100644 100755'),
                          motif.replace(b'100644 100644', b'100644 000000').replace(b' M\0', b' D\0'),
                          motif + motif.replace(b'MOTIF_IDEAS.md', b'rule.md'),
                          motif + motif.replace(b'docs/production/MOTIF_IDEAS.md', b'content/authoring/pz-current/current/record.json'),
                          from_914.replace(ui_blob, b'f' * 40), clarified.replace(b'100644 100644', b'100644 100755'),
                          clarified + clarified.replace(b'docs/tools/PW_IMPORT.md', b'AGENTS.md')):
                with self.subTest(rules=rules):
                    git.return_value = rules
                    with self.assertRaisesRegex(ValueError, 'Auftragsgrundlage auf main verändert'):
                        self.inbox.writer.publish(self.order, received, self.inbox.stage(self.order), self.inbox.save)
                    build.assert_not_called()
            with patch.object(self.inbox.writer, 'bound_work', return_value=self.root):
                for rules in (clarified, from_913, from_914, b'', motif, motif + clarified):
                    git.return_value = rules
                    with self.assertRaisesRegex(ValueError, 'builder reached'):
                        self.inbox.writer.publish(self.order, received, self.inbox.stage(self.order), self.inbox.save)
                    self.assertEqual(git.call_args.args[1:9],
                                     ('diff', '--raw', '-z', '--no-abbrev', '--no-renames', source['main_commit'], main, '--'))
            self.order['step'] = 'stage'
            git.return_value = from_914
            with self.assertRaisesRegex(ValueError, 'Arbeitsbranch ist fortgeschritten'):
                self.inbox.writer.publish(self.order, received, self.inbox.stage(self.order), self.inbox.save)
            self.assertEqual(build.call_count, 6)
            build.assert_called_with(received, self.inbox.stage(self.order), self.root)
        self.assertEqual(self.order['source'], source)
        self.assertEqual((self.inbox.stage(self.order) / self.filename).read_bytes(), self.png)

    def test_confirmed_import_after_restart_matches_only_own_descendant(self):
        from tools.production_workspace.server import Service
        from tools.production_workspace.sources import GitSource

        self.prepare_service()
        root = self.root / 'history'
        subprocess.run(['git', 'init', '-q', str(root)], check=True)

        def commit(message):
            subprocess.run(['git', '-C', str(root), '-c', 'user.name=Test', '-c', 'user.email=test@example.org',
                            'commit', '-q', '--allow-empty', '-m', message], check=True)
            return subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()

        base, published, successor = (commit(message) for message in ('base', 'published', 'follow-up'))
        subprocess.run(['git', '-C', str(root), 'checkout', '-q', '--detach', base], check=True)
        divergent = commit('other line')
        job = self.order['puzzle_id']
        self.order.update(step='cleanup', paused=True, result={'head': published}, remaining=[])
        self.inbox.save()
        repo = self.service.repository
        repo.local, repo.cached = GitSource(root), None
        service = Service(repo)
        service.inbox = Inbox(service)
        row = dict(puzzle_id=job, title='Test', phase='Briefing', current_view=True, binding='binding',
                   revision='current', ref='content/pw/' + job, source='remote', commit=successor)
        repo.refresh = lambda: dict(jobs=[row], remote_confirmed=True, relations={})
        binding = {k: self.order[k] for k in ('request_id', 'puzzle_id')}
        service.listing(refresh=True)
        with self.assertRaisesRegex(ValueError, 'Veröffentlichung zuerst fortsetzen'):
            service.inbox.action('acknowledge', binding)

        service.inbox.data['orders'][job]['step'] = 'done'
        service.inbox.save()
        service.inbox = Inbox(service)
        for changes in ({'commit': divergent}, {'ref': 'main'}, {'puzzle_id': 'pz-other'},
                        {'source': 'local'}, {'current_view': False}):
            with self.subTest(changes=changes), patch.dict(row, changes):
                snapshot = service.listing(refresh=True)
                self.assertNotIn('receipt_ancestor', snapshot['jobs'][0])
                with self.assertRaisesRegex(ValueError, 'Gitquellen'):
                    service.inbox.action('acknowledge', binding)
                self.assertIn(job, Inbox(service).data['orders'])
        snapshot = service.listing(refresh=True)
        self.assertEqual(snapshot['jobs'][0]['receipt_ancestor'], published)
        service.inbox.action('acknowledge', binding)
        self.assertFalse(Inbox(service).data['orders'])

    def check_bound_delta(self, previous, request, phase, intent, *, target='one'):
        source = {**self.order['source'], 'work_head': 'b' * 40,
                  'record_sha256': contract.io.checksum(current.encoded(previous))}
        order = {**self.order, 'source': source, 'phase': phase, 'intent': intent,
                 'target': None if intent == 'offer' else target}
        value = {**self.value, 'source': source, 'phase': phase,
                 'request': {**request, 'expected': source['record_sha256']}}
        delivery = contract.envelope(current.encoded(value), self.manifest, order)
        contract.delta(order, delivery['request'], previous)

    def test_activated_new_record_and_unchanged_legacy_order(self):
        """PW-RASTER-B: only an order carrying the marker creates an activated record."""
        request = deepcopy(self.value['request'])
        contract.delta(self.order, deepcopy(request), None)  # Unchanged legacy order without the marker.
        self.assertNotIn('raster_flow', request['record'])
        order = {**self.order, 'raster_flow': current.raster_inputs.FLOW}
        with self.assertRaisesRegex(ValueError, 'Auftragsbindung'):
            contract.delta(order, deepcopy(request), None)
        request['record']['raster_flow'] = current.raster_inputs.FLOW
        contract.delta(order, request, None)
        self.assertTrue(current.raster_inputs.active(current.validate(request['record'])))

    def test_new_and_continued_external_inbox_generation(self):
        refs = current.work_assets.work_refs
        request = self.value['request']
        with patch.object(refs, 'EXTERNAL_NEW_JOBS', True):
            with self.assertRaises(ValueError):
                contract.delta(self.order, request, None)
            request['record'].update(format=current.findings.LOCAL_V5, asset_origin=refs.external_assets().binding())
            record = request['record']
            record['info'] = current.notes.empty(record)
            record['info'] = current.notes.suggest(record, dict(kind='fiction', text='Ein Mondfisch im All.',
                                                                sources=[], exception='Test'))
            contract.delta(self.order, request, None)
        with self.assertRaises(ValueError):
            contract.delta(self.order, request, None)
        previous = deepcopy(request['record'])
        old = previous['assets'].pop()
        previous.update(state='brief_ready')
        self.assertEqual(old, request['record']['assets'][0])
        self.check_bound_delta(previous, request, 'reveal', 'offer')

    def test_selected_reveal_correction(self):
        from tests.puzzle_production.test_current_authoring import OfferIntakeTests, commit, git, repair_plan
        from tools import production_git_workspace as ws, production_offer, production_remote_view, work_publish
        from tools.production_workspace import inbox_writer
        from tools.puzzle_production import catalog_io as io

        self.prepare_service()
        self.inbox.data['orders'].clear()
        self.enterContext(patch.object(current.work_assets.work_refs, 'EXTERNAL_NEW_JOBS', True))
        fixture = OfferIntakeTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.enterContext(patch.object(production_remote_view, 'render', fixture.panels))
        root = fixture.root('correction')
        main = fixture.base_commit = fixture.initial['source']['main_commit'] = git(root, 'rev-parse', 'HEAD')
        self.service.status.return_value['completion']['main_commit'] = main
        self.service.removal.main_state.return_value['commit'] = main
        fixture.initial['editorial'] = dict(kind='fiction', text='Ein blauer Vogel träumt vom Fliegen.',
                                            sources=[], exception='Kurzer synthetischer Testtext.')
        fixture.start_offer(root, limit=2)
        data = fixture.profile_input(root)
        report = fixture.execute_offer(root, direct=data)
        fixture.execute_offer(root, repair=repair_plan(report, 'd1', data['drafts'][0]['cells']))
        fixture.templates(root)
        for chosen in (False, True):
            if chosen:
                fixture.execute_offer(root, screening=fixture.screening(fixture.execute_offer(root, sheet={})))
                fixture.execute_offer(root, shortlist=['wing'])
                detail = fixture.execute_offer(root, detail=dict(candidate='wing', revision=2))
                fixture.execute_offer(root, decide=fixture.detail_choice(detail, subset=True))
            job = json.loads((root/fixture.path).read_bytes())
            key = job['puzzle_id']
            job['test_only'] = False
            if chosen:
                # The raster decision includes the fixture's test_only flag.
                job['decisions'][-1]['binding'] = current.binding(job, 'raster')
            with current.qualification.operation(fresh=True):
                job['qualification']['facts'] = current.Checked(
                    job, lambda n, limit: io.read(root, n, limit), offer_reader=True).facts
            raw = current.encoded(job)
            published, get = fixture.transport(raw, root)
            record = json.loads(published)
            # Commit the transport in a separate mirror so the fixture can continue to selection.
            mirror = fixture.stage / ('mirror-' + str(chosen))
            git(root, 'clone', '-q', '--no-local', str(root), str(mirror))
            git(mirror, 'config', 'user.email', 'test@example.invalid')
            git(mirror, 'config', 'user.name', 'Synthetic test')
            git(mirror, 'config', 'core.autocrlf', 'false')
            path = mirror/fixture.path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(published)
            head = commit(mirror, 'Synthetic transport')
            self.service.selected = Mock(return_value=dict(puzzle_id=key, commit=head, _record=record,
                                         _projection=dict(record=dict(sha256=io.checksum(published)))))
            for local in (False, True):
                with self.subTest(chosen=chosen, local=local):
                    body = self.new_start()
                    body.pop('first')
                    body.update(jid='row', draft_id='', candidate='blue', action='rework',
                                expected=self.inbox.data['generations'].get(key, ''))
                    body['inputs'].update(brief='', notes='', grid=[], feedback='Kontrast erhöhen')
                    if local:
                        body['transport'] = 'local'
                    self.service.removal.remote_head.return_value = 'f' * 40
                    with self.assertRaises(ValueError):
                        self.inbox.action('start', body)
                    self.service.removal.remote_head.return_value = head
                    with self.assertRaises(ValueError):
                        self.inbox.action('start', dict(body, candidate='red'))
                    self.inbox.action('start', body)
                    order = self.inbox.data['orders'][key]
                    self.assertEqual(order['phase'], 'reveal')
                    self.assertIsNone(order['choice'])
                    self.inbox.action('cancel', dict(puzzle_id=key, request_id=order['request_id']))
                    self.assertEqual(current.encoded(record), published)
                    self.inbox.action('start', dict(body, expected=self.inbox.data['generations'][key]))
                    order = self.inbox.data['orders'][key]
                    work = fixture.stage / f'work-{chosen}-{local}'
                    git(mirror, 'worktree', 'add', '--detach', str(work), head)
                    binding = dict(repository=ws.REPO, store=str(mirror/'.git'), path=str(work), role='job',
                                   job=key, branch=None, patterns=[])
                    current._atomic(ws.gitdir(work), ws.BINDING, current.encoded(binding))
                    with (patch.object(current.work_assets, 'get', get),
                          patch.object(ws.transport, 'remote_heads', return_value=(head, None)),
                          patch.object(ws.transport, 'remote_head', return_value=job['asset_origin']['anchor'])):
                        work_publish.hydrate(work, key, head, lambda: None)
                        self.check_reveal_delivery(fixture, order, job, record, work, inbox_writer, production_offer)
                    self.inbox.action('cancel', dict(puzzle_id=key, request_id=order['request_id']))

    def check_reveal_delivery(self, fixture, order, job, record, work, writer, offers):
        draft = deepcopy(job)
        del draft['qualification']
        draft.update(state='reveal_review', selected=dict.fromkeys(job['selected']), decisions=[], rasters=[],
                     offer=dict(commission=None, context_revision=job['offer']['context_revision'] + 1,
                                selection_revision=job['offer']['selection_revision'] + 1, pair=[None, None],
                                shortlist=[], decision=None, retired_rounds=1),
                     parameters=dict(proposed=[], approved=[]))
        draft['assets'] = [a for a in draft['assets'] if a['role'] == 'reveal']
        draft['brief'] += '\n\n' + order['brief']
        draft['info']['subject'] = current.notes.subject(draft)
        draft['budgets']['used']['image_corrections'] += 1
        successor = fixture.image('green', 'green')['asset']
        successor['label'] = 'Korrektur von blue · Mehr Kontrast'
        draft['assets'].append(successor)
        ref = successor['file']
        request = dict(format=current.REQUEST, expected=order['source']['record_sha256'], record=draft,
                       files=[dict(path=ref['file'], source=self.filename, bytes=ref['bytes'], sha256=ref['sha256'])])
        folder = Path(order['folder']['directory']) / order['child']
        folder.mkdir(parents=True, exist_ok=True)
        self.assertEqual(files.destination(order['folder'], order['child']), folder)
        self.value.update(request_id=order['request_id'], source=order['source'], request=request)
        (folder/self.manifest).write_bytes(current.encoded(self.value))
        (folder/self.filename).write_bytes(fixture.pixels['green'])
        received = self.inbox.receive(order, folder)['request']
        stage = self.inbox.stage(order)
        with patch.dict(ref, sha256=job['assets'][0]['file']['sha256']), self.assertRaisesRegex(ValueError, 'Originalbytes'):
            contract.delta(order, request, job)
        with patch.dict(draft['selected'], reveal='green'), self.assertRaises(ValueError):
            contract.delta(order, request, job)
        with self.assertRaises(ValueError):
            current.check_transition(job, draft)
        self.assertEqual((work/fixture.path).read_bytes(), current.encoded(job))
        for _ in range(2):
            writer.managed_images(order, received, job, stage, work)
        saved = current.saved(json.loads((work/fixture.path).read_bytes()))
        self.assertEqual(saved['assets'][:-1], [a for a in job['assets'] if a['role'] == 'reveal'])
        self.assertFalse(any(saved['selected'].values()))
        self.assertEqual(saved['budgets']['used'], dict(job['budgets']['used'], image_corrections=1))
        self.assertFalse(saved['rasters'])
        self.assertNotIn('handover', saved['offer'])
        self.assertEqual(saved['info']['draft'], job['info']['draft'])
        self.assertIsNone(saved['info']['subject']['image'])
        self.assertTrue(all(not (work/r['file']).exists() for row in job['rasters']
                            for r in [row['definition'], row['preview']]))
        publication = dict(id=order['request_id'], offer_images=[order['request_id'], order['source'],
                                                                order['phase'], order['manifest_hash']])
        offers.publication_transition(work, publication, record, saved)
        with patch.dict(publication['offer_images'][1], work_head='0' * 40), self.assertRaises(ValueError):
            offers.publication_transition(work, publication, record, saved)
        choice = fixture.choice(current.encoded(saved))['choice']
        choice['id'] = 'green'
        choice['decision']['binding'] = fixture.offers.reveal_binding(saved, 'green', choice['commission'])
        contract._commission(draft, choice, fixture.values())
        draft['info'] = current.notes.suggest(draft, draft['info']['draft'])
        current.check_transition(saved, draft)

    def test_v2_inbox_to_managed_writer(self):
        with patch.object(current, 'NEW_RASTER_FLOW', current.OFFER_FLOW):
            self.check_first_external_writer(offers=True)

    def test_v4_inbox_writer_binds_first_delivery_and_preserves_a_rejected_draft(self):
        self.check_first_external_writer(offers=False)

    def check_first_external_writer(self, *, offers):
        from contextlib import nullcontext
        from tests.puzzle_production.current_fixtures import checkout
        from tests.puzzle_production.test_current_authoring import git, commit
        from tools.production_workspace import inbox_writer

        source = checkout(self.root / 'data')
        git(source, 'init', '-q', '-b', 'main')
        git(source, 'config', 'user.email', 'synthetic@example.invalid')
        git(source, 'config', 'user.name', 'Synthetic')
        main = commit(source, 'Synthetic base')
        self.order['source']['main_commit'] = main
        self.value['source']['main_commit'] = main
        request = self.value['request']
        request['record']['source_commit'] = main
        refs = current.work_assets.work_refs
        job = self.order['puzzle_id']
        real_git = inbox_writer.git.git
        def local_git(root, *args, **kwargs):
            if 'fetch' in args or 'ls-remote' in args:
                args = tuple(str(source) if arg == inbox_writer.git.REMOTE else arg for arg in args)
            return real_git(root, *args, **kwargs)
        with (patch.object(refs, 'EXTERNAL_NEW_JOBS', True),
              patch.object(inbox_writer.git, 'git', side_effect=local_git),
              patch.object(inbox_writer.publisher, 'publisher_auth', return_value=nullcontext()),
              patch.object(inbox_writer.publisher, 'check_asset_access',
                           side_effect=ValueError('Selected local credential lacks asset repository access')) as access,
              patch.object(inbox_writer.publisher, 'repository_check'),
              patch.object(inbox_writer.publisher, 'api', side_effect=lambda endpoint: {
                  'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': main}}),
              patch.object(inbox_writer.publisher, 'catalog_writer') as lease):
            origin = refs.external_assets()
            if offers:
                self.order.update(raster_flow=current.OFFER_FLOW, test_only=False, limits=dict(current.raster_inputs.LIMITS))
                assets = request['record']['assets']
                empty = dict(contract._initial(self.order, request['record']), state='brief_ready')
                request['record'] = current.new_draft(empty)
                request['record']['assets'] = assets
            request['record'].update(format=current.findings.LOCAL_V5, asset_origin=origin.binding())
            record = request['record']
            record['info'] = current.notes.empty(record)
            record['info'] = current.notes.suggest(record, dict(kind='fiction', text='Ein Mondfisch im All.',
                                                                sources=[], exception='Test'))
            self.deliver()
            (self.folder / self.filename).write_bytes(self.png)
            received = self.inbox.receive(self.order, self.folder)['request']
            with self.assertRaisesRegex(ValueError, 'lacks asset repository access'):
                self.inbox.writer.publish(self.order, received, self.inbox.stage(self.order), self.inbox.save)
            access.assert_called_once()
            self.assertEqual(access.call_args.args[1], origin)
            lease.assert_not_called()
        work = self.inbox.writer.root / 'picross-production' / self.order['work_leaf']
        raw = (work / current.path(job)).read_bytes()
        self.assertEqual(current.io.checksum(raw), self.order['draft_sha256'])
        draft = current.saved(json.loads(raw))
        if offers:
            self.assertEqual(draft['raster_flow'], current.OFFER_FLOW)
            self.assertFalse(draft['test_only'])
            self.assertIsNone(draft['offer']['commission'])
        self.assertEqual(draft['asset_origin'], origin.binding())
        self.assertEqual((work / draft['assets'][0]['file']['file']).read_bytes(), self.png)
        self.assertEqual(self.order['step'], 'publish')
        self.assertEqual(git(source, 'show-ref').splitlines(), [main + ' refs/heads/main'])

    def test_three_motifs_then_one_correction_before_choice(self):
        from tests.puzzle_production.test_current_authoring import CurrentAuthoringTests, decide
        from tools.test_production_workspace import add_motif_options, motif_asset

        fixture = CurrentAuthoringTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        job = fixture.job = current.upgrade(fixture.job)
        job.update(state='reveal_review', assets=[fixture.asset('reveal-a', 'reveal')])
        job['selected']['reveal'] = 'reveal-a'
        decide(job, 'reveal')
        before = deepcopy(job)
        add_motif_options(fixture)

        def deliver(previous, added, intent):
            payload = [{'path': ref['file'], 'bytes': ref['bytes'], 'sha256': ref['sha256'],
                        'source': self.value['delivery_id'] + f'--{n}.png'}
                       for n, ref in enumerate((a['file'] for a in added), 1)]
            self.check_bound_delta(previous, {**self.value['request'], 'record': job, 'files': payload},
                                   'motif', intent, target='motif-c')

        deliver(before, job['assets'][1:], 'offer')
        fixture.accept(job['findings'][-1], 'Aussparung erhalten')
        previous = deepcopy(job)
        next_asset = motif_asset(fixture, 'motif-d', 6)
        next_asset['label'] = 'Korrektur von motif-c · Kante geschlossen'
        job['assets'].append(next_asset)
        job['budgets']['used']['image_corrections'] = 1
        deliver(previous, [next_asset], 'correction')
        self.assertEqual(job['state'], 'motif_review')
        self.assertEqual(job['assets'][:-1], previous['assets'])
        with patch.dict(job['assets'][2], label='Changed sibling'), self.assertRaises(ValueError):
            deliver(previous, [next_asset], 'correction')
        self.assertEqual(job['findings'], previous['findings'])
        self.assertIsNone(job['selected']['motif'])
        self.assertEqual(job['parameters']['approved'], [])
        with patch.dict(job['findings'][-1], decision=None), self.assertRaises(ValueError):
            deliver(previous, [next_asset], 'correction')
        with patch.dict(job['budgets']['used'], image_corrections=3), self.assertRaises(ValueError):
            deliver(previous, [next_asset], 'correction')

    def test_role_scoped_offers_assessments_and_corrections(self):
        stream = BytesIO()
        Image.new('RGBA', (10, 10), 'purple').save(stream, format='PNG')
        ref = content.ref('content/authoring/pz-current/data/two.png', stream.getvalue())
        original = [{'path': ref['file'], 'source': self.filename, 'bytes': ref['bytes'], 'sha256': ref['sha256']}]
        for phase in contract.PHASES:
            with self.subTest(phase=phase):
                old = deepcopy(self.value['request']['record'])
                asset = old['assets'][0]
                asset['role'] = phase
                if phase == 'background':
                    asset.update(prepared=None, profile='picross-background-png2304x768-v1')
                old['state'] = contract.PHASES[phase]
                for previous_used, offered_used in ((0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2)):
                    with self.subTest(previous_used=previous_used, offered_used=offered_used):
                        old['budgets']['used']['image_corrections'] = previous_used
                        draft = deepcopy(old)
                        draft['budgets']['used']['image_corrections'] = offered_used
                        draft['assets'].append({**asset, 'id': 'two', 'file': ref})
                        request = {**self.value['request'], 'record': draft, 'files': original}
                        self.check_bound_delta(old, request, phase, 'offer')
                        if offered_used > previous_used:
                            draft['assets'][-1]['label'] = 'Korrektur von one · Andere Kontur'
                            self.check_bound_delta(old, request, phase, 'correction')

                # A selected basis is retained, but its decision must be reopened.
                from tests.puzzle_production.test_current_authoring import decide
                old['budgets']['used']['image_corrections'] = 1
                draft['assets'][-1]['label'] = 'Korrektur von one · Andere Kontur'
                chosen = deepcopy(old)
                chosen['selected'][phase] = 'one'
                decide(chosen, phase)
                self.check_bound_delta(chosen, request, phase, 'correction')
                with patch.dict(draft, assets=draft['assets'][1:]), self.assertRaises(ValueError):
                    self.check_bound_delta(chosen, request, phase, 'correction')
                for bad in ({'label': 'Korrektur von two · Falsche Quelle'}, {'file': asset['file']},
                            {'file': {**ref, 'file': asset['file']['file'].replace('reveal', 'REVEAL')}}):
                    with patch.dict(draft['assets'][-1], bad), self.assertRaises(ValueError):
                        contract.delta({'phase': phase, 'intent': 'correction', 'target': 'one',
                                        'test_only': True}, request, chosen)
                draft = deepcopy(old)
                request = {**self.value['request'], 'record': draft, 'files': []}
                self.check_bound_delta(old, request, phase, 'assessment')
                draft['assets'][0]['label'] = 'other'
                with self.assertRaisesRegex(ValueError, 'Bewertung ändert Original oder Herkunft'):
                    self.check_bound_delta(old, request, phase, 'assessment')

    def correction_source(self):
        from tests.puzzle_production.test_current_authoring import judgment

        previous = self.value['request']['record']
        asset = previous['assets'][0]
        asset['review'] = judgment({'Q-B02'})
        asset['review']['Q-B02']['result'] = 'Warnung'
        row = dict(target='one', content=current.findings.identity(previous, 'one'), decision=None,
                   id='edge', criterion='Q-B02', rule='illustration-detail', result='Warnung',
                   actor='Fixture', timestamp_utc='2026-12-14T10:00:00Z', description='Kleine Kante',
                   properties='Kontur', context='Links', effect='Glatt', extent='Spitze', method='Sichtung')
        previous['findings'].append(row)
        previous['instructions']['one'] = ['Farbe erhalten']
        return previous

    def test_correction_preserves_declared_findings_and_only_carries_from_the_basis(self):
        previous = self.correction_source()
        asset = previous['assets'][0]
        row = previous['findings'][0]
        bound = deepcopy(previous)
        key = current.findings.binding(row)
        current.findings.declare(bound['findings'][0], expected=key, action='accept', treatment='Kante belassen',
                                 actor='Fixture', timestamp_utc=row['timestamp_utc'], statement='Für die Spitze')
        order = {**self.order, 'intent': 'correction', 'target': 'one',
                 'declarations': {key: bound['findings'][0]['decision']}}
        job = deepcopy(bound)
        job['budgets']['used']['image_corrections'] = 1
        ref = content.ref('content/authoring/pz-current/data/next.png', b'new')
        job['assets'].append({**asset, 'id': 'next', 'label': 'Korrektur von one · Spitze', 'file': ref, 'review': {}})
        job['instructions']['next'] = ['Farbe erhalten']
        request = {'record': job, 'files': [{'path': ref['file']}]}
        contract.delta(order, request, previous)
        for override in ({'findings': [row]}, {'instructions': {'one': ['Änderung']}},
                         {'instructions': {**job['instructions'], 'next': ['Unbeauftragt']}}):
            with patch.dict(job, override), self.assertRaises(ValueError):
                contract.delta(order, request, previous)

        # Use the actual open predecessor and an older treatment as well as a saved acceptance.
        job['assets'][-1]['review'] = deepcopy(asset['review'])
        job['findings'].append({**row, 'target': 'next', 'content': current.findings.identity(job, 'next')})
        current.findings.carry(bound, job, 'one', 'next')
        current.validate(job)
        contract.delta(order, request, bound)
        contract.delta(order, request, previous)
        earlier = deepcopy(bound)
        earlier['findings'][0]['decision']['treatment'] = 'Alte Behandlung'
        contract.delta(order, request, earlier)
        for old in (previous, earlier):
            with self.assertRaisesRegex(ValueError, 'Acceptance not covered'):
                current.check_transition(old, job)
            with self.assertRaises(ValueError):
                contract.delta({**order, 'declarations': {}}, request, old)
        self.assertIsNone(previous['findings'][0]['decision'])
        self.assertEqual(earlier['findings'][0]['decision']['treatment'], 'Alte Behandlung')
        revoked = deepcopy(bound)
        revoked['findings'][0]['decision']['action'] = 'revoke'
        with self.assertRaisesRegex(ValueError, 'Reactivation after revocation'):
            contract.delta(order, request, revoked)
        decision = job['findings'][-1]['decision']
        for forged in ({'treatment': 'Fremd'}, {'source': {**decision['source'], 'target': 'sibling'}},
                       {'source': {**decision['source'], 'binding': '0'*64}}):
            with patch.dict(decision, forged), self.assertRaises(ValueError):
                contract.delta(order, request, previous)
        child = job['findings'][-1]
        with patch.dict(child, extent='Andere Stelle'), patch.dict(decision, binding=current.findings.binding(child)):
            current.validate(job)
            with self.assertRaises(ValueError):
                contract.delta(order, request, previous)

    def test_declared_correction_through_inbox_writer_and_publication(self):
        from tools import test_work_publish, work_publish as publisher
        from tools.production_workspace import inbox_writer

        transport = test_work_publish.WorkPublicationTests()
        transport.setUp()
        self.addCleanup(transport.doCleanups)
        paths, _ = transport.managed()
        writer = self.inbox.writer
        writer.root = transport.area
        job_id = self.order['puzzle_id']
        request = self.value['request']
        original = self.correction_source()
        original['source_commit'] = transport.main
        other = dict(original['findings'][0], id='tip', context='Rechts', description='Kleine Spitze')
        current.findings.declare(other, expected=current.findings.binding(other), action='accept', treatment='Alt',
                                 actor='Fixture', timestamp_utc=other['timestamp_utc'], statement='Erste Sichtung')
        original['findings'].append(other)
        original['assets'][0].update(rights=dict.fromkeys(('author', 'usage_basis', 'source', 'changes'), 'Fixture'))
        (self.folder / self.filename).write_bytes(self.png)
        current.build(request, self.folder, transport.root)
        head = publisher.push_job(transport.root, job_id, None)
        raw = transport.read_record(head, job_id)
        prior = publisher.bound_record(raw, job_id)
        self.assertIsNone(prior['findings'][0]['decision'])
        source = prior['assets'][0]
        self.order['source'].update(main_commit=transport.main, work_head=head, record_sha256=contract.io.checksum(raw))
        draft = publisher.local_record(prior)
        draft.pop('qualification')
        declarations = {}
        for row, treatment in zip(draft['findings'], ('Kante belassen', 'Spitze erhalten'), strict=True):
            key = current.findings.binding(row)
            current.findings.declare(row, expected=key, action='accept', treatment=treatment,
                                     actor='Fixture', timestamp_utc='2026-12-14T11:00:00Z', statement='Korrekturauftrag')
            declarations[key] = deepcopy(row['decision'])
        self.order.update(intent='correction', target='one', declarations=declarations)
        basis = deepcopy(draft)
        changed = Image.open(BytesIO(self.png))
        changed.putpixel((6, 5), (10, 20, 30, 255))
        stream = BytesIO()
        changed.save(stream, format='PNG')
        data = stream.getvalue()
        ref = content.ref('content/authoring/pz-current/data/next.png', data)
        draft['assets'].append({**draft['assets'][0], 'id': 'next', 'label': 'Korrektur von one · Farbe', 'file': ref})
        for row in basis['findings']:
            draft['findings'].append({**row, 'id': row['id'] + '-next', 'target': 'next', 'decision': None,
                                      'timestamp_utc': '2026-12-14T12:00:00Z', 'content': current.findings.identity(draft, 'next')})
        current.findings.carry(basis, draft, 'one', 'next')
        draft['budgets']['used']['image_corrections'] = 1
        request.update(record=draft, expected=self.order['source']['record_sha256'],
                       files=[{'path': ref['file'], 'source': self.filename, 'bytes': len(data), 'sha256': ref['sha256']}])
        (self.folder / self.filename).write_bytes(data)
        self.deliver()
        received = self.inbox.receive(self.order, self.folder)['request']
        db = Path(paths['store'])
        def save():
            self.inbox.save()
            if self.order['step'] == 'publish':
                raise InterruptedError('After build')

        with inbox_writer.ws.job_writer(db, job_id), current.qualification.operation(), self.assertRaisesRegex(
                InterruptedError, 'After build'):
            writer.publish_locked(db, self.order, received, self.inbox.stage(self.order), save, job_id, head)
        resumed = Inbox(self.service)
        resumed.writer.root = transport.area
        order = resumed.data['orders'][job_id]
        self.assertEqual(order['source']['work_head'], head)
        self.assertEqual(order['source']['record_sha256'], contract.io.checksum(raw))
        with inbox_writer.ws.job_writer(db, job_id), current.qualification.operation():
            result = resumed.writer.publish_locked(db, order, received, resumed.stage(order), resumed.save, job_id, head)
        saved = publisher.bound_record(transport.read_record(result['head'], job_id), job_id)
        self.assertEqual(saved['assets'][0], source)
        self.assertEqual(transport.assets[source['file']['asset']['asset_id']], self.png)
        self.assertEqual(transport.assets[saved['assets'][1]['file']['asset']['asset_id']], data)
        self.assertEqual(saved['findings'], draft['findings'])
        for parent, child in zip(saved['findings'][:2], saved['findings'][2:], strict=True):
            key = current.findings.binding(parent)
            self.assertEqual(parent['decision'], declarations[key])
            self.assertEqual(child['decision'], {**declarations[key], 'binding': current.findings.binding(child),
                                                 'source': {'target': 'one', 'binding': key}})
        self.assertEqual(saved['budgets']['used']['image_corrections'], 1)
        self.assertIsNone(saved['selected']['reveal'])
        self.assertEqual(transport.read_record(head, job_id), raw)

    def test_import_budget_cannot_change_other_bound_fields(self):
        from tests.puzzle_production.test_current_authoring import decide

        previous = deepcopy(self.value['request']['record'])
        previous['budgets']['used'].update(image_corrections=1, raster_candidates=1, repair_rounds=1)
        draft = deepcopy(previous)
        new = deepcopy(previous['assets'][0])
        new.update(id='two', label='Korrektur von one · Detail', file=content.ref('content/authoring/pz-current/data/two.png', b'new'))
        draft['assets'].append(new)
        ref = new['file']
        request = {**self.value['request'], 'record': draft,
                   'files': [{'path': ref['file'], 'source': self.filename, 'bytes': ref['bytes'], 'sha256': ref['sha256']}]}
        for section, key, invalid in [('used', 'image_corrections', value) for value in (-1, 0, 3, True, 1.0, '1')] + [
                ('used', 'raster_candidates', 2), ('used', 'repair_rounds', 2), ('used', 'other', 1),
                ('limits', 'image_corrections', 3), ('limits', 'repair_rounds', 3)]:
            with self.subTest(section=section, key=key, invalid=invalid), patch.dict(draft['budgets'][section], {key: invalid}):
                with self.assertRaises(ValueError):
                    self.check_bound_delta(previous, request, 'reveal', 'offer')
        with patch.dict(draft, {'unexpected': []}), self.assertRaises(ValueError):
            self.check_bound_delta(previous, request, 'reveal', 'offer')
        decide(draft, 'budget')
        with self.assertRaisesRegex(ValueError, 'Recorddelta'):
            self.check_bound_delta(previous, request, 'reveal', 'offer')
        draft['decisions'].clear()

        for used in (1, 2):
            with self.subTest(exhausted=used == 2):
                previous['budgets']['used']['image_corrections'] = used
                draft['budgets']['used']['image_corrections'] = used
                with self.assertRaisesRegex(ValueError, 'Bildkorrekturrunden'):
                    self.check_bound_delta(previous, request, 'reveal', 'correction')
        with patch.dict(draft, {'assets': previous['assets']}), patch.dict(request, {'files': []}):
            with self.assertRaisesRegex(ValueError, 'keine neue Variante'):
                self.check_bound_delta(previous, request, 'reveal', 'offer')
            draft['budgets']['used']['image_corrections'] = 1
            with self.assertRaisesRegex(ValueError, 'Recorddelta'):
                self.check_bound_delta(previous, request, 'reveal', 'assessment')
        previous['budgets']['used']['image_corrections'] = 0
        sibling = {**previous['assets'][0], 'id': 'sibling'}
        previous['assets'].append(sibling)
        draft['budgets']['used']['image_corrections'] = 2
        draft['assets'].append({**sibling, 'label': 'Unbeauftragte Änderung'})
        with self.assertRaisesRegex(ValueError, 'Unbeauftragte Änderung'):
            self.check_bound_delta(previous, request, 'reveal', 'correction')

    def test_restart_after_publish_and_cleanup_does_not_consume_order_twice(self):
        self.value['request']['record']['budgets']['used']['image_corrections'] = 2
        self.deliver()
        (self.folder / self.filename).write_bytes(self.png)
        self.service.operation = threading.Lock()
        self.service.acquire_operation = self.service.operation.acquire
        confirmed = {'head': 'b' * 40, 'record_sha256': 'd' * 64, 'release_id': 42}
        publications = {}

        def publish(order, request, stage, save):
            contract.delta(order, request, None)
            used = request['record']['budgets']['used']['image_corrections']
            order['step'] = 'publish'
            save()
            if not publications:
                publications[order['request_id']] = used, confirmed
                raise ConnectionError('response lost')
            published_used, receipt = publications[order['request_id']]
            self.assertEqual(used, published_used)
            return receipt

        self.inbox.writer.publish = publish
        self.inbox.advance(self.order)
        self.assertTrue(self.order['paused'])
        binding = {k: self.order[k] for k in ('puzzle_id', 'request_id')}
        resumed = Inbox(self.service)
        resumed.writer.publish = Mock(side_effect=publish)
        order = resumed.data['orders'][binding['puzzle_id']]
        resumed.action('retry', binding)
        with patch.object(files, 'retire', side_effect=PermissionError):
            resumed.advance(order)
        self.assertEqual((order['step'], order['result']), ('cleanup', confirmed))
        restarted = Inbox(self.service)
        restarted.writer.publish = Mock(side_effect=AssertionError('Duplicate publication'))
        restarted.action('retry', binding)
        order = restarted.data['orders'][binding['puzzle_id']]
        def retire(root, name, expected):
            self.assertEqual(files.read(root, name, expected['bytes'])[1], expected)
            (root / name).unlink()
        with patch.object(files, 'retire', side_effect=retire):
            restarted.advance(order)
        self.assertEqual(order['step'], 'done')
        with self.assertRaises(ValueError):
            restarted.action('retry', binding)
        with self.assertRaises(ValueError):
            restarted.action('cancel', binding)
        self.service.status = Mock(return_value={'remote_confirmed': True, 'jobs': []})
        with self.assertRaisesRegex(ValueError, 'Gitquellen'):
            restarted.action('acknowledge', binding)
        self.service.status.return_value['jobs'].append(
            {'id': 'row', 'puzzle_id': order['puzzle_id'], 'commit': confirmed['head'], 'source': 'remote',
             'ref': 'content/pw/' + order['puzzle_id']})
        self.service.status.return_value['motifs'] = [{'puzzle_id': order['puzzle_id'], 'current_job': 'row'}]
        restarted.action('acknowledge', binding)
        self.deliver()
        with self.assertRaises(ValueError):
            restarted.action('retry', binding)
        self.assertEqual(Inbox(self.service).data['orders'], {})
        self.assertEqual(publications, {binding['request_id']: (2, confirmed)})
        restarted.writer.publish.assert_not_called()

    def test_wrong_job_format_and_windows_delivery_alias_are_rejected(self):
        for key, value in [('puzzle_id', 'pz-other'), ('format', 'unknown')]:
            altered = {**self.value, key: value}
            with self.assertRaises(ValueError):
                contract.envelope(current.encoded(altered), self.manifest, self.order)
        for alias in (self.filename.upper(), self.filename + '.', self.filename + ':payload'):
            altered = deepcopy(self.value)
            altered['request']['files'][0]['source'] = alias
            with self.assertRaises(ValueError):
                contract.envelope(current.encoded(altered), self.manifest, self.order)

    @unittest.skipUnless(os.name == 'nt', 'Windows file disposition')
    def test_confirmed_cleanup_deletes_only_opened_file(self):
        self.deliver()
        (self.folder / self.filename).write_bytes(self.png)
        foreign = self.folder / 'other.png'
        foreign.write_bytes(self.png)
        self.inbox.receive(self.order, self.folder)
        files.retire(self.folder, self.filename, self.order['files'][self.filename])
        self.assertFalse((self.folder / self.filename).exists())
        self.assertEqual(foreign.read_bytes(), self.png)
