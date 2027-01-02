"""Synthetic PW-REMOTE-A transport. Git, asset bytes, proof and registration are real locally."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import os
import re
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools import production_remote as remote, production_remote_pr as prs, publish_git as git, work_publish as pw
from tools import production_remote_delivery as delivery, production_remote_inspect as inspect
from tools import production_remote_reader as reader
from tools import test_work_publish as publication
from tools.production_workspace.sources import GitSource
from tools.puzzle_production import catalog_io as io, current_authoring as current, writer_wait
from tests.puzzle_production import test_current_authoring as fixtures


def structured_parameters():
    return {'format': current.raster_parameters.FORMAT, 'constraints': {
        'width': {'kind': 'approximate', 'target': 6, 'minimum': 6, 'maximum': 7},
        'height': {'kind': 'exact', 'target': 4, 'minimum': 4, 'maximum': 4},
        'foreground_colors': {'kind': 'exact', 'target': 2, 'minimum': 2, 'maximum': 2}},
        'imports': [{'width': 6, 'height': 4, 'mode': 'color', 'foreground_colors': 2, 'method': 'area',
                     'fit': 'exact', 'actual_crop': [0, 0, 72, 48]}],
        'derivation': {'cell_edits': True, 'empty_edge_crop': ['left'], 'protected_features': ['Clasp contours and openings']}}


def background_offer(case):
    """Prepare both synthetic originals and inspect the saved bytes before choice."""
    from io import BytesIO
    from PIL import Image
    f = case.f
    if 'info' not in f.job:
        f.job = current.upgrade(f.job)
    f.job['selected']['raster'] = f.job['rasters'][0]['id']
    fixtures.decide(f.job, 'raster')
    f.job['state'] = 'background_review'
    for pos, key in enumerate(('cloud', 'sky'), 1):
        pixels = Image.new('RGBA', (30, 10))
        pixels.putpixel((pos, 5), (20, 30, 40, 255))
        stream = BytesIO()
        pixels.save(stream, format='PNG')
        asset = f.asset(key, 'background')
        asset.update(file=f.file(key+'.png', stream.getvalue()), profile='picross-background-png2304x768-v1', prepared=None)
        f.job['assets'].append(asset)
    f.finding('sky', 'stroke', 'Q-HG04', 'stroke-quality')
    f.publish()
    work = pw.push_job(f.root, case.job, None)
    req = case.req('step4', work, {'prepare': ['cloud', 'sky']})
    with patch.object(current, 'prepare_background', wraps=current.prepare_background) as renderer:
        work = case.execute(req)['work']
        case.assertEqual(renderer.call_count, 2)
        case.assertEqual(case.execute(req)['work'], work)
        case.assertEqual(renderer.call_count, 2)
    for candidate in ('cloud', 'sky'):
        record = pw.bound_record(case.read_record(work, case.job), case.job)
        asset = current.findings.subjects(record)[candidate]
        viewed = asset['prepared']['file']
        with Image.open(BytesIO(case.fixture.assets[viewed['asset']['asset_id']])) as image:
            case.assertEqual(image.size, (2304, 768))
        assessment = {'candidate': candidate, 'original_sha256': asset['file']['sha256'],
                      'sha256': viewed['sha256'], 'profile': asset['profile'], 'review': asset['review'], 'observations': []}
        work = case.execute(case.req('step4', work, {'assessment': assessment}))['work']
    draft = pw.local_record(pw.bound_record(case.read_record(work, case.job), case.job))
    selected = current.findings.subjects(draft)['sky']
    draft['selected']['background'] = 'sky'
    row = draft['findings'][0]
    f.accept(row)
    declaration = {k: v for k, v in row['decision'].items() if k not in ('source', 'binding')}
    for scope in ('background', 'final', 'integration'):
        fixtures.decide(draft, scope)
    return work, selected['prepared']['file']['sha256'], {
            'background': 'sky', 'decisions': [d for d in draft['decisions'] if d['scope'] in ('background','final','integration')],
            'finding_decisions': [{**declaration, 'expected': row['decision']['binding'], 'id': row['id'], 'target': 'sky'}]}


def color_repair_fixture(job, directory, *, paired_gap=False):
    """Two-colour clasp. The gap beside the upper bar can be joined; the left column is empty."""
    from io import BytesIO
    from PIL import Image
    from tools.puzzle_production import current_tools, editor_raster

    key = job['puzzle_id']
    upper = '012000' if paired_gap else '012100'
    values = [[int(c) for c in line] for line in (upper, '010001', '000021', '000110')]
    defined = {'schema': 2, 'id': key, 'revision': 1, 'width': 6, 'height': 4,
               'palette': [{'id': 1, 'color': 'a43821', 'symbol': 'A'}, {'id': 2, 'color': '214a80', 'symbol': 'B'}],
               'solution': values, 'rows': [editor_raster.clues(r) for r in values],
               'columns': [editor_raster.clues(r) for r in zip(*values)],
               'reveal': {'definition_id': key, 'image': 'res://art/content/'+key+'.png', 'name': job['title'], 'version': 1}}
    job.update(format=current.findings.LOCAL, findings=[], instructions={}, state='raster_review')
    files = []

    def attach(name, raw):
        (directory / name).write_bytes(raw)
        ref = current.content.ref('content/authoring/'+key+'/data/'+name, raw)
        files.append({'path': ref['file'], 'source': name, 'bytes': len(raw), 'sha256': ref['sha256']})
        return ref

    motif = current.raster_image(defined, neutral=False)
    gap = 3 if paired_gap else 4
    motif.paste((164, 56, 33, 255), (gap*12, 0, (gap+1)*12, 12))
    for role, scale in [('reveal', 2), ('motif', 1)]:
        buf = BytesIO()
        motif.resize((motif.width*scale, motif.height*scale), Image.Resampling.NEAREST).save(buf, format='PNG')
        job['assets'].append({'id': role+'-a', 'role': role, 'label': 'Synthetic two-colour clasp',
            'file': attach(role+'.png', buf.getvalue()), 'rights': {'author': 'Synthetic test', 'source': 'Generated cells',
            'changes': 'Synthetic test fixture', 'usage_basis': 'Own synthetic pixels'},
            'review': fixtures.judgment(current.CRITERIA[role])})
        job['selected'][role] = role+'-a'
    opts = structured_parameters()
    job['parameters'] = {'proposed': [opts], 'approved': [opts]}
    result = current_tools.raster(defined, directory/'line', mode='color')
    if result['status'] != 'stalled':
        raise AssertionError('Fixture requires an independently checked stalled reference')
    row = {'id': 'clasp', 'label': '6 × 4 · zweifarbige Schließe mit offener Lasche', 'review': {}, 'exceptions': []}
    for k, ref in result['files'].items():
        row[k] = ref and attach(ref['file'], (directory/'line'/ref['file']).read_bytes())
    job['rasters'] = [row]
    job['budgets']['used']['raster_candidates'] = 1
    cells = [[x != 0 and (x, y) != (gap, 0) for x in range(6)] for y in range(4)]
    protected = {'before_sha256': row['definition']['sha256'], 'motif_sha256': job['assets'][-1]['file']['sha256'], 'cells': cells}
    mask_hash = io.checksum(current.encoded(protected))
    for scope in ('reveal', 'motif'):
        fixtures.decide(job, scope)
    decision = job['decisions'][-1]
    decision['crop_protection'] = {row['definition']['sha256']: mask_hash}
    decision['binding'] = current.binding(job, 'motif')
    return files, defined, cells, mask_hash


class ProductionIsolationTests(unittest.TestCase):
    def test_production_without_launcher(self):
        from tools.pw_test_guard import exercise
        exercise(self, 'remote')

    def test_worker_transport_failure(self):
        from io import StringIO
        from tempfile import TemporaryDirectory
        with (TemporaryDirectory() as root,
              patch('sys.argv', ['production_remote', 'worker', '--root', root]),
              patch.dict(os.environ), patch.object(pw, 'select_token', return_value='synthetic-token'),
              patch.object(remote, 'event_request', side_effect=ConnectionError) as request,
              patch('sys.stderr', new_callable=StringIO) as error, self.assertRaises(SystemExit) as stopped):
            remote.main()
        request.assert_called_once()
        self.assertEqual(stopped.exception.code, 1)
        self.assertIn('access_or_transport', error.getvalue())


class SyntheticOfferTests(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.OfferIntakeTests()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.root = self.case.root('worker')
        self.case.start_offer(self.root, limit=8)
        self.case.templates(self.root)

    def prepare(self, **data):
        from tools import production_offer as offer
        order, raw = self.case.operation(self.root, **data)
        published, get = self.case.transport(raw, self.root)
        order['source']['published_sha256'] = io.checksum(published)
        envelope = offer.request(order, synthetic=True)
        with self.assertRaises(ValueError):
            remote.request(json.loads(envelope))
        return order, envelope, published, get

    def execute(self, order, envelope, published, get):
        from tools import production_offer as offer
        return offer.worker(order, envelope, published, self.root, transport=get, synthetic=True)

    def test_worker_blocked_findings(self):
        from tools import production_remote_view
        self.enterContext(patch.object(production_remote_view, 'render', self.case.panels))
        self.root = self.case.root('worker-mixed')
        self.case.start_offer(self.root, limit=2)
        self.case.mixed_findings(self.root, lambda **data: self.execute(*self.prepare(**data)))

    def test_worker_replaced_slot_findings(self):
        from tools import production_remote_view
        self.enterContext(patch.object(production_remote_view, 'render', self.case.panels))
        self.root = self.case.root('worker-replaced')
        self.case.start_offer(self.root, limit=2)
        self.case.mixed_findings(self.root, lambda **data: self.execute(*self.prepare(**data)), swap=True)

    def test_worker_retired_profile_context(self):
        from tools import production_remote_view
        from tools.puzzle_production import current_authoring as authoring
        self.enterContext(patch.object(production_remote_view, 'render', self.case.panels))
        self.root = self.case.root('worker-history')
        self.case.start_offer(self.root, limit=2)

        def run(**data):
            return self.execute(*self.prepare(**data))

        def amend(report, maximum):
            amendment = self.case.amendment(report, 1)
            amendment['approved']['constraints']['width']['maximum'] = maximum
            return run(parameters=amendment)

        direct = self.case.profile_input(self.root)
        direct['drafts'].append(self.case.direct_input(self.root)['drafts'][1])
        second = amend(run(direct=direct), 16)
        source = second['fixed_sources']['d1']
        token = source['context_sha256']
        profiled = run(profile_check=dict(source=source, profile='paired', rationale='Check the stalled wing'))
        self.assertTrue(profiled['profile_check']['certified'])
        amend(profiled, 17)
        run(screening=self.case.screening(run(sheet={})))
        ready = run(shortlist=['d2'])
        path = self.root/self.case.path
        old = json.loads(path.read_bytes())
        self.assertEqual(old['offer']['history'][token]['rows'], [])
        unbound = json.loads(path.read_bytes())
        del authoring.findings.subjects(unbound)['d1']['profile_check']
        with self.assertRaisesRegex(ValueError, 'Invalid historical context'):
            authoring.validate(unbound, synthetic=True)
        info = run(detail=dict(candidate='d2', revision=1))
        call = self.prepare(decide=self.case.detail_choice(info, subset=True))

        def stop(point):
            if point == 'discard':
                raise InterruptedError

        with patch.object(authoring, 'checkpoint', stop), self.assertRaises(InterruptedError):
            self.execute(*call)
        saved = self.execute(*call)
        self.assertEqual(self.execute(*call), dict(saved, status='reused'))
        self.assertEqual(saved['used'], ready['used'])
        self.assertEqual(run(status={})['selected']['raster'], 'd2')
        job = json.loads(path.read_bytes())
        for field in ('approval', 'history'):
            self.assertEqual(job['offer'][field], old['offer'][field])
        self.assertEqual([r['id'] for r in job['rasters']], ['d2'])
        keep = {ref['file'] for ref in authoring.references(job)}
        for ref in authoring.references(old):
            self.assertEqual((self.root/ref['file']).exists(), ref['file'] in keep)
        job['offer']['history'][token]['revision'] += 1
        with self.assertRaises(ValueError):
            authoring.validate(job, synthetic=True)

    def test_worker_context_recovery(self):
        from tools import production_remote_view
        from tools.puzzle_production import current_authoring as authoring
        self.enterContext(patch.object(production_remote_view, 'render', self.case.panels))

        def run(**data):
            return self.execute(*self.prepare(**data))

        ready = self.case.ready_offer(self.root, run, False)
        key = 'sweep_b-1'
        detail = run(detail=dict(candidate=key, revision=1))
        choice = self.case.detail_choice(detail)
        call = self.prepare(decide=choice)
        with self.assertRaises(ValueError):
            self.execute(call[0], call[1]+b' ', *call[2:])
        journal = (self.root/self.case.path).parents[1]/'.current-operation.json'
        foreign = journal.parent/'foreign.txt'
        foreign.write_bytes(b'untouched')
        before = (self.root/self.case.path).read_bytes()
        # A second indexed record still uses one of the alternatives' originals.
        shared = json.loads(before)
        shared['rasters'] = []
        shared['assets'] = [a for a in shared['assets'] if a['id'] == 'A' or a['id'] == 'blue']
        shared['offer'].update(pair=['A', None], shortlist=[])
        del shared['qualification']
        other = 'content/authoring/pz-current/shared/record.json'
        (self.root/other).parent.mkdir()
        (self.root/other).write_bytes(authoring.encoded(shared))
        index = json.loads((self.root/authoring.INDEX).read_bytes())
        index['entries'].append(dict(puzzle_id='pz-current', revision='shared', record=other))
        (self.root/authoring.INDEX).write_bytes(authoring.encoded(index))
        mirror = {p.relative_to(self.root).as_posix(): p.read_bytes()
                  for p in (self.root/'content').rglob('*') if p.is_file()}
        for phase in ('journal', 'record', 'discard', 'receipt'):
            def stop(point):
                if phase == point:
                    raise InterruptedError

            with patch.object(authoring, 'checkpoint', stop), self.assertRaises(InterruptedError):
                self.execute(*call)
            raw = journal.read_bytes()
            if phase == 'journal':
                self.assertEqual(before, (self.root/self.case.path).read_bytes())
            else:
                self.assertEqual(json.loads((self.root/self.case.path).read_bytes())['selected']['raster'], key)
            journal.write_bytes(raw + b' ')
            with self.assertRaises(ValueError):
                self.execute(*call)
            journal.write_bytes(raw)
        saved = self.execute(*call)
        self.assertFalse(journal.exists())
        self.assertEqual(self.execute(*call), dict(saved, status='reused'))
        self.assertEqual(foreign.read_bytes(), b'untouched')
        retained = {r['file'] for j in (shared, json.loads((self.root/self.case.path).read_bytes()))
                    for r in authoring.references(j)}
        for ref in authoring.references(json.loads(before)):
            if ref['file'] not in retained:
                del mirror[ref['file']]
        mirror[self.case.path] = (self.root/self.case.path).read_bytes()
        self.assertEqual(mirror, {p.relative_to(self.root).as_posix(): p.read_bytes()
                                  for p in (self.root/'content').rglob('*') if p.is_file()})
        self.assertEqual(saved['used'], ready['used'])
        self.assertEqual(run(status={})['chain'], saved['chain'])
        self.assertEqual([r['id'] for r in saved['chain']], ['blue', key, 'B'])

    def test_worker_palette_capacity(self):
        self.case.palette_capacity(self.root, worker=True)

    def test_worker_palette(self):
        from tools import production_offer as step
        from tools.puzzle_production import current_authoring as authoring, current_tools

        def run(**data):
            return self.execute(*self.prepare(**data))

        root = self.root
        report = self.case.ready_offer(root, run, False)
        self.assertTrue(report['offer']['ready'])
        update = self.case.amendment(report, 1)
        update['approved']['constraints']['width']['maximum'] = 16
        updated = run(parameters=update)
        self.assertEqual(updated['used'], report['used'])
        self.assertNotIn('sweep_a-1', updated['palette_sources'])
        for key in 'AB':
            raw = (root/self.case.path).read_bytes()
            self.case.local(root, self.case.order(raw, reassess=self.case.reassessment(raw, key)), raw)
        sheet = run(sheet={})
        self.assertEqual(set(sheet['fixed_sources']), set(report['fixed_sources']))
        run(screening=self.case.screening(sheet))
        ready = run(shortlist=report['shortlist'])
        self.assertTrue(ready['offer']['ready'])
        plan = self.case.palette_plan(root, ready, 'sweep_a-1', 'variant', ['#234567'], [1], [])
        call = self.prepare(palette=plan)
        preview = self.execute(*call)['palette']
        plan['plan_sha256'] = preview['plan_hash']
        order = dict(call[0], input=dict(palette=plan))
        apply = (order, step.request(order, synthetic=True), *call[2:])
        with self.assertRaises(ValueError):
            self.execute(order, *call[1:])

        def stop(phase):
            if phase == 'record':
                raise InterruptedError

        with patch.object(authoring, 'checkpoint', stop), self.assertRaises(InterruptedError):
            self.execute(*apply)
        with patch.object(current_tools, 'raster', side_effect=AssertionError('duplicate apply')):
            with self.assertRaises(ValueError):
                run(status={})
            result = self.execute(*apply)
            self.assertEqual(result['palette']['outcome'], 'solved')
            self.assertEqual(result['fixed_sources']['variant']['template']['id'], 'A')
            self.assertEqual(result['shortlist'], report['shortlist'])
            self.assertEqual(self.execute(*apply), dict(result, status='reused'))
        source = result['fixed_sources']['variant']
        run(fixed_screening=dict(source=source, screening=self.case.screening(run(sheet={}))))
        run(fixed_shortlist=dict(source=source, shortlist=['variant' if k == 'sweep_a-1' else k
                                                         for k in result['shortlist']]))
        from tools import production_remote_view
        with patch.object(production_remote_view, 'render', self.case.panels):
            info = run(detail=dict(candidate='variant', revision=source['revision']))
            selected = run(decide=self.case.detail_choice(info))
        self.assertEqual([r['id'] for r in selected['chain']], ['blue', 'variant', 'sweep_a-1', 'A'])
        self.assertEqual(run(status={})['chain'], selected['chain'])

    def test_worker_repair_retry(self):
        from tools.puzzle_production import repair
        data = self.case.profile_input(self.root)
        report = self.case.execute_offer(self.root, direct=data)
        plan = fixtures.repair_plan(report, 'd1', data['drafts'][0]['cells'])
        call = self.prepare(repair=plan)
        from tools.puzzle_production import current_authoring as authoring
        from copy import deepcopy

        def stop(phase):
            if phase == 'journal':
                raise InterruptedError

        with patch.object(authoring, 'checkpoint', stop), self.assertRaises(InterruptedError):
            self.execute(*call)
        journal = (self.root / self.case.path).parent.parent / '.current-operation.json'
        prepared = journal.read_bytes()
        modified = json.loads(prepared)
        modified['after']['offer']['repair']['result']['proposals'] += 1
        journal.write_bytes(authoring.encoded(modified))
        with self.assertRaises(ValueError):
            self.execute(*call)
        journal.write_bytes(prepared)
        other = deepcopy(call[0])
        other['input']['repair']['hypothesis'] += ' extra'
        from tools import production_offer as offer
        with self.assertRaises(ValueError):
            self.execute(other, offer.request(other, synthetic=True), *call[2:])
        with patch.object(repair, 'explore', side_effect=AssertionError('second search')):
            result = self.execute(*call)
        self.assertEqual(result['repair']['candidate'], 'wing')
        with patch.object(repair, 'explore', side_effect=AssertionError('second search')):
            self.assertEqual(self.execute(*call), dict(result, status='reused'))

    def test_worker_repair_after_template_change(self):
        from tools.puzzle_production import raster_offers
        root = self.case.root('worker-sweep')
        axis = dict(kind='exact', target=8, minimum=None, maximum=None)
        with patch.object(self.case, 'values', return_value=dict(self.case.values(), width=axis, height=axis)):
            self.case.start_offer(root)
        self.root = root
        raw = (root/self.case.path).read_bytes()
        job = json.loads(raw)
        matrix = [[int((x < 4) == (y < 4)) for x in range(8)] for y in range(8)]
        images = [self.case.image('A', 'black', job, 'A', pattern=matrix), self.case.image('B', 'black', job, 'B')]
        self.case.local(root, self.case.order(raw, images=images), raw)

        def run(**data):
            return self.execute(*self.prepare(**data))

        report = self.case.legacy_sweep(run, root)
        plan = fixtures.repair_plan(report, 'sweep_a-1', matrix)
        self.execute(*self.prepare(repair=dict(plan, config=dict(plan['config'], search_lines=1))))
        raw = (root/self.case.path).read_bytes()
        asset = current.findings.subjects(json.loads(raw))['A']
        asset['review']['Q-M01']['reason'] = 'Fresh inspection of the wing silhouette'
        update = dict(self.case.reassessment(raw, 'A'), review=asset['review'],
                      binding=raster_offers.template_binding(json.loads(raw), asset, 2))
        self.case.local(root, self.case.order(raw, reassess=update), raw)
        status = self.execute(*self.prepare(status={}))
        self.assertNotIn('sweep_a-1', status['fixed_sources'])
        with self.assertRaises(ValueError):
            self.execute(*self.prepare(repair=plan))
        raw = (root/self.case.path).read_bytes()
        self.case.replay_legacy_sweep(run, root, plan['source']['template'], worker=True)
        screened = run(screening=self.case.screening(run(sheet={})))
        self.assertEqual(screened['candidates']['sweep_a-1']['screening'], 'Geeignet')
        self.assertNotIn('sweep_a-1', screened['offer']['eligible'])
        self.assertEqual(json.loads(raw)['budgets']['used']['repair_rounds'], 1)
        bad = json.loads(raw)
        bad['offer']['repair']['pins'][0]['mask'] = '0'*64
        forged = current.encoded(bad)
        published, get = self.case.transport(forged, root)
        with self.assertRaisesRegex(ValueError, 'repair binding'):
            raster_offers.reopen_checked(published, io.checksum(forged), lambda n, limit: io.read(root, n, limit),
                                         published_sha256=io.checksum(published), transport=get)

    def test_diagnosis_excludes_profile_writer(self):
        from concurrent.futures import ThreadPoolExecutor
        from functools import partial
        from threading import get_ident
        from tools import production_offer as offer
        from tools.puzzle_production import authoring_builder as builder

        report = self.case.execute_offer(self.root, direct=self.case.profile_input(self.root))
        source = report['fixed_sources']['d1']
        query = dict(source=source, uniqueness=False, max_nodes=0)
        plan = dict(source=source, profile='paired', rationale='Resolve wing crossings')
        call = self.prepare(diagnosis=query)
        profile = self.prepare(profile_check=plan)
        record = self.root / self.case.path
        index = self.root / current.INDEX
        journal = record.parent.parent / '.current-operation.json'
        before = record.read_bytes(), index.read_bytes()
        read = io.read

        reader = get_ident()
        journal_name = journal.relative_to(self.root).as_posix()

        def compete(root, name, *args, **kwargs):
            raw = read(root, name, *args, **kwargs)
            if get_ident() != reader:
                return raw
            if name == journal_name and raw is None:
                windows.append('journal')
            elif name == self.case.path and windows == ['journal']:
                windows.append('record')
            else:
                return raw
            # A separate thread cannot inherit the reader's reentrant job ownership.
            with self.assertRaisesRegex(builder.BuildError, 'publication lock'):
                pool.submit(self.execute, *profile).result(timeout=30)
            return raw

        with ThreadPoolExecutor(max_workers=1) as pool, patch.object(
                offer, 'authoring_writer', partial(builder.authoring_writer, wait=False)):
            for remote_call in (False, True):
                windows = []
                with patch.object(io, 'read', compete):
                    result = self.execute(*call) if remote_call else self.case.execute_offer(self.root, diagnosis=query)
                self.assertEqual(windows, ['journal', 'record', 'journal'])
                self.assertEqual(result['proof_status'], 'stalled')
                self.assertEqual((record.read_bytes(), index.read_bytes()), before)
                self.assertFalse(journal.exists())

        def stop(name):
            if name == 'journal':
                raise InterruptedError

        with patch.object(current, 'checkpoint', stop), self.assertRaises(InterruptedError):
            self.execute(*profile)
        pending = journal.read_bytes()
        with self.assertRaisesRegex(ValueError, 'Interrupted or stale'):
            self.execute(*call)
        self.assertEqual(journal.read_bytes(), pending)
        self.assertEqual((record.read_bytes(), index.read_bytes()), before)
        self.assertTrue(self.execute(*profile)['profile_check']['certified'])
        with self.assertRaisesRegex(ValueError, 'Interrupted or stale'):
            self.execute(*call)

    def test_worker_profile(self):
        from tools.puzzle_production import current_tools
        data = self.case.profile_input(self.root)
        report = self.execute(*self.prepare(direct=data))
        source = report['fixed_sources']['d1']
        query = dict(source=source, uniqueness=False, max_nodes=0)
        call = self.prepare(diagnosis=query)
        self.assertEqual(self.execute(*call)['proof_status'], 'stalled')
        plan = dict(source=source, profile='paired', rationale='Check the unresolved wing crossings')
        order, wire, published, get = self.prepare(profile_check=plan)
        with self.assertRaises(ValueError):
            self.execute(order, call[1], published, get)
        with self.assertRaises(ValueError):
            self.execute(order, wire, published + b' ', get)
        result = self.execute(order, wire, published, get)
        self.assertTrue(result['profile_check']['certified'])
        with patch.object(current_tools, 'raster', side_effect=AssertionError('recomputed')):
            self.assertEqual(self.execute(order, wire, published, get)['status'], 'reused')
            with self.assertRaises(ValueError):
                self.execute(*call)
            with self.assertRaises(ValueError):
                self.execute(*self.prepare(profile_check=plan))
            current_source = result['fixed_sources']['d1']
            self.assertEqual(self.execute(*self.prepare(profile_check=dict(plan, source=current_source)))['status'], 'no-op')
            self.assertNotIn('uniqueness', self.execute(*self.prepare(
                diagnosis=dict(query, source=current_source, uniqueness=True))))

    def test_worker_fixed_ready(self):
        def run(**data):
            return self.execute(*self.prepare(**data))

        ready = self.case.ready_offer(self.root, run, False)
        key = 'sweep_a-1'
        query = dict(source=ready['fixed_sources'][key], uniqueness=True, max_nodes=100)
        self.assertNotIn('uniqueness', run(diagnosis=query))
        reuse = run(profile_check=dict(source=query['source'], profile='paired', rationale='Check the ready wing'))
        self.assertEqual(reuse['record_sha256'], ready['record_sha256'])
        job = json.loads((self.root/self.case.path).read_bytes())
        row = current.findings.subjects(job)[key]
        matrix = json.loads((self.root/row['definition']['file']).read_bytes())['solution']
        plan = fixtures.fixed_plan(ready, key, 'wing', matrix, [(1, 0)])
        self.assertEqual(plan['source']['template'], ready['pair'][0])
        wrong = dict(plan, source=dict(plan['source'], template=ready['pair'][1]))
        call = self.prepare(fixed=plan)
        with self.assertRaises(ValueError):
            self.execute(call[0], self.prepare(fixed=wrong)[1], *call[2:])
        with self.assertRaises(ValueError):
            run(fixed=wrong)
        result = self.execute(*call)
        self.assertEqual(self.execute(*call)['status'], 'reused')
        self.assertTrue(result['offer']['complete'])
        self.assertEqual(result['shortlist'], ready['shortlist'])
        self.assertIsNone(result['selected']['raster'])
        self.assertTrue(result['candidates']['wing']['certified'], result['fixed'])
        source = result['fixed_sources']['wing']
        self.assertEqual(source['template'], ready['pair'][0])
        updated = ['wing' if k == key else k for k in ready['shortlist']]
        swap = dict(source=source, shortlist=updated)
        with self.assertRaises(ValueError):
            run(fixed_shortlist=swap)
        screen = self.case.screening(run(sheet={}))
        with self.assertRaises(ValueError):
            run(screening=screen)
        seen = run(fixed_screening=dict(source=source, screening=screen))
        self.assertEqual(seen['offer']['eligible']['wing'], 'A')
        with self.assertRaises(ValueError):
            run(shortlist=updated)
        with self.assertRaises(ValueError):
            run(fixed_shortlist=dict(swap, shortlist=ready['shortlist'][1:] + ['wing']))
        final = run(fixed_shortlist=swap)
        self.assertEqual(final['valid'], updated)
        self.assertTrue(final['offer']['complete'])
        self.assertEqual(final['used']['raster_candidates'], 7)
        self.assertEqual(final['candidates'][key], ready['candidates'][key])
        with self.assertRaises(ValueError):
            self.execute(*call)

    def test_worker_offer_recovery(self):
        fixtures.check_offer_recovery(self.case, self.root, self.prepare, self.execute)

    def test_hydrated_ready_intake(self):
        def run(**data):
            return self.execute(*self.prepare(**data))

        self.case.check_ready_changes(self.root, run, False, bound=True)
        self.root = self.case.root('ready-partial')
        self.case.start_offer(self.root, limit=5)
        self.case.templates(self.root)
        self.case.check_ready_changes(self.root, run, True, bound=True)

    def test_worker_changes_second_slot_after_consent(self):
        c = self.case

        def run(**data):
            return self.execute(*self.prepare(**data))

        root = self.root = c.root('partial')
        c.start_offer(root, limit=5)
        c.templates(root)
        short = c.short_offer(root, run)
        consent = dict(shortlist=short['shortlist'], subset_binding=short['offer']['subset_binding'],
                       declaration=c.owner('Accept the displayed five'))
        ready = run(accept_subset=consent)
        raw = (root/c.path).read_bytes()
        with self.assertRaises(ValueError):
            c.local(root, c.order(raw, images=[c.extra(raw)], image_corrections=1), raw)
        c.local(root, c.order(raw, images=[c.extra(raw)]), raw)
        added = run(status={})
        self.assertEqual(added['offer'], ready['offer'])
        swap = c.assignment(added, 'A', 'C')
        for field in ('revision', 'sha256', 'binding', 'id'):
            stale = deepcopy(swap)
            stale['pair'][1][field] = 2 if field == 'revision' else '0'*64
            with self.assertRaises(ValueError):
                run(assign=stale)
        changed = run(assign=swap)
        self.assertEqual(changed['valid'], short['shortlist'][:-1])
        self.assertFalse(changed['offer']['ready'])
        with self.assertRaises(ValueError):
            run(sweep=c.sweep_input(root, 'B', 1))
        restored = run(assign=c.assignment(changed, 'A', 'B'))
        self.assertFalse(restored['offer']['subset_accepted'])
        with self.assertRaises(ValueError):
            run(accept_subset=consent)
        consent.update(subset_binding=restored['offer']['subset_binding'], declaration=c.owner('Accept again'))
        self.assertTrue(run(accept_subset=consent)['offer']['ready'])

    def test_worker_extend_and_resume(self):
        self.root = self.case.root('extension')
        self.case.start_offer(self.root, limit=5)
        self.case.templates(self.root)

        def run(**data):
            return self.execute(*self.prepare(**data))

        short = self.case.short_offer(self.root, run)
        increase = dict(previous=5, limit=21, declaration=self.case.owner('Raise to 21'))
        for invalid in [dict(previous=5, limit=6), dict(increase, previous=4), dict(increase, limit=5),
                        dict(increase, declaration=self.case.owner('')), dict(increase, repair_rounds=6)]:
            with self.assertRaises(ValueError):
                run(raise_budget=invalid)
        call = self.prepare(raise_budget=increase)

        def interrupt(name):
            if name == 'journal':
                raise InterruptedError

        with patch.object(current, 'checkpoint', interrupt), self.assertRaises(InterruptedError):
            self.execute(*call)
        with self.assertRaises(ValueError):
            run(raise_budget=increase)
        with patch('tools.production_offer._decide', side_effect=AssertionError('repeated decision')):
            raised = self.execute(*call)
            self.assertEqual(self.execute(*call), dict(raised, status='reused'))
        self.assertEqual(raised['used'], short['used'])
        self.assertEqual(raised['candidates'], short['candidates'])
        self.assertEqual(raised['offer']['remaining'], 16)
        with self.assertRaises(ValueError):
            run(accept_subset=dict(shortlist=short['shortlist'], subset_binding=short['offer']['subset_binding'],
                                   declaration=self.case.owner('Accept these five')))
        extra = run(sweep=self.case.sweep_input(self.root, 'B', 1))
        self.assertEqual(extra['offer']['remaining'], 15)
        run(screening=self.case.screening(run(sheet={})))
        full = run(shortlist=short['shortlist'] + ['sweep_b-2'])
        self.assertTrue(full['offer']['complete'])
        self.assertEqual(run(status={})['offer'], full['offer'])

    def test_worker_sweep_technical_stop(self):
        from contextlib import nullcontext, redirect_stderr
        from io import StringIO
        from tools import production_offer as offer
        from tools.puzzle_production import catalog_publication, current_tools

        call = self.prepare(sweep=self.case.sweep_input(self.root, 'A', 2))
        before = self.case.sweep_snapshot(self.root)
        rename = catalog_publication.rename
        attempts = []

        def move(src, dst, **kw):
            if dst.name.startswith('sweep_'):
                attempts.append((dst.name, io.checksum((src/'definition.json').read_bytes())))
                if len(attempts) == 2:
                    error = PermissionError(13, 'private text', 'private.png')
                    error.winerror = 5
                    raise error
            return rename(src, dst, **kw)

        # Exercise the real CLI formatter around the isolated worker, without
        # fetching an event, opening credentials or reaching a publisher.
        def cli():
            error = StringIO()
            with (patch('sys.argv', ['remote', 'worker', '--root', str(self.root)]),
                  patch.dict(os.environ), patch.object(pw, 'select_token', return_value=None),
                  patch.object(pw, 'publisher_auth', return_value=nullcontext()),
                  patch.object(remote, 'event_request', return_value=(
                      {'operation': 'status'}, 'execute', None, None, unittest.mock.Mock())),
                  patch.object(pw, 'delete_ref', side_effect=AssertionError),
                  patch.object(remote, 'run', side_effect=lambda *a, **kw: self.execute(*call)),
                  redirect_stderr(error), self.assertRaises(SystemExit) as exit_code):
                remote.main()
            self.assertEqual(exit_code.exception.code, 1)
            return error.getvalue()

        with patch.object(catalog_publication, 'rename', move):
            message = cli()
        self.assertEqual([k for k, _ in attempts], ['sweep_a-1', 'sweep_a-2'], message)
        self.assertIn('Technical sweep stop group=sweep_a candidate=sweep_a-2 '
                      f'definition_sha256={attempts[-1][1]} PermissionError errno=13 winerror=5', message)
        self.assertNotIn('private', message)
        self.assertEqual(before, self.case.sweep_snapshot(self.root))
        expected = self.case.check_sweep_preparation(self.root, cli)
        order, _, published, get = call
        wrong = dict(order, source=dict(order['source'], published_sha256='0'*64))
        with self.assertRaises(ValueError):
            self.execute(wrong, offer.request(wrong, synthetic=True), published, get)
        self.assertEqual(before, self.case.sweep_snapshot(self.root))

        def interrupt(name):
            if name == 'record':
                raise InterruptedError

        # A lost response after record installation must recover the sealed
        # operation, never enter certification as a fresh technical retry.
        with patch.object(current, 'checkpoint', interrupt), self.assertRaises(InterruptedError):
            self.execute(*call)
        installed = (self.root/self.case.path).read_bytes()
        with patch.object(current_tools, 'raster', side_effect=AssertionError):
            saved = self.execute(*call)
            self.case.check_sweep_files(self.root, expected)
            self.assertEqual(io.checksum(installed), saved['record_sha256'])
            self.assertEqual([(k, v['definition_sha256']) for k, v in saved['candidates'].items()], attempts)
            self.assertEqual(self.execute(*call), dict(saved, status='reused'))
            status = self.execute(*self.prepare(status={}))
        self.assertEqual(status['used']['raster_candidates'], 2)
        self.assertEqual(status['candidates'], saved['candidates'])

    def test_internal_resume(self):
        from tools import production_internal as core
        root = self.case.root('hydrated')
        order, raw, png = self.case.internal_order(root)
        published, get = self.case.transport(raw, root)
        order['source']['published_sha256'] = io.checksum(published)
        def run(request=order, data=png, response=None):
            return core.run(request, published, root, synthetic=True, transport=get, originals=data, response=response)
        def stop(name):
            if name == 'record' and len(json.loads((root/self.case.path).read_bytes())['rasters']) == 4:
                raise InterruptedError
        with patch.object(current, 'checkpoint', stop), self.assertRaises(InterruptedError):
            run()
        with self.assertRaises(ValueError):
            run(dict(order, extra=[dict(slot='B', count=1)]))
        with self.assertRaises(ValueError):
            run(data=dict(png, A=png['B']))
        with patch.object(core.ops, '_sweep', wraps=core.ops._sweep) as sweep:
            sheet = run(data=None)
            self.assertEqual([call.args[2]['slot'] for call in sweep.call_args_list], ['B'])
            self.assertEqual(sheet, run())
            self.assertEqual(sweep.call_count, 1)
        stale = self.case.screening(sheet)
        stale['verdicts'][0]['screening_revision'] += 1
        with self.assertRaises(ValueError):
            run(response=dict(at=sheet['record_sha256'], input=dict(screening=stale)))
        with self.assertRaises(ValueError):
            run(dict(order, source=dict(order['source'], published_sha256=io.checksum(raw))))
        saved = (root/self.case.path).read_bytes()
        (root/self.case.path).write_bytes(raw)
        with self.assertRaises(ValueError):
            run()
        (root/self.case.path).write_bytes(saved)
        proof = json.loads(saved)['rasters'][2]['proof']
        (root/proof['file']).unlink()
        with self.assertRaises((ValueError, FileNotFoundError)):
            run()

    def test_worker_first_offer(self):
        order = self.prepare(direct=self.case.direct_input(self.root))
        result = self.execute(*order)
        self.assertEqual(len(result['candidates']), 2)
        for slot in 'BA':
            op = self.prepare(sweep=self.case.sweep_input(self.root, slot))
            if slot == 'B':
                def interrupt(name):
                    if name == 'record':
                        raise InterruptedError
                with patch.object(current, 'checkpoint', interrupt), self.assertRaises(InterruptedError):
                    self.execute(*op)
                with patch('tools.production_offer.raster_sweep.run', side_effect=AssertionError('repeated sweep')):
                    result = self.execute(*op)
                    self.assertEqual(self.execute(*op), dict(result, status='reused'))
            else:
                result = self.execute(*op)
        self.assertEqual(result['offer']['remaining'], 0)
        self.assertFalse(result['offer']['ready'])
        self.assertEqual(result['used']['raster_candidates'], 8)
        with self.assertRaises(ValueError):
            self.execute(*order)
        sheet = self.execute(*self.prepare(sheet={}))
        ratings = self.case.screening(sheet)
        stale = deepcopy(ratings)
        stale['verdicts'][0]['preview_sha256'] = stale['verdicts'][1]['preview_sha256']
        with self.assertRaises(ValueError):
            self.execute(*self.prepare(screening=stale))
        self.execute(*self.prepare(screening=ratings))
        ids = ['d1', 'd2', 'sweep_a-1', 'sweep_a-2', 'sweep_b-1', 'sweep_b-2']
        short = self.execute(*self.prepare(shortlist=ids[:-1]))
        self.assertEqual(short['valid'], ids[:-1])
        self.assertTrue(short['decision_needed'])
        self.assertFalse(short['offer']['subset_accepted'])
        unbalanced = self.execute(*self.prepare(shortlist=ids[:-1]+['sweep_a-3']))
        self.assertFalse(unbalanced['offer']['ready'])
        self.assertEqual(unbalanced['offer']['missing']['B'], 1)
        result = self.execute(*self.prepare(shortlist=ids))
        self.assertTrue(result['offer']['ready'], result['offer'])
        self.assertEqual(result['state'], 'reveal_review')
        self.assertEqual(result['selected'], dict(reveal='blue', motif=None, raster=None, background=None))
        self.assertEqual(result['used']['raster_candidates'], 8)
        self.assertTrue(all(c['certified'] and c['difficulty'] for c in result['candidates'].values()))
        self.assertEqual(self.execute(*self.prepare(sheet={}))['offer'], result['offer'])

    def test_worker_binding(self):
        from tools import production_offer as offer
        sweep = self.case.sweep_input(self.root, 'A')
        order, envelope, published, get = self.prepare(sweep=sweep)
        before = (self.root/self.case.path).read_bytes()
        for field in ('record_sha256', 'published_sha256'):
            wrong = deepcopy(order)
            wrong['source'][field] = '0'*64
            with self.assertRaises(ValueError):
                self.execute(wrong, offer.request(wrong, synthetic=True), published, get)
        with self.assertRaises(ValueError):
            self.execute(order, envelope + b' ', published, get)
        with self.assertRaises(ValueError):
            self.execute(order, envelope, published, lambda *a, **k: b'changed' if k.get('binary') else get(*a, **k))
        for changed in [dict(slot='B'), dict(binding='0'*64), dict(revision=2), dict(motif_sha256='0'*64),
                        dict(candidate='blue'), dict(record={})]:
            with self.assertRaises(ValueError):
                self.execute(*self.prepare(sweep={**sweep, **changed}))
        self.assertEqual((self.root/self.case.path).read_bytes(), before)


class RemoteTests(unittest.TestCase):
    def setUp(self):
        fixture = publication.WorkPublicationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.f = fixture.fixture
        self.job = 'pz-current'
        self.repo = Path(fixture.remote)
        self.pr = None
        self.state = 'success'
        self.post_count = 0
        self.enterContext(patch.dict(os.environ, GIT_AUTHOR_NAME='Synthetic', GIT_COMMITTER_NAME='Synthetic',
            GIT_AUTHOR_EMAIL='fixture@example.invalid', GIT_COMMITTER_EMAIL='fixture@example.invalid'))
        self.enterContext(patch.object(pw, 'api', side_effect=self.api))
        self.enterContext(patch.object(pw, 'remote_record', side_effect=self.read_record))
        method = 'content/difficulty-method.json'
        for name in (method, 'game/data/background-capability.json'):
            (self.f.root / name).write_bytes((remote.TOOLS / name).read_bytes())
        self.main = fixtures.commit(self.f.root, 'synthetic current method')
        fixtures.git(self.f.root, 'push', str(self.repo), self.main + ':refs/heads/main')
        self.f.job['source_commit'] = self.main
        self.toolbox = self.f.work / 'trusted'
        subprocess.run(['git', 'clone', '-c', 'core.autocrlf=false', '-qb', 'main',
                        str(self.repo), str(self.toolbox)], check=True)
        self.enterContext(patch.object(remote, 'TOOLS', self.toolbox))
        self.area = self.f.work / 'run'
        self.area.mkdir()

    def read_record(self, commit, job):
        return GitSource(self.repo).read(commit, current.path(job))

    def api(self, path, method='GET', value=None):
        repo = {'full_name': pw.REPO}
        if path == '':
            return {**self.fixture.api(path, method, value), **repo, 'id': delivery.REPOSITORIES[pw.REPO],
                    'default_branch': 'main'}
        if path.startswith('actions/workflows/') and '?' not in path:
            name = path.split('/')[-1]
            return {'id': 8 if name == prs.WORKFLOW else 9, 'state': 'active', 'path': '.github/workflows/' + name}
        if path.startswith('issues/'):
            return {'number': 1}
        if path.startswith('compare/'):
            base, head = path.split('/', 1)[1].split('?')[0].split('...')
            ancestor = fixtures.git(self.repo, 'merge-base', base, head)
            count = int(fixtures.git(self.repo, 'rev-list', '--count', base + '..' + head))
            status = 'identical' if base == head else 'ahead' if ancestor == base else 'behind' if ancestor == head else 'diverged'
            return dict(base_commit={'sha': base}, merge_base_commit={'sha': ancestor}, ahead_by=count,
                        total_commits=count, status=status)
        if path.startswith('git/blobs/'):
            from base64 import b64encode
            oid = path.split('/')[-1]
            raw = subprocess.check_output(['git', '-C', str(self.repo), 'cat-file', 'blob', oid])
            return dict(sha=oid, size=len(raw), content=b64encode(raw).decode(), encoding='base64')
        if path.startswith('git/commits/'):
            commit = path.split('/')[-1]
            stamp = int(fixtures.git(self.repo, 'show', '-s', '--format=%ct', commit))
            return {'sha': commit, 'committer': {'date': datetime.fromtimestamp(stamp, timezone.utc).isoformat()},
                    'parents': [{'sha': p} for p in fixtures.git(self.repo, 'show', '-s', '--format=%P', commit).split()],
                    'tree': {'sha': fixtures.git(self.repo, 'rev-parse', commit + '^{tree}')},
                    'message': fixtures.git(self.repo, 'show', '-s', '--format=%B', commit)}
        if path.startswith('git/trees/'):
            oid = path.split('/')[-1]
            rows = subprocess.check_output(['git', '-C', str(self.repo), 'ls-tree', '-z', oid])
            tree = []
            for entry in rows.split(b'\0')[:-1]:
                fields, name = entry.decode().split('\t', 1)
                mode, kind, child = fields.split()
                tree.append(dict(path=name, mode=mode, type=kind, sha=child))
            return dict(sha=oid, truncated=False, tree=tree)
        if path.startswith('pulls?'):
            return [deepcopy(self.pr)] if self.pr else []
        if path == 'pulls' and method == 'POST':
            self.post_count += 1
            head = fixtures.git(self.repo, 'rev-parse', 'refs/heads/' + value['head'])
            self.pr = {'number': 2, 'state': 'open', 'body': value['body'], 'merged': False, 'merged_at': None,
                       'head': {'repo': repo, 'ref': value['head'], 'sha': head},
                       'base': {'repo': repo, 'ref': 'main', 'sha': self.main},
                       'mergeable': True, 'merge_commit_sha': 'c' * 40}
            raise ConnectionError('lost PR response')
        if path == 'pulls/2':
            return deepcopy(self.pr)
        if path.startswith('actions/workflows/8/runs?'):
            return {'workflow_runs': [] if self.state == 'missing' else [{
                'id': 11, 'workflow_id': 8, 'path': '.github/workflows/ci-modular.yml', 'event': 'pull_request',
                'head_sha': 'e' * 40 if self.state == 'wrong-head' else self.pr['head']['sha'],
                'head_branch': self.pr['head']['ref'], 'head_repository': repo, 'repository': repo,
                'run_attempt': 2, 'status': 'completed', 'conclusion': self.state if self.state == 'action_required' else 'success'}]}
        if path == 'actions/runs/11/attempts/2/jobs?per_page=100':
            head = self.pr['head']['sha']
            merge = 'd' * 40 if self.state == 'wrong-merge' else self.pr['merge_commit_sha']
            names = ('docs',) if self.state == 'missing-job' else ('docs', 'verify (source)', 'ci-required')
            return {'total_count': len(names) + 1, 'jobs': [{'name': 'review-attachment', 'head_sha': head, 'run_id': 11,
                'conclusion': 'skipped'}] + [{'name': n, 'head_sha': head, 'run_id': 11, 'conclusion': 'success',
                'steps': [{'name': f'PR 2 / {head} / {self.main} / {merge}', 'conclusion': 'success'}]} for n in names]}
        return self.fixture.api(path, method, value)

    def test_history_accepts_only_accompanied_plans_or_pure_maintenance(self):
        from tools import ci_plan
        from tools.production_remote_basis import History

        req = dict(repository=pw.REPO, job=self.job)
        history = History(self.api)
        root = self.toolbox
        old = ci_plan.plan_path(pw.REPO, 'fix/one')
        new = ci_plan.plan_path(pw.REPO, 'chore/maintenance')
        plan = dict(format='development-ci-plan/v1', issue=f'https://github.com/{pw.REPO}/issues/1168',
                    package='Test', modules=['tools.ci'], core_change=None, test_changes=[],
                    purpose='fixture', omitted='fixture', evidence=dict(mode='none', purpose=None, expires=None))
        (root / old).parent.mkdir(parents=True, exist_ok=True)
        (root / old).write_bytes(current.encoded(plan))
        fixtures.git(root, 'add', old)
        fixtures.git(root, 'commit', '-qm', 'solo')
        solo = fixtures.git(root, 'rev-parse', 'HEAD')
        fixtures.git(root, 'rm', old)
        (root / new).parent.mkdir(parents=True, exist_ok=True)
        (root / new).write_bytes(current.encoded(dict(plan, package=ci_plan.MAINTENANCE)))
        fixtures.git(root, 'add', new)
        fixtures.git(root, 'commit', '-qm', 'maintenance')
        after = fixtures.git(root, 'rev-parse', 'HEAD')
        mixed = self.advance_planning(root, 'candidates.json')
        with self.assertRaisesRegex(ValueError, 'Unaccompanied'):
            history.classify(self.main, solo, req, set())
        self.assertEqual(history.classify(solo, after, req, set()), {'plan-maintenance'})
        with self.assertRaisesRegex(ValueError, 'Mixed'):
            history.classify(solo, mixed, req, set())

    def test_foreign_registration_and_full_merge_history(self):
        from tools.production_remote_basis import History
        from tools.puzzle_production import catalog_integration
        from tests.puzzle_production.current_fixtures import make

        root = self.toolbox
        req = {'main': self.main, 'job': self.job, 'repository': pw.REPO}
        def get(endpoint):
            if endpoint == '':
                return dict(default_branch='main', full_name=pw.REPO, id=delivery.REPOSITORIES[pw.REPO])
            return self.api(endpoint)

        history = History(get)
        source = make(self.f.work / 'foreign-input', identifier='pz-foreign')
        catalog_integration.integrate(source, root, apply=True)
        other = fixtures.commit(root, 'register another puzzle')
        fixtures.git(root, 'push', str(self.repo), 'HEAD:refs/heads/main')
        protected = {current.path(self.job)}
        self.assertEqual(history.compatible(req, self.main, other, protected), ['foreign-integration'])
        with self.assertRaisesRegex(ValueError, 'collides'):
            history.compatible({**req, 'job': 'pz-foreign'}, self.main, other, protected)
        with self.assertRaisesRegex(ValueError, 'Bound source'):
            history.compatible(req, self.main, other, {'game/art/content/pz-foreign.png'})

        fixtures.git(root, 'switch', '-qc', 'hidden')
        (root / 'AGENTS.md').write_bytes(b'changed\n')
        fixtures.git(root, 'add', '--', 'AGENTS.md')
        fixtures.git(root, 'commit', '-qm', 'change a rule on the side branch')
        fixtures.git(root, 'revert', '--no-edit', 'HEAD')
        fixtures.git(root, 'switch', '-q', 'main')
        fixtures.git(root, 'merge', '--no-ff', '-qm', 'merge reverted side branch', 'hidden')
        merged = fixtures.git(root, 'rev-parse', 'HEAD')
        fixtures.git(root, 'push', str(self.repo), 'HEAD:refs/heads/main')
        self.assertEqual(fixtures.git(root, 'diff', '--name-only', other, merged), '')
        with self.assertRaisesRegex(ValueError, 'AGENTS.md'):
            history.compatible(req, self.main, merged, protected)
        fixtures.git(root, 'switch', '-qc', 'foreign-removal', other)
        fixtures.git(root, 'revert', '--no-edit', other)
        removed = fixtures.git(root, 'rev-parse', 'HEAD')
        fixtures.git(root, 'push', str(self.repo), 'HEAD:refs/heads/foreign-removal')
        self.assertEqual(history.classify(other, removed, req, protected), {'foreign-integration'})
        planning = 'tools/plan_web/chapters.json'
        (root / planning).parent.mkdir(parents=True, exist_ok=True)
        (root / planning).write_bytes(b'{}')
        fixtures.git(root, 'add', '--', planning)
        fixtures.git(root, 'commit', '-qm', 'add planning data')
        normal = fixtures.git(root, 'rev-parse', 'HEAD')
        fixtures.git(root, 'update-index', '--chmod=+x', planning)
        fixtures.git(root, 'commit', '-qm', 'executable planning data')
        executable = fixtures.git(root, 'rev-parse', 'HEAD')
        fixtures.git(root, 'push', str(self.repo), 'HEAD:refs/heads/mode')
        with self.assertRaisesRegex(ValueError, 'Nonregular'):
            history.classify(normal, executable, req, protected)
        fixtures.git(root, 'restore', '--worktree', '--', planning)
        fixtures.git(root, 'switch', '-qc', 'renamed', normal)
        fixtures.git(root, 'mv', planning, 'rule.py')
        fixtures.git(root, 'commit', '-qm', 'move planning data into code')
        rename = fixtures.git(root, 'rev-parse', 'HEAD')
        fixtures.git(root, 'push', str(self.repo), 'HEAD:refs/heads/renamed')
        with self.assertRaisesRegex(ValueError, 'rule.py'):
            history.classify(normal, rename, req, protected)

        tree = history.commit(merged)[0]
        with self.assertRaisesRegex(ValueError, 'Incomplete Git tree'):
            History(lambda path: {**get(path), 'truncated': True}).tree(tree)
        with self.assertRaisesRegex(ValueError, 'Incomplete commit comparison'):
            History(lambda path: {**get(path), 'total_commits': 0}).introduced(other, merged)

    def test_step5_recovers_confirmed_pair_after_lost_result_and_two_main_advances(self):
        from base64 import b64encode
        from contextlib import redirect_stdout
        from io import StringIO
        from tools import production_recovery as recovery, production_remote_steps as steps
        from tools.puzzle_production import current_delivery

        from tests.puzzle_production.current_fixtures import make
        f = self.f
        import random
        (f.root / 'game/history.bin').write_bytes(random.Random(1520).randbytes(262144))
        self.main = fixtures.commit(f.root, 'shared history')
        fixtures.git(f.root, 'push', str(self.repo), 'HEAD:main')
        fixtures.git(self.toolbox, 'pull', '--ff-only')
        f.job['source_commit'] = self.main
        f.job['test_only'] = False
        f.input = make(f.work / 'current-method')
        f.incoming = json.loads((f.input / 'manifest.json').read_bytes())
        f.job = fixtures.with_info(f.job)
        f.raster_ready()
        f.job['selected']['raster'] = 'raster-a'
        fixtures.decide(f.job, 'raster')
        f.job['state'] = 'background_review'
        f.publish()
        expected = pw.push_job(f.root, self.job, None)
        f.job['selected']['background'] = 'none'
        for scope in ('background', 'final', 'integration'):
            fixtures.decide(f.job, scope)
        req = self.req('step5', expected, {'background': 'none', 'decisions': f.job['decisions'][-3:]},
                       format=delivery.WIRE_V2, issue=None)
        submission = remote.submit(self.toolbox, req, 'execute')
        inv = dict(ref='refs/heads/' + submission['ref'], commit=submission['commit'], trigger=2,
                   trigger_attempt=1, worker=3, worker_attempt=1, repository_id=delivery.REPOSITORIES[pw.REPO],
                   execution=self.main)
        execution = remote.WorkerExecution(self.repo, req, inv)
        planning = self.f.work / 'planning'
        subprocess.run(['git', 'clone', '-qb', 'main', str(self.repo), str(planning)], check=True)
        initial_delivery = {}
        original = steps.step5
        def calculate(req, request_id, job, data, product, scratch, *, basis):
            completed = original(req, request_id, job, data, product, scratch, basis=basis)
            initial_delivery.update(current_delivery.from_source(GitSource(product), completed, self.job))
            self.advance_planning(planning, 'chapters.json')
            return completed

        push = pw.push_job
        def lose_result(*args, **kwargs):
            push(*args, **kwargs)
            raise ConnectionError('lost result after completed publication')

        log = StringIO()
        with (redirect_stdout(log), patch.object(steps, 'step5', side_effect=calculate) as called,
              patch.object(pw, 'push_job', side_effect=lose_result), self.assertRaises(ConnectionError)):
            self.execute(req, execution=execution, check_invocation=execution.check)
        self.assertEqual(called.call_count, 1)
        product_ref, work_ref = ('refs/heads/' + prs.product_branch(self.job), 'refs/heads/content/pw/' + self.job)
        head, work = (git.remote_head(self.repo, ref) for ref in (product_ref, work_ref))
        parent = fixtures.git(self.repo, 'rev-parse', head+'^')
        self.assertEqual(parent, execution.basis)
        self.assertNotEqual(parent, self.main)
        self.assertEqual(fixtures.git(self.repo, 'rev-parse', work+'^'), expected)
        self.assertEqual(initial_delivery, current_delivery.from_source(GitSource(self.repo), head, self.job))
        record = pw.bound_record(self.read_record(work, self.job), self.job)
        self.assertEqual(record['integration']['commit'], head)
        self.assertEqual(record['budgets'], f.job['budgets'])
        basis = self.advance_planning(planning, 'puzzles.json')
        fresh = f.work / 'retry-after-publication'
        fresh.mkdir()
        retry = remote.WorkerExecution(self.repo, req, {**inv, 'worker_attempt': 2})
        repo = {'full_name': pw.REPO, 'id': inv['repository_id']}
        marker = remote.digest(req)
        self.pr = {'number': 2, 'state': 'open', 'body': reader.marker(self.job, marker), 'merged': False,
                   'head': {'repo': repo, 'ref': prs.product_branch(self.job), 'sha': head},
                   'base': {'repo': repo, 'ref': 'main', 'sha': basis}}
        with (patch.object(steps, 'step5', side_effect=AssertionError('Repeated Step 5')),
              patch.object(pw, 'push_job', side_effect=AssertionError('Repeated publication'))):
            result = self.execute(req, fresh, execution=retry, check_invocation=retry.check)
        self.assertEqual((result['status'], result['product_parent'], result['execution_binding']),
                         ('recovery-required', parent, retry.proof(basis)))
        self.assertIsNone(result['seconds']['computation'])
        self.assertEqual(self.read_record(work, self.job), current.encoded(record))
        note, = [line.removeprefix('::notice::') for line in log.getvalue().splitlines()
                 if line.startswith('::notice::' + reader.PAIR_MARKER)]
        request_branch = submission['ref']
        common = dict(repository=repo, head_repository=repo, status='completed')
        trigger = dict(common, id=2, run_attempt=1, workflow_id=7, event='push',
                       path='.github/workflows/work-growth.yml', head_branch=request_branch,
                       head_sha=submission['commit'], conclusion='success')
        original_run = dict(common, id=3, run_attempt=1, workflow_id=9, event='workflow_run',
                            path='.github/workflows/pw-remote.yml', head_branch='main', head_sha=self.main,
                            display_title='PW remote ' + request_branch, conclusion='failure')
        worker = dict(name='worker', id=41, run_id=3, run_attempt=1, head_sha=self.main,
                      status='completed', conclusion='failure', check_run_url=f'https://api.github.com/repos/{pw.REPO}/check-runs/41')
        def originals(path, *args):
            if path.startswith('actions/workflows/pw-remote.yml/runs?'):
                # The readback attempt and another run have no matching prepared pair.
                return {'total_count': 2, 'workflow_runs': [{**original_run, 'id': 5}, {**original_run, 'run_attempt': 2}]}
            if path.startswith(('actions/runs/5/attempts/1/jobs?', 'actions/runs/3/attempts/2/jobs?')):
                return {'total_count': 0, 'jobs': []}
            if path.startswith('actions/runs/3/attempts/1/jobs?'):
                return {'total_count': 1, 'jobs': [worker]}
            if path == 'actions/runs/3/attempts/1':
                return original_run
            if path == 'actions/runs/2/attempts/1':
                return trigger
            if path.startswith('check-runs/41/annotations?'):
                return [{'annotation_level': 'notice', 'message': note}]
            if path == f'contents/{current.path(self.job)}?ref={expected}':
                raw = self.read_record(expected, self.job)
                return dict(content=b64encode(raw).decode(), encoding='base64', path=current.path(self.job),
                            type='file', size=len(raw), sha=reader.blob_id(raw),
                            url=f'https://api.github.com/repos/{pw.REPO}/{path}')
            if path in (reader.pr_query(pw.REPO, self.job), 'pulls/2'):
                self.pr['head']['sha'] = git.remote_head(self.repo, product_ref)
            return self.api(path, *args)

        recover = self.req('recover-step5', work, {'origin_request': submission['commit'], 'product': head, 'pr': 2},
                           format=reader.RECOVERY, issue=None)
        recover.update(main=basis, tools=basis)
        fixtures.git(self.toolbox, 'pull', '--ff-only')
        with (patch.object(pw, 'api', side_effect=originals),
              patch.object(steps, 'step5', side_effect=AssertionError('Repeated Step 5')),
              patch.object(pw, 'push_job', side_effect=AssertionError('Repeated publication'))):
            prior = recovery.predecessor_originals(pw.api, recover)
            self.assertEqual(reader.recovery_predecessor(recover, record, prior), marker)
            invalid = deepcopy(prior)
            invalid['execution_origin']['candidate']['attempt']['run_attempt'] = 2
            with self.assertRaisesRegex(ValueError, 'Different prepared Step 5 worker attempt'):
                reader.recovery_predecessor(recover, record, invalid)
            # Emulate only the other job's admission and stop at hydration.
            # Both local entry points must negotiate against the same history.
            from concurrent.futures import ThreadPoolExecutor
            from threading import Barrier, local


            area = f.work / 'mixed'
            area.mkdir()
            other = 'pz-parallel'
            db = area / 'picross-production/objects.git'
            launch = subprocess.Popen
            thread = local()
            preflight = remote.preflight

            def admit(root, order, *args, **kwargs):
                if order['job'] == other:
                    return dict(request=remote.digest(order), main=order['main'], work_head=order['expected'], product=None, job_lease='free')
                return preflight(root, order, *args, **kwargs)

            def trace(command, *args, **kwargs):
                if 'fetch' in command and hasattr(thread, 'pack'):
                    kwargs['env'] = dict(kwargs.get('env') or os.environ, GIT_TRACE_PACKFILE=str(thread.pack))
                return launch(command, *args, **kwargs)

            store = remote.ws.store_for

            def synchronized_store(*args):
                paths = store(*args)
                if not thread.started:
                    thread.started = True
                    gate.wait(timeout=60)
                return paths

            def run(order):
                thread.started = False
                thread.pack = area / (order['job'] + suffix)
                return self.execute(order, area)

            for cold in (True, False):
                gate = Barrier(2)
                suffix = '-cold.pack' if cold else '-delta.pack'
                if not cold:
                    basis = self.advance_planning(planning, 'candidates.json')
                    self.pr['base']['sha'] = basis
                    fixtures.git(self.toolbox, 'pull', '--ff-only')
                    recover.update(main=basis, tools=basis)
                fixtures.git(self.repo, 'update-ref', 'refs/heads/content/pw/' + other, basis)
                ordinary = dict(req, job=other, main=basis, tools=basis, expected=basis)
                from contextlib import nullcontext
                stop = patch.object(recovery, 'product_diff', side_effect=InterruptedError) if cold else nullcontext()
                with (stop, patch.object(git, 'REMOTE', self.repo.as_uri()),
                      patch.object(remote, 'preflight', side_effect=admit),
                      patch.object(remote.ws, 'store_for', side_effect=synchronized_store),
                      patch.object(pw, 'resume', side_effect=InterruptedError),
                      patch.object(subprocess, 'Popen', side_effect=trace),
                      ThreadPoolExecutor(2) as pool):
                    normal = pool.submit(run, ordinary)
                    pair = pool.submit(run, recover)
                    with self.assertRaises(InterruptedError):
                        normal.result()
                    if cold:
                        with self.assertRaises(InterruptedError):
                            pair.result()
                    else:
                        recovered = pair.result()
                packs = [p.read_bytes() for p in area.glob('*' + suffix)]
                self.assertTrue(all(raw.startswith(b'PACK') for raw in packs))
                total = sum(map(len, packs))
                print('Shared fetch', suffix, total, flush=True)
                self.assertLess(total, 400000 if cold else 10000)
                self.assertGreater(total, 262144 if cold else 0)
                for tip in (basis, expected, head, work, head if cold else recovered['head'], work if cold else recovered['work']):
                    self.assertNotIn('?', fixtures.git(db, 'rev-list', '--objects', '--missing=print', tip))
                private = area / ('pw-' + remote.digest(ordinary)[:16]) / ('job-' + other)
                self.assertEqual(remote.ws.read_binding(private)['store'], str(db))
                if not cold:
                    self.assertTrue((db.parent / ('job-' + self.job)).is_dir())
        self.assertEqual((recovered['status'], recovered['pr'], self.post_count), ('pr-bound', 2, 0))
        updated = pw.bound_record(self.read_record(recovered['work'], self.job), self.job)
        self.assertEqual(updated, {**record, 'integration': {**record['integration'], 'commit': recovered['head']}})
        name = steps.plans.product_path(req['repository'], self.job)
        for oid in (head, recovered['head']):
            self.assertEqual(git.git(self.repo, 'show', oid + ':' + name), current.encoded(steps.package(req)))
        self.assertEqual(initial_delivery, current_delivery.from_source(GitSource(self.repo), recovered['head'], self.job))

    def advance_planning(self, root, name):
        path = root / 'tools' / 'plan_web' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'[]\n')
        fixtures.git(root, 'add', '--', 'tools/plan_web/' + name)
        fixtures.git(root, 'commit', '-qm', name)
        oid = fixtures.git(root, 'rev-parse', 'HEAD')
        fixtures.git(root, 'push', str(self.repo), oid + ':refs/heads/main')
        return oid

    def test_worker_progress_and_replay_bind_one_operation(self):
        from tools import production_remote_steps as steps
        self.f.job['test_only'] = False
        _, source, _, _, _ = self.color_session()
        work = git.remote_head(self.repo, 'refs/heads/content/pw/' + self.job)
        req = self.req('step3', work, {'profile_check': {
            'source': source('clasp'), 'profile': 'paired', 'rationale': 'Compare attempt bindings'}},
            format=delivery.WIRE_V2, delivery=[{'role': 'proof', 'candidate': 'clasp'}])
        submission = remote.submit(self.toolbox, req, 'execute')
        execution = self.advance_planning(self.toolbox, 'chapters.json')
        planning = self.f.work / 'planning'
        inv = dict(ref='refs/heads/' + submission['ref'], commit=submission['commit'], trigger=2, trigger_attempt=1,
                   worker=3, worker_attempt=1, repository_id=delivery.REPOSITORIES[pw.REPO], execution=execution)
        worker = remote.WorkerExecution(self.repo, req, inv)
        record = self.read_record(work, self.job)
        api = pw.api.side_effect
        with patch.object(pw, 'api', side_effect=lambda path, *args: ({'full_name': pw.REPO,
                'id': inv['repository_id'], 'default_branch': 'main'} if path == '' else api(path, *args))):
            worker.history.get = pw.api
            writer = steps.step3
            def once(*args):
                result = writer(*args)
                subprocess.run(['git', 'clone', '-qb', 'main', str(self.repo), str(planning)], check=True)
                self.advance_planning(planning, 'puzzles.json')
                return result
            with patch.object(steps, 'step3', side_effect=once) as compute:
                result = self.execute(req, execution=worker, check_invocation=worker.check)
                again = self.execute(req, execution=worker, check_invocation=worker.check)
            self.assertEqual(compute.call_count, 1)
            self.assertEqual(result['work'], again['work'])
            self.assertEqual(result['execution_binding'], worker.proof())
            self.assertNotEqual(worker.basis, execution)
            self.assertEqual(self.read_record(work, self.job), record)
            self.assertEqual(result['request'], remote.digest(req))
            path = planning / 'AGENTS.md'
            path.write_text('Changed rules\n', encoding='utf-8')
            fixtures.git(planning, 'add', 'AGENTS.md')
            fixtures.git(planning, 'commit', '-qm', 'change rule')
            fixtures.git(planning, 'revert', '--no-edit', 'HEAD')
            fixtures.git(planning, 'push', str(self.repo), 'HEAD:refs/heads/main')
            with self.assertRaisesRegex(remote.RequestBlocked, 'AGENTS.md'):
                worker.check()

    def choice_request(self, *, multiple=False, flow=False):
        f = self.f
        f.job['test_only'] = False
        if multiple:
            f.job = current.upgrade(f.job)
        if flow:  # PW-RASTER-B: a new order's record carries the marker and the new limits.
            f.job['raster_flow'] = current.raster_inputs.FLOW
            f.job['budgets']['limits'] = dict(current.raster_inputs.LIMITS)
        f.job['assets'] = [f.asset('reveal-a', 'reveal')]
        f.job['state'] = 'reveal_review'
        f.publish()
        f.job['selected']['reveal'] = 'reveal-a'
        fixtures.decide(f.job, 'reveal')
        if multiple:
            from tools.test_production_workspace import add_motif_options
            add_motif_options(f)
        else:
            f.job['assets'].append(f.asset('motif-a', 'motif'))
            f.job['state'] = 'motif_review'
        f.publish()
        work = pw.push_job(f.root, self.job, None)
        record = pw.bound_record(self.read_record(work, self.job), self.job)
        # Simulate the submitted PW declaration, resolving its ID and entry against the pinned record.
        key = 'motif-b' if multiple else 'motif-a'
        motif = current.findings.subjects(record)[key]
        approved = record['parameters']['proposed'][0] if multiple else structured_parameters()
        return self.req('step3', work, {'choice': {
            'candidate': key, 'motif_sha256': motif['file']['sha256'], 'approved': [approved],
            'declaration': {'actor': 'Synthetic reviewer', 'statement': f'Adopt {key} and the corridor',
                            'timestamp_utc': '2026-01-01T10:00:00Z'}}})

    def test_workspace_rebinds_compatible_progress_and_preserves_choice(self):
        req = self.choice_request()
        sent = remote.submit(self.toolbox, req, 'execute')
        invocation = dict(ref='refs/heads/' + sent['ref'], commit=sent['commit'],
                          trigger=8, trigger_attempt=1, worker=9, worker_attempt=1,
                          repository_id=delivery.REPOSITORIES[pw.REPO], execution=self.main)
        execution = remote.WorkerExecution(self.repo, req, invocation)
        other = self.f.work / 'planning-main'
        subprocess.run(['git', 'clone', '-qb', 'main', str(self.repo), str(other)], check=True)
        # A warm store must still observe Main after checking local objects.
        warm = self.area / 'warm'
        warm.mkdir()
        remote.ws.prepare(warm, self.job, self.main, self.main, req['expected'])
        with (patch.object(remote.ws.transport, 'git', wraps=remote.ws.transport.git) as local,
              patch.object(remote.ws.transport, 'remote_heads', side_effect=[
                  (self.main, req['expected']), ('a'*40, req['expected'])])):
            with self.assertRaisesRegex(ValueError, 'Main or work ref changed'):
                remote.ws.prepare(warm, self.job, self.main, self.main, req['expected'])
            self.assertFalse(any('fetch' in call.args for call in local.call_args_list))
        transport = remote.ws.transport.git
        advances = iter(('chapters.json', 'puzzles.json'))
        changed = []

        def advance_on_fetch(root, *args, **kwargs):
            result = transport(root, *args, **kwargs)
            if args[:4] == ('fetch', '--no-tags', '--no-write-fetch-head', '--'):
                name = next(advances, None)
                if name:
                    changed.append(self.advance_planning(other, name))
            return result

        with patch.object(remote.ws.transport, 'git', side_effect=advance_on_fetch):
            result = self.execute(req, execution=execution, check_invocation=execution.check)
        record = pw.bound_record(self.read_record(result['work'], self.job), self.job)
        self.assertEqual(len(changed), 2)
        self.assertEqual((execution.preparation_retries, result['main'], result['tools']),
                         (2, changed[-1], self.main))
        self.assertEqual(record['state'], 'motif_approved')
        self.assertEqual(record['parameters']['approved'], req['input']['choice']['approved'])
        self.assertEqual(record['budgets'], pw.bound_record(self.read_record(req['expected'], self.job), self.job)['budgets'])
        self.assertEqual(record['rasters'], [])

    def test_recovery_of_historical_two_attempt_chain(self):
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from threading import Barrier

        from tools import production_remote_continuation as originals, production_remote_resume as recovery
        from tools import production_remote_status as status
        from tools import production_remote_steps as steps
        from tools.production_remote_basis import MOTIF_IDEAS, History

        def stage(name, data):
            file = self.toolbox / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
            fixtures.git(self.toolbox, 'add', name)

        stage(MOTIF_IDEAS, self.job.encode())
        stage('tools/production_remote_basis.py', b'# Original basis')
        stage('tools/production_workspace/inbox_writer.py', b'# Original inbox')
        self.main = fixtures.commit(self.toolbox, 'Plan current motif')
        fixtures.git(self.toolbox, 'push', str(self.repo), 'HEAD:refs/heads/main')
        req = self.choice_request()
        initial = remote.submit(self.toolbox, req, 'execute')
        origin = {'format': recovery.FORMAT, 'ref': 'refs/heads/' + initial['ref'],
                  'commit': initial['commit'], 'main': None}
        source_main = self.main
        stage(MOTIF_IDEAS, b'other motif')
        solo = fixtures.commit(self.toolbox, 'Remove current idea')
        stage(MOTIF_IDEAS, b'revised list')
        from tools.ci_plan import plan_path
        stage(plan_path(req['repository'], 'fix/planning'), current.encoded(dict(format='development-ci-plan/v1', package='planning')))
        for name in ('tools/plan_web/puzzles.json',
                     'tools/plan_web/idea-resolution-requests/55ef4ca7-7d9e-4297-9933-04b203debf18.json'):
            stage(name, b'{}')
        planned = self.advance_planning(self.toolbox, 'candidates.json')
        history = History(self.api)
        for before, after in ((source_main, solo), (solo, planned)):
            self.assertEqual(history.classify(before, after, req, set()), {'planning'})
            with self.assertRaisesRegex(ValueError, 'Bound source'):
                history.classify(before, after, req, {MOTIF_IDEAS})

        with self.assertRaisesRegex(ValueError, 'existing motif list'):
            history.classify(source_main, fixtures.git(self.toolbox, 'rev-parse', source_main + '^'), req, set())

        for path in (recovery.PATH, 'tools/production_remote.py', 'tools/production_git_workspace.py'):
            stage(path, b'# Synthetic recovery tool transition')
        stage('.ci/package.json', current.encoded({'package': 'PUBLISH-B', 'issue': recovery.PUBLISH_ISSUE}))
        publish_b = fixtures.commit(self.toolbox, 'Add synthetic recovery tool revision')
        self.enterContext(patch.object(recovery, 'PUBLISH_B', publish_b))
        for path in sorted(recovery.B2_PATHS):
            if path in recovery.B2_TOOLS:
                stage(path, (Path(__file__).parents[1] / path).read_bytes())
            elif path == '.ci/package.json':
                stage(path, current.encoded({'package': 'PW-PUBLISH-B2', 'issue': recovery.PUBLISH_ISSUE}))
            else:
                stage(path, b'Synthetic B2 change')
        origin['main'] = fixtures.commit(self.toolbox, 'Update recovery for editorial planning')
        fixtures.git(self.toolbox, 'push', str(self.repo), 'HEAD:refs/heads/main')
        with self.assertRaisesRegex(ValueError, 'Unapproved B2 paths'):
            recovery.compatible(history, req, origin['main'], origin['main'], origin, {'tools/production_workspace/inbox_writer.py'})
        for index, name in enumerate(('docs/production/rule.md', 'tools/production_remote.py', recovery.PATH)):
            branch = f'unexpected-change-{index}'
            fixtures.git(self.toolbox, 'switch', '-qc', branch, 'main')
            stage(MOTIF_IDEAS, b'new idea')
            stage(name, b'unexpected change')
            changed = fixtures.commit(self.toolbox, name)
            fixtures.git(self.toolbox, 'push', str(self.repo), 'HEAD:refs/heads/' + branch)
            with self.assertRaisesRegex(ValueError, 'Different B2 tool|Unexpected recovery|Unapproved B2 paths' if name == recovery.PATH else name):
                recovery.compatible(history, req, changed, changed, dict(origin, main=changed), set())
        fixtures.git(self.toolbox, 'switch', '-q', 'main')
        invocation = {'trigger': 73, 'trigger_attempt': 1, 'worker': 74, 'worker_attempt': 1,
                      'repository_id': delivery.REPOSITORIES[pw.REPO], 'execution': origin['main']}
        repo = {'full_name': pw.REPO, 'id': invocation['repository_id']}
        branch = remote.request_name(origin['ref'])
        trigger = {'id': 11, 'run_attempt': 1, 'status': 'completed', 'conclusion': 'success',
                   'repository': repo, 'head_repository': repo, 'workflow_id': 9, 'event': 'push',
                   'head_branch': branch, 'head_sha': origin['commit'], 'path': '.github/workflows/work-growth.yml'}
        worker = dict(trigger, id=12, run_attempt=2, conclusion='failure', event='workflow_run', head_branch='main',
                      head_sha=source_main, path='.github/workflows/pw-remote.yml', workflow_id=10,
                      display_title='PW remote ' + branch)

        def at(second, precise=False):
            return f'2026-01-01T10:00:{second:02d}' + ('.0000000Z' if precise else 'Z')

        def step(name, start, end, conclusion='success'):
            return dict(name=name, status='completed', conclusion=conclusion, started_at=at(start), completed_at=at(end))

        def job(number):
            return dict(worker, id=number + 20, run_id=12, run_attempt=number, name='worker',
                        check_run_url=f'https://api.github.com/repos/{pw.REPO}/check-runs/{number + 20}',
                        labels=['ubuntu-24.04'], runner_group_name='GitHub Actions', steps=[
                            step('Set up job', 0, 1),
                            step('Run actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1', 1, 3),
                            step(recovery.PREFLIGHT, 5, 10), step('Install trusted image dependencies', 11, 12),
                            step(reader.PUBLISH_STEP, 20, 30, 'failure'), step(recovery.UPLOAD, 31, 31, 'skipped'),
                            step(recovery.PAUSE, 32, 32, 'skipped')])

        modern = []
        technical = {}
        technical_logs = {}

        def add_technical(inv):
            pushed = dict(trigger, id=inv['trigger'], head_branch=remote.request_name(inv['ref']), head_sha=inv['commit'])
            running = dict(worker, id=inv['worker'], run_attempt=inv['worker_attempt'],
                           head_sha=inv['execution'], status='in_progress', conclusion=None,
                           display_title='PW remote ' + pushed['head_branch'])
            technical[inv['worker']] = (pushed, running)
            return running

        def log(ident):
            if ident in technical_logs:
                return technical_logs[ident]
            number = ident - 20
            inv = dict(invocation, format='pw-request-invocation/v1', ref=origin['ref'], commit=origin['commit'],
                       trigger=11, worker=12, worker_attempt=number, execution=source_main)
            proof = reader.execution_binding(req, origin['ref'], origin['commit'], inv, source_main)
            notes = ['##[notice]' + remote.INVOCATION_MARKER + json.dumps(inv)]
            notes.extend('##[notice]PW-Execution: ' + json.dumps({'phase': phase, 'binding': proof})
                         for phase in ('request', 'preflight'))
            error = recovery.LEGACY_EARLY if number == 1 else recovery.LEGACY_BLOCK
            events = [(0, 'Hosted Compute Agent'), (1, 'Image: ubuntu-24.04'),
                      *((6, note) for note in notes),
                      (20, '##[group]Run python3 -B -m tools.production_remote worker --root "$RUNNER_TEMP" --auth GH_TOKEN'),
                      *((25, note) for note in notes),
                      (29, f'PW remote blocked [operation]: {error}. Read the bound work and current attempt to establish what completed.'),
                      (30, '##[error]Process completed with exit code 1.'), (35, 'Cleaning up orphan processes')]
            if modern:
                events = [entry for entry in events if entry[0] != 25]
                events.extend((25, line) for line in modern)
                events.sort(key=lambda entry: entry[0])
            return ''.join(f'{at(second, True)} {message}\n' for second, message in events)

        def api(path, *args):
            route = path.partition('?')[0]
            if route == 'actions/workflows/pw-remote.yml':
                return {'id': 10, 'state': 'active', 'path': worker['path']}
            if route.startswith('git/matching-refs/'):
                prefix = 'refs/' + route.removeprefix('git/matching-refs/')
                lines = fixtures.git(self.repo, 'for-each-ref', '--format=%(refname) %(objectname)', prefix).splitlines()
                return [{'ref': name, 'object': {'type': 'commit', 'sha': head}}
                        for name, head in (line.split() for line in lines)]
            if route in ('actions/workflows/9/runs', 'actions/workflows/10/runs'):
                rows = [trigger, *(a for a, _ in technical.values())] if '/9/' in route else [
                    worker, *(b for _, b in technical.values())]
                return {'total_count': len(rows), 'workflow_runs': rows}
            if route == '':
                return {**repo, 'default_branch': 'main'}
            for pushed, running in technical.values():
                if route in (f'actions/runs/{pushed["id"]}', f'actions/runs/{pushed["id"]}/attempts/1'):
                    return pushed
                address = f'actions/runs/{running["id"]}'
                if route in (address, address + '/attempts/1'):
                    return running
                if route == address + '/attempts/1/jobs':
                    identifier = running['id'] + 100
                    row = dict(job(1), id=identifier, run_id=running['id'], head_sha=running['head_sha'],
                               check_run_url=f'https://api.github.com/repos/{pw.REPO}/check-runs/{identifier}')
                    return {'total_count': 1, 'jobs': [row]}
            if route in ('actions/runs/11', 'actions/runs/11/attempts/1'):
                return trigger
            if route == 'actions/runs/12':
                return worker
            if route.startswith('actions/runs/12/attempts/'):
                number = int(route.split('/')[4])
                if route.endswith('/jobs'):
                    return {'total_count': 1, 'jobs': [job(number)]}
                return dict(worker, run_attempt=number)
            return self.api(path, *args)

        predecessor = {'publication': {'state': 'predecessor'}, 'request_ref': {'state': 'present'},
                       'main': origin['main']}
        with patch.object(originals, 'original_log', side_effect=log), patch.object(recovery, 'LEGACY_TOOL', source_main):
            report = status.continuation_state(predecessor, api, req, origin['ref'], origin['commit'])
            self.assertEqual(report['state'], 'continuable', report)
        submitted = remote.submit(self.toolbox, req, 'execute', recovery=origin)
        self.assertNotEqual(initial['ref'], submitted['ref'])
        invocation.update(ref='refs/heads/' + submitted['ref'], commit=submitted['commit'])
        add_technical(invocation)
        with (patch.object(pw, 'api', side_effect=api), patch.object(originals, 'original_log', side_effect=log),
              patch.object(steps, 'sweep', side_effect=AssertionError('unexpected raster work')),
              patch.object(steps, 'step3', wraps=steps.step3) as compute):
            execution = remote.WorkerExecution(self.repo, req, invocation, recovery=origin)
            with self.assertRaisesRegex(ValueError, 'Unqualified historical runner'):
                self.execute(req, execution=execution, check_invocation=execution.check)
            compute.assert_not_called()
            # The first technical ref remains attributable even after Main advances and a second ref is made.
            other_checkout = self.f.work / 'recovery-planning'
            subprocess.run(['git', 'clone', '-qb', 'main', str(self.repo), str(other_checkout)], check=True)
            advanced = self.advance_planning(other_checkout, 'chapters.json')
            later_origin = dict(origin, main=advanced)
            second = remote.submit(self.toolbox, req, 'execute', recovery=later_origin)
            later = dict(invocation, ref='refs/heads/' + second['ref'], commit=second['commit'],
                         trigger=17, worker=18, execution=advanced)
            first_run = technical[invocation['worker']][1]
            add_technical(later)
            predecessor_state = {'publication': {'state': 'predecessor'}, 'request_ref': {'state': 'present'},
                                 'main': advanced}
            folder = self.f.work / 'blocked-recovery'
            folder.mkdir()
            prior_inv = dict(invocation, format='pw-request-invocation/v1')
            note = '##[notice]' + remote.INVOCATION_MARKER + json.dumps(prior_inv)
            technical_logs[invocation['worker'] + 100] = (
                f'{at(6, True)} {note}\n{at(25, True)} {note}\n'
                f'{at(28, True)} ##[error]Process completed with exit code 1.\n')
            with (patch.object(recovery, 'LEGACY_TOOL', source_main), patch.object(remote, 'TOOLS', other_checkout)):
                for prior_status, error in (('in_progress', 'still running'), ('completed', 'phase sequence')):
                    first_run.update(status=prior_status, conclusion='failure' if prior_status == 'completed' else None)
                    rejected = remote.WorkerExecution(self.repo, req, later, recovery=later_origin)
                    with self.assertRaisesRegex(ValueError, error):
                        self.execute(req, folder, execution=rejected, check_invocation=rejected.check)
                    report = status.continuation_state(predecessor_state, api, req, origin['ref'], origin['commit'])
                    self.assertEqual(report['state'], 'unresolved')
                # A recorded push still binds the failed worker after its live technical ref disappears.
                fixtures.git(self.repo, 'update-ref', '-d', invocation['ref'], invocation['commit'])
                rejected = remote.WorkerExecution(self.repo, req, later, recovery=later_origin)
                with self.assertRaisesRegex(ValueError, 'phase sequence'):
                    self.execute(req, folder, execution=rejected, check_invocation=rejected.check)
            compute.assert_not_called()
            self.assertEqual(git.remote_head(self.repo, 'refs/heads/content/pw/' + self.job), req['expected'])
            fixtures.git(self.repo, 'update-ref', invocation['ref'], invocation['commit'], '0' * 40)
            fixtures.git(self.repo, 'update-ref', '-d', later['ref'], later['commit'])
            technical.pop(later['worker'])
            first_run.update(status='in_progress', conclusion=None)

            from tools.production_remote_checkpoint import Checkpoint
            with patch.object(recovery, 'LEGACY_TOOL', source_main):
                fresh, checkpoint, draft, observed, download = self.timeout_attempts(
                    req, recovery_binding=origin, actions_api=api)
                first_run['run_attempt'] = 2
                retained_root = self.f.work / 'foreign-timeout-proof'
                retained_root.mkdir()
                invalid = Checkpoint(retained_root, req, invocation['commit'], 74, 2, execution=checkpoint.execution)

                def foreign_proof(path, *args):
                    if path.startswith('check-runs/76/annotations'):
                        note, = observed(path, *args)
                        phase = json.loads(note['message'].removeprefix('PW-Execution: '))
                        phase['binding']['recovery']['commit'] = '9' * 40
                        return [{'message': 'PW-Execution: ' + json.dumps(phase)}]
                    return observed(path, *args)

                with (patch.object(inspect, 'download_uploaded', download), patch.object(pw, 'api', side_effect=foreign_proof),
                      self.assertRaisesRegex(ValueError, 'Foreign checkpoint execution')):
                    self.execute(req, retained_root, checkpoint=invalid, execution=invalid.execution,
                                 check_invocation=invalid.execution.check)

                contender = self.f.work / 'contender'
                contender.mkdir()
                other = remote.WorkerExecution(self.repo, req, dict(invocation, worker_attempt=2), recovery=origin)
                competing = Checkpoint(contender, req, invocation['commit'], 74, 2, execution=other)
                barrier, installed = Barrier(2, timeout=60), []
                push = pw.push_job

                def lose_response(data, *args, **kwargs):
                    self.assertEqual(io.read(data, current.path(self.job), current.LIMIT), current.encoded(draft))
                    barrier.wait()
                    committed = push(data, *args, **kwargs)
                    installed.append(committed)
                    raise ConnectionError('lost worker response after publisher success')

                with (patch.object(inspect, 'download_uploaded', download), patch.object(pw, 'api', side_effect=observed),
                      patch.object(pw, 'push_job', side_effect=lose_response), ThreadPoolExecutor(max_workers=2) as pool):
                    futures = [pool.submit(self.execute, req, item.root, execution=item.execution,
                                           check_invocation=item.execution.check, checkpoint=item)
                               for item in (checkpoint, competing)]
                    for future in futures:
                        self.assertIsInstance(future.exception(timeout=180), (ConnectionError, ValueError))
                self.assertEqual(len(installed), 1)
                result = self.execute(req, execution=execution, check_invocation=execution.check)
                self.assertEqual(compute.call_count, 1)

        self.assertEqual(result['work'], installed[0])
        self.assertEqual(result['request'], remote.digest(req))
        self.assertEqual(result['execution_binding']['recovery'], origin)
        self.assertEqual(git.remote_head(self.repo, origin['ref']), origin['commit'])
        self.assertEqual(self.post_count, 0)
        record = pw.bound_record(self.read_record(result['work'], self.job), self.job)
        self.assertEqual(record['state'], 'motif_approved')
        self.assertEqual(record['parameters']['approved'], req['input']['choice']['approved'])
        declared = next(item for item in record['decisions'] if item['scope'] == 'motif')
        self.assertEqual({key: declared[key] for key in req['input']['choice']['declaration']},
                         req['input']['choice']['declaration'])
        self.assertEqual(record['rasters'], [])
        self.assertEqual(record['budgets'], pw.bound_record(self.read_record(req['expected'], self.job), self.job)['budgets'])

        # The repaired tool family supplies the new terminal proof for a separate parameters request.
        self.main = source_main = advanced
        fixtures.git(self.toolbox, 'merge', '--ff-only', advanced)
        technical.clear()
        approved = deepcopy(record['parameters']['approved'])
        approved[0]['constraints']['width']['maximum'] += 1
        declaration = dict(req['input']['choice']['declaration'], statement='Allow one extra column')
        req = self.req('step3', result['work'], {'parameters': {
            'motif_sha256': req['input']['choice']['motif_sha256'], 'previous': remote.digest(record['parameters']['approved']),
            'approved': approved, 'declaration': declaration}})
        initial = remote.submit(self.toolbox, req, 'execute')
        origin = dict(origin, ref='refs/heads/' + initial['ref'], commit=initial['commit'], main=self.main)
        branch = remote.request_name(origin['ref'])
        trigger.update(head_branch=branch, head_sha=origin['commit'])
        worker.update(run_attempt=1, head_sha=source_main, display_title='PW remote ' + branch)
        inv = dict(invocation, format='pw-request-invocation/v1', ref=origin['ref'], commit=origin['commit'],
                   trigger=11, execution=source_main, worker=12)

        def stop_in_cli(stage, module, name):
            halted = self.f.work / ('halted-' + stage)
            halted.mkdir()
            execution = remote.WorkerExecution(halted, req, inv)
            stdout = StringIO()

            def event(*args, **kwargs):
                execution.check()
                print('::notice::' + remote.INVOCATION_MARKER + json.dumps(inv))
                execution.record('request')
                return req, 'execute', origin['ref'], origin['commit'], execution

            with (patch('sys.argv', ['production_remote', 'worker', '--root', str(halted)]),
                  patch.dict(os.environ, GITHUB_RUN_ID='12', GITHUB_RUN_ATTEMPT='1'),
                  patch.object(pw, 'select_token', return_value='synthetic-token'),
                  patch.object(remote, 'event_request', side_effect=event),
                  patch.object(module, name, side_effect=remote.ws.PreparationBasisChanged('synthetic race')) as preparation,
                  patch.object(steps, 'step3', side_effect=AssertionError('unexpected domain execution')),
                  patch.object(pw, 'push_job', side_effect=AssertionError('unexpected publication')),
                  redirect_stdout(stdout), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as stopped):
                remote.main()
            self.assertEqual((stopped.exception.code, preparation.call_count), (1, 8))
            self.assertEqual((execution.effects, execution.fresh_workspace), ('preparation', stage == 'workspace'))
            lines = stdout.getvalue().splitlines()
            terminal, = [line for line in lines if line.startswith('::notice::' + recovery.TERMINAL)]
            self.assertEqual(json.loads(terminal.removeprefix('::notice::' + recovery.TERMINAL)),
                             recovery.terminal_marker(execution, stage))
            return ['##[notice]' + line.removeprefix('::notice::') for line in lines]

        with patch.object(pw, 'api', side_effect=api):
            markers = {}
            history = remote.WorkerExecution(self.repo, req, inv).history
            for stage, module, function in (('preflight', remote, 'preflight'), ('workspace', remote.ws, 'prepare')):
                markers[stage] = stop_in_cli(stage, module, function)
                modern[:] = markers[stage]
                self.assertEqual(recovery.continuation_history(req, origin, history, log)['state'], 'continuable')
            modern[:] = markers['preflight']
            submitted = remote.submit(self.toolbox, req, 'execute', recovery=origin)
            invocation.update(ref='refs/heads/' + submitted['ref'], commit=submitted['commit'], execution=source_main)
            add_technical(invocation)
            execution = remote.WorkerExecution(self.repo, req, invocation, recovery=origin)
            fresh = self.f.work / 'current-recovery'
            fresh.mkdir()
            with patch.object(originals, 'original_log', side_effect=log):
                result = self.execute(req, fresh, execution=execution, check_invocation=execution.check)
        revised = pw.bound_record(self.read_record(result['work'], self.job), self.job)
        self.assertEqual((revised['state'], revised['rasters'], revised['budgets']),
                         (record['state'], [], record['budgets']))
        self.assertEqual(revised['parameters']['approved'], approved)

    def req(self, op, work, data, **extra):
        return {'format': 'pw-remote-v1', 'repository': pw.REPO, 'job': self.job, 'operation': op,
                'expected': work, 'record_sha256': io.checksum(self.read_record(work, self.job)),
                'main': self.main, 'tools': self.main, 'input': data, **extra}

    def execute(self, req, area=None, **kwargs):
        return remote.run(area or self.area, req, 'env', 'synthetic-token', **kwargs)

    def internal_setup(self, limit=20):
        from uuid import uuid4
        from tools import production_offer as ops

        case = fixtures.OfferIntakeTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        self.case = case
        seed = self.f.root
        case.base_commit = case.initial['source']['main_commit'] = self.main
        case.initial['limits']['raster_candidates'] = limit
        case.initial['editorial'] = dict(kind='fiction', text='Ein blauer Vogel träumt vom Fliegen.',
                                         sources=[], exception='Kurzer synthetischer Testtext.')
        # Only seed the unchosen reveal. No receipt or intake for internal images.
        case.local(seed, case.initial)
        job = json.loads((seed / case.path).read_bytes())
        job['test_only'] = False
        with current.qualification.operation(fresh=True):
            job['qualification']['facts'] = current.Checked(
                job, lambda n, limit: io.read(seed, n, limit), offer_reader=True).facts
        published, get = case.transport(current.encoded(job), seed)
        (seed / case.path).write_bytes(published)
        fixtures.git(seed, 'add', current.INDEX, case.path)
        fixtures.git(seed, 'commit', '-qm', 'Unchosen reveal')
        work = fixtures.git(seed, 'rev-parse', 'HEAD')
        fixtures.git(seed, 'push', str(self.repo), work + ':refs/heads/content/pw/' + self.job)
        f = self.fixture
        f.release = dict(json.loads(get('/releases/42', 10000, origin=pw.work_refs.external_assets())),
                         body='Picross production job ' + self.job, immutable=False)
        for row in f.release['assets']:
            row['label'] = 'picross-original:work-prod-' + self.job
            f.assets[row['id']] = get('/' + row['name'], 10000, binary=True)
        self.internal_transport()

        def apply(work, **action):
            req = self.req('step3', work, dict(request_id=str(uuid4()), raster_flow=current.OFFER_FLOW,
                           action=action), format='pw-remote-v2')
            return self.execute(req)['work']

        work = apply(work, commission=dict(choice=case.choice(current.encoded(job))['choice'], values=case.values()))
        raw = self.read_record(work, self.job)
        palette = [dict(id='ink', rgb='#202020')]
        design = ops.inspect_saved(raw, io.checksum(raw), None, dict(design=dict(palette=palette)))
        drafts = [dict(id=key, label=key, cells=[[int(x <= y or x == 7) for x in range(8)] for y in range(h)],
                       protected=[dict(feature='beak', x=0, y=0, value=1)]) for key, h in [('d1', 6), ('d2', 7)]]
        work = apply(work, direct=dict(context=design['context'], palette=palette,
                     reveal_sha256=design['reveal']['sha256'], drafts=drafts))
        raw = self.read_record(work, self.job)
        before = pw.local_record(json.loads(raw))
        images = [case.image(k, 'black', before, k, notch=k == 'B') for k in 'AB']
        req = dict(job=self.job, expected=work, main=self.main, record_sha256=io.checksum(raw),
                   request_id=str(uuid4()), raster_flow=current.OFFER_FLOW, images=images,
                   templates={k: case.template(k) for k in 'AB'}, extra=[], image_corrections=0)
        return req, {k: case.pixels[k] for k in 'AB'}

    def internal_transport(self):
        f = self.fixture
        role = pw.work_refs.external_assets()
        info = dict(full_name=role.repository, id=role.repository_id, private=False, permissions={'push': True})
        self.enterContext(patch.dict(os.environ, GIT_ALLOW_PROTOCOL='file', GITHUB_ACTIONS='false'))
        f.repository['permissions']['push'] = True

        def api(origin, path, method='GET', value=None):
            self.assertEqual(origin, role)
            if path == '':
                return info
            if path == 'git/commits/' + role.anchor:
                return dict(sha=role.anchor)
            if path == 'actions/permissions':
                return dict(enabled=True)
            self.assertEqual(path, 'releases/42')
            return deepcopy(f.release)

        def get(path, limit, *, binary=False, origin=None, anonymous=False):
            self.assertEqual(origin, role)
            if path == '':
                return current.encoded(info)
            if path.startswith('/git/ref/'):
                return current.encoded(dict(ref='refs/tags/work-prod-pz-current',
                                            object=dict(type='commit', sha=role.anchor)))
            return f.get(path, limit, binary=binary)

        def upload(release, tag, name, data, *, origin):
            self.assertEqual(origin, role)
            f.publisher_upload(release, tag, name, data)

        remote_head = git.remote_head

        def head(root, ref, *, asset_origin=None):
            if asset_origin is None:
                return remote_head(root, ref)
            self.assertEqual(asset_origin, role)
            self.assertIn(ref, ('refs/heads/main', 'refs/tags/work-prod-pz-current'))
            return role.anchor

        self.enterContext(patch.object(git, 'remote_head', head))
        self.enterContext(patch.object(pw, 'asset_api', api))
        self.enterContext(patch.object(pw, 'asset_head', lambda root, ref, origin: role.anchor))
        self.enterContext(patch.object(pw, 'upload', upload))
        self.enterContext(patch.object(current.work_assets, 'get', get))

    def internal_restart(self, req, *, response=None, originals=None, retry=None, fault=None):
        """One cold interpreter. Only the local Git store and fake release survive."""
        import sys
        from tools.pw_test_guard import profile
        f = self.fixture
        root = self.area.parent
        for key, raw in f.assets.items():
            (root / str(key)).write_bytes(raw)
        for key, raw in (originals or {}).items():
            (root / key).write_bytes(raw)
        packet = dict(req=req, response=response, originals=list(originals or {}), retry=retry,
                      release=f.release, next_id=f.next_id, fault=fault)
        program = """
