"""Small current-result lifecycles. No history files or real puzzle fixtures."""
from copy import deepcopy
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tests.puzzle_production.current_fixtures import brief_job, checkout, make, json_file
from tools.puzzle_production import current_authoring as current, current_content as content, catalog_io as io
from tools.puzzle_production import authoring_builder, catalog_integration, integration_input
from tools.puzzle_production import current_qualification as qualification
from tools.production_workspace import presentation, projector
from tools.production_workspace.sources import LocalSource
from tools import work_refs
from tools.puzzle_production.contract import InvalidInput


def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.PIPE).decode().strip()


def commit(root,message):
    git(root,'add','content','game');git(root,'commit','-qm',message);return git(root,'rev-parse','HEAD')


def judgment(criteria):
    return {k:{'result':'erfüllt','accepted':False,'reason':'Synthetic checked criterion',
               'method':'Synthetic fixture inspection','actor':'Synthetic test','timestamp_utc':'2026-11-17T00:00:00Z'} for k in criteria}


def with_info(job):
    job = current.upgrade(job)
    job['info'] = current.notes.empty(job)
    job['info'] = current.notes.suggest(job, dict(kind='fiction', text='Die Wolkenmaus baut Nester aus Nebel.',
                                                 sources=[], exception='Kurzes synthetisches Beispiel.'))
    return job


def decide(job,scope):
    if scope == 'reveal' and 'info' in job:
        job['info'] = current.notes.suggest(job, job['info']['draft'])
    job['decisions']=[d for d in job['decisions'] if d['scope']!=scope]
    job['decisions'].append({'scope':scope,'binding':current.binding(job,scope),'actor':'Synthetic test',
                             'timestamp_utc':'2026-11-17T00:00:00Z','statement':current.notes.CONSENT if scope == 'final' and 'info' in job
                             else 'Synthetic actual '+scope+' decision'})


class NewDraftPolicyTests(unittest.TestCase):
    def test_default_and_fixture_roles(self):
        from tests.puzzle_production.current_fixtures import brief_job
        empty = current.upgrade(brief_job('pz-current', 'a' * 40))
        external = current.new_draft(empty)
        self.assertEqual(external['asset_origin'], work_refs.external_assets().binding())
        with (patch.object(work_refs, 'FIXTURE', True), patch.object(work_refs, 'EXTERNAL_ASSETS', None),
              patch.object(work_refs, 'external_assets') as asset):
            self.assertEqual(current.new_draft(empty), empty)
            asset.assert_not_called()
        with patch.object(work_refs, 'EXTERNAL_NEW_JOBS', False):
            self.assertEqual(current.new_draft(empty), empty)


def fixed_plan(report, key, output, matrix, edits, *, crop=None, point=(0, 0), feature='beak'):
    from tools.puzzle_production import raster_offers as offers
    source = report['fixed_sources'][key]
    cells = [[False]*len(line) for line in matrix]
    x, y = point
    cells[y][x] = True
    mapping = [dict(feature=feature, cells=[[x, y]])]
    plan = dict(source=source, output=output, label='Wing', rationale='Refine wing or remove empty margin',
                cells=cells, mask_sha256=offers.mask_hash(source, cells, mapping), feature_cells=mapping,
                profile='line', crop=crop or [0, 0, len(matrix[0]), len(matrix)], max_changes=len(edits),
                edits=[dict(x=x, y=y, before=matrix[y][x], after=1-matrix[y][x]) for x, y in edits])
    if crop:
        plan['protection'] = OfferIntakeTests.owner('Protect these cells during the requested crop')
    return plan


def repair_plan(report, key, matrix, output='wing'):
    plan = fixed_plan(report, key, output, matrix, [])
    for field in ('max_changes', 'edits', 'crop'):
        del plan[field]
    return dict(plan, hypothesis='Close an open crossing near the left wing', extra_changes_reason=None,
                config=dict(max_changes=2, max_steps=512, max_candidates=64, search_seconds=30,
                            search_lines=100000, final_seconds=60, final_lines=100000, seed=7,
                            order='seeded-frontier-v1', operators=['single-cell']))


def retry_direct():
    from tools import production_internal as core
    order, prior, root, response = json.load(sys.stdin)
    with patch.object(core.ops.inputs, '_certify_direct', side_effect=AssertionError('repeated direct')):
        result = core.run(order, current.encoded(prior), Path(root), synthetic=True, response=response)
    print(json.dumps(result))


def crash_offer_install(root, order, point):
    import os
    # The child bypasses Python cleanup immediately after the real no-replace move.
    # Keep its staging files within the parent fixture's cleanup scope.
    env = dict(os.environ, TEMP=str(root.parent), TMP=str(root.parent), TMPDIR=str(root.parent))
    child = 'from tests.puzzle_production.test_current_authoring import install_and_exit; install_and_exit()'
    result = subprocess.run([sys.executable, '-c', child, str(root), point],
                            input=json.dumps(order), text=True, env=env, cwd=Path(__file__).resolve().parents[2],
                            timeout=120)
    if result.returncode != 73:
        raise AssertionError(f'Expected process exit at {point} installation, got {result.returncode}')


def install_and_exit():
    import os
    from subprocess import TimeoutExpired
    from tools import production_offer as offer
    from tools.puzzle_production import catalog_publication, current_tools

    root = Path(sys.argv[1])
    point = sys.argv[2]
    order = json.load(sys.stdin)
    raw = (root / current.path(order['puzzle_id'])).read_bytes()
    publish = catalog_publication.rename
    certify = current_tools.raster

    def interrupt(stage, target, *, replace):
        publish(stage, target, replace=replace)
        if target.is_relative_to(root / 'content/authoring'):
            installed = 'journal' if target.name == '.current-operation.json' else 'payload'
            if installed != point:
                raise AssertionError(installed)
            os._exit(73)

    def mixed(*args, **kwargs):
        if point != 'journal':
            raise AssertionError('regenerated direct')
        if attempt.call_count == 2:
            raise TimeoutExpired('proof', 1)
        return certify(*args, **kwargs)

    with patch.object(catalog_publication, 'rename', interrupt), patch.object(current_tools, 'raster', side_effect=mixed) as attempt:
        if order['source']['published_sha256']:
            published, get = OfferIntakeTests().transport(raw, root)
            offer.worker(order, offer.request(order, synthetic=True), published, root, transport=get, synthetic=True)
        else:
            offer.local(order, raw, root, synthetic=True)


def check_offer_recovery(case, root, prepare, execute):
    from subprocess import TimeoutExpired
    from uuid import uuid4
    from tools import production_offer as offer
    from tools.puzzle_production import current_tools

    def stop(point):
        def interrupt(name):
            if name == point:
                raise InterruptedError
        return patch.object(current, 'checkpoint', interrupt)

    def foreign(call):
        order, *args = call
        other_id = dict(order, request_id=str(uuid4()))
        other_input = deepcopy(order)
        other_input['input']['direct']['drafts'][0]['id'] = 'another'
        for changed in (other_id, other_input):
            if len(args) == 1:
                yield changed, *args
            else:
                yield changed, offer.request(changed, synthetic=True), *args[1:]
        if order['source']['published_sha256']:
            # Same hydrated record, independently pinned release bytes.
            published = args[1] + b'\n'
            source = dict(order['source'], published_sha256=io.checksum(published))
            changed = dict(order, source=source)
            yield changed, offer.request(changed, synthetic=True), published, args[2]

    data = case.direct_input(root)
    call = prepare(direct=data)
    journal = (root / case.path).parent.parent / '.current-operation.json'
    crash_offer_install(root, call[0], 'journal')
    original = json.loads(io.read(root, journal.relative_to(root).as_posix(), 20 * current.LIMIT))
    case.assertEqual(len(original['recovery']['receipt']['details']['direct']), 2)
    for ref in original['writes']:
        case.assertFalse((root / ref['file']).exists())
    with patch.object(offer.inputs, '_certify_direct', side_effect=AssertionError('regenerated direct')):
        with stop('journal'), case.assertRaises(InterruptedError):
            execute(*call)
        for other in foreign(call):
            with case.assertRaises(ValueError):
                execute(*other)
        crash_offer_install(root, call[0], 'payload')
        installed = [ref for ref in original['writes'] if (root / ref['file']).exists()]
        case.assertEqual(len(installed), 1)
        ref, = installed
        payload = io.read(root, ref['file'], ref['bytes'])
        case.assertEqual(io.checksum(payload), ref['sha256'])
        case.assertFalse(list(root.rglob('.current-payload-*')))
        target = root / ref['file']
        with case.assertRaises(FileExistsError):
            current._create(root, ref['file'], b'foreign')
        case.assertEqual(target.read_bytes(), payload)
        target.write_bytes(b'foreign')
        with case.assertRaises(ValueError):
            execute(*call)
        case.assertEqual(target.read_bytes(), b'foreign')
        target.write_bytes(payload)
        for point in ('files', 'record'):
            with stop(point), case.assertRaises(InterruptedError):
                execute(*call)
            case.assertEqual(json.loads(journal.read_bytes()), original)
        result = execute(*call)
        case.assertFalse(journal.exists())
        case.assertEqual(result['used']['raster_candidates'], 2)
        case.assertEqual(set(result['candidates']), {'d1'})
        case.assertIn('timed out', result['direct'][1]['error'])
        case.assertEqual((root / case.path).read_bytes(), current.encoded(original['after']))
        case.assertEqual(execute(*call), dict(result, status='reused'))

    # Distinct failed drafts have the same builder delta. Neither the UUID
    # nor the input alone suffices to admit a retry.
    data['drafts'] = data['drafts'][1:]
    failed = prepare(direct=data)
    with patch.object(current_tools, 'raster', side_effect=TimeoutExpired('proof', 1)):
        with stop('journal'), case.assertRaises(InterruptedError):
            execute(*failed)
    with patch.object(offer.inputs, '_certify_direct', side_effect=AssertionError('unexpected certification')):
        for pending in (True, False):
            before = (root / case.path).read_bytes()
            saved = journal.read_bytes() if pending else None
            for other in foreign(failed):
                with case.assertRaises(ValueError):
                    execute(*other)
                case.assertEqual((root / case.path).read_bytes(), before)
                case.assertEqual(journal.read_bytes() if journal.exists() else None, saved)
            result = execute(*failed)
            case.assertEqual(result['used']['raster_candidates'], 3)
            case.assertEqual(set(result['candidates']), {'d1'})
            case.assertFalse(journal.exists())


class OfferIntakeTests(unittest.TestCase):
    def setUp(self):
        from tools.production_workspace import inbox_contract, inbox_writer
        from tools.puzzle_production import raster_offers
        self.contract, self.build, self.offers = inbox_contract, inbox_writer.build_offer, raster_offers
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.cleanup_stage, temp)
        self.stage = Path(temp.name)
        self.path = current.path('pz-current')
        self.pixels = {}
        self.initial = self.order(None, brief='A bird', title='Bird', category_id='test',
                                  limits=dict(raster_candidates=20, repair_rounds=5, image_corrections=4),
                                  images=[self.image('red', 'red'), self.image('blue', 'blue')])

    @staticmethod
    def cleanup_stage(temp):
        # A Git subprocess can briefly hold the checkout directory on Windows.
        from time import sleep
        for attempt in range(10):
            try:
                temp.cleanup()
                return
            except PermissionError as exc:
                if getattr(exc, 'winerror', None) != 32 or attempt == 9:
                    raise
                sleep(0.1)

    def order(self, raw, **inputs):
        from uuid import uuid4
        return dict(request_id=str(uuid4()), phase='reveal' if raw is None else 'motif',
                    puzzle_id='pz-current', raster_flow=current.OFFER_FLOW, test_only=True,
                    source=dict(main_commit=getattr(self, 'base_commit', 'a' * 40),
                                record_sha256=io.checksum(raw), published_sha256=None), **inputs)

    def image(self, key, color, job=None, slot=None, *, target=None, jpeg=False, notch=False, diagonal=False, pattern=None):
        from PIL import Image, ImageDraw
        from tools.production_remote_inspect import motif_raster
        png = Image.new('RGBA', (80, 80))
        ImageDraw.Draw(png).rectangle((10, 10, 60, 65), fill=color)
        if pattern:
            png = Image.new('RGBA', (80, 80))
            for y, row in enumerate(pattern):
                for x, value in enumerate(row):
                    if value:
                        ImageDraw.Draw(png).rectangle((10*x, 10*y, 10*x+9, 10*y+9), fill=color)
        if diagonal:
            png = Image.new('RGBA', (80, 80))
            for i in range(0, 80, 10):
                ImageDraw.Draw(png).rectangle((i, i, i+9, i+9), fill=color)
        if key == 'C':
            ImageDraw.Draw(png).rectangle((10, 48, 60, 65), fill=(0, 0, 0, 0))
        if notch:
            ImageDraw.Draw(png).rectangle((35, 10, 60, 33), fill=(0, 0, 0, 0))
        if jpeg:
            png.convert('RGB').save(self.stage / (key + '.png'), format='JPEG')
        else:
            png.save(self.stage / (key + '.png'))
        raw = self.pixels[key] = (self.stage / (key + '.png')).read_bytes()
        role = 'motif' if slot else 'reveal'
        asset = dict(id=key, label=key, role=role, file=content.ref(target or 'content/authoring/pz-current/data/'+key+'.png', raw),
                     review=judgment(current.CRITERIA[role]),
                     rights=dict(author='Test', usage_basis='Synthetic', source='Test', changes='None'))
        item = dict(asset=asset, findings=[])
        if slot:
            preview = motif_raster(raw, job['parameters']['approved'][0])
            item.update(slot=slot, binding=self.offers.template_binding(job, asset, 1),
                        preview_sha256=io.checksum(preview))
        return item

    def choice(self, raw):
        mandate = dict(step=2, revision=1, fixed=dict(mode='mono', protected_features=['beak']),
                       open=['width', 'height', 'foreground_colors', 'methods', 'source_crop', 'cell_edits'])
        decision = dict(scope='reveal', actor='Test owner', timestamp_utc='2026-12-26T08:00:00Z',
                        statement='Blue bird, proceed with step 2 using the bound constraints',
                        binding=self.offers.reveal_binding(json.loads(raw), 'blue', mandate))
        return self.order(raw, choice=dict(id='blue', commission=mandate, decision=decision))

    def values(self):
        return dict(width=dict(kind='approximate', target=12, minimum=8, maximum=15),
                    height=dict(kind='open', target=None, minimum=None, maximum=None),
                    foreground_colors=dict(kind='exact', target=1, minimum=None, maximum=None),
                    methods=['area'], source_crop=None, cell_edits=True)

    def local(self, root, order, raw=None):
        files = {i['asset']['id']: i['asset']['id']+'.png' for i in order.get('images', [])}
        return self.build(order, self.stage, root, synthetic=True, predecessor=raw, local=files,
                          values=self.values() if 'choice' in order else None)

    def delivery(self, order, raw):
        from uuid import uuid4
        from tools.puzzle_production.contract import digest
        key = str(uuid4())
        files = []
        for i, item in enumerate(reversed(order.get('images', [])), 1):
            ref = item['asset']['file']
            name = f'{key}--{i}.png'
            (self.stage/name).write_bytes(self.pixels[item['asset']['id']])
            files.append(dict(path=ref['file'], source=name, bytes=ref['bytes'], sha256=ref['sha256']))
        request = self.contract.offer_request(order, json.loads(raw) if raw else None, files, synthetic=True,
                                              values=self.values() if 'choice' in order else None)
        return dict(format=self.contract.FORMAT, repository=self.contract.REPOSITORY, delivery_id=key,
                    order_sha256=digest(order), request=request,
                    **{k: order[k] for k in ('request_id', 'source', 'phase', 'puzzle_id')})

    def receive(self, root, order, raw, delivery):
        return self.build(order, self.stage, root, synthetic=True, predecessor=raw,
                          delivery=(current.encoded(delivery), delivery['delivery_id']+'.json'))

    def transport(self, raw, root=None):
        from tools.puzzle_production import work_assets
        job = json.loads(raw)
        origin = job.pop('asset_origin', None)
        if origin:
            job.update(format=current.findings.PUBLISHED_V5, work_release=dict(id=42, **origin))
        else:
            job.update(format=current.findings.PUBLISHED, work_release=dict(id=42, anchor='a'*40))
        assets, data = [], {}
        images = {a['file']['file']: self.pixels[a['id']] for a in job['assets'] if root is None}
        for i, ref in enumerate(current.references(job), 1):
            ref['asset'] = dict(job='pz-current', repository=origin['repository'] if origin else work_assets.REPOSITORY, release_id=42, asset_id=i)
            name = 'original-' + ref['sha256']
            assets.append(dict(id=i, name=name, size=ref['bytes'], state='uploaded'))
            data[name] = data[str(i)] = images[ref['file']] if root is None else (root/ref['file']).read_bytes()

        def get(path, limit, *, binary=False, origin=None):
            if binary:
                return data[path.split('/')[-1]]
            if origin and not path:
                return current.encoded(dict(full_name=origin.repository, id=origin.repository_id))
            if origin and path.startswith('/git/ref'):
                return current.encoded(dict(ref='refs/tags/work-prod-pz-current', object=dict(type='commit', sha=origin.anchor)))
            return current.encoded(dict(id=42, target_commitish=origin.anchor if origin else None, tag_name='work-prod-pz-current', prerelease=True, draft=False, assets=assets))

        if root is not None:
            return current.encoded(job), get
        self.enterContext(patch.object(work_assets, 'get', get))
        return current.encoded(job)

    def root(self, name):
        root = checkout(self.stage/name)
        git(root, 'init', '-q', '-b', 'main')
        git(root, 'config', 'user.email', 'test@example.invalid')
        git(root, 'config', 'user.name', 'Synthetic test')
        git(root, 'config', 'core.autocrlf', 'false')
        commit(root, 'base')
        return root

    def start_offer(self, root, *, limit=20):
        self.initial['limits']['raster_candidates'] = limit
        self.local(root, self.initial)
        raw = (root/self.path).read_bytes()
        self.local(root, self.choice(raw), raw)

    def templates(self, root):
        raw = (root/self.path).read_bytes()
        job = json.loads(raw)
        images = [self.image(slot, 'black', job, slot, notch=slot == 'B') for slot in 'AB']
        self.local(root, self.order(raw, images=images), raw)

    def operation(self, root, **data):
        raw = (root/self.path).read_bytes()
        order = self.order(raw, input=data)
        del order['phase']
        return order, raw

    def execute_offer(self, root, **data):
        from tools import production_offer
        return production_offer.local(*self.operation(root, **data), root, synthetic=True)

    def direct_input(self, root):
        palette = [dict(id='ink', rgb='#202020')]
        design = self.execute_offer(root, design=dict(palette=palette))
        self.assertEqual(set(design), {'reveal', 'original', 'corridor', 'palette', 'context'})
        self.assertEqual(design['original'], self.pixels['blue'])
        drafts = [dict(id=key, label=key, cells=[[int(x <= y or x == 7) for x in range(8)] for y in range(h)],
                       protected=[dict(feature='beak', x=0, y=0, value=1)]) for key, h in [('d1', 6), ('d2', 7)]]
        return dict(context=design['context'], palette=palette, reveal_sha256=design['reveal']['sha256'], drafts=drafts)

    def sweep_input(self, root, slot, count=3):
        job = json.loads((root/self.path).read_bytes())
        asset = current.findings.subjects(job)[job['offer']['pair']['AB'.index(slot)]]
        template = self.template(slot)
        return dict(slot=slot, candidate=asset['id'], **asset['template'], motif_sha256=asset['file']['sha256'],
                    template=template, count=count)

    @staticmethod
    def template(slot):
        return dict(source_id='bird-' + slot.lower(), origin='synthetic', rights='synthetic', briefing='test',
                        working_mode='faithful', background='#ffffff', alpha_below=128,
                        palette=[dict(id='ink', rgb='#202020')])

    def internal_order(self, root, limit=20):
        self.base_commit = self.initial['source']['main_commit'] = git(root, 'rev-parse', 'HEAD')
        self.initial['editorial'] = dict(kind='fiction', text='Ein blauer Vogel träumt vom Fliegen.',
                                         sources=[], exception='Kurzer synthetischer Testtext.')
        self.start_offer(root, limit=limit)
        self.execute_offer(root, direct=self.direct_input(root))
        raw = (root/self.path).read_bytes()
        images = [self.image(k, 'black', json.loads(raw), k, notch=k == 'B') for k in 'AB']
        order = self.order(raw, images=images, templates={k: self.template(k) for k in 'AB'},
                           extra=[], image_corrections=0)
        del order['phase']
        return order, raw, {k: self.pixels[k] for k in 'AB'}

    def test_internal_shortfall(self):
        from tools import production_internal as core
        for limit in (5, 6, 7):
            root = self.root(f'budget-{limit}')
            order, raw, png = self.internal_order(root, limit)
            def run(report=None, **data):
                return core.run(order, raw, root, synthetic=True, originals=png,
                                response=dict(at=report['record_sha256'], input=data) if report else None)
            sheet = run()
            sc = self.screening(sheet)
            for verdict in sc['verdicts']:
                if limit == 6 or verdict['candidate'] == 'sweep_b-2':
                    verdict['outcome'] = 'Verwerfen'
            result = run(sheet, screening=sc)
            if limit == 6:
                self.assertEqual(result['need'], 'exhausted')
                self.assertFalse(result['actions'])
                self.assertFalse(result['offer']['subset_binding'])
                continue
            ids = ['d1', 'd2', 'sweep_a-1', 'sweep_a-2', 'sweep_b-1']
            if limit == 7:
                self.assertEqual(result['pending'], ['sweep_b-3'])
                self.assertEqual(result['used']['raster_candidates'], limit)
                with patch('tools.production_offer._sweep', side_effect=AssertionError):
                    self.assertEqual(run(sheet, screening=sc), result)
                result = run(result, screening=self.screening(result))
                ids.append('sweep_b-3')
            result = run(result, shortlist=ids)
            if limit == 5:
                self.assertEqual(result['need'], 'accept_subset')
                self.assertEqual(result['offer']['missing'], dict(direct=0, A=0, B=1))
                consent = dict(shortlist=ids, subset_binding=result['offer']['subset_binding'],
                               declaration=self.owner('Accept the displayed five'))
                with self.assertRaises(ValueError):
                    run(result, accept_subset=dict(consent, shortlist=ids[::-1]))
                result = run(result, accept_subset=consent)
                self.assertTrue(result['offer']['subset_accepted'])
            self.assertEqual(result['valid'], ids)
            self.assertEqual(result['need'], 'ready')
            self.assertEqual(result['used']['raster_candidates'], limit)

    def test_internal_failed_direct_continuation(self):
        from tools import production_internal as core

        for limit in (7, 8, 9):
            with self.subTest(limit=limit):
                root = self.root(f'direct-retry-{limit}')
                order, raw, png = self.internal_order(root, limit)
                record = root / self.path

                def run(at, **data):
                    return core.run(order, raw, root, synthetic=True, response=dict(at=at, input=data))

                sheet = core.run(order, raw, root, synthetic=True, originals=png)
                ratings = self.screening(sheet)
                next(v for v in ratings['verdicts'] if v['candidate'] == 'd2')['outcome'] = 'Verwerfen'
                screened = run(sheet['record_sha256'], screening=ratings)
                ids = ['d1', 'sweep_a-1', 'sweep_a-2', 'sweep_b-1', 'sweep_b-2']
                short = run(screened['record_sha256'], shortlist=ids)
                self.assertEqual(short['need'], 'direct')
                before = json.loads(record.read_bytes())
                attempt = self.direct_input(root)
                duplicate = dict(attempt['drafts'][0], id='copy')
                attempt['drafts'] = [duplicate]
                pin = short['record_sha256']
                if limit == 8:
                    occupied = dict(attempt, drafts=[dict(duplicate, id='d1')])
                    rejected = run(pin, direct=occupied)
                    self.assertEqual(rejected['direct_failure'][0]['failure'], 'invalid')
                    self.assertEqual(rejected['record_sha256'], pin)
                    self.assertEqual(rejected['used'], short['used'])
                    self.assertEqual(rejected['need'], 'direct')
                failed = run(pin, direct=attempt)
                self.assertEqual(failed['direct_failure'][0]['failure'], 'duplicate')
                self.assertIsNone(failed['halt'])
                saved = record.read_bytes()
                current_pin = io.checksum(saved)
                self.assertEqual(failed['record_sha256'], current_pin)
                self.assertNotEqual(current_pin, pin)
                self.assertEqual(failed['used'], dict(raster_candidates=7, repair_rounds=0, image_corrections=0))
                self.assertEqual(failed['limits'], short['limits'])
                self.assertEqual(failed['valid'], ids)
                for key in ('assets', 'rasters', 'decisions'):
                    self.assertEqual(json.loads(saved)[key], before[key])

                # Repeat the very same call with only the saved originals and receipt.
                child = 'from tests.puzzle_production.test_current_authoring import retry_direct; retry_direct()'
                payload = [order, json.loads(raw), str(root), dict(at=pin, input=dict(direct=attempt))]
                retry = subprocess.run([sys.executable, '-c', child], input=json.dumps(payload),
                                       cwd=Path(__file__).resolve().parents[2], timeout=120,
                                       text=True, capture_output=True)
                self.assertEqual(retry.returncode, 0, retry.stderr)
                self.assertEqual(json.loads(retry.stdout), failed)
                self.assertEqual(record.read_bytes(), saved)
                if limit == 7:
                    self.assertEqual(failed['need'], 'accept_subset')
                    self.assertEqual(failed['actions'], ['accept_subset'])
                    self.assertTrue(failed['decision_needed'])
                    consent = dict(shortlist=ids, subset_binding=failed['offer']['subset_binding'],
                                   declaration=self.owner('Accept these five after the last attempt'))
                    for at, wrong in ((pin, consent), (current_pin, dict(consent, shortlist=ids[::-1])),
                                      (current_pin, dict(consent, subset_binding='0' * 64))):
                        with self.assertRaises(ValueError):
                            run(at, accept_subset=wrong)
                    self.assertEqual(record.read_bytes(), saved)
                    ready = run(current_pin, accept_subset=consent)
                    self.assertTrue(ready['offer']['subset_accepted'])
                else:
                    self.assertEqual(failed['need'], 'direct')
                    fresh = dict(duplicate, id='d3', cells=duplicate['cells'] + [[1] * 8, [1] * 8])
                    replacement = dict(attempt, drafts=[fresh])
                    with self.assertRaises(ValueError):
                        run(pin, direct=replacement)
                    if limit == 9:
                        from tools.puzzle_production import current_tools
                        with patch.object(current_tools, 'raster', side_effect=OSError):
                            blocked = run(current_pin, direct=replacement)
                        self.assertEqual(blocked['need'], 'blocked')
                        self.assertEqual(blocked['halt']['at'], io.checksum(record.read_bytes()))
                        self.assertIn('I/O', blocked['halt']['reason'][0]['error'])
                        self.assertEqual(blocked['used']['raster_candidates'], 8)
                        continue
                    new = run(current_pin, direct=replacement)
                    self.assertEqual(new['need'], 'screening', new.get('halt') or new.get('direct_failure'))
                    self.assertEqual(new['pending'], ['d3'])
                    judged = run(new['record_sha256'], screening=self.screening(new))
                    ids.append('d3')
                    ready = run(judged['record_sha256'], shortlist=ids)
                    self.assertTrue(ready['offer']['complete'])
                self.assertEqual(ready['need'], 'ready')
                self.assertEqual(ready['valid'], ids)
                self.assertEqual(ready['used']['raster_candidates'], limit)

    def test_internal_no_progress(self):
        from tools import production_internal as core
        root = self.root('no-progress')
        order, raw, png = self.internal_order(root)
        with patch.object(core.ops, '_sweep', return_value=dict(reason='No solved alternative')) as sweep:
            result = core.run(order, raw, root, synthetic=True, originals=png)
            self.assertEqual(result['need'], 'blocked')
            self.assertEqual(result['halt']['slot'], 'A')
            self.assertEqual(result['used']['raster_candidates'], 2)
            self.assertEqual(core.run(order, raw, root, synthetic=True), result)
            self.assertEqual(sweep.call_count, 1)

    def test_internal_offer(self):
        from tools import production_internal as core
        root = self.root('private')
        order, raw, png = self.internal_order(root)
        def run(response=None):
            return core.run(order, raw, root, synthetic=True, originals=png, response=response)
        report = run()
        self.assertEqual(report['need'], 'screening')
        ratings = self.screening(report)
        screened = run(dict(at=report['record_sha256'], input=dict(screening=ratings)))
        self.assertEqual(screened['need'], 'shortlist')
        ids = ['d1', 'd2', 'sweep_a-1', 'sweep_a-2', 'sweep_b-1', 'sweep_b-2']
        response = dict(at=screened['record_sha256'], input=dict(shortlist=ids))
        with self.assertRaises(ValueError):
            run(dict(response, input=dict(shortlist=ids[:-1] + ['d1'])))
        ready = run(response)
        self.assertTrue(all(c['certified'] and c['difficulty'] for c in ready['candidates'].values()))
        self.assertEqual(ready['need'], 'ready')
        self.assertEqual(ready['valid'], ids)
        self.assertEqual(ready['recommendation'], 'd1')
        self.assertEqual(ready, run(response))

    def screening(self, report):
        self.assertEqual(io.checksum(report['sheet']), report['sheet_sha256'])
        return dict(actor='Synthetic AI', timestamp_utc='2026-12-26T09:00:00Z', sheet_sha256=report['sheet_sha256'],
                    verdicts=[dict(candidate=key, revision=row['revision'], definition_sha256=row['definition_sha256'],
                                   preview_sha256=row['preview_sha256'], screening_revision=row['screening_revision']+1,
                                   outcome='Geeignet') for key, row in sorted(report['candidates'].items())
                              if row['screening'] == 'fehlt'])

    def extra(self, raw):
        item = self.image('C', 'black', json.loads(raw), 'A')
        item['slot'] = None
        return item

    def assignment(self, report, *ids):
        return dict(previous=report['pair'], pair=[report['templates'][k]['reference'] for k in ids],
                    assessment=dict(actor='Synthetic AI', timestamp_utc='2026-12-26T10:00:00Z',
                                    statement='Different body proportions and wing cutouts'))

    def reassessment(self, raw, key):
        job = json.loads(raw)
        asset = current.findings.subjects(job)[key]
        return dict(previous=self.offers.template_ref(asset), review=asset['review'], findings=[],
                    binding=self.offers.template_binding(job, asset, asset['template']['revision'] + 1),
                    preview_sha256=self.image_preview(job, asset))

    def image_preview(self, job, asset):
        from tools.production_remote_inspect import motif_raster
        return io.checksum(motif_raster(self.pixels[asset['id']], job['parameters']['approved'][0]))

    def ready_offer(self, root, run, partial):
        short = self.short_offer(root, run)
        if partial:
            consent = dict(shortlist=short['shortlist'], subset_binding=short['offer']['subset_binding'],
                           declaration=self.owner('Accept the displayed five'))
            return run(accept_subset=consent)
        run(sweep=self.sweep_input(root, 'B', 1))
        run(screening=self.screening(run(sheet={})))
        return run(shortlist=short['shortlist'] + ['sweep_b-2'])

    def negative_assessment(self, raw):
        job = json.loads(raw)
        asset = current.findings.subjects(job)['A']
        row = dict(id='detail', target='A', content=current.findings.identity(job, 'A'),
                   criterion='Q-M01', rule='secondary-detail', result='Warnung',
                   properties='small feather', context='left wing', effect='lost at minimum',
                   extent='one tip', description='Synthetic detail', method='Synthetic inspection',
                   actor='Test', timestamp_utc='2026-12-26T08:01:00Z', decision=None)
        asset['review']['Q-M01']['result'] = 'Warnung'
        job['findings'].append(row)
        return dict(self.reassessment(raw, 'A'), review=asset['review'], findings=[row],
                    binding=self.offers.template_binding(job, asset, 2))

    def detail_choice(self, report, *, subset=False):
        from tools.puzzle_production.contract import digest
        shown = report['display']
        who = dict(candidate=shown['candidate'], revision=shown['revision'])
        review = judgment(current.CRITERIA['raster'])
        for key, reason in zip(sorted(review), [
                'Ink remains distinct from paper and grid at both pitches',
                'Both axes readable in normal, dim and crossed states',
                'Long edge runs start the proof, few short interior runs',
                'The silhouette retains the beak of the synthetic bird',
                'The notch separates the wing from the body',
                'No internal empty line divides the main shape',
                'Used ink colours remain individually identifiable']):
            review[key]['reason'] = reason
        return dict(**who, display=shown, assessment=dict(
            inspected=True, review=review, pairs={k: 'Distinct synthetic inks ' + k for k in report['pairs']},
            views=report['views'], observations=[]), decisions=[],
            choice=dict(**who, declaration=self.owner('Choose this raster and proceed to context'),
                        display_sha256=digest(shown), accept_subset=shown['subset_binding'] if subset else None))

    @staticmethod
    def panels(raw, private):
        # Transport double only. The real renderer is exercised separately.
        from PIL import Image, ImageDraw
        from io import BytesIO
        d = json.loads(raw)
        width = (max(1, *map(len, d['rows'])) + d['width'])*24+8
        height = (max(1, *map(len, d['columns'])) + d['height'])*38+16
        image = Image.new('RGB', (3*width, height))
        for i in range(3):
            ImageDraw.Draw(image).line((i*width, 0, i*width, height), fill=(i, 0, 0))
        out = BytesIO()
        image.save(out, format='PNG')
        return out.getvalue()

    def mixed_findings(self, root, run, *, swap=False):
        """Persist a hard failure and a separate, discretionary clue observation."""
        if swap:
            self.templates(root)
            raw = (root/self.path).read_bytes()
            self.local(root, self.order(raw, images=[self.extra(raw)]), raw)
            run(sweep=self.sweep_input(root, 'A', 1))
            run(sweep=self.sweep_input(root, 'B', 1))
            key, other = 'sweep_a-1', 'sweep_b-1'
        else:
            run(direct=self.direct_input(root))
            key, other = 'd1', 'd2'
        run(screening=self.screening(run(sheet={})))
        short = run(shortlist=[key])
        run(accept_subset=dict(shortlist=[key], subset_binding=short['offer']['subset_binding'],
                               declaration=self.owner('Accept the displayed subset')))
        target = dict(candidate=key, revision=1)
        choice = self.detail_choice(run(detail=target))
        assessment = choice['assessment']
        hard = dict(id='shape', criterion='Q-R02', rule='protected-shape', result='nicht erfüllt',
                    properties='wing contour', context='left', effect='missing wing', extent='whole wing',
                    description='Missing wing', method='Grid comparison', actor='Test',
                    timestamp_utc='2026-12-26T08:01:00Z')
        hint = dict(hard, id='hint', criterion='Q-H02', rule='hint-contrast', result='Warnung',
                    properties='ink', context='column 1 dim 14 px', effect='faint', extent='first run',
                    description='Low contrast', method='Both clue panels')
        assessment['observations'] = [hard, hint]
        for finding in assessment['observations']:
            assessment['review'][finding['criterion']]['result'] = finding['result']
        saved = run(decide=dict(choice, choice=None))
        self.assertIn(key, saved['offer']['conflicts'])
        self.assertIsNone(saved['offer']['subset_binding'])
        info = run(detail=target)
        self.assertEqual(info['display']['members'], [])
        action = dict(id='hint', expected=current.findings.binding(info['findings'][1]),
                      action='accept', treatment='Keep the ink', **self.owner('Accept faint clue'))
        decision = dict(choice, display=info['display'], assessment=None, decisions=[action], choice=None)
        accepted = run(decide=decision)
        self.assertEqual(accepted['applied'], ['hint'])
        self.assertFalse(accepted['errors'])
        with self.assertRaises(ValueError):
            run(decide=decision)
        info = run(detail=target)
        self.assertTrue(current.findings.effective(info['findings'][1]))
        self.assertEqual(info['findings'][0]['result'], 'nicht erfüllt')
        if swap:
            changed = run(assign=self.assignment(accepted, 'C', 'B'))
            self.assertNotIn(key, changed['fixed_sources'])
            with self.assertRaises(ValueError):
                run(decide=dict(decision, display=info['display']))
            prior = info
            info = run(detail=target)
            self.assertEqual(info['display']['basis'], prior['display']['basis'])
            self.assertEqual(info['originals']['template'], self.pixels['A'])
            self.assertFalse(info['display']['members'])
        revoke = dict(action, action='revoke', statement='Withdraw', timestamp_utc='2026-12-26T11:00:00Z')
        refused = self.detail_choice(info)
        result = run(decide=dict(refused, assessment=None, decisions=[revoke]))
        self.assertEqual(result['applied'], ['hint'])
        self.assertTrue(result['errors'])
        self.assertIsNone(result['selected']['raster'])
        self.assertEqual(result['state'], 'reveal_review')
        self.assertEqual(result['used'], short['used'])
        self.assertFalse(result['offer']['subset_accepted'])
        self.assertEqual(run(detail=target)['findings'][1]['decision']['action'], 'revoke')
        if swap:
            for field in ('pair', 'shortlist', 'offer', 'used'):
                self.assertEqual(result[field], changed[field])
            info = run(detail=target)
            self.assertEqual(info['findings'][0]['result'], 'nicht erfüllt')
            again = dict(action, timestamp_utc='2026-12-26T12:00:00Z')
            self.assertEqual(run(decide=dict(decision, display=info['display'], decisions=[again]))['applied'], ['hint'])
            self.assertTrue(current.findings.effective(run(detail=target)['findings'][1]))
        run(shortlist=[other])
        self.assertTrue(run(decide=dict(self.detail_choice(run(detail=target)), assessment=None))['errors'])
        self.assertIsNone(run(status={})['selected']['raster'])

    def test_separate_blocked_findings(self):
        from tools import production_remote_view
        self.enterContext(patch.object(production_remote_view, 'render', self.panels))
        root = self.root('mixed')
        self.start_offer(root, limit=2)
        self.mixed_findings(root, lambda **data: self.execute_offer(root, **data))

    def test_replaced_slot_findings(self):
        from tools import production_remote_view
        self.enterContext(patch.object(production_remote_view, 'render', self.panels))
        root = self.root('replaced')
        self.start_offer(root, limit=2)
        self.mixed_findings(root, lambda **data: self.execute_offer(root, **data), swap=True)

    def test_reassessed_correction_chain(self):
        from tools import production_offer, production_remote_view
        self.enterContext(patch.object(production_remote_view, 'render', self.panels))
        root = self.root('chain')
        self.start_offer(root, limit=2)

        def run(**data):
            return self.execute_offer(root, **data)

        def detail(key, revision=1):
            return run(detail=dict(candidate=key, revision=revision))

        tip = dict(id='tip', criterion='Q-R02', rule='shape-detail', result='Warnung',
                   properties='tip', context='left', effect='blunt', extent='one cell',
                   description='Short tip', method='Grid', actor='Test', timestamp_utc='2026-12-26T08:00:00Z')
        eye = dict(tip, id='eye', properties='eye')

        def accept(f):
            return dict(id=f['id'], expected=current.findings.binding(f), action='accept',
                        treatment='Keep ' + f['id'], **self.owner('Accept ' + f['id']))

        def inspect(key, revision, observations, *, declare=False):
            run(shortlist=[key])
            request = self.detail_choice(detail(key, revision))
            report = request['assessment']
            report['review']['Q-R02']['result'] = 'Warnung'
            report['observations'] = observations
            if revision > 1:
                report['continuing'] = ['Keep tip']
            if declare:
                content = current.findings.identity(json.loads((root/self.path).read_bytes()), key)
                request['decisions'] = [accept(dict(f, target=key, content=content)) for f in observations]
            saved = run(decide=dict(request, choice=None))
            self.assertFalse(saved['errors'])
            return saved

        direct = self.direct_input(root)
        run(direct=direct)
        run(screening=self.screening(run(sheet={})))
        inspect('d2', 1, [tip], declare=True)
        sibling = detail('d2')['findings']
        saved = inspect('d1', 1, [tip, eye], declare=True)
        original = detail('d1')['findings'][0]
        matrix = direct['drafts'][0]['cells']
        for revision, source, key in [(2, 'd1', 'wing'), (3, 'wing', 'grand')]:
            plan = fixed_plan(saved, source, key, matrix, [(revision-1, 0)])
            run(raise_budget=dict(previous=revision, limit=revision+1, declaration=self.owner('Correct wing')))
            run(fixed=plan)
            run(screening=self.screening(run(sheet={})))
            saved = inspect(key, revision, [tip, eye])
            matrix[0][revision-1] = 1-matrix[0][revision-1]
            self.assertTrue(all(map(current.findings.effective, detail(key, revision)['findings'])))

        later = dict(tip, timestamp_utc='2026-12-26T10:30:00Z')
        inspect('d1', 1, [later, dict(eye, extent='two cells')])
        parent = detail('d1')
        fresh = parent['findings'][0]
        binding = current.findings.binding(fresh)
        self.assertNotEqual(binding, current.findings.binding(original))
        self.assertEqual(fresh['decision'], dict(original['decision'], binding=binding))
        self.assertEqual(detail('wing', 2)['findings'][0]['decision']['source'], dict(target='d1', binding=binding))
        for key, revision in [('wing', 2), ('grand', 3)]:
            carried, uncovered = detail(key, revision)['findings']
            self.assertTrue(current.findings.effective(carried))
            self.assertIsNone(uncovered['decision'])
        revoke = dict(accept(fresh), action='revoke', statement='Withdraw tip', timestamp_utc='2026-12-26T11:00:00Z')
        run(decide=dict(self.detail_choice(parent), assessment=None, decisions=[revoke], choice=None))
        self.assertIsNone(detail('grand', 3)['findings'][0]['decision'])
        inspect('d1', 1, [dict(tip, timestamp_utc='2026-12-26T11:30:00Z'), eye])
        self.assertEqual(detail('d2')['findings'], sibling)
        for key, revision in [('wing', 2), ('grand', 3)]:
            info = detail(key, revision)
            self.assertEqual(info['instructions'], ['Keep tip'])
            self.assertFalse(any(map(current.findings.effective, info['findings'])))
        run(shortlist=['grand'])
        request = dict(self.detail_choice(detail('grand', 3), subset=True), assessment=None)
        self.assertEqual(set(run(decide=request)['errors']), {'Open finding: tip', 'Open finding: eye'})
        self.assertIsNone(run(status={})['selected']['raster'])
        info = detail('grand', 3)
        decisions = [dict(accept(f), timestamp_utc='2026-12-26T12:00:00Z') for f in info['findings']]
        final = dict(self.detail_choice(info, subset=True), assessment=None, decisions=decisions)
        order, raw = self.operation(root, decide=final)

        def stop(point):
            if point == 'record':
                raise InterruptedError

        with patch.object(current, 'checkpoint', stop), self.assertRaises(InterruptedError):
            production_offer.local(order, raw, root, synthetic=True)
        production_offer.local(order, raw, root, synthetic=True)
        self.assertEqual(run(status={})['selected']['raster'], 'grand')

    def test_corrected_findings(self):
        from tools import production_offer, production_remote_view
        self.enterContext(patch.object(production_remote_view, 'render', self.panels))
        root = self.root('carry')
        self.base_commit = self.initial['source']['main_commit'] = git(root, 'rev-parse', 'HEAD')
        self.initial['editorial'] = dict(kind='fiction', text='Ein blauer Vogel träumt vom Fliegen.',
                                         sources=[], exception='Kurzer synthetischer Testtext.')
        self.start_offer(root, limit=2)

        def run(**data):
            return self.execute_offer(root, **data)

        direct = self.direct_input(root)
        run(direct=direct)
        run(screening=self.screening(run(sheet={})))
        # Exhaust the initial two attempts before commissioning a third.
        run(shortlist=['d1'])
        target = dict(candidate='d1', revision=1)
        original = self.detail_choice(run(detail=target))
        first = dict(id='tip', criterion='Q-R02', rule='shape-detail', result='Warnung',
                     properties='tip', context='left', effect='blunt', extent='one cell',
                     description='Short tip', method='Grid', actor='Test', timestamp_utc='2026-12-26T08:00:00Z')
        observations = [first, dict(first, id='tail', properties='tail'),
                        dict(first, id='eye', properties='eye'), dict(first, id='beak', properties='beak'),
                        dict(first, id='foot', properties='foot')]
        original['assessment']['review']['Q-R02']['result'] = 'Warnung'
        original['assessment']['observations'] = observations
        content_id = current.findings.identity(json.loads((root/self.path).read_bytes()), 'd1')
        actions = [dict(id=f['id'], expected=current.findings.binding(dict(f, target='d1', content=content_id)),
                        action='accept', treatment='Keep ' + f['id'], **self.owner('Accept ' + f['id']))
                   for f in observations]
        run(decide=dict(original, decisions=actions, choice=None))
        info = run(detail=target)
        revoke = dict(actions[-1], action='revoke', statement='Withdraw foot', timestamp_utc='2026-12-26T11:00:00Z')
        saved = run(decide=dict(original, display=info['display'], assessment=None, decisions=[revoke], choice=None))
        # A separate direct sibling cannot inherit d1's decision or instructions.
        run(shortlist=['d2'])
        sibling = self.detail_choice(run(detail=dict(candidate='d2', revision=1)))
        sibling['assessment']['review']['Q-R02']['result'] = 'Warnung'
        sibling['assessment']['observations'] = [first]
        with self.assertRaises(ValueError):
            run(decide=dict(sibling, assessment=dict(sibling['assessment'], continuing=['Keep tail'])))
        run(decide=dict(sibling, choice=None))
        self.assertIsNone(run(detail=dict(candidate='d2', revision=1))['findings'][0]['decision'])
        plan = fixed_plan(saved, 'd1', 'wing', direct['drafts'][0]['cells'], [(1, 0)])
        extended = run(raise_budget=dict(previous=2, limit=3, declaration=self.owner('Correct the wing')))
        corrected = run(fixed=plan)
        self.assertEqual(corrected['used']['raster_candidates'], extended['used']['raster_candidates'] + 1)
        run(screening=self.screening(run(sheet={})))
        run(shortlist=['wing'])
        child = dict(candidate='wing', revision=2)
        choice = self.detail_choice(run(detail=child), subset=True)
        a = choice['assessment']
        a['review']['Q-R02']['result'] = 'Warnung'
        a.update(continuing=['Keep tail'], observations=[
            dict(first, id='new-tip', description='Still blunt'), dict(observations[2], extent='two cells'),
            observations[4], observations[3]])
        with self.assertRaises(ValueError):
            run(decide=dict(choice, assessment=dict(a, continuing=['Keep foot'])))
        before = json.loads((root/self.path).read_bytes())
        blocked = run(decide=choice)
        self.assertIsNone(blocked['selected']['raster'])
        self.assertEqual(set(blocked['errors']), {'Open finding: eye', 'Open finding: foot'})
        after = json.loads((root/self.path).read_bytes())
        with patch.object(current, 'NEW_RASTER_FLOW', current.OFFER_FLOW):
            regular = dict(before, test_only=False)
            with self.assertRaises(ValueError):
                current.findings.check_base(regular, after, 'd1', 'wing', first_inspection=True)
            current.findings.check_base(regular, dict(after, test_only=False), 'd1', 'wing', first_inspection=True)
        detail = run(detail=child)
        carried, eye, foot, beak = detail['findings']
        self.assertIsNone(eye['decision'])
        self.assertIsNone(foot['decision'])
        self.assertEqual(detail['instructions'], ['Keep tail'])
        self.assertEqual(carried['decision'], dict(info['findings'][0]['decision'],
                         binding=current.findings.binding(carried), source=dict(target='d1', binding=actions[0]['expected'])))
        self.assertTrue(current.findings.effective(beak))
        # Withdrawing at the now unlisted parent also invalidates its dependent
        # acceptance, without disturbing the independently covered tip.
        withdrawal = dict(actions[3], action='revoke', statement='Withdraw beak', timestamp_utc='2026-12-26T11:30:00Z')
        run(decide=dict(original, display=run(detail=target)['display'], assessment=None,
                        decisions=[withdrawal], choice=None))
        detail = run(detail=child)
        self.assertIsNone(detail['findings'][3]['decision'])
        self.assertEqual(detail['findings'][0], carried)
        accept = [dict(actions[2], id=f['id'], expected=current.findings.binding(f),
                       statement='Accept corrected ' + f['id'], timestamp_utc='2026-12-26T12:00:00Z')
                  for f in (eye, foot, beak)]
        final = dict(self.detail_choice(detail, subset=True), assessment=None, decisions=accept)
        order, raw = self.operation(root, decide=final)

        def stop(point):
            if point == 'record':
                raise InterruptedError

        with patch.object(current, 'checkpoint', stop), self.assertRaises(InterruptedError):
            production_offer.local(order, raw, root, synthetic=True)
        saved = production_offer.local(order, raw, root, synthetic=True)
        self.assertEqual(saved['selected']['raster'], 'wing')
        self.assertEqual(saved['instructions']['wing'], ['Keep tail'])
        self.assertIn(carried, run(status={})['findings'])
        self.assertEqual(saved['used'], corrected['used'])

    def test_detail_decisions(self):
        from tools import production_remote_view
        from tools.puzzle_production.contract import digest
        self.enterContext(patch.object(production_remote_view, 'render', self.panels))
        root = self.root('findings')
        self.start_offer(root, limit=2)

        def run(**data):
            return self.execute_offer(root, **data)

        run(direct=self.direct_input(root))
        run(screening=self.screening(run(sheet={})))
        report = run(shortlist=['d1'])
        target = dict(candidate='d1', revision=1)
        for invalid in [dict(target, revision=2), dict(target, candidate='d2')]:
            with self.assertRaises(ValueError):
                run(detail=invalid)
        choice = self.detail_choice(run(detail=target), subset=True)
        invalid = deepcopy(choice)
        invalid['assessment']['views']['cells_clues'] = '0'*64
        with self.assertRaises(ValueError):
            run(decide=invalid)
        report = run(accept_subset=dict(shortlist=['d1'], subset_binding=report['offer']['subset_binding'],
                                        declaration=self.owner('Accept one')))
        with self.assertRaises(ValueError):
            run(decide=choice)
        choice = self.detail_choice(run(detail=target))
        assessment = choice['assessment']
        observation = dict(id='tip', criterion='Q-R02', rule='shape-detail', result='Warnung',
                           properties='short tip', context='left wing', effect='blunt end', extent='one cell',
                           description='Synthetic tip', method='Grid comparison', actor='Test',
                           timestamp_utc='2026-12-26T08:01:00Z')
        assessment['review']['Q-R02']['result'] = 'Warnung'
        assessment['review']['Q-H01']['result'] = 'nicht geprüft'
        assessment['observations'] = [observation]
        job = json.loads((root/self.path).read_bytes())
        expected = digest(dict(observation, content=current.findings.identity(job, 'd1'), target='d1'))
        action = dict(id='tip', action='accept', treatment='Keep short wing', expected=expected,
                      **self.owner('Accept only this tip'))
        choice['decisions'] = [action]
        blocked = run(decide=choice)
        self.assertEqual(blocked['applied'], ['tip'])
        self.assertTrue(blocked['errors'])
        self.assertIsNone(blocked['selected']['raster'])
        self.assertFalse(blocked['offer']['subset_accepted'])
        self.assertNotEqual(blocked['offer']['subset_binding'], report['offer']['subset_binding'])
        info = run(detail=target)
        self.assertTrue(current.findings.effective(info['findings'][0]))
        self.assertEqual(info['review']['Q-R02']['result'], 'Warnung')
        withdrawal = dict(action, action='revoke', statement='Withdraw', timestamp_utc='2026-12-26T11:00:00Z')
        run(decide=dict(choice, display=info['display'], assessment=None, decisions=[withdrawal], choice=None))
        info = run(detail=target)
        self.assertFalse(current.findings.effective(info['findings'][0]))
        fresh = self.detail_choice(info, subset=True)
        fresh['assessment']['observations'] = [observation]
        fresh['assessment']['review']['Q-R02']['result'] = 'Warnung'
        fresh['decisions'] = [action]
        self.assertTrue(run(decide=fresh)['errors'])
        again = run(detail=target)
        fresh.update(display=again['display'])
        fresh['choice'].update(display_sha256=digest(again['display']), accept_subset=again['display']['subset_binding'])
        action['timestamp_utc'] = '2026-12-26T12:00:00Z'
        chosen = run(decide=fresh)
        self.assertEqual(chosen['state'], 'background_review', chosen.get('errors'))
        self.assertEqual(chosen['findings'][0]['decision']['treatment'], 'Keep short wing')

    def conclude(self, choice, *scopes):
        decisions = [dict(scope=s, **self.owner('Synthetische Prüfung. ' + (current.notes.CONSENT if s == 'final' else s)))
                     for s in scopes]
        return dict(decide=dict(background=choice, decisions=decisions, finding_decisions=[]))

    def register_offer(self, root, *, worker=False):
        from tools import production_offer, work_publish
        from uuid import uuid4
        target = self.stage/'delivery'
        def prepare(request_id=None, **data):
            order, raw = self.operation(root, context=data)
            if request_id:
                order['request_id'] = request_id
            if worker:
                published, get = self.transport(raw, root)
                order['source']['published_sha256'] = io.checksum(published)
                envelope = production_offer.request(order, synthetic=True)
                return lambda: production_offer.worker(order, envelope, published, root, transport=get,
                                                        synthetic=True, originals=target)
            return lambda: production_offer.local(order, raw, root, synthetic=True, originals=target)
        export_id = str(uuid4())
        export = prepare(export_id, export={})
        pin = export()
        self.assertEqual(export(), pin)
        with self.assertRaises(ValueError):
            integration_input.open_input(target)
        with self.assertRaises(ValueError):
            integration_input.open_input(target, pw_root=root, job_id='pz-other')
        incoming = integration_input.open_input(target, pw_root=root, job_id='pz-current')
        self.assertEqual(incoming.value['format'], integration_input.OFFER_FORMAT)
        action = catalog_integration.Registration(incoming)
        self.assertNotIn('motif', incoming.value['approval']['checks'])
        ordinary = self.stage/'ordinary'
        ordinary.mkdir()
        with self.assertRaisesRegex(ValueError, 'Test-only'):
            action.run(ordinary, apply=True)
        self.assertFalse(list(ordinary.iterdir()))
        foreign = checkout(self.stage/'foreign')
        with self.assertRaisesRegex(ValueError, 'Foreign synthetic repository'):
            action.run(foreign, apply=True)
        binding = target/'approval.txt'
        approved = binding.read_bytes()
        binding.write_bytes(approved[:-1]+b'!')
        with self.assertRaises(ValueError):
            action.run(root)
        binding.write_bytes(approved)
        review = target/'review.json'
        original = review.read_bytes()
        forged = json.loads(original)
        forged['info']['draft']['text'] += '!'
        review.write_bytes(current.encoded(forged))
        with self.assertRaises(ValueError):
            integration_input.open_input(target, pw_root=root)
        review.write_bytes(original)
        plan_id = str(uuid4())
        plan = prepare(plan_id, plan=pin)
        planned = plan()
        self.assertEqual(planned['status'], 'planned')
        self.assertEqual(plan(), planned)
        ref = 'refs/pw-synthetic/pz-current'
        for used in (export_id, plan_id):
            with self.assertRaisesRegex(ValueError, 'Different context request'):
                prepare(used, register=pin)()
        self.assertFalse(git(root, 'for-each-ref', ref))
        register = prepare(register=pin)
        def lost(point):
            if point in ('product', 'receipt'):
                raise OSError('lost reply')
        with patch.object(current, 'checkpoint', lost), self.assertRaisesRegex(OSError, 'lost reply'):
            register()
        real = git(root, 'rev-parse', ref)
        fake = work_publish.metadata_commit(root, self.base_commit, {}, 'Synthetic registration ' + pin['manifest_sha256'])
        git(root, 'update-ref', ref, fake, real)
        with self.assertRaises(ValueError):
            register()
        self.assertEqual(git(root, 'rev-parse', ref), fake)
        git(root, 'update-ref', ref, real, fake)
        binding.write_bytes(approved[:-1]+b'!')
        with self.assertRaises(ValueError):
            register()
        binding.write_bytes(approved)
        data = register()
        self.assertEqual(data['commit'], real)
        self.assertEqual(prepare(register=pin)(), data)
        product = self.stage/'product'
        git(root, 'worktree', 'add', '--detach', str(product), data['commit'])
        self.assertEqual(action.run(product, apply=True)['status'], 'no-op')
        self.assertFalse(git(product, 'status', '--porcelain'))
        with self.assertRaises(ValueError):
            prepare(complete=dict(data, commit=self.base_commit))()
        finish = prepare(complete=data)
        with patch.object(current, 'checkpoint', lost), self.assertRaisesRegex(OSError, 'lost reply'):
            finish()
        registered = (root/self.path).read_bytes()
        def reject_changed(path, raw):
            path.write_bytes(raw[:-1]+b'!')
            with self.assertRaises(ValueError):
                finish()
            self.assertEqual((root/self.path).read_bytes(), registered)
            self.assertEqual(git(root, 'rev-parse', ref), real)
            path.write_bytes(raw)
        reject_changed(binding, approved)
        self.assertEqual(finish()['state'], 'registered')
        reject_changed(binding, approved)
        reject_changed(review, original)
        self.assertEqual(finish()['status'], 'reused')
        with self.assertRaises(ValueError):
            incoming.recheck()
        with self.assertRaises(ValueError):
            prepare(complete=data)()
        self.retire_offer(root, data['commit'])

    def retire_offer(self, root, product):
        from types import SimpleNamespace
        from tools import work_publish as pub
        job = 'pz-current'
        raw = (root/self.path).read_bytes()
        published, get = self.transport(raw, root)
        record = json.loads(published)
        self.assertEqual(record['integration']['commit'], product)
        work = pub.metadata_commit(root, self.base_commit, {
            self.path: published, current.INDEX: (root/current.INDEX).read_bytes()}, 'Synthetic work')
        mirror = self.stage/'mirror.git'
        git(root, 'clone', '--bare', str(root), str(mirror))
        branch = 'refs/heads/content/pw/' + job
        other = 'refs/heads/content/pw/pz-open'
        git(root, 'push', '--atomic', str(mirror), work+':'+branch, self.base_commit+':'+other, product+':refs/heads/main')
        origin = work_refs.external_assets()
        release = json.loads(get('/releases/tags/work-prod-'+job, current.LIMIT, origin=origin))
        release.update(body='Picross production job '+job, immutable=False)
        rows = [release]
        tags = {'refs/tags/work-prod-'+job: origin.anchor}
        def asset_api(role, path, method='GET'):
            self.assertEqual((role, path), (origin, 'releases/42'))
            if method == 'DELETE':
                rows.remove(release)
                raise OSError('lost deletion reply')
            return release
        def drop(checkout, ref, expected, role):
            self.assertEqual((role, tags.pop(ref)), (origin, expected))
        def api(path):
            if not path:
                return dict(full_name=pub.REPO, id=pub.pr_reader.REPOSITORIES[pub.REPO])
            self.assertEqual(path, 'git/ref/heads/main')
            return dict(ref='refs/heads/main', object=dict(type='commit', sha=product))
        # Supply the isolated reader only to this fixture. The installed publisher
        # must still reject this generation, even after its successful registration.
        with self.assertRaises(ValueError):
            pub.bound_record(published, job)
        reader = SimpleNamespace(**vars(current))
        reader.saved = lambda value: current.validate(value, synthetic=True)
        def checked(value, read, *, technical):
            return self.offers.reopen_checked(current.encoded(value), io.checksum(raw), read,
                                              published_sha256=io.checksum(published), transport=get)
        reader.checked_saved = checked
        self.enterContext(patch.multiple(pub.transport, REMOTE=str(mirror), CLEAN_MAIN=self.base_commit))
        self.enterContext(patch.multiple(pub, current=reader, api=api, asset_api=asset_api,
                                         asset_head=lambda root, ref, role: tags.get(ref),
                                         check_asset_access=lambda root, role: self.assertEqual(role, origin),
                                         asset_catalog=lambda *args: (rows, 0), delete_asset_tag=drop))
        def finish():
            return pub.finish(root, job, work, token='synthetic')
        with self.assertRaisesRegex(OSError, 'lost deletion reply'):
            finish()
        self.assertEqual(pub.transport.remote_head(root, branch), work)
        self.assertEqual(finish(), 'closed')
        self.assertEqual(finish(), 'no-op')
        self.assertEqual(pub.transport.remote_head(root, other), self.base_commit)
        self.assertEqual((rows, tags), ([], {}))

    def test_managed_offer_commission(self):
        from tools import production_git_workspace as ws, production_offer, production_remote, work_publish
        from uuid import uuid4
        root = self.root('order')
        self.base_commit = self.initial['source']['main_commit'] = git(root, 'rev-parse', 'HEAD')
        self.initial['editorial'] = dict(kind='fiction', text='Ein blauer Vogel träumt vom Fliegen.',
                                         sources=[], exception='Kurzer synthetischer Testtext.')
        self.local(root, self.initial)
        job = json.loads((root/self.path).read_bytes())
        job['test_only'] = False
        with current.qualification.operation(fresh=True):
            job['qualification']['facts'] = current.Checked(
                job, lambda n, limit: io.read(root, n, limit), offer_reader=True).facts
        raw = current.encoded(job)
        published, get = self.transport(raw, root)
        (root/self.path).write_bytes(published)
        head = commit(root, 'Synthetic transport')
        work = self.stage / 'managed'
        git(root, 'worktree', 'add', '--detach', str(work), head)
        binding = dict(repository=ws.REPO, store=str(root/'.git'), path=str(work), role='job',
                       job=job['puzzle_id'], branch=None, patterns=[])
        current._atomic(ws.gitdir(work), ws.BINDING, current.encoded(binding))
        req = dict(format='pw-remote-v2', job=job['puzzle_id'], repository=ws.REPO, expected=head,
                   record_sha256=io.checksum(published), tools=self.base_commit, main=self.base_commit,
                   operation='step3', input=dict(raster_flow=current.OFFER_FLOW, request_id=str(uuid4()),
                   action=dict(commission=dict(choice=self.choice(raw)['choice'], values=self.values()))))
        production_remote.request(req)
        # A five-step worker must reject this request before touching the job.
        with patch.object(current, 'NEW_RASTER_FLOW', current.raster_inputs.FLOW), self.assertRaises(ValueError):
            production_offer.bound_order(req, json.loads(published))
        self.assertEqual(current.NEW_RASTER_FLOW, current.OFFER_FLOW)
        with patch.object(current.work_assets, 'get', get), \
             patch.object(ws.transport, 'remote_heads', return_value=(head, None)), \
             patch.object(ws.transport, 'remote_head', return_value=job['asset_origin']['anchor']):
            work_publish.hydrate(work, job['puzzle_id'], head, lambda: None)
            for bad in (dict(req, record_sha256='0'*64), dict(req, expected=self.base_commit),
                        dict(req, input=dict(req['input'], raster_flow=current.raster_inputs.FLOW))):
                with self.assertRaises(ValueError):
                    production_offer.managed(bad, job, work)
                self.assertEqual((work/self.path).read_bytes(), raw)
            response = production_offer.managed(req, job, work)
            after = json.loads((work/self.path).read_bytes())
            self.assertEqual(after['selected']['reveal'], 'blue')
            self.assertIsNone(after['selected']['motif'])
            self.assertEqual(response['offer_status'], 'built')
            publication = dict(offer_request=req, id=current.digest(req))
            production_offer.publication_transition(work, publication, json.loads(published), after)
            self.assertEqual(production_offer.managed(req, job, work)['offer_status'], 'reused')

            from tools.production_workspace import inbox_contract, inbox_writer
            images = [self.image(slot, 'black', after, slot, notch=slot == 'B') for slot in 'AB']
            draft = deepcopy(after)
            del draft['qualification']
            inbox_contract._template_change(after, draft, dict(phase='motif', images=images), {'phase'})
            rows = [dict(path=i['asset']['file']['file'], source=i['asset']['id']+'.png',
                         bytes=i['asset']['file']['bytes'], sha256=i['asset']['file']['sha256']) for i in images]
            body = dict(format=current.REQUEST, expected='a'*64, record=draft, intake=dict(images=images), files=rows)
            newer = git(root, 'commit-tree', git(root, 'rev-parse', self.base_commit+'^{tree}'),
                        '-p', self.base_commit, '-m', 'Unrelated main update')
            order = dict(phase='motif', intent='offer', target='', puzzle_id=job['puzzle_id'], declarations={},
                         choice=None, request_id=str(uuid4()), manifest_hash=current.digest(body),
                         source=dict(main_commit=newer, record_sha256=body['expected'], work_head=head))
            corrupt = deepcopy(body)
            corrupt['intake']['images'][0]['preview_sha256'] = '0'*64
            with self.assertRaises(ValueError):
                inbox_writer.managed_images(order, corrupt, after, self.stage, work)
            for _ in range(2):
                inbox_writer.managed_images(order, body, after, self.stage, work)
            saved = json.loads((work/self.path).read_bytes())
            self.assertEqual(saved['offer']['pair'], ['A', 'B'])
            self.assertEqual(saved['source_commit'], self.base_commit)
            self.assertEqual(saved['info'], after['info'])

    def test_managed_offer_registration(self):
        self.managed_registration(remote_detail=False)

    def test_remote_detail_registration(self):
        self.managed_registration(remote_detail=True)

    def managed_registration(self, *, remote_detail):
        from tools import production_git_workspace as ws, production_remote_view, production_offer, work_publish
        self.enterContext(patch.object(production_remote_view, 'render', self.panels))
        root = self.root('registration')
        self.base_commit = self.initial['source']['main_commit'] = git(root, 'rev-parse', 'HEAD')
        self.initial['editorial'] = dict(kind='fiction', text='Ein blauer Vogel träumt vom Fliegen.',
                                         sources=[], exception='Kurzer synthetischer Testtext.')
        self.start_offer(root, limit=8 if remote_detail else 2)
        if remote_detail:
            self.templates(root)
            self.corrected_shortlist(root, lambda **data: self.execute_offer(root, **data))
        job = json.loads((root/self.path).read_bytes())
        key = job['puzzle_id']
        job['test_only'] = False
        with current.qualification.operation(fresh=True):
            job['qualification']['facts'] = current.Checked(
                job, lambda n, limit: io.read(root, n, limit), offer_reader=True).facts
        published, get = self.transport(current.encoded(job), root)
        for ref in current.references(job):
            (root/ref['file']).unlink()
        (root/self.path).write_bytes(published)
        head = commit(root, 'Synthetic transport')
        work = self.stage / 'managed'
        product = root / ('integration-' + key)
        git(root, 'worktree', 'add', '--detach', str(work), head)
        git(root, 'worktree', 'add', '-b', 'content/integrate-' + key, str(product), self.base_commit)
        for directory, role, branch in ((work, 'job', None), (product, 'integration', 'content/integrate-' + key)):
            binding = dict(repository=ws.REPO, store=str(root/'.git'), path=str(directory), role=role,
                           job=key, branch=branch, patterns=[])
            current._atomic(ws.gitdir(directory), ws.BINDING, current.encoded(binding))
        with patch.object(current.work_assets, 'get', get), \
             patch.object(ws.transport, 'remote_heads', return_value=(head, None)), \
             patch.object(ws.transport, 'remote_head', return_value=job['asset_origin']['anchor']):
            work_publish.hydrate(work, key, head, lambda: None)
            def run(**data):
                order, raw = self.operation(work, **data)
                order['test_only'] = False
                if data.keys() & {'sheet', 'design', 'detail', 'status'}:
                    return production_offer.inspect_saved(raw, io.checksum(raw),
                                                          lambda n, limit: io.read(work, n, limit), data)
                return production_offer._execute(order, raw, work, None)
            with patch.object(self, 'execute_offer', lambda directory, **data: run(**data)):
                if remote_detail:
                    other = self.detail_choice(self.delivered_detail(work, 'sweep_b-1', 1))
                    run(decide=dict(other, choice=None))
                    self.assertIsNone(run(status={})['selected']['raster'])
                    run(decide=self.detail_choice(self.delivered_detail(work, 'ruby', 2)))
                else:
                    run(direct=self.direct_input(work))
                    run(screening=self.screening(run(sheet={})))
                    run(shortlist=['d1'])
                    run(decide=self.detail_choice(run(detail=dict(candidate='d1', revision=1)), subset=True))
            run(context=self.conclude('standard', 'background', 'final', 'integration'))
            target = self.stage/'delivery'
            current.prepare_input(work, self.path, target, bind_worktree=True)
            with self.assertRaises(ValueError):
                integration_input.open_input(target)
            incoming = current.open_worktree_input(target, work, key)
            operation = catalog_integration.Registration(incoming)
            with self.assertRaises(ValueError):
                operation.run(work)
            self.assertEqual(operation.run(product)['status'], 'planned')
            self.assertEqual(operation.run(product, apply=True)['status'], 'registered')
            product_head = commit(product, 'Synthetic product')
            current.complete(work, self.path, product_head, current_input=target)
            self.assertEqual(json.loads((work/self.path).read_bytes())['integration']['commit'], product_head)

    def test_workspace_offer_reader(self):
        from tools import production_offer
        from tools.puzzle_production import work_assets
        root = self.root('comparison')
        self.base_commit = self.initial['source']['main_commit'] = git(root, 'rev-parse', 'HEAD').strip()
        self.initial['editorial'] = dict(kind='fiction', text='Ein blauer Vogel träumt vom Fliegen.',
                                         sources=[], exception='Kurzer synthetischer Testtext.')
        self.start_offer(root, limit=5)
        self.templates(root)

        def run(**data):
            return self.execute_offer(root, **data)

        def inspect():
            job = json.loads((root/self.path).read_bytes())
            def read(name, limit):
                return io.read(root, name, limit)
            with self.assertRaises(ValueError):
                self.offers.read_current(job, read)
            # Exercise the production reader only, with new facts for the isolated mirror.
            job['test_only'] = False
            with self.assertRaisesRegex(ValueError, 'qualification'):
                self.offers.read_current(job, read)
            with current.qualification.operation(fresh=True):
                job['qualification']['facts'] = current.Checked(job, read, offer_reader=True).facts
            checked = self.offers.read_current(job, read)
            local = production_offer.comparison(checked)
            raw, get = self.transport(current.encoded(job), root)
            with patch.object(work_assets, 'get', get):
                remote = self.offers.read_current(json.loads(raw), read)
            self.assertEqual(local, production_offer.comparison(remote))
            return checked, local

        self.assertFalse(inspect()[1]['members'])
        short = self.short_offer(root, run)
        checked, report = inspect()
        self.assertEqual(report['members'], short['shortlist'])
        self.assertFalse(checked.choosable('d1'))
        run(accept_subset=dict(shortlist=short['shortlist'], subset_binding=short['offer']['subset_binding'],
                               declaration=self.owner('Accept the displayed five')))
        checked, report = inspect()
        self.assertTrue(checked.choosable('d1'))
        self.assertEqual(report['offer']['missing']['B'], 1)

    def detail_transport(self, req, ctx, raw):
        from base64 import b64encode
        from hashlib import sha1
        from tools import production_remote_delivery as delivery

        def blob(data):
            return sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()
        record = json.loads(raw)
        binding = record['work_release']
        repo = dict(full_name=req['repository'], id=ctx['repository_id'])
        tree = dict(sha='e'*40)
        run = dict(repository=repo, head_repository=repo, run_attempt=1)
        trigger = dict(run, id=ctx['trigger'], head_sha=ctx['commit'], event='push', head_branch=ctx['ref'],
                       path='.github/workflows/work-growth.yml', status='completed', conclusion='success')
        worker = dict(run, id=ctx['run'], head_sha=req['main'], event='workflow_run', head_branch='main',
                      path='.github/workflows/pw-remote.yml', status='in_progress', conclusion=None,
                      display_title='PW remote '+ctx['ref'])
        tag = 'work-prod-'+req['job']
        api = 'https://api.github.com/repos/'+binding['repository']
        release = dict(id=42, target_commitish=binding['anchor'], tag_name=tag, prerelease=True, immutable=False,
                       body='Picross production job '+req['job'], draft=False, url=api+'/releases/42')
        assets = {}
        for spec in delivery.sources(req, record):
            ref = spec['source']
            key = ref['asset']['asset_id']
            assets[key] = dict(id=key, size=ref['bytes'], name='original-'+ref['sha256'], state='uploaded',
                               label='picross-original:'+tag, digest='sha256:'+ref['sha256'])
        message = 'PW remote request v1\n\n'+delivery.shared.canonical(dict(request=req, mode='execute'))
        url = f"https://api.github.com/repos/{req['repository']}/contents/{self.path}?ref={req['expected']}"
        originals = dict(request_commit=dict(message=message, tree=tree, sha=ctx['commit'], parents=[dict(sha=req['main'])]),
                         main_commit=dict(sha=req['main'], tree=tree), input_commit=dict(sha=req['expected']),
                         input_record=dict(encoding='base64', content=b64encode(raw).decode(), type='file',
                                           path=self.path, size=len(raw), sha=blob(raw), url=url),
                         trigger=trigger, run=worker, attempt=worker, release=release, assets=list(assets.values()),
                         asset_repository=dict(full_name=binding['repository'], id=binding['repository_id']),
                         tag=dict(ref='refs/tags/'+tag, url=api+'/git/refs/tags/'+tag,
                                  object=dict(type='commit', sha=binding['anchor'])))
        readers = {name: (Path(delivery.__file__).parent/name).read_bytes() for name in (delivery.READER, delivery.COMMON)}
        pins = {name: blob(data) for name, data in readers.items()}
        collection = dict(worker, status='completed', conclusion='success', repository_id=repo['id'])
        return dict(readers, **{delivery.ORIGINALS: current.encoded(originals)}), pins, collection, originals

    def delivered_detail(self, root, candidate, revision):
        from datetime import datetime, timedelta, timezone
        from zipfile import ZipFile
        from tools import production_remote_delivery as delivery, production_remote_inspect as inspect

        published, get = self.transport((root/self.path).read_bytes(), root)
        record = json.loads(published)
        item = dict(role='detail', candidate=candidate, revision=revision)
        req = dict(format='pw-remote-v2', repository='venomenon328/picross', job=record['puzzle_id'],
                   operation='inspect', main='a'*40, tools='a'*40, expected='b'*40,
                   record_sha256=io.checksum(published), input=dict(items=[item]))
        from tools import production_remote
        production_remote.request(req)
        ctx = delivery.context(req, 'c'*40, 42, 1, 41, 1)
        transport, pins, collection, originals = self.detail_transport(req, ctx, published)
        fresh = delivery.original_binding(originals)[-1]
        directory = self.stage / ctx['request']
        files = directory/'delivery'
        directory.mkdir()
        def read(ref):
            return get(str(ref['asset']['asset_id']), ref['bytes'], binary=True)
        for key, slot in [('ruby', 'A'), ('sweep_b-1', 'B')]:
            sheet = dict(req, input=dict(items=[dict(role='sweep-sheet', candidate=key)]))
            spec, = delivery.sources(sheet, record)
            self.assertEqual(read(spec['source']), self.pixels[slot])
            self.assertIn(key, [r['candidate'] for r in spec['members']])
            self.assertEqual('ruby' in [r['candidate'] for r in spec['members']], slot == 'A')
        with self.assertRaises(ValueError):
            stale = dict(req, input=dict(items=[dict(item, revision=revision+1)]))
            inspect.stage(stale, record, ctx, files, read, lambda: None)
        inspect.stage(req, record, ctx, files, read, lambda: None, transport=transport)
        archive = directory/'artifact.zip'
        output = directory/'checked'
        now = datetime.now(timezone.utc)
        def verify():
            with ZipFile(archive, 'w') as bundle:
                for path in files.iterdir():
                    bundle.write(path, path.name)
            run = dict(id=42, head_sha=req['main'], head_branch='main', repository_id=ctx['repository_id'],
                       head_repository_id=ctx['repository_id'])
            row = dict(id=11, name=delivery.artifact_name(ctx), expired=False, workflow_run=run,
                       created_at=now.isoformat(), expires_at=(now+timedelta(days=1)).isoformat(),
                       size_in_bytes=archive.stat().st_size, digest='sha256:'+io.checksum(archive.read_bytes()))
            return delivery.verify_originals(archive, row, collection, tools=req['tools'], pins=pins,
                                             observations=fresh, output=output)
        grid = files/(candidate+'--grid.png')
        original = grid.read_bytes()
        grid.write_bytes(original[::-1])
        with self.assertRaises(ValueError):
            verify()
        self.assertFalse(output.exists())
        grid.write_bytes(original)
        fresh['work'] = 'f'*40
        with self.assertRaises(ValueError):
            verify()
        fresh['work'] = req['expected']
        manifest = verify()
        report = json.loads((output/(candidate+'--detail.json')).read_bytes())
        self.assertEqual(report['views'], {e['part']: io.checksum((output/e['file']).read_bytes())
                                          for e in manifest['files'] if e['part'] != 'detail'})
        self.assertEqual(report['views'], self.execute_offer(root, detail=dict(candidate=candidate,
                                                                              revision=revision))['views'])
        return report

    def corrected_shortlist(self, root, run):
        ready = self.ready_offer(root, run, False)
        changed = run(parameters=self.amendment(ready, 2))
        run(parameters=self.amendment(changed, 1))
        for key in 'AB':
            raw = (root/self.path).read_bytes()
            self.local(root, self.order(raw, reassess=self.reassessment(raw, key)), raw)
        amended = run(status={})
        self.assertIn('sweep_a-1', amended['fixed_sources'], amended['offer'])
        row = current.findings.subjects(json.loads((root/self.path).read_bytes()))['sweep_a-1']
        matrix = json.loads((root/row['definition']['file']).read_bytes())['solution']
        run(fixed=fixed_plan(amended, 'sweep_a-1', 'ruby', matrix, [(1, 0)]))
        run(screening=self.screening(run(sheet={})))
        run(shortlist=['ruby' if k == 'sweep_a-1' else k for k in ready['shortlist']])

    def test_sweep_closure(self):
        from PIL import Image, ImageDraw
        from tools import production_offer, production_offer_context, production_remote_view
        from tools.puzzle_production import background_contract
        self.enterContext(patch.object(production_remote_view, 'render', self.panels))
        root = self.root('sweep-final')
        json_file(root, 'game/data/background-capability.json',
                  dict(format='picross-runtime-background-capability-v2', enabled=True,
                       runtime_format='picross-runtime-registry-v8', profile_ids=list(background_contract.PROFILES)))
        self.base_commit = self.initial['source']['main_commit'] = commit(root, 'Context capability')
        self.initial['editorial'] = dict(kind='fiction', text='Ein blauer Vogel träumt vom Fliegen.',
                                         sources=[], exception='Kurzer synthetischer Testtext.')
        self.start_offer(root, limit=8)
        self.templates(root)
        def run(**data):
            return self.execute_offer(root, **data)
        self.corrected_shortlist(root, run)
        run(decide=self.detail_choice(run(detail=dict(candidate='ruby', revision=2))))

        def worker(**data):
            order, raw = self.operation(root, context=data)
            published, get = self.transport(raw, root)
            order['source']['published_sha256'] = io.checksum(published)
            return production_offer.worker(order, production_offer.request(order, synthetic=True), published,
                                           root, transport=get, originals=self.stage, synthetic=True)
        def image(i):
            key = 'sky' + str(i)
            png = Image.new('RGBA', (768, 256))
            draw = ImageDraw.Draw(png)
            draw.arc((20, 10, 250 + i*90, 200), 180, 350, fill='black', width=4)
            path = self.stage/(key+'.png')
            png.save(path)
            return dict(id=key, label=key, file=content.ref(path.name, path.read_bytes()),
                        profile=production_offer_context.PROFILE, ground=128, observations=[],
                        review=judgment(current.CRITERIA['background']), rights=self.initial['images'][0]['asset']['rights'])
        images = [image(i) for i in range(3)]
        warning = dict(id='line', criterion='Q-HG04', rule='stroke-quality', result='Warnung',
                       properties='thin arc', context='sky', effect='pale', extent='one stroke',
                       description='Synthetic pale line', method='Dark ground', actor='Test',
                       timestamp_utc='2026-12-26T08:01:00Z')
        hard = dict(warning, id='edge', criterion='H-07', rule='ground')
        images[0]['observations'] = [hard]
        images[0]['review']['H-07']['result'] = 'Warnung'
        worker(images=dict(images=images, policy=dict(count=3, authority=None), correction=None, rounds=0))
        replacement = image(3)
        replacement['review']['Q-HG04']['result'] = 'Warnung'
        replacement['observations'] = [warning]
        correction = dict(basis='sky1', change='Wider arc', continuing=[])
        corrected = worker(images=dict(images=[replacement], policy=None, correction=correction, rounds=1))
        self.assertEqual(corrected['used']['image_corrections'], 1)
        images.append(replacement)
        def accept(row):
            return dict(id=row['id'], target=row['target'], expected=current.findings.binding(row),
                        action='accept', treatment='Keep this arc', **self.owner('Accept the inspected stroke'))
        actions = {r['target']: accept(r) for r in corrected['findings']}
        with self.assertRaises(ValueError):
            worker(decide=dict(background=None, decisions=[], finding_decisions=[actions['sky0']]))
        worker(prepare=[i['id'] for i in images])
        first = True
        for asset in production_offer_context.backgrounds(json.loads((root/self.path).read_bytes())).values():
            assessment = dict(candidate=asset['id'], profile=asset['profile'], original_sha256=asset['file']['sha256'],
                              sha256=asset['prepared']['file']['sha256'], ground=128, observations=[],
                              review=judgment(current.CRITERIA['background']))
            if first:
                first = False
                with self.assertRaises(ValueError):
                    worker(assessment=dict(assessment, profile='picross-background-png2304-v1'))
            worker(assessment=assessment)
        change = self.conclude('sky3', 'background', 'final', 'integration')['decide']
        change['finding_decisions'] = [actions['sky3']]
        preview = worker(preview=change)
        change['decisions'] = [d for d in preview['decisions'] if d['scope'] in ('background', 'final', 'integration')]
        order, raw = self.operation(root, context=dict(decide=change))
        published, get = self.transport(raw, root)
        order['source']['published_sha256'] = io.checksum(published)
        def choose():
            return production_offer.worker(order, production_offer.request(order, synthetic=True), published,
                                           root, transport=get, synthetic=True)
        def pause(point):
            if point == 'discard':
                raise OSError('pause')
        with patch.object(current, 'checkpoint', pause), self.assertRaisesRegex(OSError, 'pause'):
            choose()
        result = choose()
        self.assertEqual(result['decisions'], preview['decisions'])
        self.assertEqual(list(result['backgrounds']), ['sky3'])
        self.assertEqual(result['state'], 'editorially_approved')
        revoked = dict(actions['sky3'], action='revoke', timestamp_utc='2026-12-26T11:00:00Z')
        again = worker(decide=dict(background=None, decisions=[], finding_decisions=[revoked]))
        self.assertEqual(again['state'], 'background_review')
        self.assertIsNone(again['selected']['background'])
        confirm = self.conclude('sky3', 'background', 'final', 'integration')['decide']
        confirm['finding_decisions'] = [dict(actions['sky3'], timestamp_utc='2026-12-26T12:00:00Z')]
        worker(decide=confirm)
        self.register_offer(root, worker=True)

    def direct_context(self, category='test'):
        from tools import production_remote_view
        self.initial['category_id'] = category
        self.enterContext(patch.object(production_remote_view, 'render', self.panels))
        root = self.root('direct-final')
        self.base_commit = self.initial['source']['main_commit'] = git(root, 'rev-parse', 'HEAD')
        self.initial['editorial'] = dict(kind='fiction', text='Ein blauer Vogel träumt vom Fliegen.',
                                         sources=[], exception='Kurzer synthetischer Testtext.')
        self.start_offer(root, limit=2)
        def run(**data):
            return self.execute_offer(root, **data)
        run(direct=self.direct_input(root))
        run(screening=self.screening(run(sheet={})))
        run(shortlist=['d1'])
        target = dict(candidate='d1', revision=1)
        blocked = self.detail_choice(run(detail=target), subset=True)
        blocked['assessment']['review']['Q-H01']['result'] = 'nicht geprüft'
        self.assertTrue(run(decide=blocked)['errors'])
        with self.assertRaises(ValueError):
            run(context=self.conclude('standard', 'background'))
        run(decide=self.detail_choice(run(detail=target), subset=True))
        return root, run

    def test_none_closure(self):
        from tools import production_offer
        root, run = self.direct_context()
        with self.assertRaises(ValueError):
            run(context=self.conclude(None, 'final', 'integration'))
        value = self.conclude('none', 'background', 'final', 'integration')
        stale = deepcopy(value)
        stale['decide']['decisions'][1]['binding'] = '0'*64
        with self.assertRaises(ValueError):
            run(context=stale)
        self.assertIsNone(run(status={})['selected']['background'])
        args = self.operation(root, context=value)
        def stop(point):
            if point == 'journal':
                raise OSError('pause')
        with patch.object(current, 'checkpoint', stop), self.assertRaises(OSError):
            production_offer.local(*args, root, synthetic=True)
        with self.assertRaises(ValueError):
            run(context=self.conclude('standard', 'background'))
        result = production_offer.local(*args, root, synthetic=True)
        self.assertEqual(result['selected']['background'], 'none')
        self.assertFalse(result['backgrounds'])
        self.assertEqual(result['state'], 'editorially_approved')
        self.assertEqual(run(context=dict(edit=self.initial['editorial']))['state'], 'content_ready')

    def test_direct_closure(self):
        from tools import production_offer
        root, run = self.direct_context(None)
        self.assertEqual(run(context=self.conclude('standard', 'background'))['state'], 'content_ready')
        prior = json.loads((root/self.path).read_bytes())
        with self.assertRaises(ValueError):
            run(context=self.conclude(None, 'final'))
        category = dict(self.conclude(None)['decide'], category_id='test')
        with self.assertRaises(ValueError):
            run(context=dict(decide=dict(category, category_id='foreign')))
        stale = self.operation(root, context=dict(decide=category))
        run(context=dict(preview=category))
        self.assertEqual(json.loads((root/self.path).read_bytes()), prior)
        run(context=dict(decide=category))
        after = json.loads((root/self.path).read_bytes())
        self.assertEqual(after['info']['subject']['category_id'], 'test')
        self.assertEqual(after['info']['generation'], prior['info']['generation'] + 1)
        for field in ('selected', 'decisions', 'assets', 'rasters'):
            self.assertEqual(after[field], prior[field])
        with self.assertRaises(ValueError):
            production_offer.local(*stale, root, synthetic=True)
        with self.assertRaises(ValueError):
            run(context=dict(decide=category))
        proposal = dict(self.initial['editorial'], text='Der Vogel fliegt über die Wolken.')
        run(context=dict(suggest=proposal))
        with self.assertRaises(ValueError):
            run(context=self.conclude(None, 'final'))
        run(context=dict(edit=proposal))
        self.assertEqual(run(context=self.conclude(None, 'final'))['state'], 'content_ready')
        self.assertEqual(run(context=self.conclude(None, 'integration'))['state'], 'editorially_approved')
        self.register_offer(root)

    def test_context_boundary(self):
        from tools import production_offer, production_remote_view
        self.enterContext(patch.object(production_remote_view, 'render', self.panels))
        for limit, key in [(8, 'd1'), (5, 'sweep_a-1'), (5, 'd2')]:
            root = self.root(key)
            self.start_offer(root, limit=limit)
            self.templates(root)

            def run(**data):
                return self.execute_offer(root, **data)

            combined = key == 'd2'
            report = self.short_offer(root, run) if combined else self.ready_offer(root, run, limit == 5)
            raw = (root/self.path).read_bytes()
            info = run(detail=dict(candidate=key, revision=1))
            self.assertEqual(raw, (root/self.path).read_bytes())
            self.assertEqual('template' in info['originals'], key.startswith('sweep'))
            choice = self.detail_choice(info, subset=combined)
            order, previous = self.operation(root, decide=choice)
            result = production_offer.local(order, previous, root, synthetic=True)
            self.assertEqual(result['state'], 'background_review', result.get('errors'))
            self.assertEqual(result['used'], report['used'])
            self.assertEqual(result['selected']['raster'], key)
            self.assertIsNone(result['selected']['motif'])
            self.assertEqual(run(status={})['chain'], result['chain'])
            self.assertEqual(production_offer.local(order, previous, root, synthetic=True)['status'], 'reused')
            self.assertEqual(len(json.loads((root/self.path).read_bytes())['rasters']), 1)
            with self.assertRaises(ValueError):
                run(sheet={})

    def test_ready_template_intake(self):
        for partial in (False, True):
            root = self.root('ready' + str(partial))
            self.start_offer(root, limit=5 if partial else 8)
            self.templates(root)
            self.check_ready_changes(root, lambda **data: self.execute_offer(root, **data), partial, bound=False)

    def check_ready_changes(self, root, run, partial, *, bound):
        def intake(raw, **fields):
            order = self.order(raw, **fields)
            if bound:
                published, get = self.transport(raw, root)
                order['source']['published_sha256'] = io.checksum(published)
                delivery = self.delivery(order, raw)

                def submit():
                    return self.build(order, self.stage, root, synthetic=True, predecessor=published, transport=get,
                                      delivery=(current.encoded(delivery), delivery['delivery_id']+'.json'))
            else:
                def submit():
                    return self.local(root, order, raw)

            def interrupt(name):
                if name == ('record' if bound else 'journal'):
                    raise InterruptedError

            with patch.object(current, 'checkpoint', interrupt), self.assertRaises(InterruptedError):
                submit()
            saved = submit()
            self.assertEqual(submit()['status'], 'reused')
            report = run(status={})
            self.assertEqual(report['offer'], saved['offer'])
            return report

        ready = self.ready_offer(root, run, partial)
        self.assertTrue(ready['offer']['ready'])
        raw = (root/self.path).read_bytes()
        failed = dict(correction=ready['pair'][0], images=[], image_corrections=1)
        for invalid in (dict(failed, image_corrections=0), dict(failed, correction=dict(ready['pair'][0], revision=2)),
                        dict(failed, assignment=self.assignment(ready, 'B', 'A'))):
            with self.assertRaises(ValueError):
                self.local(root, self.order(raw, **invalid), raw)

        def check_correction(before, order):
            saved = intake((root/self.path).read_bytes(), **order)
            self.assertEqual(saved['used'], dict(before['used'], image_corrections=order['image_corrections']))
            for field in ('pair', 'shortlist', 'valid', 'candidates'):
                self.assertEqual(saved[field], before[field])
            self.assertEqual(saved['selection_revision'], before['selection_revision'] + 1)
            self.assertEqual(saved['offer']['ready'], not partial)
            if partial:
                consent = dict(shortlist=before['shortlist'], subset_binding=before['offer']['subset_binding'],
                               declaration=self.owner('Accept five after correction'))
                with self.assertRaises(ValueError):
                    run(accept_subset=consent)
                consent['subset_binding'] = saved['offer']['subset_binding']
                saved = run(accept_subset=consent)
                self.assertTrue(saved['offer']['subset_accepted'])
            return saved

        charged = check_correction(ready, failed)
        self.assertEqual(charged['templates'], ready['templates'])
        raw = (root/self.path).read_bytes()
        image = self.extra(raw)
        image['asset']['label'] = 'Korrektur von A · Wider bird'
        success = dict(correction=charged['pair'][0], images=[image], image_corrections=2)
        for invalid in (dict(images=[image], image_corrections=2),
                        dict(success, correction=charged['pair'][1]),
                        dict(success, images=[dict(image, preview_sha256='0'*64)])):
            with self.assertRaises(ValueError):
                self.local(root, self.order(raw, **invalid), raw)
        added = check_correction(charged, success)
        ref = dict(id='C', revision=1, binding=image['binding'], sha256=io.checksum(self.pixels['C']))
        self.assertEqual(added['templates'], dict(ready['templates'], C=dict(reference=ref, blocker=None)))
        self.assertTrue(added['offer']['ready'])
        changed = run(assign=self.assignment(added, 'C', 'B'))
        self.assertEqual(changed['pair'], [ref, ready['pair'][1]])
        self.assertEqual(changed['used'], added['used'])
        run(assign=self.assignment(changed, 'A', 'B'))

        raw = (root/self.path).read_bytes()
        negative = self.negative_assessment(raw)
        stale = dict(negative['findings'][0], content='0'*64)
        for bad in (dict(negative, findings=[stale]), dict(negative, preview_sha256='0'*64),
                    dict(negative, binding=ready['pair'][0]['binding'])):
            with self.assertRaises(ValueError):
                self.local(root, self.order(raw, reassess=bad), raw)
        blocked = intake(raw, reassess=negative)
        self.assertEqual(blocked['used'], added['used'])
        self.assertNotIn('sweep', blocked['actions'])
        self.assertTrue(blocked['templates']['A']['blocker'])
        self.assertEqual(blocked['pair'][0]['revision'], 2)
        self.assertEqual(set(blocked['offer']['conflicts']), {'sweep_a-1', 'sweep_a-2'})
        self.assertEqual(blocked['valid'], [k for k in ready['valid'] if not k.startswith('sweep_a')])
        self.assertFalse(blocked['offer']['ready'])
        raw = (root/self.path).read_bytes()
        with self.assertRaises(ValueError):
            self.local(root, self.order(raw, reassess=negative), raw)
        job = json.loads(raw)
        row, = job['findings']
        current.findings.declare(row, expected=current.findings.binding(row), action='accept',
                                 treatment='Keep feather', actor='Test owner',
                                 timestamp_utc='2026-12-26T10:02:00Z', statement='Accept detail loss')
        asset = current.findings.subjects(job)['A']
        positive = dict(self.reassessment(raw, 'A'), findings=[row],
                        binding=self.offers.template_binding(job, asset, 3))
        restored = intake(raw, reassess=positive)
        self.assertEqual(restored['pair'][0]['revision'], 3)
        self.assertIsNone(restored['templates']['A']['blocker'])
        self.assertEqual(restored['valid'], blocked['valid'])
        self.assertEqual(restored['offer']['conflicts'].keys(), blocked['offer']['conflicts'].keys())
        self.assertFalse(restored['offer']['ready'])
        if partial:
            with self.assertRaises(ValueError):
                run(accept_subset=dict(shortlist=added['shortlist'], subset_binding=added['offer']['subset_binding'],
                                       declaration=self.owner('Accept five after correction')))
        else:
            fresh = run(sweep=self.sweep_input(root, 'A', 1))
            self.assertIn('sweep_a-3', fresh['candidates'])

    def test_replace_swept_source(self):
        root = self.root('replace')
        self.start_offer(root)
        self.templates(root)

        def run(**data):
            return self.execute_offer(root, **data)

        full = self.ready_offer(root, run, partial=False)
        self.assertTrue(full['offer']['ready'])
        raw = (root/self.path).read_bytes()
        self.local(root, self.order(raw, images=[self.extra(raw)]), raw)
        added = run(status={})
        for field in ('offer', 'pair', 'selection_revision', 'used', 'candidates'):
            self.assertEqual(full[field], added[field])
        swap = self.assignment(added, 'C', 'B')
        for bad in (dict(swap, previous=swap['pair']), dict(swap, assessment=True),
                    self.assignment(added, 'B', 'B'), self.assignment(added, 'A', 'B')):
            with self.assertRaises(ValueError):
                run(assign=bad)
        changed = run(assign=swap)
        self.assertEqual(changed['shortlist'], full['shortlist'])
        self.assertEqual(set(changed['offer']['conflicts']), {'sweep_a-1', 'sweep_a-2'})
        self.assertEqual(changed['valid'], ['d1', 'd2', 'sweep_b-1', 'sweep_b-2'])
        self.assertEqual(changed['candidates'], full['candidates'])
        self.assertEqual(changed['used'], full['used'])
        new = run(sweep=self.sweep_input(root, 'A', 2))
        self.assertEqual(new['candidates']['sweep_a-3']['origin']['source'], 'C')
        self.assertFalse(run(screening=self.screening(run(sheet={})))['offer']['ready'])
        result = run(shortlist=changed['valid'] + ['sweep_a-3', 'sweep_a-4'])
        self.assertTrue(result['offer']['complete'], result['offer'])
        raw = (root/self.path).read_bytes()
        update = self.reassessment(raw, 'C')
        self.local(root, self.order(raw, reassess=update), raw)
        stale = run(status={})
        self.assertEqual(stale['valid'], changed['valid'])
        self.assertEqual(stale['pair'][0]['revision'], 2)
        again = run(sweep=self.sweep_input(root, 'A', 1))
        self.assertEqual(again['candidates']['sweep_a-5']['screening'], 'fehlt')
        self.assertFalse(again['sweep']['duplicates'])

    def amendment(self, report, count):
        option = deepcopy(report['corridor'])
        mode = 'mono' if count == 1 else 'color'
        amendments = {}
        if mode != option['mode']:
            amendments['mode'] = dict(before=option['mode'], after=mode)
        option['mode'] = mode
        option['constraints']['foreground_colors']['target'] = count
        return dict(source=report['parameter_source'], approved=option, amendments=amendments,
                    declaration=self.owner(f'Change the fixed mode to {mode} with exactly {count} colors'))

    def palette_plan(self, root, report, key, output, colors, mapping, cells):
        job = json.loads((root/self.path).read_bytes())
        row = current.findings.subjects(job)[key]
        definition = json.loads((root / row['definition']['file']).read_bytes())
        plan = fixed_plan(dict(fixed_sources=report['palette_sources']), key, output, definition['solution'], [])
        for field in ('crop', 'edits', 'max_changes'):
            del plan[field]
        return dict(plan, expected_palette=definition['palette'], plan_sha256=None,
                    target=dict(colors=colors, mapping=mapping, cells=cells, matrix=None))

    def test_palette_repair_and_profile(self):
        from tools import production_offer as step
        root = self.root('palette-repair')
        self.start_offer(root)
        data = self.profile_input(root)
        matrix = data['drafts'][0]['cells']
        report = self.execute_offer(root, direct=data)
        plan = self.palette_plan(root, report, 'd1', 'dark', ['#222244'], [1], [])
        order, raw = self.operation(root, palette=plan)
        plan['plan_sha256'] = step.local(order, raw, root, synthetic=True)['palette']['plan_hash']
        stalled = step.local(order, raw, root, synthetic=True)
        self.assertEqual(stalled['palette']['outcome'], 'stalled')
        self.assertNotIn('dark', stalled['offer']['eligible'])
        hit = self.execute_offer(root, repair=repair_plan(stalled, 'dark', matrix))
        self.assertEqual(hit['repair']['outcome'], 'found')
        profile = dict(source=hit['fixed_sources']['dark'], profile='paired', rationale='Check the dark wing')
        solved = self.execute_offer(root, profile_check=profile)
        self.assertTrue(solved['profile_check']['certified'])
        self.assertIn('wing', solved['fixed_sources'])
        color = self.execute_offer(root, parameters=self.amendment(solved, 2))
        self.assertIn('wing', color['palette_sources'])
        self.assertNotIn('dark', color['fixed_sources'])

    def test_palette_on_partial_and_protected_crop(self):
        from tools import production_offer as step
        root = self.root('partial-palette')
        self.start_offer(root, limit=3)

        def run(**data):
            return self.execute_offer(root, **data)

        data = self.direct_input(root)
        row = data['drafts'][0]
        matrix = [[0] + [1]*7 for _ in range(6)]
        row.update(cells=matrix, protected=[dict(feature='beak', x=1, y=0, value=1)])
        report = run(direct=dict(data, drafts=[row]))
        plan = self.palette_plan(root, report, 'd1', 'lighter', ['#bb7733'], [1], [])
        plan['cells'][0][1] = True
        plan['feature_cells'][0]['cells'] = [[0, 0], [1, 0]]
        plan['mask_sha256'] = self.offers.mask_hash(plan['source'], plan['cells'], plan['feature_cells'])
        with self.assertRaisesRegex(ValueError, 'Protected'):
            run(palette=dict(plan, target=dict(plan['target'], cells=[dict(row=1, column=1, id=1)])))
        order, raw = self.operation(root, palette=plan)
        plan['plan_sha256'] = step.local(order, raw, root, synthetic=True)['palette']['plan_hash']
        changed = step.local(order, raw, root, synthetic=True)
        crop = fixed_plan(changed, 'lighter', 'trim', matrix, [], crop=[1, 0, 8, 6], point=(1, 0))
        with self.assertRaisesRegex(ValueError, 'inherited'):
            run(fixed=crop)
        fixed = fixed_plan(changed, 'lighter', 'corner', matrix, [(0, 5)], point=(1, 0))
        for field in ('cells', 'feature_cells'):
            fixed[field] = plan[field]
        fixed['mask_sha256'] = self.offers.mask_hash(fixed['source'], fixed['cells'], fixed['feature_cells'])
        run(fixed=fixed)
        run(screening=self.single_screen(run(sheet={}), 'corner'))
        short = run(shortlist=['corner'])
        consent = dict(shortlist=['corner'], subset_binding=short['offer']['subset_binding'],
                       declaration=self.owner('Accept the corner alone'))
        self.assertTrue(run(accept_subset=consent)['offer']['ready'])
        update = self.amendment(short, 1)
        update['approved']['constraints']['width'] = dict(kind='exact', target=8, minimum=None, maximum=None)
        updated = run(parameters=update)
        self.assertFalse(updated['offer']['ready'])
        with self.assertRaises(ValueError):
            run(palette=self.palette_plan(root, updated, 'corner', 'exhausted', ['#332211'], [1], []))
        run(screening=self.single_screen(run(sheet={}), 'corner'))
        fresh = run(shortlist=['corner'])
        with self.assertRaises(ValueError):
            run(accept_subset=consent)
        self.assertTrue(run(accept_subset=dict(consent, subset_binding=fresh['offer']['subset_binding'],
                                              declaration=self.owner('Accept the new display')))['offer']['ready'])

    def test_palette_capacity(self):
        root = self.root('capacity')
        self.start_offer(root)
        self.palette_capacity(root, worker=False)

    def palette_capacity(self, root, *, worker):
        from tools import production_offer as step
        from tools.puzzle_production import current_tools
        report = self.execute_offer(root, direct=self.direct_input(root))
        path = root/self.path
        for limit in ('LIMIT', 'DATA_LIMIT', 'JOURNAL_LIMIT', None):
            plan = self.palette_plan(root, report, 'd1', 'ruby', ['#882211'], [1], [])
            order, raw = self.operation(root, palette=plan)
            previous = json.loads(raw)
            if worker:
                published, get = self.transport(raw, root)
                order['source']['published_sha256'] = io.checksum(published)

            def call():
                if worker:
                    return step.worker(order, step.request(order, synthetic=True), published,
                                       root, transport=get, synthetic=True)
                return step.local(order, raw, root, synthetic=True)

            # Move one real resource boundary close to the valid predecessor.
            # Leave space for the plan or definition alone and for a zero-file abort.
            preview = call()['palette']
            plan['plan_sha256'] = preview['plan_hash']
            bounds = {'LIMIT': len(raw) + len(current.encoded(plan)) + 128,
                      'DATA_LIMIT': sum(r['bytes'] for r in current.references(previous))
                                    + len(current.encoded(preview['after']['definition'])) + 1,
                      'JOURNAL_LIMIT': 2 * len(raw) + 2048}
            self.assertEqual(path.read_bytes(), raw)

            def interrupt(phase):
                if phase == 'journal':
                    raise InterruptedError

            with patch.object(current, limit or 'LIMIT', bounds.get(limit, current.LIMIT)):
                with patch.object(current_tools, 'raster', wraps=current_tools.raster) as certify:
                    if limit == 'JOURNAL_LIMIT':
                        with patch.object(current, 'checkpoint', interrupt), self.assertRaises(InterruptedError):
                            call()
                        self.assertEqual(path.read_bytes(), raw)
                    result = call()
                    certify.assert_called_once()
                saved = path.read_bytes()
                self.assertEqual(io.checksum(saved), result['record_sha256'])
                with patch.object(current_tools, 'raster', side_effect=AssertionError('second charge')):
                    self.assertEqual(call(), dict(result, status='reused'))
                self.assertEqual(path.read_bytes(), saved)
            used = report['used']
            self.assertEqual(result['used'], dict(used, raster_candidates=used['raster_candidates'] + 1))
            self.assertEqual(result['palette']['outcome'], 'aborted' if limit else 'solved', result['palette'])
            if limit:
                reason = {'LIMIT': 'metadata', 'DATA_LIMIT': 'resources', 'JOURNAL_LIMIT': 'journal'}
                self.assertIn(reason[limit], result['palette']['reason'])
                self.assertEqual(json.loads(saved)['rasters'], previous['rasters'])
                self.assertFalse((path.parent.parent/'data'/'ruby').exists())
            else:
                self.assertTrue(result['candidates']['ruby']['certified'])
            report = result

    def test_palette_amendment(self):
        from tools import production_offer as step
        from tools.puzzle_production import editor_cli
        root = self.root('changes')
        self.start_offer(root)

        def run(**data):
            return self.execute_offer(root, **data)

        def apply(plan):
            original = (root/self.path).read_bytes()
            order, raw = self.operation(root, palette=plan)
            preview = step.local(order, raw, root, synthetic=True)['palette']
            self.assertIn(preview['plan_hash'], editor_cli.palette_paper(preview))
            self.assertEqual((root/self.path).read_bytes(), original)
            plan['plan_sha256'] = preview['plan_hash']
            with self.assertRaises(ValueError):
                run(palette=plan)  # different request ID
            result = step.local(order, raw, root, synthetic=True)
            retry = result if result['status'] == 'no-op' else dict(result, status='reused')
            self.assertEqual(step.local(order, raw, root, synthetic=True), retry)
            return result, preview

        initial = run(direct=self.direct_input(root))
        plan = self.palette_plan(root, initial, 'd1', 'ruby', ['#882211'], [1], [])
        for invalid in (dict(expected_palette=[]), dict(target=dict(plan['target'], mapping=[2])),
                        dict(target=dict(plan['target'], colors=['#ff000080'])), dict(output='d2')):
            with self.assertRaises(ValueError):
                run(palette=dict(plan, **invalid))
        rgb, preview = apply(plan)
        self.assertEqual(rgb['palette']['outcome'], 'solved', rgb['palette'])
        self.assertEqual(preview['before']['definition']['rows'], preview['after']['definition']['rows'])
        self.assertEqual(rgb['candidates']['ruby']['revision'], 2)
        self.assertTrue(rgb['candidates']['ruby']['certified'])
        self.assertEqual(rgb['used']['raster_candidates'], 3)
        duplicate, _ = apply(dict(plan, output='copy', plan_sha256=None))
        self.assertEqual(duplicate['palette']['duplicate'], 'ruby')
        noop, _ = apply(dict(plan, output='same', plan_sha256=None,
                             target=dict(plan['target'], colors=['#202020'])))
        self.assertEqual(noop['used'], duplicate['used'])
        run(screening=self.screening(run(sheet={})))
        change = self.amendment(initial, 2)
        for invalid in (dict(amendments={}), dict(source=dict(change['source'], previous='0'*64)),
                        dict(approved=dict(change['approved'], mode='mono'))):
            with self.assertRaises(ValueError):
                run(parameters=dict(change, **invalid))
        color = run(parameters=change)
        self.assertFalse(color['fixed_sources'])
        self.assertEqual(color['used'], duplicate['used'])
        self.assertFalse(color['offer']['eligible'])
        with self.assertRaises(ValueError):
            run(parameters=change)
        with self.assertRaises(ValueError):
            run(screening=self.screening(run(sheet={})))
        plan = self.palette_plan(root, color, 'ruby', 'split', ['#882211', '#00ccff'], [1],
                                 [dict(row=1, column=8, id=2)])
        for cells in ([], [dict(row=1, column=1, id=2)], [dict(row=0, column=1, id=2)]):
            with self.assertRaises(ValueError):
                run(palette=dict(plan, target=dict(plan['target'], cells=cells)))
        split, views = apply(plan)
        self.assertEqual(split['candidates']['split']['mode'], 'color')
        self.assertNotEqual(views['before']['definition']['rows'], views['after']['definition']['rows'])
        self.assertEqual(len(views['after']['assessment']['pairs']), 1)
        full = self.palette_plan(root, split, 'split', 'close', ['#882211', '#882212'], None, None)
        full['target']['matrix'] = views['after']['definition']['solution']
        negative, warned = apply(full)
        self.assertEqual(warned['after']['assessment']['status'], 'negative')
        self.assertIn('palette', negative['offer']['rejected']['close'])
        self.assertNotIn('close', negative['offer']['eligible'])
        forged = json.loads((root/self.path).read_bytes())
        forged['rasters'][-1]['origin']['fixed']['target']['colors'][0] = '#abcdef'
        with self.assertRaises(ValueError):
            current.check_transition(json.loads((root/self.path).read_bytes()), forged)
        forged = json.loads((root/self.path).read_bytes())
        next(iter(forged['offer']['history'].values()))['corridor']['mode'] = 'color'
        with self.assertRaises(ValueError):
            current.validate(forged, synthetic=True)
        self.assertEqual(run(screening=self.single_screen(run(sheet={}), 'split'))['offer']['eligible'],
                         {'split': 'direct'})
        self.assertEqual(run(shortlist=['split'])['valid'], ['split'])
        back = run(parameters=self.amendment(split, 1))
        self.assertFalse(back['valid'])
        self.assertNotEqual(initial['fixed_sources']['d1'], back['fixed_sources']['d1'])
        self.assertEqual(back['candidates']['d1']['origin'], initial['candidates']['d1']['origin'])
        merged, _ = apply(self.palette_plan(root, back, 'split', 'merged', ['#334455'], [1, 1], []))
        self.assertEqual(merged['candidates']['merged']['revision'], 4)
        self.assertIsNone(merged['selected']['raster'])
        self.assertIn('d1', run(screening=self.single_screen(run(sheet={}), 'd1'))['offer']['eligible'])

    def single_screen(self, report, key):
        data = self.screening(report)
        data['verdicts'] = [v for v in data['verdicts'] if v['candidate'] == key]
        return data

    def test_fixed_crop_and_replay(self):
        from tools.puzzle_production import raster_inputs, current_tools

        root = self.root('fixed')
        self.start_offer(root, limit=6)

        def run(**data):
            return self.execute_offer(root, **data)

        direct = self.direct_input(root)
        row = direct['drafts'][0]
        matrix = [[0, 0] + [1]*6 for _ in range(6)]
        row.update(cells=matrix, protected=[dict(feature='beak', x=2, y=0, value=1)])
        report = run(direct=dict(direct, drafts=[row]))
        plan = fixed_plan(report, 'd1', 'trim', matrix, [], crop=[1, 0, 8, 6], point=(2, 0))
        original = (root/self.path).read_bytes()
        for field in ('revision', 'definition_sha256', 'origin_sha256', 'matrix_sha256', 'proof_sha256',
                      'parameters_sha256', 'reveal_sha256'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                run(fixed=dict(plan, source=dict(plan['source'], **{field: 2 if field == 'revision' else '0'*64})))
        edit = dict(x=1, y=1, before=0, after=1)
        for changes in (dict(crop=[3, 0, 8, 6]), dict(feature_cells=[]), dict(mask_sha256='0'*64),
                        dict(cells=[[False]]), dict(edits=[edit, edit], max_changes=2),
                        dict(edits=[dict(edit, before=1, after=0)], max_changes=1),
                        dict(edits=[dict(edit, x=0)], max_changes=1), dict(extra=True)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                run(fixed=dict(plan, **changes))
        unanchored = deepcopy(plan)
        unanchored['feature_cells'][0]['cells'] = [[3, 0]]
        unanchored['cells'][0][3] = True
        unanchored['mask_sha256'] = self.offers.mask_hash(plan['source'], unanchored['cells'], unanchored['feature_cells'])
        with self.assertRaisesRegex(ValueError, 'anchor'):
            run(fixed=unanchored)
        with self.assertRaises(ValueError):
            run(fixed={k: v for k, v in plan.items() if k != 'protection'})
        locked = deepcopy(plan)
        locked['cells'][2][0] = True
        locked['mask_sha256'] = self.offers.mask_hash(locked['source'], locked['cells'], locked['feature_cells'])
        with self.assertRaises(ValueError):
            run(fixed=locked)
        self.assertEqual((root/self.path).read_bytes(), original)
        noop = run(fixed=dict(plan, crop=[0, 0, 8, 6]))
        self.assertFalse(noop['fixed']['started'])
        self.assertEqual((root/self.path).read_bytes(), original)
        trimmed = run(fixed=plan)
        card = trimmed['candidates']['trim']
        self.assertEqual((card['width'], card['revision'], card['screening']), (7, 2, 'fehlt'))
        self.assertEqual(card['origin']['protected'][0]['x'], 1)
        self.assertTrue(card['certified'] and card['difficulty'])
        with self.assertRaisesRegex(ValueError, 'freshly screened'):
            run(shortlist=['trim'])
        with self.assertRaises(ValueError):
            run(fixed=dict(locked, output='other', crop=[0, 0, 8, 6]))
        duplicate = run(fixed=dict(plan, output='other'))
        self.assertEqual(duplicate['fixed']['duplicate'], 'trim')
        self.assertEqual(duplicate['candidates'], trimmed['candidates'])
        combined = fixed_plan(trimmed, 'trim', 'both', [line[1:] for line in matrix],
                              [(6, 5)], crop=[1, 0, 7, 6], point=(1, 0))
        with patch.object(current_tools, 'raster', side_effect=ValueError('Proof failed')):
            failed = run(fixed=combined)
        self.assertEqual(failed['fixed']['reason'], 'Proof failed')
        self.assertEqual(failed['candidates'], trimmed['candidates'])
        corrected = run(fixed=combined)
        card = corrected['candidates']['both']
        self.assertEqual((card['width'], card['revision'], card['origin']['source']), (6, 3, 'trim'))
        self.assertEqual(card['origin']['protected'][0]['x'], 0)
        self.assertEqual(corrected['used'], dict(raster_candidates=5, image_corrections=0, repair_rounds=0))
        run(screening=self.screening(run(sheet={})))
        self.assertEqual(run(shortlist=['both'])['valid'], ['both'])

        # Even with fresh, internally consistent origin and screening hashes the edits must replay.
        bad = json.loads((root/self.path).read_bytes())
        successor = bad['rasters'][-1]
        data = successor['origin']
        data['fixed']['edits'][0]['y'] = 4
        successor['origin'] = self.offers.origin(bad, successor, 'correction', data['palette'], data['protected'],
                                                ('trim', card['origin']['fixed']['source']['origin_sha256']),
                                                fixed=data['fixed'])
        successor['screening']['binding'] = raster_inputs.screening_binding(bad, successor)
        checked = current.Checked(bad, lambda n, limit: io.read(root, n, limit), synthetic=True)
        self.assertIn('Different fixed successor', checked.offer_result['rejected']['both'])
        bad['qualification']['facts'] = checked.facts
        raw = current.encoded(bad)
        self.assertIn('both', self.offers.reopen(raw, io.checksum(raw), lambda n, limit: io.read(root, n, limit))['rejected'])
        with self.assertRaises(ValueError):
            current.build(dict(format=current.REQUEST, expected=io.checksum((root/self.path).read_bytes()),
                               record=bad, files=[]), self.stage, root, synthetic=True)

    def test_fixed_exact_axis_and_edit_permission(self):
        root = self.root('exact')
        values = self.values()
        values.update(width=dict(kind='exact', target=8, minimum=None, maximum=None), cell_edits=False)
        with patch.object(self, 'values', return_value=values):
            self.start_offer(root)
        data = self.direct_input(root)
        matrix = [[1]*7 + [0] for _ in range(6)]
        data['drafts'] = [dict(data['drafts'][0], cells=matrix)]
        report = self.execute_offer(root, direct=data)
        for edits, crop in [([], [0, 0, 7, 6]), ([(2, 0)], None)]:
            plan = fixed_plan(report, 'd1', 'wing', matrix, edits, crop=crop)
            with self.assertRaisesRegex(ValueError, 'Unapproved empty-edge crop|Cell edits not approved'):
                self.execute_offer(root, fixed=plan)
        self.assertEqual(self.execute_offer(root, status={})['used'], report['used'])

    def test_fixed_accepted_subset(self):
        root = self.root('subset-fixed')
        self.start_offer(root, limit=5)
        self.templates(root)

        def run(**data):
            return self.execute_offer(root, **data)

        ready = self.ready_offer(root, run, True)
        matrix = self.direct_input(root)['drafts'][0]['cells']
        plan = fixed_plan(ready, 'd1', 'wing', matrix, [(1, 0)])
        with self.assertRaisesRegex(ValueError, 'budget exhausted'):
            run(fixed=plan)
        self.assertEqual(run(status={})['offer'], ready['offer'])
        raised = run(fixed_budget=dict(source=plan['source'], raise_budget=dict(
            previous=5, limit=6, declaration=self.owner('One more attempt to fix the wing'))))
        self.assertFalse(raised['offer']['ready'])
        result = run(fixed=plan)
        self.assertEqual(result['shortlist'], ready['shortlist'])
        self.assertFalse(result['offer']['subset_accepted'])
        self.assertNotEqual(result['offer']['subset_binding'], ready['offer']['subset_binding'])

    def test_local_offer_recovery(self):
        from tools import production_offer as offer
        root = self.root('retry')
        self.start_offer(root)

        def execute(order, raw):
            return offer.local(order, raw, root, synthetic=True)

        check_offer_recovery(self, root, lambda **data: self.operation(root, **data), execute)

    def test_direct_before_templates_and_shortlist(self):
        from tools import production_offer
        root = self.root('direct')
        self.start_offer(root)
        data = self.direct_input(root)
        order, raw = self.operation(root, direct=data)
        with self.assertRaises(ValueError):
            production_offer.local(order, raw, root)
        result = production_offer.local(order, raw, root, synthetic=True)
        self.assertEqual(result['offer']['missing'], dict(direct=2, A=2, B=2))
        self.assertEqual(len(result['candidates']), 2, result['direct'])
        self.assertEqual(production_offer.local(order, raw, root, synthetic=True)['status'], 'reused')
        ratings = self.screening(self.execute_offer(root, sheet={}))
        before = self.execute_offer(root, screening=ratings)
        self.templates(root)
        self.assertEqual(data, self.direct_input(root))
        with self.assertRaises(ValueError):
            self.execute_offer(root, screening=ratings)
        for slot in 'AB':
            sweep = self.sweep_input(root, slot)
            with self.assertRaises(ValueError):
                self.execute_offer(root, sweep=dict(sweep, slot='B' if slot == 'A' else 'A'))
            result = self.execute_offer(root, sweep=sweep)
            self.assertEqual(result['candidates']['d1'], before['candidates']['d1'])
        with self.assertRaises(ValueError):
            self.execute_offer(root, sweep=dict(sweep, revision=2))
        self.assertEqual(len(result['candidates']), 8)
        self.assertEqual(len(result['offer']['eligible']), 2)
        ratings = self.screening(self.execute_offer(root, sheet={}))
        ratings['verdicts'][2]['outcome'] = 'Verwerfen'
        ratings['verdicts'][5]['outcome'] = 'Korrekturbedarf'
        self.execute_offer(root, screening=ratings)
        ids = ['d1', 'd2', 'sweep_a-1', 'sweep_a-2', 'sweep_b-1', 'sweep_b-2']
        for invalid in [ids[:-1], ids[:-1]+['d1'], ids[:-1]+['sweep_a-3'], ids[:-1]+['sweep_b-3']]:
            self.assertFalse(self.execute_offer(root, shortlist=invalid)['offer']['ready'])
        result = self.execute_offer(root, shortlist=ids)
        self.assertTrue(result['offer']['ready'], result['offer'])
        self.assertEqual(result['offer']['remaining'], 12)
        self.assertEqual(result['state'], 'reveal_review')
        self.assertIsNone(result['selected']['raster'])
        with self.assertRaises(ValueError):
            production_offer.local(order, raw, root, synthetic=True)

    def short_offer(self, root, run):
        run(direct=self.direct_input(root))
        for slot, count in [('A', 2), ('B', 1)]:
            run(sweep=self.sweep_input(root, slot, count))
        run(screening=self.screening(run(sheet={})))
        report = run(shortlist=['d1', 'd2', 'sweep_a-1', 'sweep_a-2', 'sweep_b-1'])
        self.assertEqual(report['offer']['missing'], dict(direct=0, A=0, B=1))
        return report

    @staticmethod
    def owner(statement):
        return dict(actor='Synthetic owner', timestamp_utc='2026-12-26T10:00:00Z', statement=statement)

    def test_continue_last_attempt(self):
        root = self.root('last')
        self.start_offer(root, limit=6)
        self.templates(root)

        def run(**data):
            return self.execute_offer(root, **data)

        short = self.short_offer(root, run)
        self.assertEqual(short['offer']['remaining'], 1)
        self.assertNotIn('accept_subset', short['actions'])
        with self.assertRaises(ValueError):
            run(raise_budget=dict(previous=6, limit=7, declaration=self.owner('Raise to seven')))
        before = json.loads((root/self.path).read_bytes())['rasters']
        extra = run(sweep=self.sweep_input(root, 'B', 1))
        self.assertIn('sweep_b-1', extra['sweep']['duplicates'])
        self.assertEqual(extra['used']['raster_candidates'], 6)
        self.assertEqual(json.loads((root/self.path).read_bytes())['rasters'][:-1], before)
        self.assertEqual(extra['shortlist'], short['shortlist'])
        self.assertEqual(extra['candidates']['sweep_b-2']['screening'], 'fehlt')
        self.assertFalse(run(screening=self.screening(run(sheet={})))['offer']['ready'])
        self.assertTrue(run(shortlist=short['shortlist'] + ['sweep_b-2'])['offer']['complete'])

    def test_sweep_before_direct_conflict(self):
        root = self.root('collision')
        self.start_offer(root, limit=3)
        self.templates(root)
        sweep = self.sweep_input(root, 'A', 1)
        self.execute_offer(root, sweep=sweep)
        # Force an exact cross-source collision and occupy the next automatic ID.
        row = json.loads((root/self.path).read_bytes())['rasters'][0]
        cells = json.loads((root/row['definition']['file']).read_bytes())['solution']
        data = self.direct_input(root)
        direct = dict(data['drafts'][0], id='sweep_a-2', cells=cells)
        data['drafts'] = [direct]
        self.execute_offer(root, direct=data)
        extra = self.execute_offer(root, sweep=sweep)
        self.assertEqual(set(extra['candidates']), {'sweep_a-1', 'sweep_a-2', 'sweep_a-3'})
        self.execute_offer(root, screening=self.screening(self.execute_offer(root, sheet={})))
        result = self.execute_offer(root, shortlist=['sweep_a-2', 'sweep_a-1'])
        self.assertEqual(result['offer']['conflicts'], dict.fromkeys(result['shortlist'], 'Duplicate matrix'))
        self.assertNotIn('accept_subset', result['actions'])

    def test_exhausted_subset_and_replay(self):
        from tools import production_offer
        root = self.root('subset')
        self.start_offer(root, limit=5)
        self.templates(root)

        def run(**data):
            return self.execute_offer(root, **data)

        short = self.short_offer(root, run)
        ids = short['shortlist']
        consent = dict(shortlist=ids, subset_binding=short['offer']['subset_binding'],
                       declaration=self.owner('Accept these five'))
        original = self.operation(root, accept_subset=consent)
        for invalid in [dict(consent, shortlist=ids[:-1]), dict(consent, subset_binding='0'*64)]:
            with self.assertRaises(ValueError):
                run(accept_subset=invalid)
        conflict = run(shortlist=ids + ['d1'])
        self.assertTrue(conflict['valid'])
        self.assertNotIn('accept_subset', conflict['actions'])
        with self.assertRaises(ValueError):
            run(accept_subset=dict(consent, shortlist=conflict['valid']))
        restored = run(shortlist=ids)
        with self.assertRaises(ValueError):
            production_offer.local(*original, root, synthetic=True)
        with self.assertRaises(ValueError):
            run(accept_subset=consent)
        consent['subset_binding'] = restored['offer']['subset_binding']
        call = self.operation(root, accept_subset=consent)
        accepted = production_offer.local(*call, root, synthetic=True)
        self.assertEqual(production_offer.local(*call, root, synthetic=True)['status'], 'reused')
        result = run(sheet={})
        self.assertEqual(result['offer'], accepted['offer'])
        self.assertTrue(result['offer']['ready'] and result['offer']['subset_accepted'])
        self.assertFalse(result['offer']['complete'])
        self.assertEqual(result['actions'], [])
        self.assertIsNone(result['selected']['raster'])
        self.assertEqual(result['state'], 'reveal_review')

    def test_empty_offer_and_repeated_extension(self):
        root = self.root('empty')
        self.start_offer(root, limit=0)
        empty = self.execute_offer(root, status={})
        self.assertEqual(empty['actions'], ['raise_budget'])
        self.assertIsNone(empty['offer']['subset_binding'])
        data = self.direct_input(root)
        one = data['drafts'][0]
        for old, new in [(0, 1), (1, 21)]:
            change = dict(previous=old, limit=new, declaration=self.owner(f'Raise to {new}'))
            raised = self.execute_offer(root, raise_budget=change)
            self.assertEqual(raised['limits'], dict(empty['limits'], raster_candidates=new))
            self.assertEqual(raised['used']['raster_candidates'], old)
            result = self.execute_offer(root, direct=dict(data, drafts=[dict(one, id=f'd{new}')]))
        self.assertIn('Duplicate', result['direct'][0]['error'])
        self.assertEqual(result['offer']['remaining'], 19)
        saved = json.loads((root/self.path).read_bytes())
        self.assertEqual([d['binding'] for d in saved['decisions'] if d['scope'] == 'budget'],
                         [current.binding(saved, 'budget')])

    def profile_input(self, root):
        data = self.direct_input(root)
        cells = [list(map(int, row)) for row in ('11000011', '10010000', '01001110', '00110000',
                                                '11011100', '00100001', '11111010', '10110101')]
        return dict(data, drafts=[dict(data['drafts'][0], cells=cells)])

    @staticmethod
    def sweep_snapshot(root):
        # Include the private receipt, pending seal, journal, index and all originals.
        paths = list((root/'content/authoring').rglob('*'))
        paths.extend((root/'.git').glob(current.offer_receipt('pz-current') + '*'))
        return {p.relative_to(root): io.checksum(p.read_bytes()) for p in paths if p.is_file()}

    def check_sweep_preparation(self, root, invoke):
        """Fail A2 after its move, then at the last staged read on a fresh attempt."""
        import shutil
        from tools import production_offer as ops
        from tools.puzzle_production import current_tools, raster_sweep

        certify, remove, read, stage_file = current_tools.raster, shutil.rmtree, io.read, ops._stage
        expected = {}

        def denied():
            error = PermissionError(13, 'private text', 'private.png')
            error.winerror = 5
            raise error

        def generate(definition, output, **kw):
            nonlocal stage, before
            if stage is None:
                self.assertEqual(output.parent.name, 'generated')
                self.assertEqual(output.parent.parent.parent, Path(tempfile.gettempdir()))
                stage = output.parent.parent
                before = self.sweep_snapshot(root)
            result = certify(definition, output, **kw)
            attempts.append(output.name)
            hashes = {k: v['sha256'] for k, v in result['files'].items()}
            self.assertEqual(hashes['definition'], io.checksum(current.encoded(definition)))
            self.assertEqual(expected.setdefault(output.name, hashes), hashes)
            if cleanup and output.name == 'sweep_a-2':
                denied()
            return result

        def remove_tree(path, *args, **kw):
            if cleanup and stage and Path(path) == stage/'generated':
                raise OSError(5, 'private cleanup', 'private.png')
            return remove(path, *args, **kw)

        clean_stage = ops._OfferStage.cleanup

        def cleanup_stage(directory):
            if cleanup and Path(directory.name) == stage:
                # Keep the owner alive until the fault is lifted, independent of
                # how this Python version implements TemporaryDirectory removal.
                blocked.append(directory)
                raise OSError(5, 'private cleanup', 'private.png')
            return clean_stage(directory)

        def write(path, raw, folder, files):
            nonlocal target
            ref = stage_file(path, raw, folder, files)
            if '/sweep_a-2/' in path:
                target = files[-1]['source']
            return ref

        def reread(folder, name, *args, **kw):
            if folder == stage and name == target:
                self.assertTrue((folder/name).is_file())
                denied()
            return read(folder, name, *args, **kw)

        for cleanup in (True, False):
            attempts = []
            blocked = []
            stage = before = target = None
            try:
                with (patch.object(current_tools, 'raster', generate), patch.object(shutil, 'rmtree', remove_tree),
                      patch.object(ops._OfferStage, 'cleanup', cleanup_stage),
                      patch.object(ops, '_stage', write), patch.object(io, 'read', reread)):
                    try:
                        message = invoke()
                    except raster_sweep.SweepStopped as exc:
                        message = str(exc)
                self.assertEqual(attempts, ['sweep_a-1', 'sweep_a-2'], message)
                self.assertIn('Technical sweep stop group=sweep_a candidate=sweep_a-2 '
                              f"definition_sha256={expected['sweep_a-2']['definition']} "
                              'PermissionError errno=13 winerror=5', message)
                self.assertNotIn('private', message)
                if cleanup:
                    self.assertIn('Sweep output cleanup failed (OSError errno=5)', message)
                    self.assertIn('Temporary stage cleanup failed (OSError errno=5)', message)
                    self.assertIn('Resolve temporary residue before explicit resume', message)
                    self.assertTrue((stage/'generated/sweep_a-2/definition.json').is_file())
                else:
                    self.assertIsNotNone(target)
                    self.assertNotIn('cleanup failed', message)
                    self.assertFalse(stage.exists())
                self.assertEqual(before, self.sweep_snapshot(root))
            finally:
                for directory in blocked:
                    directory.cleanup()
                if stage and stage.exists():
                    remove(stage)
            self.assertFalse(stage.exists())
        return expected

    def check_sweep_files(self, root, expected):
        rows = {r['id']: r for r in json.loads((root/self.path).read_bytes())['rasters']}
        for key, hashes in expected.items():
            for field, pin in hashes.items():
                ref = rows[key][field]
                self.assertEqual(ref['sha256'], pin)
                self.assertEqual(io.checksum((root/ref['file']).read_bytes()), pin)

    def test_internal_sweep_preparation_stop(self):
        from tools import production_internal as core
        root = self.root('private-stage')
        order, raw, png = self.internal_order(root)

        def run():
            return core.run(order, raw, root, synthetic=True, originals=png)

        expected = self.check_sweep_preparation(root, run)
        report = core.run(order, raw, root, synthetic=True)
        self.assertEqual(report['need'], 'screening')
        self.assertEqual(report['used']['raster_candidates'], 6)
        self.check_sweep_files(root, expected)
        self.assertEqual(report, core.run(order, raw, root, synthetic=True))

    def test_sweep_technical_stop(self):
        from tools import production_offer as ops
        from tools.puzzle_production import current_tools, raster_sweep
        root = self.root('stop')
        self.start_offer(root)
        self.templates(root)
        call = self.operation(root, sweep=self.sweep_input(root, 'A', 2))
        before = self.sweep_snapshot(root)
        certify = current_tools.raster

        def run():
            return ops.local(*call, root, synthetic=True)

        def fail(definition, output, **options):
            attempts.append((output.name, io.checksum(current.encoded(definition))))
            if len(attempts) == fail_at:
                if fail_at == 2:
                    certify(definition, output, **options)
                    self.assertTrue((output/'proof.json').is_file())
                raise PermissionError(13, 'private text', 'private.png')
            return certify(definition, output, **options)

        for fail_at in (1, 2):
            attempts = []
            with patch.object(current_tools, 'raster', fail), self.assertRaises(raster_sweep.SweepStopped) as caught:
                run()
            self.assertEqual(len(attempts), fail_at)
            key, pin = attempts[-1]
            self.assertEqual(str(caught.exception), f'Technical sweep stop group=sweep_a candidate={key} '
                             f'definition_sha256={pin} PermissionError errno=13')
            self.assertEqual(before, self.sweep_snapshot(root))

        with patch.object(ops, '_stage', side_effect=OSError('private')), self.assertRaisesRegex(
                raster_sweep.SweepStopped, 'candidate=sweep_a-1 definition_sha256=' + attempts[0][1]):
            run()
        self.assertEqual(before, self.sweep_snapshot(root))
        expected = self.check_sweep_preparation(root, run)
        stale = deepcopy(call[0])
        stale['input']['sweep']['binding'] = '0'*64
        with self.assertRaises(ValueError):
            ops.local(stale, call[1], root, synthetic=True)
        self.assertEqual(before, self.sweep_snapshot(root))
        saved = run()
        self.check_sweep_files(root, expected)
        self.assertEqual([(k, v['definition_sha256']) for k, v in saved['candidates'].items()], attempts)
        self.assertEqual(saved['used']['raster_candidates'], 2)
        with patch.object(current_tools, 'raster', side_effect=AssertionError):
            self.assertEqual(run(), dict(saved, status='reused'))

    def test_internal_sweep_technical_stop(self):
        from tools import production_internal as core
        from tools.puzzle_production import catalog_publication, raster_sweep
        root = self.root('stop-b')
        order, raw, png = self.internal_order(root)
        rename = catalog_publication.rename
        seen = []

        def move(src, dst, **kw):
            if dst.name.startswith('sweep_'):
                seen.append(dst.name)
            if dst.name == 'sweep_b-2':
                before.update(self.sweep_snapshot(root))
                raise OSError('private')
            return rename(src, dst, **kw)

        before = {}
        with patch.object(catalog_publication, 'rename', move), self.assertRaisesRegex(
                raster_sweep.SweepStopped, 'group=sweep_b candidate=sweep_b-2'):
            core.run(order, raw, root, synthetic=True, originals=png)
        self.assertEqual(seen, ['sweep_a-1', 'sweep_a-2', 'sweep_b-1', 'sweep_b-2'])
        self.assertEqual(before, self.sweep_snapshot(root))
        self.assertEqual(json.loads((root/self.path).read_bytes())['budgets']['used']['raster_candidates'], 4)
        with self.assertRaises(ValueError):
            core.run(dict(order, extra=[dict(slot='A', count=1)]), raw, root, synthetic=True)
        self.assertEqual(before, self.sweep_snapshot(root))
        with patch.object(core.ops, '_sweep', wraps=core.ops._sweep) as sweep:
            result = core.run(order, raw, root, synthetic=True)
            self.assertEqual(result['need'], 'screening')
            self.assertEqual(result['used']['raster_candidates'], 6)
            self.assertEqual(result, core.run(order, raw, root, synthetic=True))
            self.assertEqual([c.args[2]['slot'] for c in sweep.call_args_list], ['B'])

    def test_sweep_legacy_io_and_uncertified(self):
        from tools.puzzle_production import current_tools, raster_sweep
        root = self.root('legacy-io')
        self.start_offer(root)
        self.templates(root)
        job = json.loads((root/self.path).read_bytes())
        normal, _, _ = raster_sweep.images.normalize_bytes(self.pixels['A'], max_bytes=100000,
                                                            max_axis=100, max_pixels=10000)

        def run(name, prior):
            return raster_sweep.run(normal, job['parameters']['approved'][0], self.template('A'),
                                    self.stage/name, puzzle_id=job['puzzle_id'], name=job['title'],
                                    count=1, prefix='sw', prior_hits=prior)

        with patch.object(current_tools, 'raster', side_effect=PermissionError('legacy')):
            with self.assertRaisesRegex(PermissionError, 'legacy'):
                run('old', None)
            with self.assertRaises(raster_sweep.SweepStopped):
                run('new', {})
        self.assertFalse((self.stage/'new').exists())
        self.assertTrue((self.stage/'old').is_dir())
        with patch.object(current_tools, 'raster', side_effect=ValueError('not certified')):
            report = run('uncertified', {})
        self.assertEqual(report['status'], 'none')
        self.assertGreater(report['uncertified'], 0)
        self.assertEqual(set(report['failures']), {'not certified'})

    def test_sweep_diagnostic_fallback(self):
        root = self.root('fallback')
        axis = dict(kind='exact', target=8, minimum=None, maximum=None)
        with patch.object(self, 'values', return_value=dict(self.values(), width=axis, height=axis, cell_edits=False)):
            self.start_offer(root)
        raw = (root/self.path).read_bytes()
        job = json.loads(raw)
        images = [self.image('A', 'black', job, 'A', diagonal=True), self.image('B', 'black', job, 'B')]
        self.local(root, self.order(raw, images=images), raw)
        sweep = self.sweep_input(root, 'A')
        report = self.execute_offer(root, sweep=sweep)
        self.assertEqual(list(report['candidates']), ['sweep_a-1'])
        self.assertEqual(report['candidates']['sweep_a-1']['proof_status'], 'stalled')
        self.assertFalse(report['offer']['eligible'])
        again = self.execute_offer(root, sweep=sweep)
        self.assertEqual(again['sweep']['duplicates'], ['sweep_a-1'])
        self.assertEqual(again['used']['raster_candidates'], 1)
        source = report['fixed_sources']['sweep_a-1']
        with self.assertRaises(ValueError):
            self.execute_offer(root, diagnosis=dict(source=dict(source, template=report['pair'][1]),
                                                    uniqueness=True, max_nodes=10))

    def test_profile_fixed_lineage(self):
        root = self.root('lineage')
        self.start_offer(root, limit=3)

        def run(**data):
            return self.execute_offer(root, **data)

        data = self.profile_input(root)
        matrix = data['drafts'][0]['cells']
        padded = [line + [0] for line in matrix]
        data['drafts'][0]['cells'] = padded
        initial = run(direct=data)
        trim = fixed_plan(initial, 'd1', 'crop', padded, [], crop=[0, 0, 8, 8])
        cropped = run(fixed=trim)
        child = fixed_plan(cropped, 'crop', 'wing', matrix, [(2, 0)])
        run(fixed=child)
        run(screening=self.screening(run(sheet={})))
        short = run(shortlist=['wing'])
        accepted = run(accept_subset=dict(shortlist=['wing'], subset_binding=short['offer']['subset_binding'],
                                          declaration=self.owner('Keep this corrected wing')))
        before = json.loads((root/self.path).read_bytes())
        for key in ('d1', 'crop'):
            source = short['fixed_sources'][key]
            result = run(profile_check=dict(source=source, profile='paired', rationale='Check the wing crossings'))
            self.assertTrue(result['offer']['subset_accepted'])
            self.assertEqual(result['valid'], ['wing'])
            self.assertEqual(result['candidates']['wing'], accepted['candidates']['wing'])
            self.assertEqual(result['used'], accepted['used'])
            self.assertEqual(result['candidates'][key]['screening'], 'fehlt')
            with self.assertRaises(ValueError):
                run(diagnosis=dict(source=source, uniqueness=False, max_nodes=0))
        job = json.loads((root/self.path).read_bytes())
        for old, new in zip(before['rasters'][:2], job['rasters']):
            self.assertEqual(new['basis_proofs'], [old['proof']])
            for field in ('definition', 'preview'):
                self.assertEqual(new[field], old[field])
            self.assertEqual(new['origin'].get('fixed'), old['origin'].get('fixed'))
        source = result['fixed_sources']['crop']
        self.assertEqual(run(diagnosis=dict(source=source, uniqueness=False, max_nodes=0))['proof_status'], 'solved')
        refreshed = run(screening=self.screening(run(sheet={})))
        self.assertTrue(refreshed['offer']['subset_accepted'])
        proof = root/job['rasters'][0]['basis_proofs'][0]['file']
        proof.write_bytes(b'{}')
        with self.assertRaises(ValueError):
            run(status={})

    def test_profile_limits(self):
        from tools.puzzle_production import current_tools
        root = self.root('limits')
        self.start_offer(root)
        report = self.execute_offer(root, direct=self.profile_input(root))
        plan = dict(source=report['fixed_sources']['d1'], profile='paired', rationale='Check crossings')
        certify = current_tools.raster
        for option, reason in [('solve_lines', 'work_limit'), ('max_pair_work', 'pair_work'), ('solve_seconds', 'time')]:
            with patch.object(current_tools, 'raster', side_effect=lambda *a, **k: certify(*a, **k, **{option: 0})):
                result = self.execute_offer(root, profile_check=plan)
            self.assertEqual(result['status'], 'no-op')
            self.assertIn(reason, result['profile_check']['reason'])
            self.assertEqual(report['record_sha256'], result['record_sha256'])

    def test_missing_profile_proof(self):
        from tools import production_offer as step
        root = self.root('missing')
        self.start_offer(root)
        data = self.profile_input(root)
        raw = (root/self.path).read_bytes()
        checked = self.offers.reopen_checked(raw, io.checksum(raw), lambda n, limit: io.read(root, n, limit))
        draft, files, _ = step._prepare(checked, checked.offer_result, 'direct', data, self.stage)
        row, = draft['rasters']
        proof, row['proof'] = row['proof'], None
        origin = row['origin']
        row['origin'] = self.offers.origin(draft, row, 'direct', origin['palette'], origin['protected'])
        current.build(dict(format=current.REQUEST, record=draft, expected=io.checksum(raw),
                           files=[f for f in files if f['path'] != proof['file']]), self.stage, root, synthetic=True)
        source = self.execute_offer(root, status={})['fixed_sources']['d1']
        self.assertIsNone(source['proof_sha256'])
        with self.assertRaises(ValueError):
            self.execute_offer(root, diagnosis=dict(source=source, uniqueness=True, max_nodes=10))
        plan = dict(source=source, profile='line', rationale='Supply the missing line baseline')
        result = self.execute_offer(root, profile_check=plan)
        self.assertEqual(result['profile_check']['proof_status'], 'stalled')
        self.assertFalse(result['offer']['eligible'])

    def test_repair(self):
        root = self.root('repair')
        self.start_offer(root)
        data = self.profile_input(root)
        report = self.execute_offer(root, direct=data)
        plan = repair_plan(report, 'd1', data['drafts'][0]['cells'])
        result = self.execute_offer(root, repair=plan)
        self.assertEqual(result['repair']['outcome'], 'found', result['repair'])
        self.assertTrue(result['candidates']['wing']['certified'])
        self.assertEqual(result['candidates']['wing']['screening'], 'fehlt')
        self.assertIsNone(result['selected']['raster'])
        with self.assertRaises(ValueError):
            self.execute_offer(root, shortlist=['wing'])
        saved = json.loads((root/self.path).read_bytes())
        child = saved['rasters'][-1]
        duplicate = dict(plan, output='copy', region=[[e['x'], e['y']] for e in child['origin']['fixed']['edits']])
        again = self.execute_offer(root, repair=duplicate)
        self.assertEqual(again['repair']['outcome'], 'duplicate')
        self.assertEqual(again['candidates'], result['candidates'])
        screened = self.execute_offer(root, screening=self.screening(self.execute_offer(root, sheet={})))
        self.assertIn('wing', screened['offer']['eligible'])
        self.assertEqual(self.execute_offer(root, shortlist=['wing'])['valid'], ['wing'])
        self.assertEqual(result['used'], dict(raster_candidates=2, repair_rounds=1, image_corrections=0))

    def test_repair_repriced_round(self):
        for field, value, error in (('max_candidates', 65, 'candidate or proposal limit'),
                                    ('max_steps', 513, 'candidate or proposal limit'),
                                    ('max_changes', 3, 'extra edits')):
            with self.subTest(field=field):
                self.check_repriced_round(field, value, error)

    def check_repriced_round(self, field, value, error):
        from tools.puzzle_production import offer_repair, raster_offers

        root = self.root(field)
        self.start_offer(root)
        data = self.profile_input(root)
        report = self.execute_offer(root, direct=data)
        plan = repair_plan(report, 'd1', data['drafts'][0]['cells'])
        miss = dict(plan, config=dict(plan['config'], search_lines=1))
        self.assertEqual(self.execute_offer(root, repair=miss)['repair']['outcome'], 'aborted')
        second = dict(plan, config=dict(plan['config'], **{field: value}),
                      extra_changes_reason='Smooth three points along the left edge')
        hit = self.execute_offer(root, repair=second)
        self.assertEqual(hit['repair']['candidate'], 'wing')
        raw = (root/self.path).read_bytes()
        child = json.loads(raw)['rasters'][-1]
        duplicate = dict(plan, output='copy', hypothesis='Recheck the certified crossing within the edit region',
                         region=[[e['x'], e['y']] for e in child['origin']['fixed']['edits']])
        again = self.execute_offer(root, repair=duplicate)
        self.assertEqual(again['repair']['outcome'], 'duplicate')

        def read(name, limit):
            return io.read(root, name, limit)

        for record in (raw, (root/self.path).read_bytes()):
            original = json.loads(record)
            raster_offers.reopen_checked(record, io.checksum(record), read)
            published, get = self.transport(record, root)
            raster_offers.reopen_checked(published, io.checksum(record), read,
                                         published_sha256=io.checksum(published), transport=get)
            # Drop the miss and rebuild both commissions and counters. The
            # installed definition, derivation, preview and proofs stay intact.
            changed = json.loads(record)
            summary = changed['offer']['repair']
            pins = [offer_repair.fingerprints(second, [], 'wing')]
            if len(summary['pins']) == 3:
                pins.append(offer_repair.fingerprints(summary['order'], pins))
            summary['pins'] = pins
            used = changed['budgets']['used']
            used['repair_rounds'] -= 1
            used['raster_candidates'] -= 1
            forged = current.encoded(changed)
            published, get = self.transport(forged, root)
            with self.assertRaisesRegex(ValueError, error):
                raster_offers.reopen_checked(forged, io.checksum(forged), read)
            with self.assertRaisesRegex(ValueError, error):
                raster_offers.reopen_checked(published, io.checksum(forged), read,
                                             published_sha256=io.checksum(published), transport=get)
            with self.assertRaisesRegex(ValueError, error):
                current.check_transition(original, changed)

    def test_repair_history(self):
        from tools.puzzle_production import raster_offers as offers
        root = self.root('history')
        self.start_offer(root)
        data = self.profile_input(root)
        matrix = data['drafts'][0]['cells']
        report = self.execute_offer(root, direct=data)
        plan = repair_plan(report, 'd1', matrix)
        miss = dict(plan, config=dict(plan['config'], search_lines=1))
        self.assertEqual(self.execute_offer(root, repair=miss)['repair']['outcome'], 'aborted')
        raw = (root/self.path).read_bytes()
        for order in (plan, fixed_plan(report, 'd1', 'other', matrix, [(2, 0)])):
            changed = json.loads(json.dumps(order))
            changed['cells'][0][1] = True
            changed['mask_sha256'] = offers.mask_hash(order['source'], changed['cells'], changed['feature_cells'])
            with self.assertRaisesRegex(ValueError, 'protection'):
                self.execute_offer(root, **{'repair' if 'config' in order else 'fixed': changed})
            self.assertEqual(raw, (root/self.path).read_bytes())
        hit = self.execute_offer(root, repair=plan)
        self.assertEqual(hit['repair']['candidate'], 'wing')
        paired = self.execute_offer(root, profile_check=dict(source=plan['source'], profile='paired',
                                                            rationale='Resolve wing crossings'))
        self.assertTrue(paired['profile_check']['certified'])
        self.assertIn('wing', paired['fixed_sources'])
        with self.assertRaises(ValueError):
            self.execute_offer(root, repair=dict(plan, output='stale'))
        raw = (root/self.path).read_bytes()
        job = json.loads(raw)
        self.assertEqual(len(job['rasters'][0]['basis_proofs']), 1)
        for mutation in ('drop', 'swap', 'reuse', 'mask', 'rounds', 'cost'):
            changed = json.loads(raw)
            pins = changed['offer']['repair']['pins']
            if mutation == 'drop':
                del changed['offer']['repair']
                changed['budgets']['used']['repair_rounds'] = 0
            elif mutation == 'rounds':
                changed['budgets']['used']['repair_rounds'] -= 1
            elif mutation == 'cost':
                changed['budgets']['used']['raster_candidates'] -= 1
            elif mutation == 'swap':
                pins[0]['candidate'], pins[1]['candidate'] = 'wing', None
            elif mutation == 'reuse':
                pins[0]['candidate'] = 'wing'
            else:
                pins[0]['mask'] = '0'*64
            forged = current.encoded(changed)
            with self.assertRaises(ValueError):
                offers.reopen_checked(forged, current.io.checksum(forged),
                                      lambda name, limit: current.io.read(root, name, limit))
            with self.assertRaises(ValueError):
                current.check_transition(job, changed)

    def test_repair_after_crop_and_profile(self):
        root = self.root('history-crop')
        self.start_offer(root)
        data = self.profile_input(root)
        matrix = data['drafts'][0]['cells']
        padded = [line + [0] for line in matrix]
        data['drafts'][0]['cells'] = padded
        initial = self.execute_offer(root, direct=data)
        trim = fixed_plan(initial, 'd1', 'crop', padded, [], crop=[0, 0, 8, 8])
        cropped = self.execute_offer(root, fixed=trim)
        plan = repair_plan(cropped, 'crop', matrix)
        self.execute_offer(root, repair=dict(plan, config=dict(plan['config'], search_lines=1)))
        checked = self.execute_offer(root, profile_check=dict(source=plan['source'], profile='paired',
                                                             rationale='Resolve cropped crossings'))
        self.assertTrue(checked['profile_check']['certified'])
        other = repair_plan(checked, 'd1', padded, 'longwing')
        hit = self.execute_offer(root, repair=other)
        self.assertEqual(hit['used']['repair_rounds'], 2)
        self.assertEqual(hit['repair']['outcome'], 'found')
        job = json.loads((root/self.path).read_bytes())
        self.assertEqual([ref['sha256'] for ref in job['rasters'][1]['basis_proofs']], [plan['source']['proof_sha256']])
        self.assertNotIn('basis_proofs', job['rasters'][0])
        color = self.execute_offer(root, parameters=self.amendment(hit, 2))
        self.assertFalse(color['fixed_sources'])
        restored = self.execute_offer(root, parameters=self.amendment(color, 1))
        self.assertEqual(restored['used'], hit['used'])
        self.assertEqual(set(restored['fixed_sources']), set(hit['fixed_sources']))

    def test_repair_limits(self):
        root = self.root('limits')
        self.start_offer(root, limit=6)
        data = self.profile_input(root)
        report = self.execute_offer(root, direct=data)
        plan = repair_plan(report, 'd1', data['drafts'][0]['cells'])
        raw = (root/self.path).read_bytes()
        for bad in (dict(plan, region=[[0, 0]]), dict(plan, config=dict(plan['config'], max_candidates=65)),
                    dict(plan, config=dict(plan['config'], max_steps=513)), dict(plan, hypothesis=' '),
                    dict(plan, output='d1'), dict(plan, mask_sha256='0'*64),
                    dict(plan, source=dict(plan['source'], proof_sha256=None))):
            with self.assertRaises(ValueError):
                self.execute_offer(root, repair=bad)
            self.assertEqual(raw, (root/self.path).read_bytes())
        for n in range(1, 6):
            order = dict(plan, config=dict(plan['config'], seed=n, search_lines=1))
            if n > 2:
                with self.assertRaises(ValueError):
                    self.execute_offer(root, repair=order)
                order.update(hypothesis=f'Open the crossing near wing row {n}', extra_changes_reason='Smooth three edge points')
                order['config']['max_changes'] = 3
            if n == 5:
                with self.assertRaises(ValueError):
                    self.execute_offer(root, repair=order)
                order['reserve'] = True
            response = self.execute_offer(root, repair=order)
            self.assertEqual(response['repair']['outcome'], 'aborted')
            self.assertEqual(response['repair']['candidates'], 1)
            self.assertEqual(response['used']['repair_rounds'], n)
            self.assertEqual(response['used']['raster_candidates'], n+1)
            self.assertEqual(set(response['candidates']), {'d1'})
            with self.assertRaises(ValueError):
                self.execute_offer(root, repair=dict(order, output='another'))

        # With five misses only the reserve order survives in full. Retain
        # enough evidence to reject a displaced or unjustified earlier miss.
        from tools.puzzle_production import offer_repair
        raw = (root/self.path).read_bytes()
        for index, terms, error in ((0, dict(max_steps=513), 'candidate or proposal limit'),
                                    (2, dict(motivated=False), 'extra edits')):
            changed = json.loads(raw)
            summary = changed['offer']['repair']
            pins = summary['pins']
            pins[index]['limits'].update(terms)
            pins[-1] = offer_repair.fingerprints(summary['order'], pins[:-1])
            with self.assertRaisesRegex(ValueError, error):
                current.check_transition(changed, changed)

    def test_repair_miss_and_final_abort(self):
        root = self.root('miss')
        self.start_offer(root)
        data = self.profile_input(root)
        report = self.execute_offer(root, direct=data)
        plan = repair_plan(report, 'd1', data['drafts'][0]['cells'])
        for config, reason in ((dict(max_candidates=2), 'candidate_limit'), (dict(final_lines=1), 'final_')):
            order = dict(plan, config=dict(plan['config'], **config))
            if reason == 'candidate_limit':
                order['region'] = [[1, 0]]
            outcome = self.execute_offer(root, repair=order)['repair']
            self.assertIn(reason, outcome['reason'])
            self.assertNotIn('candidate', outcome)
            self.assertEqual(outcome['selected'], reason == 'final_')

    def test_repair_paired_lineage(self):
        root = self.root('paired-repair')
        self.start_offer(root)
        data = self.profile_input(root)
        matrix = [list(map(int, row)) for row in ('10101010', '01000000', '10100000', '10100000',
                                                 '01000101', '00000100', '00000001', '00001011')]
        data['drafts'][0]['cells'] = matrix
        report = self.execute_offer(root, direct=data)
        paired = self.execute_offer(root, profile_check=dict(source=report['fixed_sources']['d1'], profile='paired',
                                                             rationale='Test diagonal crossings first'))
        plan = repair_plan(paired, 'd1', data['drafts'][0]['cells'])
        with self.assertRaises(ValueError):
            self.execute_offer(root, repair=plan)
        plan.update(profile='paired', region=[[1, 2]])
        result = self.execute_offer(root, repair=plan)
        self.assertGreater(result['repair']['search']['pair_work'], 0)
        self.assertTrue(result['candidates']['wing']['certified'])

    def legacy_sweep(self, run, root):
        # Use the B2g call signature when sealing real sweep output.
        origin = self.offers.origin

        def b2g(job, row, kind, palette, protected, source, **kwargs):
            return origin(job, row, kind, palette, protected, source)

        with patch.object(self.offers, 'origin', b2g):
            report = run(sweep=self.sweep_input(root, 'A', 1))
        self.assertNotIn('stamp', report['candidates']['sweep_a-1']['origin'])
        return report

    def replay_legacy_sweep(self, run, root, stamp, *, worker=False):
        before = json.loads((root/self.path).read_bytes())
        report = run(status={})
        self.assertNotIn('sweep_a-1', report['fixed_sources'])
        changed = run(parameters=self.amendment(report, 2))
        restored = run(parameters=self.amendment(changed, 1))
        self.assertNotIn('sweep_a-1', restored['fixed_sources'])
        raw = (root/self.path).read_bytes()
        self.local(root, self.order(raw, reassess=self.reassessment(raw, 'A')), raw)
        fresh = run(status={})
        self.assertIn('sweep_a-1', fresh['fixed_sources'])
        self.assertFalse(fresh['offer']['eligible'])
        after = json.loads((root/self.path).read_bytes())
        self.assertEqual(after['rasters'], before['rasters'])
        self.assertEqual(after['offer'].get('repair'), before['offer'].get('repair'))
        self.assertEqual(after['budgets'], before['budgets'])
        history, = after['offer']['history'].values()
        self.assertEqual(history['stamps']['sweep_a-1'], stamp)
        history['stamps']['sweep_a-1']['binding'] = '0'*64
        offer = after['offer']
        offer['approval'] = current.digest([offer['amendment'], after['parameters']['approved'][0], offer['history']])
        forged = current.encoded(after)

        def read(n, limit):
            return io.read(root, n, limit)

        if 'repair' in before['offer']:
            with self.assertRaisesRegex(ValueError, 'Stale or swapped origin'):
                if worker:
                    published, get = self.transport(forged, root)
                    self.offers.reopen_checked(published, io.checksum(forged), read,
                                               published_sha256=io.checksum(published), transport=get)
                else:
                    self.offers.reopen(forged, io.checksum(forged), read)
        else:
            checked = self.offers.reopen_checked(forged, io.checksum(forged), read)
            self.assertNotIn('sweep_a-1', checked.offer_groups)

    def test_legacy_sweep_without_repair(self):
        root = self.root('legacy-sweep')
        self.start_offer(root)
        self.templates(root)

        def run(**data):
            return self.execute_offer(root, **data)

        report = self.legacy_sweep(run, root)
        raw = (root/self.path).read_bytes()
        self.local(root, self.order(raw, reassess=self.reassessment(raw, 'A')), raw)
        self.replay_legacy_sweep(run, root, report['pair'][0])

    def test_sweep_repair(self):
        root = self.root('sweep-repair')
        axis = dict(kind='exact', target=8, minimum=None, maximum=None)
        with patch.object(self, 'values', return_value=dict(self.values(), width=axis, height=axis)):
            self.start_offer(root)
        raw = (root/self.path).read_bytes()
        job = json.loads(raw)
        matrix = [[int((x < 4) == (y < 4)) for x in range(8)] for y in range(8)]
        images = [self.image('A', 'black', job, 'A', pattern=matrix), self.image('B', 'black', job, 'B')]
        self.local(root, self.order(raw, images=images), raw)

        def run(**data):
            return self.execute_offer(root, **data)

        report = self.legacy_sweep(run, root)
        plan = repair_plan(report, 'sweep_a-1', matrix)
        with self.assertRaises(ValueError):
            self.execute_offer(root, repair=dict(plan, source=dict(plan['source'], template=None)))
        result = self.execute_offer(root, repair=plan)
        self.assertEqual(result['repair']['candidate'], 'wing')
        self.assertEqual(result['fixed_sources']['wing']['template'], plan['source']['template'])
        raw = (root/self.path).read_bytes()
        self.local(root, self.order(raw, images=[self.extra(raw)]), raw)
        added = self.execute_offer(root, status={})
        switched = self.execute_offer(root, assign=self.assignment(added, 'C', 'B'))
        self.assertNotIn('wing', switched['fixed_sources'])
        self.assertNotIn('sweep_a-1', switched['fixed_sources'])
        with self.assertRaises(ValueError):
            self.execute_offer(root, repair=dict(plan, output='old'))
        raw = (root/self.path).read_bytes()
        self.local(root, self.order(raw, reassess=self.reassessment(raw, 'A')), raw)
        status = run(status={})
        self.assertNotIn('wing', status['fixed_sources'])
        run(assign=self.assignment(status, 'A', 'B'))
        self.replay_legacy_sweep(run, root, plan['source']['template'])
        sheet = run(sheet={})
        self.assertIn('wing', sheet['fixed_sources'])
        screened = run(screening=self.screening(sheet))
        self.assertEqual(screened['offer']['eligible']['wing'], 'A')

    def test_repair_with_accepted_subset(self):
        root = self.root('accepted-repair')
        self.start_offer(root, limit=6)
        self.templates(root)

        def run(**data):
            return self.execute_offer(root, **data)

        data = self.direct_input(root)
        source = self.profile_input(root)['drafts'][0]
        source['id'] = 'openwing'
        run(direct=dict(data, drafts=[source]))
        ready = self.ready_offer(root, run, True)
        plan = repair_plan(ready, 'openwing', source['cells'])
        with self.assertRaises(ValueError):
            run(repair=plan)
        self.assertTrue(run(status={})['offer']['subset_accepted'])
        run(fixed_budget=dict(source=plan['source'], raise_budget=dict(
            previous=6, limit=7, declaration=self.owner('One more attempt to repair the wing'))))
        repaired = run(repair=plan)
        self.assertEqual(repaired['shortlist'], ready['shortlist'])
        self.assertEqual(repaired['repair']['candidate'], 'wing')
        self.assertFalse(repaired['offer']['subset_accepted'])
        self.assertNotEqual(repaired['offer']['subset_binding'], ready['offer']['subset_binding'])
        source = repaired['fixed_sources']['wing']
        verdicts = self.screening(run(sheet={}))
        verdicts['verdicts'] = [v for v in verdicts['verdicts'] if v['candidate'] == 'wing']
        run(fixed_screening=dict(source=source, screening=verdicts))
        replacement = ['wing' if key == 'd2' else key for key in ready['shortlist']]
        offered = run(fixed_shortlist=dict(source=source, shortlist=replacement))
        self.assertEqual(offered['valid'], replacement)
        accepted = run(accept_subset=dict(shortlist=replacement, subset_binding=offered['offer']['subset_binding'],
                                          declaration=self.owner('Use these five after wing repair')))
        self.assertTrue(accepted['offer']['subset_accepted'])

    def test_profile(self):
        root = self.root('profile')
        self.start_offer(root)
        def run(**data):
            return self.execute_offer(root, **data)

        report = run(direct=self.profile_input(root))
        source = report['fixed_sources']['d1']
        self.assertEqual(report['candidates']['d1']['proof_status'], 'stalled')
        original = self.screening(run(sheet={}))
        run(screening=original)
        short = run(shortlist=['d1'])
        self.assertIn('d1', short['offer']['conflicts'])
        before = json.loads((root/self.path).read_bytes())
        with self.assertRaises(ValueError):
            run(profile_check=dict(source=source, profile='paired', rationale=' '))
        diagnostic = run(diagnosis=dict(source=source, uniqueness=True, max_nodes=1000))
        self.assertEqual(diagnostic['uniqueness']['status'], 'unique')
        plan = dict(source=source, profile='paired', rationale='Resolve crossing wing edges without edits')
        result = run(profile_check=plan)
        self.assertTrue(result['profile_check']['certified'])
        self.assertEqual(report['used'], result['used'])
        card = result['candidates']['d1']
        self.assertTrue(card['difficulty'])
        self.assertIn('d1', result['fixed_sources'])
        self.assertNotIn('d1', result['offer']['eligible'])
        self.assertEqual(card['screening'], 'fehlt')
        self.assertEqual(card['preview_sha256'], report['candidates']['d1']['preview_sha256'])
        after = json.loads((root/self.path).read_bytes())
        with self.assertRaises(ValueError):
            current.check_transition(before, after)
        changed = deepcopy(after)
        changed['rasters'][0]['label'] = 'Unordered replacement'
        with self.assertRaises(ValueError):
            current.check_transition(before, changed, profile_order=plan)
        with self.assertRaises(ValueError):
            run(screening=original)
        screened = run(screening=self.screening(run(sheet={})))
        self.assertEqual(screened['offer']['eligible'], {'d1': 'direct'})
        self.assertEqual(screened['shortlist'], ['d1'])
        self.assertIsNone(screened['selected']['raster'])

    def test_direct_admission_and_exhaustion(self):
        root = self.root('budget')
        self.start_offer(root, limit=3)
        data = self.direct_input(root)
        one, two = data['drafts']
        bad = dict(two, protected=[])
        result = self.execute_offer(root, direct=dict(data, drafts=[bad]))
        self.assertFalse(result['direct'][0]['started'])
        self.assertEqual(result['offer']['remaining'], 3)
        result = self.execute_offer(root, direct=dict(data, drafts=[one, dict(two, cells=one['cells'])]))
        self.assertEqual(result['offer']['remaining'], 1)
        self.assertIn('Duplicate', result['direct'][1]['error'])
        with self.assertRaises(ValueError):
            self.execute_offer(root, direct=data)
        stalled = dict(two, cells=[[int(x == y) for x in range(8)] for y in range(8)])
        result = self.execute_offer(root, direct=dict(data, drafts=[stalled]))
        self.assertEqual(result['offer']['remaining'], 0)
        self.assertTrue(result['direct'][0]['started'])
        self.assertFalse(result['valid'])
        source = result['fixed_sources']['d2']
        query = dict(source=source, uniqueness=False, max_nodes=1000)
        with patch('tools.puzzle_production.diagnosis.diagnose', side_effect=AssertionError('unexpected search')):
            report = self.execute_offer(root, diagnosis=query)
        self.assertEqual(report['rows'], list(range(8)))
        self.assertEqual(report['columns'], list(range(8)))
        unknown = self.execute_offer(root, diagnosis=dict(query, uniqueness=True, max_nodes=0))
        self.assertEqual(unknown['uniqueness']['status'], 'unknown')
        multiple = self.execute_offer(root, diagnosis=dict(query, uniqueness=True))['uniqueness']
        self.assertEqual(multiple['status'], 'multiple')
        paired = self.execute_offer(root, profile_check=dict(source=source, profile='paired',
                                                             rationale='Check unresolved diagonal pairs'))
        self.assertEqual(paired['profile_check']['proof_status'], 'stalled')
        self.assertIsNone(paired['candidates']['d2']['difficulty'])
        first, second = multiple['witnesses']
        self.assertEqual(multiple['differences'], [[x, y] for y in range(8) for x in range(8)
                                                   if first[y][x] != second[y][x]])
        self.assertEqual(paired['record_sha256'], io.checksum((root/self.path).read_bytes()))
        self.assertTrue(result['decision_needed'])
        self.execute_offer(root, screening=self.screening(self.execute_offer(root, sheet={})))
        result = self.execute_offer(root, shortlist=['d1'])
        self.assertEqual(result['valid'], ['d1'])
        self.assertTrue(result['offer']['subset_binding'])
        self.assertTrue(result['decision_needed'])
        self.assertFalse(result['offer']['ready'])

    def test_local_and_bound_intake(self):
        local, remote = self.root('local'), self.root('remote')
        raw = published = None
        sources = {}
        for step in ('start', 'choose', 'A', 'B'):
            if step == 'start':
                order = self.initial
            elif step == 'choose':
                order = self.choice(raw)
                sources['direct'] = 'blue'
            else:
                sources[step] = step
                image = self.image(step, 'black' if step == 'A' else 'green', json.loads(raw), step)
                if step == 'A':
                    job = json.loads(raw)
                    asset = image['asset']
                    job['assets'].append(asset)
                    row = dict(id='detail', target='A', content=current.findings.identity(job, 'A'),
                               criterion='Q-M01', rule='secondary-detail', result='Warnung',
                               properties='small feather', context='left wing', effect='lost at minimum',
                               extent='one tip', description='Synthetic detail', method='Synthetic inspection',
                               actor='Test', timestamp_utc='2026-12-26T08:01:00Z', decision=None)
                    current.findings.declare(row, expected=current.findings.binding(row), action='accept',
                                             treatment='Keep feather', actor='Test owner',
                                             timestamp_utc='2026-12-26T08:02:00Z', statement='Accept detail loss')
                    asset['review']['Q-M01']['result'] = 'Warnung'
                    job['findings'].append(row)
                    image.update(findings=[row], binding=self.offers.template_binding(job, asset, 1))
                    stale = deepcopy(image)
                    stale['findings'][0]['decision'] = None
                    with self.assertRaises(ValueError):
                        self.local(local, self.order(raw, images=[stale]), raw)
                order = self.order(raw, images=[image])
            result = self.local(local, order, raw)
            bound = deepcopy(order)
            bound['source']['published_sha256'] = io.checksum(published)
            delivery = self.delivery(bound, raw)
            if step == 'A':
                def interrupt(name):
                    if name == 'record':
                        raise InterruptedError
                with patch.object(current, 'checkpoint', interrupt), self.assertRaises(InterruptedError):
                    self.receive(remote, bound, published, delivery)
            received = self.receive(remote, bound, published, delivery)
            self.assertEqual(received['offer'], result['offer'])
            self.assertEqual('reused', self.receive(remote, bound, published, delivery)['status'])
            raw = (local/self.path).read_bytes()
            self.assertEqual(raw, (remote/self.path).read_bytes())
            self.assertEqual(io.checksum(raw), result['record_sha256'])
            self.assertEqual(result['offer']['sources'], sources)
            self.assertFalse(result['offer']['ready'])
            self.assertEqual(json.loads(raw)['state'], 'reveal_review')
            published = self.transport(raw)
            self.assertEqual(self.offers.reopen(published, result['record_sha256'], None,
                                                published_sha256=io.checksum(published)), result['offer'])
        self.assertEqual(json.loads(raw)['offer']['selection_revision'], 4)
        self.assertEqual(json.loads(raw)['offer']['pair'], ['A', 'B'])
        self.assertEqual(json.loads(raw)['findings'], [row])
        self.assertIsNone(json.loads(raw)['selected']['motif'])
        self.assertEqual(len(json.loads(raw)['decisions']), 1)

    def test_order_and_predecessor_guards(self):
        from tools.production_workspace.inbox_writer import Writer
        root = self.root('guard')
        start = self.delivery(self.initial, None)
        with self.assertRaises(ValueError):
            self.build(self.initial, self.stage, root, local={})
        with self.assertRaises(ValueError):
            Writer(self.stage).publish(self.initial, start['request'], self.stage, None)
        with self.assertRaises(ValueError):
            self.contract.envelope(current.encoded(start), start['delivery_id']+'.json', self.initial)
        files = start['request']['files']
        first, second = [self.stage/f['source'] for f in files]
        first.write_bytes(second.read_bytes())
        with self.assertRaises(ValueError):
            self.receive(root, self.initial, None, start)
        self.assertFalse((root/self.path).exists())
        self.local(root, self.initial)
        raw = (root/self.path).read_bytes()
        order = self.choice(raw)
        delivery = self.delivery(order, raw)
        for change in (lambda j: j.update(test_only=False), lambda j: j.update(brief='different'),
                       lambda j: j['decisions'][0].update(statement='invented'),
                       lambda j: j['budgets']['used'].update(image_corrections=1),
                       lambda j: j['parameters']['approved'][0]['derivation'].update(protected_features=[])):
            other = deepcopy(delivery)
            change(other['request']['record'])
            with self.assertRaises(ValueError):
                self.receive(root, order, raw, other)
        for change in (lambda c: c.update(id='red'), lambda c: c['commission']['open'].pop(),
                       lambda c: c['commission']['open'].append('mode'),
                       lambda c: c['commission']['fixed'].update(protected_features=['tail']),
                       lambda c: c['decision'].update(binding='0'*64)):
            altered = deepcopy(order)
            change(altered['choice'])
            with self.assertRaises(ValueError):
                self.local(root, altered, raw)
            with self.assertRaises(ValueError):
                self.receive(root, altered, raw, delivery)
        self.assertEqual(raw, (root/self.path).read_bytes())
        published = self.transport(raw)
        for record_pin, transport_pin in [('0'*64, io.checksum(published)), (io.checksum(raw), '0'*64)]:
            altered = deepcopy(order)
            altered['source'].update(record_sha256=record_pin, published_sha256=transport_pin)
            with self.assertRaises(ValueError):
                self.local(root, altered, published)
        self.local(root, order, raw)
        chosen = (root/self.path).read_bytes()
        item = self.image('one', 'black', json.loads(chosen), 'A')
        self.local(root, self.order(chosen, images=[item]), chosen)
        advanced = (root/self.path).read_bytes()
        with self.assertRaises(ValueError):
            self.receive(root, order, raw, delivery)
        self.assertEqual(advanced, (root/self.path).read_bytes())

    def test_reject_invalid_originals_before_build(self):
        for bound in (False, True):
            root = self.root('bound' if bound else 'local')
            self.local(root, self.initial)
            raw = (root/self.path).read_bytes()
            self.local(root, self.choice(raw), raw)
            raw = (root/self.path).read_bytes()
            job = json.loads(raw)
            index = (root/current.INDEX).read_bytes()
            folder = (root/self.path).parents[1]
            before = set(folder.rglob('*'))
            predecessor = self.transport(raw) if bound else raw

            def submit(item):
                order = self.order(raw, images=[item])
                if bound:
                    order['source']['published_sha256'] = io.checksum(predecessor)
                    delivery = self.delivery(order, raw)
                    return lambda: self.receive(root, order, predecessor, delivery)
                return lambda: self.local(root, order, predecessor)

            for name in ('.current-operation.json', 'current/record.json', 'current/RECORD.JSON', 'data/.hidden', 'jpeg'):
                with self.subTest(bound=bound, name=name):
                    jpeg = name == 'jpeg'
                    target = None if jpeg else f'content/authoring/pz-current/{name}/child.png'
                    item = self.image('bad', 'green', job, 'A', target=target, jpeg=jpeg)
                    attempt = submit(item)
                    with patch.object(current, 'build', wraps=current.build) as builder:
                        for _ in range(2):
                            with self.assertRaises(ValueError):
                                attempt()
                        builder.assert_not_called()
                    self.assertEqual(raw, (root/self.path).read_bytes())
                    self.assertEqual(index, (root/current.INDEX).read_bytes())
                    self.assertEqual(before, set(folder.rglob('*')))
            conflict = self.image('conflict', 'green', job, 'A', target='content/authoring/pz-current/data/blue.png/child.png')
            with self.assertRaises(ValueError):
                submit(conflict)()
            valid = submit(self.image('valid', 'green', job, 'A'))
            self.assertEqual(valid()['offer']['sources']['A'], 'valid')
            self.assertEqual(valid()['status'], 'reused')

    def test_template_evidence(self):
        root = self.root('templates')
        self.local(root, self.initial)
        raw = (root/self.path).read_bytes()
        self.local(root, self.choice(raw), raw)
        raw = (root/self.path).read_bytes()
        job = json.loads(raw)
        item = self.image('one', 'black', job, 'A')
        for change in (lambda i: i.update(binding='0'*64), lambda i: i.update(preview_sha256='0'*64),
                       lambda i: i['asset'].update(rights=None), lambda i: i['asset']['review'].pop('Q-M02')):
            other = deepcopy(item)
            change(other)
            if other['binding'] == item['binding']:
                other['binding'] = self.offers.template_binding(job, other['asset'], 1)
            with self.assertRaises(ValueError):
                self.local(root, self.order(raw, images=[other]), raw)
            self.assertEqual(raw, (root/self.path).read_bytes())
        self.local(root, self.order(raw, images=[item]), raw)
        raw = (root/self.path).read_bytes()
        renamed = self.image('copy', 'black', json.loads(raw), 'B')
        result = self.local(root, self.order(raw, images=[renamed]), raw)
        self.assertEqual(result['offer']['sources'], dict(direct='blue', A='one'))


class CurrentAuthoringTests(unittest.TestCase):
    def setUp(self):
        # The existing lifecycle fixtures model legacy records and their continuation.
        self.enterContext(patch.object(work_refs, 'EXTERNAL_NEW_JOBS', False))
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.work=Path(self.temp.name);self.root=checkout(self.work/'checkout')
        git(self.root,'init','-q','-b','main');git(self.root,'config','core.autocrlf','false');git(self.root,'config','user.email','test@example.invalid');git(self.root,'config','user.name','Synthetic test')
        self.base=commit(self.root,'base')
        self.input=make(self.work/'input')
        self.incoming=json.loads((self.input/'manifest.json').read_bytes())
        self.payload={};self.sources=self.work/'sources';self.sources.mkdir()
        from tests.puzzle_production.current_fixtures import brief_job
        self.job=brief_job('pz-current',self.base)

    def file(self,name,raw):
        self.payload[name]=raw
        (self.sources/name).parent.mkdir(parents=True,exist_ok=True);(self.sources/name).write_bytes(raw)
        return content.ref('content/authoring/'+self.job['puzzle_id']+'/data/'+name,raw)

    def asset(self,id,role,filename='reveal.png'):
        return {'id':id,'role':role,'label':id,'file':self.file(id+'.png',(self.input/filename).read_bytes()),
                'rights':self.incoming['reveal']['rights'],'review':judgment(current.CRITERIA[role])}

    def request(self):
        name=current.path(self.job['puzzle_id']);raw=io.read(self.root,name,current.LIMIT,missing=True)
        used={r['file'] for r in current.references(self.job)}
        prefix = 'content/authoring/' + self.job['puzzle_id'] + '/data/'
        files=[{'path':prefix+n,'source':n,'bytes':len(b),'sha256':io.checksum(b)}
               for n,b in self.payload.items() if prefix+n in used]
        return {'format':current.REQUEST,'record':deepcopy(self.job),'expected':io.checksum(raw),'files':files}

    def publish(self):
        result=authoring_builder.build(self.request(),self.sources,self.work,self.root)
        self.job=json.loads((self.root/current.path(self.job['puzzle_id'])).read_bytes())
        return result

    def raster_ready(self):
        self.job['assets']=[self.asset('reveal-a','reveal'),self.asset('reveal-b','reveal'),self.asset('reveal-c','reveal')]
        self.job['state']='reveal_review';self.publish()
        data = self.root/'content/authoring'/self.job['puzzle_id']/'data'
        self.assertEqual(len(list(data.glob('*.png'))),3)
        self.job['selected']['reveal']='reveal-b';decide(self.job,'reveal')
        self.job['assets'].append(self.asset('motif-a','motif'));self.job['state']='motif_review';self.publish()
        self.assertFalse((data/'reveal-a.png').exists())
        definition = json.loads((self.input/'definition.json').read_bytes())
        mode = self.incoming['entry']['mode']
        parameters={'width':definition['width'],'height':definition['height'],'mode':mode,'foreground_colors':len(definition['palette']),
                    'size_constraint':'exact','foreground_color_constraint':'exact'}
        self.job['parameters']={'proposed':[parameters],'approved':[parameters]}
        self.job['selected']['motif']='motif-a';decide(self.job,'motif');self.job['state']='raster_review';self.publish()
        raster={'id':'raster-a','label':'Qualified synthetic raster',
                **{k:self.file(k+'.json',(self.input/self.incoming[k]['file']).read_bytes()) for k in ('definition','proof','difficulty')},
                'preview':self.file('raster.png',current.raster_preview(definition, mode=mode)),
                'review':judgment(current.CRITERIA['raster']),'exceptions':[]}
        self.job.update(state='raster_ready',rasters=[raster]);self.publish()

    def approved(self,background='none'):
        self.raster_ready();self.job['selected']['raster']='raster-a';decide(self.job,'raster')
        self.job['state']='background_review';self.publish()
        self.job['selected']['background']=background;decide(self.job,'background')
        self.job['state']='content_ready';self.publish()
        decide(self.job,'final');decide(self.job,'integration');self.job['state']='editorially_approved';self.publish()

    def test_retired_id_is_rejected_by_draft_and_builder(self):
        empty = current.upgrade({**self.job, 'puzzle_id': work_refs.RETIRED_JOB})
        request = dict(format=current.REQUEST, expected=None, files=[], record=empty)
        for enabled in (False, True):
            with patch.object(work_refs, 'EXTERNAL_NEW_JOBS', enabled):
                with self.assertRaisesRegex(ValueError, 'ID is reserved'):
                    current.new_draft(empty)
                with self.assertRaisesRegex(ValueError, 'ID is reserved'):
                    current.build(request, self.sources, self.root)
        self.assertFalse((self.root / current.path(work_refs.RETIRED_JOB)).exists())

    def test_regular_first_builder_uses_the_bound_origin(self):
        empty = current.upgrade(self.job)
        with patch.object(work_refs, 'EXTERNAL_NEW_JOBS', True):
            external = current.new_draft(empty)
            ref = self.file('original.png', (self.input / 'reveal.png').read_bytes())
            external['assets'].append(dict(id='input', role='input', label='Synthetic input',
                                           file=ref, rights=None, review={}))
            item = dict(path=ref['file'], source='original.png', bytes=ref['bytes'], sha256=ref['sha256'])
            request = dict(format=current.REQUEST, record=external, expected=None, files=[item])
            for binding in (dict(external['asset_origin'], repository_id=1),
                            dict(external['asset_origin'], anchor='1' * 40)):
                with self.assertRaises(ValueError):
                    current.build(dict(request, record={**external, 'asset_origin': binding}), self.sources, self.root)
            current.build(request, self.sources, self.root)
        built = json.loads((self.root / current.path(self.job['puzzle_id'])).read_bytes())
        self.assertEqual(built['asset_origin'], work_refs.external_assets().binding())
        self.assertEqual(built['assets'], external['assets'])

    def test_bound_v4_roundtrip_and_closed_generation(self):
        from unittest.mock import patch
        from tools import work_publish, work_refs

        from tools import production_remote_reader as independent
        origin = work_refs.external_assets()
        self.assertEqual(independent.EXTERNAL_ASSET_ORIGIN, (origin.repository, origin.repository_id, origin.anchor))
        legacy = current.upgrade(self.job)
        self.assertEqual(current.new_draft(legacy), legacy)
        with patch.object(work_refs, 'EXTERNAL_NEW_JOBS', True):
            external = current.new_draft(legacy)
            self.assertEqual(external['asset_origin'], origin.binding())
            self.assertEqual(external['budgets'], legacy['budgets'])
        self.assertEqual(current.validate(external), external)
        with patch.object(work_refs, 'EXTERNAL_ASSETS', None), self.assertRaisesRegex(ValueError, 'not provisioned'):
            current.external_draft(legacy)
        origin = work_refs.AssetOrigin('synthetic/assets', 813, 'c' * 40)
        with patch.object(work_refs, 'EXTERNAL_ASSETS', origin):
            draft = current.external_draft(legacy)
            binding = dict(id=19, **draft['asset_origin'])
            published = {k: v for k, v in draft.items() if k != 'asset_origin'}
            published.update(format=current.findings.PUBLISHED_V5, work_release=binding)
            self.assertEqual(work_publish.local_record(current.validate(published)), draft)
            self.assertEqual(current.projection(published, current.encoded(published))['format'],
                             presentation.INFO_FORMAT)
            old = dict(published, format=current.findings.PUBLISHED_V4)
            del old['info']
            self.assertEqual(current.projection(old, current.encoded(old))['format'], presentation.ORIGIN_FORMAT)
            with self.assertRaises(ValueError):
                current.check_transition(old, published)
            for changed in [dict(repository='other/assets'), dict(repository_id=True),
                            dict(anchor='d' * 40), dict(id=True), dict(extra=1)]:
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    current.validate(dict(published, work_release={**binding, **changed}))
            with self.assertRaises(ValueError):
                current.check_transition(published, legacy)
            with self.assertRaises(ValueError):
                current.check_transition(legacy, draft)

    def test_external_editorial_approval_binds_text_and_evidence(self):
        self.job = with_info(self.job)
        draft = self.job['info']['draft']
        draft.update(kind='fact', text='Ein synthetischer Testtext.',
                     sources=[dict(title='Testquelle', locator='S. 1', claim='Erste Aussage')])
        self.publish()
        self.approved()
        out = self.work/'external'
        current.prepare(self.root, current.path('pz-current'), out)
        self.assertFalse((out/integration_input.PW_SOURCE).exists())
        manifest = out/'manifest.json'
        original = manifest.read_bytes()
        self.assertEqual(catalog_integration.integrate(out, self.root)['status'], 'planned')
        for field in ('text', 'claim'):
            changed = json.loads(original)
            editorial = changed['editorial']
            note = editorial['note']
            if field == 'text':
                note['draft']['text'] = 'Zweiter synthetischer Testtext.'
            else:
                note['draft']['sources'][0]['claim'] = 'Andere Aussage'
            current.notes.ready(note)
            editorial['binding'] = current.digest([note, editorial['decision']])
            changed['approval']['selection_sha256'] = integration_input.selection(changed)
            manifest.write_bytes(current.encoded(changed))
            for apply in (False, True):
                with self.subTest(field=field, apply=apply), patch.object(catalog_integration.transaction, 'execute') as write:
                    with self.assertRaisesRegex(ValueError, 'Endabnahme'):
                        catalog_integration.integrate(out, self.root, apply=apply)
                    write.assert_not_called()
        # A standalone handover without the independent review binding must fail closed.
        changed = json.loads(original)
        review = out/'review.json'
        proof = review.read_bytes()
        incomplete = json.loads(proof)
        del incomplete['final']
        review.write_bytes(current.encoded(incomplete))
        changed['quality']['review'] = content.ref(review.name, review.read_bytes())
        changed['approval']['selection_sha256'] = integration_input.selection(changed)
        manifest.write_bytes(current.encoded(changed))
        with self.assertRaises(InvalidInput):
            integration_input.Input(out)
        review.write_bytes(proof)
        manifest.write_bytes(original)
        self.assertEqual(catalog_integration.integrate(out, self.root, apply=True)['status'], 'registered')

    def test_editorial_delivery(self):
        from tools.puzzle_production import puzzle_record
        self.job = with_info(self.job)
        self.assertIsNone(self.job['info']['subject']['image'])
        self.publish()
        self.approved('standard')
        job = self.job
        draft = job['info']['draft']
        proposed = current.notes.suggest(job, dict(draft, text='Sternenstaub statt Nebel.'))
        self.assertEqual(proposed['draft'], draft)
        with self.assertRaises(ValueError):
            current.notes.ready(proposed)
        with self.assertRaises(ValueError):
            current.notes.ready(dict(job['info'], draft=dict(draft, kind='fact')))
        for change in (dict(text='Andere Fassung.'), dict(sources=[dict(title='Buch', locator='S. 1', claim='Nebel')])):
            changed = current.notes.edit(job, dict(draft, **change))
            self.assertEqual(changed['selected'], job['selected'])
            self.assertEqual(changed['budgets'], job['budgets'])
            self.assertEqual([d for d in job['decisions'] if d['scope'] not in ('final','integration')], changed['decisions'])
            with self.assertRaisesRegex(ValueError, 'Stale decision'):
                current.validate(dict(changed, decisions=job['decisions']))
        with self.assertRaises(ValueError):
            current.validate(dict(job, title='Anderes Motiv'))
        self.job = current.notes.edit(job, dict(draft, text=''))
        self.publish()
        self.assertEqual(self.job['info']['draft']['text'], '')
        self.job = current.notes.edit(self.job, draft)
        self.publish()
        decide(self.job, 'final')
        decide(self.job, 'integration')
        self.job['state'] = 'editorially_approved'
        self.publish()
        out = self.work/'integration'
        current.prepare(self.root, current.path('pz-current'), out)
        integration_input.Input(out)
        self.assertEqual(catalog_integration.integrate(out, self.root)['status'], 'planned')
        self.assertEqual(catalog_integration.integrate(out, self.root, apply=True)['status'], 'registered')
        record = puzzle_record.decode((self.root/puzzle_record.path('pz-current')).read_bytes(), 'pz-current')
        self.assertEqual(record['format'], puzzle_record.INFO_FORMAT)
        self.assertNotIn('info', puzzle_record.runtime_row(record))
        self.assertEqual(record['info'], current.notes.pair(record['info']['internal']['context'], self.job['info']))
        self.assertEqual(catalog_integration.integrate(out, self.root, apply=True)['status'], 'no-op')
        record['info']['internal']['exception'] = 'Andere Fassung'
        with self.assertRaises(ValueError):
            puzzle_record.decode(puzzle_record.encode(record), 'pz-current')
        with self.assertRaises(ValueError):
            puzzle_record.encode(dict(record, name='x'*131072))

    def test_registration_replay_preserves_reviewed_info_correction(self):
        from tools import motif_info, motif_stock
        from tools.puzzle_production import puzzle_record

        self.job = with_info(self.job)
        self.publish()
        self.approved('standard')
        key = self.job['puzzle_id']
        out = self.work / 'integration'
        current.prepare(self.root, current.path(key), out)
        self.assertEqual(integration_input.Input(out).value['format'], integration_input.INFO_FORMAT)

        def originals():
            return {p.relative_to(out): p.read_bytes() for p in out.rglob('*') if p.is_file()}

        incoming = originals()
        self.assertEqual(catalog_integration.integrate(out, self.root, apply=True)['status'], 'registered')
        path = self.root / puzzle_record.path(key)
        first = puzzle_record.decode(path.read_bytes(), key)['info']
        draft = dict(kind='fiction', text='Die Wolkenmaus webt ihre Nester aus Mondlicht.',
                     sources=[dict(title='Wolkenatlas', locator='S. 7', claim='Nest aus Mondlicht')],
                     exception='Kurzes synthetisches Beispiel.')
        with motif_info.session(self.work / 'desk.sqlite') as db:
            desk = motif_info.Desk(db, self.root)
            desk.edit(key, draft)
            revision = desk.show(key)['revision']
            desk.review(key, revision)
            data, _ = desk.export()
            binding = (first['player']['revision'], revision)
            row, = motif_stock.process(self.root, db, [key], data=data, apply=True, corrections={key: binding})
            self.assertEqual(row['status'], 'integrated', row)
        corrected = path.read_bytes()
        record = puzzle_record.decode(corrected, key)
        self.assertEqual(record['format'], puzzle_record.INFO_FORMAT)
        self.assertEqual(record['info'], row['after'])
        self.assertNotEqual(first['player']['row']['text'], draft['text'])
        self.assertNotEqual(first['internal']['sources'], draft['sources'])
        self.assertEqual(record['info']['player']['row']['text'], draft['text'])
        self.assertEqual(record['info']['internal']['sources'], draft['sources'])

        self.assertEqual(originals(), incoming)
        with self.assertRaisesRegex(InvalidInput, 'Occupied ID differs; use the explicit revision operation'):
            catalog_integration.integrate(out, self.root, apply=True)
        after = path.read_bytes()
        self.assertEqual(after, corrected)
        info = puzzle_record.decode(after, key)['info']
        self.assertEqual(info['player']['row']['text'], draft['text'])
        self.assertEqual(info['internal']['sources'], draft['sources'])

    def test_five_phases_without_history_and_current_ri_input(self):
        self.publish();self.approved()
        files=[p.relative_to(self.root).as_posix() for p in (self.root/'content/authoring').rglob('*') if p.is_file()]
        self.assertEqual(len([n for n in files if n.endswith('record.json')]),1)
        self.assertFalse(any(any(s in n for s in ('package.zip','handoff','inventory','workspace.json','current-view','operation.json','rulebook')) for n in files))
        source=LocalSource(self.root);raw=(self.root/current.path('pz-current')).read_bytes()
        view=current.projection(self.job,raw);facts=presentation.inspect(source,None,view)
        self.assertEqual(facts['composition']['raster'],'raster-a')
        self.assertEqual(facts['state'],'editorially_approved')
        out=self.work/'integration';current.prepare(self.root,current.path('pz-current'),out)
        integration_input.Input(out)
        self.assertEqual(catalog_integration.integrate(out,self.root,apply=True)['status'],'registered')
        self.assertEqual(catalog_integration.integrate(out,self.root,apply=True)['status'],'no-op')

    def finding(self, target, key, criterion='Q-H02', rule='hint-contrast'):
        f = current.findings
        row = {'target': target, 'content': f.identity(self.job, target), 'id': key,
               'criterion': criterion, 'rule': rule, 'properties': 'blue #3c5970',
               'context': 'small crossed-out row clue 12', 'effect': 'weak contrast',
               'extent': 'last digit only', 'description': 'Synthetic pale digit',
               'method': 'Synthetic fixture inspection', 'actor': 'Synthetic reviewer',
               'timestamp_utc': '2026-11-22T09:00:00Z', 'result': 'Warnung', 'decision': None}
        self.job['findings'].append(row)
        if target != f.COMBINATION:
            f.subjects(self.job)[target]['review'][criterion]['result'] = row['result']
        return row

    def accept(self, row, text='Blau beibehalten', action='accept'):
        current.findings.declare(row, expected=current.findings.binding(row), action=action,
                                 treatment=text, actor='Synthetic owner', timestamp_utc='2026-11-22T10:00:00Z',
                                 statement='Synthetic submitted decision for ' + row['id'])

    def test_mixed_candidates_and_combined_decision_through_completion(self):
        self.raster_ready()
        self.job = current.upgrade(self.job)
        a = self.job['rasters'][0]
        b, c = deepcopy(a), deepcopy(a)
        b['id'], c['id'], c['proof'] = 'raster-b', 'raster-c', None
        self.job['rasters'].extend([b, c])
        self.finding('raster-b', 'contrast')
        self.job['state'] = 'raster_review'
        self.publish()
        first = self.finding('raster-a', 'contrast')
        self.finding('raster-a', 'assignment', rule='hint-colour-assignment')
        self.accept(first)
        self.publish()
        self.job['selected']['raster'] = 'raster-a'
        decide(self.job, 'raster')
        self.job['state'] = 'background_review'
        with self.assertRaisesRegex(InvalidInput, 'blocked'):
            self.publish()
        self.accept(next(r for r in self.job['findings'] if r['id'] == 'assignment'), current.findings.DEFAULT)
        self.publish()
        self.assertEqual([r['id'] for r in self.job['rasters']], ['raster-a'])
        self.job['selected']['background'] = 'standard'
        decide(self.job, 'background')
        combined = self.finding(current.findings.COMBINATION, 'joint', 'Q-H01', 'cell-contrast')
        self.accept(combined, 'Linienkontrast bei Standard belassen')
        self.job['state'] = 'content_ready'
        self.publish()
        different = deepcopy(self.job)
        different['selected']['background'] = 'none'
        with self.assertRaisesRegex(InvalidInput, 'Stale finding'):
            current.validate(different)
        decide(self.job, 'final')
        decide(self.job, 'integration')
        self.job['state'] = 'editorially_approved'
        self.publish()
        work = commit(self.root, 'approved finding decisions')
        out = self.work/'prepared'
        current.prepare(self.root, current.path('pz-current'), out)
        exported = self.work/'export'
        integration_input.export(out, exported)
        review = json.loads((exported/'review.json').read_bytes())
        self.assertEqual([r['decision']['treatment'] for r in review['findings']],
                         ['Blau beibehalten', current.findings.DEFAULT, 'Linienkontrast bei Standard belassen'])
        self.assertEqual(review['components']['raster']['review']['Q-H02']['result'], 'Warnung')
        git(self.root, 'checkout', '-qb', 'product', self.base)
        self.assertEqual(catalog_integration.integrate(exported,self.root,apply=True)['status'], 'registered')
        self.assertEqual(catalog_integration.integrate(exported,self.root,apply=True)['status'], 'no-op')
        product = commit(self.root, 'selected synthetic result')
        git(self.root, 'checkout', '-qb', 'work', work)
        current.complete(self.root,current.path('pz-current'),product,current_input=exported)

    def diagnostic_raster(self, key, matrix, revision, *, status='solved'):
        from tools.puzzle_production import catalog_analysis, catalog_rating, current_rating
        from tools.puzzle_production.contract import Budget
        from tools.puzzle_production.editor_raster import clues
        from tools.puzzle_production.solver import solve

        definition = json.loads((self.input/'definition.json').read_bytes())
        definition.update(width=len(matrix[0]), height=len(matrix), solution=matrix, revision=revision,
                          rows=[clues(row) for row in matrix], columns=[clues(column) for column in zip(*matrix)])
        raw = current.encoded(definition)
        name = key+'-definition.json'
        ref = self.file(name, raw)
        proof = solve(catalog_rating.definition(raw)[1], Budget())
        self.assertEqual(proof['status'], status)
        rating = None
        if status == 'solved':
            checked = catalog_analysis.analyze_single(self.sources/name, self.work/(key+'-analysis'), production_mode='mono')
            rating = self.file(key+'-rating.json', current.encoded(current_rating.from_checked(checked)))
        return {'id': key, 'label': key, 'definition': ref, 'review': judgment(current.CRITERIA['raster']),
                'preview': self.file(key+'.png', current.raster_preview(definition, mode='mono')),
                'proof': self.file(key+'-proof.json', current.encoded(proof)), 'difficulty': rating,
                'exceptions': []}

    def diagnostic_job(self):
        from PIL import Image
        image = Image.new('RGBA', (80, 24), (30, 30, 30, 255))
        image.putpixel((0, 0), (0, 0, 0, 0))
        image.save(self.input/'reveal.png')
        self.raster_ready()
        self.job = current.upgrade(self.job)
        self.job['state'] = 'raster_review'
        end = [[1]*17, [1]*17, [0]*17]
        a = self.diagnostic_raster('raster-a', [[0]*3+row for row in end], 1)
        b = self.diagnostic_raster('raster-b', end, 2)
        frame = self.diagnostic_raster('raster-frame', [[0]+[1]*18+[0], [0]*20, [0]*20], 2)
        option = {'format': current.raster_parameters.FORMAT,
                  'constraints': {'width': {'kind': 'approximate', 'target': 20, 'minimum': 18, 'maximum': 22},
                                  'height': {'kind': 'exact', 'target': 3, 'minimum': 3, 'maximum': 3},
                                  'foreground_colors': {'kind': 'exact', 'target': 1, 'minimum': 1, 'maximum': 1}},
                  'imports': [{'width': 20, 'height': 3, 'mode': 'mono', 'foreground_colors': 1,
                               'method': 'area', 'fit': 'exact', 'actual_crop': [0, 0, 20, 3]}],
                  'derivation': {'cell_edits': False, 'empty_edge_crop': ['left'], 'protected_features': []}}
        self.job['parameters'] = {'approved': [option], 'proposed': [option]}
        decide(self.job, 'motif')
        motif = next(a for a in self.job['assets'] if a['id'] == self.job['selected']['motif'])
        protection = {'before_sha256': a['definition']['sha256'], 'motif_sha256': motif['file']['sha256'],
                      'cells': [[False]*20 for _ in end]}
        b['crop_diagnosis'] = {'format': current.CROP_DIAGNOSIS, 'before': a['definition'], 'preview': a['preview'],
                               'protection': self.file('protected.json', current.encoded(protection)),
                               'parameters_sha256': current.digest(option), 'rectangle': [3, 0, 20, 3]}
        self.job['rasters'] = [a, b, frame]

    def select_for_integration(self, candidate):
        self.job['selected'].update(raster=candidate, background='none')
        for scope in ('raster', 'background', 'final', 'integration'):
            decide(self.job, scope)
        self.job['state'] = 'editorially_approved'

    def read_diagnostics(self):
        raw = current.encoded(self.job)
        source = LocalSource(self.root)
        return current.detail(source, None, current.projection(self.job, raw))['candidates']

    def test_corridor_draft_requires_fresh_parameter_and_motif_decisions(self):
        from tools.production_workspace.repository import Repository, configure
        from tools.production_workspace.server import Service
        self.diagnostic_job(); self.publish()
        commit(self.root, 'synthetic diagnostics')
        state = self.work/'state'
        configure(self.root, state, refs=['main'])
        service = Service(Repository(state))
        listing = service.listing()
        self.assertFalse(listing['errors'])
        jid = listing['jobs'][0]['id']
        detail = service.detail(jid)
        cards = detail['facts']['candidates']
        self.assertEqual([o['id'] for o in detail['offers']], ['raster-a'])
        self.assertEqual({a['id']: a['role'] for a in detail['assets']}['raster-b'], 'raster_draft')
        crop = cards['raster-b']['diagnostics']['crop']
        self.assertEqual((crop['before'], crop['after'], crop['removed']['left'], crop['removed_cells']),
                         ({'width': 20, 'height': 3}, {'width': 17, 'height': 3}, 3, 9))
        self.assertEqual(crop['changes'], {'width': {'previous': 18, 'proposed': 17}})
        a,b,_ = self.job['rasters']
        for asset, ref in ((crop['before_asset'], a['preview']), ('raster-b', b['preview'])):
            data, mime = service.picture(jid, asset)
            self.assertEqual((io.checksum(data), mime), (ref['sha256'], 'image/png'))

        original = deepcopy(self.job)
        self.select_for_integration('raster-b')
        with self.assertRaisesRegex(InvalidInput, 'parameter option'):
            self.publish()
        self.job = deepcopy(original)
        self.job['parameters']['approved'] = [crop['alternative']]
        with self.assertRaisesRegex(InvalidInput, 'Stale decision: motif'):
            self.publish()
        decide(self.job, 'motif')
        with self.assertRaisesRegex(InvalidInput, 'stale parameters'):
            self.publish()
        self.job['rasters'][1]['crop_diagnosis']['parameters_sha256'] = current.digest(crop['alternative'])
        self.select_for_integration('raster-b')
        self.publish()
        output = self.work/'approved-crop'
        current.prepare(self.root, current.path('pz-current'), output)
        self.assertEqual(integration_input.Input(output).definition['width'], 17)

    def test_current_crop_rejects_false_originals_and_preserves_sibling_view(self):
        self.diagnostic_job(); self.publish()
        good = deepcopy(self.job)
        b = self.job['rasters'][1]
        before = b['crop_diagnosis']
        path = self.root/before['protection']['file']
        data = path.read_bytes()
        path.write_bytes(b'changed')
        try:
            cards = self.read_diagnostics()
            self.assertTrue(cards['raster-a']['qualified'])
            self.assertNotIn('crop', cards['raster-b']['diagnostics'])
            self.assertRegex(' '.join(cards['raster-b']['missing']), 'Beschnittoriginal oder -bindung nicht prüfbar')
        finally:
            path.write_bytes(data)
        for scenario in ('protected-cell', 'exact-axis', 'unapproved-side', 'different-image', 'filled-cell'):
            with self.subTest(scenario=scenario):
                self.job = deepcopy(good)
                a, b, frame = self.job['rasters']
                crop = b['crop_diagnosis']
                option = self.job['parameters']['approved'][0]
                if scenario in ('exact-axis', 'unapproved-side'):
                    if scenario == 'exact-axis':
                        option['constraints']['width'].update(kind='exact', minimum=20, maximum=20)
                    option['derivation']['empty_edge_crop'] = []
                    crop['parameters_sha256'] = current.digest(option)
                    decide(self.job, 'motif')
                elif scenario == 'different-image':
                    crop['preview'] = b['preview']
                else:
                    mask = json.loads(data)
                    if scenario == 'filled-cell':
                        definition = json.loads((self.root/a['definition']['file']).read_bytes())
                        filled = self.diagnostic_raster('raster-filled', [[1]+row[1:] for row in definition['solution']], 1)
                        crop.update(before=filled['definition'], preview=filled['preview'])
                        mask['before_sha256'] = filled['definition']['sha256']
                    else:
                        mask['cells'][0][0] = True
                    crop['protection'] = self.file(scenario+'.json', current.encoded(mask))
                expected = {'protected-cell': 'nonempty or protected', 'filled-cell': 'nonempty or protected',
                            'exact-axis': 'Unapproved empty-edge crop', 'unapproved-side': 'Unapproved empty-edge crop',
                            'different-image': 'preview differs'}[scenario]
                with self.assertRaisesRegex(InvalidInput, expected):
                    self.publish()

    def test_frame_diagnosis_and_exception_keep_independent_gates(self):
        self.diagnostic_job(); self.publish()
        cards = self.read_diagnostics()
        frame = cards['raster-frame']['diagnostics']['frame']
        self.assertEqual(frame['edges'], {'left': False, 'right': False, 'top': True, 'bottom': False})
        self.assertEqual((frame['criterion'], frame['result'], frame['axes'], frame['exception']),
                         ('H-01', 'nicht erfüllt', ['width'], None))
        raster = self.job['rasters'][2]
        exception = {'criterion': 'frame', 'candidate_id': raster['id'], 'revision': 2,
                     'definition_sha256': raster['definition']['sha256'], 'actor': 'Synthetic owner',
                     'timestamp_utc': '2026-11-22T10:00:00Z', 'statement': 'Allow the measured horizontal margin.',
                     'evidence': self.file('frame-evidence.txt', b'Synthetic decision for raster-frame revision 2.')}
        for field, value in [('candidate_id','raster-a'), ('revision',1), ('definition_sha256','0'*64),
                             ('evidence',self.file('empty.txt', b' '))]:
            with self.subTest(field=field):
                raster['exceptions'] = [{**exception, field: value}]
                with self.assertRaisesRegex(InvalidInput, 'frame exception|technical exception|exception evidence'):
                    self.publish()
        custom = deepcopy(self.job)
        self.finding('raster-frame', 'frame-acceptance')
        row = self.job['findings'][0]
        row.update(criterion='H-01', rule='frame')
        with self.assertRaisesRegex(InvalidInput, 'cannot be accepted'):
            self.accept(row)
        with self.assertRaisesRegex(InvalidInput, 'Invalid concrete finding'):
            self.publish()
        self.job = custom
        self.job['rasters'][2]['exceptions'] = [exception]
        self.publish()
        legacy = deepcopy(self.job)
        legacy['rasters'][2]['exceptions'] = [{k: v for k, v in exception.items()
                                              if k not in ('candidate_id', 'revision')}]
        current.check_transition(legacy, deepcopy(legacy))
        with self.assertRaisesRegex(ValueError, 'New frame exception'):
            current.check_transition(self.job, legacy)
        cards = self.read_diagnostics()
        self.assertTrue(cards['raster-frame']['qualified'])
        self.assertEqual(cards['raster-frame']['diagnostics']['frame']['result'], 'nicht erfüllt')
        self.assertEqual(cards['raster-frame']['diagnostics']['frame']['exception'], exception)
        original = deepcopy(self.job)
        stalled = self.diagnostic_raster('raster-stalled', [[0,1,0]+[0]*17, [0,0,1]+[0]*17, [0]*20],
                                         2, status='stalled')
        stalled['exceptions'] = [{**exception, 'candidate_id': stalled['id'], 'definition_sha256': stalled['definition']['sha256']}]
        self.job['rasters'].append(stalled)
        self.publish()
        stalled_card = self.read_diagnostics()[stalled['id']]
        self.assertFalse(stalled_card['qualified'])
        self.assertFalse(stalled_card['choosable'], '#1105: never choosable without a certified proof')
        self.assertIn('Vollständiger Logiknachweis fehlt', stalled_card['missing'])
        self.assertTrue(self.read_diagnostics()['raster-frame']['choosable'])
        reviewed = deepcopy(self.job)
        self.job['rasters'][2]['review'] = {}
        self.publish()
        self.assertFalse(self.read_diagnostics()['raster-frame']['choosable'],
                         'without the published technical facts the certification is unknown')
        with qualification.operation():
            qualification._published(self.job)  # As the PW server reads a published record.
            pending = self.read_diagnostics()['raster-frame']
        self.assertEqual((pending['qualified'], pending['choosable']), (False, True),
                         '#1105: a certified raster is choosable before its editorial judgments')
        self.assertIn('Prüfung fehlt: Q-R01', pending['missing'])
        self.job = reviewed
        self.publish()
        self.assertIsNotNone(stalled_card['diagnostics']['frame']['exception'])
        for missing in ('proof', 'difficulty'):
            self.job = deepcopy(original)
            self.job['rasters'][2][missing] = None
            self.select_for_integration('raster-frame')
            with self.assertRaisesRegex(InvalidInput, 'proof and difficulty'):
                self.publish()
        self.job = deepcopy(original)
        self.select_for_integration('raster-frame')
        self.publish()
        output = self.work/'approved-frame'
        current.prepare(self.root, current.path('pz-current'), output)
        manifest = json.loads((output/'manifest.json').read_bytes())
        manifest['quality']['exceptions'][0]['candidate_id'] = 'raster-a'
        manifest['approval']['selection_sha256'] = integration_input.selection(manifest)
        (output/'manifest.json').write_bytes(current.encoded(manifest))
        with self.assertRaisesRegex(InvalidInput, 'Foreign or stale frame exception'):
            integration_input.Input(output)

    def test_core_reveal_findings_cannot_be_accepted(self):
        from io import BytesIO
        from PIL import Image
        self.job = current.upgrade(self.job)
        self.job['state'] = 'reveal_review'
        asset = self.asset('one', 'reveal')
        self.job['assets'] = [asset]
        core = self.finding('one', 'style', 'Q-B02', 'illustration')
        with self.assertRaises(InvalidInput):
            self.accept(core)
        opaque = BytesIO()
        Image.new('RGB', (8, 8)).save(opaque, format='PNG')
        asset['file'] = self.file('opaque.png', opaque.getvalue())
        self.job['findings'] = []
        asset['review'] = judgment(current.CRITERIA['reveal'])
        checked = current.Checked(self.job, lambda n, limit: opaque.getvalue())
        self.assertFalse(checked.qualified('one'))
        self.job['brief'] += '\nBildgrund: ausdrücklich deckend'
        self.assertTrue(current.Checked(self.job, lambda n, limit: opaque.getvalue()).qualified('one'))

    def test_selected_background_profile_and_all_phase_treatments_reach_export(self):
        from io import BytesIO
        from PIL import Image
        self.raster_ready()
        self.job = current.upgrade(self.job)
        for target,key,rule in [('reveal-b','Q-B02','illustration-detail'),('motif-a','Q-M02','area-use')]:
            self.accept(self.finding(target, 'detail', key, rule), target+' beibehalten')
        self.job['selected']['raster'] = 'raster-a'
        decide(self.job, 'raster')
        self.job['state'] = 'background_review'
        image = Image.new('RGBA',(30,10))
        image.putpixel((2,5),(20,30,40,255))
        original = BytesIO()
        image.save(original,format='PNG')
        asset = self.asset('sky','background')
        asset.update(file=self.file('sky-original.png',original.getvalue()),
                     profile='picross-background-png2304x768-v1',prepared=None)
        self.job['assets'].append(asset)
        self.accept(self.finding('sky','stroke','Q-HG04','stroke-quality'),'Strich bewahren')
        self.publish()
        self.job['selected']['background'] = 'sky'
        decide(self.job,'background')
        self.job['state'] = 'content_ready'
        with self.assertRaisesRegex(InvalidInput,'Prepared'):
            self.publish()
        self.job['selected']['background'] = None
        self.job['decisions'] = [d for d in self.job['decisions'] if d['scope'] != 'background']
        self.job['state'] = 'background_review'
        prepared = self.work/'prepared.png'
        current.prepare_background(self.sources/'sky-original.png',prepared,profile_id=asset['profile'])
        bound = current.findings.subjects(self.job)['sky']
        bound['prepared'] = {'original_sha256':asset['file']['sha256'],'profile':asset['profile'],
                             'file':self.file('sky-output.png',prepared.read_bytes())}
        bound['prepared']['inspection'] = {'sha256': bound['prepared']['file']['sha256'],
                                            'review': deepcopy(bound['review'])}
        self.publish()
        self.job['selected']['background'] = 'sky'
        decide(self.job,'background')
        self.job['instructions']['sky'] = ['Kontur weiterhin hell halten']
        decide(self.job,'final')
        decide(self.job,'integration')
        self.job['state'] = 'editorially_approved'
        self.publish()
        out=self.work/'final'
        current.prepare(self.root,current.path('pz-current'),out)
        review=json.loads((out/'review.json').read_bytes())
        self.assertEqual({r['target'] for r in review['findings']},{'reveal-b','motif-a','sky'})
        self.assertEqual(review['instructions']['sky'],['Kontur weiterhin hell halten'])
        self.assertEqual(review['components']['background']['sha256'],asset['file']['sha256'])
        self.assertEqual((out/'background.png').read_bytes(),prepared.read_bytes())

    def test_immediate_correction_source_revocation_and_hard_subrules(self):
        f = current.findings
        self.job = current.upgrade(self.job)
        self.job['assets'] = [self.asset('one','reveal'),self.asset('sibling','reveal')]
        row = self.finding('one','edge','Q-B03','edge-quality')
        self.accept(row)
        self.publish()
        source = deepcopy(self.job)
        for target in ('next', 'different'):
            self.job['assets'].append(self.asset(target,'reveal'))
            new = self.finding(target,'edge','Q-B03','edge-quality')
            if target == 'different':
                new['extent'] = 'whole silhouette'
            f.carry(source,self.job,'one',target)
            self.assertEqual(f.effective(new), target == 'next')
        self.publish()
        inherited = next(r for r in self.job['findings'] if r['target']=='next')
        self.assertEqual(inherited['decision']['source']['target'], 'one')
        self.accept(inherited, action='revoke')
        self.publish()
        source = deepcopy(self.job)
        self.job['assets'].append(self.asset('last','reveal'))
        last = self.finding('last','edge','Q-B03','edge-quality')
        f.carry(source,self.job,'next','last')
        self.assertIsNone(last['decision'])
        self.assertTrue(f.effective(source['findings'][0]))
        for criterion,rule in [('Q-HG01','context'),('H-07','edge'),('Q-HG04','transparent-space'),
                               ('Q-HG03','technical-composition'),('Q-M01','protected-identity')]:
            with self.assertRaises(InvalidInput):
                self.accept({**last, 'criterion': criterion, 'rule': rule})

    def test_choice_survives_administrative_move_but_changed_bytes_fail(self):
        self.approved();old=self.job['assets'][0]['file'];new=deepcopy(self.job)
        changed=self.file('moved.png',(self.root/old['file']).read_bytes())
        new['assets'][0]['file']=changed;self.job=new;self.publish()
        self.assertFalse((self.root/old['file']).exists())
        self.job['assets'][0]['file']['sha256']='0'*64
        with self.assertRaisesRegex(InvalidInput,'Stale decision'):self.publish()

    def test_missing_swapped_unauthorized_and_invalid_proof_fail(self):
        self.raster_ready()
        original=deepcopy(self.job)
        decide(self.job,'raster')
        self.job['rasters'][0]['definition']['sha256']='0'*64
        with self.assertRaisesRegex(InvalidInput,'Stale decision'):self.publish()
        self.job=deepcopy(original)
        self.job['selected']['raster']='raster-a';self.job['state']='background_review'
        with self.assertRaisesRegex(InvalidInput,'choice'):self.publish()
        self.job=deepcopy(original);self.job['rasters'][0]['proof']['file']=self.job['rasters'][0]['definition']['file']
        with self.assertRaises(InvalidInput):self.publish()
        self.job=deepcopy(original);proof=json.loads((self.input/'proof.json').read_bytes());proof['final_domains'][0][0]=['c1']
        self.job['rasters'][0]['proof']=self.file('bad-proof.json',current.encoded(proof))
        with self.assertRaises((InvalidInput,ValueError)):self.publish()
        self.job=deepcopy(original);(self.root/self.job['assets'][0]['file']['file']).unlink()
        self.payload.pop('reveal-b.png')
        with self.assertRaises(InvalidInput):self.publish()

    def test_current_builder_waits_for_another_process(self):
        from tools.puzzle_production import writer_wait
        lock = authoring_builder.git_root(self.root) / 'authoring-builder.lock'
        program = """from pathlib import Path
import sys
from tools.puzzle_production.authoring_builder import writer
with writer(Path(sys.argv[1])):
    print('held', flush=True)
    sys.stdin.readline()
"""
        with subprocess.Popen([sys.executable, '-B', '-c', program, str(lock)],
                              cwd=Path(__file__).resolve().parents[2], text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as holder:
            try:
                self.assertEqual(holder.stdout.readline().strip(), 'held')
                with patch.object(writer_wait, 'LIMIT', 0.05), self.assertRaises(writer_wait.BusyTimeout):
                    current.build(self.request(), self.sources, self.root)
                with patch.object(writer_wait, 'sleep', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                    current.build(self.request(), self.sources, self.root)
                self.assertFalse((self.root / current.path(self.job['puzzle_id'])).exists())
                messages = []
                def release(message):
                    messages.append(message)
                    if message.startswith('Wartet'):
                        holder.stdin.close()
                with writer_wait.observe(status=release):
                    current.build(self.request(), self.sources, self.root)
                self.assertTrue(messages[0].startswith('Wartet auf lokalen Schreibzugriff'))
                self.assertEqual(holder.wait(timeout=10), 0)
            finally:
                if holder.poll() is None:
                    holder.terminate()

    def test_safe_publication_conflict_recovery_and_idempotence(self):
        self.job['assets']=[self.asset('reveal-a','reveal')];self.job['state']='reveal_review';request=self.request()
        for boundary in ('journal','files','record','index','pruned'):
            with self.subTest(boundary=boundary):
                def crash(name):
                    if name==boundary:raise RuntimeError('synthetic interruption')
                with patch.object(current,'checkpoint',side_effect=crash):
                    with self.assertRaises(RuntimeError):current.build(request,self.sources,self.root)
                current.build(request,self.sources,self.root)
                self.assertFalse((self.root/'content/authoring/pz-current/.current-operation.json').exists())
                # Create a new actual current metadata change for the next boundary.
                self.job=json.loads((self.root/current.path('pz-current')).read_bytes());self.job['brief']+=' next'
                request=self.request()
        current.build(request,self.sources,self.root)
        before={p:(p.read_bytes(),p.stat().st_mtime_ns) for p in (self.root/'content/authoring').rglob('*') if p.is_file()}
        self.assertEqual(current.build(request,self.sources,self.root)['status'],'reused')
        self.assertEqual(before,{p:(p.read_bytes(),p.stat().st_mtime_ns) for p in before})
        for malformed in ('not-a-list',[{}]):
            bad=deepcopy(request);bad['files']=malformed
            with self.assertRaises(InvalidInput):current.build(bad,self.sources,self.root)
        bad=deepcopy(request);bad['record']['brief']='foreign';bad['expected']='0'*64
        with self.assertRaisesRegex(InvalidInput,'conflict'):current.build(bad,self.sources,self.root)
        bad=deepcopy(request);bad['record']['assets'][0]['file']['file']='../escape.png'
        with self.assertRaises(InvalidInput):current.build(bad,self.sources,self.root)

    def registered(self):
        self.approved();work_commit=commit(self.root,'current work')
        current.prepare(self.root,current.path('pz-current'),self.work/'integration')
        # Product branch starts at clean main; only final product data is integrated.
        git(self.root,'checkout','-qb','product',self.base)
        catalog_integration.integrate(self.work/'integration',self.root,apply=True)
        product=commit(self.root,'selected product only')
        self.assertFalse(git(self.root,'ls-tree','-r','--name-only',product,'--','content/authoring/pz-current'))
        git(self.root,'update-ref','refs/remotes/origin/main',product)
        # Completion runs on the work branch after product-only data is made available.
        git(self.root,'checkout','-qb','work',work_commit)
        self.assertEqual(json.loads((self.root/'game/data/registry.json').read_bytes())['entries'],[])
        result=projector.complete(self.root,current.path('pz-current'),product,current_input=self.work/'integration')
        self.assertEqual(result['status'],'built');completed=commit(self.root,'completed work')
        self.job=json.loads((self.root/current.path('pz-current')).read_bytes())
        return product,completed

    def test_completion_and_retirement_without_work_in_integration_commit(self):
        product,_=self.registered()
        other = 'pz-unselected'
        draft = current.new_draft(current.upgrade(brief_job(other, self.base)))
        current.build(dict(format=current.REQUEST, record=draft, expected=None, files=[]), self.sources, self.root)
        foreign = (self.root / current.path(other)).read_bytes()
        selected = ['pz-unopened', 'pz-current']
        # Resume after own committed definition/record were removed by a partial retirement.
        (self.root/self.job['rasters'][0]['definition']['file']).unlink()
        (self.root/current.path('pz-current')).unlink()
        self.assertEqual(current.retire(self.root,selected,product)['status'],'retired')
        self.assertEqual(current.retire(self.root,selected,product)['status'],'no-op')
        self.assertEqual((self.root / current.path(other)).read_bytes(), foreign)
        entries = json.loads((self.root / current.INDEX).read_bytes())['entries']
        self.assertEqual(entries, [dict(puzzle_id=other, revision='current', record=current.path(other))])


    def test_color_standard_and_accepted_editorial_result(self):
        self.input=make(self.work/'color-input',mode='color',colors=2)
        self.incoming=json.loads((self.input/'manifest.json').read_bytes())
        self.approved('standard')
        from PIL import Image
        preview = self.root/self.job['rasters'][0]['preview']['file']
        with Image.open(preview) as decoded:
            self.assertEqual(decoded.size, (36, 36))
            self.assertEqual(decoded.getpixel((0, 0)), (32, 32, 32, 255))
            self.assertEqual(decoded.getpixel((12, 0)), (221, 102, 0, 255))
            self.assertEqual(decoded.getpixel((12, 12)), (0, 0, 0, 0))
        self.job['rasters'][0]['review']['Q-H01'].update(result='nicht erfüllt',accepted=True,reason='Explicit synthetic editorial exception')
        decide(self.job,'final');decide(self.job,'integration')
        for d in self.job['decisions']:
            if d['scope']=='final':d['statement']+='; accept Q-H01 explicitly'
        self.publish();current.prepare(self.root,current.path('pz-current'),self.work/'accepted-input')
        value=integration_input.Input(self.work/'accepted-input')
        self.assertEqual(value.value['background']['status'],'standard')
        review=json.loads((self.work/'accepted-input/review.json').read_bytes())
        self.assertEqual(review['criteria']['Q-H01']['result'],'failed')
        self.assertTrue(review['criteria']['Q-H01']['accepted'])

    def test_current_helpers_publish_only_result_files(self):
        from tools.puzzle_production import current_tools
        from PIL import Image
        definition=json.loads((self.input/'definition.json').read_bytes())
        definition['palette'][0]['color'] = '000000'
        out=self.work/'current-raster'
        result=current_tools.raster(definition,out,mode='mono')
        self.assertTrue(result['certified'])
        self.assertEqual({p.name for p in out.iterdir()},{'definition.json','proof.json','difficulty.json','preview.png'})
        self.assertEqual(result['files']['proof'],content.ref('proof.json',(out/'proof.json').read_bytes()))
        with Image.open(out/'preview.png') as preview:
            self.assertEqual(preview.getpixel((0, 0)), (0, 0, 0, 0))
            self.assertEqual(preview.getpixel((12, 0)), (0, 0, 0, 255))

    def test_background_only_uses_active_references_and_shared_editor(self):
        from io import BytesIO
        from PIL import Image, PngImagePlugin
        from tools.puzzle_production import editor_cli, editor_change
        capability=Path(__file__).resolve().parents[2]/'game/data/background-capability.json'
        (self.root/'game/data/background-capability.json').write_bytes(capability.read_bytes())
        catalog_integration.integrate(self.input,self.root,apply=True);commit(self.root,'active product')
        entry=self.incoming['entry']
        self.job.update(operation='background',target={'definition':content.ref('game/'+entry['definition'],(self.root/('game/'+entry['definition'])).read_bytes()),
            'reveal':content.ref('game/'+entry['reveal'],(self.root/('game/'+entry['reveal'])).read_bytes()),'mode':'mono'},state='background_review')
        self.job['assets']=[{'id':'active-reveal','role':'reveal','label':'Active reveal','file':self.job['target']['reveal'],'rights':None,'review':{}}]
        self.job['selected']['reveal']='active-reveal'
        stream=BytesIO();info=PngImagePlugin.PngInfo();info.add(b'sRGB',b'\0')
        image=Image.new('RGBA',(2304,768),(0,0,0,0));image.putpixel((20,500),(50,50,50,100));image.save(stream,format='PNG',pnginfo=info)
        self.job['assets'].append({'id':'context-a','role':'background','label':'Synthetic background','file':self.file('context.png',stream.getvalue()),
                                   'rights':self.incoming['reveal']['rights'],'review':judgment(current.CRITERIA['background'])})
        self.publish()
        source=LocalSource(self.root);raw=(self.root/current.path('pz-current')).read_bytes();view=current.projection(self.job,raw)
        facts=presentation.inspect(source,None,presentation.validate(view))
        self.assertEqual(facts['composition']['raster'],'active-raster')
        preview=presentation.asset_bytes(source,None,next(a['location'] for a in view['assets'] if a['id']=='active-raster'),
                                         mode=facts['raster_modes']['active-raster'])
        self.assertTrue(preview.startswith(b'\x89PNG'))
        self.job['selected']['background']='context-a';decide(self.job,'background');decide(self.job,'final');decide(self.job,'integration')
        self.job['state']='editorially_approved';self.publish()
        current.prepare(self.root,current.path('pz-current'),self.work/'bg-change')
        self.assertEqual({p.name for p in (self.work/'bg-change').iterdir()},{'request.json','background.png'})
        plan_path=self.work/'bg-plan.json';editor_cli.plan_file(self.root,self.work/'bg-change/request.json',plan_path)
        self.assertEqual(editor_change.apply(self.root,json.loads(plan_path.read_bytes()))['status'],'updated')
        self.assertIn(self.incoming['reveal']['rights']['usage_basis'],(self.root/'game/art/backgrounds/pz-current.txt').read_text(encoding='utf8'))
        product=commit(self.root,'changed selected background')
        notice=self.root/'game/art/backgrounds/pz-current.txt';actual_notice=notice.read_bytes()
        notice.write_bytes(b'Different rights.\n');wrong=commit(self.root,'wrong current notice')
        with self.assertRaisesRegex(InvalidInput,'rights differ'):
            projector.complete(self.root,current.path('pz-current'),wrong,current_input=self.work/'bg-change')
        notice.write_bytes(actual_notice);product=commit(self.root,'actual background rights')
        projector.complete(self.root,current.path('pz-current'),product,current_input=self.work/'bg-change')

    def assert_budget_increase(self):
        self.job['budgets']['used']['raster_candidates'] = 2
        self.publish()
        path = self.root / current.path('pz-current')
        previous = path.read_bytes()

        self.job['budgets']['limits']['raster_candidates'] += 1
        with self.assertRaisesRegex(InvalidInput, 'Budget increase needs actual authorization'):
            self.publish()
        self.assertEqual(path.read_bytes(), previous)
        decide(self.job, 'budget')
        self.job['decisions'][-1]['binding'] = '0' * 64
        with self.assertRaisesRegex(InvalidInput, 'Stale decision: budget'):
            self.publish()
        self.assertEqual(path.read_bytes(), previous)
        decide(self.job, 'budget')
        self.job['budgets']['used']['raster_candidates'] = 1
        with self.assertRaisesRegex(InvalidInput, 'cannot reset consumed budgets'):
            self.publish()
        self.assertEqual(path.read_bytes(), previous)

        self.job['budgets']['used']['raster_candidates'] = 2
        expected = deepcopy(self.job)
        self.publish()
        self.assertEqual(self.job, expected)

    def test_budget_increase_requires_bound_decision(self):
        self.assert_budget_increase()

    def test_budget_reset_and_midpublication_foreign_edit_are_rejected(self):
        self.job['budgets']['used']['raster_candidates']=2;self.publish()
        self.job['budgets']['used']['raster_candidates']=1
        with self.assertRaisesRegex(InvalidInput,'reset'):self.publish()
        self.job['budgets']['used']['raster_candidates']=2
        self.job['assets']=[self.asset('reveal-a','reveal')];self.job['state']='reveal_review';request=self.request()
        def mutate(boundary):
            if boundary=='record':(self.root/self.job['assets'][0]['file']['file']).write_bytes(b'foreign bytes')
        with patch.object(current,'checkpoint',side_effect=mutate):
            with self.assertRaisesRegex(InvalidInput,'Published current input changed'):current.build(request,self.sources,self.root)
        self.assertTrue((self.root/'content/authoring/pz-current/.current-operation.json').exists())
        with self.assertRaises(InvalidInput):current.build(request,self.sources,self.root)
        self.assertEqual((self.root/self.job['assets'][0]['file']['file']).read_bytes(),b'foreign bytes')


    def test_service_derives_views_and_current_bound_followup_without_archive(self):
        from tools.production_workspace.repository import Repository, configure
        from tools.production_workspace.server import Service
        self.raster_ready();commit(self.root,'current offer')
        state=self.work/'state';configure(self.root,state,refs=['main'])
        service=Service(Repository(state));listing=service.listing()
        self.assertEqual(listing['errors'],[])
        self.assertEqual(len(listing['jobs']),1)
        view=service.detail(listing['jobs'][0]['id'])
        self.assertEqual(view['record']['file'],current.path('pz-current'))
        self.assertEqual(view['offers'][0]['id'],'raster-a')
        self.assertEqual(view['facts']['published']['brief']['text'],self.job['brief'])
        self.assertEqual(view['facts']['published']['role'],'approved')
        self.assertIn(view['facts']['metadata']['difficulty']['level'],['L1','L2','L3','L4','L5'])
        self.assertTrue(service.picture(listing['jobs'][0]['id'],'raster-a')[0].startswith(b'\x89PNG'))
        view['source_url']='https://github.com/venomenon328/picross/tree/'+view['commit']
        module=str(Path(__file__).resolve().parents[2]/'tools/production_workspace/ui/workflow.js')
        script="const assert=require('node:assert/strict'),P=require(process.argv[1]),v=JSON.parse(process.argv[2]);const p=P.prompt(v,{kind:'raster',selection:'raster-a'},{merge:false});assert.ok(p.includes(v.record.file));assert.match(p,/AGENTS.md.*Authoring 0.8.0, Schritt 4/);assert.doesNotMatch(p,/Arbeitsbelege mitführen/);assert.throws(()=>P.prompt(v,{kind:'raster',selection:'wrong'},{}),/wählen/);"
        result=subprocess.run(['node','-e',script,module,json.dumps(view)],capture_output=True,text=True,encoding='utf8')
        self.assertEqual(result.returncode,0,result.stderr)
        (self.root/self.job['rasters'][0]['preview']['file']).write_bytes(b'stale')
        with self.assertRaises(InvalidInput):presentation.inspect(LocalSource(self.root),None,current.projection(self.job,(self.root/current.path('pz-current')).read_bytes()))

    def test_image_helper_keeps_current_outputs_and_background_png_only(self):
        from io import BytesIO
        from PIL import Image
        from tools.puzzle_production import current_tools
        source=self.work/'pixels.png';stream=BytesIO();Image.new('RGBA',(4,4),(41,62,61,255)).save(stream,format='PNG');source.write_bytes(stream.getvalue())
        design=json.loads((Path(__file__).parent/'fixtures/image-design.json').read_bytes());design['variants']=design['variants'][:1]
        design_path=self.work/'design.json';design_path.write_bytes(current.encoded(design))
        out=self.work/'image-result';result=current_tools.image(source,design_path,out,puzzle_id='pz-current',name='Synthetic')
        self.assertEqual(len(result['candidates']),1)
        self.assertEqual({p.name for p in (out/design['variants'][0]['id']).iterdir()},{'definition.json','proof.json','difficulty.json','preview.png'})
        design['mode'] = 'color'
        design['palette'].append({'id': 'unused', 'rgb': '#ff5500'})
        design_path.write_bytes(current.encoded(design))
        invalid = self.work/'rejected'/'image-result'
        with self.assertRaisesRegex(InvalidInput, 'Color foreground color count'):
            current_tools.image(source, design_path, invalid, puzzle_id='pz-current', name='Synthetic')
        self.assertFalse(invalid.parent.exists())
        bg_source=self.work/'bg-source.png';pixels=Image.new('RGBA',(12,4),(41,62,61,128));pixels.putpixel((0,0),(0,0,0,0));pixels.save(bg_source,format='PNG')
        bg=self.work/'prepared.png';current.prepare_background(bg_source,bg)
        with Image.open(bg) as prepared:self.assertEqual(prepared.size,(2304,768))
        self.assertFalse(any(p.name.startswith('.current-') for p in self.work.iterdir()))


    def test_background_reader_references_active_svg_after_editor_image_switch(self):
        from tools.puzzle_production import editor_change, editor_image_input
        from tools.production_workspace.repository import Repository, configure
        from tools.production_workspace.server import Service
        catalog_integration.integrate(self.input,self.root,apply=True)
        svg=b'<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12"><path d="M1 1H11V11H1Z" fill="#202020"/></svg>'
        request={'id':'pz-current','metadata':None,'text':None,'profile':None,'reveal':{'upload':'new'},'background':None}
        plan=editor_change.plan(self.root,request,uploads={'new':{'raw':svg,'suffix':'svg','checked':editor_image_input.validate_reveal(svg,'.svg')}})
        editor_change.apply(self.root,plan)
        entry=self.incoming['entry'];runtime=json.loads((self.root/content.RUNTIME).read_bytes())['entries'][0]
        self.assertNotEqual(runtime['reveal'],entry['reveal'])
        target={'definition':content.ref('game/'+entry['definition'],(self.root/('game/'+entry['definition'])).read_bytes()),
                'reveal':content.ref('game/'+runtime['reveal'],svg),'mode':'mono'}
        self.job.update(operation='background',target=target,state='background_review')
        self.job['assets']=[{'id':'active-reveal','role':'reveal','label':'Active SVG','file':target['reveal'],'rights':None,'review':{}}]
        self.job['selected']['reveal']='active-reveal';self.publish();commit(self.root,'current active SVG work')
        configure(self.root,self.work/'svg-state',refs=['main']);service=Service(Repository(self.work/'svg-state'))
        listing=service.listing();self.assertEqual(listing['errors'],[])
        self.assertEqual(listing['jobs'], [])
        raw = (self.root / current.path('pz-current')).read_bytes()
        projection = current.projection(json.loads(raw), raw)
        source = LocalSource(self.root)
        self.assertEqual(presentation.inspect(source, None, projection)['composition']['reveal'], 'active-reveal')
        self.assertEqual(presentation.asset_bytes(source, None, projection['assets'][0]['location']), svg)
        self.job['target']['reveal']['file']='game/'+entry['reveal']
        with self.assertRaises(InvalidInput):self.publish()


    def background_offers(self):
        from io import BytesIO
        from PIL import Image, PngImagePlugin
        self.raster_ready();self.job['selected']['raster']='raster-a';decide(self.job,'raster')
        for n in range(3):
            stream=BytesIO();info=PngImagePlugin.PngInfo();info.add(b'sRGB',b'\0')
            image=Image.new('RGBA',(2304,768),(0,0,0,0));image.putpixel((20+n,500),(50+n,50,50,100));image.save(stream,format='PNG',pnginfo=info)
            self.job['assets'].append({'id':'context-'+str(n),'role':'background','label':'Synthetic context '+str(n),
                'file':self.file('context-'+str(n)+'.png',stream.getvalue()),'rights':self.incoming['reveal']['rights'],
                'review':judgment(current.CRITERIA['background'])})
        self.job['state']='background_review';self.publish()

    def test_selection_requires_decision_before_any_candidate_is_pruned(self):
        from tests.puzzle_production.current_fixtures import fingerprints
        for role in ('reveal','motif','raster','background'):
            with self.subTest(role=role):
                case=CurrentAuthoringTests();case.setUp();self.addCleanup(case.doCleanups)
                if role=='reveal':
                    case.job['assets']=[case.asset('reveal-'+str(n),'reveal') for n in range(3)]
                    case.job['state']='reveal_review'
                elif role=='background':case.background_offers()
                else:
                    case.raster_ready()
                    if role=='motif':
                        case.job.update(state='motif_review',rasters=[])
                        case.job['selected']['motif']=None;case.job['parameters']['approved']=[]
                        case.job['decisions']=[d for d in case.job['decisions'] if d['scope']=='reveal']
                        case.job['assets'].append(case.asset('motif-b','motif'))
                    else:
                        other=deepcopy(case.job['rasters'][0]);other['id']='raster-b'
                        other['definition']=case.file('alternative-definition.json',(case.input/'definition.json').read_bytes())
                        case.job['rasters'].append(other)
                case.publish();before=fingerprints(case.root/'content/authoring')
                candidates=case.job['rasters'] if role=='raster' else [a for a in case.job['assets'] if a['role']==role]
                case.job['selected'][role]=candidates[0]['id']
                with self.assertRaisesRegex(InvalidInput,'choice'):case.publish()
                self.assertEqual(before,fingerprints(case.root/'content/authoring'))
                decide(case.job,role);case.publish()
                remaining=case.job['rasters'] if role=='raster' else [a for a in case.job['assets'] if a['role']==role]
                self.assertEqual([a['id'] for a in remaining],[candidates[0]['id']])

    def test_completed_work_checks_actual_files_without_solver(self):
        _, completed = self.registered()
        source = LocalSource(self.root)
        record = json.loads(source.read(completed, current.path('pz-current')))
        with patch('tools.puzzle_production.verifier.verify', side_effect=AssertionError('No solver for closure')):
            current.Checked(record, lambda n, limit: source.read(completed, n, limit),
                            technical=False).matches(record['integration']['result'])
            selected = self.root / self.job['assets'][0]['file']['file']
            original = selected.read_bytes()
            swapped = (self.root / self.job['rasters'][0]['preview']['file']).read_bytes()
            for mutation in ('missing', 'swapped', 'changed'):
                selected.write_bytes(original)
                if mutation == 'missing':
                    selected.unlink()
                else:
                    selected.write_bytes(swapped if mutation == 'swapped' else b'foreign work bytes')
                wrong = commit(self.root, 'published ' + mutation + ' selected work')
                with self.assertRaises(InvalidInput):
                    current.Checked(record, lambda n, limit: source.read(wrong, n, limit), technical=False)

    def test_parameter_alternatives_are_complete_options_and_keep_corridor(self):
        self.raster_ready();original=deepcopy(self.job['parameters']['approved'][0])
        other={**original,'width':4,'height':4,'mode':'color','foreground_colors':2}
        self.job['parameters']={'approved':[other,original],'proposed':[other,original]}
        decide(self.job,'motif');self.publish()
        facts=current.Checked(self.job,lambda n,limit:io.read(self.root,n,limit),technical=False)
        self.assertEqual(facts.rasters['raster-a']['mode'],'mono')
        mixed=[{**original,'height':4},{**original,'width':4}]
        self.job['parameters']={'approved':mixed,'proposed':mixed};decide(self.job,'motif')
        with self.assertRaisesRegex(InvalidInput,'complete approved parameter option'):self.publish()
        corridor={'format':'picross-raster-parameters-v1',
            'constraints':{k:{'kind':'exact','target':v,'minimum':None,'maximum':None} for k,v in [('width',3),('height',3),('foreground_colors',1)]},
            'imports':[{'width':3,'height':3,'mode':'mono','foreground_colors':1,'method':'area','fit':'exact','actual_crop':[0,0,3,3]}],
            'derivation':{'cell_edits':False,'empty_edge_crop':[],'protected_features':[]}}
        self.job['parameters']={'approved':[corridor],'proposed':[corridor]};decide(self.job,'motif');self.publish()
        # v2 (#1054): the minimum binds the import; a trimmed 3 × 3 end raster stays inside.
        v2={'format':'picross-raster-parameters-v2',
            'constraints':{'width':{'kind':'approximate','target':6,'minimum':5,'maximum':8},
                           'height':{'kind':'open','target':None,'minimum':5,'maximum':None},
                           'foreground_colors':{'kind':'exact','target':1,'minimum':None,'maximum':None}},
            'mode':'mono','methods':['area'],'source_crop':None,
            'derivation':{'cell_edits':False,'protected_features':[]}}
        self.job['parameters']={'approved':[v2],'proposed':[v2]};decide(self.job,'motif');self.publish()
        facts=current.Checked(self.job,lambda n,limit:io.read(self.root,n,limit),technical=False)
        self.assertEqual(facts.rasters['raster-a']['mode'],'mono')
        for axis,constraint in (('width',{'kind':'exact','target':4,'minimum':None,'maximum':None}),
                                ('height',{'kind':'approximate','target':2,'minimum':1,'maximum':2})):
            with self.subTest(axis=axis):
                bad={**v2,'constraints':{**v2['constraints'],axis:constraint}}
                self.job['parameters']={'approved':[bad],'proposed':[bad]};decide(self.job,'motif')
                with self.assertRaisesRegex(InvalidInput,'complete approved parameter option'):self.publish()

    def test_raster_parameters_v2_contract(self):
        from tools.puzzle_production import raster_parameters as rp
        exact=lambda n:{'kind':'exact','target':n,'minimum':None,'maximum':None}
        v2={'format':rp.FORMAT_V2,'constraints':{'width':{'kind':'approximate','target':20,'minimum':18,'maximum':22},
            'height':exact(15),'foreground_colors':exact(1)},'mode':'mono','methods':['area','contour'],
            'source_crop':[0,0,40,30],'derivation':{'cell_edits':True,'protected_features':['Henkel']}}
        self.assertEqual(rp.validate(v2),v2)
        self.assertEqual(rp.trim_axes(v2),['width'])
        self.assertEqual(rp.permissions(v2)['empty_edge_crop'],['left','right'])
        self.assertEqual(rp.corridor_mode(v2),'mono')
        self.assertTrue(rp.accepts_final(v2,'width',12))
        self.assertFalse(rp.accepts_final(v2,'width',23))
        self.assertFalse(rp.accepts_final(v2,'height',14))
        rp.result(v2,{'width':12,'height':15,'mode':'mono'},[[1]*12]*15,empty=0)
        design={'width':18,'height':15,'mode':'mono','palette':[{'id':'ink','rgb':'#000000'}],'trim':['width']}
        self.assertTrue(rp.covers_import(v2,design,'contour'))
        for change in ({'width':17},{'height':14},{'mode':'color'},{'trim':[]},{'trim':['width','height']}):
            with self.subTest(change=change):self.assertFalse(rp.covers_import(v2,{**design,**change},'area'))
        for invalid in ({'mode':'color'},{'methods':[]},{'methods':['area','area']},{'methods':['edge']},
                        {'source_crop':[5,0,5,9]},{'derivation':{'cell_edits':True,'protected_features':[],'empty_edge_crop':[]}},
                        {'imports':[]}):
            with self.subTest(invalid=invalid),self.assertRaises(InvalidInput):rp.validate({**v2,**invalid})

    def test_image_helper_v2_corridor_crops_to_content_and_trims(self):
        from io import BytesIO
        from PIL import Image
        from tools.puzzle_production import current_tools, images
        pixels=Image.new('RGBA',(20,10),(0,0,0,0))
        for y in range(2,8):
            for x in range(6,14):pixels.putpixel((x,y),(41,62,61,255))
        source=self.work/'motif.png';stream=BytesIO();pixels.save(stream,format='PNG');source.write_bytes(stream.getvalue())
        design=json.loads((Path(__file__).parent/'fixtures/image-design.json').read_bytes())
        design.update(variants=design['variants'][:1],fit='contain',crop=[0,0,20,10])
        design_path=self.work/'design.json';design_path.write_bytes(current.encoded(design))
        corridor={'format':'picross-raster-parameters-v2',
                  'constraints':{'width':{'kind':'exact','target':4,'minimum':None,'maximum':None},
                                 'height':{'kind':'approximate','target':4,'minimum':4,'maximum':5},
                                 'foreground_colors':{'kind':'exact','target':1,'minimum':None,'maximum':None}},
                  'mode':'mono','methods':['area'],'source_crop':None,
                  'derivation':{'cell_edits':False,'protected_features':[]}}
        normal,_,_=images.normalize_bytes(source.read_bytes(),max_bytes=images.MAX_BYTES,max_axis=images.MAX_AXIS,max_pixels=images.MAX_PIXELS)
        self.assertEqual(images.content_box(normal,'#ffffff',128),[6,2,14,8])
        self.assertEqual(images.content_box(normal,'#ffffff',128,[8,0,20,10]),[8,2,14,8])
        out=self.work/'auto';result=current_tools.image(source,design_path,out,puzzle_id='pz-current',name='Synthetic',corridor=corridor)
        self.assertEqual((result['crop'],result['trim']),([6,2,14,8],['height']))
        definition=json.loads((out/design['variants'][0]['id']/'definition.json').read_bytes())
        # 8 × 6 content in a 4 × 4 contain box gives 4 × 3 cells; the empty bottom row is trimmed below the minimum.
        self.assertEqual((definition['width'],definition['height']),(4,3))
        self.assertTrue(all(all(row) for row in definition['solution']))
        self.assertTrue(result['candidates'][0]['certified'])
        with self.assertRaisesRegex(InvalidInput,'outside the v2 corridor'):
            current_tools.image(source,design_path,self.work/'wide',puzzle_id='pz-current',name='Synthetic',
                                corridor={**corridor,'mode':'color','constraints':{**corridor['constraints'],
                                          'foreground_colors':{'kind':'approximate','target':2,'minimum':None,'maximum':None}}})
        # Remote step 3 uses the same coverage rule; v1 keeps its exact import entry.
        approved=[corridor]
        self.assertEqual(current_tools.covered_design(normal,images.validate_design(design),approved)['crop'],[6,2,14,8])
        v1={'format':'picross-raster-parameters-v1','constraints':corridor['constraints'],
            'imports':[{'width':4,'height':4,'mode':'mono','foreground_colors':1,'method':'area','fit':'contain','actual_crop':[0,0,20,10]}],
            'derivation':{'cell_edits':False,'empty_edge_crop':[],'protected_features':[]}}
        self.assertEqual(current_tools.covered_design(normal,images.validate_design(design),[v1])['crop'],[0,0,20,10])
        with self.assertRaisesRegex(InvalidInput,'outside the approved motif parameters'):
            current_tools.covered_design(normal,images.validate_design({**design,'width':3}),[v1])
        with self.assertRaisesRegex(InvalidInput,'requires a v2 corridor'):
            current_tools.covered_design(normal,images.validate_design({**design,'trim':['height']}),[v1])

    def matrix_job(self, color=False, *, edits=True, crop=False, flow=False):
        from PIL import Image
        from tools.puzzle_production import raster_inputs as inputs
        image = Image.new('RGBA', (80, 80), (30, 30, 30, 255))
        image.putpixel((0, 0), (0, 0, 0, 0))
        image.save(self.input/'reveal.png')
        self.job = current.upgrade(self.job)
        if flow:  # PW-RASTER-B: only a new record carries the activation marker.
            self.job['raster_flow'] = inputs.FLOW
            self.job['budgets']['limits'] = dict(inputs.LIMITS)
        self.job.update(assets=[self.asset('end', 'reveal'), self.asset('template', 'motif')], state='reveal_review')
        self.publish()
        palette = [{'id': 'ink', 'rgb': '#101010'}]
        if color:
            palette.append({'id': 'red', 'rgb': '#ff0000'})
        constraints = {k: dict(kind='exact', target=n, minimum=None, maximum=None)
                       for k, n in [('width', 3), ('height', 3), ('foreground_colors', len(palette))]}
        if crop:
            constraints['width'] = dict(kind='approximate', target=3, minimum=2, maximum=3)
        corridor = dict(format=current.raster_parameters.FORMAT_V2, constraints=constraints,
                        mode='color' if color else 'mono', methods=['area'], source_crop=None,
                        derivation=dict(cell_edits=edits, protected_features=['tip']))
        self.job.update(state='raster_review', parameters=dict(proposed=[corridor], approved=[corridor]))
        self.job['selected'].update(reveal='end', motif='template')
        decide(self.job, 'reveal')
        decide(self.job, 'motif')
        self.publish()
        self.assertNotIn('origin', self.job)
        with self.assertRaises(ValueError):
            inputs.design_context(dict(self.job, test_only=False, **({'raster_flow': 'other'} if flow else {})), 0, palette)
        missing = deepcopy(self.job)
        missing['assets'][0]['rights'] = None
        with self.assertRaises(ValueError):
            inputs.design_context(missing, 0, palette)
        ctx = inputs.design_context(self.job, 0, palette)
        checked = current.Checked(self.job, lambda n, limit: io.read(self.root, n, limit))
        draft = dict(id='one', reveal=ctx['reveal'], context=ctx['context'], palette=palette,
                     cells=[[0, 1, 0], [1, len(palette), 1], [1, 1, 1]],
                     protected=[dict(feature='tip', x=1, y=0, value=1)])
        return checked, palette, draft

    def add_matrix(self, result):
        self.assertNotIn('error', result)
        refs = {k: self.file(result['id'] + '/' + k + ('.png' if k == 'preview' else '.json'), raw)
                for k, raw in result['files'].items()}
        self.job['rasters'].append(dict(id=result['id'], label=result['id'], origin=result['origin'],
                                        review={}, exceptions=[], **refs))

    def offer_build(self, request=None):
        result = current.build(request or self.request(), self.sources, self.root, synthetic=True)
        self.job = json.loads((self.root/current.path('pz-current')).read_bytes())
        self.saved_digest = result['record_sha256']
        self.assertEqual(self.saved_digest, io.checksum(current.encoded(self.job)))
        return result['offer']

    def offer_job(self, *, limit=7, qm=False):
        from PIL import Image
        from tools.puzzle_production import raster_offers as offers, raster_inputs as inputs
        image = Image.new('RGBA', (80, 80), 'black')
        image.putpixel((0, 0), (0, 0, 0, 0))
        image.save(self.input/'reveal.png')
        self.job = current.upgrade(self.job)
        self.job.update(raster_flow=current.OFFER_FLOW, state='reveal_review', test_only=True,
                        assets=[self.asset('end', 'reveal')],
                        offer=dict(commission=None, context_revision=1, selection_revision=1,
                                   pair=[None, None], shortlist=[], decision=None))
        self.job['budgets']['limits']['raster_candidates'] = limit
        self.assertFalse(self.offer_build()['ready'])
        job = self.job
        job['selected']['reveal'] = 'end'
        job['offer'].update(commission=dict(step=2, fixed={'mode': 'mono'}, revision=1,
                                            open=['width', 'height', 'foreground_colors', 'methods', 'source_crop',
                                                  'cell_edits', 'protected_features']),
                            context_revision=2, selection_revision=2, pair=['A', 'B'])
        constraints = {k: dict(kind='exact', target=n, minimum=None, maximum=None)
                       for k, n in [('width', 3), ('height', 3), ('foreground_colors', 1)]}
        job['parameters']['approved'] = [dict(format=current.raster_parameters.FORMAT_V2, constraints=constraints,
                                             mode='mono', methods=['area'], source_crop=None,
                                             derivation=dict(cell_edits=True, protected_features=['tip']))]
        decide(job, 'reveal')
        for key, color in zip('AB', ['white', 'green']):
            Image.new('RGB', (80, 80), color).save(self.input/'motif.png')
            asset = self.asset(key, 'motif', 'motif.png')
            job['assets'].append(asset)
            if qm and key == 'A':
                self.accept(self.finding(key, 'detail', 'Q-M01', 'secondary-detail'))
            asset['template'] = dict(revision=1, binding=offers.template_binding(job, asset, 1))
        for i, key in enumerate(['d1', 'd2', 'a1', 'b1', 'b2', 'a2']):
            if key == 'a2':
                # Build a real retained correction before fresh screening and listing.
                from uuid import uuid4
                from tools import production_offer as step
                self.offer_build()
                raw = current.encoded(self.job)

                def run(**data):
                    order = dict(request_id=str(uuid4()), puzzle_id=job['puzzle_id'], test_only=True,
                                 raster_flow=current.OFFER_FLOW, input=data, source=dict(main_commit=job['source_commit'],
                                 record_sha256=io.checksum(raw), published_sha256=None))
                    return step.local(order, raw, self.root, synthetic=True)

                matrix = json.loads(self.payload['a1-definition.json'])['solution']
                report = run(fixed=fixed_plan(run(status={}), 'a1', key, matrix, [(2, 0), (0, 2)],
                                              point=(1, 0), feature='tip'))
                self.assertTrue(report['fixed'].get('certified'), report['fixed'])
                self.job = job = json.loads((self.root/current.path(job['puzzle_id'])).read_bytes())
                row = job['rasters'][-1]
                row['screening_revision'] = 1
                row['screening'] = dict(format=inputs.SCREENING, outcome='Geeignet', actor='Synthetic AI',
                                        timestamp_utc='2026-12-25T10:00:00Z', binding=inputs.screening_binding(job, row))
                job['offer']['shortlist'].append(key)
                job['offer']['selection_revision'] += 1
                break
            matrix = [[1]*3 for _ in range(3)]
            if i == 0:
                matrix = [[0, 1, 0]] * 3
            else:
                x, y = [(0, 0), (2, 0), (0, 1), (2, 1), (0, 2)][i-1]
                matrix[y][x] = 0
            row = self.diagnostic_raster(key, matrix, i + 1)
            row['review'] = {}
            definition = json.loads(self.payload[key+'-definition.json'])
            palette = inputs.flow_palette(definition)
            if i == 0:
                row['exceptions'] = [dict(criterion='frame', candidate_id=key, revision=1,
                                          definition_sha256=row['definition']['sha256'], actor='Synthetic owner',
                                          timestamp_utc='2026-12-25T10:00:00Z', statement='Allow side margins',
                                          evidence=self.file('frame.txt', b'Allow margins for d1 revision 1'))]
            if key.startswith('d'):
                row['origin'] = offers.origin(job, row, 'direct', palette, [dict(feature='tip', x=1, y=0, value=1)])
            else:
                parent = current.findings.subjects(job)[key[0].upper()]
                row['origin'] = offers.origin(job, row, 'sweep', palette, [],
                                               (parent['id'], parent['template']['binding']))
            row['screening_revision'] = 1
            row['screening'] = dict(format=inputs.SCREENING, outcome='Geeignet', actor='Synthetic AI',
                                    timestamp_utc='2026-12-25T10:00:00Z', binding=inputs.screening_binding(job, row))
            job['rasters'].append(row)
            job['offer']['shortlist'].append(key)
            job['budgets']['used']['raster_candidates'] += 1
        return self.offer_build()

    def offer_read(self, job, *, remote=False, corrupt=False):
        from tools.puzzle_production import raster_offers as offers, work_assets
        record = deepcopy(job)
        files = {r['file']: io.read(self.root, r['file'], r['bytes']) for r in current.references(job)}
        if corrupt:
            files[job['rasters'][0]['proof']['file']] = b'wrong'
        assets, data = [], {}
        if remote:
            record.update(format=current.findings.PUBLISHED, work_release=dict(id=42, anchor=self.base))
            for i, ref in enumerate(current.references(record), 1):
                ref['asset'] = dict(job='pz-current', repository=work_assets.REPOSITORY, release_id=42, asset_id=i)
                name = 'original-' + ref['sha256']
                assets.append(dict(id=i, name=name, size=ref['bytes'], state='uploaded'))
                data[name] = files[ref['file']]
                data[str(i)] = files[ref['file']]

        def get(path, limit, *, binary=False):
            if binary:
                return data[path.split('/')[-1]]
            return current.encoded(dict(id=42, tag_name='work-prod-pz-current', prerelease=True,
                                        draft=False, assets=assets))

        raw = current.encoded(record)
        with patch.object(work_assets, 'get', get):
            result = offers.reopen(raw, io.checksum(current.encoded(job)), lambda n, limit: files[n],
                                   published_sha256=io.checksum(raw) if remote else None)
        if remote:
            from tools.work_publish import local_record
            request = dict(self.request(), expected=self.saved_digest, record=local_record(record))
            self.assertEqual(result, self.offer_build(request))
        return result

    def test_offer_record_authorized_continuation(self):
        from tools.puzzle_production import raster_inputs as inputs, raster_offers as offers
        self.offer_job(limit=20)
        job = self.job
        job['offer']['shortlist'].remove('b2')
        # Retain earlier attempts with distinct IDs and paths, outside the shortlist.
        base = job['rasters'][1]
        for i in range(14):
            key = 'draft' + str(i)
            row = dict(id=key, label=key, proof=None, difficulty=None, review={}, exceptions=[], screening_revision=0)
            for field in ('definition', 'preview'):
                name = base[field]['file'].split('/data/')[1]
                row[field] = self.file(key + '/' + name, self.payload[name])
            row['origin'] = offers.origin(job, row, 'direct', base['origin']['palette'], base['origin']['protected'])
            job['rasters'].append(row)
        retained = {r['id'] for r in job['rasters']}
        self.assertEqual(len(retained), 20)
        job['budgets']['used']['raster_candidates'] = 20
        job['offer']['selection_revision'] += 1
        exhausted = self.offer_build()
        self.assertEqual(exhausted['remaining'], 0)
        self.assertIsNotNone(exhausted['subset_binding'])
        self.job['budgets']['limits']['raster_candidates'] = 21
        self.job['offer']['selection_revision'] += 1
        with self.assertRaisesRegex(ValueError, 'Budget increase'):
            self.offer_build()
        decide(self.job, 'budget')
        continued = self.offer_build()
        self.assertEqual(continued['remaining'], 1)
        self.assertFalse(continued['ready'] or continued['subset_binding'])

        row = self.diagnostic_raster('b3', [[1, 1, 1], [1, 1, 1], [1, 1, 0]], 21)
        template = current.findings.subjects(self.job)['B']
        row['origin'] = offers.origin(self.job, row, 'sweep', base['origin']['palette'], [],
                                      ('B', template['template']['binding']))
        row['screening_revision'] = 1
        row['screening'] = dict(format=inputs.SCREENING, outcome='Geeignet', actor='Synthetic AI',
                                timestamp_utc='2026-12-26T10:00:00Z', binding=inputs.screening_binding(self.job, row))
        self.job['rasters'].append(row)
        self.job['offer']['shortlist'].append('b3')
        self.job['offer']['selection_revision'] += 1
        self.job['budgets']['used']['raster_candidates'] = 21
        result = self.offer_build()
        self.assertTrue(result['ready'] and result['complete'], result)
        self.assertEqual((result['remaining'], result['eligible']['b3']), (0, 'B'))
        for remote in (False, True):
            self.assertEqual(self.offer_read(self.job, remote=remote), result)
            self.assertEqual({r['id'] for r in self.job['rasters']}, retained | {'b3'})

    def test_offer_record_template_finding_revision(self):
        from tools.puzzle_production import raster_offers as offers
        self.offer_job(qm=True)
        self.job['offer']['shortlist'].remove('a1')  # A is represented through its correction only.
        self.job['offer']['selection_revision'] += 1
        self.job['budgets']['used']['raster_candidates'] = 7
        subset = self.offer_build()
        consent = dict(self.job['decisions'][0], scope='accept-subset', binding=subset['subset_binding'],
                       statement='Accept these five including the correction')
        self.job['offer']['decision'] = consent
        self.assertTrue(self.offer_build()['subset_accepted'])
        changed = deepcopy(self.job)
        changed['findings'][0]['description'] = 'Different detail with the same summary'
        self.accept(changed['findings'][0])
        with self.assertRaisesRegex(ValueError, 'Expected revision'):
            self.offer_build(dict(self.request(), record=changed))
        for revision, action in [(2, 'revoke'), (3, 'accept')]:
            finding = self.job['findings'][0]
            self.accept(finding, action=action)
            finding['decision']['timestamp_utc'] = f'2026-11-22T1{revision}:00:00Z'
            asset = current.findings.subjects(self.job)['A']
            stamp = asset['template']
            self.assertNotEqual(stamp['binding'], offers.template_binding(self.job, asset, revision - 1))
            with self.assertRaisesRegex(ValueError, 'Expected revision'):
                self.offer_build()
            stamp.update(revision=revision, binding=offers.template_binding(self.job, asset, revision))
            with self.assertRaisesRegex(ValueError, 'Expected selection_revision'):
                self.offer_build()
            self.job['offer']['selection_revision'] += 1
            result = self.offer_build()
            self.assertFalse(result['ready'] or result['subset_accepted'] or result['subset_binding'])
            self.assertEqual(result['eligible'], dict(d1='direct', d2='direct', b1='B', b2='B'))
            self.assertEqual(set(result['rejected']), {'a1', 'a2'})
            self.assertEqual('A' in result['template_errors'], action == 'revoke')
            self.assertEqual(self.job['offer']['decision'], consent)
            for remote in (False, True):
                self.assertEqual(self.offer_read(self.job, remote=remote), result)

    def test_frame_exception_and_choice(self):
        from tools import production_remote_view, production_offer
        from uuid import uuid4
        fixture = OfferIntakeTests()
        self.enterContext(patch.object(production_remote_view, 'render', fixture.panels))
        self.offer_job()
        self.job['rasters'][0]['exceptions'] = []
        self.job['offer']['selection_revision'] += 1
        self.offer_build()

        def run(**data):
            raw = (self.root/current.path('pz-current')).read_bytes()
            order = dict(request_id=str(uuid4()), puzzle_id='pz-current', test_only=True, input=data,
                         raster_flow=current.OFFER_FLOW, source=dict(main_commit=self.job['source_commit'],
                         record_sha256=io.checksum(raw), published_sha256=None))
            return production_offer.local(order, raw, self.root, synthetic=True)

        report = run(status={})
        target = dict(candidate='d1', revision=1)
        exception = dict(**target, definition_sha256=report['candidates']['d1']['definition_sha256'],
                         criterion='frame', evidence='Empty columns on both sides of the wing',
                         declaration=fixture.owner('Retain the left margin on d1'))
        for invalid in [dict(exception, revision=2), dict(exception, criterion='palette:1:2'),
                        dict(exception, definition_sha256='0'*64)]:
            with self.assertRaises(ValueError):
                run(exception=invalid)
        run(exception=exception)
        info = run(detail=target)
        self.assertEqual(info['diagnostics']['frame']['result'], 'nicht erfüllt')
        selected = run(decide=fixture.detail_choice(info))
        self.assertEqual(selected['chain'][1]['exceptions'][0]['criterion'], 'frame')

    def test_offer_record_frame_and_transport(self):
        full = self.offer_job()
        self.assertTrue(full['complete'] and full['ready'], full)
        self.assertEqual(full['eligible'], dict(d1='direct', d2='direct', a1='A', a2='A', b1='B', b2='B'))
        for partial in (False, True):
            if partial:
                self.job['offer']['shortlist'].pop()
                self.job['offer']['selection_revision'] += 1
                self.job['budgets']['used']['raster_candidates'] = 7
                result = self.offer_build()
                self.job['offer']['decision'] = dict(self.job['decisions'][0], scope='accept-subset',
                                                     binding=result['subset_binding'], statement='Accept these five')
                result = self.offer_build()
                self.assertTrue(result['subset_accepted'] and result['ready'], result)
            else:
                result = full
            for remote in (False, True):
                self.assertEqual(self.offer_read(self.job, remote=remote), result)
                with self.assertRaises(ValueError):
                    self.offer_read(self.job, remote=remote, corrupt=True)
            for field, value in [('legacy', None), ('candidate_id', 'b1'), ('revision', 2), ('definition_sha256', '0'*64)]:
                bad = deepcopy(self.job)
                exc = bad['rasters'][0]['exceptions'][0]
                if field == 'legacy':
                    del exc['candidate_id'], exc['revision']
                else:
                    exc[field] = value
                with self.subTest(field=field, partial=partial):
                    with self.assertRaisesRegex(ValueError, 'frame exception'):
                        self.offer_build(dict(self.request(), record=bad))
                    for remote in (False, True):
                        with self.assertRaisesRegex(ValueError, 'frame exception'):
                            self.offer_read(bad, remote=remote)

        # Replacing and then restoring the same shortlist cannot revive the decision.
        key = self.job['offer']['shortlist'].pop()
        self.job['offer']['selection_revision'] += 1
        self.assertFalse(self.offer_build()['ready'])
        self.job['offer']['shortlist'].append(key)
        self.job['offer']['selection_revision'] += 1
        stale = self.offer_build()
        self.assertFalse(stale['subset_accepted'])
        self.assertNotEqual(stale['subset_binding'], self.job['offer']['decision']['binding'])

    def test_offer_record_state_budget_and_retry(self):
        from tools.puzzle_production import raster_offers as offers
        full = self.offer_job()
        job = self.job
        with self.assertRaises(ValueError):
            current.validate(job)
        wrong = deepcopy(job)
        wrong['offer']['commission']['fixed']['mode'] = 'color'
        decide(wrong, 'reveal')
        for bad in [wrong, dict(job, test_only=False), dict(job, state='raster_ready'),
                    dict(job, raster_flow=current.raster_inputs.FLOW)]:
            with self.assertRaises(ValueError):
                self.offer_build(dict(self.request(), record=bad))
        with self.assertRaises(ValueError):
            offers.reopen(current.encoded(job), '0'*64, None)
        for marker in (None, current.raster_inputs.FLOW):
            old = dict(job)
            if marker is None:
                del old['raster_flow']
            else:
                old['raster_flow'] = marker
            for before, after in [(old, job), (job, old)]:
                with self.assertRaisesRegex(ValueError, 'raster flow'):
                    current.check_transition(before, after)
        job['rasters'].reverse()
        job['assets'].reverse()
        job['offer']['shortlist'].reverse()
        self.assertEqual(full, self.offer_build())
        job = self.job
        job['offer']['shortlist'].pop()
        job['offer']['selection_revision'] += 1
        request = self.request()
        with self.assertRaises(ValueError):
            self.offer_build(dict(request, expected='0'*64))

        def interrupt(name):
            if name == 'record':
                raise RuntimeError()

        with patch.object(current, 'checkpoint', interrupt), self.assertRaises(RuntimeError):
            self.offer_build(request)
        with self.assertRaises(ValueError):
            offers.reopen((self.root/current.path('pz-current')).read_bytes(), self.saved_digest, None)
        early = self.offer_build(request)
        self.assertIsNone(early['subset_binding'])
        self.assertFalse(early['ready'])
        self.assertEqual(early, self.offer_build(request))
        self.job['offer']['decision'] = dict(self.job['decisions'][0], scope='accept-subset')
        with self.assertRaises(ValueError):
            self.offer_build()
        self.job['offer'].update(shortlist=[], decision=None, selection_revision=self.job['offer']['selection_revision']+1)
        self.job['budgets']['used']['raster_candidates'] = 7
        self.assertIsNone(self.offer_build()['subset_binding'])
        self.job['budgets']['limits']['raster_candidates'] += 1
        self.job['offer']['selection_revision'] += 1
        with self.assertRaises(ValueError):
            self.offer_build()
        decide(self.job, 'budget')
        self.assertEqual(self.offer_build()['remaining'], 1)
        self.job['budgets']['used']['raster_candidates'] -= 1
        with self.assertRaises(ValueError):
            self.offer_build()

    def test_offer_record_dependencies(self):
        self.offer_job()
        self.job['blockers'] = [dict(scope='job', message='Resolve the brief')]
        self.assertFalse(self.offer_build()['ready'])
        self.job['blockers'] = []
        screening = self.job['rasters'][0].pop('screening')
        self.job['rasters'][0]['screening_revision'] += 1
        self.job['offer']['selection_revision'] += 1
        self.assertIn('fehlt', self.offer_build()['rejected']['d1'])
        self.job['rasters'][0]['screening'] = screening
        self.job['rasters'][0]['screening_revision'] += 1
        self.job['offer']['selection_revision'] += 1
        self.assertIn('veraltet', self.offer_build()['rejected']['d1'])
        row = self.job['rasters'][0]
        row['screening_revision'] += 1
        row['screening']['binding'] = current.raster_inputs.screening_binding(self.job, row)
        self.job['offer']['selection_revision'] += 1
        self.assertTrue(self.offer_build()['ready'])
        template = self.job['assets'][1]
        old = deepcopy(template)
        template['file'] = self.job['assets'][2]['file']
        with self.assertRaises(ValueError):
            self.offer_build()
        template['template']['revision'] += 1
        self.job['offer']['selection_revision'] += 1
        result = self.offer_build()
        self.assertFalse(result['ready'])
        self.assertEqual(set(result['rejected']), {'a1', 'a2'})
        self.assertTrue((self.root/old['file']['file']).is_file())
        self.job['assets'][1].update(old, template=dict(old['template'], revision=3))
        self.job['offer']['selection_revision'] += 1
        self.assertEqual(set(self.offer_build()['rejected']), {'a1', 'a2'})
        # A free builder edit can no longer replace the commissioned corridor.
        self.job['parameters']['approved'][0]['derivation']['cell_edits'] = False
        self.job['offer']['context_revision'] += 1
        self.job['offer']['selection_revision'] += 1
        with self.assertRaisesRegex(ValueError, 'owner order'):
            self.offer_build()

    def test_initial_raster_offers(self):
        from PIL import Image
        from tools.puzzle_production import raster_inputs, raster_offers as offers
        _, palette, draft = self.matrix_job(color=True)
        job = self.job
        job['selected']['motif'] = None
        job.update(state='reveal_review', decisions=[d for d in job['decisions'] if d['scope'] == 'reveal'])
        job['budgets']['limits']['raster_candidates'] = 10
        job['budgets']['used']['raster_candidates'] = 10
        Image.new('RGB', (80, 80), 'white').save(self.input/'other.png')
        job['assets'].append(self.asset('other', 'motif', 'other.png'))
        pair = ('template', 'other')
        templates = {a['id']: dict(revision=1, binding=offers.template_binding(job, a, 1))
                     for a in job['assets'][1:]}
        origins, screenings = {}, {}
        ids = ['d1', 'd2', 'a1', 'a2', 'b1', 'b2']

        def bind(row, kind, source=None, roles=palette):
            key = row['id']
            data = offers.origin(job, row, kind, roles, draft['protected'] if kind == 'direct' else [], source)
            origins[key] = data
            screenings[key] = dict(format=raster_inputs.SCREENING, outcome='Geeignet', actor='Synthetic AI',
                                   timestamp_utc='2026-12-25T10:00:00Z',
                                   binding=raster_inputs.screening_binding(job, dict(row, origin=data)))

        def check(selection=ids, decision=None):
            return offers.evaluate(job, lambda name, limit: self.payload[name.split('/data/')[1]],
                                   templates=templates, origins=origins, screenings=screenings,
                                   pair=pair, shortlist=selection, decision=decision)

        # Real proof, rating and preview for each small synthetic definition.
        from tools.puzzle_production import current_tools, raster_sweep
        design = dict(width=3, height=3, mode='color', palette=palette)
        for i, key in enumerate(ids + ['extra', 'clone']):
            cells = [[1, 1, 1], [1, 2, 1], [1, 1, 1]]
            if i < 7:
                x, y = [(0, 0), (2, 0), (0, 1), (2, 1), (0, 2), (1, 2), (2, 2)][i]
                cells[y][x] = 0
            else:
                cells[0][0] = 0
            matrix = [[['empty', 'ink', 'red'][v] for v in line] for line in cells]
            definition = raster_sweep.definition_from_cells(job['puzzle_id'], job['title'], design, matrix)
            roles = palette
            if key == 'clone':
                roles = [dict(p, rgb=q['rgb']) for p, q in zip(palette, reversed(palette))]
                matrix = [[{'ink': 'red', 'red': 'ink'}.get(v, v) for v in line] for line in matrix]
                definition = raster_sweep.definition_from_cells(job['puzzle_id'], job['title'],
                                                              dict(design, palette=roles), matrix)
            out = self.work/key
            result = current_tools.raster(definition, out, mode='color')
            refs = {k: self.file(key + '/' + v['file'], (out/v['file']).read_bytes())
                    for k, v in result['files'].items()}
            row = dict(id=key, label=key, review={}, exceptions=[], **refs)
            job['rasters'].append(row)
            if key.startswith('d'):
                bind(row, 'direct')
            elif key == 'a2':
                bind(row, 'correction', ('a1', origins['a1']['binding']))
            else:
                parent = pair[int(key.startswith('b') or key == 'clone')]
                bind(row, 'sweep', (parent, templates[parent]['binding']), roles)

        full = check()
        self.assertTrue(full['complete'], full)
        self.assertEqual(len(full['eligible']), 8, full)
        for selection in ([], ids[:-1] + ['extra'], ids[:-1] + ['clone'], ids[:-1] + ['b1'], ids + ['extra']):
            with self.subTest(selection=selection):
                result = check(selection)
                self.assertFalse(result['complete'] or result['subset_binding'], result)
        self.assertIn('clone', check(ids[:-1] + ['clone'])['conflicts'])
        self.assertEqual(check(ids[:-1] + ['extra'])['missing']['B'], 1)
        partial = ids[:-1]
        offer = check(partial)
        self.assertEqual(offer['missing'], dict(direct=0, A=0, B=1))
        consent = dict(scope='accept-subset', actor='Synthetic owner', timestamp_utc='2026-12-25T11:00:00Z',
                       statement='Use this subset', binding=offer['subset_binding'])
        accepted = check(partial, consent)
        self.assertTrue(accepted['subset_accepted'])
        self.assertFalse(accepted['complete'] or check(ids[1:], consent)['subset_accepted'])
        for target, field, value, rejected in [
                (templates['template'], 'revision', 2, {'a1', 'a2', 'extra'}),
                (origins['a1'], 'source', 'other', {'a1', 'a2'}),
                (origins['a2'], 'source', 'a2', {'a2'}),
                (origins['a2'], 'source', 'absent', {'a2'}),
                (screenings['d2'], 'binding', '0'*64, {'d2'}),
                (screenings['a1'], 'outcome', 'Korrekturbedarf', {'a1'}),
                (job['rasters'][0], 'proof', None, {'d1'}),
                (job['rasters'][0], 'difficulty', None, {'d1'}),
                (job['budgets']['used'], 'raster_candidates', 9, set())]:
            with self.subTest(field=field, value=value):
                original = target[field]
                target[field] = value
                result = check()
                self.assertEqual(set(full['eligible']) - set(result['eligible']), rejected, result)
                self.assertEqual(result['complete'], not rejected)
                self.assertFalse(check(partial, consent)['subset_accepted'])
                target[field] = original

        # Even with fresh origin and screening, a foreign proof cannot certify d1.
        direct = job['rasters'][0]
        proof = direct['proof']
        direct['proof'] = job['rasters'][1]['proof']
        bind(direct, 'direct')
        self.assertIn('d1', check()['rejected'])
        direct['proof'] = proof
        bind(direct, 'direct')

        # Reassess the template and all dependent offers. Old consent still expires.
        template = job['assets'][1]
        templates['template'] = dict(revision=2, binding=offers.template_binding(job, template, 2))
        bind(job['rasters'][2], 'sweep', ('template', templates['template']['binding']))
        bind(job['rasters'][3], 'correction', ('a1', origins['a1']['binding']))
        renewed = check(partial, consent)
        self.assertTrue(renewed['subset_binding'])
        self.assertFalse(renewed['subset_accepted'])
        template['review'].pop('Q-M02')
        templates['template']['binding'] = offers.template_binding(job, template, 2)
        self.assertIn('template', check()['template_errors'])
        template['review'] = judgment(current.CRITERIA['motif'])
        templates['template']['binding'] = offers.template_binding(job, template, 2)
        self.assertTrue(check()['complete'])

        # Same pixels under another ID cannot supply the second template slot.
        other = job['assets'][2]
        other['file'] = job['assets'][1]['file']
        templates['other']['binding'] = offers.template_binding(job, other, 1)
        for row in job['rasters'][4:6]:
            bind(row, 'sweep', ('other', templates['other']['binding']))
        self.assertFalse(check()['complete'])
        self.assertEqual(check()['missing']['B'], 2)

    def test_matrix_records(self):
        from tools.puzzle_production import raster_inputs as inputs
        checked, palette, draft = self.matrix_job()
        stalled = dict(draft, cells=[[0, 1, 0], [1, 0, 0], [0, 0, 1]])
        self.assertIn('Incomplete proof', inputs.direct(checked, 0, palette, [stalled])[0]['error'])
        second = dict(draft, id='two', cells=[[1, 1, 1], [0, 1, 0], [0, 1, 0]])
        for result in inputs.direct(checked, 0, palette, [draft, second]):
            self.add_matrix(result)
        self.publish()
        cards = self.read_diagnostics()
        self.assertFalse(current.projection(self.job, current.encoded(self.job))['offers'])
        for item in (draft, second):
            card = cards[item['id']]
            self.assertEqual(card['origin']['reveal'], draft['reveal'])
            self.assertEqual(card['origin']['kind'], 'direct')
            self.assertFalse(card['choosable'] or card['qualified'])
            path = self.sources/item['id']
            self.assertEqual(json.loads((path/'definition.json').read_bytes())['solution'], item['cells'])
            self.assertEqual(json.loads((path/'proof.json').read_bytes())['status'], 'solved')
            self.assertEqual(json.loads((path/'difficulty.json').read_bytes())['production_mode'], 'mono')
        for change in (dict(proof=None), dict(difficulty=None), dict(id='other')):
            bad = deepcopy(self.job)
            bad['rasters'][0].update(change)
            with self.assertRaises(ValueError):
                current.validate(bad)
        bad = deepcopy(self.job)
        del bad['rasters'][0]['origin']
        with self.assertRaises(ValueError):
            current.check_transition(self.job, bad)
        bad = deepcopy(self.job)
        bad['source_commit'] = '0'*40
        with self.assertRaises(ValueError):
            current.projection(bad, current.encoded(bad))

    def test_matrix_rejections_and_color(self):
        from tools.puzzle_production import raster_inputs as inputs
        checked, palette, draft = self.matrix_job(color=True)
        for changes in (dict(context='0'*64), dict(reveal={}), dict(id='../bad'), dict(palette=palette[:1]),
                        dict(cells=[]), dict(cells=[[1]*3]*2), dict(cells=[[1], [1]*3, [2]*3]),
                        dict(cells=[[0, 1, 0], [0, 2, 0], [0, 1, 0]]), dict(protected=[]),
                        dict(cells=[[1]*3]*3), dict(proof='foreign'),
                        *(dict(cells=[[0, v, 0], *draft['cells'][1:]]) for v in (False, 1.0, -1, 3, 0))):
            with self.subTest(changes=changes):
                self.assertIn('error', inputs.direct(checked, 0, palette, [dict(draft, **changes)])[0])
        result, duplicate = inputs.direct(checked, 0, palette, [draft, dict(draft, id='other')])
        self.assertIn('Duplicate', duplicate['error'])
        self.add_matrix(result)
        self.publish()
        self.assertEqual(self.read_diagnostics()['one']['origin']['palette'], palette)
        self.assertEqual(json.loads(result['files']['difficulty'])['production_mode'], 'color')

    def test_matrix_sweep_and_correction(self):
        from tools.puzzle_production import raster_inputs as inputs, current_tools
        checked, palette, draft = self.matrix_job()
        template = dict(source_id='template', origin='synthetic', rights='synthetic', briefing='test',
                        working_mode='faithful', background='#ffffff', alpha_below=128, palette=palette)
        output = self.work/'sweep'
        sweep = current_tools.sweep(self.sources/'template.png', self.job['parameters']['approved'][0],
                                    template, output, puzzle_id=self.job['puzzle_id'], name=self.job['title'], count=1)
        candidate = sweep['candidates'][0]
        self.assertTrue(candidate['certified'])
        files = {k: (output/candidate['id']/ref['file']).read_bytes() for k, ref in candidate['files'].items()}
        source = dict(id=candidate['id'], **candidate['files'])
        data = inputs.origin(self.job, source, 'sweep', 0, palette, draft['protected'])
        self.add_matrix(dict(id=candidate['id'], files=files, origin=data))
        self.publish()
        checked = current.Checked(self.job, lambda n, limit: io.read(self.root, n, limit))
        self.assertIn('error', inputs.direct(checked, 0, palette, [draft])[0])
        draft['context'] = inputs.design_context(self.job, 0, palette)['context']
        duplicate = dict(draft, id='same', cells=json.loads(files['definition'])['solution'])
        failure, result = inputs.direct(checked, 0, palette, [duplicate, draft])
        self.assertIn('Duplicate', failure['error'])
        self.assertNotIn('error', result)
        parent = dict(id=source['id'], definition_sha256=source['definition']['sha256'])
        self.add_matrix(result)
        row = self.job['rasters'][-1]
        row['origin'] = inputs.origin(self.job, row, 'correction', 0, palette, draft['protected'], parent=parent)
        self.publish()
        cards = self.read_diagnostics()
        self.assertEqual(cards['one']['origin']['parent'], parent)
        self.assertEqual(cards[parent['id']]['origin']['kind'], 'sweep')
        self.job['rasters'][1]['origin']['parent']['id'] = 'one'
        with self.assertRaises(ValueError):
            current.validate(self.job)

    def certify_matrix(self, key, definition, palette, protected, *, parent=None):
        from tools.puzzle_production import raster_inputs as inputs, current_tools
        output = self.work/key
        mode = self.job['parameters']['approved'][0]['mode']
        result = current_tools.raster(definition, output, mode=mode)
        self.assertTrue(result['certified'])
        files = {k: (output/ref['file']).read_bytes() for k, ref in result['files'].items()}
        data = inputs.origin(self.job, dict(id=key, **result['files']), 'correction' if parent else 'direct',
                             0, palette, protected, parent=parent)
        self.add_matrix(dict(id=key, files=files, origin=data))
        return self.job['rasters'][-1]

    def reject_matrix(self, message):
        def read(name, limit):
            return io.read(self.sources, name.split('/data/', 1)[1], limit)
        with self.assertRaisesRegex(ValueError, message):
            current.Checked(self.job, read)
        with self.assertRaisesRegex(ValueError, message):
            self.publish()

    def test_matrix_color_roles_by_id(self):
        from tools.puzzle_production import raster_inputs as inputs
        checked, palette, draft = self.matrix_job(color=True)
        result, = inputs.direct(checked, 0, palette, [draft])
        definition = json.loads(result['files']['definition'])
        first, second = definition['palette']
        first['id'], second['id'] = 2, 1
        self.certify_matrix('swapped', definition, palette, draft['protected'])
        self.reject_matrix('Raster differs from bound result')
        self.job['rasters'].clear()
        first['id'], second['id'] = 1, 2
        definition['palette'].reverse()
        self.certify_matrix('reordered', definition, palette, draft['protected'])
        self.publish()
        self.assertIn('reordered', self.read_diagnostics())

    def test_matrix_partial_abort(self):
        from tools.puzzle_production import raster_inputs as inputs, current_tools
        from tools.puzzle_production.contract import Aborted
        checked, palette, first = self.matrix_job()
        second = dict(first, id='two', cells=[[1, 1, 1], [0, 1, 0], [0, 1, 0]])
        certify = current_tools.raster
        for error in (subprocess.TimeoutExpired('verify', 1), Aborted('analysis')):
            for index in (0, 1):
                def limited(definition, *args, **kwargs):
                    if definition['solution'] == (first, second)[index]['cells']:
                        raise error
                    return certify(definition, *args, **kwargs)
                with self.subTest(error=type(error), index=index), patch.object(current_tools, 'raster', limited):
                    results = inputs.direct(checked, 0, palette, [first, second])
                    # B: an aborted certification is a started attempt and is charged once.
                    self.assertEqual(set(results[index]), {'error', 'started'})
                    self.assertIs(results[index]['started'], True)
                    sibling = results[1-index]
                    self.assertEqual(sibling['id'], (first, second)[1-index]['id'])
                    self.assertEqual(json.loads(sibling['files']['proof'])['status'], 'solved')
                    self.assertTrue(sibling['files']['difficulty'])
        with patch.object(checked, 'recheck', side_effect=Aborted('source')), self.assertRaises(Aborted):
            inputs.direct(checked, 0, palette, [first])

    def test_matrix_correction_requires_edits(self):
        from tools.puzzle_production import raster_inputs as inputs, raster_sweep
        checked, palette, draft = self.matrix_job(color=True, edits=False)
        self.add_matrix(inputs.direct(checked, 0, palette, [draft])[0])
        self.publish()
        prior = deepcopy(self.job['rasters'][0])
        parent = dict(id=prior['id'], definition_sha256=prior['definition']['sha256'])
        design = dict(width=3, height=3, mode='color', palette=palette)
        cells = [['ink']*3, ['ink', 'red', 'ink'], ['ink']*3]
        definition = raster_sweep.definition_from_cells(self.job['puzzle_id'], self.job['title'], design, cells)
        definition['revision'] = 2
        self.certify_matrix('corners', definition, palette, draft['protected'], parent=parent)
        self.reject_matrix('Cell edits not approved')
        saved = json.loads((self.root/current.path(self.job['puzzle_id'])).read_bytes())
        self.assertEqual(saved['rasters'], [prior])

    def test_matrix_empty_crop_without_edits(self):
        from tools.puzzle_production import raster_inputs as inputs, raster_sweep
        checked, palette, draft = self.matrix_job(edits=False, crop=True)
        draft.update(cells=[[0, 1, 1]]*3)
        # Bind the protection mask to the source before freezing its origin.
        design = dict(width=3, height=3, mode='mono', palette=palette)
        original = raster_sweep.definition_from_cells(self.job['puzzle_id'], self.job['title'], design,
                                                      [['empty', 'ink', 'ink']]*3)
        before = io.checksum(current.encoded(original))
        motif = current.findings.subjects(self.job)['template']
        mask = dict(before_sha256=before, motif_sha256=motif['file']['sha256'],
                    cells=[[False, True, False], [False]*3, [False]*3])
        protection = self.file('mask.json', current.encoded(mask))
        decision = next(d for d in self.job['decisions'] if d['scope'] == 'motif')
        decision['crop_protection'] = {before: protection['sha256']}
        decision['binding'] = current.binding(self.job, 'motif')
        self.publish()
        checked = current.Checked(self.job, lambda n, limit: io.read(self.root, n, limit))
        draft['context'] = inputs.design_context(self.job, 0, palette)['context']
        self.add_matrix(inputs.direct(checked, 0, palette, [draft])[0])
        self.publish()
        prior = deepcopy(self.job['rasters'][0])
        parent = dict(id=prior['id'], definition_sha256=prior['definition']['sha256'])
        design = dict(width=2, height=3, mode='mono', palette=palette)
        definition = raster_sweep.definition_from_cells(self.job['puzzle_id'], self.job['title'], design, [['ink']*2]*3)
        definition['revision'] = 2
        row = self.certify_matrix('trimmed', definition, palette, draft['protected'], parent=parent)
        self.reject_matrix('Correction resize requires verified crop')
        row['crop_diagnosis'] = dict(format=current.CROP_DIAGNOSIS, before=prior['definition'], preview=prior['preview'],
                                     protection=protection, rectangle=[1, 0, 3, 3],
                                     parameters_sha256=current.digest(self.job['parameters']['approved'][0]))
        self.reject_matrix('Changed correction protection')
        shifted = [dict(draft['protected'][0], x=0)]
        row['origin'] = inputs.origin(self.job, row, 'correction', 0, palette, shifted, parent=parent)
        self.publish()
        self.assertEqual(self.job['rasters'][0], prior)
        self.assertEqual(self.read_diagnostics()['trimmed']['width'], 2)

    def screened(self, outcomes):
        from tools.puzzle_production import raster_inputs as inputs
        verdicts = [dict(candidate=r['id'], definition_sha256=r['definition']['sha256'],
                         preview_sha256=r['preview']['sha256'], outcome=outcomes[r['id']])
                    for r in self.job['rasters'] if r['id'] in outcomes]
        return inputs.screen(self.job, verdicts, actor='Synthetic AI screening', timestamp_utc='2026-12-21T10:00:00Z')

    def published_cards(self):
        with qualification.operation():
            qualification._published(self.job)  # As the PW server reads a published record.
            return self.read_diagnostics()

    def test_flow_screening_gates_offers_and_choice(self):
        """PW-RASTER-B: two direct drafts; only a current Geeignet is offered and choosable."""
        from tools.puzzle_production import raster_inputs as inputs
        checked, palette, draft = self.matrix_job(flow=True)
        second = dict(draft, id='two', cells=[[1, 1, 1], [0, 1, 0], [0, 1, 0]])
        results = inputs.direct(checked, 0, palette, [draft, second])
        self.assertEqual([r['started'] for r in results], [True, True])
        for result in results:
            self.add_matrix(result)
        self.publish()
        offers = lambda: [o['id'] for o in current.projection(self.job, current.encoded(self.job))['offers']]
        cards = self.published_cards()
        self.assertEqual(offers(), [])
        for key in ('one', 'two'):
            self.assertEqual(cards[key]['screening'], 'fehlt')
            self.assertIn('KI-Sichtung fehlt', cards[key]['missing'])
            self.assertFalse(cards[key]['choosable'])
        self.screened({'one': 'Geeignet', 'two': 'Korrekturbedarf'})
        self.publish()
        cards = self.published_cards()
        self.assertEqual(offers(), ['one'])
        self.assertTrue(cards['one']['choosable'])
        self.assertEqual(cards['two']['screening'], 'Korrekturbedarf')
        self.assertIn('KI-Sichtung: Korrekturbedarf', cards['two']['missing'])
        self.assertFalse(cards['two']['choosable'])
        self.screened({'two': 'Verwerfen'})
        self.publish()
        self.assertIn('KI-Sichtung: Verwerfen', self.published_cards()['two']['missing'])
        # A stale binding blocks the offer, also after a later reload.
        self.job['rasters'][0]['screening']['binding'] = 'f' * 64
        self.publish()
        cards = self.published_cards()
        self.assertEqual((offers(), cards['one']['screening']), ([], 'veraltet'))
        self.assertFalse(cards['one']['choosable'])
        # A screened revision must be the published one.
        with self.assertRaisesRegex(ValueError, 'Screened raster changed'):
            inputs.screen(self.job, [dict(candidate='one', definition_sha256='0' * 64,
                                          preview_sha256=self.job['rasters'][0]['preview']['sha256'], outcome='Geeignet')],
                          actor='Synthetic AI screening', timestamp_utc='2026-12-21T10:00:00Z')
        self.screened({'one': 'Geeignet'})
        self.publish()
        self.assertEqual(offers(), ['one'])
        # The actual choice needs the current Geeignet: selecting the rejected sibling is blocked.
        choice = deepcopy(self.job)
        choice['rasters'][1]['review'] = judgment(current.CRITERIA['raster'])
        choice['selected']['raster'] = 'two'
        decide(choice, 'raster')
        choice['state'] = 'background_review'
        with self.assertRaisesRegex(ValueError, 'Selected candidate is blocked: two'):
            current.Checked(choice, lambda n, limit: io.read(self.root, n, limit))
        self.job['rasters'][0]['review'] = judgment(current.CRITERIA['raster'])
        self.job['state'] = 'raster_ready'
        self.publish()
        self.job['selected']['raster'] = 'one'
        decide(self.job, 'raster')
        self.job['state'] = 'background_review'
        self.publish()
        self.assertEqual(self.job['selected']['raster'], 'one')
        self.assertEqual(inputs.screening_state(self.job, self.job['rasters'][0]), 'Geeignet')

    def test_activated_palette_successors_and_new_corridor(self):
        """Actual local palette path, direct --> RGB --> colour --> mono, then renewed choice."""
        from tools import production_remote_raster as ops
        from tools.puzzle_production import raster_inputs as inputs
        checked, palette, draft = self.matrix_job(flow=True, edits=False)
        for result in inputs.direct(checked, 0, palette, [draft, dict(
                draft, id='sibling', cells=[[1, 1, 1], [0, 1, 0], [0, 1, 0]])]):
            self.add_matrix(result)
        self.job['budgets']['used']['raster_candidates'] = 2
        self.publish()
        git(self.root, 'update-ref', 'refs/remotes/origin/main', self.base)
        self.screened({'one': 'Geeignet', 'sibling': 'Geeignet'})
        self.publish()

        def apply(op, change):
            with tempfile.TemporaryDirectory(dir=self.work) as scratch:
                answer = ops.execute({op: change}, self.job, self.root, Path(scratch))
                self.job = json.loads((self.root / current.path(self.job['puzzle_id'])).read_bytes())
                return answer

        def row(key):
            return current.findings.subjects(self.job)[key]

        def definition(key):
            return json.loads(ops.bound_bytes(self.root, row(key)['definition']))

        def source(key):
            return ops.source_binding(self.job, row(key), definition(key))

        def change(key, output, colors, mapping, edits=()):
            ref = source(key)
            mask = [[False, True, False], [False]*3, [False]*3]
            checksum = io.checksum(current.encoded(dict(before_sha256=ref['definition_sha256'],
                                                        motif_sha256=ref['motif_sha256'], cells=mask)))
            return dict(source=ref, output=output, label=output, rationale='Synthetic palette correction',
                        profile='line', cells=mask, mask_sha256=checksum,
                        feature_cells=[dict(feature='tip', cells=[[1, 0]])], expected_palette=definition(key)['palette'],
                        plan_sha256=None, target=dict(colors=colors, mapping=mapping, cells=list(edits), matrix=None))

        def correct(plan):
            original = deepcopy(self.job)
            preview = apply('palette', plan)
            self.assertEqual(self.job, original)
            update = dict(plan, plan_sha256=preview['palette']['plan_hash'])
            result = apply('palette', update)
            if result['status'] != 'no-op':
                with self.assertRaises(ValueError):
                    apply('palette', update)
            return result

        declaration = dict(actor='Synthetic reviewer', timestamp_utc='2026-12-21T11:00:00Z', statement='Fresh choice')
        def choose(key):
            self.screened({key: 'Geeignet'})
            row(key)['review'] = judgment(current.CRITERIA['raster'])
            self.publish()
            apply('select', dict(source=source(key), declaration=declaration, finding_decisions=[]))

        original = deepcopy(row('one'))
        sibling = deepcopy(row('sibling'))
        noop = change('one', 'noop', ['#101010'], [1])
        self.assertEqual(correct(noop)['status'], 'no-op')
        self.assertEqual(self.job['budgets']['used']['raster_candidates'], 2)
        rgb = change('one', 'rgb', ['#224488'], [1])
        from tools.production_workspace.sources import GitSource
        from tools.puzzle_production import puzzle_record
        blob = GitSource.blob
        def registered(git_source, commit, name, missing=False):
            if name == puzzle_record.path(self.job['puzzle_id']):
                return 'c' * 40
            return blob(git_source, commit, name, missing)
        with patch.object(GitSource, 'blob', registered), self.assertRaisesRegex(ValueError, 'Registered puzzle'):
            apply('palette', rgb)

        self.assertTrue(correct(rgb)['certified'])
        self.assertEqual(row('one'), original)
        self.assertEqual(row('sibling'), sibling)
        self.assertEqual(row('rgb')['origin']['palette_change']['source_palette'], palette)
        self.assertEqual(inputs.screening_state(self.job, row('rgb')), 'fehlt')
        self.assertFalse(self.published_cards()['rgb']['choosable'])
        with self.assertRaisesRegex(ValueError, 'suitable screening'):
            apply('select', dict(source=source('rgb'), declaration=declaration, finding_decisions=[]))
        choose('rgb')
        self.assertEqual([r['id'] for r in self.job['rasters']], ['one', 'rgb'])

        # Return after choice: a different colour count/mode requires an explicit approval.
        ref = source('rgb')
        new = deepcopy(self.job['parameters']['approved'])
        new[0]['mode'] = 'color'
        new[0]['derivation']['cell_edits'] = True
        new[0]['constraints']['foreground_colors']['target'] = 2
        apply('parameters', dict(source=ref, previous=ref['parameters_sha256'], motif_sha256=ref['motif_sha256'],
                                 approved=new, declaration=declaration))
        self.assertIsNone(self.job['selected']['raster'])
        self.assertEqual(row('rgb')['definition']['sha256'], ref['definition_sha256'])
        self.assertIn('correction_basis', row('rgb'))
        self.assertFalse(self.published_cards()['rgb']['choosable'])
        bad = change('rgb', 'bad', ['#224488', '#ffcc11'], [1], [dict(row=1, column=2, id=2)])
        with self.assertRaisesRegex(ValueError, 'Protected'):
            apply('palette', bad)
        add = change('rgb', 'added', ['#224488', '#ffcc11'], [1], [dict(row=2, column=2, id=2)])
        self.assertTrue(correct(add)['certified'])
        self.assertEqual(row('added')['origin']['parent']['id'], 'rgb')
        self.assertEqual(row('added')['review'], {})
        self.assertEqual(row('added')['exceptions'], [])
        # A negative new palette is retained only as a diagnostic; even a
        # Geeignet screening cannot hide the independently measured pair.
        negative = change('added', 'negative', ['#224488', '#224488'], [1, 2])
        correct(negative)
        self.screened({'negative': 'Geeignet'})
        self.publish()
        card = self.published_cards()['negative']
        self.assertFalse(card['choosable'])
        self.assertTrue(any('palette' in item for item in card['missing']))
        choose('added')
        self.assertEqual(self.job['selected']['raster'], 'added')

        ref = source('added')
        old = deepcopy(new)
        old[0]['mode'] = 'mono'
        old[0]['constraints']['foreground_colors']['target'] = 1
        apply('parameters', dict(source=ref, previous=ref['parameters_sha256'], motif_sha256=ref['motif_sha256'],
                                 approved=old, declaration=declaration))
        self.assertNotIn('correction_basis', row('rgb'))
        self.assertEqual(inputs.screening_state(self.job, row('rgb')), 'veraltet')
        duplicate = change('added', 'duplicate', ['#224488'], [1, 1])
        self.assertEqual(correct(duplicate)['outcome'], 'duplicate')
        self.assertNotIn('duplicate', current.findings.subjects(self.job))
        self.screened({'rgb': 'Geeignet'})
        self.publish()
        self.assertTrue(self.published_cards()['rgb']['choosable'])
        # Returning to the exact earlier decision cannot reactivate its old screening.
        apply('parameters', dict(previous=source('rgb')['parameters_sha256'], motif_sha256=ref['motif_sha256'],
                                 approved=new, declaration=declaration))
        self.assertNotIn('correction_basis', row('added'))
        self.assertEqual(inputs.screening_state(self.job, row('added')), 'veraltet')
        self.assertFalse(self.published_cards()['added']['choosable'])
        apply('parameters', dict(previous=source('added')['parameters_sha256'], motif_sha256=ref['motif_sha256'],
                                 approved=old, declaration=declaration))
        remove = change('added', 'removed', ['#552211'], [1, 1])
        self.assertTrue(correct(remove)['certified'])
        self.assertEqual(inputs.screening_state(self.job, row('removed')), 'fehlt')
        self.assertEqual(self.job['budgets']['used'], dict(raster_candidates=7, repair_rounds=0, image_corrections=0))
        choose('removed')
        self.assertEqual(self.job['selected']['raster'], 'removed')
        self.assertEqual([r['id'] for r in self.job['rasters']], ['one', 'rgb', 'added', 'removed'])
        # At the technical attempt limit, preview is still free; apply cannot
        # mutate the record or reopen the selected raster.
        self.job['budgets']['used']['raster_candidates'] = 20
        self.publish()
        exhausted = change('removed', 'exhausted', ['#557711'], [1])
        with self.assertRaisesRegex(ValueError, 'budget exhausted'):
            correct(exhausted)
        self.assertEqual(self.job['selected']['raster'], 'removed')
        # Real temporary ZA-1 input, no call to registration.
        self.job['selected']['background'] = 'none'
        decide(self.job, 'background')
        self.job['state'] = 'content_ready'
        self.publish()
        decide(self.job, 'final')
        decide(self.job, 'integration')
        self.job['state'] = 'editorially_approved'
        self.publish()
        output = self.work/'palette-delivery'
        exported = current.prepare(self.root, current.path(self.job['puzzle_id']), output)
        self.assertEqual(exported['status'], 'exported')
        self.assertEqual(json.loads((output/'definition.json').read_bytes()), definition('removed'))
        self.assertIsNone(self.job['integration'])

    def test_flow_proof_still_required_after_positive_screening(self):
        from tools.puzzle_production import raster_inputs as inputs, current_tools, raster_sweep
        checked, palette, draft = self.matrix_job(flow=True)
        design = dict(width=3, height=3, mode='mono', palette=palette)
        matrix = [['empty', 'ink', 'empty'], ['ink', 'empty', 'empty'], ['empty', 'ink', 'ink']]
        definition = raster_sweep.definition_from_cells(self.job['puzzle_id'], self.job['title'], design, matrix)
        output = self.work / 'stalled'
        result = current_tools.raster(definition, output, mode='mono')
        self.assertFalse(result['certified'])
        refs = {k: ref and self.file('stalled/' + ref['file'], (output / ref['file']).read_bytes())
                for k, ref in result['files'].items()}
        row = dict(id='sw1-1', label='Gestaut', review={}, exceptions=[], **refs)
        row['origin'] = inputs.origin(self.job, row, 'sweep', 0, inputs.flow_palette(definition), [])
        self.job['rasters'].append(row)
        self.publish()
        self.screened({'sw1-1': 'Geeignet'})
        self.publish()
        card = self.published_cards()['sw1-1']
        self.assertEqual(card['screening'], 'Geeignet')
        self.assertFalse(card['choosable'])
        from tools.production_workspace.server import offer_ready
        offer, = current.projection(self.job, current.encoded(self.job))['offers']
        self.assertFalse(offer_ready(offer, card))

    def test_flow_context_change_rebinds_and_requires_new_screening(self):
        from tools.puzzle_production import raster_inputs as inputs
        checked, palette, draft = self.matrix_job(flow=True)
        result, = inputs.direct(checked, 0, palette, [draft])
        self.add_matrix(result)
        self.publish()
        self.screened({'one': 'Geeignet'})
        self.publish()
        self.assertEqual(self.published_cards()['one']['screening'], 'Geeignet')
        # A new approved motif declaration changes the bound context of every origin.
        self.job['decisions'] = [d for d in self.job['decisions'] if d['scope'] != 'motif']
        decide(self.job, 'motif')
        self.job['decisions'][-1]['statement'] = 'Neue Korridorfreigabe'
        self.job['decisions'][-1]['binding'] = current.binding(self.job, 'motif')
        with self.assertRaisesRegex(ValueError, 'Stale raster origin'):
            current.validate(self.job)
        read = lambda ref: json.loads(io.read(self.root, ref['file'], current.LIMIT))
        self.assertEqual(inputs.rebind(self.job, read), [])
        self.publish()
        card = self.published_cards()['one']
        self.assertEqual(card['screening'], 'veraltet')
        self.assertFalse(card['choosable'])
        self.screened({'one': 'Geeignet'})
        self.publish()
        self.assertTrue(self.published_cards()['one']['choosable'])

    def test_flow_local_direct_and_screening_sheet_commands(self):
        """The Codex route: design context, two direct drafts in fresh folders and one contact sheet."""
        from PIL import Image
        from tools.puzzle_production import raster_inputs as inputs, current_tools
        checked, palette, draft = self.matrix_job(flow=True)
        commit(self.root, 'synthetic flow record')
        record = self.root / current.path(self.job['puzzle_id'])
        json_file(self.work, 'palette.json', palette)
        context = current_tools.design_context(record, 0, palette)
        self.assertEqual((context['reveal']['id'], context['protected_features']), ('end', ['tip']))
        self.assertNotIn('template', json.dumps(context))
        second = dict(draft, id='two', cells=[[1, 1, 1], [0, 1, 0], [0, 1, 0]])
        invalid = dict(draft, id='bad', protected=[])
        json_file(self.work, 'drafts.json', [draft, second])
        out = self.work / 'direct'
        from contextlib import redirect_stdout
        from io import StringIO
        with redirect_stdout(StringIO()) as printed:
            self.assertEqual(current_tools.main(['direct', '--record', str(record), '--root', str(self.root),
                                                 '--palette', str(self.work/'palette.json'), '--drafts',
                                                 str(self.work/'drafts.json'), '--output-dir', str(out)]), 0)
        self.assertEqual(json.loads(printed.getvalue())['status'], 'produced')
        report = json.loads((out / 'direct.json').read_bytes())['results']
        self.assertEqual([(r['id'], r['started']) for r in report], [('one', True), ('two', True)])
        origin = json.loads((out / 'one' / 'origin.json').read_bytes())
        self.assertEqual((origin['kind'], origin['context'], draft['context']),
                         ('direct', inputs.context(self.job, 0)['context'], context['context']))
        refused = current_tools.direct(record, self.root, 0, palette, [invalid], self.work / 'refused')
        self.assertEqual(refused['results'][0]['started'], False)
        sheet = self.work / 'sheet.png'
        current_tools.screening_sheet(self.root / self.job['assets'][0]['file']['file'],
                                      [('one', out/'one'/'definition.json'), ('two', out/'two'/'definition.json')], sheet)
        with Image.open(sheet) as image:
            self.assertEqual(image.format, 'PNG')

    def test_flow_marker_and_origins_are_bound(self):
        from tools.puzzle_production import raster_inputs as inputs
        checked, palette, draft = self.matrix_job(flow=True)
        # Every activated row needs a bound origin.
        bare = dict(id='bare', label='bare', review={}, exceptions=[], proof=None, difficulty=None,
                    definition=self.job['assets'][0]['file'], preview=None)
        with self.assertRaisesRegex(ValueError, 'requires a bound origin'):
            current.validate(dict(self.job, rasters=[bare]))
        with self.assertRaisesRegex(ValueError, 'Unknown raster flow'):
            current.validate(dict(self.job, raster_flow='pw-raster/v0'))
        removed = deepcopy(self.job)
        del removed['raster_flow']
        self.job = removed
        with self.assertRaisesRegex(ValueError, 'Cannot change the raster flow'):
            self.publish()
        with self.assertRaisesRegex(ValueError, 'activated'):
            inputs.screen(removed, [], actor='x', timestamp_utc='2026-12-21T10:00:00Z')

    def test_legacy_job_keeps_prior_meaning(self):
        """Without the marker, round fields and screenings are refused and origins stay internal."""
        from tools.puzzle_production import raster_inputs as inputs
        checked, palette, draft = self.matrix_job()
        self.assertFalse(inputs.active(self.job))
        with self.assertRaisesRegex(ValueError, 'activated'):
            inputs.check_round(self.job, {'hypothesis': 'x'}, 3)
        inputs.check_round(self.job, {}, 6)
        result, = inputs.direct(checked, 0, palette, [draft])
        self.add_matrix(result)
        self.job['rasters'][-1]['screening'] = dict(format=inputs.SCREENING, outcome='Geeignet', binding='0' * 64,
                                                     actor='x', timestamp_utc='2026-12-21T10:00:00Z')
        with self.assertRaisesRegex(ValueError, 'activated raster origin'):
            current.validate(self.job)

    def test_flow_budget_attempts_and_rounds(self):
        from tools.puzzle_production import raster_inputs as inputs
        limits = dict(inputs.LIMITS)
        used = dict(raster_candidates=18, repair_rounds=0, image_corrections=0)
        for expected in (19, 20):
            used = inputs.charge(used, 'direct', limits=limits)
            self.assertEqual(used['raster_candidates'], expected)
        with self.assertRaisesRegex(ValueError, 'budget exhausted'):
            inputs.charge(used, 'sweep', limits=limits)
        self.assertEqual(inputs.charge(used, 'screen', limits=limits), used)
        job = {'raster_flow': inputs.FLOW, 'rasters': []}
        inputs.check_round(job, {}, 2)
        for round_number in (3, 4):
            with self.assertRaisesRegex(ValueError, 'new hypothesis'):
                inputs.check_round(job, {}, round_number)
            inputs.check_round(job, {'hypothesis': 'Offene Lasche schließen'}, round_number)
        with self.assertRaisesRegex(ValueError, 'Reserve round'):
            inputs.check_round(job, {'hypothesis': 'Andere Region'}, 5)
        inputs.check_round(job, {'hypothesis': 'Andere Region', 'reserve': True}, 5)
        rounds = dict(raster_candidates=0, repair_rounds=4, image_corrections=0)
        fifth = inputs.charge(rounds, 'rp5', reserve=True, limits=limits)
        self.assertEqual(fifth['repair_rounds'], 5)
        with self.assertRaisesRegex(ValueError, 'budget exhausted'):
            inputs.charge(fifth, 'rp5', reserve=True, limits=limits)

    def test_matrix_budget(self):
        from tools.puzzle_production import raster_inputs as inputs
        prior = dict(raster_candidates=19, repair_rounds=4, image_corrections=4)
        self.assertEqual(inputs.charge(prior, 'screen'), prior)
        for action in ('direct', 'fixed', 'sweep'):
            last = inputs.charge(prior, action)
            self.assertEqual(last['raster_candidates'], 20)
            with self.assertRaises(ValueError):
                inputs.charge(last, action)
        with self.assertRaises(ValueError):
            inputs.charge(prior, 'rp5')
        self.assertEqual(inputs.charge(prior, 'rp5', reserve=True), inputs.LIMITS)
        with self.assertRaises(ValueError):
            inputs.charge(dict(prior, repair_rounds=5), 'rp5', reserve=True)
        with self.assertRaises(ValueError):
            inputs.charge(prior, 'image')

    def test_raster_sweep_is_deterministic_and_inside_the_corridor(self):
        """#1054: same input, same candidates; certified, trimmed, distinct sizes; v2 only."""
        from PIL import Image, ImageDraw
        from tools.puzzle_production import current_tools, raster_sweep
        pixels=Image.new('RGBA',(120,96),(0,0,0,0));draw=ImageDraw.Draw(pixels)
        draw.ellipse((10,8,80,78),fill=(30,40,50,255));draw.rectangle((60,48,110,88),fill=(30,40,50,255))
        draw.ellipse((34,32,54,52),fill=(0,0,0,0))
        source=self.work/'sweep-motif.png';pixels.save(source,format='PNG')
        corridor={'format':'picross-raster-parameters-v2',
                  'constraints':{'width':{'kind':'approximate','target':12,'minimum':10,'maximum':14},
                                 'height':{'kind':'open','target':None,'minimum':6,'maximum':14},
                                 'foreground_colors':{'kind':'exact','target':1,'minimum':None,'maximum':None}},
                  'mode':'mono','methods':['area'],'source_crop':None,'derivation':{'cell_edits':True,'protected_features':[]}}
        template={'source_id':'test-only','origin':'synthetic','rights':'synthetic','briefing':'synthetic',
                  'working_mode':'faithful','background':'#ffffff','alpha_below':128,'palette':[{'id':'ink','rgb':'#202020'}]}
        runs=[current_tools.sweep(source,corridor,template,self.work/name,puzzle_id='pz-current',name='Synthetic',
                                  count=3,prefix='sw1') for name in ('sweep-a','sweep-b')]
        for summary in runs:summary.pop('seconds')
        self.assertEqual(runs[0],runs[1])
        summary=runs[0]
        from tools.puzzle_production import images
        normal=images.normalize_bytes(source.read_bytes(),max_bytes=images.MAX_BYTES,max_axis=images.MAX_AXIS,max_pixels=images.MAX_PIXELS)[0]
        self.assertEqual(summary['otsu'],raster_sweep.otsu(normal,template,summary['crop']))
        self.assertTrue(60<=summary['otsu']<=230,'two-tone motif thresholds between both tones')
        self.assertEqual(len(summary['candidates']),3)
        # #1105: per size a faithful row first, then its distinct cleaned variants.
        self.assertEqual(summary['candidates'][0]['clean'],0)
        self.assertTrue(all(c['label'].endswith('originalgetreu' if c['clean']==0 else f"bereinigt {c['clean']}")
                            for c in summary['candidates']))
        matrices=[json.loads((self.work/'sweep-a'/c['id']/'definition.json').read_bytes())['solution'] for c in summary['candidates']]
        self.assertEqual(len({json.dumps(m) for m in matrices}),3)
        for candidate in summary['candidates']:
            raw=(self.work/'sweep-a'/candidate['id']/'definition.json').read_bytes()
            self.assertEqual(raw,(self.work/'sweep-b'/candidate['id']/'definition.json').read_bytes())
            solution=json.loads(raw)['solution']
            self.assertTrue(candidate['certified'])
            self.assertLessEqual(len(solution[0]),14)
            self.assertTrue(any(solution[0]) and any(solution[-1]) and any(r[0] for r in solution) and any(r[-1] for r in solution),
                            'no empty outer line on trimmed axes')
        self.assertTrue((self.work/'sweep-a'/'sweep.png').is_file())
        self.assertEqual(json.loads((self.work/'sweep-a'/'sweep.json').read_bytes())['candidates'][0]['id'],'sw1-1')
        v1={'format':'picross-raster-parameters-v1','constraints':corridor['constraints'],
            'imports':[{'width':12,'height':10,'mode':'mono','foreground_colors':1,'method':'area','fit':'contain','actual_crop':[0,0,120,96]}],
            'derivation':{'cell_edits':True,'empty_edge_crop':[],'protected_features':[]}}
        with self.assertRaisesRegex(InvalidInput,'needs an approved picross-raster-parameters-v2'):
            current_tools.sweep(source,v1,template,self.work/'sweep-v1',puzzle_id='pz-current',name='Synthetic')
        with self.assertRaisesRegex(InvalidInput,'Invalid sweep count or prefix'):
            current_tools.sweep(source,corridor,template,self.work/'sweep-bad',puzzle_id='pz-current',name='Synthetic',prefix='s-1')
        self.assertFalse(any(p.name.startswith('.current-') for p in self.work.iterdir()))

    def test_sweep_cleanup_offers_and_corridor_coverage(self):
        """#1105: cleanup merges small areas only, offers stay certified, area covers majority."""
        from unittest import mock
        from PIL import Image, ImageDraw
        from tools.puzzle_production import current_tools, raster_parameters, raster_sweep
        e,a,b='empty','a','b'
        matrix=[[a,a,a,e,e],
                [a,e,a,e,b],
                [a,a,a,e,e],
                [b,a,a,e,a]]
        self.assertEqual(raster_sweep.specks(matrix),3)
        cleaned=raster_sweep.clean(matrix,1)
        self.assertEqual(cleaned,[[a,a,a,e,e],[a,a,a,e,e],[a,a,a,e,e],[a,a,a,e,e]],
                         'inner hole filled, single cells merged, edge notches kept')
        self.assertEqual(raster_sweep.clean(matrix,0),matrix)
        self.assertEqual(raster_sweep.clean(cleaned,2),cleaned)
        self.assertEqual(raster_sweep.specks(cleaned),0)
        corridor={'format':'picross-raster-parameters-v2',
                  'constraints':{'width':{'kind':'approximate','target':12,'minimum':10,'maximum':14},
                                 'height':{'kind':'open','target':None,'minimum':6,'maximum':14},
                                 'foreground_colors':{'kind':'exact','target':2,'minimum':None,'maximum':None}},
                  'mode':'color','methods':['area'],'source_crop':None,'derivation':{'cell_edits':False,'protected_features':[]}}
        design={'mode':'color','width':12,'height':8,'palette':[{'id':'a','rgb':'#aa2222'},{'id':'b','rgb':'#2222aa'}],
                'trim':['width','height']}
        self.assertTrue(raster_parameters.covers_import(corridor,design,'majority'))
        self.assertFalse(raster_parameters.covers_import({**corridor,'methods':['contour']},design,'majority'))
        self.assertEqual(raster_sweep.clean_levels(corridor),(0,))
        self.assertEqual(raster_sweep.variants(corridor,100),[('majority',128)])
        pixels=Image.new('RGBA',(120,80),(0,0,0,0));draw=ImageDraw.Draw(pixels)
        draw.rectangle((0,0,70,79),fill=(170,34,34,255));draw.rectangle((50,20,119,60),fill=(34,34,170,255))
        source=self.work/'clean-motif.png';pixels.save(source,format='PNG')
        template={'source_id':'test-only','origin':'synthetic','rights':'synthetic','briefing':'synthetic',
                  'working_mode':'faithful','background':'#ffffff','alpha_below':128,'palette':design['palette']}
        real=current_tools.raster
        with mock.patch.object(current_tools,'raster',lambda *args,**kwargs:{**real(*args,**kwargs),'certified':False}):
            summary=current_tools.sweep(source,corridor,template,self.work/'never-offered',puzzle_id='pz-current',
                                        name='Synthetic',count=2,prefix='sw1')
        self.assertEqual((summary['candidates'],summary['status']),([],'none'))
        self.assertGreater(summary['uncertified'],0)
        self.assertEqual([p.name for p in (self.work/'never-offered').iterdir()],['sweep.json'])
        summary=current_tools.sweep(source,corridor,template,self.work/'majority',puzzle_id='pz-current',
                                    name='Synthetic',count=2,prefix='sw1')
        self.assertTrue(summary['candidates'] and all(c['certified'] and c['method']=='majority' and c['clean']==0
                                                      for c in summary['candidates']))
        # Step-2 preview: target and minimum width, the motif's own two colors, a measured detail loss.
        result=current_tools.motif_preview(source,corridor,self.work/'preview.png')
        self.assertEqual([r['width'] for r in result['sizes']],[12,10])
        self.assertTrue(all(r['colors']==2 and 0<=r['fine_share']<0.2 for r in result['sizes']))
        with Image.open(self.work/'preview.png') as image:self.assertGreater(image.width,300)
        thin=Image.new('RGBA',(120,80),(255,255,255,255));ImageDraw.Draw(thin).line((0,40,119,40),fill=(0,0,0,255),width=2)
        self.assertGreater(raster_sweep.fine_share(thin,(0,0,120,80),12,{'background':'#ffffff','alpha_below':128,'mode':'mono'}),0.9,
                           'a line thinner than one cell is reported as lost detail')
        with self.assertRaisesRegex(Exception,'v2 corridor|Expected exactly these keys'):
            raster_sweep.motif_preview(thin,{**corridor,'format':'picross-raster-parameters-v1'})

    def test_color_one_rejected_in_parameters_draft_producer_and_checked(self):
        from tools.puzzle_production import current_rating, current_tools
        from tools.puzzle_production.contract import digest
        self.raster_ready()
        original = self.job['parameters']['approved'][0]
        early = {k: v for k, v in original.items() if k != 'mode'}
        self.job['parameters']['proposed'] = [early]
        self.publish()
        self.job['parameters']['proposed'] = [{**early, 'mode': 'color'}]
        with self.assertRaisesRegex(InvalidInput, 'Color foreground color count'):
            current.validate(self.job)
        self.job['parameters']['proposed'] = [early]
        self.job['parameters']['approved'] = [{**early, 'mode': 'color', 'foreground_colors': 2,
                                               'foreground_color_constraint': 'approximate'}]
        decide(self.job, 'motif')
        self.job['state'] = 'raster_review'
        self.job['rasters'][0]['difficulty'] = None
        read = lambda n, limit: io.read(self.root, n, limit)
        with self.assertRaisesRegex(InvalidInput, 'Color foreground color count'):
            current.Checked(self.job, read, technical=False)
        definition = json.loads((self.input/'definition.json').read_bytes())
        for extra in ([], [{'id': 2, 'color': 'ff5500', 'symbol': 'B'}]):
            data = {**definition, 'palette': definition['palette'] + extra}
            out = self.work/'invalid'/'result'
            with self.assertRaisesRegex(InvalidInput, 'Color foreground color count'):
                current_tools.raster(data, out, mode='color')
            self.assertFalse(out.parent.exists())
            ref = self.file('color-one.json', current.encoded(data))
            self.job['rasters'][0]['definition'] = ref
            with self.assertRaisesRegex(InvalidInput, 'Color foreground color count'):
                current.Checked(self.job, lambda n, limit: self.payload['color-one.json'] if n == ref['file']
                                else read(n, limit), technical=False)
        assessment = json.loads((self.input/'difficulty.json').read_bytes())
        assessment['production_mode'] = 'color'
        assessment['record_hash'] = digest({k: v for k, v in assessment.items() if k != 'record_hash'})
        with self.assertRaisesRegex(InvalidInput, 'Color foreground color count'):
            current_rating.validate(assessment, definition_bytes=(self.input/'definition.json').read_bytes())

    def test_raster_offer_rejects_swapped_preview_and_displays_definition(self):
        from io import BytesIO
        from PIL import Image
        self.raster_ready();original=deepcopy(self.job)
        self.job['rasters'][0]['preview']=self.job['assets'][0]['file']
        with self.assertRaisesRegex(InvalidInput,'preview differs'):self.publish()
        with self.assertRaisesRegex(InvalidInput,'preview differs'):
            current.Checked(self.job,lambda n,limit:io.read(self.root,n,limit),technical=False)
        self.job=original;stream=BytesIO()
        with Image.open(self.root/self.job['rasters'][0]['preview']['file']) as image:image.save(stream,format='PNG',compress_level=1)
        self.job['rasters'][0]['preview']=self.file('same-pixels.png',stream.getvalue());self.publish()
        raw=(self.root/current.path('pz-current')).read_bytes();view=presentation.validate(current.projection(self.job,raw))
        asset=next(a for a in view['assets'] if a['id']=='raster-a')
        self.assertEqual(asset['location']['storage'],'definition')
        definition=json.loads((self.root/self.job['rasters'][0]['definition']['file']).read_bytes())
        facts = presentation.inspect(LocalSource(self.root), None, view)
        self.assertEqual(presentation.asset_bytes(LocalSource(self.root), None, asset['location'],
                                                  mode=facts['raster_modes']['raster-a']),
                         current.raster_preview(definition, mode='mono'))

    def test_neutral_preview_and_label_correction_preserve_legacy_bindings(self):
        from io import BytesIO
        from PIL import Image
        from tools.puzzle_production import current_tools
        from tools.production_workspace.repository import Repository, configure
        from tools.production_workspace.server import Service

        self.input = make(self.work/'brown-mono', mono_size=(19, 13), primary_rgb='632f18')
        self.incoming = json.loads((self.input/'manifest.json').read_bytes())
        self.raster_ready()
        definition_raw = (self.input/'definition.json').read_bytes()
        definition = json.loads(definition_raw)
        legacy = current.raster_preview(definition, mode='color')
        raster = self.job['rasters'][0]
        raster['label'] = '19 × 13 · Braun mit freier Zeile'
        raster['preview'] = self.file('old-raster.png', legacy)
        with self.assertRaisesRegex(InvalidInput, 'New mono raster preview'):
            self.publish()
        # Seed the exact record and payload a predecessor already published.
        with patch.object(current.Checked, 'check_new_previews'):
            self.publish()
        commit(self.root, 'legacy mono offer')
        configure(self.root, self.work/'pw', refs=['main'])
        service = Service(Repository(self.work/'pw'))
        jid = service.listing()['jobs'][0]['id']
        self.assertEqual(service.detail(jid)['offers'][0]['label'], raster['label'])
        displayed, mime = service.picture(jid, 'raster-a')
        self.assertEqual(mime, 'image/png')
        with Image.open(BytesIO(displayed)) as image, Image.open(BytesIO(legacy)) as original:
            self.assertEqual(image.size, (228, 156))
            self.assertEqual(image.getpixel((12, 0)), (0, 0, 0, 0))
            self.assertEqual(image.getpixel((12, 12)), (0, 0, 0, 255))
            self.assertEqual(original.getpixel((12, 12)), (99, 47, 24, 255))
            self.assertEqual(set(image.get_flattened_data()), {(0, 0, 0, 0), (0, 0, 0, 255)})
        self.assertEqual((self.root/raster['preview']['file']).read_bytes(), legacy)

        decisions = deepcopy(self.job['decisions'])
        before = deepcopy(self.job['rasters'][0])
        self.job['rasters'][0]['label'] = '19 × 13 · Monochrom · Freie Zeile'
        self.publish()  # Editorial correction alone retains the legacy original.
        self.assertEqual(self.job['rasters'][0]['preview'], before['preview'])
        new = self.work/'neutral'
        current_tools.raster(definition, new, mode='mono')
        self.assertEqual((new/'definition.json').read_bytes(), definition_raw)
        self.assertEqual((new/'preview.png').read_bytes(), displayed)
        self.job['rasters'][0]['preview'] = self.file('neutral.png', displayed)
        self.publish()
        raw = (self.root/current.path('pz-current')).read_bytes()
        view = current.projection(self.job, raw)
        corrected = '19 × 13 · Monochrom · Freie Zeile'
        self.assertEqual(view['offers'][0]['label'], corrected)
        self.assertEqual(next(a['caption'] for a in view['assets'] if a['id'] == 'raster-a'), corrected)
        self.assertIsNone(self.job['selected']['raster'])
        self.assertEqual(self.job['decisions'], decisions)
        for key in ('definition', 'proof', 'difficulty'):
            self.assertEqual(self.job['rasters'][0][key], before[key])
            self.assertEqual(content.ref(before[key]['file'], (self.root/before[key]['file']).read_bytes()), before[key])

    def test_background_context_is_hard_but_fine_detail_acceptance_is_allowed(self):
        self.background_offers();self.job['selected']['background']='context-0';self.job['state']='content_ready';decide(self.job,'background')
        background=next(a for a in self.job['assets'] if a['id']=='context-0')
        for criterion in ('Q-HG01','H-07'):
            background['review']=judgment(current.CRITERIA['background'])
            background['review'][criterion].update(result='nicht erfüllt',accepted=True)
            self.job['decisions'][-1]['statement']='Synthetic explicit acceptance of '+criterion
            with self.assertRaisesRegex(InvalidInput,'acceptance required'):self.publish()
        background['review']=judgment(current.CRITERIA['background'])
        background['review']['Q-HG02'].update(result='nicht erfüllt',accepted=True)
        self.job['decisions'][-1]['statement']='Synthetic explicit acceptance of Q-HG02';self.publish()

    def test_registered_work_rejects_changed_reveal_rights_and_assessment(self):
        from tools.puzzle_production import current_tools
        from tools.production_workspace.smoke_windows import stale_rating
        product,_=self.registered();original=deepcopy(self.job)
        for change in ('rights','assessment'):
            self.job=deepcopy(original)
            if change=='rights':self.job['assets'][0]['rights']['usage_basis']='Changed current usage basis'
            else:
                # Orientation v3 is deterministic; an old-method working rating
                # is the remaining way to change the assessment and must not pass.
                definition=json.loads((self.input/'definition.json').read_bytes())
                out=self.work/'reassessment';current_tools.raster(definition,out,mode='mono')
                stale_rating(out/'difficulty.json')
                self.job['rasters'][0]['difficulty']=self.file('reassessment.json',(out/'difficulty.json').read_bytes())
                decide(self.job,'raster');decide(self.job,'background')
            decide(self.job,'final');decide(self.job,'integration')
            expected='Completion .* differ' if change=='rights' else 'new orientation-v3 analysis required'
            with self.assertRaisesRegex(InvalidInput,expected):self.publish()
            for ref in current.references(self.job):
                if ref['file'].endswith('/reassessment.json'):
                    target=self.root/ref['file'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((self.sources/'reassessment.json').read_bytes())
            (self.root/current.path('pz-current')).write_bytes(current.encoded(self.job))
            commit(self.root, 'published unintegrated ' + change)
            with self.assertRaisesRegex(InvalidInput,expected):current.retire(self.root,['pz-current'],product)
            self.assertTrue((self.root/current.path('pz-current')).is_file())
            (self.root/current.path('pz-current')).write_bytes(current.encoded(original));commit(self.root,'restore original completed job')


if __name__=='__main__':unittest.main()