import sys
from pathlib import Path
from tools.pw_test_guard import install_guard
root = Path(sys.argv[1])
install_guard(root)
from tools.test_production_remote import RemoteTests
case = RemoteTests()
try:
    case.internal_child(root)
finally:
    case.doCleanups()
"""
        subprocess.run([sys.executable, '-B', '-c', program, str(root)], input=current.encoded(packet),
                       check=True, env=profile(root), cwd=Path(__file__).resolve().parents[1])
        self.assertFalse((root / 'forbidden').exists())
        result = json.loads((root / 'result').read_bytes())
        f.release, f.next_id = result['release'], result['next_id']
        f.assets = {a['id']: (root / str(a['id'])).read_bytes() for a in f.release['assets']}
        answer = result['answer']
        if 'sheet_sha256' in answer:
            answer['sheet'] = (root / 'sheet').read_bytes()
        return answer

    def internal_child(self, root):
        import sys
        from tools import production_internal_local as local
        from tools.puzzle_production import current_tools
        from tools.production_workspace import inbox_writer

        packet = json.load(sys.stdin.buffer)
        req, fault = packet['req'], packet['fault']
        self.area, self.repo = root / 'run', root / 'remote.git'
        self.job, self.main = req['job'], req['main']
        f = self.fixture = publication.WorkPublicationTests()
        f.root, f.remote = root, str(self.repo)
        f.release, f.next_id = packet['release'], packet['next_id']
        f.assets = {a['id']: (root / str(a['id'])).read_bytes() for a in f.release['assets']}
        f.repository = dict(full_name=pw.REPO, permissions={})
        f.api_calls = []
        for module, name, value in [(remote, 'TOOLS', root / 'trusted'), (git, 'REMOTE', f.remote),
                                    (git, 'CLEAN_MAIN', self.main), (pw, 'api', self.api),
                                    (pw, 'remote_record', self.read_record)]:
            self.enterContext(patch.object(module, name, value))
        self.internal_transport()
        self.enterContext(patch.object(inbox_writer, 'managed_images', side_effect=AssertionError))
        raster, publish, upload, read = current_tools.raster, pw.publish_ref, pw.upload, current.work_assets.get
        new = set()
        old = {r['sha256'] for r in current.references(json.loads(self.read_record(req['expected'], self.job)))}
        def certify(definition, path, **options):
            if fault in ('stop', 'again') and path.name == 'sweep_b-2':
                raise PermissionError(13, 'private')
            if not packet['originals']:
                self.assertTrue(fault in ('resume', 'again') and path.name.startswith('sweep_b-'), path.name)
            return raster(definition, path, **options)

        def push(*args, **kw):
            result = publish(*args, **kw)
            if fault == 'ref' and args[1] == 'content/pw/' + self.job:
                raise InterruptedError('ref')
            return result

        def send(*args, **kw):
            upload(*args, **kw)
            if fault == 'upload':
                raise InterruptedError('upload')

        def download(*args, **kw):
            raw = read(*args, **kw)
            if kw.get('binary') and io.checksum(raw) not in old:
                new.add(io.checksum(raw))
                if fault == 'download':
                    raise InterruptedError('download')
            return raw

        def stop(point):
            if point == 'record' and fault in ('templates', 'screened'):
                raise InterruptedError(fault)

        for module, name, fn in [(current_tools, 'raster', certify), (pw, 'publish_ref', push),
                                 (pw, 'upload', send), (current.work_assets, 'get', download),
                                 (current, 'checkpoint', stop)]:
            self.enterContext(patch.object(module, name, fn))
        if fault == 'replay':
            for module, name in [(local.core, '_continue'), (pw, 'push_job'), (current_tools, 'raster')]:
                self.enterContext(patch.object(module, name, side_effect=AssertionError(name)))
        images = {k: (root / k).read_bytes() for k in packet['originals']}
        try:
            answer = local.execute(self.area, req, originals=images or None, response=packet['response'],
                                   retry=packet['retry'])
        except InterruptedError as exc:
            self.assertEqual(str(exc), fault)
            answer = dict(interrupted=fault)
        else:
            if answer['status'] == 'published':
                record = json.loads(self.read_record(answer['work'], self.job))
                self.assertEqual(new, {r['sha256'] for r in current.references(record)} - old)
            if 'sheet' in answer:
                (root / 'sheet').write_bytes(answer.pop('sheet'))
        for key, raw in f.assets.items():
            (root / str(key)).write_bytes(raw)
        (root / 'result').write_bytes(current.encoded(dict(answer=answer, release=f.release, next_id=f.next_id)))

    def test_internal_restart(self):
        from tools import production_internal_local as local
        req, images = self.internal_setup()
        run = self.internal_restart
        self.assertEqual(run(req, originals=images, fault='templates'), dict(interrupted='templates'))
        stopped = run(req, originals=images, fault='stop')
        self.assertEqual(stopped['need'], 'technical-stop')
        self.assertIn('sweep_b-2', stopped['reason'])
        self.assertEqual(stopped, run(req, originals=images, fault='replay'))
        with self.assertRaisesRegex(ValueError, 'explicit retry'):
            local.execute(self.area, req, retry='0' * 64)
        again = run(req, retry=stopped['retry'], fault='again')
        self.assertEqual(again['need'], 'technical-stop')
        self.assertEqual(again['record_sha256'], stopped['record_sha256'])
        self.assertNotEqual(again['retry'], stopped['retry'])
        self.assertEqual(again, run(req, retry=stopped['retry'], fault='replay'))
        sheet = run(req, retry=again['retry'], fault='resume')
        self.assertEqual(sheet, run(req, retry=again['retry'], fault='replay'))
        with self.assertRaisesRegex(ValueError, 'No matching'):
            local.execute(self.area, req, retry=stopped['retry'])
        self.assertEqual(sheet['used']['raster_candidates'], 6)
        response = dict(at=sheet['record_sha256'], input=dict(screening=self.case.screening(sheet)))
        self.assertEqual(run(req, response=response, fault='screened'), dict(interrupted='screened'))
        report = run(req, response=response)
        ids = ['d1', 'd2', 'sweep_a-1', 'sweep_a-2', 'sweep_b-1', 'sweep_b-2']
        response = dict(at=report['record_sha256'], input=dict(shortlist=ids))
        for fault in ('upload', 'download', 'ref'):
            self.assertEqual(run(req, response=response, fault=fault), dict(interrupted=fault))
        result = run(req, response=response)
        self.assertEqual(result['valid'], ids)
        self.assertEqual(result, run(req, response=response))
        self.assertEqual(result, run(req, retry=again['retry'], fault='replay'))
        self.assertEqual(result['used']['raster_candidates'], 6)
        self.assertEqual(fixtures.git(self.repo, 'rev-parse', result['work'] + '^'), req['expected'])

    def test_internal_reservation(self):
        from uuid import uuid4
        from tools import production_internal_local as local

        req, images = self.internal_setup()
        _, db = local.ws.store_for(self.area, pw.REPO)
        other = dict(req, job='pz-other', expected=self.main)
        owner = local.digest(other)
        other_data = self.area / 'other'
        other_data.mkdir()
        reserve = local._reservation
        atomic = current._atomic

        def race(store, data, request, identity):
            # Both jobs passed preflight. Interrupt the other job after
            # acquiring the UUID, then let this one attempt its reservation.
            markers, attempt = reserve(store, data, request, identity)
            with local.ws.job_writer(db, other['job']):
                names, win = reserve(db, other_data, other, owner)

                def interrupt(root, name, raw):
                    atomic(root, name, raw)
                    if name == names[0]:
                        raise InterruptedError('UUID')

                with patch.object(current, '_atomic', interrupt), self.assertRaisesRegex(InterruptedError, 'UUID'):
                    win()
                self.assertEqual(io.read(db, names[0], 64), owner.encode())
                self.assertFalse((db / names[1]).exists())
            return markers, attempt

        with patch.object(local, '_reservation', race), self.assertRaisesRegex(ValueError, 'Conflicting private'):
            local.execute(self.area, req, originals=images)
        with local.ws.job_writer(db, other['job']):
            for _ in range(2):
                names, win = reserve(db, other_data, other, owner)
                win()
        with self.assertRaisesRegex(ValueError, 'Conflicting private'):
            local.execute(self.area, req, originals=images)
        fresh = dict(req, request_id=str(uuid4()))
        sheet = local.execute(self.area, fresh, originals=images)
        self.assertEqual(sheet['used']['raster_candidates'], 6)
        self.assertEqual(sheet, local.execute(self.area, fresh))
        for name in names:
            self.assertEqual(io.read(db, name, 64), owner.encode())

    def test_internal_shortfall(self):
        from tools import production_internal_local as local
        req, images = self.internal_setup(limit=7)
        sheet = local.execute(self.area, req, originals=images)
        sc = self.case.screening(sheet)
        sc['verdicts'][-1]['outcome'] = 'Verwerfen'
        response = dict(at=sheet['record_sha256'], input=dict(screening=sc))
        extra = local.execute(self.area, req, response=response)
        self.assertEqual(extra['pending'], ['sweep_b-3'])
        self.assertEqual(extra, local.execute(self.area, req, response=response))
        rejected = self.case.screening(extra)
        rejected['verdicts'][0]['outcome'] = 'Verwerfen'
        report = local.execute(self.area, req, response=dict(at=extra['record_sha256'], input=dict(screening=rejected)))
        ids = ['d1', 'd2', 'sweep_a-1', 'sweep_a-2', 'sweep_b-1']
        partial = local.execute(self.area, req, response=dict(at=report['record_sha256'], input=dict(shortlist=ids)))
        self.assertEqual((partial['status'], partial['need']), ('private', 'accept_subset'))
        consent = dict(shortlist=ids, subset_binding=partial['offer']['subset_binding'],
                       declaration=self.case.owner('Accept the displayed five'))
        with self.assertRaises(ValueError):
            local.execute(self.area, req, response=dict(at=partial['record_sha256'],
                          input=dict(accept_subset=dict(consent, shortlist=ids[::-1]))))
        result = local.execute(self.area, req, response=dict(at=partial['record_sha256'],
                               input=dict(accept_subset=consent)))
        self.assertEqual(result['valid'], ids)
        self.assertEqual(result['used']['raster_candidates'], 7)
        self.assertTrue(result['offer']['subset_accepted'])

    def test_internal_exhausted(self):
        from tools import production_internal_local as local
        req, images = self.internal_setup(limit=6)
        with patch.object(git, 'REMOTE', git.GITHUB_REMOTE), self.assertRaisesRegex(ValueError, 'isolated'):
            local.execute(self.area, req, originals=images)
        with self.assertRaises(ValueError):
            remote.request(req)
        wrong = deepcopy(req)
        wrong['images'][1]['asset']['rights'] = {}
        same = deepcopy(req)
        same['images'][1] = dict(same['images'][0], slot='B')
        for bad in (wrong, same, dict(req, record_sha256='0'*64), dict(req, raster_flow='pw-raster/v1')):
            with self.assertRaises(ValueError):
                local.execute(self.area, bad, originals=images)
        with self.assertRaisesRegex(ValueError, 'Changed A/B'):
            local.execute(self.area, req, originals=dict(images, A=images['B']))
        sheet = local.execute(self.area, req, originals=images)
        with self.assertRaisesRegex(ValueError, 'Conflicting private request'):
            local.execute(self.area, dict(req, extra=[dict(slot='A', count=1)]), originals=images)
        with patch.dict(self.fixture.release, id=43), self.assertRaises(ValueError):
            local.execute(self.area, req)
        with patch.dict(self.fixture.release['assets'][0], id=9999), self.assertRaises(ValueError):
            local.execute(self.area, req)
        sc = self.case.screening(sheet)
        for verdict in sc['verdicts']:
            verdict['outcome'] = 'Verwerfen'
        for data in (dict(shortlist=['d1']), dict(accept_subset={}), dict(screening=dict(sc, sheet_sha256='0'*64))):
            with self.assertRaises(ValueError):
                local.execute(self.area, req, response=dict(at=sheet['record_sha256'], input=data))
        with self.assertRaises(ValueError):
            local.execute(self.area, req, response=dict(at=req['record_sha256'], input=dict(screening=sc)))
        result = local.execute(self.area, req, response=dict(at=sheet['record_sha256'], input=dict(screening=sc)))
        self.assertEqual((result['status'], result['need'], result['valid']), ('private', 'exhausted', []))
        ref = 'refs/heads/content/pw/' + self.job
        self.assertEqual(fixtures.git(self.repo, 'rev-parse', ref), req['expected'])
        fixtures.git(self.repo, 'update-ref', ref, self.main, req['expected'])
        with self.assertRaises(ValueError):
            local.execute(self.area, req)

    def test_internal_local(self):
        from tools import production_internal_local as local
        req, images = self.internal_setup()
        sheet = local.execute(self.area, req, originals=images)
        self.assertEqual(sheet['need'], 'screening')
        sc = self.case.screening(sheet)
        report = local.execute(self.area, req, response=dict(at=sheet['record_sha256'], input=dict(screening=sc)))
        ids = ['d1', 'd2', 'sweep_a-1', 'sweep_a-2', 'sweep_b-1', 'sweep_b-2']
        response = dict(at=report['record_sha256'], input=dict(shortlist=ids))
        result = local.execute(self.area, req, response=response)
        self.assertEqual(result['valid'], ids)
        self.assertEqual(result, local.execute(self.area, req, response=response))

    def test_ambiguous_request_never_creates_another_store(self):
        resolve = remote.local_request_root
        key = 'a' * 64
        area = self.area / ('pw-' + key[:16])
        self.assertEqual(resolve(self.area, area, key, create=True), self.area)
        with self.assertRaisesRegex(ValueError, 'Original private'):
            resolve(self.area, area, key[:16] + 'b' * 48, create=True)
        (area / 'picross-production').mkdir()
        with self.assertRaisesRegex(ValueError, 'Conflicting private'):
            resolve(self.area, area, key, create=False)
        self.assertFalse(list(self.area.rglob('objects.git')))

    def test_local_request_intent_survives_restart(self):
        import base64
        import sys
        req = self.choice_request()
        other = deepcopy(req)
        other['input']['choice']['declaration']['statement'] += ' (second request)'
        before = pw.bound_record(self.read_record(req['expected'], self.job), self.job)
        downloads = []

        def get(path, limit, *, binary=False):
            raw = self.fixture.get(path, limit, binary=binary)
            if binary:
                downloads.append((path, len(raw)))
            return raw

        self.enterContext(patch.object(pw.work_assets, 'get', get))
        # Two different paths share one published asset. Simulate a stop
        # before mutation, then repeat with both files still in place.
        with patch('tools.production_remote_steps.step3', side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                self.execute(req)
        self.assertEqual(len(downloads), 1)
        first = downloads.pop()
        self.assertEqual(first[1], before['assets'][0]['file']['bytes'])
        with patch.object(pw, 'push_job', side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                self.execute(req)
            self.assertEqual(downloads, [])
            with patch.object(git, 'git', wraps=git.git) as calls, self.assertRaises(InterruptedError):
                self.execute(other)
            self.assertEqual(downloads, [first])
            self.assertFalse(any('fetch' in call.args for call in calls.call_args_list))
        db = self.area / 'picross-production/objects.git'
        self.assertEqual(list(self.area.rglob('objects.git')), [db])
        states = set()
        for order in (req, other):
            key = remote.digest(order)
            area = self.area / ('pw-' + key[:16])
            data = area / ('job-' + self.job)
            self.assertEqual(remote.ws.read_binding(data)['store'], str(db))
            state = remote.ws.gitdir(data)
            states.add(state)
            self.assertEqual(json.loads((state / 'pw-remote-intent.json').read_bytes())['id'], key)
            self.assertEqual(list((area / 'tmp').iterdir()), [])
        self.assertEqual(len(states), 2)
        # Reconstruct only the synthetic provider in a new interpreter. The
        # publisher must rediscover the saved intent without preparing again.
        payload = dict(request=req, release=self.fixture.release, repository=self.fixture.repository,
                       assets={k: base64.b64encode(v).decode() for k, v in self.fixture.assets.items()})
        subprocess.run([sys.executable, '-B', '-c', """
import base64, json, sys
from pathlib import Path
from unittest.mock import patch
from tools.test_production_remote import RemoteTests, publication, remote, git, pw
case = RemoteTests()
case.repo, case.area, remote.TOOLS = map(Path, sys.argv[1:])
inputs = json.load(sys.stdin)
req = inputs['request']
case.job, case.main = req['job'], req['main']
provider = case.fixture = publication.WorkPublicationTests()
provider.root = case.repo
provider.remote = git.REMOTE = str(case.repo)
provider.main = git.CLEAN_MAIN = case.main
provider.release, provider.repository = inputs['release'], inputs['repository']
provider.assets = {int(k): base64.b64decode(v) for k, v in inputs['assets'].items()}
provider.next_id = max(provider.assets)
provider.immutability, provider.api_calls = {'enabled': False}, []
pw.api, pw.remote_record, pw.upload = case.api, case.read_record, provider.publisher_upload
pw.select_token = lambda auth: 'synthetic-token'
def get(path, limit, *, binary=False):
    case.assertFalse(binary, 'Published inputs were already hydrated before restart')
    return provider.get(path, limit)
publication.work_assets.get = get
with patch.object(remote.ws, 'prepare', side_effect=AssertionError('unexpected recomputation')):
    case.assertEqual(case.execute(req)['status'], 'published')
""", str(self.repo), str(self.area), str(self.toolbox)], input=json.dumps(payload).encode(), check=True)
        head = git.remote_head(self.repo, 'refs/heads/content/pw/' + self.job)
        saved = pw.bound_record(self.read_record(head, self.job), self.job)
        self.assertEqual(saved['budgets'], before['budgets'])
        self.assertEqual(saved['selected']['motif'], req['input']['choice']['candidate'])
        self.assertEqual(saved['assets'], before['assets'])
        with self.assertRaisesRegex(ValueError, 'Work changed outside this request'):
            self.execute(other)

    def test_legacy_request_recovers_only_in_original_store(self):
        req = self.choice_request()
        key = remote.digest(req)
        area = self.area / ('pw-' + key[:16])
        area.mkdir()
        (area / 'request-id').write_bytes(key.encode())
        _, prior = remote.ws.store_for(area, pw.REPO)
        with patch.object(pw, 'push_job', side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.execute(req)
        _, shared = remote.ws.store_for(self.area, pw.REPO)
        with patch.object(remote.ws, 'prepare', side_effect=AssertionError('unexpected recomputation')):
            self.assertEqual(self.execute(req)['status'], 'published')
        self.assertFalse((shared / 'worktrees').exists())
        self.assertTrue((prior / 'worktrees').is_dir())
        self.assertFalse((area / 'shared-store.json').exists())

    def timeout_attempts(self, req, *, advance=False, recovery_binding=None, actions_api=None):
        """Run the real writer to timeout, transport only its checked artifact, then use a new root."""
        from tools.production_remote_checkpoint import Checkpoint, PAUSE_STEP, UPLOAD_STEP
        originals = deepcopy(self.fixture.assets)
        invocation = remote.submit(self.toolbox, req, 'execute', recovery=recovery_binding)
        tool_commit = recovery_binding['main'] if recovery_binding else self.main
        def worker(root, attempt):
            if not (advance or recovery_binding):
                return None
            inv = dict(ref='refs/heads/' + invocation['ref'], commit=invocation['commit'], repository_id=delivery.REPOSITORIES[pw.REPO],
                       trigger=73, trigger_attempt=1, worker=74, worker_attempt=attempt, execution=tool_commit)
            return remote.WorkerExecution(root, req, inv, recovery=recovery_binding)

        initial = worker(self.repo, 1)
        area = self.area
        if recovery_binding:
            area = self.f.work / 'first-technical-timeout'
            area.mkdir()
        first = Checkpoint(area, req, invocation['commit'], 74, 1, execution=initial)
        lock = 'refs/heads/' + pw.release_catalog.LOCK_BRANCH
        fixtures.git(self.repo, 'update-ref', lock, self.main, '0' * 40)
        clock = [0]
        with (patch.object(writer_wait, 'monotonic', lambda: clock[0]),
              patch.object(writer_wait, 'sleep', side_effect=lambda _: clock.__setitem__(0, 300))):
            paused = self.execute(req, area, checkpoint=first, execution=initial,
                                  check_invocation=initial.check if initial else lambda: None)
        self.assertEqual(paused['status'], 'timeout')
        self.assertEqual(self.fixture.assets, originals)
        self.assertEqual(git.remote_head(self.repo, 'refs/heads/content/pw/' + self.job), req['expected'])
        self.assertEqual(git.remote_head(self.repo, lock), self.main)
        fixtures.git(self.repo, 'update-ref', '-d', lock, self.main)
        folder = area / 'pw-timeout-output'
        names = {path.name for path in folder.iterdir()}
        self.assertTrue(all(name in ('binding.json', 'record.json', 'product.commit') or
                            re.fullmatch('[0-9a-f]{64}', name) for name in names))
        archive = self.f.work / 'retained.zip'
        with ZipFile(archive, 'w') as bundle:
            for path in folder.iterdir():
                bundle.write(path, path.name)
        binding = json.loads((folder/'binding.json').read_bytes())
        if initial:
            self.assertEqual(binding['context']['execution_binding'], initial.proof())
        now = datetime.now(timezone.utc)
        row = {'id': 81, 'name': paused['checkpoint'], 'workflow_run': {'id': 74, 'head_sha': tool_commit,
               'head_branch': 'main', 'repository_id': binding['context']['repository_id'],
               'head_repository_id': binding['context']['repository_id']}, 'expired': False,
               'created_at': now.isoformat(), 'expires_at': (now + timedelta(days=1)).isoformat(),
               'size_in_bytes': archive.stat().st_size, 'digest': 'sha256:' + io.checksum(archive.read_bytes())}
        def api(path, *args):
            if path == 'check-runs/76/annotations?per_page=100&page=1':
                return [{'message': 'PW-Execution: ' + json.dumps(dict(phase='publication', binding=initial.proof()))}]
            if path.partition('?')[0] == 'actions/runs/74/attempts/1/jobs':
                return {'total_count': 1, 'jobs': [{'name': 'worker', 'id': 76, 'run_id': 74, 'run_attempt': 1,
                        'status': 'completed', 'conclusion': 'failure',
                        'check_run_url': f'https://api.github.com/repos/{pw.REPO}/check-runs/76', 'head_sha': tool_commit,
                        'steps': [{'name': UPLOAD_STEP, 'conclusion': 'success',
                                   'started_at': (now - timedelta(seconds=1)).isoformat(),
                                   'completed_at': (now + timedelta(seconds=1)).isoformat()},
                                  {'name': PAUSE_STEP, 'conclusion': 'failure'}]}]}
            if path == 'actions/runs/74/artifacts?name=' + row['name']:
                return {'total_count': 1, 'artifacts': [row]}
            return (actions_api or self.api)(path, *args)
        def download(oid, dest, *, size):
            self.assertEqual((oid, size), (row['id'], archive.stat().st_size))
            dest.write_bytes(archive.read_bytes())
        fresh = self.f.work / 'fresh-timeout-worker'
        fresh.mkdir()
        draft = json.loads((folder/'record.json').read_bytes())
        if recovery_binding:
            return fresh, Checkpoint(fresh, req, invocation['commit'], 74, 2,
                                     execution=worker(self.repo, 2)), draft, api, download
        self.enterContext(patch.object(pw, 'api', side_effect=api))
        self.enterContext(patch.object(inspect, 'download_uploaded', download))
        if advance:
            planning = self.f.work / 'timeout-planning'
            subprocess.run(['git', 'clone', '-qb', 'main', str(self.repo), str(planning)], check=True)
            self.advance_planning(planning, 'chapters.json')
        return fresh, Checkpoint(fresh, req, invocation['commit'], 74, 2, execution=worker(self.repo, 2)), draft

    def test_controlled_timeout_resumes_exact_draft_on_fresh_worker(self):
        from tools import production_remote_steps as steps
        self.f.job['test_only'] = False  # Production-shaped wire against the synthetic bare remote.
        _, source, _, _, _ = self.color_session()
        expected = git.remote_head(self.repo, 'refs/heads/content/pw/' + self.job)
        req = self.req('step3', expected, {'profile_check': {
            'source': source('clasp'), 'profile': 'paired', 'rationale': 'Synthetic timeout recovery'}},
            format=delivery.WIRE_V2, delivery=[{'role': 'proof', 'candidate': 'clasp'}])
        with patch.object(steps, 'step3', wraps=steps.step3) as compute:
            fresh, checkpoint, draft = self.timeout_attempts(req, advance=True)
            api = pw.api.side_effect
            def changed_row(path, *args):
                response = api(path, *args)
                if path.startswith('actions/runs/74/artifacts?'):
                    return {**response, 'artifacts': [{**response['artifacts'][0], **change}]}
                return response
            for change, error in (({'expired': True}, 'expired'), ({'digest': 'sha256:' + '0' * 64}, 'digest'),
                                  ({'created_at': '2000-01-01T00:00:00Z'}, 'retention')):
                with (self.subTest(error=error), patch.object(pw, 'api', side_effect=changed_row),
                      self.assertRaisesRegex(ValueError, error)):
                    checkpoint.previous()
            done = self.execute(req, fresh, checkpoint=checkpoint, execution=checkpoint.execution,
                                check_invocation=checkpoint.execution.check)
            self.assertNotEqual(done['execution_binding']['basis'], self.main)
            self.assertEqual(compute.call_count, 1)
        self.assertTrue(done['deliver'])
        self.assertIsNone(done['seconds']['computation'])
        actual = pw.bound_record(self.read_record(done['work'], self.job), self.job)
        self.assertEqual(pw.local_record(actual), draft)
        self.assertEqual(fixtures.git(self.repo, 'rev-parse', done['work'] + '^'), expected)
        _, successor, _ = inspect.result_publication(self.repo, req)
        self.assertEqual(successor['work'], done['work'])

    def test_rerun_checks_prior_work_step_and_claim_before_computation(self):
        from tools import production_remote_steps as steps
        from tools.production_remote_checkpoint import Checkpoint, PAUSE_STEP, UPLOAD_STEP

        self.f.job['test_only'] = False
        _, source, _, _, _ = self.color_session()
        work_ref = 'refs/heads/content/pw/' + self.job
        expected = git.remote_head(self.repo, work_ref)
        req = self.req('step3', expected, {'profile_check': {
            'source': source('clasp'), 'profile': 'paired', 'rationale': 'Check retry admission'}},
            format=delivery.WIRE_V2, delivery=[{'role': 'proof', 'candidate': 'clasp'}])
        sent = remote.submit(self.toolbox, req, 'execute')
        inv = dict(ref='refs/heads/' + sent['ref'], commit=sent['commit'], trigger=2, trigger_attempt=1,
                   worker=3, worker_attempt=2, repository_id=delivery.REPOSITORIES[pw.REPO], execution=self.main)
        execution = remote.WorkerExecution(self.repo, req, inv)
        checkpoint = Checkpoint(self.area, req, sent['commit'], 3, 2, execution=execution)
        step = {'name': reader.PUBLISH_STEP, 'status': 'completed', 'conclusion': 'cancelled'}
        prior = {'id': 42, 'name': 'worker', 'run_id': 3, 'run_attempt': 1, 'head_sha': self.main,
                 'status': 'completed', 'conclusion': 'cancelled', 'steps': [step] + [
                     {'name': name, 'conclusion': 'skipped'} for name in (UPLOAD_STEP, PAUSE_STEP)]}

        def originals(path, *args):
            if path.partition('?')[0] == 'actions/runs/3/attempts/1/jobs':
                return {'total_count': 1, 'jobs': [prior]}
            return self.api(path, *args)

        assets = deepcopy(self.fixture.assets)
        claim = 'refs/heads/' + pw.job_branch(self.job)
        fixtures.git(self.repo, 'update-ref', claim, self.main, '0' * 40)
        with (patch.object(pw, 'api', side_effect=originals),
              patch.object(steps, 'step3', wraps=steps.step3) as compute,
              patch.object(pw, 'push_job', wraps=pw.push_job) as publish):
            with self.assertRaisesRegex(ValueError, 'claim is occupied'):
                self.execute(req, execution=execution, checkpoint=checkpoint)
            fixtures.git(self.repo, 'update-ref', '-d', claim, self.main)
            with self.assertRaisesRegex(ValueError, 'mutation outcome unresolved'):
                self.execute(req, execution=execution, checkpoint=checkpoint)
            compute.assert_not_called()
            publish.assert_not_called()
            self.assertEqual(git.remote_head(self.repo, work_ref), expected)
            self.assertEqual(self.fixture.assets, assets)
            step['conclusion'] = 'skipped'
            result = self.execute(req, execution=execution, checkpoint=checkpoint)
            self.assertEqual(result['status'], 'published')
            self.assertEqual((compute.call_count, publish.call_count), (1, 1))

    def test_v3_background_and_incomplete_asset_cleanup(self):
        f = self.f
        f.job['test_only'] = False  # Production-shaped publication in the synthetic local repository.
        f.input = fixtures.make(f.work / 'current-input')
        f.incoming = io.json_bytes((f.input / 'manifest.json').read_bytes(), current.LIMIT)
        f.job = fixtures.with_info(f.job)
        f.publish()
        f.raster_ready()
        before, viewed, options = background_offer(self)
        self.check_background_delivery(before, viewed)
        published = pw.bound_record(self.read_record(before, self.job), self.job)
        qualification = current.qualification
        raster = published['rasters'][0]
        legacy = deepcopy(published)
        legacy['qualification']['facts'][qualification.raster_key(legacy,raster)]['legacy_preview'] = True
        for record, storage in ((published,'repository'), (legacy,'definition')):
            assets = current.projection(record,current.encoded(record))['assets']
            self.assertEqual(next(a['location']['storage'] for a in assets if a['id'] == raster['id']), storage)
        self.assertEqual(qualification.inventory(published), {k: v['kind'] for k, v in published['qualification']['facts'].items()})
        with qualification.operation():
            missing = deepcopy(published)
            missing['qualification']['facts'].popitem()
            with self.assertRaisesRegex(ValueError, 'inventory'):
                qualification._published(missing)
            claimed = deepcopy(published)
            claimed['qualification'] = {'format': qualification.FORMAT, 'facts': {'0'*64: {'checks': True}}}
            with self.assertRaises(ValueError):
                qualification._published(claimed)
            qualification._published(published)
            stale = deepcopy(published)
            stale['rasters'][0]['proof']['sha256'] = '0'*64
            with self.assertRaisesRegex(ValueError, 'inventory'):
                qualification._published(stale)
        self.assertIsNone(qualification.lookup(next(iter(published['qualification']['facts']))))
        from tools.puzzle_production import current_rating, palette_quality, verifier
        for module, function in ((current, 'render_background'), (current.Checked, 'raster'), (current, 'image_facts'),
                                 (current, 'prepared_facts'), (current_rating, 'validate'), (verifier, 'verify'),
                                 (palette_quality, 'pair_status')):
            self.enterContext(patch.object(module, function, side_effect=AssertionError('Replayed ' + function)))
        req = self.req('step5', before, options, issue=1)
        cases = [({**options, 'finding_decisions': []}, 'Stale decision|blocked'),
                 ({**options, 'background': 'cloud'}, 'Unselected finding|Stale decision')]
        for data, error in cases:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                self.execute({**req, 'input': data})
        deleted = []
        def interrupt(path, method='GET', value=None):
            if method == 'DELETE' and path.startswith('releases/assets/'):
                deleted.append(int(path.split('/')[-1]))
                raise ConnectionError('interrupted asset removal')
            return self.api(path, method, value)
        with patch.object(pw, 'api', side_effect=interrupt), self.assertRaises(ConnectionError):
            self.execute(req)
        self.assertTrue(deleted)
        from tools.production_remote_status import publication as publication_status

        def read_only(endpoint):
            if endpoint.startswith('git/matching-refs/'):
                ref = 'refs/' + endpoint.removeprefix('git/matching-refs/')
                sha = git.remote_head(self.repo, ref)
                return [{'ref': ref, 'object': {'type': 'commit', 'sha': sha}}] if sha else []
            return self.api(endpoint)

        work = git.remote_head(self.repo, 'refs/heads/content/pw/' + self.job)
        with patch.object(pw, 'request', side_effect=AssertionError('Status must not write')):
            bound = publication_status(read_only, req, work)
            self.assertEqual((bound['state'], bound['publisher']), ('published', 'open'))
            self.assertIn(deleted[0], bound['predecessor_assets'])
            current_record = pw.bound_record(self.read_record(work, self.job), self.job)
            self.assertEqual(bound['record']['budgets'], current_record['budgets'])
            other = {**req, 'input': {**req['input'], 'background': 'cloud'}}
            self.assertEqual(publication_status(read_only, other, work)['state'], 'different_generation')
        fresh = f.work / 'new-actor'
        fresh.mkdir()
        with self.assertRaisesRegex(ValueError, 'asset cleanup open.*' + str(deleted[0])):
            self.execute(req, fresh)
        self.assertEqual(self.post_count, 0)
        self.fixture.upload('work-prod-' + self.job, 'original-' + 'f' * 64, b'foreign')
        foreign = self.fixture.next_id
        with self.assertRaisesRegex(ValueError, 'unbound IDs.*' + str(foreign)):
            self.execute(req)
        self.assertEqual(self.post_count, 0)
        self.assertEqual(self.fixture.assets[foreign], b'foreign')
        self.fixture.api('releases/assets/' + str(foreign), 'DELETE')  # Independent fixture owner.
        done = self.execute(req)
        self.assertEqual(done['status'], 'checks-passed')
        self.assertEqual(publication_status(read_only, req, done['work'])['publisher'], 'clear')
        self.assertEqual(self.execute(req, fresh)['head'], done['head'])
        self.assertEqual(self.post_count, 1)
        record = pw.bound_record(self.read_record(done['work'], self.job), self.job)
        self.assertEqual(record['selected']['background'], 'sky')
        self.assertEqual(record['assets'][-1]['prepared']['file']['sha256'], viewed)
        product_request = self.req('inspect-product', done['work'], {'items': [
            {'role': 'product-' + part, 'candidate': record['selected'][choice]}
            for part, choice in [('definition', 'raster'), ('background', 'background'), ('reveal', 'reveal')]
        ]}, product=done['head'], pr=2)
        for item in delivery.sources(product_request, record):
            ref = item['source']
            self.assertEqual(io.checksum(GitSource(self.repo).read(done['head'], ref['file'])), ref['sha256'])
        self.assertTrue(current.findings.effective(record['findings'][0]))
        fixtures.git(self.repo, 'update-ref', 'refs/heads/main', done['head'], self.main)
        fixtures.git(self.toolbox, 'pull', '--ff-only')
        self.pr.update(state='closed', merged=True, merged_at='2026-11-24T12:00:00Z', merge_commit_sha=done['head'])
        retire = self.req('retire', done['work'], {}, pr=2, product=done['head'])
        retire.update(main=done['head'], tools=done['head'])
        self.assertEqual(self.execute(retire, fresh)['status'], 'closed')
        self.assertEqual(self.execute(retire)['status'], 'no-op')

    def test_prepare_delivers_only_explicit_backgrounds(self):
        from io import BytesIO
        from PIL import Image

        f = self.f
        f.job['test_only'] = False
        f.input = fixtures.make(f.work / 'current-input')
        f.incoming = io.json_bytes((f.input / 'manifest.json').read_bytes(), current.LIMIT)
        f.publish()
        f.raster_ready()
        f.job = current.upgrade(f.job)
        f.job['selected']['raster'] = f.job['rasters'][0]['id']
        fixtures.decide(f.job, 'raster')
        f.job['state'] = 'background_review'
        candidates = ['cloud', 'sky', 'rain']
        for pos, key in enumerate(candidates, 1):
            pixels = Image.new('RGBA', (30, 10))
            pixels.putpixel((pos, 5), (20, 30, 40, 255))
            stream = BytesIO()
            pixels.save(stream, format='PNG')
            asset = f.asset(key, 'background')
            asset.update(file=f.file(key+'.png', stream.getvalue()), profile='picross-background-png2304x768-v1', prepared=None)
            f.job['assets'].append(asset)
        f.publish()
        work = pw.push_job(f.root, self.job, None)
        items = [{'role': role, 'candidate': candidate} for candidate in candidates for role in ('background', 'prepared')]
        req = self.req('step4', work, {'prepare': candidates}, format=delivery.WIRE_V2, delivery=items)
        with self.assertRaisesRegex(ValueError, 'duplicate delivery role'):
            remote.request({**req, 'delivery': items + [items[0]]})
        with self.assertRaisesRegex(ValueError, 'requested background'):
            remote.request({**req, 'delivery': [{'role': 'background', 'candidate': 'other'}]})
        offered = pw.bound_record(self.read_record(work, self.job), self.job)
        before_req = self.req('inspect', work, {'items': items}, format=delivery.WIRE_V2)
        before = f.work / 'multi-background-as-offered'
        before_ctx = delivery.context(before_req, 'a'*40, 41, 1, 40, 1)
        read_original = lambda r: self.fixture.assets[r['asset']['asset_id']]
        unprepared = inspect.stage(before_req, offered, before_ctx, before, read_original, lambda: None)
        self.assertEqual(unprepared['original_count'], 3)
        result = self.execute(req)
        self.assertTrue(result['deliver'])
        raw = self.read_record(result['work'], self.job)
        record = pw.bound_record(raw, self.job)
        read = self.req('inspect', result['work'], {'items': items}, format=delivery.WIRE_V2)
        ctx = delivery.context(read, 'b'*40, 42, 2, 40, 1)
        stage = f.work / 'multi-background'
        inspect.stage(read, record, ctx, stage, read_original, lambda: None)
        for candidate in candidates:
            for role, size in (('background', (30, 10)), ('prepared', (2304, 768))):
                path = f'{candidate}--{role}.png'
                self.assertEqual((stage / path).read_bytes(), (before / path).read_bytes())
                with Image.open(stage / path) as original:
                    self.assertEqual(original.size, size)
        record['selected']['background'] = candidates[0]
        with self.assertRaisesRegex(ValueError, 'Different image role or choice'):
            delivery.sources(read, record)

    def test_step3_resumes_04_worktree_with_v3_main(self):
        from tools.production_remote_basis import History
        from tools.production_workspace.deliveries import registered_ids
        from tools.puzzle_production import catalog_integration, current_content, current_rating
        from tools.puzzle_production import puzzle_record
        from tests.puzzle_production.current_fixtures import make

        f = self.f
        stock = 'pz-stock'
        catalog_integration.integrate(make(f.work / 'stock-input', identifier=stock), f.root, apply=True)
        registry_path = f.root / current_content.RUNTIME
        v3 = registry_path.read_bytes()
        historical = json.loads(v3)
        (row,) = historical['entries']
        row['difficulty']['method'] = 'picross-difficulty-0.4'
        legacy = current_content.encoded(historical)
        registry_path.write_bytes(legacy)
        old_main = fixtures.commit(f.root, 'synthetic historical runtime projection')
        fixtures.git(f.root, 'push', str(self.repo), old_main + ':refs/heads/main')

        f.job.update(source_commit=old_main, test_only=False)
        _, source, _, cells, mask = self.color_session()
        workref = 'refs/heads/content/pw/' + self.job
        work = git.remote_head(self.repo, workref)
        original = self.read_record(work, self.job)
        originals = deepcopy(self.fixture.assets)

        registry_path.write_bytes(v3)
        fixtures.git(f.root, 'commit', '-qm', 'synthetic Orientation v3 main', '--', current_content.RUNTIME)
        self.main = fixtures.git(f.root, 'rev-parse', 'HEAD')
        fixtures.git(f.root, 'push', str(self.repo), self.main + ':refs/heads/main')
        fixtures.git(self.toolbox, 'pull', '--ff-only')
        main_source = GitSource(self.repo)
        self.assertEqual(registered_ids(main_source, self.main), {stock})
        with self.assertRaisesRegex(ValueError, 'Invalid runtime difficulty'):
            registered_ids(main_source, work)

        history = History(self.api)
        self.assertEqual(history.historical_runtime(old_main)[1], historical)
        # A runtime read does not qualify a method transition as a foreign delivery.
        req = {'repository': pw.REPO, 'job': self.job, 'main': old_main}
        with self.assertRaisesRegex(ValueError, 'Main conflict'):
            history.compatible(req, self.main, self.main, set())

        actor = f.work / 'local-resume'
        actor.mkdir()
        paths = remote.ws.prepare(actor, self.job, self.main, self.main, work, originals=True)
        local = Path(paths['job'])
        self.assertEqual(remote.ws.git(local, 'rev-parse', 'HEAD'), work)
        self.assertEqual((local / current_content.RUNTIME).read_bytes(), legacy)
        self.assertFalse((local / puzzle_record.path(stock)).exists())
        self.assertEqual(self.read_record(work, self.job), original)
        self.assertEqual(self.fixture.assets, originals)

        fixed = dict(source=source('clasp'), cells=cells, mask_sha256=mask, output='corrected', profile='line',
                     label='Schließe mit Lasche', rationale='Obere Lasche schließen',
                     crop=[0, 0, 6, 4], max_changes=1, edits=[dict(x=4, y=0, before=0, after=1)])
        req = self.req('step3', work, {'fixed': fixed})
        submitted = remote.submit(self.toolbox, req, 'execute')
        inv = dict(ref='refs/heads/' + submitted['ref'], commit=submitted['commit'], trigger=2, trigger_attempt=1,
                   worker=3, worker_attempt=1, repository_id=delivery.REPOSITORIES[pw.REPO], execution=self.main)
        worker = remote.WorkerExecution(self.repo, req, inv)
        result = self.execute(req, execution=worker, check_invocation=worker.check)
        after = result['work']
        self.assertEqual((result['status'], git.remote_head(self.repo, workref)), ('published', after))
        self.assertEqual(fixtures.git(self.repo, 'rev-parse', after + '^'), work)
        self.assertEqual(self.read_record(work, self.job), original)
        self.assertEqual(main_source.read(after, current_content.RUNTIME), legacy)
        self.assertEqual(main_source.read(self.main, current_content.RUNTIME), v3)
        before, published, _ = delivery.publication(req, self.api('git/commits/' + work),
                                                   self.api('git/commits/' + after), original,
                                                   self.read_record(after, self.job))
        self.assertEqual(published['assets'], before['assets'])
        self.assertEqual(published['rasters'][:len(before['rasters'])], before['rasters'])
        candidate = next(r for r in published['rasters'] if r['id'] == 'corrected')

        def original_bytes(ref):
            raw = self.fixture.assets[ref['asset']['asset_id']]
            self.assertEqual((len(raw), io.checksum(raw)), (ref['bytes'], ref['sha256']))
            return raw

        rating = io.json_bytes(original_bytes(candidate['difficulty']), current.LIMIT)
        self.assertEqual(rating['method'], 'picross-difficulty-orientation-v3')
        current_rating.validate(rating, definition_bytes=original_bytes(candidate['definition']), production_mode='color')

    def test_step3_sweep_publishes_ranked_candidates_once(self):
        """Inspect the open offer, choose the second original and spend only its sweep budget."""
        from PIL import Image

        f = self.f
        request = self.choice_request(multiple=True)
        work = request['expected']
        work_ref = 'refs/heads/content/pw/' + self.job
        original = self.read_record(work, self.job)
        offer = pw.bound_record(original, self.job)
        self.assertEqual(offer['state'], 'motif_review')
        self.assertIsNone(offer['selected']['motif'])
        self.assertEqual(offer['parameters']['approved'], [])
        corridor, = offer['parameters']['proposed']
        motifs = {a['id']: a['file'] for a in offer['assets'] if a['role'] == 'motif'}
        self.assertEqual(list(motifs), ['motif-a', 'motif-b', 'motif-c'])
        self.assertEqual(len({ref['sha256'] for ref in motifs.values()}), 3)

        def read_original(ref):
            return self.fixture.assets[ref['asset']['asset_id']]

        items = [{'role': 'motif-raster', 'candidate': key} for key in motifs]
        preview = self.req('inspect', work, {'items': items}, format=delivery.WIRE_V2)
        specs, missing = delivery.resolve_sources(preview, offer)
        self.assertEqual(missing, [])
        self.assertEqual({s['candidate']: s['source'] for s in specs}, motifs)
        staged = f.work / 'open-motifs'
        inspect.stage(preview, offer, delivery.context(preview, 'b' * 40, 42, 1, 40, 1), staged, read_original,
                      lambda: None)
        for spec in specs:
            self.assertEqual(spec['corridor'], corridor)
            with Image.open(staged / spec['file']) as image:
                image.load()
                self.assertEqual(image.format, 'PNG')
        self.assertEqual(len({(staged / s['file']).read_bytes() for s in specs}), 3)
        self.assertEqual(current.encoded(offer), original)
        self.assertEqual(git.remote_head(self.repo, work_ref), work)

        wrong = motifs['motif-a']['sha256']
        with patch.dict(request['input']['choice'], motif_sha256=wrong), self.assertRaisesRegex(
                ValueError, 'Different current motif offer'):
            self.execute(request)
        self.assertEqual(git.remote_head(self.repo, work_ref), work)
        first = self.execute(request)['work']
        self.assertEqual(self.execute(request)['work'], first)
        before = pw.bound_record(self.read_record(first, self.job), self.job)
        self.assertEqual(before['state'], 'motif_approved')
        self.assertEqual(before['selected']['motif'], 'motif-b')
        self.assertEqual(before['selected']['reveal'], offer['selected']['reveal'])
        self.assertEqual(before['parameters']['approved'], [corridor])
        self.assertEqual(before['budgets'], offer['budgets'])
        motif = motifs['motif-b']
        self.assertEqual([a['file'] for a in before['assets'] if a['role'] == 'motif'], [motif])
        decision = next(d for d in before['decisions'] if d['scope'] == 'motif')
        self.assertEqual(decision['binding'], current.binding(before, 'motif'))
        palette = [{'id': 'ink', 'rgb': '#202020'}]
        template = {'source_id': 'motif', 'origin': 'fixture', 'rights': 'fixture', 'briefing': 'synthetic',
                    'working_mode': 'faithful', 'background': '#ffffff', 'alpha_below': 1, 'palette': palette}
        sweep = {'motif_sha256': motif['sha256'], 'template': template, 'profile': 'line', 'count': 2, 'prefix': 'sw1'}
        for invalid in ({'prefix': 'sw-1'}, {'count': 9}, {'profile': 'any'}, {'template': {}}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                remote.request(self.req('step3', first, {'sweep': {**sweep, **invalid}}))
        req = self.req('step3', first, {'sweep': sweep})
        with patch.dict(sweep, motif_sha256=wrong), self.assertRaisesRegex(ValueError, 'Selected motif bytes changed'):
            self.execute(req)
        result = self.execute(req)
        self.assertEqual(result['status'], 'published')
        record = pw.bound_record(self.read_record(result['work'], self.job), self.job)
        produced = [r['id'] for r in record['rasters'] if r['id'].startswith('sw1-')]
        self.assertEqual(produced, [c['id'] for c in result['rasters']])
        self.assertTrue(1 <= len(produced) <= 2)
        self.assertEqual(record['budgets']['used']['raster_candidates'],
                         max(before['budgets']['used']['raster_candidates'], len(before['rasters'])) + len(produced))
        for row in result['rasters']:
            self.assertLessEqual(row['width'], corridor['constraints']['width']['maximum'])
            self.assertLessEqual(row['height'], corridor['constraints']['height']['maximum'])
        self.assertEqual(self.execute(req)['work'], result['work'])
        self.assertEqual(git.remote_head(self.repo, work_ref), result['work'])
        items = [{'role': 'preview', 'candidate': 'sw1-1'}, {'role': 'definition', 'candidate': 'sw1-2'}]
        delivered = dict(req, format=delivery.WIRE_V2, delivery=items)
        self.assertEqual(delivery.result_selection(delivered), {'sw1-1', 'sw1-2'})
        with self.assertRaisesRegex(ValueError, 'planned sweep rasters'):
            delivery.result_selection({**delivered, 'delivery': [{'role': 'preview', 'candidate': 'sw1-3'}]})
        with self.assertRaisesRegex(ValueError, 'Expected exactly these keys'):
            remote.request(dict(req, delivery=items))  # v1 has no result delivery
        self.assertTrue(delivery.result_available(delivered, before, record))
        rows, missing = delivery.resolve_sources(delivered, {**record, 'rasters': [
            r for r in record['rasters'] if r['id'] != 'sw1-2']})
        self.assertEqual([r['candidate'] for r in rows], ['sw1-1'])
        self.assertEqual([m['candidate'] for m in missing], ['sw1-2'])
        # #1105: one contact sheet binds the selected motif and every row of the sweep prefix.
        sheet = dict(delivered, delivery=[{'role': 'sweep-sheet', 'candidate': 'sw1-1'}])
        self.assertEqual(delivery.result_selection(sheet), {'sw1-1'})
        (spec,), missing = delivery.resolve_sources(sheet, record)
        self.assertEqual(missing, [])
        self.assertEqual((spec['derive'], spec['file']), ('sweep-sheet', 'sw1-1--sweep-sheet.png'))
        self.assertEqual({k: spec['source'][k] for k in ('file', 'sha256')}, {k: motif[k] for k in ('file', 'sha256')})
        self.assertIn('asset', spec['source'])
        self.assertEqual([m['candidate'] for m in spec['members']], produced)
        self.assertTrue(all(m['definition'] == next(r['definition'] for r in record['rasters'] if r['id'] == m['candidate'])
                            for m in spec['members']))
        staged = f.work / 'sweep-sheet'
        read = self.req('inspect', result['work'], {'items': sheet['delivery']}, format=delivery.WIRE_V2)
        info = inspect.stage(read, record, delivery.context(read, 'b' * 40, 42, 1, 40, 1), staged, read_original,
                             lambda: None)
        self.assertEqual(info['original_count'], 1)
        with Image.open(staged / 'sw1-1--sweep-sheet.png') as image:
            self.assertEqual(image.format, 'PNG')
            self.assertGreater(image.width, 100)
        with self.assertRaisesRegex(ValueError, 'Different original'):
            inspect.sweep_sheet(read_original(spec['source']), spec['members'], lambda ref: read_original(ref) + b'x')
        # #1105, step 2: a read-only motif raster preview bound to the record's v2 corridor.
        motif_id = next(a['id'] for a in record['assets'] if a['role'] == 'motif')
        preview = self.req('inspect', result['work'], {'items': [{'role': 'motif-raster', 'candidate': motif_id}]},
                           format=delivery.WIRE_V2)
        (spec,), missing = delivery.resolve_sources(preview, record)
        self.assertEqual((spec['derive'], spec['file'], missing), ('motif-raster', motif_id + '--motif-raster.png', []))
        self.assertEqual(spec['corridor'], record['parameters']['approved'][0])
        staged = f.work / 'motif-raster'
        inspect.stage(preview, record, delivery.context(preview, 'b' * 40, 42, 1, 40, 1), staged, read_original,
                      lambda: None)
        with Image.open(staged / spec['file']) as image:
            self.assertEqual(image.format, 'PNG')
        with self.assertRaisesRegex(ValueError, 'v2 corridor'):
            delivery.resolve_sources(preview, {**record, 'parameters': {'proposed': [], 'approved': []}})
        v1 = structured_parameters()
        legacy = deepcopy(before)
        legacy['parameters'] = {'proposed': [v1], 'approved': [v1]}
        with self.assertRaisesRegex(ValueError, 'exactly one approved v2 corridor'):
            from tools import production_remote_steps as steps
            steps.sweep({'job': self.job, 'input': {'sweep': sweep}}, legacy, f.root, f.work)

    def test_flow_six_plus_two_screening_and_choice(self):
        """PW-RASTER-B: sweep and direct drafts share the first round; only a current Geeignet is offered."""
        from PIL import Image
        from tools import production_remote_steps as steps
        inputs = current.raster_inputs
        f = self.f
        first = self.execute(self.choice_request(multiple=True, flow=True))['work']
        approved = pw.bound_record(self.read_record(first, self.job), self.job)
        self.assertTrue(inputs.active(approved))
        motif = current.findings.subjects(approved)[approved['selected']['motif']]['file']
        reveal = current.findings.subjects(approved)[approved['selected']['reveal']]['file']
        palette = [{'id': 'ink', 'rgb': '#202020'}]
        template = {'source_id': 'motif', 'origin': 'fixture', 'rights': 'fixture', 'briefing': 'synthetic',
                    'working_mode': 'faithful', 'background': '#ffffff', 'alpha_below': 1, 'palette': palette}
        sweep = {'motif_sha256': motif['sha256'], 'template': template, 'profile': 'line', 'count': 6, 'prefix': 'sw1'}
        swept = self.execute(self.req('step3', first, {'sweep': sweep}))
        record = pw.bound_record(self.read_record(swept['work'], self.job), self.job)
        rows = [r for r in record['rasters'] if r['id'].startswith('sw1-')]
        self.assertTrue(1 <= len(rows) <= 6)
        self.assertEqual({r['origin']['kind'] for r in rows}, {'sweep'})
        self.assertEqual(record['budgets']['used']['raster_candidates'], len(rows))
        self.assertEqual(current.projection(record, self.read_record(swept['work'], self.job))['offers'], [])
        self.assertIn('screening-sheet', swept['next'])

        anchor = [{'feature': 'Obere Kante', 'x': 0, 'y': 0, 'value': 1}]
        wedge = [[1, 1, 1, 1, 1], [0, 1, 1, 1, 0], [0, 0, 1, 0, 0]]
        ring = [[1, 1, 1, 1], [1, 0, 0, 1], [1, 0, 0, 1], [1, 1, 1, 1]]
        direct = {'reveal_sha256': reveal['sha256'], 'option': 0, 'palette': palette, 'profile': 'line',
                  'drafts': [{'id': 'ki1', 'label': '5 × 3 · Keil', 'cells': wedge, 'protected': anchor},
                             {'id': 'ki1b', 'label': '5 × 3 · Keil', 'cells': wedge, 'protected': anchor}]}
        for invalid in ({'drafts': []}, {'option': 8}, {'profile': 'any'}, {'reveal_sha256': 'x'},
                        {'drafts': [direct['drafts'][0]] * 2}, {'drafts': [{**direct['drafts'][0], 'extra': 1}]}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                remote.request(self.req('step3', swept['work'], {'direct': {**direct, **invalid}}))
        req = self.req('step3', swept['work'], {'direct': direct})
        with patch.dict(direct, reveal_sha256=motif['sha256']), self.assertRaisesRegex(ValueError, 'reveal bytes changed'):
            self.execute(req)
        result = self.execute(req)
        self.assertEqual([(r['id'], r['started']) for r in result['direct']], [('ki1', True), ('ki1b', True)])
        self.assertIn('Duplicate', result['direct'][1]['error'])
        # Lost response: the identical request confirms the publication without a second charge.
        self.assertEqual(self.execute(req)['work'], result['work'])
        record = pw.bound_record(self.read_record(result['work'], self.job), self.job)
        self.assertEqual(record['budgets']['used']['raster_candidates'], len(rows) + 2)
        # Zero hit: a draft that fails its input checks is no started attempt and publishes nothing.
        moved = [{'feature': 'Obere Kante', 'x': 0, 'y': 2, 'value': 1}]
        nothing = self.execute(self.req('step3', result['work'], {'direct': {**direct, 'drafts': [
            {'id': 'ki9', 'label': '5 × 3 · Keil', 'cells': wedge, 'protected': moved}]}}))
        self.assertEqual((nothing['status'], nothing['direct'][0]['started']), ('no-op', False))
        self.assertEqual(git.remote_head(self.repo, 'refs/heads/content/pw/' + self.job), result['work'])
        second = self.req('step3', result['work'], {'direct': {**direct, 'drafts': [
            {'id': 'ki2', 'label': '4 × 4 · Ring', 'cells': ring, 'protected': anchor}]}})
        result = self.execute(second)
        record = pw.bound_record(self.read_record(result['work'], self.job), self.job)
        self.assertEqual(inputs.sources(record), {'sweep': len(rows), 'direct': 2, 'correction': 0})
        self.assertEqual(record['budgets']['used']['raster_candidates'], len(rows) + 3)
        with self.assertRaisesRegex(ValueError, 'Too many direct drafts|capacity'):
            self.execute(self.req('step3', result['work'], {'direct': {**direct, 'drafts': [
                {'id': 'ki3', 'label': '4 × 4 · Ring', 'cells': ring, 'protected': anchor}]}}))
        work = result['work']
        record = pw.bound_record(self.read_record(work, self.job), self.job)

        # One contact sheet: the original reveal beside every exact raster of both routes.
        read = self.req('inspect', work, {'items': [{'role': 'screening-sheet', 'candidate': 'ki1'}]},
                        format=delivery.WIRE_V2)
        (spec,), missing = delivery.resolve_sources(read, record)
        self.assertEqual((spec['derive'], missing), ('screening-sheet', []))
        self.assertEqual(spec['source']['sha256'], reveal['sha256'])
        self.assertEqual([m['candidate'] for m in spec['members']], [r['id'] for r in record['rasters']])
        staged = f.work / 'screening-sheet'
        inspect.stage(read, record, delivery.context(read, 'b' * 40, 42, 1, 40, 1), staged,
                      lambda ref: self.fixture.assets[ref['asset']['asset_id']], lambda: None)
        with Image.open(staged / spec['file']) as image:
            self.assertEqual(image.format, 'PNG')

        def verdict(row, outcome):
            return {'candidate': row['id'], 'definition_sha256': row['definition']['sha256'],
                    'preview_sha256': row['preview']['sha256'], 'outcome': outcome}
        ki1, = [r for r in record['rasters'] if r['id'] == 'ki1']
        others = [r for r in record['rasters'] if r['id'] != 'ki1']
        screening = {'verdicts': [verdict(ki1, 'Geeignet')] + [verdict(r, 'Korrekturbedarf') for r in others[:1]]
                     + [verdict(r, 'Verwerfen') for r in others[1:]],
                     'actor': 'Synthetic AI screening', 'timestamp_utc': '2026-12-21T10:00:00Z'}
        with self.assertRaisesRegex(ValueError, 'Unknown screening outcome'):
            remote.request(self.req('step3', work, {'screening': {**screening, 'verdicts': [verdict(ki1, 'gut')]}}))
        with self.assertRaisesRegex(ValueError, 'publishes no new original'):
            remote.request(dict(self.req('step3', work, {'screening': screening}), format=delivery.WIRE_V2,
                                delivery=[{'role': 'preview', 'candidate': 'ki1'}]))
        screened = self.execute(self.req('step3', work, {'screening': screening}))
        self.assertEqual(screened['screening']['ki1'], 'Geeignet')
        record = pw.bound_record(self.read_record(screened['work'], self.job), self.job)
        self.assertEqual(record['budgets'], pw.bound_record(self.read_record(work, self.job), self.job)['budgets'])
        offers = current.projection(record, self.read_record(screened['work'], self.job))['offers']
        self.assertEqual([o['id'] for o in offers], ['ki1'])
        work = screened['work']

        def definition(row):
            return io.json_bytes(self.fixture.assets[row['definition']['asset']['asset_id']], 2 * current.LIMIT)

        def select(row, at):
            source = {'candidate': row['id'], 'revision': 1, 'definition_sha256': row['definition']['sha256'],
                      'matrix_sha256': remote.digest(definition(row)['solution']), 'proof_sha256': row['proof'] and row['proof']['sha256'],
                      'motif_sha256': motif['sha256'], 'parameters_sha256': remote.digest(record['parameters']['approved'])}
            return self.req('step3', at, {'select': {'source': source, 'finding_decisions': [], 'declaration': {
                'actor': 'PW-Nutzer', 'statement': 'Wahl von ' + row['id'], 'timestamp_utc': '2026-12-21T11:00:00Z'}}})

        # A sweep raster uses the same palette operation, even with no direct anchors.
        from tools import production_remote_raster as operations
        sweep_row = next(r for r in record['rasters'] if r['origin']['kind'] == 'sweep')
        data = definition(sweep_row)
        basis = operations.source_binding(record, sweep_row, data)
        mask = [[False]*data['width'] for _ in range(data['height'])]
        mask[0][0] = True
        recolor = dict(source=basis, output='sweep-rgb', label='Sweep RGB', rationale='Synthetic palette correction',
                       profile='line', cells=mask, feature_cells=[dict(feature='Obere Kante', cells=[[0, 0]])],
                       mask_sha256=io.checksum(current.encoded(dict(before_sha256=basis['definition_sha256'],
                                                                    motif_sha256=basis['motif_sha256'], cells=mask))),
                       expected_palette=data['palette'], plan_sha256=None,
                       target=dict(colors=['#665522'], mapping=[1], cells=[], matrix=None))
        preview = self.execute(self.req('step3', work, {'palette': recolor}))
        self.assertEqual(preview['work'], work)
        recolored = self.execute(self.req('step3', work, {'palette': dict(recolor, plan_sha256=preview['palette']['plan_hash'])}))
        work = recolored['work']
        record = pw.bound_record(self.read_record(work, self.job), self.job)
        successor = current.findings.subjects(record)['sweep-rgb']
        self.assertEqual(successor['origin']['parent']['id'], sweep_row['id'])
        self.assertEqual(inputs.screening_state(record, successor), 'fehlt')
        self.assertIn(sweep_row, record['rasters'])

        held = others[0]
        for row, ready in ((held, False), (ki1, True)):
            review = {'candidate': row['id'], 'definition_sha256': row['definition']['sha256'],
                      'preview_sha256': row['preview']['sha256'], 'ready': ready, 'observations': [],
                      'review': fixtures.judgment(current.CRITERIA['raster'])}
            work = self.execute(self.req('step3', work, {'assessment': review}))['work']
        if held['proof']:
            with self.assertRaisesRegex(ValueError, 'suitable screening'):
                self.execute(select(held, work))
        chosen = self.execute(select(ki1, work))
        record = pw.bound_record(self.read_record(chosen['work'], self.job), self.job)
        self.assertEqual((record['selected']['raster'], record['state']), ('ki1', 'background_review'))
        self.assertTrue(inputs.active(record))
        with self.assertRaisesRegex(ValueError, 'Expected open activated raster offers'):
            steps.screening(self.req('step3', chosen['work'], {'screening': screening}), record, f.root, f.work)

        # B-02: the activation and palette paths must compose on the actual remote writer.
        from tools import production_remote_raster as operations

        def palette_change(at, candidate, output, rgb):
            j = pw.bound_record(self.read_record(at, self.job), self.job)
            row = current.findings.subjects(j)[candidate]
            data = definition(row)
            basis = operations.source_binding(j, row, data)
            mask = [[False]*data['width'] for _ in range(data['height'])]
            mask[0][0] = True
            return dict(source=basis, output=output, label=output, rationale='Synthetic RGB correction',
                        profile='line', cells=mask, feature_cells=[dict(feature='Obere Kante', cells=[[0, 0]])],
                        mask_sha256=io.checksum(current.encoded(dict(before_sha256=basis['definition_sha256'],
                                                                     motif_sha256=basis['motif_sha256'], cells=mask))),
                        expected_palette=data['palette'], plan_sha256=None,
                        target=dict(colors=[rgb], mapping=[1], cells=[], matrix=None))

        at = chosen['work']
        change = palette_change(at, 'ki1', 'rgb', '#884422')
        preview = self.execute(self.req('step3', at, {'palette': change}))
        self.assertEqual(preview['work'], at)
        update = dict(change, plan_sha256=preview['palette']['plan_hash'])
        req = self.req('step3', at, {'palette': update})
        result = self.execute(req)
        self.assertTrue(result['certified'])
        self.assertEqual(self.execute(req)['work'], result['work'])
        after = pw.bound_record(self.read_record(result['work'], self.job), self.job)
        self.assertIsNone(after['selected']['raster'])
        self.assertEqual(after['rasters'][0], record['rasters'][0])
        rgb = after['rasters'][-1]
        self.assertEqual(rgb['origin']['kind'], 'correction')
        self.assertEqual(rgb['origin']['parent']['id'], 'ki1')
        self.assertEqual(inputs.screening_state(after, rgb), 'fehlt')
        self.assertEqual(after['budgets']['used']['raster_candidates'], record['budgets']['used']['raster_candidates'] + 1)
        self.assertEqual(after['budgets']['used']['repair_rounds'], record['budgets']['used']['repair_rounds'])
        at = result['work']
        declaration = dict(actor='Synthetic reviewer', timestamp_utc='2026-12-21T11:00:00Z', statement='Renewed choice')
        selected_source = operations.source_binding(after, rgb, definition(rgb))
        select_rgb = dict(source=selected_source, declaration=declaration, finding_decisions=[])
        with self.assertRaisesRegex(ValueError, 'suitable screening'):
            self.execute(self.req('step3', at, {'select': select_rgb}))
        for judgment in ('Verwerfen', 'Geeignet'):
            at = self.execute(self.req('step3', at, {'screening': {**screening, 'verdicts': [verdict(rgb, judgment)]}}))['work']
            if judgment == 'Verwerfen':
                with self.assertRaisesRegex(ValueError, 'suitable screening'):
                    self.execute(self.req('step3', at, {'select': select_rgb}))
        review = dict(candidate='rgb', definition_sha256=rgb['definition']['sha256'], preview_sha256=rgb['preview']['sha256'],
                      ready=True, observations=[], review=fixtures.judgment(current.CRITERIA['raster']))
        at = self.execute(self.req('step3', at, {'assessment': review}))['work']
        at = self.execute(self.req('step3', at, {'select': select_rgb}))['work']
        after = pw.bound_record(self.read_record(at, self.job), self.job)
        self.assertEqual(after['selected']['raster'], 'rgb')
        self.assertEqual([r['id'] for r in after['rasters']], ['ki1', 'rgb'])

    def test_bound_raster_product_ci_recovery_and_retirement(self):
        self.exercise_step5('pw-remote-v1')

    def test_issue_free_actor_pr_recovery_and_retirement(self):
        self.exercise_step5(delivery.WIRE_V2)

    def exercise_step5(self, wire):
        f = self.f
        v2 = wire == delivery.WIRE_V2
        f.job = fixtures.with_info(f.job)
        f.publish()
        f.raster_ready()
        first = pw.push_job(f.root, self.job, None)
        motif = next(a['file'] for a in f.job['assets'] if a['role'] == 'motif')
        design = {'format': 'picross-image-design-v1', 'source_id': 'motif', 'origin': 'fixture', 'rights': 'fixture',
                  'briefing': 'synthetic', 'working_mode': 'faithful', 'width': 3, 'height': 3, 'crop': [0, 0, 12, 12],
                  'fit': 'exact', 'background': '#ffffff', 'alpha_below': 1, 'mode': 'mono',
                  'palette': [{'id': 'ink', 'rgb': '#202020'}],
                  'variants': [{'id': 'remote', 'method': 'area', 'threshold': 128}]}
        raster = self.req('step3', first, {'motif_sha256': motif['sha256'], 'design': design,
                                          'profile': 'line', 'label': '3 × 3 · Monochrom · Fläche'})
        for invalid in ({'command': 'ignored'}, {'operation': 'merge'}, {'repository': 'foreign/repo'},
                        {'tools': 'a' * 40}, {'record_sha256': '0' * 64}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.execute({**raster, **invalid}, diagnose=True)
        # Feed the real CLI with the fixture's bound record and local transport.
        from io import BytesIO, StringIO, TextIOWrapper

        def cli(action):
            with (patch('sys.argv', ['production_remote', action, '--root', str(self.area)]),
                  patch('sys.stdin', TextIOWrapper(BytesIO(current.encoded(raster)))),
                  patch('sys.stdout', new_callable=StringIO) as output):
                remote.main()
                return json.loads(output.getvalue().splitlines()[-1])

        self.assertEqual(cli('preflight')['work_head'], first)
        step3 = cli('execute')
        self.assertTrue(step3['certified'])
        second = step3['work']
        self.assertEqual(second, self.execute(raster)['work'])
        current_ref = 'refs/heads/content/pw/' + self.job
        self.assertEqual(git.remote_head(self.repo, current_ref), second)

        review = {'candidate': 'remote', 'definition_sha256': step3['files']['definition']['sha256'],
                  'preview_sha256': step3['files']['preview']['sha256'], 'ready': True,
                  'observations': [], 'review': fixtures.judgment(current.CRITERIA['raster'])}
        bad = self.req('step3', second, {'assessment': {**review, 'preview_sha256': '0' * 64}})
        with self.assertRaisesRegex(ValueError, 'Different published raster'):
            self.execute(bad)
        assessed = self.execute(self.req('step3', second, {'assessment': review}))['work']
        self.assertEqual(pw.bound_record(self.read_record(assessed, self.job), self.job)['budgets'],
                         pw.bound_record(self.read_record(second, self.job), self.job)['budgets'])
        second = assessed
        # The actor now selects this assessed offer. Supply final decisions separately.
        actor = f.work / 'actor'
        actor.mkdir()
        paths = remote.ws.prepare(actor, self.job, self.main, self.main, second, originals=True)
        f.root = Path(paths['job'])
        f.job = io.json_bytes((f.root / current.path(self.job)).read_bytes(), current.LIMIT)
        candidate = next(r for r in f.job['rasters'] if r['id'] == 'remote')
        candidate['review'] = fixtures.judgment(current.CRITERIA['raster'])
        f.job['selected']['raster'] = 'remote'
        fixtures.decide(f.job, 'raster')
        f.job['state'] = 'background_review'
        f.publish()
        approved = pw.push_job(f.root, self.job, second)
        f.job['selected']['background'] = 'none'
        for scope in ('background', 'final', 'integration'):
            fixtures.decide(f.job, scope)
        decisions = [d for d in f.job['decisions'] if d['scope'] in ('background', 'final', 'integration')]
        req = dict(self.req('step5', approved, {'background': 'none', 'decisions': decisions},
                            issue=None if v2 else 1), format=wire)
        with self.assertRaisesRegex(ValueError, 'Actual final'):
            self.execute({**req, 'input': {'background': 'none', 'decisions': []}})
        original_push = git.publish_completion

        def lost(*args):
            original_push(*args)
            raise ConnectionError('lost atomic response')

        if v2:
            timeout_root, checkpoint, prepared = self.timeout_attempts(req)
            self.assertEqual(prepared['state'], 'registered')
            with (patch.object(git, 'publish_completion', lost), self.assertRaises(ConnectionError),
                  patch('tools.production_remote_steps.step5', side_effect=AssertionError('Repeated registration'))):
                self.execute(req, timeout_root, checkpoint=checkpoint)
        else:
            with patch.object(git, 'publish_completion', lost), self.assertRaises(ConnectionError):
                self.execute(req)
        fresh = f.work / 'fresh'
        fresh.mkdir()
        result = self.execute(req, fresh)
        self.assertEqual(result['status'], 'pr-ready' if v2 else 'checks-passed')
        self.assertEqual(self.post_count, int(not v2))
        with patch('tools.production_remote_steps.step5', side_effect=AssertionError('Replayed computation')), \
             patch.object(pw, 'push_job', side_effect=AssertionError('Replayed mutation')):
            self.assertEqual(result['head'], self.execute(req, fresh)['head'])
        if v2:
            self.assertFalse(any(call.args[0].startswith('issues/') for call in pw.api.call_args_list))
            self.assertIsNone(result['pr'])
            self.assertNotIn('issue', result['draft_pr'])
            from tools import ci_production_plan
            path = ci_production_plan.product_path(req['repository'], self.job)
            plan_raw = git.git(self.repo, 'show', result['head'] + ':' + path)
            product_plan = io.json_bytes(plan_raw, current.LIMIT)
            self.assertEqual(plan_raw, current.encoded(ci_production_plan.package(self.job)))
            self.assertEqual(product_plan, ci_production_plan.package(self.job))
            with self.assertRaises(ConnectionError):
                pw.api('pulls', 'POST', result['draft_pr'])
            self.assertEqual(self.execute(req, fresh)['status'], 'pr-bound')
        self.assertEqual(self.post_count, 1)
        completed, product = result['work'], result['head']
        self.assertEqual(git.remote_head(self.repo, current_ref), completed)
        status = self.req('status', completed, {}, pr=2, product=product)
        for state, reported in [('missing', 'missing-ci'), ('action_required', 'approval-or-start-pending'),
                                ('missing-job', 'checks-incomplete')]:
            self.state = state
            self.assertEqual(self.execute(status)['status'], reported)
        for self.state in ('wrong-head', 'wrong-merge'):
            with self.assertRaisesRegex(ValueError, 'Foreign CI|test merge'):
                self.execute(status)
        with self.assertRaisesRegex(ValueError, 'merged product PR'):
            self.execute({**status, 'operation': 'retire'})
        with patch.dict(self.pr, body='foreign'), self.assertRaisesRegex(ValueError, 'Foreign product PR'):
            self.execute(status)
        fixtures.git(self.repo, 'update-ref', 'refs/heads/main', product, self.main)
        fixtures.git(self.toolbox, 'pull', '--ff-only')
        self.pr.update(state='closed', merged=True, merged_at='2026-11-24T10:00:00Z', merge_commit_sha=product)
        retire = {**status, 'main': product, 'tools': product, 'operation': 'retire'}
        lock = 'refs/heads/' + pw.release_catalog.LOCK_BRANCH
        fixtures.git(self.repo, 'update-ref', lock, self.main, '0' * 40)
        with patch.object(writer_wait, 'LIMIT', 0), self.assertRaises(writer_wait.BusyTimeout):
            self.execute(retire, fresh)
        self.assertEqual(git.remote_head(self.repo, lock), self.main)
        fixtures.git(self.repo, 'update-ref', '-d', lock, self.main)
        self.assertEqual(self.execute(retire, fresh)['status'], 'closed')
        self.assertEqual(self.execute(retire)['status'], 'no-op')
        self.assertIsNone(self.fixture.release)
        self.assertIsNone(git.remote_head(self.repo, current_ref))
        self.assertIsNone(git.remote_head(self.repo, 'refs/tags/work-prod-' + self.job))


    def color_session(self, *, paired_gap=False, unbound=False):
        from tools import production_remote_raster as operations
        f = self.f
        files, _, cells, mask = color_repair_fixture(f.job, f.sources, paired_gap=paired_gap)
        if unbound:
            approved = deepcopy(f.job['parameters']['approved'][0])
            approved['constraints']['width']['minimum'] = 5
            f.job['parameters'] = {'proposed': [approved], 'approved': [approved]}
            motif = next(d for d in f.job['decisions'] if d['scope'] == 'motif')
            del motif['crop_protection']
            motif['binding'] = current.binding(f.job, 'motif')
        current.build({'format': current.REQUEST, 'record': f.job, 'expected': None, 'files': files}, f.sources, f.root)
        head = pw.push_job(f.root, self.job, None)

        def record():
            return pw.bound_record(self.read_record(head, self.job), self.job)

        def source(candidate):
            j = record()
            r = current.findings.subjects(j)[candidate]
            raw = self.fixture.assets[r['definition']['asset']['asset_id']]
            return operations.source_binding(j, r, io.json_bytes(raw, current.LIMIT))

        def apply(op, options):
            nonlocal head
            request = self.req('step3', head, {op: options})
            response = self.execute(request)
            head = response['work']
            return response, request

        return record, source, apply, cells, mask

    def test_remote_palette(self):
        self.palette_sequence(remote_run=True)

    def test_local_palette(self):
        self.palette_sequence(remote_run=False)

    def palette_sequence(self, *, remote_run):
        from tempfile import TemporaryDirectory
        from tools import production_remote_raster as operations, production_remote_steps as steps
        f = self.f
        f.job['budgets']['limits']['raster_candidates'] = 5
        record, source, apply, cells, mask = self.color_session()
        if not remote_run:
            fixtures.git(f.root, 'update-ref', 'refs/remotes/origin/main', self.main)

            def record():
                return json.loads((f.root / current.path(self.job)).read_bytes())

            def source(key):
                j = record()
                row = current.findings.subjects(j)[key]
                return operations.source_binding(j, row, json.loads(operations.bound_bytes(f.root, row['definition'])))

            def apply(op, options):
                with TemporaryDirectory(dir=f.work) as tmp:
                    return steps.step3({'input': {op: options}}, record(), f.root, Path(tmp)), None

        def commit(change):
            before = record()
            preview, _ = apply('palette', change)
            self.assertEqual(record(), before)
            update = dict(change, plan_sha256=preview['palette']['plan_hash'])
            result, request = apply('palette', update)
            if remote_run:
                self.assertEqual(self.execute(request)['work'], result['work'])
            elif result['status'] != 'no-op':
                with self.assertRaises(ValueError):
                    apply('palette', update)
            return result

        original = record()['rasters'][0]
        colors = ['#a43821', '#214a80']
        expected = [dict(id=i, color=c[1:], symbol=chr(64+i)) for i, c in enumerate(colors, 1)]
        plan = dict(source=source('clasp'), cells=cells, mask_sha256=mask, output='rgb', profile='paired',
                    label='Schließe', rationale='Andere Farbwirkung', expected_palette=expected, plan_sha256=None,
                    target=dict(colors=['#882211', colors[1]], mapping=[1, 2], cells=[], matrix=None))
        added = dict(plan, output='three',
                     target=dict(plan['target'], colors=colors+['#008800'], cells=[dict(row=1, column=5, id=3)]))
        from tools.puzzle_production import puzzle_record
        blob = GitSource.blob

        def registered(git_source, commit, name, missing=False):
            if name == puzzle_record.path(self.job):
                return 'c'*40
            return blob(git_source, commit, name, missing)

        with patch.object(GitSource, 'blob', registered), self.assertRaisesRegex(ValueError, 'Registered puzzle'):
            apply('palette', plan)
        with self.assertRaisesRegex(ValueError, 'constraint'):
            apply('palette', added)
        for bad in (dict(mask_sha256='0'*64), dict(expected_palette=[]), dict(plan_sha256='0'*64),
                    dict(source=dict(plan['source'], revision=2)),
                    dict(target=dict(plan['target'], cells=[dict(row=1, column=2, id=0)]))):
            with self.assertRaises(ValueError):
                apply('palette', dict(plan, **bad))
        self.assertEqual(commit(dict(plan, target=dict(plan['target'], colors=colors)))['status'], 'no-op')
        diagnostic = dict(plan, profile='line', output='draft',
                          target=dict(plan['target'], colors=['#214a81', colors[1]]))
        self.assertFalse(commit(diagnostic)['certified'])
        blocked = current.findings.subjects(record())['draft']
        self.assertIsNone(blocked['difficulty'])
        self.assertFalse(blocked['exceptions'])
        facts = record()['qualification']['facts'][current.qualification.raster_key(record(), blocked)]
        self.assertTrue(any('Logiknachweis' in item for item in facts['missing']))
        self.assertTrue(any('palette' in item for item in facts['missing']))
        self.assertTrue(commit(plan)['certified'])
        self.assertEqual(record()['rasters'][0], original)
        declaration = {k: record()['decisions'][-1][k] for k in operations.DECLARATION}

        def choose(key):
            row = current.findings.subjects(record())[key]
            apply('assessment', dict(candidate=key, definition_sha256=row['definition']['sha256'],
                                    preview_sha256=row['preview']['sha256'], review=fixtures.judgment(current.CRITERIA['raster']),
                                    observations=[], ready=True))
            apply('select', dict(source=source(key), declaration=declaration, finding_decisions=[]))

        approved = deepcopy(record()['parameters']['approved'])
        approved[0]['constraints']['foreground_colors'] = dict(kind='approximate', minimum=2, maximum=3, target=2)
        apply('parameters', dict(previous=plan['source']['parameters_sha256'], approved=approved,
                                 motif_sha256=plan['source']['motif_sha256'], declaration=declaration))
        added['source'] = source('clasp')
        self.assertTrue(commit(added)['certified'])
        self.assertEqual(len(record()['rasters']), 4)
        choose('three')
        selected = source('three')
        protected = dict(before_sha256=selected['definition_sha256'], motif_sha256=selected['motif_sha256'], cells=cells)
        removed = dict(plan, source=selected, output='two', mask_sha256=io.checksum(current.encoded(protected)),
                       feature_cells=[dict(feature='Clasp contours and openings', cells=[[1, 0]])],
                       expected_palette=expected+[dict(id=3, color='008800', symbol='C')],
                       target=dict(colors=colors, mapping=[1, 2, 1], cells=[], matrix=None))
        self.assertTrue(commit(removed)['certified'])
        self.assertIsNone(record()['selected']['raster'])
        self.assertEqual([r['id'] for r in record()['rasters']], ['three', 'two'])
        self.assertEqual(record()['budgets']['used']['raster_candidates'], 5)
        self.assertEqual(record()['budgets']['used']['repair_rounds'], 0)
        with self.assertRaises(ValueError):
            apply('select', dict(source=source('two'), declaration=declaration, finding_decisions=[]))
        choose('two')
        self.assertEqual(record()['selected']['raster'], 'two')
        chosen = source('two')
        exhausted = dict(plan, source=chosen, output='four', feature_cells=removed['feature_cells'],
                         mask_sha256=io.checksum(current.encoded(dict(protected, before_sha256=chosen['definition_sha256']))))
        with self.assertRaisesRegex(ValueError, 'budget exhausted'):
            commit(exhausted)
        self.assertEqual(record()['selected']['raster'], 'two')
        revised = dict(source=chosen, previous=chosen['parameters_sha256'], approved=[structured_parameters()],
                       motif_sha256=chosen['motif_sha256'], declaration=declaration)
        apply('parameters', revised)
        self.assertIsNone(record()['selected']['raster'])
        self.assertEqual(source('two')['definition_sha256'], chosen['definition_sha256'])
        self.assertEqual(record()['budgets']['used']['raster_candidates'], 5)

    def count_originals(self, downloads, *, corrupt=False):
        previous = set(self.fixture.assets)
        def get(path, limit, *, binary=False):
            raw = self.fixture.get(path, limit, binary=binary)
            if binary:
                name = path.split('/')[-1]
                identity = next(a['id'] for a in self.fixture.release['assets'] if name in (a['name'], str(a['id'])))
                downloads.append(identity)
                if corrupt and identity not in previous:
                    return bytes(len(raw))
            return raw

        return get

    def test_combined_fixed_publication_recovery_and_result_originals(self):
        from zipfile import ZipFile
        from tools import production_remote_raster as operations

        f = self.f
        f.job['test_only'] = False
        record, source, _, cells, mask = self.color_session(unbound=True)
        head = git.remote_head(self.repo, 'refs/heads/content/pw/' + self.job)
        binding = source('clasp')
        decision = next(d for d in record()['decisions'] if d['scope'] == 'motif')
        explanation = {k: decision[k] for k in operations.DECLARATION}
        explanation['statement'] = 'Nur die obere Lasche ist ungeschützt. Der linke Leerstreifen darf entfallen.'
        fixed = dict(source=binding, cells=cells, mask_sha256=mask, output='corrected', profile='line',
                     label='Schließe mit oberer Lasche', rationale='Die obere Lasche schließen',
                     crop=[1, 0, 6, 4], max_changes=1, edits=[dict(x=4, y=0, before=0, after=1)],
                     feature_cells=[{'feature': 'Clasp contours and openings',
                                     'cells': [[x, y] for y, row in enumerate(cells) for x, v in enumerate(row) if v]}],
                     protection=explanation)
        roles = ('definition', 'preview', 'proof', 'difficulty', 'crop-before', 'crop-preview', 'crop-protection')
        req = self.req('step3', head, {'fixed': fixed}, format=delivery.WIRE_V2,
                       delivery=[{'role': role, 'candidate': 'corrected'} for role in roles] +
                       [{'role': 'definition', 'candidate': 'clasp'}])
        workref = 'refs/heads/content/pw/' + self.job
        for bad in ({'mask_sha256': '0'*64}, {'edits': [dict(x=4, y=0, before=1, after=0)]},
                    {'feature_cells': []}, {'protection': {**explanation, 'budget': 99}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.execute({**req, 'input': {'fixed': {**fixed, **bad}}})
            self.assertEqual(git.remote_head(self.repo, workref), head)
        noop = self.execute({**req, 'input': {'fixed': {**fixed, 'crop': [0, 0, 6, 4], 'edits': []}}})
        self.assertEqual((noop['status'], git.remote_head(self.repo, workref)), ('no-op', head))
        self.assertNotIn('crop_protection', decision)
        previous = set(self.fixture.assets)
        downloads = []

        get = self.count_originals(downloads)
        with patch.object(pw.work_assets, 'get', get):
            published = self.execute(req)
            self.assertCountEqual(downloads, self.fixture.assets)
            self.assertTrue(set(downloads) - previous)
        after = published['work']
        self.assertTrue(published['deliver'])
        self.assertEqual(published['seconds']['computation'] is not None, True)
        fresh = f.work / 'fresh-delivery-process'
        fresh.mkdir()
        with (patch.object(remote.ws, 'prepare', side_effect=AssertionError('unexpected recomputation')),
              patch.object(pw.work_assets, 'get', get)):
            downloads.clear()
            replay = self.execute(req, fresh)
            self.assertEqual(downloads, [])
        self.assertEqual((replay['work'], replay['deliver'], replay['seconds']['computation']), (after, True, None))
        self.assertEqual(list(fresh.iterdir()), [])
        self.assertEqual(git.remote_head(self.repo, workref), after)
        old_bytes, new_bytes = (self.read_record(oid, self.job) for oid in (head, after))
        self.fixture.repository['id'] = delivery.REPOSITORIES[pw.REPO]
        # A different producer may acquire the catalog immediately after our push.
        lock = 'refs/heads/' + pw.release_catalog.LOCK_BRANCH
        fixtures.git(self.repo, 'update-ref', lock, self.main, '0' * 40)
        with patch.object(pw, 'catalog', side_effect=AssertionError('unrelated catalog scan')):
            self.assertEqual(self.execute(req, fresh)['work'], after)
            raw, successor, result = inspect.result_publication(self.repo, req)
        fixtures.git(self.repo, 'update-ref', '-d', lock, self.main)
        with pw.production_writer(self.f.root, self.main, {'operation': 'publish', 'job': self.job,
                                  'expected': head, 'draft': io.checksum(new_bytes)}, pw.bound_record(new_bytes, self.job)['work_release']):
            with self.assertRaisesRegex(ValueError, 'Own publication still holds'):
                inspect.result_publication(self.repo, req)
        fixtures.git(self.repo, 'update-ref', lock, self.main, '0' * 40)
        old, new, _ = delivery.publication(req, result['input_commit'], result['commit'], old_bytes, new_bytes)
        self.assertEqual(raw, old_bytes)
        self.assertEqual(old['parameters'], new['parameters'])
        self.assertEqual(new['budgets']['used']['raster_candidates'], old['budgets']['used']['raster_candidates'] + 1)
        self.assertEqual(new['budgets']['used']['repair_rounds'], old['budgets']['used']['repair_rounds'])
        self.assertEqual(next(d for d in new['decisions'] if d['scope'] == 'motif')['crop_protection'],
                         {binding['definition_sha256']: mask})
        self.assertEqual(git.remote_head(self.repo, lock), self.main)
        ctx = delivery.context(req, 'b' * 40, 42, 2, 40, 1, successor)
        _, _, release = inspect.bound(self.repo, req, publication=result)
        staged = f.work / 'result-delivery'
        def read(ref):
            return inspect.work_assets.read(ref, 64 * current.LIMIT, releases={release['tag_name']: release})
        inspect.stage(req, new, ctx, staged, read, lambda: inspect.result_publication(self.repo, req))
        archive = f.work / 'result.zip'
        with ZipFile(archive, 'w') as bundle:
            for path in staged.iterdir():
                bundle.write(path, path.name)
        now = datetime.now(timezone.utc)
        artifact = {'id': 11, 'name': delivery.artifact_name(ctx), 'expired': False,
                    'workflow_run': {'id': 42, 'head_sha': req['main'], 'head_branch': 'main',
                                     'repository_id': ctx['repository_id'], 'head_repository_id': ctx['repository_id']},
                    'created_at': now.isoformat(), 'expires_at': (now + timedelta(days=1)).isoformat(),
                    'size_in_bytes': archive.stat().st_size, 'digest': 'sha256:' + io.checksum(archive.read_bytes())}
        def verify(bindings=result, **kwargs):
            return delivery.verify_archive(archive, artifact, ctx, req, old_bytes, artifact_id=11,
                                           result=bindings, **kwargs)
        manifest = verify()
        self.assertEqual(manifest['missing'], [])
        self.assertEqual({x['file'] for x in manifest['files'] if x['role'] == 'definition'},
                         {'clasp--definition.json', 'corrected--definition.json'})
        for wrong in ({'record': old_bytes}, {'commit': {**result['commit'], 'parents': [{'sha': 'f'*40}]}},
                      {'commit': {**result['commit'], 'message': 'Another request'}}):
            with self.assertRaises(ValueError):
                verify({**result, **wrong})
        with self.assertRaisesRegex(ValueError, 'Foreign'):
            delivery.verify_archive(archive, artifact, {**ctx, 'attempt': 3}, req, old_bytes, artifact_id=11,
                                    result=result)
        self.assertEqual(git.remote_head(self.repo, workref), after)

    def test_delivery_recovery_after_ref_push_before_release_cleanup(self):
        record, source, _, _, _ = self.color_session()
        workref = 'refs/heads/content/pw/' + self.job
        lockref = 'refs/heads/' + pw.release_catalog.LOCK_BRANCH
        expected = git.remote_head(self.repo, workref)
        before = record()
        req = self.req('step3', expected, {'profile_check': {
            'source': source('clasp'), 'profile': 'paired', 'rationale': 'Synthetische Profilprüfung'}},
            format=delivery.WIRE_V2, delivery=[{'role': 'proof', 'candidate': 'clasp'}])
        old_proof = current.findings.subjects(before)['clasp']['proof']['asset']['asset_id']
        previous = set(self.fixture.assets)
        downloads = []

        # A local output is not proof of an upload. After an interrupted
        # readback the next attempt must independently check every new ID.
        corrupt = self.count_originals(downloads, corrupt=True)
        with patch.object(pw.work_assets, 'get', corrupt), self.assertRaisesRegex(ValueError, 'Original asset bytes differ'):
            self.execute(req)
        self.assertEqual(git.remote_head(self.repo, workref), expected)
        added = set(self.fixture.assets) - previous
        self.assertIn(downloads.pop(), added)
        self.assertCountEqual(downloads, previous)
        downloads.clear()
        self.enterContext(patch.object(pw.work_assets, 'get', self.count_originals(downloads)))

        def interrupt_cleanup(path, method='GET', value=None):
            if path == f'releases/assets/{old_proof}' and method == 'DELETE':
                raise ValueError('interrupted after the ref push')
            return self.api(path, method, value)

        # Skip lease release as a hard process exit would, while keeping the real Git ref and local journal.
        with patch.object(pw, 'api', side_effect=interrupt_cleanup), \
                patch.object(pw, 'delete_ref', side_effect=ValueError('interrupted with own lease')):
            with self.assertRaisesRegex(ValueError, 'interrupted with own lease'):
                self.execute(req)
        self.assertCountEqual(downloads, added)
        self.assertEqual(set(self.fixture.assets) - previous, added)
        downloads.clear()
        after = git.remote_head(self.repo, workref)
        raw = self.read_record(after, self.job)
        new = pw.bound_record(raw, self.job)
        new_proof = current.findings.subjects(new)['clasp']['proof']['asset']['asset_id']
        self.assertNotEqual(old_proof, new_proof)
        self.assertEqual(new['budgets']['used'], before['budgets']['used'])
        self.assertIn(old_proof, self.fixture.assets)
        lease = git.remote_head(self.repo, lockref)
        self.assertIsNotNone(lease)
        fresh = self.f.work / 'fresh-publisher'
        fresh.mkdir()

        with patch.object(remote.ws, 'prepare', side_effect=AssertionError('unexpected computation')), \
                patch.object(current, 'Checked', side_effect=AssertionError('unexpected recertification')):
            with self.assertRaisesRegex(ValueError, 'Original private request directory'):
                self.execute(req, fresh, recover_delivery=True)
            with self.assertRaisesRegex(ValueError, 'asset cleanup open'):
                self.execute(req, fresh)
            self.assertEqual(git.remote_head(self.repo, lockref), lease)

            # The original owner reaches cleanup while its lease is still present.
            with patch.object(pw, 'api', side_effect=interrupt_cleanup):
                with self.assertRaisesRegex(ValueError, 'interrupted after the ref push'):
                    self.execute(req, recover_delivery=True)
            self.assertIsNone(git.remote_head(self.repo, lockref))
            with self.assertRaisesRegex(ValueError, f'Predecessor IDs \\[{old_proof}'):
                self.execute(req, fresh)
            self.assertIn(old_proof, self.fixture.assets)

            # An unrelated asset with an otherwise plausible name and label is not owned by this request.
            self.fixture.upload('work-prod-' + self.job, 'original-' + 'f' * 64, b'foreign')
            foreign = self.fixture.next_id
            with self.assertRaisesRegex(ValueError, f'unbound IDs \\[{foreign}'):
                self.execute(req, recover_delivery=True)
            self.assertNotIn(old_proof, self.fixture.assets)
            self.assertIn(new_proof, self.fixture.assets)
            self.assertEqual(self.fixture.assets[foreign], b'foreign')
            self.assertIsNone(git.remote_head(self.repo, lockref))
            with self.assertRaisesRegex(ValueError, 'pending publisher journal'):
                self.execute(req, recover_delivery=True)

            self.fixture.api(f'releases/assets/{foreign}', 'DELETE')
            with patch.object(pw, 'push_job', side_effect=AssertionError('unexpected publication')):
                replay = self.execute(req, fresh)
        self.assertEqual((replay['work'], replay['deliver'], replay['seconds']['computation']), (after, True, None))
        self.assertEqual(list(fresh.iterdir()), [])
        self.assertEqual(git.remote_head(self.repo, workref), after)
        self.assertEqual(self.read_record(after, self.job), raw)
        self.assertEqual(downloads, [])

    def test_current_color_operations_and_restart(self):
        from tools import production_remote_raster as operations
        f = self.f
        f.job['budgets']['limits']['raster_candidates'] = 7
        record, source, apply, cells, mask = self.color_session()
        start = source('clasp')
        info, _ = apply('diagnosis', {'source': start, 'uniqueness': True, 'max_nodes': 1000})
        self.assertEqual((len(info['open_domains']), info['uniqueness']['status']), (12, 'unique'))
        common = dict(source=start, cells=cells, mask_sha256=mask, output='corrected',
                      label='Zweifarbige Schließe mit geschlossener oberer Lasche', rationale='Obere Lasche schließen', profile='line')
        full = [0, 0, 6, 4]
        edit = dict(x=4, y=0, before=0, after=1)
        fixed = {**common, 'crop': full, 'edits': [edit], 'max_changes': 2}
        local = io.json_bytes((f.root / current.path(self.job)).read_bytes(), current.LIMIT)
        for bad in ({'edits': [edit, edit]}, {'edits': [{**edit, 'before': 1}]}, {'edits': [{**edit, 'after': 3}]},
                    {'edits': [{**edit, 'x': 2}]}, {'edits': [{**edit, 'x': 5}]}, {'crop': [2, 0, 6, 4]},
                    {'crop': [0, 1, 6, 4]}, {'mask_sha256': '0'*64}, {'source': {**start, 'revision': 2}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                operations.execute({'fixed': {**fixed, **bad}}, local, f.root, f.sources)
        noop, request = apply('fixed', {**fixed, 'edits': []})
        self.assertEqual((noop['status'], noop['work']), ('no-op', request['expected']))
        config = {'max_changes': 1, 'max_steps': 1, 'max_candidates': 1, 'search_seconds': 10, 'final_seconds': 15,
                  'search_lines': 10000, 'final_lines': 10000, 'seed': 9, 'order': 'seeded-frontier-v1', 'operators': ['single-cell']}
        plan = {**common, 'output': 'repaired', 'config': config, 'extra_changes_reason': None}
        for region in ([[5, 0]], [[6, 0]], [[4, 0], [4, 0]]):
            with self.subTest(region=region), self.assertRaises(ValueError):
                operations.execute({'repair': {**plan, 'region': region}}, local, f.root, f.sources)
        missed, request = apply('repair', plan)
        self.assertEqual(missed['search']['reason'], 'candidate_limit')
        self.assertEqual(missed['work'], self.execute(request)['work'])
        self.assertEqual(record()['budgets']['used']['repair_rounds'], 1)
        with self.assertRaisesRegex(ValueError, 'already run'):
            apply('repair', plan)
        repaired, _ = apply('repair', {**plan, 'region': [[4, 0]], 'config': {**config, 'max_candidates': 32, 'max_steps': 96}})
        self.assertTrue(repaired['certified'])
        self.assertEqual(current.findings.subjects(record())['repaired']['label'], 'Korrektur von clasp · ' + common['label'])
        self.assertEqual(record()['budgets']['used']['repair_rounds'], 2)
        with self.assertRaisesRegex(ValueError, 'exhausted'):
            apply('repair', {**plan, 'output': 'another'})
        paired, _ = apply('profile_check', {'source': start, 'profile': 'paired', 'rationale': 'Prüfe den offenen Linienstand'})
        self.assertTrue(paired['certified'])
        new = source('clasp')
        self.assertEqual(start['matrix_sha256'], new['matrix_sha256'])
        self.assertEqual(start['definition_sha256'], new['definition_sha256'])
        self.assertNotEqual(start['proof_sha256'], new['proof_sha256'])
        with self.assertRaisesRegex(ValueError, 'Stale raster'):
            apply('fixed', fixed)
        crop_only = {**fixed, 'source': new, 'crop': [1, 0, 6, 4], 'edits': []}
        cropped, _ = apply('fixed', {**crop_only, 'output': 'cropped'})
        self.assertIn('crop_diagnosis', current.findings.subjects(record())['cropped'])
        duplicate, duplicate_request = apply('fixed', crop_only)
        self.assertEqual((duplicate['outcome'], duplicate['candidate']), ('duplicate', 'cropped'))
        self.assertEqual(self.execute(duplicate_request)['work'], duplicate['work'])
        self.assertEqual(record()['selected']['raster'], None)
        self.assertEqual(len(record()['rasters']), 3)
        changed = deepcopy(record()['parameters']['approved'])
        changed[0]['constraints']['width']['minimum'] = 5
        declaration = {k: record()['decisions'][-1][k] for k in operations.DECLARATION}
        declaration['statement'] = 'Synthetisch: Breite fünf und denselben Motivschutz freigeben.'
        apply('parameters', {'motif_sha256': new['motif_sha256'], 'previous': new['parameters_sha256'],
                             'approved': changed, 'declaration': declaration})
        final, _ = apply('fixed', {**fixed, 'source': source('clasp'), 'output': 'chosen', 'crop': [1, 0, 6, 4]})
        self.assertTrue(final['certified'])
        selected = source('chosen')
        row = current.findings.subjects(record())['chosen']
        with self.assertRaisesRegex(ValueError, 'blocked'):
            apply('select', {'source': selected, 'finding_decisions': [], 'declaration': declaration})
        review = fixtures.judgment(current.CRITERIA['raster'])
        review['Q-H02']['result'] = 'Warnung'
        observed = dict(id='hint', criterion='Q-H02', rule='hint-contrast', properties='Blauer Einer',
                        context='Spaltenhinweis rechts', effect='Schwacher Kontrast', extent='Eine Ziffer',
                        description='Der blaue Einer ist fein gezeichnet.', method='Synthetische Sichtung',
                        actor='Fixture', timestamp_utc='2026-11-24T12:00:00Z', result='Warnung')
        apply('assessment', {'candidate': 'chosen', 'definition_sha256': selected['definition_sha256'],
              'preview_sha256': row['preview']['sha256'], 'review': review, 'observations': [observed], 'ready': False})
        accepted = {**declaration, 'id': 'hint', 'action': 'accept', 'treatment': 'Hinweis im Test belassen.',
                    'expected': current.findings.binding(next(r for r in record()['findings'] if r['id'] == 'hint'))}
        with self.assertRaises(ValueError):
            apply('select', {'source': selected, 'finding_decisions': [{**accepted, 'expected': '0'*64}],
                             'declaration': declaration})
        with patch.object(current.Checked, 'raster', side_effect=AssertionError('unexpected replay')):
            apply('select', {'source': selected, 'finding_decisions': [accepted], 'declaration': declaration})
        self.assertEqual((record()['state'], record()['selected']['raster'], len(record()['rasters'])),
                         ('background_review', 'chosen', 1))

        # Reopen the chosen crop with a second, deliberately stalled correction.
        basis = record()
        selected = source('chosen')
        cells = [line[1:] for line in cells]
        mask = {'before_sha256': selected['definition_sha256'], 'motif_sha256': selected['motif_sha256'], 'cells': cells}
        correction = dict(fixed, source=selected, cells=cells, mask_sha256=io.checksum(current.encoded(mask)),
                          crop=[0, 0, 5, 4], edits=[dict(x=3, y=0, before=1, after=0)], output='x'*64,
                          feature_cells=[{'feature': 'Clasp contours and openings',
                                          'cells': [[x, y] for y, line in enumerate(cells)
                                                    for x, value in enumerate(line) if value]}],
                          label='Lasche öffnen')
        for change in ({'revision': selected['revision'] + 1}, {'matrix_sha256': '0'*64}, {'candidate': 'clasp'}):
            stale = dict(correction, source={**selected, **change})
            with self.assertRaises(ValueError), patch.object(remote.ws, 'prepare', side_effect=AssertionError):
                apply('fixed', stale)
        with self.assertRaises(ValueError):
            apply('fixed', {**correction, 'mask_sha256': '0'*64})
        noop, _ = apply('fixed', {**correction, 'edits': []})
        self.assertEqual(noop['status'], 'no-op')
        self.assertEqual(record(), basis)

        def read(ref):
            return self.fixture.assets[ref['asset']['asset_id']]

        from tools.production_remote_derivation import reopen_raster
        for state in ('content_ready', 'editorially_approved'):
            draft = deepcopy(basis)
            draft['state'] = state
            draft['selected']['background'] = 'sky'
            draft['assets'].append({'id': 'sky', 'role': 'background'})
            draft['decisions'].extend({'scope': s} for s in ('background', 'final', 'integration'))
            draft['findings'].extend({'target': t} for t in ('sky', current.findings.COMBINATION))
            draft['instructions']['sky'] = ['Nur für diesen Hintergrund']
            operations.check_published({'fixed': correction}, draft, read, preflight=True)
            reopen_raster(draft)
            for key in ('assets', 'findings', 'instructions', 'rasters', 'parameters'):
                self.assertEqual(draft[key], basis[key])
            self.assertEqual(draft['decisions'], [d for d in basis['decisions'] if d['scope'] != 'raster'])
            self.assertIsNone(draft['selected']['background'])

        for other in operations.FIELDS.keys() - {'fixed', 'palette'}:
            with self.subTest(op=other), self.assertRaisesRegex(ValueError, 'open raster'):
                operations.check_published({other: correction}, basis, read)
        full = [*basis['rasters'], *(dict(basis['rasters'][0], id=f'r-{n}') for n in range(19))]
        for override in ({'operation': 'background'}, {'state': 'registered'}, {'state': 'raster_ready'},
                         {'state': 'raster_review', 'selected': dict(basis['selected'], raster=None), 'rasters': full}):
            with self.assertRaisesRegex(ValueError, 'open raster|20 active'):
                operations.check_published({'fixed': correction}, {**basis, **override}, read)

        for label in ('Korrektur von clasp · Lasche öffnen', 'x'*512):
            with self.assertRaises(ValueError):
                operations.validate({'fixed': dict(correction, label=label)})
        result, request = apply('fixed', correction)
        self.assertFalse(result['certified'])
        self.assertEqual(result['proof_status'], 'stalled')
        self.assertEqual(self.execute(request)['work'], result['work'])
        reopened = record()
        self.assertEqual(reopened['selected'], {**basis['selected'], 'raster': None, 'background': None})
        self.assertEqual(reopened['parameters'], basis['parameters'])
        self.assertEqual(reopened['state'], 'raster_review')
        self.assertEqual(reopened['findings'], basis['findings'])
        self.assertEqual(reopened['decisions'], [d for d in basis['decisions'] if d['scope'] != 'raster'])
        self.assertEqual(reopened['budgets']['used'], dict(raster_candidates=7, repair_rounds=2, image_corrections=0))
        original, successor = reopened['rasters']
        self.assertEqual(original, basis['rasters'][0])
        self.assertEqual(successor['label'], 'Korrektur von chosen · Lasche öffnen')
        self.assertIsNone(successor['difficulty'])
        with self.assertRaises(ValueError):
            apply('select', {'source': source('x'*64), 'finding_decisions': [], 'declaration': declaration})
        apply('select', {'source': selected, 'finding_decisions': [], 'declaration': declaration})
        self.assertEqual(record()['rasters'], [original])

    def test_revise_incompatible_published_crops(self):
        record, source, apply, cells, mask = self.color_session()
        original = record()['parameters']['approved']
        declaration = dict(actor='Fixture', timestamp_utc='2026-11-24T12:00:00Z',
                           statement='Den angegebenen Testkorridor und die unveränderte Schutzmaske freigeben.')

        def approve(options):
            binding = source('clasp')
            return apply('parameters', dict(motif_sha256=binding['motif_sha256'], previous=binding['parameters_sha256'],
                                            approved=options, declaration=declaration))[0]

        for exact in (False, True):
            with self.subTest(exact=exact):
                fixed = dict(source=source('clasp'), output='cropped', label='Leere linke Spalte entfernen',
                             profile='line', rationale='Synthetischer Beschnitt', cells=cells, mask_sha256=mask,
                             edits=[], crop=[1, 0, 6, 4], max_changes=1)
                apply('fixed', fixed)
                prior = record()
                crop = current.findings.subjects(prior)['cropped']['crop_diagnosis']
                changed = deepcopy(original)
                changed[0]['derivation']['empty_edge_crop'] = []
                if exact:
                    changed[0]['constraints']['width'] = dict(kind='exact', target=5, minimum=5, maximum=5)
                    changed[0]['imports'][0]['width'] = 5
                    changed[0]['imports'][0]['actual_crop'] = [12, 0, 72, 48]
                self.assertEqual(approve(changed)['retired_crops'], ['cropped'])
                saved = record()
                self.assertEqual(saved['parameters']['approved'], changed)
                self.assertEqual(saved['budgets'], prior['budgets'])
                self.assertEqual([r['id'] for r in saved['rasters']], ['clasp'])
                self.assertEqual(source('clasp')['definition_sha256'], crop['before']['sha256'])
                self.assertEqual(current.findings.subjects(saved)['clasp']['proof']['sha256'],
                                 current.findings.subjects(prior)['clasp']['proof']['sha256'])
                self.assertEqual(next(d for d in saved['decisions'] if d['scope'] == 'motif')['crop_protection'],
                                 {crop['before']['sha256']: mask})
                result, _ = apply('diagnosis', dict(source=source('clasp'), uniqueness=False, max_nodes=0))
                self.assertEqual(result['proof_status'], 'stalled')
                if not exact:
                    approve(original)
        design = dict(format='picross-image-design-v1', source_id='motif', origin='Fixture', rights='Fixture',
                      briefing='Synthetischer Neuimport der Schließe', working_mode='faithful', width=5, height=4,
                      crop=[12, 0, 72, 48], fit='exact', background='#ffffff', alpha_below=1, mode='color',
                      palette=[dict(id='red', rgb='#a43821'), dict(id='blue', rgb='#214a80')],
                      variants=[dict(id='exact-five', method='area', threshold=128)])
        request = self.req('step3', result['work'], dict(motif_sha256=source('clasp')['motif_sha256'],
                           design=design, profile='line', label='Exakter 5 × 4 Import'))
        response = self.execute(request)
        imported = self.read_record(response['work'], self.job)
        self.assertEqual(response['raster'], 'exact-five')
        self.assertIn('exact-five', current.findings.subjects(pw.bound_record(imported, self.job)))

    def test_repair_final_budget_abort_and_replay(self):
        from tools import production_remote_derivation as derivation
        from tools.puzzle_production import catalog_rating, current_tools, editor_raster, solver
        from tools.puzzle_production.contract import Aborted, Budget

        record, source, apply, cells, mask = self.color_session()
        initial = record()['rasters'][0]
        raw = self.fixture.assets[initial['definition']['asset']['asset_id']]
        original = catalog_rating.definition(raw)[1]
        pair_solver = Budget()
        self.assertEqual(solver.solve(original, pair_solver)['status'], 'stalled')
        self.assertEqual(solver.solve(original, pair_solver, profile='paired-lines-color')['status'], 'solved')
        cap = Budget(max_pair_work=pair_solver.pair_work + 1)
        with self.assertRaisesRegex(Aborted, 'verifier_pair_work_limit'):
            current_tools.raster(raw, self.f.work/'pair-abort', mode='color', profile='paired', final_budget=cap)
        self.assertFalse((self.f.work/'pair-abort').exists())
        definition = io.json_bytes(raw, current.LIMIT)
        matrix = deepcopy(definition['solution'])
        matrix[0][4] = 2
        repaired = editor_raster.definition(definition, matrix)
        puzzle = catalog_rating.definition(current.encoded(repaired))[1]
        solve_budget = Budget()
        self.assertEqual(solver.solve(puzzle, solve_budget)['status'], 'solved')
        for round_number, (lines, reason) in enumerate(((1, 'final_solver_work_limit'),
                (solve_budget.lines + 1, 'final_verifier_work_limit')), 1):
            with self.subTest(lines=lines):
                config = dict(max_changes=1, max_steps=96, max_candidates=32, search_seconds=10, final_seconds=15,
                              search_lines=10000, final_lines=lines, order='seeded-frontier-v1', seed=9,
                              operators=['single-cell'])
                result, request = apply('repair', dict(source=source('clasp'), cells=cells, mask_sha256=mask,
                        output='repair', label='Lasche', rationale='Markierte Lasche schließen', profile='line',
                        region=[[4, 0]], config=config, extra_changes_reason=None))
                self.assertEqual((result['outcome'], result['search']['reason']), ('aborted', reason))
                saved = record()
                row, = saved['rasters']
                self.assertEqual(row['last_repair']['reason'], reason)
                self.assertEqual({k: v for k, v in row.items() if k != 'last_repair'}, initial)
                self.assertEqual(saved['budgets']['used'], dict(raster_candidates=1+round_number,
                                                               repair_rounds=round_number, image_corrections=0))
                with patch.object(derivation, 'search', side_effect=AssertionError('Repeated repair search')):
                    self.assertEqual(self.execute(request)['work'], result['work'])
                self.assertEqual(record(), saved)

    def test_paired_repair_final_budget_covers_certification_not_rating(self):
        from tools import production_remote_derivation as derivation
        from tools.puzzle_production import catalog_rating, current_tools, editor_raster, solver, verifier
        from tools.puzzle_production.contract import Budget

        record, source, apply, cells, mask = self.color_session(paired_gap=True)
        initial, = record()['rasters']
        raw = self.fixture.assets[initial['definition']['asset']['asset_id']]
        original = catalog_rating.definition(raw)[1]
        self.assertEqual(solver.solve(original, profile='paired-lines-color')['status'], 'stalled')
        definition = io.json_bytes(raw, current.LIMIT)
        matrix = deepcopy(definition['solution'])
        matrix[0][3] = 1
        repaired = editor_raster.definition(definition, matrix)
        puzzle = catalog_rating.definition(current.encoded(repaired))[1]
        first_pass = Budget()
        baseline = solver.solve(puzzle, first_pass)
        proof = solver.solve(puzzle, first_pass, profile='paired-lines-color')
        self.assertEqual((baseline['status'], proof['status']), ('stalled', 'solved'))
        first_solver_lines = first_pass.lines
        self.assertTrue(verifier.verify(puzzle, baseline, first_pass)['proof_verified'])
        self.assertTrue(verifier.verify(puzzle, proof, first_pass)['certified'])

        # The final line budget binds solver and independent certification only;
        # orientation v3 rates under its own analysis budget, without proof replay.
        config = dict(max_changes=1, max_steps=96, max_candidates=32, search_seconds=15,
                      final_seconds=30, search_lines=10000, final_lines=first_solver_lines,
                      order='seeded-frontier-v1', seed=1, operators=['single-cell'])
        plan = dict(source=source('clasp'), cells=cells, mask_sha256=mask, output='paired-repair',
                    label='Upper clasp', rationale='Close the marked gap', profile='paired',
                    region=[[3, 0]], config=config, extra_changes_reason=None)
        stopped, request = apply('repair', plan)
        reason = 'final_verifier_work_limit'
        self.assertEqual((stopped['outcome'], stopped['search']['reason']), ('aborted', reason))
        saved = record()
        row, = saved['rasters']
        self.assertEqual(row['last_repair']['reason'], reason)
        self.assertEqual({k: v for k, v in row.items() if k != 'last_repair'}, initial)
        self.assertIsNone(row['difficulty'])
        self.assertEqual(saved['budgets']['used'], dict(raster_candidates=2, repair_rounds=1, image_corrections=0))
        with patch.object(derivation, 'search', side_effect=AssertionError('Repeated repair search')):
            self.assertEqual(self.execute(request)['work'], stopped['work'])
        self.assertEqual(record(), saved)

        full_lines = first_pass.lines
        plan['config'] = dict(config, final_lines=full_lines)
        with patch.object(verifier, 'verify', wraps=verifier.verify) as verify:
            result, _ = apply('repair', plan)
        self.assertEqual((result['proof_status'], result['certified']), ('solved', True))
        # No rating replay of the certification proofs: v2 analyzes the final definition itself.
        self.assertEqual(verify.call_args_list, [])
        final = record()
        row = current.findings.subjects(final)['paired-repair']
        raw_final = self.fixture.assets[row['definition']['asset']['asset_id']]
        self.assertEqual(io.json_bytes(raw_final, current.LIMIT)['solution'], matrix)
        rating = self.fixture.assets[row['difficulty']['asset']['asset_id']]
        reference = self.f.work/'paired-rating-reference'
        current_tools.raster(raw_final, reference, mode='color', profile='paired')
        self.assertEqual(rating, (reference/'difficulty.json').read_bytes())
        rating = io.json_bytes(rating, current.LIMIT)
        # Orientation v3: verified pair waves make R4 required without forcing L5.
        self.assertEqual(rating['method'], 'picross-difficulty-orientation-v3')
        self.assertGreater(rating['compact_analysis']['metrics']['pair_waves'], 0)
        self.assertTrue(catalog_rating.project_rating(rating['rating'])['r4_required'])
        self.assertEqual(final['budgets']['used'], dict(raster_candidates=3, repair_rounds=2, image_corrections=0))

    def test_bound_crop_originals_round_trip(self):
        from zipfile import ZipFile
        from tools import work_refs

        f = self.f
        f.diagnostic_job()
        f.publish()
        work = pw.push_job(f.root, self.job, None)
        roles = ('crop-before', 'crop-preview', 'crop-protection', 'definition', 'preview')
        req = self.req('inspect', work, {'items': [{'role': role, 'candidate': 'raster-b'} for role in roles]})
        ctx = delivery.context(req, 'b' * 40, 42, 2, 40, 1)
        self.fixture.repository['id'] = ctx['repository_id']
        with patch.object(work_refs, 'FIXTURE', True), patch.object(work_refs, 'TEST_JOB', self.job):
            raw, record, release = inspect.bound(self.repo, req)
            with self.assertRaisesRegex(ValueError, 'Stale record'):
                inspect.bound(self.repo, {**req, 'record_sha256': '0' * 64})
            staged = f.work / 'crop-delivery'

            def read(ref):
                return inspect.work_assets.read(ref, 64 * current.LIMIT, releases={release['tag_name']: release})

            info = inspect.stage(req, record, ctx, staged, read, lambda: inspect.bound(self.repo, req))
        self.assertEqual(info['original_count'], len(roles))
        raster = next(r for r in record['rasters'] if r['id'] == 'raster-b')
        crop = raster['crop_diagnosis']
        originals = {'crop-before.json': crop['before'], 'crop-preview.png': crop['preview'],
                     'crop-protection.json': crop['protection'], 'definition.json': raster['definition'],
                     'preview.png': raster['preview']}
        archive = f.work / 'crop.zip'
        with ZipFile(archive, 'w') as bundle:
            for path in staged.iterdir():
                bundle.write(path, path.name)
        now = datetime.now(timezone.utc)
        artifact = {'id': 11, 'name': delivery.artifact_name(ctx), 'expired': False,
                    'workflow_run': {'id': ctx['run'], 'head_sha': req['main'], 'head_branch': 'main',
                                     'repository_id': ctx['repository_id'], 'head_repository_id': ctx['repository_id']},
                    'created_at': now.isoformat(), 'expires_at': (now + timedelta(days=1)).isoformat(),
                    'size_in_bytes': archive.stat().st_size, 'digest': 'sha256:' + io.checksum(archive.read_bytes())}
        repo = {'full_name': req['repository'], 'id': ctx['repository_id']}
        run = {'repository': repo, 'head_repository': repo, 'status': 'completed', 'conclusion': 'success'}
        trigger = {**run, 'id': ctx['trigger'], 'run_attempt': ctx['trigger_attempt'], 'head_sha': ctx['commit'],
                   'event': 'push', 'head_branch': ctx['ref'], 'path': '.github/workflows/work-growth.yml'}
        worker = {**run, 'id': ctx['run'], 'run_attempt': ctx['attempt'], 'head_sha': req['main'],
                  'event': 'workflow_run', 'head_branch': 'main', 'path': '.github/workflows/pw-remote.yml',
                  'display_title': 'PW remote ' + ctx['ref']}
        output = f.work / 'opened-crop'
        manifest = delivery.consume(req, raw, trigger, worker, artifact, archive, output)
        self.assertEqual({entry['file']: entry['source'] for entry in manifest['files']}, originals)
        self.assertEqual({path.name: path.read_bytes() for path in output.iterdir()},
                         {name: f.payload[Path(ref['file']).name] for name, ref in originals.items()})

        for role, candidate, error in [('crop-original', 'raster-b', 'Unknown or duplicate delivery role'),
                                       ('crop-before', 'raster-a', 'Requested original unavailable')]:
            with self.subTest(role=role, candidate=candidate), self.assertRaisesRegex(ValueError, error):
                delivery.sources({**req, 'input': {'items': [{'role': role, 'candidate': candidate}]}}, record)
        for role, wrong in [('before', crop['preview']), ('preview', crop['before']), ('protection', crop['preview'])]:
            with self.subTest(role=role), patch.dict(crop, {role: wrong}), self.assertRaisesRegex(
                    ValueError, 'Unexpected delivery media type'):
                delivery.sources(req, record)
        with self.assertRaisesRegex(ValueError, 'Different original'):
            inspect.stage(req, record, ctx, f.work / 'stale-crop', lambda ref: read(ref) + b'changed', lambda: None)
        self.assertFalse((f.work / 'stale-crop').exists())

    def check_background_delivery(self, work, viewed):
        from zipfile import ZipFile, ZipInfo
        from tools import work_refs
        req = self.req('inspect', work, {'items': [{'role': r, 'candidate': 'sky'} for r in ('background', 'prepared')]})
        raw = self.read_record(work, self.job)
        ctx = delivery.context(req, 'b' * 40, 42, 2, 40, 1)
        self.fixture.repository['id'] = delivery.REPOSITORIES[pw.REPO]
        lock = 'refs/heads/' + pw.release_catalog.LOCK_BRANCH
        fixtures.git(self.repo, 'update-ref', lock, self.main)
        _, record, release = inspect.bound(self.repo, req)
        with patch.object(work_refs, 'FIXTURE', True), self.assertRaisesRegex(ValueError, 'production/test boundary'):
            inspect.bound(self.repo, req)
        with self.assertRaisesRegex(ValueError, 'Stale record'):
            inspect.bound(self.repo, {**req, 'record_sha256': '0' * 64})
        with patch.dict(release, id=release['id'] + 1), patch.object(pw, 'api', side_effect=lambda path:
                release if path.startswith('releases/') else self.api(path)), self.assertRaises(ValueError):
            inspect.bound(self.repo, req)
        files = self.f.work / 'delivery'
        reads = []
        def read(ref):
            reads.append(ref['asset']['asset_id'])
            return self.fixture.assets[reads[-1]]
        info = inspect.stage(req, record, ctx, files, read, lambda: None)
        self.assertEqual((info['original_count'], len(reads)), (2, 2))
        self.assertEqual(io.checksum((files / 'prepared.png').read_bytes()), viewed)
        self.assertEqual(git.remote_head(self.repo, lock), self.main)
        self.assertEqual(git.remote_head(self.repo, 'refs/heads/content/pw/' + self.job), work)
        fixtures.git(self.repo, 'update-ref', '-d', lock, self.main)
        for role, candidate in [('motif', 'sky'), ('prepared', 'absent'), ('command', 'sky')]:
            with self.assertRaises(ValueError):
                delivery.sources({**req, 'input': {'items': [{'role': role, 'candidate': candidate}]}}, record)
        archive = self.f.work / 'actual.zip'
        now = datetime.now(timezone.utc)
        def pack(extra=None):
            with ZipFile(archive, 'w') as zipfile:
                for path in files.iterdir():
                    if extra == 'symlink' and path.name == 'prepared.png':
                        link = ZipInfo(path.name)
                        link.external_attr = 0o120777 << 16
                        zipfile.writestr(link, path.read_bytes())
                    else:
                        zipfile.write(path, path.name)
                if extra and extra != 'symlink':
                    zipfile.writestr(extra, b'foreign')
            return {'id': 11, 'name': delivery.artifact_name(ctx), 'expired': False,
                    'workflow_run': {'id': 42, 'head_sha': req['main'], 'head_branch': 'main',
                                     'repository_id': ctx['repository_id'], 'head_repository_id': ctx['repository_id']},
                    'created_at': now.isoformat(), 'expires_at': (now + timedelta(days=1)).isoformat(),
                    'size_in_bytes': archive.stat().st_size, 'digest': 'sha256:' + io.checksum(archive.read_bytes())}
        def verify(row, **args):
            return delivery.verify_archive(archive, row, ctx, req, raw, artifact_id=11, **args)
        meta = pack()
        for change in ({'name': 'wrong-attempt'}, {'size_in_bytes': 1}, {'expired': True},
                       {'id': 12}, {'digest': 'sha256:' + '0' * 64}):
            with self.assertRaises(ValueError):
                verify({**meta, **change})
        output = self.f.work / 'opened'
        files_checked = verify(meta, output=output)['files']
        self.assertEqual([f['role'] for f in files_checked], ['background', 'prepared'])
        self.assertEqual((output / 'prepared.png').read_bytes(), (files / 'prepared.png').read_bytes())
        for extra in ('../foreign', 'extra.json', 'symlink', 'manifest.json'):
            with self.assertRaisesRegex(ValueError, 'archive members'):
                verify(pack(extra))
        (files / 'background.png').write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'member length|member bytes'):
            verify(pack())


class FlowBudgetTests(unittest.TestCase):
    """PW-RASTER-B: cumulative attempts and rounds in the remote derivation reserve."""
    def test_rounds_and_attempts(self):
        from tools.production_remote_derivation import reserve
        def job(used, rounds, flow=True):
            value = {'rasters': [], 'budgets': {'limits': dict(current.raster_inputs.LIMITS),
                     'used': {'raster_candidates': used, 'repair_rounds': rounds, 'image_corrections': 0}}}
            if flow:
                value['raster_flow'] = current.raster_inputs.FLOW
            return value
        for used in (18, 19):
            value = job(used, 0)
            reserve(value, search=False)
            self.assertEqual(value['budgets']['used']['raster_candidates'], used + 1)
        with self.assertRaisesRegex(ValueError, 'Candidate budget exhausted'):
            reserve(job(20, 0), search=False)
        hypothesis = {'hypothesis': 'Lasche oben schließen'}
        value = job(0, 2)
        with self.assertRaisesRegex(ValueError, 'new hypothesis'):
            reserve(value, search=True, change={})
        for rounds in (2, 3):
            value = job(0, rounds)
            reserve(value, search=True, change=hypothesis)
            self.assertEqual(value['budgets']['used']['repair_rounds'], rounds + 1)
        with self.assertRaisesRegex(ValueError, 'Reserve round'):
            reserve(job(0, 4), search=True, change=hypothesis)
        value = job(0, 4)
        reserve(value, search=True, change={**hypothesis, 'reserve': True})
        self.assertEqual(value['budgets']['used'], {'raster_candidates': 1, 'repair_rounds': 5, 'image_corrections': 0})
        with self.assertRaisesRegex(ValueError, 'Repair rounds exhausted'):
            reserve(job(0, 5), search=True, change={**hypothesis, 'reserve': True})
        legacy = job(0, 2, flow=False)
        reserve(legacy, search=True, change={})
        with self.assertRaisesRegex(ValueError, 'activated'):
            reserve(job(0, 2, flow=False), search=True, change=hypothesis)
        from tools.production_remote_raster import validate
        source = {'candidate': 'a', 'revision': 1, **{k: '0' * 64 for k in ('definition_sha256', 'matrix_sha256',
                  'proof_sha256', 'motif_sha256', 'parameters_sha256')}}
        config = {'max_changes': 2, 'max_steps': 10, 'max_candidates': 4, 'search_seconds': 1, 'final_seconds': 1,
                  'search_lines': 10, 'final_lines': 10, 'seed': 1, 'order': 'seeded-frontier-v1', 'operators': ['single-cell']}
        repair = {'source': source, 'cells': [[False]], 'mask_sha256': '0' * 64, 'output': 'b',
                  'label': 'Korrektur von a · Lasche', 'profile': 'line', 'rationale': 'Synthetic',
                  'config': config, 'extra_changes_reason': None}
        validate({'repair': {**repair, 'hypothesis': 'Lasche', 'reserve': True}})
        with self.assertRaisesRegex(ValueError, 'Reserve round must be explicit'):
            validate({'repair': {**repair, 'reserve': False}})


class RequestRefTests(unittest.TestCase):
    def test_decision_worker_renderer_setup(self):
        from tools import production_remote_view as view
        req = dict(repository=pw.REPO, operation='step3', input=dict(raster_flow=current.OFFER_FLOW, action={'decide': {}}))
        self.assertEqual(remote.worker_setup(req, 'execute', {}), dict(images='true', editor_key=view.cache_key(pw.REPO)))
        self.assertEqual(remote.worker_setup(req, 'preflight', {}), dict(images='false'))
        self.assertEqual(remote.worker_setup(dict(req, input={'choice': {}}), 'execute', {}), dict(images='true'))

        workflow = (view.ROOT / '.github/workflows/pw-remote.yml').read_text(encoding='utf-8')
        worker = workflow.split('\n  worker:\n', 1)[1].split('\n  result:\n', 1)[0]
        checkout, setup = worker.split('      - name: Authorize', 1)
        self.assertIn('ref: ${{ github.sha }}', checkout)
        self.assertIn('sparse-checkout-cone-mode: false', checkout)
        patterns = checkout.split('sparse-checkout: |', 1)[1].split()
        self.assertIn('/tools/', patterns)
        self.assertFalse({'/game/' + path for path in view.RESOURCES} - set(patterns))
        before, execute = setup.split('      - name: Execute and acknowledge bound operation', 1)
        self.assertIn('steps.gate.outputs.images', before)
        self.assertIn('tools/puzzle_production/requirements-image.txt', before)
        self.assertIn('key: ${{ steps.gate.outputs.editor_key }}', before)
        self.assertIn('PW_EDITOR_CACHE: ${{ steps.gate.outputs.editor_key', execute.split('run:', 1)[0])

    def test_exact_editor_cache_hit_miss_and_rejected_slot(self):
        from dataclasses import replace
        from io import BytesIO
        from tempfile import TemporaryDirectory
        from tools import production_remote_view as view
        body = b'Pinned archive bytes'
        host = 'Linux'
        asset = replace(view.engine.EDITORS[host], sha256=io.checksum(body))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            slot = root / 'pw-editor.zip'
            work = root / 'private'
            work.mkdir()
            with patch.dict(os.environ, RUNNER_TEMP=str(root), PW_EDITOR_CACHE=str(slot)), patch.dict(
                    view.engine.EDITORS, {host: asset}), patch.object(view.platform, 'system', return_value=host), patch.object(
                    view.platform, 'machine', return_value='x86_64'), patch.object(
                    view.engine.urllib.request, 'urlopen', side_effect=lambda *a, **k: BytesIO(body)) as download:
                key = view.cache_key(pw.REPO)
                self.assertIn(asset.sha256, key)
                self.assertNotEqual(key, view.cache_key('venomenon328/picross-remote-test'))
                for expected in ('miss', 'hit', 'rejected'):
                    if expected == 'rejected':
                        slot.write_bytes(b'corrupt')
                    metrics = {}
                    self.assertEqual(view.editor_archive(work, host, metrics), slot)
                    self.assertEqual(metrics['cache'], expected)
                    self.assertEqual(slot.read_bytes(), body)
                self.assertEqual(download.call_count, 2)
                self.assertEqual((work / 'rejected-editor-cache').read_bytes(), b'corrupt')
                with patch.dict(os.environ, PW_EDITOR_CACHE=str(root / 'foreign.zip')), self.assertRaises(ValueError):
                    view.editor_archive(work, host, {})

    def test_fresh_archive_recovers_after_transient_missing_binary(self):
        from tempfile import TemporaryDirectory
        from io import BytesIO
        from tools import production_remote_continuation as collector
        response = BytesIO(b'original')
        response.status = 200
        replies = [inspect.github_rest.Failure('access', 'not ready', 404), 'https://storage.invalid/']
        with (TemporaryDirectory() as tmp, patch.object(collector, 'signed_location', side_effect=replies),
              patch.object(collector, 'signed_opener') as opener, patch.object(inspect, 'sleep') as sleep):
            opener.return_value.open.return_value = response
            archive = Path(tmp) / 'delivery.zip'
            inspect.download_uploaded(27, archive, size=8)
            self.assertEqual(archive.read_bytes(), b'original')
            sleep.assert_called_once_with(2)

    def test_motif_choice_preflight_without_image_packages(self):
        import sys
        approved = {'width': 10, 'height': 10, 'foreground_colors': 1, 'size_constraint': 'exact',
                    'foreground_color_constraint': 'exact', 'mode': 'mono'}
        req = {'format': 'pw-remote-v2', 'repository': pw.REPO, 'job': 'pz-current', 'operation': 'step3',
               'expected': 'c' * 40, 'main': 'a' * 40, 'tools': 'a' * 40, 'record_sha256': 'd' * 64,
               'input': {'choice': {'candidate': 'motif', 'motif_sha256': 'a' * 64, 'approved': [approved],
                                    'declaration': {'actor': 'Test', 'statement': 'Choose motif',
                                                    'timestamp_utc': '2026-11-24T00:00:00Z'}}}}
        cmd = [sys.executable, '-S', '-B', '-m', 'tools.production_remote', 'prepare-request']
        def prepare(value):
            return subprocess.run(cmd, input=json.dumps(value), text=True, capture_output=True, cwd=remote.TOOLS)
        first = prepare(req)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, prepare(req).stdout)
        inspect_req = dict(req, operation='inspect', input={'items': [{'role': 'reveal', 'candidate': 'reveal-a'}]})
        self.assertEqual(prepare(inspect_req).returncode, 0)
        self.assertEqual(prepare(dict(inspect_req, input={'items': []})).returncode, 1)
        for row in ({**approved, 'mode': 'color'}, {**approved, 'width': True}, {**approved, 'extra': 1}, {}):
            req['input']['choice']['approved'] = [row]
            bad = prepare(req)
            self.assertEqual(bad.returncode, 1)
            self.assertIn('input.choice.approved[0]', bad.stderr)
        req['input']['choice']['approved'] = []
        self.assertEqual(prepare(req).returncode, 1)
        structured = structured_parameters()
        req['input']['choice']['approved'] = [structured]
        valid = prepare(req)
        self.assertEqual(valid.returncode, 0, valid.stderr)
        req['input']['choice']['approved'] = [{**structured, 'mode': 'color'}]
        invalid = prepare(req)
        self.assertEqual(invalid.returncode, 1)
        self.assertIn('input.choice.approved[0]', invalid.stderr)
        self.assertIn('constraints', invalid.stderr)

    def test_trigger_requires_exact_main_tree_parent_live_ref_and_payload(self):
        main, source = 'a' * 40, 'b' * 40
        req = {'format': 'pw-remote-v1', 'repository': pw.REPO, 'job': 'pz-current', 'operation': 'status',
               'main': main, 'tools': main, 'expected': 'c' * 40, 'record_sha256': 'd' * 64,
               'input': {}, 'product': 'e' * 40, 'pr': 2}
        name, message = remote.envelope(req, 'execute')
        ref = 'refs/heads/' + name
        live = {'refs/heads/main': main, ref: source}
        parent = {'sha': main, 'tree': {'sha': 'f' * 40}}
        commit = {'sha': source, 'tree': parent['tree'], 'parents': [{'sha': main}], 'message': message}
        with (patch.object(git, 'remote_head', side_effect=lambda _, r: live.get(r)),
              patch.object(pw, 'api', side_effect=lambda path: parent if path.endswith(main) else commit)):
            self.assertEqual(remote.verify_request('.', name, source, main), (req, 'execute'))
            for bad in ({'tree': {'sha': source}}, {'parents': []}, {'parents': [parent, parent]},
                        {'message': message.replace('execute', 'preflight')}, {'message': message + ' extra'}):
                with patch.dict(commit, bad), self.assertRaises(ValueError):
                    remote.verify_request('.', name, source, main)
            with patch.dict(live, {ref: main}), self.assertRaisesRegex(ValueError, 'withdrawn'):
                remote.verify_request('.', name, source, main)
            with patch.dict(live, {'refs/heads/main': source}), self.assertRaisesRegex(ValueError, 'stale'):
                remote.verify_request('.', name, source, main)

    def test_concurrent_product_create_rejects_both_atomic_ref_changes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / 'local'
            target = Path(tmp) / 'target.git'
            local.mkdir()
            fixtures.git(local, 'init', '-qb', 'main')
            fixtures.git(local, 'config', 'user.name', 'Fixture')
            fixtures.git(local, 'config', 'user.email', 'fixture@example.invalid')
            def commit(message):
                fixtures.git(local, 'commit', '--allow-empty', '-qm', message)
                return fixtures.git(local, 'rev-parse', 'HEAD')
            main = commit('main')
            fixtures.git(local, 'clone', '--bare', str(local), str(target))
            work = commit('old work')
            job = 'pz-current'
            work_ref = 'refs/heads/content/pw/' + job
            product_ref = 'refs/heads/' + prs.product_branch(job)
            fixtures.git(local, 'push', str(target), work + ':' + work_ref)
            successor = commit('completion')
            fixtures.git(local, 'switch', '--detach', main)
            product = commit('product')
            original = git.git
            def race(root, *args, **kwargs):
                if '--atomic' in args:
                    fixtures.git(target, 'update-ref', product_ref, main, '0' * 40)
                return original(root, *args, **kwargs)
            with (patch.object(git, 'REMOTE', str(target)), patch.object(git, 'CLEAN_MAIN', main),
                  patch.object(git, 'git', side_effect=race),
                  self.assertRaises((ValueError, subprocess.CalledProcessError))):
                git.publish_completion(local, job, successor, work, product, main)
            self.assertEqual(fixtures.git(target, 'rev-parse', work_ref), work)
            self.assertEqual(fixtures.git(target, 'rev-parse', product_ref), main)

            # With both refs already present, either stale lease must abort both.
            for ref, before in ((product_ref, main), (work_ref, work)):
                def advance_one(root, *args, **kwargs):
                    if '--atomic' in args:
                        fixtures.git(target, 'update-ref', ref, work if ref == product_ref else main, before)
                    return original(root, *args, **kwargs)
                with (self.subTest(ref=ref), patch.object(git, 'REMOTE', str(target)),
                      patch.object(git, 'CLEAN_MAIN', main), patch.object(git, 'git', side_effect=advance_one),
                      self.assertRaises((ValueError, subprocess.CalledProcessError))):
                    git.publish_completion(local, job, successor, work, product, main, previous_product=main)
                self.assertEqual(fixtures.git(target, 'rev-parse', work_ref), main if ref == work_ref else work)
                self.assertEqual(fixtures.git(target, 'rev-parse', product_ref), work if ref == product_ref else main)
                fixtures.git(target, 'update-ref', ref, before, work if ref == product_ref else main)

            def lost(root, *args, **kwargs):
                result = original(root, *args, **kwargs)
                if '--atomic' in args:
                    raise git.PushUnconfirmed('Synthetic lost response')
                return result
            with (patch.object(git, 'REMOTE', str(target)), patch.object(git, 'CLEAN_MAIN', main),
                  patch.object(git, 'git', side_effect=lost)):
                self.assertEqual(git.publish_completion(local, job, successor, work, product, main,
                                                       previous_product=main), successor)
            self.assertEqual(fixtures.git(target, 'rev-parse', work_ref), successor)
            self.assertEqual(fixtures.git(target, 'rev-parse', product_ref), product)



class RequestStatusTests(unittest.TestCase):
    def setUp(self):
        from tools import production_remote_status as status
        self.status = status
        self.req = {'format': 'pw-remote-v2', 'repository': pw.REPO, 'job': 'pz-current',
                    'operation': 'inspect', 'expected': 'c' * 40, 'tools': 'a' * 40,
                    'main': 'a' * 40, 'record_sha256': 'd' * 64,
                    'input': {'items': [{'role': 'reveal', 'candidate': 'reveal-a'}]}}
        self.prepared = remote.prepare_request(self.req, 'execute')
        self.ref = self.prepared['ref']
        self.source = 'b' * 40
        self.main = 'e' * 40
        self.work = None
        self.live = None
        self.tree = 'f' * 40
        self.repo = {'full_name': pw.REPO, 'id': delivery.REPOSITORIES[pw.REPO]}
        self.trigger = self.run_row(11, 51, remote.TRIGGER_WORKFLOW, 'push',
                                    remote.request_name(self.ref), self.source)
        self.worker = self.run_row(12, 52, remote.WORKFLOW, 'workflow_run', 'main', self.main)
        self.invocation = {'format': 'pw-request-invocation/v1', 'repository_id': self.repo['id'],
                           'ref': self.ref, 'commit': self.source, 'trigger': 11,
                           'trigger_attempt': 1, 'worker': 12, 'worker_attempt': 1, 'execution': self.main}
        self.pushes = [self.trigger]
        self.workers = [self.worker]
        self.trigger_now = dict(self.trigger)
        self.queries = []
        self.failure = None
        self.job_steps = [{'name': "Resolve asset role from the request's verified predecessor",
                           'conclusion': 'failure'}]
        self.block = 'main_changed'
        self.job_name = 'request'
        self.extra_annotations = []

    def run_row(self, ident, workflow, file, event, branch, sha):
        return {'id': ident, 'run_attempt': 1, 'workflow_id': workflow, 'repository': self.repo,
                'head_repository': self.repo, 'event': event, 'head_branch': branch, 'head_sha': sha,
                'path': '.github/workflows/' + file, 'status': 'completed', 'conclusion': 'success',
                'display_title': 'PW remote ' + remote.request_name(self.ref)}

    def get(self, endpoint):
        from urllib.parse import parse_qs
        self.queries.append(endpoint)
        path, _, query = endpoint.partition('?')
        options = parse_qs(query)
        if self.failure and path == self.failure:
            raise pw.github_rest.Failure('access', 'Read permission unavailable', 403)
        if not path:
            return self.repo
        if path.startswith('git/matching-refs/'):
            ref = 'refs/' + path.removeprefix('git/matching-refs/')
            head = {self.ref: self.live, 'refs/heads/main': self.main,
                    'refs/heads/content/pw/pz-current': self.work}.get(ref)
            return [{'ref': ref, 'object': {'type': 'commit', 'sha': head}}] if head else []
        if path == 'git/commits/' + self.source:
            return {'sha': self.source, 'tree': {'sha': self.tree}, 'parents': [{'sha': self.req['main']}],
                    'message': self.prepared['commit_message']}
        if path == 'git/commits/' + self.req['main']:
            return {'sha': self.req['main'], 'tree': {'sha': self.tree}}
        if path in ('actions/workflows/work-growth.yml', 'actions/workflows/pw-remote.yml'):
            return {'id': 51 if path.endswith('work-growth.yml') else 52,
                    'path': '.github/workflows/' + path.rsplit('/', 1)[1]}
        if path in ('actions/workflows/51/runs', 'actions/workflows/52/runs'):
            rows = self.pushes if '/51/' in path else self.workers
            if '/52/' in path:
                self.assertNotIn('head_sha', options)
            elif self.live is not None or 'head_sha' in options:
                self.assertEqual(options['head_sha'], [self.source])
            page = int(options['page'][0])
            return {'total_count': len(rows), 'workflow_runs': rows[(page - 1) * 100:page * 100]}
        if path == 'actions/runs/11/attempts/1':
            return self.trigger
        if path == 'actions/runs/11':
            return self.trigger_now
        if path == 'actions/runs/12':
            return self.worker
        if path.startswith('actions/runs/12/attempts/') and path.endswith('/jobs'):
            job = {'id': 101, 'run_id': 12, 'run_attempt': self.worker['run_attempt'], 'head_sha': self.main,
                   'check_run_url': f'https://api.github.com/repos/{pw.REPO}/check-runs/101',
                   'name': self.job_name, 'steps': self.job_steps, 'conclusion': 'failure'}
            return {'total_count': 1, 'jobs': [job]}
        if path == 'check-runs/101/annotations':
            return ([{'message': remote.INVOCATION_MARKER + json.dumps(self.invocation)}] +
                    ([{'message': remote.BLOCK_MARKER + self.block}] if self.block else []) +
                    [{'message': msg} for msg in self.extra_annotations] if self.invocation else [])
        if path == 'actions/runs/12/artifacts':
            return {'total_count': 0, 'artifacts': []}
        raise AssertionError('Unexpected endpoint or mutation: ' + endpoint)

    def read(self, **hints):
        return self.status.request_status(self.ref, self.source, get=self.get, **hints)

    def test_worker_on_different_main_and_quittanced_ref(self):
        report = self.read(trigger=11, worker=12)
        self.assertEqual(report['request_ref']['state'], 'absent')
        self.assertEqual(report['state'], 'blocked_before_computation')
        self.assertEqual(report['origin']['main'], self.req['main'])
        self.assertEqual(report['current_worker']['head'], self.main)
        self.assertEqual(report['actions']['hints'], {'trigger': 'bound', 'worker': 'bound'})

    def test_design_import_closed_before_upload_without_image_packages(self):
        design = {'format': 'picross-image-design-v1', 'source_id': 'motif', 'origin': 'fixture',
                  'rights': 'fixture', 'briefing': 'Synthetic', 'working_mode': 'faithful',
                  'width': 10, 'height': 10, 'crop': [0, 0, 10, 10], 'fit': 'exact',
                  'background': '#ffffff', 'alpha_below': 1, 'mode': 'mono',
                  'palette': [{'id': 'ink', 'rgb': '#000000'}],
                  'variants': [{'id': 'raster-a', 'method': 'area', 'threshold': 128}]}
        req = dict(self.req, operation='step3', input={'motif_sha256': 'd' * 64, 'design': design,
                                                       'profile': 'line', 'label': 'Synthetic'})
        import sys
        command = [sys.executable, '-S', '-B', '-c',
                   "import json,sys; from tools.production_remote import prepare_request; "
                   "prepare_request(json.load(sys.stdin), 'execute'); assert 'PIL' not in sys.modules"]
        valid = subprocess.run(command, input=json.dumps(req), text=True, capture_output=True)
        self.assertEqual(valid.returncode, 0, valid.stderr)
        invalid = [{'variants': [{'id': 'raster-a'}]}, dict(design, foreign=True),
                   dict(design, variants=[{'id': 'raster-a'}]),
                   dict(design, variants=[dict(design['variants'][0], foreign=True)])]
        for bad in invalid:
            broken = dict(req, input=dict(req['input'], design=bad))
            with self.subTest(design=bad), patch.object(git, 'publish') as publish:
                with self.assertRaisesRegex(ValueError, 'input.design'):
                    remote.submit('.', broken, 'execute')
                publish.assert_not_called()
                with patch.object(git, 'remote_head') as live:
                    with self.assertRaisesRegex(remote.RequestBlocked, 'input.design'):
                        remote.verify_live_request('.', self.ref, self.source, self.main,
                                                   {'request': broken, 'mode': 'execute'})
                    live.assert_not_called()

    def test_request_failures_are_classified_by_actual_step(self):
        self.worker['conclusion'] = 'failure'
        for step, phase in [('Stage only requested originals and views', 'read_render'),
                            ('Deliver review originals', 'upload'),
                            ('Read back the actual uploaded archive', 'verification')]:
            self.job_steps = [{'name': step, 'conclusion': 'failure'}]
            for marker in ('main_changed', None):
                self.block = marker
                report = self.read()
                self.assertEqual(report['state'], 'delivery_failed')
                self.assertEqual(report['failure'], {'job': 'request', 'step': step, 'phase': phase})
        self.job_steps = []
        self.assertEqual(self.read()['state'], 'request_failure_unknown')
        self.job_steps = [{'name': 'Verify request and current sources', 'conclusion': 'failure'}]
        self.assertEqual(self.read()['state'], 'request_failure_unknown')
        self.block = 'main_changed'
        self.assertEqual(self.read()['state'], 'blocked_before_computation')

    def test_publication_failure_roundtrip_and_current_attempt_binding(self):
        from io import StringIO
        from tools.production_remote_basis import History
        self.job_name = 'acknowledge'
        self.job_steps = [{'name': self.status.ACK_STEP, 'conclusion': 'failure'}]
        self.block = None
        self.worker['conclusion'] = 'failure'
        message = b' ! [remote rejected] a -> b (other reason)\nAuthorization: Basic synthetic-private'
        with git.use_remote_token('synthetic-credential'), patch.object(git, 'check_push_url'), patch.object(
                git.processes, 'check_output', side_effect=[(git.REMOTE + '\n').encode(),
                subprocess.CalledProcessError(1, ['git'], stderr=message)]) as run:
            with self.assertRaises(ValueError) as caught:
                git.git('.', 'push', '--force-with-lease=' + self.ref + ':' + self.source, '--',
                        git.REMOTE, ':' + self.ref)
        self.assertEqual(run.call_count, 2)
        execution = remote.WorkerExecution('.', self.req, self.invocation)
        stream = StringIO()
        with patch('sys.stdout', stream):
            execution.record('inspect-ack', self.main)
            execution.record_failure('inspect-ack', 'execute', caught.exception)
        phase, note = [line.removeprefix('::notice::') for line in stream.getvalue().splitlines()]
        self.assertTrue(note.startswith(git.diagnostics.MARKER))
        marker = json.loads(note.removeprefix(git.diagnostics.MARKER))
        self.extra_annotations = [phase, note]
        with patch.object(History, 'request_paths', return_value=set()), patch.object(
                History, 'compatible', return_value=[]), patch.object(History, 'introduced', return_value=[]):
            report = self.read()
            self.assertEqual(report['state'], 'acknowledgment_failed')
            self.assertEqual(report['publication_diagnostic'], {
                'state': 'reported', 'job': 'acknowledge', 'step': self.status.ACK_STEP, **marker})
            self.assertEqual(marker['diagnostic'], git.diagnostics.failure(caught.exception))
            self.assertNotEqual(marker['binding']['request_digest'], self.ref.split('/')[-1])
            self.assertNotIn('synthetic-private', json.dumps(report))
            for bad in (
                    dict(marker, binding=dict(marker['binding'], worker_attempt=2)),
                    dict(marker, binding=dict(marker['binding'], commit='9' * 40)),
                    dict(marker, binding=dict(marker['binding'], request_digest='9' * 64)),
                    dict(marker, binding=dict(marker['binding'], execution='9' * 40)),
                    dict(marker, diagnostic=dict(marker['diagnostic'], raw='synthetic-private')),
                    dict(marker, diagnostic=dict(marker['diagnostic'], refs=[
                        dict(marker['diagnostic']['refs'][0], ref=self.ref.replace('pz-current', 'pz-foreign'))])),
            ):
                self.extra_annotations = [phase, git.diagnostics.MARKER + json.dumps(bad)]
                invalid = self.read()
                self.assertEqual(invalid['publication_diagnostic'], {'state': 'unverified'})
                self.assertNotIn('synthetic-private', json.dumps(invalid))
            for notes in ([note], [phase, note, note], [phase, git.diagnostics.MARKER + '{'],
                          [phase, git.diagnostics.MARKER + ' ' * 4097],
                          [phase, git.diagnostics.MARKER + '{"format":"a","format":"b"}']):
                self.extra_annotations = notes
                self.assertEqual(self.read()['publication_diagnostic'], {'state': 'unverified'})
            self.extra_annotations = [phase]
            self.assertEqual(self.read()['publication_diagnostic'], {'state': 'not_reported'})
            self.worker['run_attempt'] = 2
            self.invocation['worker_attempt'] = 2
            self.extra_annotations = [note]
            self.assertEqual(self.read()['publication_diagnostic'], {'state': 'unverified'})

    def test_recovery_worker_diagnostic_uses_bound_technical_envelope(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from tools import production_remote_resume as recovery
        from tools.production_remote_basis import History

        self.req.update(operation='step3', input={'choice': {
            'candidate': 'motif-a', 'motif_sha256': 'd' * 64, 'approved': [structured_parameters()],
            'declaration': {'actor': 'Fixture', 'statement': 'Adopt the corridor',
                            'timestamp_utc': '2026-01-01T10:00:00Z'}}})
        origin = {'format': recovery.FORMAT, 'ref': remote.prepare_request(self.req, 'execute')['ref'],
                  'commit': '9' * 40, 'main': self.req['main']}
        self.prepared = remote.prepare_request(self.req, 'execute', recovery=origin)
        self.ref = self.prepared['ref']
        self.live = self.source
        self.trigger['head_branch'] = self.trigger_now['head_branch'] = remote.request_name(self.ref)
        self.worker.update(display_title='PW remote ' + remote.request_name(self.ref), conclusion='failure')
        self.invocation['ref'] = self.ref
        self.block = None
        self.job_name = 'worker'
        self.job_steps = [{'name': reader.PUBLISH_STEP, 'conclusion': 'failure'}]
        execution = remote.WorkerExecution('.', self.req, self.invocation, recovery=origin)
        branch = 'refs/heads/content/pw/' + self.req['job']
        diagnostic = git.diagnostics.new(pw.REPO, [(branch, self.req['expected'], '8' * 40)])
        diagnostic.update(dispatch='begun', response='failure', failure='other_rejection')
        failure = ValueError('private-provider-text')
        failure.publication_diagnostic = diagnostic
        stream = StringIO()
        with redirect_stdout(stream):
            execution.record('publication', self.main)
            execution.record_failure('worker', 'execute', failure)
        phase, note = [line.removeprefix('::notice::') for line in stream.getvalue().splitlines()]
        marker = json.loads(note.removeprefix(git.diagnostics.MARKER))
        self.assertEqual(marker['binding']['format'], 'pw-remote-execution/v2')
        with (patch.object(History, 'request_paths', return_value=set()), patch.object(History, 'introduced', return_value=[]),
              patch.object(recovery, 'original'), patch.object(recovery, 'compatible', return_value=[])):
            self.extra_annotations = [phase, note]
            projection = self.read()['publication_diagnostic']
            self.assertEqual(projection, {'state': 'reported', 'job': 'worker', 'step': reader.PUBLISH_STEP, **marker})
            self.assertNotIn('private-provider-text', json.dumps(projection))
            for bad in (dict(marker['binding'], worker_attempt=2),
                        dict(marker['binding'], commit='7' * 40),
                        dict(marker['binding'], recovery=dict(origin, commit='7' * 40))):
                self.extra_annotations = [phase, git.diagnostics.MARKER + git.diagnostics.encoded(dict(marker, binding=bad))]
                self.assertEqual(self.read()['publication_diagnostic'], {'state': 'unverified'})

    def test_worker_diagnostic_requires_allowed_mutation_and_final_phase(self):
        from io import StringIO
        from tools.production_remote_basis import History

        design = {'format': 'picross-image-design-v1', 'source_id': 'motif', 'origin': 'fixture',
                  'rights': 'fixture', 'briefing': 'Synthetic', 'working_mode': 'faithful',
                  'width': 10, 'height': 10, 'crop': [0, 0, 10, 10], 'fit': 'exact',
                  'background': '#ffffff', 'alpha_below': 1, 'mode': 'mono',
                  'palette': [{'id': 'ink', 'rgb': '#000000'}],
                  'variants': [{'id': 'raster-a', 'method': 'area', 'threshold': 128}]}
        self.req.update(operation='step3', input={'motif_sha256': 'd' * 64, 'design': design,
                                                 'profile': 'line', 'label': 'Synthetic'})
        self.job_name = 'worker'
        self.job_steps = [{'name': 'Execute and acknowledge bound operation', 'conclusion': 'failure'}]
        self.block = None
        self.worker['conclusion'] = 'failure'
        diag = git.diagnostics
        branch = 'refs/heads/content/pw/' + self.req['job']
        expected, target = self.req['expected'], '8' * 40

        def bind(mode):
            self.prepared = remote.prepare_request(self.req, mode)
            self.ref = self.prepared['ref']
            self.trigger['head_branch'] = remote.request_name(self.ref)
            self.trigger_now['head_branch'] = self.trigger['head_branch']
            self.worker['display_title'] = 'PW remote ' + self.trigger['head_branch']
            self.invocation['ref'] = self.ref
            return remote.WorkerExecution('.', self.req, self.invocation)

        def diagnostic(ref, old, new):
            value = diag.new(pw.REPO, [(ref, old, new)])
            return dict(value, dispatch='begun', response='failure', failure='other_rejection')

        publish = diagnostic(branch, expected, target)
        remove = diagnostic(branch, expected, None)
        with patch.object(History, 'request_paths', return_value=set()), patch.object(
                History, 'compatible', return_value=[]), patch.object(History, 'introduced', return_value=[]):
            for mode in ('execute', 'preflight'):
                execution = bind(mode)
                stream = StringIO()
                with patch('sys.stdout', stream):
                    execution.record('publication', self.main)
                    for value in (remove, publish):
                        exc = ValueError('private-provider-text')
                        exc.publication_diagnostic = value
                        execution.record_failure('worker', mode, exc)
                phase, *notes = [line.removeprefix('::notice::') for line in stream.getvalue().splitlines()]
                self.assertEqual(len(notes), int(mode == 'execute'))
                binding = execution.last_phase['binding']
                marker = {'format': 'pw-remote-publication-failure/v1', 'action': 'worker',
                          'phase': 'publication', 'binding': binding, 'diagnostic': publish}
                note = diag.MARKER + diag.encoded(marker)
                self.extra_annotations = [phase, note]
                status = self.read()['publication_diagnostic']
                if mode == 'preflight':
                    self.assertEqual(status, {'state': 'unverified'})
                    continue
                self.assertEqual(notes, [note])
                self.assertEqual(status['state'], 'reported')
                self.extra_annotations = [phase, diag.MARKER + diag.encoded(dict(marker, diagnostic=remove))]
                self.assertEqual(self.read()['publication_diagnostic'], {'state': 'unverified'})
                stream = StringIO()
                with patch('sys.stdout', stream):
                    execution.record('acknowledgment', self.main)
                    ack = ValueError('private-provider-text')
                    ack.publication_diagnostic = diagnostic(self.ref, self.source, None)
                    execution.record_failure('worker', mode, ack)
                later, ack_note = [line.removeprefix('::notice::') for line in stream.getvalue().splitlines()]
                for annotations in ([phase, later, note], [phase, note, later], [phase, phase, note], [note, phase]):
                    with self.subTest(annotations=annotations):
                        self.extra_annotations = annotations
                        self.assertEqual(self.read()['publication_diagnostic'], {'state': 'unverified'})
                self.extra_annotations = [phase, later, ack_note]
                self.assertEqual(self.read()['publication_diagnostic']['phase'], 'acknowledgment')

                claim = diag.new(pw.REPO, [('refs/heads/' + pw.job_branch(self.req['job']), None, target)])
                claim.update(dispatch='begun', response='success', failure='readback_unconfirmed')
                claim['refs'][0].update(after=diag.observation('unreadable'),
                                        follow_up=[diag.observation('present', target)])
                claim_error = git.RefAccessDenied('private-provider-text')
                claim_error.publication_diagnostic = claim
                stream = StringIO()
                with patch('sys.stdout', stream):
                    execution.record('publication', self.main)
                    execution.record_failure('worker', mode, claim_error)
                self.extra_annotations = [line.removeprefix('::notice::') for line in stream.getvalue().splitlines()]
                status = self.read()['publication_diagnostic']
                self.assertEqual(status['state'], 'reported')
                self.assertEqual(status['diagnostic'], claim)
                self.assertNotIn('private-provider-text', json.dumps(status))

    def test_publication_diagnostic_requires_bound_pair_for_final_operations(self):
        job = self.req['job']
        diag = git.diagnostics
        stage = dict(action='worker', mode='execute', phase='publication')
        work = ('refs/heads/content/pw/' + job, self.req['expected'], '8' * 40)
        product = ('refs/heads/content/integrate-' + job, None, '9' * 40)
        for op, previous in (('step5', None), ('recover-step5', '7' * 40)):
            req = dict(self.req, operation=op, input={'product': previous})
            pair = diag.new(pw.REPO, [work, (product[0], previous, product[2])])
            self.assertTrue(diag.for_request(pair, req, self.invocation, **stage))
            for specs in ([work], [product], [work, (product[0], '6' * 40, product[2])]):
                value = diag.new(pw.REPO, specs)
                self.assertTrue(diag.valid(value))
                self.assertFalse(diag.for_request(value, req, self.invocation, **stage))
            self.assertFalse(diag.for_request(pair, req, self.invocation, **dict(stage, mode='preflight')))
            self.assertFalse(diag.for_request(pair, req, self.invocation, **dict(stage, phase='acknowledgment')))

    def test_artifact_discovery_is_not_reader_readiness(self):
        req = dict(self.req, operation='step4', input={'prepare': ['background-a']},
                   delivery=[{'role': 'prepared', 'candidate': 'background-a'}])
        successor = {'work': 'f' * 40, 'record_sha256': '1' * 64}
        trigger = self.status.glance(self.trigger)
        worker = dict(self.status.glance(self.worker), head=req['main'], trigger=trigger,
                      current_trigger=trigger, invocation=dict(self.invocation, execution=req['main']),
                      block=None, jobs={'result': {'conclusion': 'success', 'steps': [
                          {'name': self.status.VERIFY_STEP, 'conclusion': 'success'}]},
                          'acknowledge': {'conclusion': 'success', 'steps': [
                              {'name': self.status.ACK_STEP, 'conclusion': 'success'}]}})
        now = datetime.now(timezone.utc)
        context = delivery.context(req, self.source, worker['id'], worker['attempt'],
                                   trigger['id'], trigger['attempt'], successor)
        artifact = {'id': 42, 'name': delivery.artifact_name(context), 'expired': False,
                    'workflow_run': {'id': worker['id'], 'head_sha': req['main'], 'head_branch': 'main',
                                     'repository_id': self.repo['id'], 'head_repository_id': self.repo['id']},
                    'created_at': (now - timedelta(minutes=1)).isoformat(),
                    'expires_at': (now + timedelta(hours=1)).isoformat(),
                    'digest': 'sha256:' + 'a' * 64, 'size_in_bytes': 123}
        def get(endpoint):
            if endpoint.startswith('actions/runs/12/artifacts?'):
                return {'total_count': 1, 'artifacts': [artifact]}
            if endpoint == 'actions/artifacts/42':
                return artifact
            raise AssertionError('Unexpected endpoint or mutation: ' + endpoint)

        def evaluate(*, status='completed', conclusion='success', ack='absent', publisher='clear',
                     verify=True, ack_step=True, ack_failure=False, artifact_unknown=False):
            current_worker = deepcopy(worker)
            current_worker.update(status=status, conclusion=conclusion)
            if not verify:
                current_worker['jobs']['result']['steps'][0]['conclusion'] = 'failure'
                current_worker['jobs']['result']['conclusion'] = 'failure'
            if not ack_step:
                current_worker['jobs']['acknowledge']['steps'] = []
            if ack_failure:
                current_worker['jobs']['acknowledge']['conclusion'] = 'failure'
                current_worker['jobs']['acknowledge']['steps'][0]['conclusion'] = 'failure'
            def observe(endpoint):
                if artifact_unknown:
                    raise pw.github_rest.Failure('access', 'Artifact metadata unavailable', 403)
                return get(endpoint)
            found = {'workers': [current_worker], 'pushes': [trigger], 'unverified_workers': []}
            report = {'validation': {'state': 'valid'}, 'request_ref': {'state': ack},
                      'publication': {'state': 'published', 'publisher': publisher, 'result': successor}}
            report['state'] = self.status.progress(found, report, observe, req, self.source, 'execute')
            return report

        with patch.object(self.status, 'confirm_delivery_sources') as confirm:
            for opts, expected in [
                ({'status': 'in_progress', 'conclusion': None}, 'worker_running'),
                ({'conclusion': 'failure', 'verify': False}, 'delivery_failed'),
                ({'conclusion': 'failure'}, 'worker_failed'),
                ({'conclusion': 'failure', 'ack_failure': True}, 'acknowledgment_failed'),
                ({'ack': 'present'}, 'acknowledgment_open'),
                ({'ack_step': False}, 'delivery_open'),
                ({'publisher': 'unknown'}, 'publisher_unknown'),
            ]:
                with self.subTest(opts=opts):
                    report = evaluate(**opts)
                    self.assertEqual(report['state'], expected)
                    self.assertEqual(report['delivery']['state'], 'found')
                    self.assertNotIn('original reader', self.status.next_step(report))
            for opts, expected_field, expected_value in [
                ({'conclusion': 'failure', 'verify': False}, 'verification', 'failed'),
                ({'conclusion': 'failure', 'ack_failure': True}, 'acknowledgment', 'failed'),
                ({'ack': 'present'}, 'acknowledgment', 'open'),
                ({'ack_step': False}, 'acknowledgment', 'unconfirmed'),
            ]:
                report = evaluate(**opts)
                self.assertEqual(report['delivery'][expected_field], expected_value)
            report = evaluate(artifact_unknown=True)
            self.assertEqual(report['state'], 'delivery_binding_unknown')
            self.assertNotIn('Inspect', self.status.next_step(report))
            self.assertNotIn('Inspect', self.status.next_step(evaluate(ack_step=False)))
            confirm.assert_not_called()
            confirm.side_effect = ValueError('Different source')
            report = evaluate()
            self.assertEqual(report['state'], 'delivery_binding_unknown')
            self.assertEqual(report['delivery']['state'], 'found')
            confirm.side_effect = None
            report = evaluate()
            self.assertEqual(report['state'], 'completed')
            self.assertEqual(report['delivery']['state'], 'available')
            self.assertIn('original reader', self.status.next_step(report))

    def test_reader_source_readbacks_refuse_changed_main_work_ack_and_attempt(self):
        raw = b'synthetic record'
        req = dict(self.req, record_sha256=io.checksum(raw))
        self.main = req['main']
        self.work = req['expected']
        self.worker['head_sha'] = self.main
        worker = dict(self.status.glance(self.worker), current_trigger=self.status.glance(self.trigger))
        report = {'publication': {'state': 'predecessor', 'work': self.work,
                                  'record': {'sha256': req['record_sha256']}},
                  'request_ref': {'ref': self.ref}}
        record = {'test_only': False}
        with patch.object(pw, 'remote_record', return_value=raw), \
                patch.object(pw, 'bound_record', return_value=record), \
                patch.object(self.status, 'release_evidence') as release, \
                patch.object(delivery, 'sources') as sources:
            self.status.confirm_delivery_sources(self.get, req, report, worker)
            release.assert_called_once_with(self.get, req, record)
            sources.assert_called_once_with(req, record)
            for attr, changed in [('main', 'e' * 40), ('work', 'f' * 40), ('live', self.source)]:
                with self.subTest(binding=attr):
                    previous = getattr(self, attr)
                    try:
                        setattr(self, attr, changed)
                        with self.assertRaisesRegex(ValueError, 'Stale main, work or acknowledgment'):
                            self.status.confirm_delivery_sources(self.get, req, report, worker)
                    finally:
                        setattr(self, attr, previous)
            self.worker['run_attempt'] += 1
            with self.assertRaisesRegex(ValueError, 'Current run changed'):
                self.status.confirm_delivery_sources(self.get, req, report, worker)
            self.worker['run_attempt'] -= 1
            release.side_effect = ValueError('Different release')
            with self.assertRaisesRegex(ValueError, 'Different release'):
                self.status.confirm_delivery_sources(self.get, req, report, worker)

    def test_delayed_pagination_foreign_candidate_and_attempt(self):
        self.pushes = []
        self.workers = []
        self.assertEqual(self.read()['state'], 'trigger_not_visible')
        self.pushes = [self.trigger]
        self.assertEqual(self.read()['state'], 'worker_not_visible')
        rows = [dict(self.worker, id=i+200, display_title='PW remote ' + self.ref + '-other') for i in range(100)]
        self.workers = rows + [dict(self.worker, id=28, event='push'), dict(self.worker, id=29, workflow_id=53),
                               dict(self.worker, id=31, repository={**self.repo, 'id': 123}), self.worker]
        self.assertEqual(self.read()['current_worker']['id'], 12)
        self.assertTrue(any('/52/runs?' in row and 'page=2' in row for row in self.queries))
        self.assertEqual(self.read(worker=11)['actions']['hints']['worker'], 'unmatched')
        self.trigger_now['run_attempt'] = 2
        self.assertEqual(self.read()['state'], 'superseded_attempt')
        self.worker['run_attempt'] = 2
        self.invocation = None
        self.assertEqual(self.read()['state'], 'unverified_worker')

    def test_ambiguous_pushes_and_incomplete_access(self):
        self.pushes.append(dict(self.trigger, id=13))
        self.assertEqual(self.read()['state'], 'ambiguous')
        self.failure = 'actions/workflows/52/runs'
        report = self.read()
        self.assertEqual((report['state'], report['issue']['kind']), ('unknown', 'access'))

    def test_old_invalid_input_keeps_origin_and_does_not_execute(self):
        self.req.update(operation='step3', input={'choice': {'candidate': 'motif', 'motif_sha256': 'a' * 64,
                         'approved': [{}], 'declaration': {'actor': 'Test', 'statement': 'Choose motif',
                                                          'timestamp_utc': '2026-12-04T00:00:00Z'}}})
        name, message = remote.encode_envelope({'mode': 'execute', 'request': self.req})
        self.ref = 'refs/heads/' + name
        self.prepared['commit_message'] = message
        self.pushes.clear()
        self.workers.clear()
        report = self.read()
        self.assertEqual(report['origin']['main'], self.req['main'])
        self.assertEqual(report['validation']['state'], 'invalid')
        self.assertIn('input.choice.approved[0]', report['validation']['message'])
        with patch.object(git, 'publish') as publish, self.assertRaisesRegex(ValueError, 'choice.approved'):
            remote.submit('.', self.req, 'execute')
        publish.assert_not_called()
        with patch.object(pw, 'api', side_effect=self.get), patch.object(git, 'remote_head') as live:
            with self.assertRaisesRegex(remote.RequestBlocked, 'input.choice.approved'):
                remote.verify_request('.', name, self.source, self.req['main'])
        live.assert_not_called()

    def test_read_only_prepublication_states(self):
        def read(**kwargs):
            return self.status.diagnose_request(self.req, 'execute', get=self.get, **kwargs)
        report = read()
        self.assertIsNone(report['request_commit'])
        self.assertEqual(report['submission'], 'ref_absent')
        self.assertEqual(read(commit=self.source)['submission'], 'commit_without_ref')
        self.live = self.source
        self.assertEqual(read()['submission'], 'matching_request')
        self.live = self.main
        self.assertEqual(read(commit=self.source)['state'], 'different_binding')
        self.live = None
        self.failure = 'git/matching-refs/' + self.ref.removeprefix('refs/')
        self.assertEqual(read()['issue']['kind'], 'access')

    def test_observed_external_block_is_separate_from_ref_absence(self):
        observation = {'class': 'platform_blocked', 'last_confirmed_phase': 'preparation', 'operation': 'commit_create',
                       'message': 'The platform explicitly blocked this call.', 'observed_at': None,
                       'http_status': None, 'error_code': None, 'request_id': None,
                       'unpublished_approvals': ['motif', 'parameters']}
        args = (self.req, 'execute')
        with patch.object(git, 'publish') as publish, patch.object(remote, 'run') as execute:
            report = self.status.diagnose_request(*args, observation=observation, get=self.get)
            self.assertEqual(report['observation'], observation)
            self.assertEqual(report['submission'], 'ref_absent')
            self.assertIsNone(report['request_commit'])
            self.assertTrue(report['next'].startswith('Stop'))
            for kind in ('transport', 'provider', 'unknown'):
                report = self.status.diagnose_request(*args, observation={**observation, 'class': kind}, get=self.get)
                self.assertEqual(report['observation']['class'], kind)
                self.assertFalse(report['next'].startswith('Stop'))
            publish.assert_not_called()
            execute.assert_not_called()


class ConnectorEnvelopeDocTests(unittest.TestCase):
    """The stdlib envelope in PW_REMOTE must stay byte-identical to prepare_request."""

    def test_documented_envelope_matches_prepare_request(self):
        doc = (Path(__file__).resolve().parents[1] / 'docs/tools/PW_REMOTE.md').read_text(encoding='utf-8')
        blocks = [b for b in re.findall(r'```python\n(.*?)```', doc, re.S) if 'def envelope' in b]
        self.assertEqual(len(blocks), 1)
        scope = {}
        exec(compile('\n'.join(line[3:] if line.startswith('   ') else line for line in blocks[0].splitlines()),
                     'PW_REMOTE envelope', 'exec'), scope)
        req = {'format': 'pw-remote-v2', 'repository': 'venomenon328/picross', 'operation': 'inspect',
               'job': 'pz-beispiel', 'expected': 'a' * 40, 'record_sha256': 'b' * 64, 'tools': 'c' * 40,
               'main': 'c' * 40, 'input': {'items': [{'candidate': 'motif-a', 'role': 'motif'}]}}
        for mode in ('preflight', 'execute'):
            with self.subTest(mode=mode):
                prepared = remote.prepare_request(req, mode)
                self.assertEqual(scope['envelope'](req, mode), (prepared['ref'], prepared['commit_message']))
