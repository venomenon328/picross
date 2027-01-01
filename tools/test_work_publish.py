"""Bounded production transport regressions, using a private Git remote and synthetic pixels."""
import base64
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha1, sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs

from tools import publish_git as guard, work_publish as pub
from tools.puzzle_production import current_authoring as current, github_rest, work_assets, writer_wait
from tools.puzzle_production.contract import InvalidInput
from tools.production_workspace import presentation
from tools.production_workspace.sources import GitSource
from tests.puzzle_production import test_current_authoring as fixtures


class ProductionIsolationTests(unittest.TestCase):
    def test_production_without_launcher(self):
        from tools.pw_test_guard import exercise
        exercise(self, 'publication')


class WorkPublicationTests(unittest.TestCase):
    def test_bound_historical_product_and_checkpoint_keep_their_bytes(self):
        from tools import ci_plan, ci_production_plan as plans, production_recovery as recovery
        from tools import production_remote_checkpoint as checkpoint
        from tools.puzzle_production import catalog_integration, current_delivery
        from tests.puzzle_production.current_fixtures import make

        job = 'pz-historical'
        root = self.root
        generator = 'tools/ci_production_plan.py'
        (root / generator).parent.mkdir(exist_ok=True)
        (root / generator).write_bytes(b'old generator')
        path = ci_plan.LEGACY
        (root / path).parent.mkdir(exist_ok=True)
        (root / path).write_bytes(b'old plan')
        fixtures.git(root, 'add', generator, path)
        fixtures.git(root, 'commit', '-qm', 'historical base')
        base = fixtures.git(root, 'rev-parse', 'HEAD')
        blob = fixtures.git(root, 'rev-parse', 'HEAD:' + generator)
        req = dict(format='pw-remote-v2', operation='step5', repository=pub.REPO, job=job, main=base)
        raw = current.encoded(plans.package(job))
        (root / path).write_bytes(raw)
        fixtures.git(root, 'add', path)
        catalog_integration.integrate(make(self.fixture.work / 'historical', identifier=job), root, apply=True)
        head = fixtures.commit(root, 'Integrate ' + job + '\n\nPW-Remote: ' + checkpoint.digest(req))
        result = current_delivery.from_source(GitSource(root), head, job)
        draft = dict(integration=dict(commit=head, result=result))
        store = {}
        with patch.object(plans, 'OLD_GENERATORS', {blob}):
            recovery.product_diff(root, job, base, head, request=req)
            rows = checkpoint.save_product(root, req, draft, head, store.__setitem__)
            self.assertEqual(rows[path], sha256(raw).hexdigest())
            self.assertEqual(store[rows[path]], raw)
            fixtures.git(root, 'checkout', '-q', '--detach', base)
            paths = dict(integration=root, main=base)
            restored = checkpoint.restore_product(paths, req, draft, rows, lambda name, limit: store[name])
            self.assertEqual(restored, head)
            self.assertEqual(guard.git(root, 'show', restored + ':' + path), raw)
        with self.assertRaisesRegex(ValueError, 'Foreign product basis'):
            checkpoint.restore_product(paths, req, draft, rows, lambda name, limit: store[name])

    def test_qualified_local_delivery_across_publish_cli_and_batch_resume(self):
        from tools.puzzle_production import authoring_builder, catalog_profiles, current_rating, verifier, target_adapter
        from tools.puzzle_production import integration_batch_runner as batch, integration_input
        from tests.puzzle_production.test_current_integration import registration_batch
        _, open_job = self.managed()
        f = self.fixture
        f.job = current.upgrade(f.job)
        counts = {}
        for module, fn in ((current, 'image_facts'), (current.Checked, 'raster'), (verifier, 'verify'),
                           (current_rating, 'validate'), (catalog_profiles, 'render_profiles')):
            original = getattr(module, fn)
            def count(*args, _fn=fn, _original=original, **kwargs):
                counts[_fn] = counts.get(_fn, 0) + 1
                return _original(*args, **kwargs)
            self.enterContext(patch.object(module, fn, count))
        f.approved()
        self.assertEqual(counts, {'image_facts':4, 'raster':1, 'verify':1, 'validate':1})
        counts.clear()
        head = pub.push_job(self.root, 'pz-current', None)
        pub.resume(self.root, 'pz-current', head)
        name = current.path('pz-current')
        output = self.area / 'delivery'
        repo = Path(__file__).resolve().parents[1]
        product = Path(open_job(head, integration='content/synthetic-product')['integration'])
        self.assertEqual(authoring_builder.main(['prepare-integration', '--repository', str(self.root),
            '--record', name, '--output-dir', str(output)]), 0)
        args = ['--input', str(output), '--checkout', str(product), '--pw-worktree', str(self.root)]
        # Restart the documented CLI with only the fixture Git endpoint and
        # release metadata. The hydrated originals are already on disk.
        program = """
import sys
from tools import publish_git
from tools.puzzle_production import current_authoring as c, current_rating, catalog_profiles, verifier
from tools.puzzle_production import target_adapter, work_assets
publish_git.REMOTE = sys.argv[1]
release = sys.stdin.buffer.read()
work_assets.get = lambda *args, **kwargs: release
functions = {f.__code__ for f in (c.image_facts, c.Checked.raster, c.prepared_facts, c.render_background,
             c.Checked.crop_diagnosis, current_rating.validate, catalog_profiles.render_profiles, verifier.verify)}
calls = []
def observe(frame, event, arg):
    if event == 'call' and frame.f_code in functions:
        calls.append(frame.f_code.co_name)
sys.setprofile(observe)
code = target_adapter.main(sys.argv[2:])
sys.setprofile(None)
assert code == 0 and not calls, (code, calls)
"""
        subprocess.run([sys.executable, '-B', '-c', program, self.remote, 'plan', *args],
                       cwd=repo, input=json.dumps(self.release).encode(), check=True)
        self.assertFalse(fixtures.git(product, 'status', '--porcelain'))
        self.assertEqual(counts, {})
        self.assertEqual(target_adapter.main(['register', *args]), 0)
        self.assertEqual(target_adapter.main(['register', *args]), 0)
        self.assertEqual(counts, {'render_profiles':1})

        record = self.root / name
        plan = registration_batch(self.area, output, repo, record=record)
        path = f.work / 'plan.json'
        path.write_bytes(current.encoded(plan))
        target = fixtures.checkout(f.work / 'batch-target')
        batch_args = (path, self.area, repo, target, f.work / 'batch-work')
        self.assertEqual(batch.run(*batch_args)['status'], 'completed')
        self.assertEqual(batch.resume(*batch_args)['status'], 'completed')
        self.assertEqual(counts, {'render_profiles':2})

        proof = output / 'proof.json'
        original = proof.read_bytes()
        proof.write_bytes(original[:-1] + b'X')
        with self.assertRaisesRegex(ValueError, 'Input changed'):
            integration_input.open_input(output, pw_root=self.root)
        proof.write_bytes(original)
        fixtures.git(product, 'add', '--sparse', '--', 'content', 'game')
        fixtures.git(product, 'commit', '-qm', 'synthetic delivery')
        product_commit = fixtures.git(product, 'rev-parse', 'HEAD')
        current.complete(self.root, name, product_commit, current_input=output)
        self.assertEqual(counts, {'render_profiles':2})
        with self.assertRaisesRegex(ValueError, 'Stale PW delivery'):
            integration_input.open_input(output, pw_root=self.root)
        with self.assertRaisesRegex(ValueError, 'PW worktree'):
            integration_input.open_input(output)

    def setUp(self):
        fixture = fixtures.CurrentAuthoringTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.root = fixture.root
        self.main = fixture.base
        self.remote = str(fixture.work / 'remote.git')
        subprocess.run(['git','clone','-q','--bare',str(self.root),self.remote],check=True)
        self.release = None
        self.assets = {}
        self.next_id = 100
        self.api_calls = []
        self.immutability = {'enabled': False}
        self.repository = {'full_name': pub.REPO, 'id': pub.pr_reader.REPOSITORIES[pub.REPO], 'permissions': {'push': False}}
        for module, name, value in [(guard,'REMOTE',self.remote),(guard,'CLEAN_MAIN',self.main),
                                    (pub,'api',self.api),(pub,'upload',self.publisher_upload),
                                    (pub,'remote_record',self.read_record),
                                    (pub,'select_token',lambda auth: 'synthetic-token'),
                                    (work_assets,'get',self.get)]:
            self.enterContext(patch.object(module,name,value))

    def managed(self, *, test_catalog=True):
        from tools import production_git_workspace as space
        self.area = self.fixture.work / 'Rätsel mit Leerzeichen'
        self.area.mkdir()
        seed = self.fixture.root
        (seed / 'game/art/unused').mkdir(parents=True)
        (seed / 'game/art/unused/unselected.bin').write_bytes(b'x' * 8192)
        # The data revision intentionally has no Python entry point.
        (seed / '.gitignore').write_text('/content/authoring/pz-*/**\n!/content/authoring/pz-*/current/\n'
                                         '!/content/authoring/pz-*/current/record.json\n', encoding='utf-8')
        fixtures.git(seed, 'add', '.gitignore')
        if not test_catalog:
            from tools.puzzle_production.catalog_integration import TEST_CATALOG
            (seed / TEST_CATALOG[0]).unlink()
        self.main = fixtures.commit(seed, 'synthetic data base')
        fixtures.git(seed, 'push', self.remote, self.main + ':refs/heads/main')
        norm = seed / 'docs/production/PAIRED_LINES.md'
        norm.parent.mkdir(parents=True)
        norm.write_text('Synthetic paired-profile instructions.\n', encoding='utf-8')
        fixtures.git(seed, 'add', 'docs/production/PAIRED_LINES.md')
        (seed / 'tools').mkdir()
        (seed / 'tools/version.py').write_text('VERSION = 1\n', encoding='utf-8')
        fixtures.git(seed, 'add', 'tools/version.py')
        fixtures.git(seed, 'commit', '-qm', 'independent synthetic tool revision')
        self.tool = fixtures.git(seed, 'rev-parse', 'HEAD')
        fixtures.git(seed, 'push', self.remote, self.tool + ':refs/heads/trusted-tools')

        def open_job(expected=None, **options):
            return space.prepare(self.area, 'pz-current', self.tool, self.main, expected, **options)
        paths = open_job()
        self.root = self.fixture.root = Path(paths['job'])
        self.fixture.job['source_commit'] = self.main
        fixtures.git(paths['store'], 'config', 'user.name', 'Synthetic writer')
        fixtures.git(paths['store'], 'config', 'user.email', 'local@example.invalid')
        return paths, open_job

    def pending_unpublished(self):
        self.managed()
        job = 'pz-current'
        self.fixture.raster_ready()
        head = pub.push_job(self.root, job, None)
        pub.resume(self.root, job, head)
        self.fixture.job['selected']['raster'] = 'raster-a'
        fixtures.decide(self.fixture.job, 'raster')
        self.fixture.job['state'] = 'background_review'
        self.fixture.publish()
        with patch.object(pub, 'production_writer', side_effect=InterruptedError), self.assertRaises(InterruptedError):
            pub.push_job(self.root, job, head)
        return job, head, pub.workspace.gitdir(self.root)

    def test_abort_unpublished_keeps_draft_index_originals_and_receipt(self):
        from tests.puzzle_production.current_fixtures import fingerprints

        job, head, state = self.pending_unpublished()
        journal = state / pub.JOURNAL
        receipt = state / 'pw-local-last-publish.json'
        before = (fingerprints(self.root), (state / 'index').read_bytes(), receipt.read_bytes(), deepcopy(self.release))
        raw = journal.read_bytes()
        self.assertIsNone(json.loads(raw)['target'])
        self.api_calls.clear()
        with patch.object(sys, 'argv', ['work_publish', 'abort-publish', job,
                '--expected', head, '--workspace', str(self.root), '--check']), patch('sys.stdout', new_callable=StringIO) as out:
            pub.main()
        self.assertEqual(json.loads(out.getvalue())['status'], 'abortable')
        self.assertEqual(journal.read_bytes(), raw)
        self.assertEqual(pub.abort_publish(self.root, job, head)['status'], 'aborted')
        self.assertTrue(all(method == 'GET' for _, method in self.api_calls))
        self.assertFalse(journal.exists())
        self.assertEqual((fingerprints(self.root), (state / 'index').read_bytes(),
                          receipt.read_bytes(), self.release), before)
        self.assertEqual(pub.workspace.git(self.root, 'rev-parse', 'HEAD'), head)
        self.assertEqual(guard.remote_head(self.root, 'refs/heads/content/pw/' + job), head)
        with self.assertRaisesRegex(ValueError, 'No pending PW-LOCAL publication'):
            pub.abort_publish(self.root, job, head)
        self.assertNotEqual(pub.push_job(self.root, job, head), head)

    def test_abort_unpublished_keeps_journal_on_local_or_remote_conflicts(self):
        from tools.puzzle_production.authoring_builder import writer

        job, head, state = self.pending_unpublished()
        journal = state / pub.JOURNAL
        raw = journal.read_bytes()
        name = current.path(job)
        record = self.root / name
        draft = record.read_bytes()

        def rejected(message):
            before = journal.read_bytes()
            with self.assertRaisesRegex(ValueError, message):
                pub.abort_publish(self.root, job, head)
            self.assertEqual(journal.read_bytes(), before)

        for field, value in (('target', head), ('confirmed', True), ('path', str(self.root.parent))):
            journal.write_bytes(current.encoded({**json.loads(raw), field: value}))
            rejected('candidate or confirmation|bound worktree')
        journal.write_bytes(raw)
        record.write_bytes(draft + b' ')
        rejected('Local draft or authoring index changed')
        record.write_bytes(draft)
        fixtures.git(self.root, 'add', '--sparse', '--', name)
        alternate = self.fixture.work / 'alternate-index'
        with patch.dict(os.environ, {'GIT_INDEX_FILE': str(alternate)}):
            rejected('Git worktree or index points outside')
        rejected('Unsecured staged path')
        fixtures.git(self.root, 'restore', '--staged', '--', name)
        self.assertEqual(record.read_bytes(), draft)
        fixtures.git(self.root, 'update-ref', '--no-deref', 'HEAD', self.main, head)
        rejected('Job HEAD differs')
        fixtures.git(self.root, 'update-ref', '--no-deref', 'HEAD', head, self.main)

        work_ref = 'refs/heads/content/pw/' + job
        fixtures.git(self.remote, 'update-ref', work_ref, self.main, head)
        rejected('Remote work ref differs')
        fixtures.git(self.remote, 'update-ref', work_ref, head, self.main)
        claim_ref = 'refs/heads/' + pub.job_branch(job)
        fixtures.git(self.remote, 'update-ref', claim_ref, head)
        rejected('remote publication claim is active')
        fixtures.git(self.remote, 'update-ref', '-d', claim_ref, head)
        claim = state / pub.asset_journal_name(job)
        claim.write_bytes(b'{}')
        rejected('Private publication claim or asset journal remains')
        claim.unlink()

        assets = self.release['assets']
        self.assertTrue(assets)
        self.release['assets'] = assets[1:]
        rejected('missing a bound asset')
        self.release['assets'] = [*assets, {'id': 1000, 'name': 'original-starter', 'size': 0, 'state': 'starter'}]
        rejected('extra, incomplete or changed asset')
        self.release['assets'] = assets

        def move_ref_during_inventory(*args):
            count = inventory(*args)
            fixtures.git(self.remote, 'update-ref', work_ref, self.main, head)
            return count

        from tools import production_worktree_publish as follow
        inventory = follow.check_release_inventory
        with patch.object(follow, 'check_release_inventory', move_ref_during_inventory):
            rejected('Remote work ref differs')
        fixtures.git(self.remote, 'update-ref', work_ref, head, self.main)
        with writer(state.parent.parent / ('authoring-job-' + job + '.lock')):
            with patch.object(writer_wait, 'LIMIT', 0), self.assertRaises(writer_wait.BusyTimeout):
                pub.abort_publish(self.root, job, head)
        self.assertEqual(journal.read_bytes(), raw)
        self.assertEqual(record.read_bytes(), draft)

    def test_abort_unpublished_reads_past_a_full_release_asset_page(self):
        from tools.production_worktree_publish import check_release_inventory

        tag = 'work-prod-pz-current'
        refs = [{'asset': {'asset_id': i}, 'sha256': f'{i:064x}', 'bytes': 1} for i in range(1, 101)]
        assets = [{'id': ref['asset']['asset_id'], 'name': 'original-' + ref['sha256'], 'size': 1,
                   'state': 'uploaded', 'label': 'picross-original:' + tag} for ref in refs]
        extra = {'id': 101, 'name': 'original-starter', 'size': 0, 'state': 'starter'}
        published = {'assets': [{'file': ref} for ref in refs], 'target': None, 'rasters': []}
        with patch.object(pub, 'asset_api', side_effect=[assets, [extra]]) as read:
            with self.assertRaisesRegex(ValueError, 'extra, incomplete or changed asset'):
                check_release_inventory(None, 11, tag, published)
            self.assertEqual(read.call_args.args, (None, 'releases/11/assets?per_page=100&page=2'))
        with patch.object(pub, 'asset_api', side_effect=[assets, []]):
            self.assertEqual(check_release_inventory(None, 11, tag, published), 100)

    def test_claim_and_other_job_share_new_main_transfer(self):
        import random
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from tools import production_git_workspace as ws

        seed = self.root
        self.enterContext(patch.object(guard, 'REMOTE', Path(self.remote).as_uri()))
        paths, _ = self.managed()
        db = Path(paths['store'])
        job = 'pz-current'
        owner = dict(operation='retire', job=job, expected=self.main)
        release = dict(pub.work_refs.EXTERNAL_ASSETS.binding(), id=17)
        (seed / 'game/delta.bin').write_bytes(random.Random(1520).randbytes(262144))
        successor = fixtures.commit(seed, 'New Main after claim admission')
        self.assertEqual(guard.git(db, 'cat-file', '--batch-check', data=(successor + '\n').encode()).split()[-1], b'missing')
        first_fetch = Event()
        second_writer = Event()
        launch = subprocess.Popen
        publish = guard.publish
        ensure = ws.ensure_objects
        attempts = []

        transport = guard.git

        def observe_fetch(root, *args, **kwargs):
            if 'fetch' in args:
                attempts.append(root)
                first_fetch.set()
                if not second_writer.wait(30):
                    raise AssertionError('Publisher did not join the common object check')
            return transport(root, *args, **kwargs)

        def trace(command, *args, **kwargs):
            if 'fetch' in command:
                kwargs['env'] = dict(kwargs.get('env') or os.environ, GIT_TRACE_PACKFILE=str(self.area / 'delta.pack'))
            return launch(command, *args, **kwargs)

        def acquire(root, *tips):
            if root != db:
                second_writer.set()
                self.assertIn(successor, tips)
            return ensure(root, *tips)

        def advance(*args, **kwargs):
            fixtures.git(seed, 'push', self.remote, successor + ':refs/heads/main')
            other = pool.submit(ws.prepare, self.area, 'pz-other', self.tool, successor, None)
            if not first_fetch.wait(30):
                second_writer.set()
                other.result()
                self.fail('Other writer did not fetch')
            try:
                return publish(*args, **kwargs)
            finally:
                second_writer.set()
                prepared.append(other.result())

        prepared = []
        with (patch.object(guard, 'git', side_effect=observe_fetch),
              patch.object(guard, 'publish', side_effect=advance),
              patch.object(ws, 'ensure_objects', side_effect=acquire),
              patch.object(subprocess, 'Popen', side_effect=trace),
              ThreadPoolExecutor(1) as pool, ws.job_writer(db, job),
              self.assertRaisesRegex(guard.BasisAdvanced, 'after catalog acquisition')):
            with pub.production_writer(self.root, self.main, owner, release):
                self.fail('Stale writer admitted')
        self.assertEqual(len(attempts), 1)
        raw = (self.area / 'delta.pack').read_bytes()
        self.assertTrue(raw.startswith(b'PACK'))
        self.assertTrue(262144 < len(raw) < 300000)
        print('Shared claim delta bytes', len(raw), flush=True)
        other = Path(prepared[0]['job'])
        self.assertEqual(ws.read_binding(other)['store'], str(db))
        self.assertNotEqual(ws.gitdir(other), ws.gitdir(self.root))
        self.assertNotIn('?', fixtures.git(db, 'rev-list', '--objects', '--missing=print', successor))
        self.assertEqual(fixtures.git(self.root, 'rev-parse', 'HEAD'), self.main)
        self.assertEqual(fixtures.git(other, 'rev-parse', 'HEAD'), successor)
        self.assertIsNone(guard.remote_head(self.root, 'refs/heads/' + pub.job_branch(job)))
        self.assertFalse((ws.gitdir(self.root) / pub.job_claim_file(job)).exists())

    def test_shared_store_concurrent_jobs_and_incremental_fetch(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from tools import production_git_workspace as ws
        from tools.puzzle_production.authoring_builder import BuildError

        root = self.fixture.work
        _, db = ws.store_for(root, pub.REPO)
        other = root / 'different'
        other.mkdir()
        self.assertNotEqual(ws.store_for(other, pub.REPO)[1], db)
        barrier = Barrier(2)

        def prepare(job):
            with ws.job_writer(db, job, wait=False):
                barrier.wait(timeout=20)
                ws.ensure_objects(db, self.main)

        with ThreadPoolExecutor(2) as pool, patch.object(guard, 'git', wraps=guard.git) as calls:
            list(pool.map(prepare, ('pz-current', 'pz-other')))
            with ws.job_writer(db, 'pz-current'), self.assertRaises(BuildError):
                pool.submit(prepare, 'pz-current').result()
            ws.ensure_objects(db, self.main)
            self.assertEqual(sum('fetch' in c.args for c in calls.call_args_list), 1)
            (self.root / 'game/delta.txt').write_text('delta', encoding='ascii')
            new = fixtures.commit(self.root, 'small successor')
            fixtures.git(self.root, 'push', self.remote, new + ':refs/heads/main')
            calls.reset_mock()
            ws.ensure_objects(db, new, self.main)
            ws.ensure_objects(db, new)
            fetch, = [c.args for c in calls.call_args_list if 'fetch' in c.args]
            self.assertEqual(fetch[fetch.index(self.remote) + 1:], (new,))
        (db / 'objects/info/alternates').write_text(str(other), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'independent full'):
            ws.store_for(root, pub.REPO)
        with patch.dict(os.environ, GIT_OBJECT_DIRECTORY=str(other)):
            with self.assertRaisesRegex(ValueError, 'overrides'):
                ws.store_for(root, pub.REPO)

    def test_missing_blob_behind_present_commit_requires_bound_fetch(self):
        paths, _ = self.managed()
        db = Path(paths['store'])
        name = 'game/art/unused/unselected.bin'
        oid = fixtures.git(db, 'rev-parse', self.main + ':' + name)
        # Repack the isolated fixture as loose objects in a fresh bare store.
        target = self.area / 'closure.git'
        fixtures.git(db, 'init', '--bare', str(target))
        fixtures.git(target, '-c', 'fetch.unpackLimit=10000', 'fetch', str(db), self.main)
        fixtures.git(target, 'config', 'fetch.unpackLimit', '10000')
        blob = target / 'objects' / oid[:2] / oid[2:]
        self.assertTrue(blob.is_file())
        parent = fixtures.git(db, 'rev-parse', self.main + '^')
        anchor = pub.workspace.CLOSURE_ANCHOR
        ensure = pub.workspace.ensure_objects
        real = guard.git

        def fetched(calls):
            return [c.args for c in calls.call_args_list if 'fetch' in c.args]

        def omitted(*args, **kwargs):
            return b'' if 'fetch' in args else real(*args, **kwargs)
        # The blob first appears in main, beyond the parent's verified closure.
        blob.rename(target / 'omitted-blob')
        with patch.object(guard, 'git', wraps=guard.git) as calls:
            ensure(target, parent)
            self.assertEqual(fetched(calls), [])
            self.assertEqual(fixtures.git(target, 'rev-parse', anchor), parent)
            self.assertEqual(fixtures.git(target, 'cat-file', '-t', self.main), 'commit')
            with patch.object(guard, 'git', side_effect=omitted):
                with self.assertRaisesRegex(ValueError, 'Incomplete writer object closure'):
                    ensure(target, self.main)
            self.assertEqual(fixtures.git(target, 'rev-parse', anchor), parent)
            ensure(target, self.main)
            self.assertTrue(any(oid in args for args in fetched(calls)))
            self.assertEqual(fixtures.git(target, 'cat-file', '-s', oid), '8192')
            self.assertEqual(fixtures.git(target, 'rev-parse', anchor), self.main)
            calls.reset_mock()
            ensure(target, self.main, parent)
            self.assertEqual(fetched(calls), [])
        # A dangling anchor never hides a gap: the full closure is walked again.
        blob.rename(target / 'omitted-again')
        (target / anchor).write_text('f' * 40 + '\n', encoding='ascii')
        with patch.object(guard, 'git', wraps=guard.git) as calls:
            ensure(target, self.main)
            self.assertTrue(any(oid in args for args in fetched(calls)))
        self.assertEqual(fixtures.git(target, 'rev-parse', anchor), self.main)

    def test_shared_sparse_job_publish_recovery_and_completion(self):
        from tools import production_git_workspace as space, production_worktree_publish as follow
        from tools.puzzle_production import catalog_integration as integration, target_adapter
        from tools.production_workspace import projector
        paths, open_job = self.managed()
        job = 'pz-current'
        branch = 'refs/heads/content/pw/' + job
        f = self.fixture
        other = space.prepare(self.area, 'pz-second', self.tool, self.main, None)
        self.assertNotEqual(paths['job'], other['job'])
        for root in (paths['job'], other['job'], paths['tools']):
            self.assertEqual(space.git_root(Path(root)), Path(paths['store']))
            self.assertFalse((Path(root) / 'game/art/unused/unselected.bin').exists())
        self.assertTrue((Path(paths['tools']) / 'tools/version.py').is_file())
        self.assertTrue((Path(paths['tools']) / 'docs/production/PAIRED_LINES.md').is_file())
        self.assertEqual(fixtures.git(self.root, 'rev-parse', 'origin/main'), self.main)
        self.assertFalse((self.root / 'tools/version.py').exists())
        second_root = Path(other['job'])
        brief = deepcopy(f.job)
        brief.update(puzzle_id='pz-second', title='Independent second job')
        current.build({'format': current.REQUEST, 'record': brief, 'expected': None, 'files': []}, f.sources, second_root)
        other_head = pub.push_job(second_root, 'pz-second', None)
        pub.resume(second_root, 'pz-second', other_head)
        self.assertFalse((self.root / current.path('pz-second')).exists())
        self.assertEqual(pub.finish(second_root, 'pz-second', other_head, confirmed=True), 'closed')
        f.publish()
        self.assertEqual(open_job(), paths)
        def cli(action, expected):
            with (patch.object(sys, 'argv', ['work_publish', action, job, '--workspace', str(self.root),
                                             '--expected', expected]),
                  patch('sys.stdout', new_callable=StringIO) as output):
                pub.main()
                return output.getvalue().splitlines()[-1]

        first = cli('publish', 'new')
        self.assertEqual(fixtures.git(self.root, 'rev-parse', 'HEAD'), first)
        self.assertEqual(pub.push_job(self.root, job, None), first)
        cli('resume', first)
        f.assert_budget_increase()
        f.approved()
        with self.assertRaisesRegex(ValueError, 'Unpublished local draft'):
            pub.finish(self.root, job, first, confirmed=True)
        before = deepcopy(f.job['decisions'])
        real_publish = guard.publish
        def lost_response(root, ref, head, expected, **kwargs):
            result = real_publish(root, ref, head, expected, **kwargs)
            if ref == 'content/pw/' + job:
                raise ConnectionError('lost confirmed ref response')
            return result
        with patch.object(guard, 'publish', lost_response), self.assertRaises(ConnectionError):
            pub.push_job(self.root, job, first)
        second = guard.remote_head(self.root, branch)
        self.assertNotEqual(second, first)
        self.assertEqual(fixtures.git(self.root, 'rev-parse', 'HEAD'), first)
        def interrupt(step):
            if step == 'readback':
                raise InterruptedError('confirmed')
        with patch.object(follow, 'checkpoint', interrupt), self.assertRaises(InterruptedError):
            open_job(second, originals=True)

        # A new OS process dies at each local write boundary. Its pending state
        # and detached HEAD/index survive and the public publisher finishes it.
        program = """import os, sys
from pathlib import Path
from tools import production_worktree_publish as follow
root, job, parent, base, target, boundary = sys.argv[1:]
op = follow.Publication(Path(root), job, parent, base, target)
follow.checkpoint = lambda step: os._exit(73) if step == boundary else None
op.finish(target)
"""
        for boundary in ('head', 'index', 'record', 'authoring-index'):
            child = subprocess.run([sys.executable, '-B', '-c', program, str(self.root), job, first,
                                    self.main, second, boundary], cwd=Path(__file__).resolve().parents[1])
            self.assertEqual(child.returncode, 73, boundary)
        self.assertEqual(pub.push_job(self.root, job, first), second)
        generation = deepcopy(self.assets)
        self.assertEqual(open_job(second, originals=True)['job'], str(self.root))
        local = json.loads((self.root/current.path(job)).read_bytes())
        self.assertEqual(local['decisions'], before)
        self.assertEqual(self.assets, generation)
        output = f.work / 'final'
        current.prepare(self.root, current.path(job), output)
        export = f.work / 'export'
        target_adapter.export(output, export)
        product_branch = 'content/synthetic-product'
        product = Path(open_job(second, integration=product_branch)['integration'])
        patterns = space.sparse_path(product)
        before_patterns = patterns.read_bytes()
        self.assertFalse((product / integration.TEST_CATALOG[0]).exists())
        self.assertEqual(space.git_root(product), space.git_root(self.root))
        # Occupation is checked against Git even when the path is invisible.
        collision = f.work / 'occupied-product'
        fixtures.git(product, 'worktree', 'add', '--detach', '--no-checkout', str(collision), self.main)
        fixtures.git(collision, 'sparse-checkout', 'set', '--no-cone', '/content/', '/game/data/registry.json',
                     '/game/data/background-capability.json')
        fixtures.git(collision, 'read-tree', '-mu', 'HEAD')
        hidden = 'game/data/content/pz-current.json'
        oid = subprocess.check_output(['git', '-C', str(collision), 'hash-object', '-w', '--stdin'], input=b'occupied').strip().decode()
        fixtures.git(collision, 'update-index', '--add', '--cacheinfo', '100644', oid, hidden)
        fixtures.git(collision, 'commit', '-qm', 'occupied sparse product')
        self.assertFalse((collision / hidden).exists())
        for apply in (False, True):
            with self.assertRaisesRegex(ValueError, 'Occupied sparse'):
                integration.integrate(export, collision, apply=apply)
        plan = integration.integrate(export, product)
        self.assertFalse(space.changes(product))
        with self.assertRaisesRegex(RuntimeError, 'interruption'):
            integration.integrate(export, product, apply=True, fail_step=2)
        from tools.puzzle_production import current_registration
        self.assertEqual(current_registration.recover(product)['status'], 'rolled-back')
        registered = integration.integrate(export, product, apply=True)
        self.assertEqual(registered['status'], 'registered')
        names = [r['path'] for r in plan['changes']]
        fixtures.git(product, 'add', '--sparse', '--', *names)
        fixtures.git(product, 'commit', '-qm', 'selected synthetic product')
        commit = fixtures.git(product, 'rev-parse', 'HEAD')
        self.assertEqual(set(fixtures.git(product, 'diff', '--name-only', self.main, commit).splitlines()), set(names))
        self.assertEqual(guard.publish(product, product_branch, commit, None), commit)
        self.assertEqual(patterns.read_bytes(), before_patterns)
        self.assertFalse(space.changes(product))
        target = product / hidden
        before = target.read_bytes()
        self.assertNotIn(('/' + hidden).encode(), before_patterns.splitlines())

        # Git status can hide an edited path that is marked assume-unchanged.
        fixtures.git(product, 'update-index', '--assume-unchanged', '--', hidden)
        target.write_bytes(b'foreign replacement')
        self.assertFalse(space.changes(product))
        with self.assertRaisesRegex(ValueError, 'Occupied sparse extension'):
            open_job(second, integration=product_branch, integration_head=commit)
        self.assertEqual(target.read_bytes(), b'foreign replacement')
        self.assertEqual(patterns.read_bytes(), before_patterns)
        target.write_bytes(before)
        fixtures.git(product, 'update-index', '--no-assume-unchanged', '--', hidden)
        timestamps = {name: (product / name).stat().st_mtime_ns for name in names}

        (product / 'foreign.txt').write_bytes(b'keep this untracked file')
        with self.assertRaisesRegex(ValueError, 'Unexpected files'):
            open_job(second, integration=product_branch, integration_head=commit)
        (product / 'foreign.txt').unlink()
        reopened = open_job(second, integration=product_branch, integration_head=commit)
        self.assertEqual(Path(reopened['integration']), product)
        self.assertIn(('/' + hidden).encode(), patterns.read_bytes().splitlines())
        self.assertEqual({name: (product / name).stat().st_mtime_ns for name in names}, timestamps)
        self.assertEqual(fixtures.git(product, 'rev-parse', 'HEAD'), commit)
        self.assertEqual(guard.remote_head(product, 'refs/heads/' + product_branch), commit)
        self.assertFalse(space.changes(product))
        self.assertEqual(integration.integrate(export, product)['status'], 'no-op')
        projector.complete(self.root, current.path(job), commit, current_input=export)
        completed = pub.push_job(self.root, job, second)
        fixtures.git(product, 'push', self.remote, commit + ':refs/heads/main')
        self.assertEqual(pub.finish(self.root, job, completed), 'closed')
        self.assertEqual(pub.finish(self.root, job, completed), 'no-op')

    def test_local_resume_finishes_owned_asset_cleanup_after_ref_push(self):
        from tools import production_git_workspace as space, production_worktree_publish as follow

        paths, open_job = self.managed()
        f = self.fixture
        job = 'pz-current'
        branch = 'content/pw/' + job
        ref = 'refs/heads/' + branch
        tag = 'work-prod-' + job
        lock = 'refs/heads/' + pub.release_catalog.LOCK_BRANCH
        state = space.gitdir(self.root)
        journal = state / follow.JOURNAL
        receipt = state / follow.RECEIPT
        real_publish = guard.publish

        # An earlier interrupted upload left an owned release before the first work ref.
        self.api('releases', 'POST', {'tag_name': tag, 'target_commitish': self.main,
                 'body': 'Picross production job ' + job, 'draft': False, 'prerelease': True, 'make_latest': 'false'})
        foreign_bytes = b'foreign original'
        self.upload(tag, 'original-' + sha256(foreign_bytes).hexdigest(), foreign_bytes)
        foreign = self.next_id
        self.release['assets'][-1]['label'] = 'External owner'
        f.job.update(state='reveal_review', assets=[f.asset('reveal-a', 'reveal')])
        f.publish()

        def interrupt_after_push(root, name, head, expected, **kwargs):
            actual = real_publish(root, name, head, expected, **kwargs)
            if name == branch:
                raise ConnectionError('interrupted after work ref push')
            return actual

        previous = retained_id = None
        for payload in (b'abandoned first upload', b'abandoned later upload'):
            self.upload(tag, 'original-' + sha256(payload).hexdigest(), payload)
            orphan = self.next_id
            with patch.object(guard, 'publish', interrupt_after_push), self.assertRaisesRegex(
                    ConnectionError, 'interrupted after work ref push'):
                pub.push_job(self.root, job, previous)

            target = guard.remote_head(self.root, ref)
            self.assertNotEqual(target, previous)
            record = pub.bound_record(pub.remote_record(target, job), job)
            retained, = current.references(record)
            asset_id = retained['asset']['asset_id']
            if retained_id is not None:
                self.assertEqual(asset_id, retained_id)
            retained_bytes = self.assets[asset_id]
            pending = journal.read_bytes()
            self.assertFalse(json.loads(pending)['confirmed'])
            head_before = previous or self.main
            index_before = space.git(self.root, 'write-tree')
            self.assertEqual(space.git(self.root, 'rev-parse', 'HEAD'), head_before)
            draft = (self.root / current.path(job)).read_bytes()
            previous_receipt = receipt.read_bytes() if receipt.exists() else None

            def deny_delete(path, method='GET', value=None):
                if method == 'DELETE' and path == f'releases/assets/{orphan}':
                    nonce = guard.remote_head(self.root, lock)
                    claim = json.loads((state / 'work-production-catalog-owner').read_bytes())
                    self.assertIsNotNone(nonce)
                    self.assertEqual(nonce, claim['nonce'])
                    job_nonce = guard.remote_head(self.root, 'refs/heads/' + pub.job_branch(job))
                    self.assertIsNotNone(job_nonce)
                    self.assertEqual(claim['owner'], {'operation': 'publish', 'job': job,
                                                      'expected': previous, 'draft': current.io.checksum(draft),
                                                      'job_nonce': job_nonce})
                    raise github_rest.Failure('access', 'synthetic deletion denied', 403)
                return self.api(path, method, value)

            with (patch.object(pub, 'upload', side_effect=AssertionError('unexpected reupload')),
                  patch.object(guard, 'publish', wraps=real_publish) as pushes):
                with patch.object(pub, 'api', side_effect=deny_delete), self.assertRaises(github_rest.Failure) as denied:
                    open_job(target, originals=True)
                self.assertIn(f'Confirmed work commit {target}; asset cleanup open for [{orphan}]', str(denied.exception))
                self.assertEqual((denied.exception.kind, denied.exception.status), ('access', 403))
                self.assertEqual(journal.read_bytes(), pending)
                self.assertEqual(receipt.read_bytes() if receipt.exists() else None, previous_receipt)
                self.assertEqual(space.git(self.root, 'rev-parse', 'HEAD'), head_before)
                self.assertEqual(space.git(self.root, 'write-tree'), index_before)
                self.assertEqual((self.root / current.path(job)).read_bytes(), draft)
                self.assertEqual(self.assets, {orphan: payload, foreign: foreign_bytes, asset_id: retained_bytes})

                self.assertEqual(open_job(target, originals=True), paths | {'data_commit': target})
                self.assertEqual(open_job(target, originals=True)['data_commit'], target)
                self.assertNotIn(branch, [call.args[1] for call in pushes.call_args_list])

            self.assertEqual(guard.remote_head(self.root, ref), target)
            self.assertIsNone(guard.remote_head(self.root, lock))
            self.assertEqual(space.git(self.root, 'rev-parse', 'HEAD'), target)
            self.assertEqual(space.git(self.root, 'write-tree'), space.git(self.root, 'rev-parse', target + '^{tree}'))
            self.assertEqual(self.assets, {foreign: foreign_bytes, asset_id: retained_bytes})
            self.assertEqual(current.io.file_hash(self.root, retained['file'], retained['bytes']), retained['sha256'])
            self.assertFalse(journal.exists())
            saved = json.loads(receipt.read_bytes())
            self.assertEqual((saved['target'], saved['confirmed']), (target, True))
            if previous is None:
                f.job = json.loads((self.root / current.path(job)).read_bytes())
                f.job['brief'] += ' Synthetic successor.'
                f.publish()
            previous, retained_id = target, asset_id

    def test_external_successors_resume_in_the_same_worktree(self):
        from tools import production_git_workspace as space, production_worktree_resume as resume
        from tools.puzzle_production.authoring_builder import writer

        paths, open_job = self.managed()
        f = self.fixture
        job = 'pz-current'
        name = current.path(job)
        record_path = self.root / name
        branch = 'refs/heads/content/pw/' + job
        f.publish()
        first = pub.push_job(self.root, job, None)
        first_bytes = record_path.read_bytes()
        first_tree = space.git(self.root, 'write-tree')
        first_patterns = space.sparse_path(self.root).read_bytes()
        other_area = f.work / 'external writer'
        other_area.mkdir()
        other = space.prepare(other_area, job, self.tool, self.main, first, originals=True)
        self.assertNotEqual(paths['store'], other['store'])
        f.root = Path(other['job'])
        self.enterContext(patch.object(pub, 'remote_record', side_effect=lambda oid, job: GitSource(Path(self.remote)).read(oid, current.path(job))))
        fixtures.git(other['store'], 'config', 'user.name', 'External writer')
        fixtures.git(other['store'], 'config', 'user.email', 'external@example.invalid')
        f.job = json.loads((f.root / name).read_bytes())
        heads = []
        build = f.publish

        def advance():
            result = build()
            heads.append(pub.push_job(f.root, job, heads[-1] if heads else first))
            pub.resume(f.root, job, heads[-1])
            return result

        f.publish = advance
        f.raster_ready()
        expected = heads[-1]
        self.assertGreater(len(heads), 1)
        published = pub.remote_record(expected, job)
        published_record = json.loads(published)

        def unchanged(local):
            self.assertEqual(record_path.read_bytes(), local)
            self.assertEqual(space.git(self.root, 'rev-parse', 'HEAD'), first)
            self.assertEqual(space.git(self.root, 'write-tree'), first_tree)
            self.assertEqual(space.sparse_path(self.root).read_bytes(), first_patterns)

        draft = pub.local_record(json.loads(first_bytes))
        changed = current.encoded({**draft, 'brief': draft['brief'] + ' Unpublished decision.'})
        record_path.write_bytes(changed)
        with self.assertRaisesRegex(ValueError, 'Unsecured local record'):
            open_job(expected, originals=True)
        unchanged(changed)
        record_path.write_bytes(first_bytes)

        foreign = self.root / 'foreign.txt'
        foreign.write_bytes(b'unpublished')
        with self.assertRaisesRegex(ValueError, 'Unsecured local path foreign.txt'):
            open_job(expected, originals=True)
        fixtures.git(self.root, 'add', '--sparse', 'foreign.txt')
        with self.assertRaisesRegex(ValueError, 'Unsecured staged path foreign.txt'):
            open_job(expected, originals=True)
        self.assertEqual(fixtures.git(self.root, 'show', ':foreign.txt'), 'unpublished')
        fixtures.git(self.root, 'rm', '--sparse', '--cached', 'foreign.txt')
        self.assertEqual(foreign.read_bytes(), b'unpublished')
        foreign.unlink()
        ignored = record_path.parent.parent / 'unknown.png'
        ignored.write_bytes(b'unknown ignored original')
        with self.assertRaisesRegex(ValueError, 'Unsecured local path .*unknown.png'):
            open_job(expected, originals=True)
        self.assertEqual(ignored.read_bytes(), b'unknown ignored original')
        ignored.unlink()

        with writer(Path(paths['store']) / 'authoring-job-pz-current.lock'):
            with patch.object(writer_wait, 'LIMIT', 0), self.assertRaises(writer_wait.BusyTimeout):
                open_job(expected, originals=True)
        pinned_release = deepcopy(self.release)
        self.release['target_commitish'] = expected
        try:
            with self.assertRaisesRegex(ValueError, 'Unexpected work release generation'):
                open_job(expected, originals=True)
        finally:
            self.release = pinned_release
        unchanged(first_bytes)

        # The old local record is the same published draft in transport-free form,
        # prepared before the other Store continued.
        local = (json.dumps(draft, indent=2) + '\n').encode()
        record_path.write_bytes(local)

        def move_ref(step):
            if step == 'journal':
                fixtures.git(self.remote, 'update-ref', branch, first, expected)
        with patch.object(resume, 'checkpoint', move_ref), self.assertRaisesRegex(ValueError, 'work ref changed'):
            open_job(expected, originals=True)
        unchanged(local)
        fixtures.git(self.remote, 'update-ref', branch, expected, first)

        journal = space.gitdir(self.root) / resume.JOURNAL
        for boundary in ('head', 'index', 'record', 'originals', 'profile'):
            def interrupt(step):
                if step == boundary:
                    raise InterruptedError(boundary)
            with patch.object(resume, 'checkpoint', interrupt), self.assertRaisesRegex(InterruptedError, boundary):
                open_job(expected, originals=True)
            self.assertTrue(journal.is_file())

        before_assets = deepcopy(self.assets)
        result = open_job(expected, originals=True)
        self.assertEqual(result['job'], paths['job'])
        self.assertEqual(result['store'], paths['store'])
        self.assertEqual(space.git(self.root, 'rev-parse', 'HEAD'), expected)
        self.assertEqual(space.git(self.root, 'write-tree'), space.git(self.root, 'rev-parse', expected + '^{tree}'))
        self.assertEqual(record_path.read_bytes(), current.encoded(pub.local_record(published_record)))
        for ref in current.references(published_record):
            self.assertEqual(current.io.file_hash(self.root, ref['file'], ref['bytes']), ref['sha256'])
        self.assertFalse(journal.exists())
        self.assertFalse((self.root / 'game/art/unused/unselected.bin').exists())
        self.assertEqual(open_job(expected, originals=True), result)
        self.assertEqual(self.assets, before_assets)
        self.assertEqual(space.git(Path(other['job']), 'rev-parse', 'HEAD'), expected)

        f.root = self.root
        f.publish = build
        f.job = json.loads(record_path.read_bytes())
        f.job['selected']['raster'] = 'raster-a'
        fixtures.decide(f.job, 'raster')
        f.job['state'] = 'background_review'
        f.publish()
        picked = pub.push_job(self.root, job, expected)
        open_job(picked, originals=True)
        f.job = json.loads(record_path.read_bytes())
        f.job['selected']['background'] = 'none'
        fixtures.decide(f.job, 'background')
        f.job['state'] = 'content_ready'
        f.publish()
        following = pub.push_job(self.root, job, picked)
        confirmed = json.loads(pub.remote_record(following, job))
        self.assertEqual(guard.remote_head(self.root, branch), following)
        self.assertEqual(confirmed['state'], 'content_ready')
        self.assertEqual(confirmed['selected']['raster'], 'raster-a')
        self.assertEqual(confirmed['selected']['background'], 'none')
        self.assertEqual(confirmed['decisions'][:len(published_record['decisions'])], published_record['decisions'])
        self.assertEqual(confirmed['budgets'], published_record['budgets'])
        self.assertEqual(self.assets, before_assets)

    def test_test_only_input_requires_bound_synthetic_catalog(self):
        from tests.puzzle_production.current_fixtures import fingerprints
        from tools.puzzle_production.catalog_integration import TEST_CATALOG
        _, open_job = self.managed(test_catalog=False)
        product = Path(open_job(integration='content/distinct-product')['integration'])
        tool_checkout = Path(__file__).resolve().parents[1]
        self.assertNotEqual(product, tool_checkout)
        name, marker = TEST_CATALOG
        for copied_marker in (False, True):
            if copied_marker:
                (product / name).write_bytes(marker)
            before = fingerprints(product)
            for command in ('plan', 'register'):
                with self.subTest(command=command, copied_marker=copied_marker):
                    result = subprocess.run(
                        [sys.executable, '-B', '-m', 'tools.puzzle_production.target_adapter', command,
                         '--input', str(self.fixture.input), '--checkout', str(product)],
                        cwd=tool_checkout, capture_output=True, check=False, timeout=60)
                    self.assertEqual(result.returncode, 2, result.stderr.decode())
                    self.assertIn('Test-only input cannot enter product catalog', json.loads(result.stdout)['error'])
                    self.assertEqual(fingerprints(product), before)

    def test_workspace_conflicts_and_sparse_namespace(self):
        from tools import production_git_workspace as space
        from tools.puzzle_production.current_registration import Snapshot
        paths, open_job = self.managed()
        with self.assertRaises(ValueError):
            space.prepare(self.area, 'pz-current', self.tool, self.main, None, repository='foreign/repo')
        occupied = self.area / 'foreign'
        occupied.mkdir()
        (occupied / 'picross-production').mkdir()
        with self.assertRaises(ValueError):
            space.store_for(occupied, space.REPO)
        from tools.puzzle_production.authoring_builder import writer
        lock = Path(paths['store']) / 'authoring-job-pz-current.lock'
        with writer(lock):
            code = """import sys
from pathlib import Path
from tools.puzzle_production.authoring_builder import writer, BuildError
try:
    with writer(Path(sys.argv[1])):
        sys.exit(1)
except BuildError:
    sys.exit(0)
"""
            child = subprocess.run([sys.executable, '-B', '-c', code, str(lock)],
                                   cwd=Path(__file__).resolve().parents[1])
            self.assertEqual(child.returncode, 0)
            with patch.object(writer_wait, 'LIMIT', 0), self.assertRaises(writer_wait.BusyTimeout):
                open_job()
        # Both lost responses are resolved against the exact original nonce.
        owner = {'operation': 'retire', 'job': 'pz-current', 'expected': self.main}
        real_publish, real_delete = guard.publish, pub.delete_ref
        ref = 'refs/heads/' + pub.release_catalog.LOCK_BRANCH
        def lost_lease(*args, **kwargs):
            real_publish(*args, **kwargs)
            raise ConnectionError('lost lease response')
        def lost_release(*args):
            real_delete(*args)
            raise ConnectionError('lost release response')
        with patch.object(guard, 'publish', lost_lease), patch.object(pub, 'delete_ref', lost_release):
            with pub.catalog_writer(self.root, self.main, owner=owner):
                claim = pub.catalog_claim(pub.workspace.gitdir(self.root), owner)
                self.assertEqual(claim['state'], 'acquired')
                self.assertEqual(guard.remote_head(self.root, ref), claim['nonce'])
                with self.assertRaisesRegex(ValueError, 'Different operation owns'):
                    pub.check_catalog_owner(self.root, {**owner, 'operation': 'publish'})
        self.assertIsNone(guard.remote_head(self.root, ref))
        self.assertIsNone(pub.catalog_claim(pub.workspace.gitdir(self.root), owner))
        foreign = self.root / 'unknown'
        foreign.write_bytes(b'preserve')
        with self.assertRaisesRegex(ValueError, 'Unknown staged'):
            open_job()
        fixtures.git(self.root, 'add', '--sparse', 'unknown')
        with self.assertRaisesRegex(ValueError, 'Unknown staged'):
            open_job()
        self.assertEqual(foreign.read_bytes(), b'preserve')
        product = Path(paths['store']).parent / 'collision-test'
        fixtures.git(self.root, 'worktree', 'add', '--detach', '--no-checkout', str(product), self.main)
        fixtures.git(product, 'sparse-checkout', 'set', '--no-cone', '/content/', '/game/data/')
        fixtures.git(product, 'read-tree', '-mu', 'HEAD')
        snapshot = Snapshot(product, 'pz-current')
        for name in ('game/art/unused/unselected.bin', 'game/ART/unused/new', 'game/art/unused/unselected.bin/child',
                     'game/art/unused'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Occupied'):
                snapshot.read(name, missing=True)
        self.assertIsNone(snapshot.read('game/art/unused/new.png', missing=True))
        fixtures.git(product, 'add', '--sparse', '-f', '--', 'content/categories.json')
        (product / 'content/categories.json').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            snapshot.recheck()
        if os.name == 'nt':
            with self.assertRaisesRegex(ValueError, 'case collision|Foreign production workspace'):
                space.store_for(self.area.with_name(self.area.name.upper()), space.REPO)
            link = self.area / 'junction'
            subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(occupied)], check=True, capture_output=True)
            with self.assertRaisesRegex(ValueError, 'reparse'):
                space.store_for(link, space.REPO)
            link.rmdir()

    def read_record(self, commit, job):
        return GitSource(self.root).read(commit, current.path(job))

    def api(self,path,method='GET',value=None):
        self.api_calls.append((path, method))
        if path == '':
            return self.repository
        if path == 'git/ref/heads/main':
            return {'ref': 'refs/heads/main',
                    'object': {'type': 'commit', 'sha': guard.remote_head(self.root, 'refs/heads/main')}}
        if path.startswith('git/commits/'):
            oid = path.rsplit('/', 1)[1]
            parents = fixtures.git(self.remote, 'show', '-s', '--format=%P', oid).split()
            return {'sha': oid, 'parents': [{'sha': parent} for parent in parents]}
        if path == 'immutable-releases':
            if isinstance(self.immutability, Exception):
                raise self.immutability
            return self.immutability
        if path == 'actions/permissions':
            result = getattr(self, 'settings_access', None)
            if isinstance(result, Exception):
                raise result
            return result
        if path.startswith('releases?'):
            return [deepcopy(self.release)] if self.release else []
        if path.startswith('releases/11/assets?') and method == 'GET':
            page = int(path.rsplit('=', 1)[1])
            return deepcopy(self.release['assets'][100*(page-1):100*page])
        if path == 'releases' and method == 'POST':
            self.assertEqual(value['make_latest'],'false')
            fixtures.git(self.remote,'update-ref','refs/tags/' + value['tag_name'],value['target_commitish'])
            self.release = {**value,'id':11,'immutable':False,'assets':[]}
        if path.startswith('releases/assets/') and method == 'DELETE':
            id_ = int(path.rsplit('/',1)[1])
            self.release['assets'] = [a for a in self.release['assets'] if a['id'] != id_]
            del self.assets[id_]
        if path == 'releases/11' and method == 'DELETE':
            self.release = None
            self.assets.clear()
        return deepcopy(self.release)

    def publisher_upload(self, release_id, tag, name, data):
        self.assertEqual(release_id, self.release['id'])
        self.upload(tag, name, data)

    def upload(self,tag,name,data):
        self.assertEqual(tag, self.release['tag_name'])
        self.next_id += 1
        self.release['assets'].append({'id':self.next_id,'name':name,'size':len(data),'state':'uploaded','label':'picross-original:'+tag})
        self.assets[self.next_id] = data

    def get(self,path,limit,*,binary=False):
        if binary:
            leaf = path.rsplit('/', 1)[1]
            row = next(a for a in self.release['assets'] if leaf in (a['name'], str(a['id'])))
            return self.assets[row['id']]
        return json.dumps(self.release).encode()

    def record(self,commit):
        source=GitSource(self.root)
        raw=source.read(commit,current.path('pz-current'))
        return source,raw,json.loads(raw)

    def test_publish_rechecks_own_sources_after_catalog_wait(self):
        job = 'pz-current'
        self.fixture.approved()
        first = pub.push_job(self.root, job, None)
        self.fixture.job['title'] = 'Second decision'
        fixtures.decide(self.fixture.job, 'final')
        fixtures.decide(self.fixture.job, 'integration')
        self.fixture.publish()
        record = self.root / current.path(job)
        draft = record.read_bytes()
        generation = deepcopy(self.release)
        lock = 'refs/heads/' + pub.release_catalog.LOCK_BRANCH
        work = 'refs/heads/content/pw/' + job
        tag = 'refs/tags/work-prod-' + job
        def update(ref, target, expected):
            fixtures.git(self.remote, 'update-ref', ref, target, expected)
        cases = {
            'main': (lambda: update('refs/heads/main', first, self.main), 'Main changed'),
            'work': (lambda: update(work, self.main, first), 'Work ref changed'),
            'record': (lambda: record.write_bytes(draft + b' '), 'Local draft changed'),
            'tag': (lambda: update(tag, first, generation['target_commitish']), 'anchor|generation'),
            'release': (lambda: self.release.update(id=12), 'generation'),
            'assets': (lambda: self.upload(generation['tag_name'], 'foreign', b'unrelated'), 'assets changed'),
        }
        for name, (change, error) in cases.items():
            with self.subTest(name=name):
                update(lock, self.main, '0' * 40)
                def change_and_release(_):
                    change()
                    fixtures.git(self.remote, 'update-ref', '-d', lock, self.main)
                with (patch.object(writer_wait, 'sleep', side_effect=change_and_release) as wait,
                      patch.object(pub, 'upload', side_effect=AssertionError('unexpected upload')),
                      self.assertRaisesRegex(ValueError, error)):
                    pub.push_job(self.root, job, first)
                wait.assert_called_once()
                self.assertIsNone(guard.remote_head(self.root, lock))
                self.assertFalse((pub.workspace.gitdir(self.root) / pub.CATALOG_OWNER).exists())
                self.assertEqual(guard.remote_head(self.root, work), self.main if name == 'work' else first)
                if name == 'main':
                    update('refs/heads/main', self.main, first)
                elif name == 'work':
                    update(work, first, self.main)
                elif name == 'tag':
                    update(tag, generation['target_commitish'], first)
                record.write_bytes(draft)
                self.release = deepcopy(generation)

    def test_upload_readback_conflict_resume_selection_and_retirement(self):
        f=self.fixture
        f.approved()
        publish=lambda expected: pub.push_job(self.root,'pz-current',expected)
        real_upload=self.publisher_upload
        def interrupted(*args):
            real_upload(*args)
            raise ConnectionError('lost upload response')
        plan = pub.preflight(self.root, 'publish', 'pz-current', None)
        self.assertEqual(plan['release_state'], 'disabled')
        self.assertIsNone(self.release)
        with patch.object(pub,'upload',interrupted), self.assertRaises(ConnectionError):
            publish(None)
        self.assertIsNone(guard.remote_head(self.root,'refs/heads/content/pw/pz-current'))
        first=publish(None)
        self.assertEqual(publish(None),first)
        source,raw,record=self.record(first)
        self.assertTrue(all('asset' in r for r in current.references(record)))
        projection=current.projection(record,raw)
        self.assertEqual(presentation.inspect(source,first,projection)['state'],'editorially_approved')
        view=projection['assets'][0]['location']
        original=presentation.asset_bytes(source,first,view)
        self.assertEqual(original, f.payload['reveal-b.png'])
        names=fixtures.git(self.root,'diff','--name-only',self.main,first).splitlines()
        self.assertEqual(set(names),{current.INDEX,current.path('pz-current')})
        f.job['title']='New choice'
        fixtures.decide(f.job,'final')
        fixtures.decide(f.job,'integration')
        f.publish()
        with self.assertRaises(ValueError):
            publish(None)
        self.immutability = github_rest.Failure('access', 'no Administration read', 403)
        self.api_calls.clear()
        second=publish(first)
        self.assertNotIn(('immutable-releases', 'GET'), self.api_calls)
        self.assertNotEqual(second,first)
        self.assertEqual(guard.remote_head(self.root, 'refs/heads/content/pw/pz-current'), second)
        resume_root = self.fixture.work / 'resume'
        fixtures.git(self.root, 'worktree', 'add', '--detach', str(resume_root), second)
        pub.preflight(resume_root, 'resume', 'pz-current', second)
        self.assertEqual(pub.resume(resume_root, 'pz-current', second), current.path('pz-current'))
        self.assertEqual((resume_root / view['file']).read_bytes(), original)
        self.assertEqual(presentation.asset_bytes(source,first,view),original)
        with self.assertRaises(ValueError):
            pub.finish(self.root,'pz-current',first,confirmed=True)
        self.upload(self.release['tag_name'],'foreign',b'foreign')
        with self.assertRaisesRegex(ValueError,'Unexpected release contents'):
            pub.finish(self.root,'pz-current',second,confirmed=True)
        self.api('releases/assets/'+str(self.next_id),'DELETE')
        def lost_delete(path, method='GET', value=None):
            response = self.api(path, method, value)
            if path == 'releases/11' and method == 'DELETE':
                raise TimeoutError('Release removed, response lost')
            return response

        with patch.object(pub, 'api', side_effect=lost_delete), self.assertRaises(TimeoutError):
            pub.finish(self.root, 'pz-current', second, confirmed=True)
        self.assertIsNone(self.release)
        branch = 'refs/heads/content/pw/pz-current'
        tag = 'refs/tags/work-prod-pz-current'
        self.assertEqual(guard.remote_head(self.root, branch), second)
        real_delete_ref = pub.delete_ref

        def interrupted_branch(root, ref, expected):
            if ref == branch:
                raise ConnectionError('Lost branch write')
            return real_delete_ref(root, ref, expected)

        with patch.object(pub, 'delete_ref', side_effect=interrupted_branch), self.assertRaises(ConnectionError):
            pub.finish(self.root, 'pz-current', second, confirmed=True)
        self.assertIsNone(guard.remote_head(self.root, tag))
        self.assertEqual(guard.remote_head(self.root, branch), second)
        pub.preflight(self.root, 'retire', 'pz-current', second)
        self.assertEqual(pub.finish(self.root,'pz-current',second,confirmed=True),'closed')
        self.assertIsNone(guard.remote_head(self.root, branch))
        self.assertEqual(pub.finish(self.root,'pz-current',second,confirmed=True),'no-op')
        self.assertFalse(self.assets)
        self.assertIsNone(guard.remote_head(self.root,'refs/tags/work-prod-pz-current'))

    def assert_early_rejection(self, expected, message):
        refs = fixtures.git(self.remote, 'show-ref')
        self.api_calls.clear()
        with (patch.object(current, 'Checked') as originals, patch.object(pub, 'catalog_writer') as lock,
              self.assertRaisesRegex(ValueError, message)):
            pub.push_job(self.root, 'pz-current', expected)
        originals.assert_not_called()
        lock.assert_not_called()
        self.assertTrue(all(method == 'GET' for _, method in self.api_calls))
        self.assertEqual(fixtures.git(self.remote, 'show-ref'), refs)

    def test_disabled_first_external_publication_stops_before_mutation(self):
        draft = current.external_draft(current.upgrade(self.fixture.job))
        path = self.root / current.path(draft['puzzle_id'])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(current.encoded(draft))
        self.assert_early_rejection(None, 'active creation policy')

    def test_direct_first_start_through_external_publication(self):
        self.external_publication(direct=True)

    def test_first_external_publication_recovers_only_its_own_release(self):
        self.external_publication(direct=False)

    def external_publication(self, *, direct):
        from tools.production_workspace import inbox_contract as contract
        self.enterContext(patch.dict(os.environ, {'GITHUB_ACTIONS': 'false'}))
        self.enterContext(patch.object(pub.work_refs, 'EXTERNAL_NEW_JOBS', True))
        self.managed()
        if direct:
            packet = contract.first_order('a906cfc5-3cb8-4ed8-b5e0-647586dfc4bb')
            self.fixture.job['puzzle_id'] = packet['puzzle_id']
        job = self.fixture.job['puzzle_id']
        root = Path(pub.workspace.prepare(self.area, job, self.main, self.main, None)['job'])
        self.root = root
        origin = pub.work_refs.external_assets()
        asset_git = str(self.fixture.work / 'assets.git')
        subprocess.run(['git', 'clone', '-q', '--bare', self.remote, asset_git], check=True)
        tag = 'work-prod-' + job
        tag_ref = 'refs/tags/' + tag
        self.repository['id'] = 1381196633
        info = dict(full_name=origin.repository, id=origin.repository_id, private=False, permissions={'push': True})
        calls = []
        lose_response = True

        local_git = guard.git
        def external_git(root, *args, asset_origin=None, **options):
            if asset_origin is None:
                return local_git(root, *args, **options)
            self.assertEqual(asset_origin, origin)
            url = 'https://github.com/' + origin.repository + '.git'
            if args[0] == 'push':
                self.assertEqual(args[-2:], (url, ':' + tag_ref))
                self.assertIn('--force-with-lease=' + tag_ref + ':' + origin.anchor, args)
                return fixtures.git(asset_git, 'update-ref', '-d', tag_ref, self.main)
            self.assertEqual(args[:4], ('ls-remote', '--refs', '--', url))
            raw = local_git(root, *args[:3], asset_git, *args[4:], **options)
            return raw.replace(self.main.encode() + b'\t', origin.anchor.encode() + b'\t')

        self.enterContext(patch.object(guard, 'git', external_git))

        def external(role, path, method='GET', value=None):
            nonlocal lose_response
            self.assertEqual(role, origin)
            calls.append((path, method))
            if path == '':
                return info
            if path == 'actions/permissions':
                return {'enabled': True}
            if path == 'git/commits/' + origin.anchor:
                return {'sha': origin.anchor}
            if path == 'immutable-releases':
                return {'enabled': False, 'enforced_by_owner': False}
            if path.startswith('releases?'):
                return [self.release] if self.release else []
            if path == 'releases' and method == 'POST':
                self.assertIsNone(self.release)
                self.assertEqual(value['target_commitish'], origin.anchor)
                fixtures.git(asset_git, 'update-ref', tag_ref, self.main, '0' * 40)
                self.release = dict(value, id=11, immutable=False, assets=[])
                if lose_response:
                    lose_response = False
                    raise ConnectionError('lost create response')
            if path.startswith('releases/assets/') and method == 'DELETE':
                asset_id = int(path.rsplit('/', 1)[1])
                del self.assets[asset_id]
                self.release['assets'] = [row for row in self.release['assets'] if row['id'] != asset_id]
                return None
            if path == 'releases/11' and method == 'DELETE':
                self.release = None
                self.assets.clear()
                return None
            if path in ('releases/tags/' + tag, 'releases/11', 'releases'):
                if self.release is None:
                    raise github_rest.Failure('access', 'synthetic absence', 404)
                return deepcopy(self.release)
            self.fail((path, method))

        def get(path, limit, *, binary=False, origin=None, anonymous=False):
            self.assertEqual(origin, pub.work_refs.external_assets())
            self.assertFalse(anonymous, 'Publisher metadata must use the bound asset credential')
            if path == '':
                return json.dumps(info).encode()
            if path == '/git/ref/tags/' + tag:
                head = pub.asset_head(root, tag_ref, origin)
                return current.encoded(dict(ref=tag_ref, object=dict(type='commit', sha=head)))
            if binary:
                raw = self.get(path, limit, binary=True)
                self.assertEqual(path, '/releases/download/' + tag + '/original-' + sha256(raw).hexdigest())
                return raw
            return self.get(path, limit, binary=binary)

        def upload(release_id, name, asset, data, *, origin):
            self.assertEqual(origin, pub.work_refs.external_assets())
            self.publisher_upload(release_id, name, asset, data)

        self.enterContext(patch.object(pub, 'asset_api', external))
        self.enterContext(patch.object(work_assets, 'get', get))
        self.enterContext(patch.object(pub, 'upload', upload))
        graph = self.enterContext(patch.object(github_rest, '_graph', return_value={'data': {'repository': {
            'databaseId': pub.pr_reader.REPOSITORIES[pub.REPO], 'nameWithOwner': pub.REPO,
            'viewerPermission': 'WRITE', 'release': None}}}))
        product_prs = []
        def work_api(path, *args):
            if path.startswith('pulls?'):
                query = parse_qs(path.split('?', 1)[1])
                if query['head'] == ['venomenon328:content/integrate-' + job]:
                    self.assertEqual(query['state'], ['all'])
                    return product_prs
                return []
            if path.startswith('releases?'):
                self.fail('External first publication scanned the game release catalog')
            return self.api(path, *args)
        self.enterContext(patch.object(pub, 'api', work_api))
        before = fixtures.git(self.remote, 'show-ref')
        f = self.fixture
        f.root = root
        if direct:
            packet.update(code='PW-' + contract.digest(['order', packet['draft_id']])[:24], inputs=dict(brief='Fuchs', notes='Im Profil', grid=[],
                                                          feedback='', parameters='', context='', reference=''))
            def start():
                return pub.workspace.start_first(self.area, job, self.main, packet, packet['draft_id'])
            with self.assertRaisesRegex(ValueError, 'write access'):
                start()
            self.repository['permissions']['push'] = True
            claim = 'refs/heads/' + pub.job_branch(job)
            fixtures.git(self.remote, 'update-ref', claim, self.main)
            with self.assertRaisesRegex(ValueError, 'claim'):
                start()
            fixtures.git(self.remote, 'update-ref', '-d', claim, self.main)
            with patch.dict(packet['binding'], raster_flow='pw-raster/v1'), self.assertRaises(ValueError):
                start()
            with patch.dict(packet, code='PW-' + '0'*24), self.assertRaises(ValueError):
                start()
            with patch.dict(packet['inputs'], reference=dict(name='original.png', bytes=1, sha256='0'*64)):
                with self.assertRaisesRegex(ValueError, 'actual original'):
                    start()
            result = start()
            self.assertFalse(result['resumed'])
            self.assertTrue(start()['resumed'])
            with patch.dict(packet['inputs'], brief='Fremd'), self.assertRaises(ValueError):
                start()
            order = dict(**packet['binding'], puzzle_id=job, source=dict(main_commit=self.main),
                         brief=result['first']['brief'], test_only=False)
            empty = dict(contract._initial(order, f.job), state='brief_ready')
            f.job = current.new_draft(empty)
            f.job['assets'].append(f.asset('blue', 'reveal'))
            f.job['info'] = current.notes.suggest(f.job, dict(kind='fiction', text='Ein Mondfuchs.',
                                                              sources=[], exception='Test'))
            current.build(f.request(), f.sources, root)
            with self.assertRaises(ValueError):
                start()
            with patch.dict(f.job, brief='Geändert'), self.assertRaises(ValueError):
                pub.workspace.verify_first(pub.workspace.gitdir(root), job, self.main, f.job)
            with self.assertRaisesRegex(ConnectionError, 'lost create'):
                pub.push_job(root, job, None)
            head = pub.push_job(root, job, None)
            self.assertEqual(guard.remote_head(root, 'refs/heads/content/pw/' + job), head)
            record = pub.bound_record(pub.remote_record(head, job), job)
            self.assertEqual(record['brief'].splitlines()[-1], packet['code'])
            self.assertEqual(record['budgets'], f.job['budgets'])
            self.assertEqual(record['raster_flow'], current.OFFER_FLOW)
            self.assertEqual(calls.count(('releases', 'POST')), 1)
            pub.resume(root, job, head)
            self.assertEqual(pub.preflight(root, 'resume', job, head)['work_head'], head)
            with self.assertRaises(ValueError):
                start()
            return
        f.job = current.new_draft(current.upgrade({**f.job, 'source_commit': self.main}))
        original = (f.input / 'reveal.png').read_bytes()
        f.job['assets'].append(dict(id='first-input', role='input', label='Synthetic original',
                                    file=f.file('first.png', original), rights=None, review={}))
        current.build(f.request(), f.sources, root)
        self.assertEqual(pub.preflight(root, 'publish', job, None)['capabilities']['asset_repository']['repository_id'],
                         origin.repository_id)
        info['permissions']['push'] = False
        with self.assertRaisesRegex(ValueError, 'lacks asset repository access'):
            pub.push_job(root, job, None)
        info['permissions']['push'] = True
        info['id'] += 1
        with self.assertRaisesRegex(ValueError, 'identity'):
            pub.push_job(root, job, None)
        info['id'] -= 1
        product = 'refs/heads/content/integrate-' + job
        work_ref = 'refs/heads/content/pw/' + job
        asset_before = fixtures.git(asset_git, 'show-ref')
        for repo, collision in ((self.remote, work_ref + '/foreign'), (self.remote, 'refs/heads/content/pw'),
                                (self.remote, product), (self.remote, product + '/foreign'),
                                (self.remote, 'refs/heads/content'), (self.remote, tag_ref + '/foreign'),
                                (self.remote, 'refs/heads/work-prod-control/remove'),
                                (self.remote, 'refs/heads/' + pub.job_branch(job) + '/foreign'),
                                (asset_git, tag_ref + '/foreign')):
            with self.subTest(repo=repo, collision=collision):
                fixtures.git(repo, 'update-ref', collision, self.main, '0' * 40)
                occupied = fixtures.git(repo, 'show-ref')
                with self.assertRaisesRegex(ValueError, 'namespace occupied'):
                    pub.push_job(root, job, None)
                self.assertEqual(fixtures.git(repo, 'show-ref'), occupied)
                fixtures.git(repo, 'update-ref', '-d', collision, self.main)
        graph.return_value['data']['repository']['release'] = {'tagName': tag, 'isDraft': True}
        with self.assertRaisesRegex(ValueError, 'Legacy work release'):
            pub.push_job(root, job, None)
        graph.return_value['data']['repository']['release'] = None
        product_prs.append(dict(number=7, state='closed', merged_at=None))
        with self.assertRaisesRegex(ValueError, 'product PR slot occupied'):
            pub.push_job(root, job, None)
        product_prs.clear()
        self.assertEqual(asset_before, fixtures.git(asset_git, 'show-ref'))
        self.assertIsNone(self.release)
        self.assertFalse(self.assets)
        self.assertEqual(before, fixtures.git(self.remote, 'show-ref'))
        self.assertTrue(all(method == 'GET' for _, method in calls))
        with patch.object(pub, 'production_writer', side_effect=InterruptedError('before acquisition')), self.assertRaises(InterruptedError):
            pub.push_job(root, job, None)
        # A local publication journal alone cannot authorize a stale first mutation.
        fixtures.git(self.remote, 'update-ref', 'refs/heads/main', self.tool, self.main)
        with self.assertRaisesRegex(ValueError, 'Main changed before the first release'):
            pub.push_job(root, job, None)
        fixtures.git(self.remote, 'update-ref', 'refs/heads/main', self.main, self.tool)
        self.assertTrue(all(method == 'GET' for _, method in calls))
        lease = pub.production_writer
        late_ref = product + '/during-acquisition'
        @contextmanager
        def occupy_under_lease(*args, **kwargs):
            with lease(*args, **kwargs):
                fixtures.git(self.remote, 'update-ref', late_ref, self.main, '0' * 40)
                yield
        with patch.object(pub, 'production_writer', occupy_under_lease), self.assertRaisesRegex(ValueError, 'namespace occupied'):
            pub.push_job(root, job, None)
        self.assertEqual(guard.remote_head(root, late_ref), self.main)
        self.assertIsNone(self.release)
        self.assertFalse(self.assets)
        self.assertTrue(all(method == 'GET' for _, method in calls))
        fixtures.git(self.remote, 'update-ref', '-d', late_ref, self.main)
        with self.assertRaisesRegex(ConnectionError, 'lost create'):
            pub.push_job(root, job, None)
        with patch.object(pub.work_refs, 'EXTERNAL_NEW_JOBS', False):
            with self.assertRaisesRegex(ValueError, 'active creation policy'):
                pub.push_job(root, job, None)
        claim = pub.workspace.gitdir(root) / pub.asset_journal_name(job)
        saved = claim.read_bytes()
        claim.unlink()
        with self.assertRaisesRegex(ValueError, 'Unowned or different first release'):
            pub.push_job(root, job, None)
        claim.write_bytes(saved)
        actual_name = self.release['name']
        self.release['name'] = 'another generation'
        with self.assertRaisesRegex(ValueError, 'Unowned or different first release'):
            pub.push_job(root, job, None)
        self.release['name'] = actual_name
        fixtures.git(self.remote, 'update-ref', 'refs/heads/main', self.tool, self.main)
        original_push = guard.publish
        def lose_work_response(directory, branch, candidate, expected, **kwargs):
            result = original_push(directory, branch, candidate, expected, **kwargs)
            if branch == 'content/pw/' + job:
                raise ConnectionError('lost work ref response')
            return result
        with patch.object(guard, 'publish', side_effect=lose_work_response):
            with self.assertRaisesRegex(ConnectionError, 'lost work ref'):
                pub.push_job(root, job, None)
        head = guard.remote_head(root, work_ref)
        self.assertIsNotNone(head)
        fixtures.git(self.remote, 'update-ref', 'refs/heads/main', self.main, self.tool)
        self.assertEqual(pub.push_job(root, job, None), head)
        self.assertEqual(calls.count(('releases', 'POST')), 1)
        self.assertEqual(self.assets, {101: original})
        self.assertIsNone(guard.remote_head(root, tag_ref))
        name = current.path(job)
        record = json.loads(pub.remote_record(head, job))
        self.assertEqual(record['work_release'], dict(id=11, **origin.binding()))
        self.assertEqual(record['test_only'], f.job['test_only'])
        pub.resume(root, job, head)
        raw = (root / name).read_bytes()
        successor = json.loads(raw)
        successor['brief'] += ' Synthetische Fortsetzung.'
        current.build(dict(format=current.REQUEST, expected=sha256(raw).hexdigest(),
                           files=[], record=successor), root, root)
        with patch.object(pub.work_refs, 'EXTERNAL_NEW_JOBS', False):
            second = pub.push_job(root, job, head)
        after = json.loads(pub.remote_record(second, job))
        self.assertNotEqual(second, head)
        for key in ('work_release', 'decisions', 'budgets', 'assets'):
            self.assertEqual(after[key], record[key])

        with patch.object(pub.work_refs, 'EXTERNAL_NEW_JOBS', False):
            pub.resume(root, job, second)
            with pub.publisher_auth('env'), pub.production_writer(root, self.main, dict(operation='retire', job=job, expected=second), after['work_release']):
                branch, actual, bound_tag, anchor = pub.remove_bound_release(root, job, second, self.main, confirmed=True)
                self.assertEqual((actual, bound_tag, anchor), (second, tag_ref, origin.anchor))
                pub.delete_asset_tag(root, bound_tag, anchor, origin)
                pub.delete_ref(root, branch, actual)
        self.assertEqual(before, fixtures.git(self.remote, 'show-ref'))
        self.assertIsNone(self.release)
        self.assertIsNone(pub.asset_head(root, tag_ref, origin))

    def test_retired_job_stops_before_writing(self):
        job = pub.work_refs.RETIRED_JOB
        with patch.object(pub, 'repository_check') as repo:
            with self.assertRaisesRegex(ValueError, 'ID is reserved'):
                pub.push_job(self.root, job, None)
            with self.assertRaisesRegex(ValueError, 'ID is reserved'):
                pub.preflight(self.root, 'publish', job, None)
        repo.assert_not_called()

    def test_pushed_cleanup_requires_the_matching_private_asset_journal(self):
        f = self.fixture
        job = f.job['puzzle_id']
        origin = pub.work_refs.AssetOrigin('synthetic/assets', 813, 'c' * 40)
        self.enterContext(patch.object(pub.work_refs, 'EXTERNAL_ASSETS', origin))
        draft = current.external_draft(current.upgrade(f.job))
        binding = dict(id=11, **origin.binding())
        record = dict(draft, format=current.findings.PUBLISHED_V5, work_release=binding)
        del record['asset_origin']
        name = current.path(job)
        before = pub.metadata_commit(self.root, self.main, {name: current.encoded(record)}, 'Prior')
        record['title'] = draft['title'] = 'Successor'
        record['info'] = draft['info'] = current.notes.empty(draft)
        after = pub.metadata_commit(self.root, before, {name: current.encoded(record)}, 'Successor')
        fixtures.git(self.root, 'push', self.remote, after + ':refs/heads/content/pw/' + job)
        raw = current.encoded(draft)
        state = pub.workspace.gitdir(self.root)
        operation = SimpleNamespace(root=self.root, job=job, expected=before, target=after,
                                    state=state, value={'draft': sha256(raw).hexdigest()})
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(raw)
        journal = state / ('pw-local-asset-' + job + '.json')
        valid = dict(format='pw-asset-publish-v1', work_repository=pub.REPO, asset_origin=origin.binding(),
                     job=job, expected=before, draft=operation.value['draft'], release_id=11)
        self.enterContext(patch.object(pub, 'asset_catalog', return_value=([], 0)))
        self.enterContext(patch.object(pub, 'asset_head', return_value=origin.anchor))
        self.enterContext(patch.object(pub, 'fresh_generation', return_value={'id': 11, 'assets': []}))
        cleanup = self.enterContext(patch.object(pub, 'cleanup_obsolete'))
        def recover():
            pub.finish_pushed_request(operation, self.main, remote_request=True)
        for change in (dict(release_id=12), dict(release_id=None), dict(draft='0' * 64),
                       dict(format='pw-asset-publish-v2'), dict(extra=False), dict(expected=after)):
            with self.subTest(change=change):
                contents = current.encoded({**valid, **change})
                journal.write_bytes(contents)
                with self.assertRaisesRegex(ValueError, 'Different private asset publication'):
                    recover()
                cleanup.assert_not_called()
                self.assertEqual(journal.read_bytes(), contents)
        journal.write_bytes(current.encoded(valid))
        recover()
        cleanup.assert_called_once()
        self.assertFalse(journal.exists())
        cleanup.reset_mock()
        recover()
        cleanup.assert_called_once()

    def test_request_hydration_rechecks_originals_and_repairs_only_missing_files(self):
        job = 'pz-current'
        self.fixture.approved()
        head = pub.push_job(self.root, job, None)
        _, raw, record = self.record(head)
        root = self.fixture.work / 'private'
        fixtures.git(self.root, 'worktree', 'add', '--detach', str(root), head)
        downloads = []
        metadata = []

        def get(path, limit, *, binary=False):
            data = self.get(path, limit, binary=binary)
            (downloads if binary else metadata).append(data)
            return data

        def hydrate():
            with pub.request_reads(root, head, pub.io.checksum(raw), {}):
                pub.hydrate(root, job, head, lambda: None)

        self.enterContext(patch.object(work_assets, 'get', get))
        hydrate()
        self.assertCountEqual(downloads, self.assets.values())
        downloads.clear()
        metadata.clear()
        hydrate()
        self.assertTrue(metadata)
        self.assertEqual(downloads, [])
        ref = record['rasters'][0]['definition']
        original = self.assets[ref['asset']['asset_id']]
        path = root / ref['file']
        path.unlink()
        hydrate()
        self.assertEqual(downloads, [original])
        self.assertEqual(path.read_bytes(), original)
        downloads.clear()
        bad = bytes(len(original))
        path.write_bytes(bad)
        with self.assertRaisesRegex(ValueError, 'Local original changed'):
            hydrate()
        self.assertEqual(path.read_bytes(), bad)
        path.write_bytes(original)
        row = next(a for a in self.release['assets'] if a['id'] == ref['asset']['asset_id'])
        for target, change in [(row, dict(id=909)), (row, dict(state='starter')), (row, dict(size=1)),
                               (row, dict(name='other')), (row, dict(digest='sha256:' + '0'*64)),
                               (self.release, dict(id=909)), (self.release, dict(target_commitish='f'*40))]:
            with self.subTest(change=change), patch.dict(target, change), self.assertRaises(ValueError):
                hydrate()
        with patch.object(work_assets, 'get', side_effect=PermissionError), self.assertRaises(PermissionError):
            hydrate()
        self.assertEqual(downloads, [])
        # Neither the local allowlist nor a request binding survives failure.
        self.assertIsNone(pub._request.get())
        self.assertEqual(work_assets.read(ref, current.LIMIT), original)
        self.assertEqual(downloads, [original])

    def test_parallel_request_originals_do_not_share_bytes(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        job = 'pz-current'
        data = b'payload'
        ref = current.content.ref('content/authoring/' + job + '/data/file', data)
        ref['asset'] = dict(repository=pub.REPO, job=job, release_id=11, asset_id=101)
        record = dict(assets=[dict(file=ref)], rasters=[], target=None, work_release=dict(anchor=self.main))
        raw = current.encoded(record)
        self.release = dict(id=11, tag_name='work-prod-' + job, prerelease=True, draft=False,
                            target_commitish=self.main, assets=[])
        self.upload(self.release['tag_name'], 'original-' + ref['sha256'], data)
        barrier = Barrier(2)

        def run(name):
            root = self.fixture.work / name
            root.mkdir()
            if name == 'warm':
                path = root / ref['file']
                path.parent.mkdir(parents=True)
                path.write_bytes(data)
            calls = []

            def get(path, limit, *, binary=False):
                calls.append(binary)
                return self.get(path, limit, binary=binary)

            with pub.request_reads(root, self.main, pub.io.checksum(raw), {}):
                with pub.original_reads(root, self.main, raw, record):
                    barrier.wait()
                    for _ in range(2):
                        self.assertEqual(work_assets._read(ref, 8, get), data)
            return calls

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(run, ['cold', 'warm'])), [[False, True, False], [False, False]])

    def test_original_cache_separates_equal_numeric_identities(self):
        from tools import work_refs
        job = 'pz-current'
        tag = 'work-prod-' + job
        origin = work_refs.AssetOrigin('synthetic/assets', 813, 'c' * 40)
        blobs = {None: b'work', origin: b'else'}
        def get(path, limit, *, binary=False, origin=None):
            if path == '':
                return json.dumps(dict(id=origin.repository_id, full_name=origin.repository)).encode()
            if path.startswith('/git/ref/tags/'):
                return json.dumps(dict(ref='refs/tags/' + tag, object=dict(type='commit', sha=origin.anchor))).encode()
            raw = blobs[origin]
            if binary:
                return raw
            row = dict(id=11, tag_name=tag, prerelease=True, draft=False, target_commitish='c' * 40,
                       assets=[dict(id=101, size=len(raw), name='original-' + sha256(raw).hexdigest(),
                                    state='uploaded')])
            return json.dumps(row).encode()
        cache = {}
        with patch.object(work_refs, 'EXTERNAL_ASSETS', origin), patch.object(work_assets, 'get', get):
            for role, raw in blobs.items():
                ref = current.content.ref('content/authoring/' + job + '/data/x', raw)
                ref['asset'] = dict(repository=role.repository if role else pub.REPO, job=job, release_id=11, asset_id=101)
                self.assertEqual(work_assets.read(ref, 8, releases=cache), raw)
            self.assertEqual(len(cache), 2)
            # Even identical bytes and numeric IDs at a different origin
            # require a separate first download.
            blobs[None] = raw
            verified = {}
            with patch.object(work_assets, 'get', wraps=get) as calls:
                for repository in (origin.repository, pub.REPO):
                    other = dict(ref, asset=dict(ref['asset'], repository=repository))
                    with work_assets.local_originals(None, [other], verified=verified, anchor=origin.anchor):
                        self.assertEqual(work_assets.read(other, 8), raw)
                self.assertEqual(sum(bool(c.kwargs.get('binary')) for c in calls.call_args_list), 2)
            with (work_assets.local_originals(self.root, [ref]), patch.object(work_assets, 'get') as download,
                  patch.object(pub.io, 'read', return_value=raw) as local):
                self.assertEqual(work_assets.read(ref, 8, releases=cache), raw)
                download.assert_not_called()
                local.return_value = b'bad!'
                with self.assertRaisesRegex(ValueError, 'Local original changed'):
                    work_assets.read(ref, 8, releases=cache)
                local.return_value = raw
                cache[work_assets.cache_key(tag, 11, origin)]['id'] = 12
                with self.assertRaisesRegex(ValueError, 'release missing'):
                    work_assets.read(ref, 8, releases=cache)
            redirect = work_assets.AssetRedirect(origin)
            request = work_assets.Request('https://api.github.com/repos/synthetic/assets/releases/assets/101')
            request.add_unredirected_header('Authorization', 'Bearer synthetic')
            base = 'https://release-assets.githubusercontent.com/github-production-release-asset/'
            redirected = redirect.redirect_request(request, None, 302, '', {}, base + '813/test-object')
            self.assertFalse(redirected.has_header('Authorization'))
            for foreign in ('814/test-object', '813/../814/test-object', '813/%2e%2e/test-object'):
                with self.assertRaises(ValueError):
                    redirect.redirect_request(request, None, 302, '', {}, base + foreign)
            ref['asset']['repository'] = pub.REPO
            with self.assertRaises(ValueError):
                work_assets.read(ref, 8, releases=cache)

    def test_preflight_setting_matrix_and_read_only_404_disambiguation(self):
        failure = github_rest.Failure
        cases = [({'enabled': True}, None, 'setting enabled'),
                 ({'enabled': 0}, None, 'setting unknown'),
                 (None, None, 'setting unknown'),
                 (failure('auth', 'HTTP 401', 401), None, 'HTTP 401'),
                 (failure('access', 'HTTP 403', 403), None, 'HTTP 403'),
                 (failure('access', 'HTTP 404', 404), None, 'setting unknown'),
                 (failure('access', 'HTTP 404', 404), failure('access', 'HTTP 404', 404), 'HTTP 404'),
                 (failure('rate_limit', 'HTTP 429', 429), None, 'HTTP 429'),
                 (failure('network', 'network error'), None, 'network error')]
        for setting, access, message in cases:
            with self.subTest(message=message):
                self.immutability, self.settings_access = setting, access
                self.assert_early_rejection(None, message)
        self.immutability = failure('access', 'HTTP 404', 404)
        self.settings_access = {'enabled': True}
        report = pub.preflight(self.root, 'publish', 'pz-current', None)
        self.assertEqual(report['release_state'], 'disabled')
        self.assertEqual(report['capabilities']['git_refs']['write'], 'unverified')
        self.assertEqual(report['capabilities']['release_assets']['write'], 'unverified')
        self.assertEqual(report['capabilities']['product_pr'], 'outside this operation')
        self.assertIsNone(self.release)

    def test_existing_release_must_be_fresh_owned_and_bound(self):
        self.fixture.approved()
        first = pub.push_job(self.root, 'pz-current', None)
        original = deepcopy(self.release)
        self.repository.pop('permissions')
        self.immutability = {'enabled': True}
        self.api_calls.clear()
        report = pub.preflight(self.root, 'publish', 'pz-current', first)
        self.assertEqual(report['release_id'], original['id'])
        self.assertNotIn(('immutable-releases', 'GET'), self.api_calls)
        for field, value, error in [('immutable', True, 'immutable'), ('immutable', None, 'mutability'),
                                    ('body', 'foreign', 'Foreign work release'),
                                    ('id', 21, 'generation changed'),
                                    ('target_commitish', first, 'anchor changed')]:
            with self.subTest(field=field, value=value):
                self.release = {**original, field: value}
                if value is None:
                    del self.release[field]
                self.assert_early_rejection(first, error)
        self.release = None
        self.assert_early_rejection(first, 'Bound work release is missing')
        self.release = original
        fixtures.git(self.remote, 'update-ref', 'refs/tags/work-prod-pz-current', first)
        self.assert_early_rejection(first, 'generation changed')

    def test_repository_job_and_generation_disagreement_fail_before_originals(self):
        with self.assertRaisesRegex(ValueError, 'requested repository'):
            pub.preflight(self.root, 'publish', 'pz-current', None, repository='another/repo')
        self.repository['full_name'] = 'another/repo'
        self.assert_early_rejection(None, 'different publisher repository')
        self.repository['full_name'] = pub.REPO
        self.assert_early_rejection(self.main, 'Expected work ref is missing')
        with patch.object(pub, 'api', side_effect=lambda path: {'full_name': pub.REPO} if not path else {}):
            self.assert_early_rejection(None, 'Different work repository identity')
        with patch.object(pub, 'api', side_effect=lambda path: self.repository if not path else {}):
            self.assert_early_rejection(None, 'Git and REST main differ')
        with self.assertRaises(ValueError):
            pub.preflight(self.root, 'publish', '../invalid-job', None)

    def test_setting_is_rechecked_before_create_after_early_preflight(self):
        self.fixture.approved()
        real_api = self.api
        calls = 0

        def settings_change(path, method='GET', value=None):
            nonlocal calls
            if path == 'immutable-releases':
                calls += 1
                return {'enabled': calls > 1}
            return real_api(path, method, value)

        with patch.object(pub, 'api', settings_change), self.assertRaisesRegex(ValueError, 'setting enabled'):
            pub.push_job(self.root, 'pz-current', None)
        self.assertEqual(calls, 2)
        self.assertIsNone(self.release)
        self.assertIsNone(guard.remote_head(self.root, 'refs/tags/work-prod-pz-current'))
        self.assertIsNone(guard.remote_head(self.root, 'refs/heads/' + pub.release_catalog.LOCK_BRANCH))

    def test_publication_preserves_only_an_already_bound_legacy_mono_preview(self):
        f = self.fixture
        f.raster_ready()
        definition = json.loads((f.input/'definition.json').read_bytes())
        legacy = current.raster_preview(definition, mode='color')
        f.job['rasters'][0]['preview'] = f.file('legacy.png', legacy)
        with patch.object(current.Checked, 'check_new_previews'):
            f.publish()
        with self.assertRaisesRegex(ValueError, 'New mono raster preview'):
            pub.push_job(self.root, 'pz-current', None)
        self.assertIsNone(self.release)
        with patch.object(current.Checked, 'check_new_previews'):
            first = pub.push_job(self.root, 'pz-current', None)
        _, _, original = self.record(first)
        previous = original['rasters'][0]['preview']
        f.job['rasters'][0]['label'] = '3 × 3 · Monochrom · Aussparungen'
        f.publish()
        second = pub.push_job(self.root, 'pz-current', first)
        source, raw, record = self.record(second)
        self.assertEqual(record['rasters'][0]['preview'], previous)
        self.assertEqual(work_assets.read(previous, 1024), legacy)
        projection = current.projection(record, raw)
        facts = presentation.inspect(source, second, projection)
        raster = next(a for a in projection['assets'] if a['id'] == 'raster-a')
        self.assertEqual(presentation.asset_bytes(source, second, raster['location'],
                                                  mode=facts['raster_modes']['raster-a']),
                         current.raster_preview(definition, mode='mono'))

    def test_selection_prunes_only_the_superseded_physical_identity(self):
        from io import BytesIO
        from PIL import Image
        f = self.fixture
        selected, discarded = f.asset('selected','reveal'), f.asset('discarded','reveal')
        buf = BytesIO()
        Image.new('RGBA',(2,3),(80,120,30,255)).save(buf,format='PNG')
        discarded['file'] = f.file('other.png',buf.getvalue())
        f.job.update(state='reveal_review',assets=[selected,discarded])
        f.publish()
        head = pub.push_job(self.root,'pz-current',None)
        _, _, old = self.record(head)
        chosen, gone = [a['file'] for a in old['assets']]
        self.upload(self.release['tag_name'],'foreign-original',b'foreign')
        foreign = self.next_id
        f.job['selected']['reveal'] = 'selected'
        fixtures.decide(f.job,'reveal')
        f.publish()
        next_head = pub.push_job(self.root,'pz-current',head)
        self.assertNotEqual(head,next_head)
        self.assertEqual(set(self.assets),{chosen['asset']['asset_id'],foreign})
        with self.assertRaisesRegex(ValueError,'Original asset missing'):
            work_assets.read(gone,1024)
        self.assertEqual(work_assets.read(chosen,1024),f.payload['selected.png'])

    def test_background_preparation_completion_and_confirmed_main_closure(self):
        from tools.puzzle_production import editor_change, editor_cli
        from tools.production_workspace import projector
        f = self.fixture
        f.test_background_only_uses_active_references_and_shared_editor()
        name = current.path('pz-current')
        registered = json.loads((self.root/name).read_bytes())
        active = fixtures.git(self.root,'log','--format=%H','--grep=^active product$','-1')
        fixtures.git(self.root,'push',self.remote,active + ':refs/heads/main')
        self.main = active
        draft = deepcopy(registered)
        draft.update(state='background_review', integration=None, decisions=[])
        draft['selected']['background'] = None
        other = deepcopy(draft['assets'][-1])
        other.update(id='other-context',label='Other synthetic offer')
        draft['assets'].append(other)
        (self.root/name).write_bytes(current.encoded(draft))
        first = pub.push_job(self.root,'pz-current',None)
        source,raw,record = self.record(first)
        self.assertEqual(len(current.projection(record,raw)['offers']),2)
        draft = deepcopy(registered)
        draft.update(state='editorially_approved',integration=None)
        (self.root/name).write_bytes(current.encoded(draft))
        second = pub.push_job(self.root,'pz-current',first)
        product_root = f.work/'product'
        fixtures.git(self.root,'worktree','add','-q','--detach',str(product_root),active)
        work_root = f.work/'external'
        fixtures.git(self.root,'worktree','add','-q','--detach',str(work_root),second)
        incoming = f.work/'external-input'
        current.prepare(work_root,name,incoming)
        plan = f.work/'external-plan.json'
        editor_cli.plan_file(product_root,incoming/'request.json',plan)
        editor_change.apply(product_root,json.loads(plan.read_bytes()))
        product = fixtures.commit(product_root,'Only selected final background')
        projector.complete(work_root,name,product,current_input=incoming)
        last = pub.push_job(work_root,'pz-current',second)
        with self.assertRaisesRegex(ValueError,'Different confirmed main'):
            pub.finish(work_root,'pz-current',last)
        fixtures.git(product_root,'push',self.remote,product + ':refs/heads/main')
        self.assertEqual(pub.finish(work_root,'pz-current',last),'closed')
        self.assertEqual(pub.finish(work_root,'pz-current',last),'no-op')

    def test_outgoing_checks_include_transient_outputs_and_renames(self):
        root=self.root
        file=root/'review-originals'/'local.png'
        file.parent.mkdir()
        file.write_bytes(b'original')
        fixtures.git(root,'add','.')
        fixtures.git(root,'commit','-qm','temporary')
        file.unlink()
        fixtures.git(root,'commit','-qam','remove')
        head=fixtures.git(root,'rev-parse','HEAD')
        with self.assertRaisesRegex(ValueError,'review delivery'):
            guard.check_range(root,head,[self.main])
        fixtures.git(root,'checkout','-qb','source',self.main)
        (root/'game'/'final.png').write_bytes(b'final resource')
        fixtures.git(root,'add','game/final.png')
        fixtures.git(root,'commit','-qm','product')
        head=fixtures.git(root,'rev-parse','HEAD')
        self.assertEqual(guard.check_range(root,head,[self.main])['bytes'],14)
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['git','clone','-q','--depth=1',root.as_uri(),tmp],check=True)
            with self.assertRaisesRegex(ValueError,'Complete Git history'):
                guard.check_range(tmp,head,[self.main])

    def test_imported_parent_and_renamed_repository_output_are_rejected(self):
        root = self.root
        tree = fixtures.git(root,'rev-parse','HEAD^{tree}')
        imported = fixtures.git(root,'commit-tree',tree,'-m','unrelated historic root')
        merged = fixtures.git(root,'commit-tree',tree,'-p',self.main,'-p',imported,'-m','import')
        with self.assertRaises(subprocess.CalledProcessError):
            guard.check_range(root,merged,[self.main])
        fixtures.git(root,'mv','game/data/registry.json','content/authoring/output.json')
        fixtures.git(root,'commit','-qm','rename to a working output')
        head = fixtures.git(root,'rev-parse','HEAD')
        with self.assertRaisesRegex(ValueError,'production working file'):
            guard.check_range(root,head,[self.main])

    def test_confirmed_p2_without_local_gh_recovers_and_closes_only_bound_job(self):
        self.confirmed_p2(lose_delete_reply=True)

    def test_confirmed_p2_worker_authenticates_and_fails_closed_before_deletion(self):
        self.confirmed_p2(lose_delete_reply=False)

    def test_confirmed_p2_resumes_own_receipt_after_main_advance(self):
        self.confirmed_p2(lose_delete_reply=False, advance_main=True)

    def confirmed_p2(self, *, lose_delete_reply, advance_main=False):
        from datetime import datetime, timezone
        from io import BytesIO
        import os
        import shutil
        from types import SimpleNamespace
        from urllib.error import HTTPError
        from urllib.parse import parse_qs, urlsplit
        from tools import work_removal
        from tools.production_workspace import repository as pw
        from tools.production_workspace.release_channel import GitHub
        from tools.production_workspace.server import Service
        from tests.release_channel_fixtures import MemoryGitHub

        self.fixture.approved()
        expected = pub.push_job(self.root, 'pz-current', None)
        branch = 'content/pw/pz-current'
        request = pw.removal_request('pz-current', expected, self.main, [])
        tag = 'refs/tags/work-prod-pz-current'
        fixtures.git(self.remote, 'update-ref', 'refs/heads/content/pw/pz-other', self.main)
        state = self.fixture.work / 'p2-state'
        pw.configure(self.root, state, remote=self.remote)
        app = Service(pw.Repository(state))
        actor = {'full_name': pub.REPO}
        event = {'action': 'completed', 'repository': actor, 'workflow_run': {
            'path': '.github/workflows/work-growth.yml', 'event': 'push', 'conclusion': 'success',
            'repository': actor, 'head_repository': actor, 'head_branch': request, 'head_sha': self.main,
            'created_at': datetime.now(timezone.utc).isoformat()}}
        lock_api = GitHub('synthetic-worker-token')
        self.enterContext(patch.object(lock_api, 'request', side_effect=MemoryGitHub().request))
        worker_pages = []
        request_ref = 'refs/heads/' + request
        work_ref = 'refs/heads/' + branch
        receipt = pw.removal_receipt(expected, self.main)
        worker_prs = []
        fail_at = None
        in_worker = False

        def open_api(req, *, timeout):
            url = urlsplit(req.full_url)
            self.assertEqual((url.scheme, url.netloc, timeout), ('https', 'api.github.com', 10))
            prefix = '/repos/' + pub.REPO
            self.assertTrue(url.path.startswith(prefix))
            endpoint = url.path.removeprefix(prefix)
            self.assertEqual(req.get_method(), 'GET')
            self.assertEqual(req.get_header('Authorization'),
                             'Bearer synthetic-worker-token' if in_worker else None)
            if in_worker:
                self.assertEqual(endpoint, '/pulls')
            if endpoint == '/pulls':
                self.assertEqual(parse_qs(url.query), {
                    'state': ['all'], 'head': ['venomenon328:' + branch], 'per_page': ['100'], 'page': ['1']})
                if in_worker:
                    worker_pages.append(req.full_url)
                    if len(worker_pages) == fail_at:
                        raise HTTPError(req.full_url, 403, 'rate limit exceeded',
                                        {'X-RateLimit-Remaining': '0'}, None)
                value = worker_prs if in_worker else []
            elif endpoint == '':
                value = {**actor, 'private': False}
            else:
                self.assertIn(endpoint, ('/releases/11', '/releases/tags/work-prod-pz-current'))
                if self.release is None:
                    raise HTTPError(req.full_url, 404, 'not found', {}, None)
                value = self.release
            return BytesIO(json.dumps(value).encode())

        def confirm():
            listing = app.listing(refresh=True)
            job = next(j for j in listing['jobs'] if j['ref'] == branch)
            selected = {'snapshot': listing['snapshot'], 'job_id': job['id']}
            plan = app.removal_preview(selected)
            return app.removal_confirm({**selected, 'plan_id': plan['plan_id'], 'confirmation': branch})

        real_git = Path(shutil.which('git')).resolve()
        if os.name == 'nt':
            git_path = real_git.parent
        else:
            git_path = self.fixture.work / 'git-only'
            git_path.mkdir()
            (git_path / 'git').symlink_to(real_git)
        self.enterContext(patch.dict(os.environ, PATH=str(git_path)))
        os.environ.pop('GH_TOKEN', None)
        os.environ.pop('GITHUB_TOKEN', None)
        self.assertTrue(shutil.which('git'))
        self.assertIsNone(shutil.which('gh'))
        self.enterContext(patch.object(pw, 'github_identity', side_effect=lambda url: url == self.remote))
        self.enterContext(patch.object(pw.github_rest, 'build_opener', return_value=SimpleNamespace(open=open_api)))

        def worker():
            nonlocal in_worker
            worker_pages.clear()
            in_worker = True
            try:
                work_removal.service(self.root, event, lock_api)
            finally:
                in_worker = False

        def reject_worker(error):
            def rejected(_delay):
                with self.assertRaisesRegex(ValueError, error):
                    worker()
                self.assertIsNone(guard.remote_head(self.root, request_ref))

            with patch.object(pw, 'sleep', side_effect=rejected):
                result = confirm()
            self.assertFalse(result['removed'])
            self.assertNotIn('receipt_id', result)
            self.assertEqual(guard.remote_head(self.root, work_ref), expected)
            self.assertEqual(guard.remote_head(self.root, tag), self.main)
            self.assertIsNotNone(self.release)
            self.assertTrue(self.assets)

        if not lose_delete_reply and not advance_main:
            for fail_at in (1, 2):
                with self.subTest(failed_pr_check=fail_at):
                    reject_worker('GitHub-Anfragelimit erreicht')
                    self.assertEqual(len(worker_pages), fail_at)
            fail_at = None
            for state, head, error in (
                    ('open', {'ref': branch, 'repo': actor}, 'Pull request facts changed'),
                    ('closed', {'ref': branch, 'repo': actor}, 'Pull request facts changed'),
                    ('closed', {'ref': branch, 'repo': {'full_name': 'other/picross'}}, 'PR-Quelle'),
                    ('closed', {'ref': 'content/pw/pz-other', 'repo': actor}, 'PR-Quelle')):
                with self.subTest(state=state, head=head):
                    worker_prs[:] = [{'state': state, 'number': 9, 'merged_at': None, 'head': head}]
                    reject_worker(error)
            worker_prs.clear()

        def lost_reply(_delay):
            def interrupted(path, method='GET', value=None):
                response = self.api(path, method, value)
                if method == 'DELETE':
                    raise TimeoutError('Release removed, response lost')
                return response
            with patch.object(pub, 'api', side_effect=interrupted), self.assertRaises(TimeoutError):
                worker()
            self.assertIsNone(guard.remote_head(self.root, request_ref))

        if lose_delete_reply:
            with patch.object(pw, 'sleep', side_effect=lost_reply):
                result = confirm()
            self.assertFalse(result['removed'])
            self.assertNotIn('receipt_id', result)
            self.assertIsNone(self.release)
            self.assertFalse(self.assets)
            self.assertEqual(guard.remote_head(self.root, tag), self.main)
            self.assertEqual(guard.remote_head(self.root, work_ref), expected)

        def acknowledge(_delay):
            worker()
            # Even after the worker released its lease the client still owns the handoff.
            owner = dict(operation='publish', job='pz-current', expected=expected, draft='0' * 64)
            with self.assertRaisesRegex(ValueError, 'removal request pending'):
                with pub.production_writer(self.root, self.main, owner, {'id': 42, 'anchor': self.main}):
                    self.fail('Writer crossed a confirmed removal receipt')
            self.assertEqual(len(worker_pages), 3)
            self.assertEqual(guard.remote_head(self.root, request_ref), receipt)
            self.assertIsNone(self.release)
            self.assertFalse(self.assets)
            self.assertEqual(guard.remote_head(self.root, tag), self.main)
            self.assertEqual(guard.remote_head(self.root, work_ref), expected)

        final_main = self.main
        if advance_main:
            foreign_release = dict(id=19, tag_name='work-prod-pz-other',
                                   assets=[dict(id=204, name='original', size=12)])
            def shared_catalog(path, method='GET', value=None):
                result = self.api(path, method, value)
                if path.startswith('releases?'):
                    return [*result, deepcopy(foreign_release)]
                return result
            self.enterContext(patch.object(pub, 'api', side_effect=shared_catalog))
            tree = fixtures.git(self.root, 'rev-parse', self.main + '^{tree}')
            final_main = fixtures.git(self.root, 'commit-tree', tree, '-p', self.main, '-m', 'independent production')

            def acknowledge_then_advance(delay):
                acknowledge(delay)
                fixtures.git(self.root, 'push', self.remote, final_main + ':refs/heads/main')

            with patch.object(pw, 'sleep', side_effect=acknowledge_then_advance):
                result = confirm()
            self.assertFalse(result['removed'])
            self.assertIn('Vorprüfungsbefunde nach Releaseabbau geändert', result['message'])
            self.assertEqual(guard.remote_head(self.root, request_ref), receipt)
            self.assertEqual(guard.remote_head(self.root, work_ref), expected)
            app = Service(pw.Repository(state))
            foreign = request_ref[:-1] + ('0' if request_ref[-1] != '0' else '1')
            fixtures.git(self.remote, 'update-ref', foreign, expected)
            with patch.object(pw, 'sleep', side_effect=AssertionError('unexpected second worker')):
                conflict = confirm()
                self.assertFalse(conflict['removed'])
                self.assertIn('Ursprünglichen Auftrag', conflict['message'])
                self.assertEqual(guard.remote_head(self.root, foreign), expected)
                self.assertEqual(guard.remote_head(self.root, request_ref), receipt)
                self.assertEqual(guard.remote_head(self.root, work_ref), expected)
                fixtures.git(self.remote, 'update-ref', '-d', foreign, expected)
                with patch.object(app.removal, '_push_refs', wraps=app.removal._push_refs) as push:
                    self.assertTrue(confirm()['removed'])
                push.assert_called_once_with([(work_ref, expected, ''), (request_ref, receipt, ''),
                                              (tag, self.main, '')])
            self.assertFalse((state / 'p2-removal-pz-current.json').exists())
            self.assertEqual([path for path, method in self.api_calls if method == 'DELETE'], ['releases/11'])
        else:
            with patch.object(pw, 'sleep', side_effect=acknowledge):
                self.assertTrue(confirm()['removed'])
        for ref in (request_ref, work_ref, tag):
            self.assertIsNone(guard.remote_head(self.root, ref))
        self.assertEqual(guard.remote_head(self.root, 'refs/heads/content/pw/pz-other'), self.main)
        self.assertEqual(guard.remote_head(self.root, 'refs/heads/main'), final_main)

    def test_removal_worker_requires_own_push_and_exact_request_namespace(self):
        from tools import work_removal
        actor = {'full_name': pub.REPO}
        expected = 'a' * 40
        name = 'work-prod-control/remove/pz-current/' + expected + '/' + 'b' * 32
        run = {'repository': actor, 'head_repository': actor, 'path': '.github/workflows/work-growth.yml',
               'event': 'push', 'conclusion': 'success', 'head_sha': self.main, 'head_branch': name}
        event = {'action': 'completed', 'repository': actor, 'workflow_run': run}
        self.assertEqual(work_removal.request_event(event), (name, self.main, 'pz-current', expected))
        for key, value in (('event', 'pull_request'), ('conclusion', 'skipped'), ('path', 'other.yml'),
                           ('head_repository', {'full_name': 'other/repo'}), ('head_branch', 'main'),
                           ('head_branch', name + '/extra'), ('head_branch', name.replace(expected, 'short'))):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                work_removal.request_event({**event, 'workflow_run': {**run, key: value}})

    def test_removal_worker_rejects_stale_or_unbound_requests_before_pr_lookup(self):
        from datetime import datetime, timedelta, timezone
        from tools import work_removal

        actor = {'full_name': pub.REPO}
        expected = 'a' * 40
        name = work_removal.pw.removal_request('pz-current', expected, self.main, [])
        request = 'refs/heads/' + name
        main = 'refs/heads/main'
        work = 'refs/heads/content/pw/pz-current'
        refs = {main: self.main, request: self.main, work: expected}
        now = datetime.now(timezone.utc)
        run = {'repository': actor, 'head_repository': actor, 'path': '.github/workflows/work-growth.yml',
               'event': 'push', 'conclusion': 'success', 'head_sha': self.main, 'head_branch': name}
        for ref, changed, offset in (
                (main, 'b' * 40, 0), (request, None, 0), (work, 'b' * 40, 0),
                (main, self.main, -601), (main, self.main, 60)):
            with self.subTest(ref=ref, changed=changed, offset=offset):
                event = {'action': 'completed', 'repository': actor, 'workflow_run': {
                    **run, 'created_at': (now + timedelta(seconds=offset)).isoformat()}}
                live = {**refs, ref: changed}
                with (patch.object(guard, 'remote_head', side_effect=lambda _root, target: live[target]),
                      patch.object(guard, 'git', return_value=self.main.encode()) as git,
                      patch.object(work_removal.pw.ProductionRemoval, 'pull_requests') as prs,
                      patch.object(pub, 'production_writer') as lock):
                    with self.assertRaisesRegex(ValueError, 'Request expired, withdrawn or superseded'):
                        work_removal.service(self.root, event, SimpleNamespace(token='synthetic'))
                prs.assert_not_called()
                lock.assert_not_called()
                if live[request] == self.main:
                    self.assertEqual(git.call_args.args[-1], ':' + request)
                    self.assertIn('--force-with-lease=' + request + ':' + self.main, git.call_args.args)
                else:
                    git.assert_called_once_with(self.root, 'rev-parse', 'HEAD')

    def test_app_writer_contends_with_actual_git_work_lease(self):
        from tools.production_workspace import release_channel as channel
        from unittest.mock import Mock
        api = Mock(spec=channel.GitHub)
        ref = 'refs/heads/' + pub.release_catalog.LOCK_BRANCH

        def backed(path, **kwargs):
            method = kwargs.get('method', 'GET')
            if path.endswith('/git/ref/' + ref.removeprefix('refs/')):
                owner = guard.remote_head(self.root, ref)
                return {'object': {'sha': owner}} if owner else None
            if path.endswith('/git/refs') and method == 'POST':
                fixtures.git(self.remote, 'update-ref', ref, kwargs['value']['sha'], '0' * 40)
                return {}
            if method == 'DELETE' and path.endswith(ref.removeprefix('refs/')):
                fixtures.git(self.remote, 'update-ref', '-d', ref, self.main)
                return None
            self.fail('Unexpected lease request: ' + path)

        with patch.object(api, 'request', side_effect=backed):
            with pub.catalog_writer(self.root, self.main):
                with patch.object(channel.time, 'monotonic', side_effect=[0, 301]):
                    with self.assertRaisesRegex(ValueError, 'lease busy'):
                        with channel.app_catalog_writer(api, self.main):
                            self.fail('App entered occupied lease')
            with channel.app_catalog_writer(api, self.main):
                with patch.object(writer_wait, 'LIMIT', 0), self.assertRaises(writer_wait.BusyTimeout):
                    with pub.catalog_writer(self.root, self.main):
                        self.fail('Work publisher entered occupied lease')
            self.assertIsNone(guard.remote_head(self.root, ref))
            self.assertFalse((pub.workspace.gitdir(self.root) / pub.CATALOG_OWNER).exists())
            from contextlib import ExitStack
            with ExitStack() as held:
                held.enter_context(channel.app_catalog_writer(api, self.main))
                with patch.object(writer_wait, 'sleep', side_effect=lambda _: held.close()):
                    with pub.catalog_writer(self.root, self.main):
                        self.assertNotEqual(guard.remote_head(self.root, ref), self.main)
            with ExitStack() as held:
                held.enter_context(pub.catalog_writer(self.root, self.main))
                with patch.object(channel.time, 'sleep', side_effect=lambda _: held.close()):
                    with channel.app_catalog_writer(api, self.main):
                        self.assertEqual(guard.remote_head(self.root, ref), self.main)
            self.assertIsNone(guard.remote_head(self.root, ref))

    def test_simultaneous_git_creates_serialize_both_publishers(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier, Event, Lock
        other = self.fixture.work / 'other-writer'
        fixtures.git(self.root, 'worktree', 'add', '--detach', str(other), self.main)
        ref = 'refs/heads/' + pub.release_catalog.LOCK_BRANCH
        barrier, lost, mutex = Barrier(2, timeout=30), Event(), Lock()
        first_push, entered = set(), []
        git = guard.git

        def simultaneous(root, *args, **kwargs):
            if 'push' in args and '--force-with-lease=' + ref + ':' in args:
                with mutex:
                    first = root not in first_push
                    first_push.add(root)
                if first:
                    barrier.wait()
            return git(root, *args, **kwargs)

        def publish(root):
            with writer_wait.observe(status=lambda message: lost.set() if message.startswith('Wartet') else None):
                with pub.catalog_writer(root, self.main):
                    nonce = pub.catalog_claim(pub.workspace.gitdir(root), None)['nonce']
                    self.assertEqual(guard.remote_head(root, ref), nonce)
                    self.assertTrue(lost.wait(30), 'The losing writer must observe actual contention')
                    entered.append(nonce)
                    self.assertEqual(guard.remote_head(root, ref), nonce)
            self.assertIsNone(pub.catalog_claim(pub.workspace.gitdir(root), None))

        with patch.object(guard, 'git', simultaneous), ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(publish, (self.root, other)))
        self.assertEqual(len(set(entered)), 2)
        self.assertIsNone(guard.remote_head(self.root, ref))

    def test_job_claim_binds_generation_secret_and_interrupted_release(self):
        job = 'pz-current'
        owner = dict(operation='retire', job=job, expected=self.main)
        binding = dict(pub.work_refs.EXTERNAL_ASSETS.binding(), id=17)
        state = pub.workspace.gitdir(self.root)
        filename = pub.job_claim_file(job)
        path = state / filename
        ref = 'refs/heads/' + pub.job_branch(job)
        self.assertNotEqual(ref, 'refs/heads/' + pub.job_branch('pz-other'))
        with patch.object(pub, 'delete_ref', side_effect=ConnectionError('offline')), self.assertRaises(ConnectionError):
            with pub.production_writer(self.root, self.main, owner, binding):
                pass
        saved = path.read_bytes()
        nonce = json.loads(saved)['nonce']
        for claimant, generation in ((dict(owner, expected='a'*40), binding), (owner, dict(binding, id=18))):
            with self.assertRaisesRegex(ValueError, 'Different operation owns'):
                with pub.production_writer(self.root, self.main, claimant, generation):
                    self.fail('wrong generation admitted')
        path.write_bytes(current.encoded(dict(json.loads(saved), proof='0' * 32)))
        with self.assertRaisesRegex(ValueError, 'does not own'):
            with pub.production_writer(self.root, self.main, owner, binding):
                self.fail('foreign proof admitted')
        self.assertEqual(guard.remote_head(self.root, ref), nonce)
        path.write_bytes(saved)
        with pub.production_writer(self.root, self.main, owner, binding):
            self.assertNotEqual(guard.remote_head(self.root, ref), nonce)
        self.assertFalse(path.exists())
        self.assertIsNone(guard.remote_head(self.root, ref))
        (state / pub.CATALOG_OWNER).write_bytes(current.encoded(dict(owner=owner, nonce=nonce)))
        with self.assertRaisesRegex(ValueError, 'Old catalog claim'):
            with pub.production_writer(self.root, self.main, owner, binding):
                self.fail('old receipt interpreted as job authority')

    def test_nested_catalog_failure_keeps_job_authority_for_exact_retry(self):
        job = 'pz-current'
        owner = dict(operation='retire', job=job, expected=self.main)
        binding = dict(id=17, anchor=self.main)
        state = pub.workspace.gitdir(self.root)
        job_file = state / pub.job_claim_file(job)
        catalog_file = state / pub.CATALOG_OWNER
        job_ref = 'refs/heads/' + pub.job_branch(job)
        branch = pub.release_catalog.LOCK_BRANCH
        catalog_ref = 'refs/heads/' + branch
        publish, delete = guard.publish, pub.delete_ref

        def fail_inner_acquire(root, target, nonce, expected):
            if target == branch:
                raise ConnectionError('unclear acquisition')
            return publish(root, target, nonce, expected)

        def fail_inner_release(root, ref, expected):
            if ref == catalog_ref:
                raise ConnectionError('interrupted release')
            return delete(root, ref, expected)

        for phase in ('claiming', 'releasing'):
            fault = (patch.object(guard, 'publish', side_effect=fail_inner_acquire) if phase == 'claiming'
                     else patch.object(pub, 'delete_ref', side_effect=fail_inner_release))
            with self.subTest(phase=phase), fault, self.assertRaises(ConnectionError):
                with pub.production_writer(self.root, self.main, owner, binding):
                    self.assertEqual(phase, 'releasing')
            outer, inner = (json.loads(path.read_bytes()) for path in (job_file, catalog_file))
            self.assertEqual((outer['state'], inner['state']), ('acquired', phase))
            self.assertEqual(inner['owner']['job_nonce'], outer['nonce'])
            self.assertEqual(guard.remote_head(self.root, job_ref), outer['nonce'])
            self.assertEqual(guard.remote_head(self.root, catalog_ref), inner['nonce'] if phase == 'releasing' else None)
            if phase == 'claiming':
                fixtures.git(self.remote, 'update-ref', catalog_ref, self.main, '0' * 40)
                with writer_wait.cooperative(), self.assertRaisesRegex(ValueError, 'unresolved private claim'):
                    with pub.production_writer(self.root, self.main, owner, binding):
                        self.fail('Writer admitted under foreign catalog nonce')
                self.assertEqual(guard.remote_head(self.root, catalog_ref), self.main)
                self.assertEqual(json.loads(catalog_file.read_bytes()), inner)
                fixtures.git(self.remote, 'update-ref', '-d', catalog_ref, self.main)
            else:
                remote_head, remote_heads = guard.remote_head, guard.remote_heads
                first_read = True
                def expire(refs):
                    nonlocal first_read
                    if first_read and job_ref in refs:
                        first_read = False
                        raise writer_wait.BusyTimeout('retry deadline')
                def expired_read(root, ref):
                    expire((ref,))
                    return remote_head(root, ref)
                def expired_reads(root, *refs, **kwargs):
                    # The claim observes its lease bundled with main.
                    expire(refs)
                    return remote_heads(root, *refs, **kwargs)
                with (patch.object(guard, 'remote_head', side_effect=expired_read),
                      patch.object(guard, 'remote_heads', side_effect=expired_reads),
                      self.assertRaises(writer_wait.BusyTimeout)):
                    with pub.production_writer(self.root, self.main, owner, binding):
                        self.fail('Late retry admitted')
                self.assertEqual(guard.remote_head(self.root, job_ref), outer['nonce'])
                self.assertEqual(guard.remote_head(self.root, catalog_ref), inner['nonce'])
            with self.assertRaisesRegex(ValueError, 'Different operation owns'):
                with pub.production_writer(self.root, self.main, owner, dict(binding, id=18)):
                    self.fail('Changed generation admitted')
            with pub.production_writer(self.root, self.main, dict(owner, job='pz-other'),
                                       dict(pub.work_refs.EXTERNAL_ASSETS.binding(), id=18)):
                self.assertEqual(guard.remote_head(self.root, job_ref), outer['nonce'])
            with pub.production_writer(self.root, self.main, owner, binding):
                self.assertEqual(guard.remote_head(self.root, job_ref), outer['nonce'])
                active = guard.remote_head(self.root, catalog_ref)
                self.assertEqual(active, json.loads(catalog_file.read_bytes())['nonce'])
                self.assertEqual(active == inner['nonce'], phase == 'claiming')
            for ref, path in ((job_ref, job_file), (catalog_ref, catalog_file)):
                self.assertIsNone(guard.remote_head(self.root, ref))
                self.assertFalse(path.exists())

    def test_slow_catalog_read_and_late_push_never_admit_a_writer(self):
        ref = 'refs/heads/' + pub.release_catalog.LOCK_BRANCH
        read, reads, push = guard.remote_head, guard.remote_heads, guard.publish
        for scenario in ('free-read', 'confirmed-push', 'lost-push', 'final-read'):
            with self.subTest(scenario=scenario):
                clock = [0]
                calls = []
                def delay(name):
                    if name == ref and not calls and scenario == 'free-read':
                        calls.append('poll')
                        clock[0] = 305
                    if name == 'refs/heads/main' and calls == ['push'] and scenario == 'final-read':
                        clock[0] = 305
                def delayed_read(root, name):
                    result = read(root, name)
                    delay(name)
                    return result
                def delayed_reads(root, *names, **kwargs):
                    # A bundled observation is slow for every ref it carries.
                    result = reads(root, *names, **kwargs)
                    for name in names:
                        delay(name)
                    return result
                def delayed_push(*args):
                    self.assertNotEqual(scenario, 'free-read')
                    result = push(*args)
                    calls.append('push')
                    if scenario != 'final-read':
                        clock[0] = 305
                    if scenario == 'lost-push':
                        raise guard.PushUnconfirmed('lost acquisition response')
                    return result
                with (patch.object(writer_wait, 'monotonic', lambda: clock[0]),
                      patch.object(guard, 'remote_head', delayed_read),
                      patch.object(guard, 'remote_heads', delayed_reads),
                      patch.object(guard, 'publish', delayed_push),
                      self.assertRaises(writer_wait.BusyTimeout)):
                    with pub.catalog_writer(self.root, self.main):
                        self.fail('Late acquisition admitted a mutation')
                self.assertEqual(len(calls), 1)
                self.assertIsNone(read(self.root, ref))
                self.assertIsNone(pub.catalog_claim(pub.workspace.gitdir(self.root), None))

    def test_late_unconfirmed_claim_preserves_foreign_ref_and_private_receipt(self):
        clock = [0]
        ref = 'refs/heads/' + pub.release_catalog.LOCK_BRANCH
        def lost(*args):
            fixtures.git(self.remote, 'update-ref', ref, self.main, '0' * 40)
            clock[0] = 305
            raise guard.PushUnconfirmed('Unknown acquisition outcome')
        with (patch.object(writer_wait, 'monotonic', lambda: clock[0]),
              patch.object(guard, 'publish', lost), self.assertRaisesRegex(ValueError, 'unresolved private claim')):
            with pub.catalog_writer(self.root, self.main):
                self.fail('Unconfirmed claim admitted a mutation')
        claim = pub.catalog_claim(pub.workspace.gitdir(self.root), None)
        self.assertEqual(claim['state'], 'claiming')
        self.assertNotEqual(claim['nonce'], self.main)
        self.assertEqual(guard.remote_head(self.root, ref), self.main)

    def test_cooperative_remote_wait_preserves_foreign_lease(self):
        ref = 'refs/heads/' + pub.release_catalog.LOCK_BRANCH
        fixtures.git(self.remote, 'update-ref', ref, self.main, '0' * 40)
        with writer_wait.cooperative():
            for _ in range(2):
                with self.assertRaises(writer_wait.Contended), pub.catalog_writer(self.root, self.main):
                    self.fail('foreign lease admitted')
                self.assertEqual(guard.remote_head(self.root, ref), self.main)
            fixtures.git(self.remote, 'update-ref', '-d', ref, self.main)
            with pub.catalog_writer(self.root, self.main):
                self.assertIsNotNone(guard.remote_head(self.root, ref))
        self.assertIsNone(guard.remote_head(self.root, ref))

    def test_competing_creation_and_ambiguous_or_failed_transport(self):
        ref = 'refs/heads/' + pub.release_catalog.LOCK_BRANCH
        state = pub.workspace.gitdir(self.root)
        original = guard.publish
        calls = []
        def race(*args):
            calls.append(args[2])
            if len(calls) == 1:
                fixtures.git(self.remote, 'update-ref', ref, self.main, '0' * 40)
                raise guard.RefConflict('expected-new race')
            return original(*args)
        def release(_):
            self.assertFalse((state / pub.CATALOG_OWNER).exists())
            fixtures.git(self.remote, 'update-ref', '-d', ref, self.main)
        with patch.object(guard, 'publish', race), patch.object(writer_wait, 'sleep', release):
            with pub.catalog_writer(self.root, self.main):
                self.assertEqual(guard.remote_head(self.root, ref), calls[-1])
        self.assertEqual(len(set(calls)), 2)
        for failure in (guard.PushUnconfirmed('unknown outcome'), PermissionError('access denied')):
            with patch.object(guard, 'publish', side_effect=failure), patch.object(writer_wait, 'sleep') as sleep:
                with self.assertRaises(type(failure)), pub.catalog_writer(self.root, self.main):
                    self.fail('unconfirmed ownership')
                sleep.assert_not_called()
            self.assertIsNone(guard.remote_head(self.root, ref))
            self.assertEqual((state / pub.CATALOG_OWNER).exists(), isinstance(failure, guard.PushUnconfirmed))
            with pub.catalog_writer(self.root, self.main):
                self.assertIsNotNone(guard.remote_head(self.root, ref))
        self.assertFalse((state / pub.CATALOG_OWNER).exists())


    def test_ref_change_after_lease_observation_reaches_the_fresh_gates(self):
        ref = 'refs/heads/' + pub.release_catalog.LOCK_BRANCH
        original = guard.publish
        attempts = []
        def foreign_lease(*args, **kwargs):
            attempts.append(args[2])
            if len(attempts) == 1:
                # Another writer takes the lease after this claim observed it free.
                fixtures.git(self.remote, 'update-ref', ref, self.main, '0' * 40)
            return original(*args, **kwargs)
        def release(_):
            fixtures.git(self.remote, 'update-ref', '-d', ref, self.main)
        with patch.object(guard, 'publish', foreign_lease), patch.object(writer_wait, 'sleep', release):
            with pub.catalog_writer(self.root, self.main):
                self.assertEqual(guard.remote_head(self.root, ref), attempts[-1])
        self.assertEqual(len(set(attempts)), 2)
        self.assertIsNone(guard.remote_head(self.root, ref))
        newer = fixtures.git(self.remote, '-c', 'user.name=Synthetic', '-c', 'user.email=fixture@example.invalid',
                             'commit-tree', self.main + '^{tree}', '-p', self.main, '-m', 'independent main advance')
        def main_advance(*args, **kwargs):
            # Main moves after the observation that admitted the acquisition.
            fixtures.git(self.remote, 'update-ref', 'refs/heads/main', newer, self.main)
            return original(*args, **kwargs)
        with patch.object(guard, 'publish', main_advance):
            with self.assertRaisesRegex(guard.BasisAdvanced, 'after catalog acquisition'):
                with pub.catalog_writer(self.root, self.main):
                    self.fail('stale main observation admitted the writer')
        self.assertIsNone(guard.remote_head(self.root, ref))
        self.assertFalse((pub.workspace.gitdir(self.root) / pub.CATALOG_OWNER).exists())


class PublicationGuardTests(unittest.TestCase):
    def test_capacity_checks_existing_and_new_releases(self):
        capacity = pub.release_catalog.capacity
        rows = [{'tag_name': 'work-prod-' + str(n), 'assets': []} for n in range(398)]
        # A new job must leave room for all three signed app channels.
        with self.assertRaisesRegex(ValueError, 'terminating page'):
            capacity(rows, 1, 'work-prod-new', 1, reserved_apps=len(pub.PRODUCTS))
        capacity(rows[:395], 1, 'work-prod-new', 1, reserved_apps=len(pub.PRODUCTS))
        capacity(rows, 1, 'pw-v1', 7, reserved_apps=0)
        rows.append({'tag_name': 'pw-v1', 'assets': []})
        with self.assertRaisesRegex(ValueError, 'terminating page'):
            capacity(rows, 1, 'pe-v1', 7, reserved_apps=0)
        rows = rows[:100]
        with self.assertRaisesRegex(ValueError, 'metadata budget'):
            capacity(rows, 45, rows[0]['tag_name'], 0, reserved_apps=len(pub.PRODUCTS))
        rows[1]['body'] = 'x' * (4 * 1024**2 - 180000)
        capacity(rows, 1, rows[0]['tag_name'], 1, reserved_apps=0)
        with self.assertRaisesRegex(ValueError, 'metadata page'):
            capacity(rows, 1, rows[0]['tag_name'], 1, reserved_apps=len(pub.PRODUCTS))

    def test_nested_acquisition_has_one_deadline(self):
        now = [0]
        def advance(seconds):
            now[0] += seconds
        with patch.object(writer_wait, 'monotonic', side_effect=lambda: now[0]), patch.object(writer_wait, 'sleep', advance):
            with writer_wait.acquisition(writer_wait.LOCAL) as (local_busy, entered):
                local_busy()
                entered()
                now[0] = 297
                with writer_wait.acquisition(writer_wait.REMOTE) as (busy, _):
                    busy()
                    with self.assertRaises(writer_wait.BusyTimeout):
                        busy()
            self.assertEqual(now[0], 300)

    def test_network_uses_remaining_budget_until_admission(self):
        now = [0]
        with patch.object(writer_wait, 'monotonic', lambda: now[0]):
            with writer_wait.acquisition(writer_wait.REMOTE) as (_, acquired):
                now[0] = 299.75
                remote = 'synthetic-remote'
                with (patch.object(guard, 'REMOTE', remote),
                      patch.object(guard.processes, 'check_output', return_value=b'') as command):
                    self.assertIsNone(guard.remote_head(Path('synthetic-checkout'), 'refs/heads/main'))
                    self.assertEqual(command.call_args.args[0][-2:], [remote, 'refs/heads/main'])
                    self.assertEqual(command.call_args.kwargs['timeout'], 0.25)
                acquired()
                now[0] = 450
                self.assertEqual(writer_wait.io_timeout(180), 180)


class PublisherTransportTests(unittest.TestCase):
    def test_process_adapter_binary_input_exit_and_timeout(self):
        data = bytes(range(256))
        with tempfile.TemporaryDirectory() as tmp:
            git = guard.processes.check_output
            git(['git', 'init', '-q', tmp])
            oid = git(['git', '-C', tmp, 'hash-object', '-w', '--stdin'], input=data).strip().decode()
            self.assertEqual(git(['git', '-C', tmp, 'cat-file', 'blob', oid]), data)
            self.assertNotEqual(guard.processes.run(['git', '-C', tmp, 'rev-parse', '--verify', 'HEAD'],
                                                    capture_output=True).returncode, 0)
        with self.assertRaises(subprocess.TimeoutExpired):
            guard.processes.run([sys.executable, '-c', 'import time; time.sleep(10)'], timeout=0.1)

    @unittest.skipUnless(os.name == 'nt', 'Windows windowed handles')
    def test_windowed_unredirected_stderr_has_its_own_handle(self):
        with patch.object(sys, 'frozen', True, create=True), patch.object(
                subprocess, 'Popen', wraps=subprocess.Popen) as child:
            guard.processes.check_output(['git', '--version'], stderr=None)
            self.assertEqual(child.call_args.kwargs['stderr'], subprocess.DEVNULL)
            self.assertTrue(child.call_args.kwargs['creationflags'] & subprocess.CREATE_NO_WINDOW)

    def test_auth_context_is_explicit_and_workspace_shielding_remains(self):
        with (patch.dict(os.environ, {'GH_TOKEN': 'one', 'GITHUB_TOKEN': 'two'}, clear=True),
              patch.object(github_rest, '_workspace_token', None)):
            with self.assertRaisesRegex(ValueError, 'Conflicting publisher credentials'):
                pub.select_token('env')
            self.assertEqual(pub.select_token('GITHUB_TOKEN'), 'two')
            github_rest.load_workspace_token()
            self.assertNotIn('GH_TOKEN', os.environ)
            self.assertNotIn('GITHUB_TOKEN', os.environ)
            with pub.publisher_auth('env'):
                self.assertEqual(github_rest.publisher_token(), 'one')
                with self.assertRaisesRegex(ValueError, 'credential changed'):
                    with pub.publisher_auth('env', 'different'):
                        self.fail('Unexpected credential change')
            self.assertIsNone(github_rest.publisher_token())
            with patch.object(pub.processes, 'check_output', side_effect=OSError) as gh:
                with self.assertRaisesRegex(ValueError, 'Selected gh login unavailable'):
                    pub.select_token('gh')
                self.assertNotIn('GH_TOKEN', gh.call_args.kwargs['env'])
            with self.assertRaisesRegex(ValueError, 'Missing or invalid publisher credential'):
                with pub.publisher_auth('GH_TOKEN'):
                    self.fail('An absent explicit token fell back to the workspace')

    def test_external_access_requires_a_protected_read_on_the_pinned_repository(self):
        origin = pub.work_refs.external_assets()
        paths = {
            '': dict(full_name=origin.repository, id=origin.repository_id, private=False, permissions={'push': True}),
            'git/commits/' + origin.anchor: {'sha': origin.anchor},
            'actions/permissions': {},
        }
        def read(role, path):
            self.assertEqual(role, origin)
            return paths[path]
        with (patch.object(pub, 'api', return_value=dict(full_name=pub.REPO, id=1381196633)),
              patch.object(pub, 'asset_api', side_effect=read), patch.object(pub, 'asset_head', return_value=origin.anchor)):
            with self.assertRaisesRegex(ValueError, 'administration read'):
                pub.check_asset_access(Path('.'), origin)
            paths['actions/permissions'] = {'enabled': False}
            pub.check_asset_access(Path('.'), origin)
            paths['']['id'] += 1
            with self.assertRaisesRegex(ValueError, 'identity'):
                pub.check_asset_access(Path('.'), origin)

    def test_external_catalog_confirms_absence_with_the_bound_asset_token(self):
        origin = pub.work_refs.external_assets()
        job = 'pz-current'
        tag = 'work-prod-' + job
        binding = dict(id=11, **origin.binding())
        base = 'https://api.github.com/repos/' + origin.repository
        info = dict(full_name=origin.repository, id=origin.repository_id, private=False)
        endpoint = base + '/releases/11'
        inventory = base + '/releases?per_page=100&page=1'

        def lookup(responses):
            calls = []

            def respond(req, **_):
                self.assertEqual(req.get_header('Authorization'), 'Bearer synthetic-asset')
                calls.append(req.full_url)
                value = responses.pop(0)
                if isinstance(value, Exception):
                    raise value
                return BytesIO(json.dumps(value).encode())

            opener = SimpleNamespace(open=respond)
            with (patch.dict(os.environ, {'GITHUB_ACTIONS': 'true', 'PW_ASSET_TOKEN': 'synthetic-asset'}, clear=True),
                  pub.publisher_auth('GH_TOKEN', 'synthetic-work'),
                  patch.object(github_rest, 'build_opener', return_value=opener)):
                result = pub.asset_catalog(origin, job, binding)
            self.assertFalse(responses)
            self.assertEqual(calls, [endpoint, base, inventory])
            return result

        def missing():
            return HTTPError(endpoint, 404, '', {}, BytesIO(b''))

        self.assertEqual(lookup([missing(), info, []]), ([], 0))
        for changed in (dict(full_name='other/assets'), dict(id=1), dict(private=True)):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, 'visibility'):
                lookup([missing(), {**info, **changed}])
        for row in (dict(id=11, tag_name='other'), dict(id=12, tag_name=tag)):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, 'Inconsistent external release visibility'):
                lookup([missing(), info, [row]])
        for error, kind in ((HTTPError(base, 403, '', {}, BytesIO(b'')), 'access'),
                            (HTTPError(base, 429, '', {'Retry-After': '60'}, BytesIO(b'')), 'rate_limit')):
            with self.subTest(kind=kind), self.assertRaises(github_rest.Failure) as failure:
                lookup([missing(), error])
            self.assertEqual(failure.exception.kind, kind)

    def test_role_credentials_are_scoped_and_actions_never_borrows_the_work_token(self):
        origin = pub.work_refs.external_assets()
        with patch.dict(os.environ, {}, clear=True), patch.object(github_rest, '_workspace_token', 'startup'):
            self.assertEqual(github_rest.asset_metadata_token(origin), 'startup')
        with patch.dict(os.environ, {}, clear=True), pub.publisher_auth('env', 'local'):
            self.assertEqual(pub.work_refs.asset_credential(origin), 'local')
        with patch.dict(os.environ, {'GITHUB_ACTIONS': 'true', 'PW_ASSET_TOKEN': 'asset'}, clear=True):
            with pub.publisher_auth('GH_TOKEN', 'work'), pub.publisher_auth('GH_TOKEN', 'work'):
                self.assertEqual(github_rest.publisher_token(), 'work')
                self.assertEqual(pub.work_refs.asset_credential(origin), 'asset')
                self.assertEqual(github_rest.asset_metadata_token(origin), 'asset')
                self.assertNotIn('PW_ASSET_TOKEN', os.environ)
                with self.assertRaisesRegex(ValueError, 'Unbound'):
                    pub.work_refs.asset_credential(pub.work_refs.AssetOrigin('other/assets', 2, 'a' * 40))
            with pub.publisher_auth('GH_TOKEN', 'work'), self.assertRaisesRegex(ValueError, 'Missing'):
                pub.work_refs.asset_credential(origin)
            os.environ['PW_ASSET_TOKEN'] = 'work'
            with self.assertRaisesRegex(ValueError, 'distinct'), pub.publisher_auth('GH_TOKEN', 'work'):
                self.fail('Accepted game credential as Actions asset credential')

    def test_git_remote_uses_token_only_in_ephemeral_subprocess_config(self):
        token = 'synthetic-git-credential'
        with (guard.use_remote_token(token),
              patch.object(guard, 'check_push_url'),
              patch.object(guard.processes, 'check_output', side_effect=[(guard.REMOTE + '\n').encode(), b'']) as run):
            guard.git('.', 'ls-remote', '--refs', '--', guard.REMOTE, 'refs/heads/main')
        (resolve, remote) = run.call_args_list
        self.assertNotIn(token, repr(resolve))
        self.assertNotIn(token, repr(remote.args))
        header = base64.b64encode(('x-access-token:' + token).encode()).decode()
        self.assertNotIn(header, repr(remote.args))
        self.assertIn('Authorization: Basic ' + header, remote.kwargs['env'].values())
        self.assertEqual(remote.kwargs['env']['GIT_TERMINAL_PROMPT'], '0')
        with (guard.use_remote_token(token),
              patch.object(guard, 'check_push_url'),
              patch.object(guard.processes, 'check_output', return_value=b'https://another.invalid/repo\n') as run,
              self.assertRaisesRegex(ValueError, 'Git destination differs')):
            guard.remote_head('.', 'refs/heads/main')
        self.assertEqual(run.call_count, 1)
        rewrite = SimpleNamespace(returncode=0, stdout=b'url.https://other.invalid/.pushinsteadof\nhttps://github.com/\0')
        with (guard.use_remote_token(token), patch.object(guard.processes, 'run', return_value=rewrite),
              patch.object(guard.processes, 'check_output') as network,
              self.assertRaisesRegex(ValueError, 'matching pushInsteadOf')):
            guard.remote_head('.', 'refs/heads/main')
        network.assert_not_called()

    def test_publication_diagnostic_preserves_exception_classes_and_redacts(self):
        ref = 'refs/heads/content/pw/pz-diagnostic'
        target = 'a' * 40
        args = ('push', '--force-with-lease=' + ref + ':', '--', guard.REMOTE, target + ':' + ref)
        cases = [
            (b' ! [rejected] a -> b (stale info)', guard.RefConflict, 'generation_conflict'),
            (b"fatal: Authentication failed for 'https://private.example'", guard.RefAccessDenied, 'authentication'),
            (b"fatal: unable to access 'https://private.example': The requested URL returned error: 403",
             guard.RefAccessDenied, 'access_denied'),
            (b' ! [rejected] a -> b (non-fast-forward)', ValueError, 'non_fast_forward'),
            (b' ! [rejected] a -> b (fetch first)', ValueError, 'other_rejection'),
            (b' ! [remote rejected] a -> b (protected branch hook declined)', ValueError, 'policy_rejected'),
            (b' ! [remote rejected] a -> b (other reason)', ValueError, 'other_rejection'),
            (b'rejected\nAuthorization: Basic synthetic-private\n\xff', ValueError, 'unknown'),
            (b'send-pack: unexpected disconnect while reading sideband packet', guard.PushUnconfirmed,
             'transport_unconfirmed'),
        ]
        for message, error, code in cases:
            with self.subTest(code=code), guard.use_remote_token('synthetic-credential'), patch.object(
                    guard, 'check_push_url'), patch.object(guard.processes, 'check_output', side_effect=[
                    (guard.REMOTE + '\n').encode(), subprocess.CalledProcessError(1, ['git'], stderr=message)]) as run:
                with self.assertRaises(error) as caught:
                    guard.git('.', *args)
                self.assertIs(type(caught.exception), error)
                result = guard.diagnostics.failure(caught.exception)
                self.assertEqual((result['operation'], result['failure']), ('work_publish', code))
                self.assertEqual((result['dispatch'], result['response']), ('begun', 'failure'))
                self.assertEqual(result['refs'], [{'ref': ref, 'expected': None, 'target': target,
                    'before': {'state': 'not_read', 'sha': None}, 'after': {'state': 'not_read', 'sha': None}}])
                public = guard.diagnostics.encoded(result)
                for secret in ('synthetic-private', 'synthetic-credential', 'private.example', 'Authorization'):
                    self.assertNotIn(secret, public)
                self.assertEqual(run.call_count, 2)
        with guard.use_remote_token('synthetic-credential'), patch.object(guard, 'check_push_url'), patch.object(
                guard.processes, 'check_output', side_effect=[
                (guard.REMOTE + '\n').encode(), subprocess.TimeoutExpired(['git'], 1)]) as run:
            with self.assertRaises(guard.PushUnconfirmed) as caught:
                guard.git('.', *args)
            result = guard.diagnostics.failure(caught.exception)
            self.assertEqual((result['dispatch'], result['response'], result['failure']),
                             ('begun', 'none', 'transport_unconfirmed'))
            self.assertEqual(run.call_count, 2)
        self.assertEqual(guard.diagnostics.classify(
            b' ! [rejected] a -> b (stale info)\n ! [remote rejected] c -> d (other reason)'), 'unknown')

    def test_publication_diagnostic_pair_and_existing_readbacks(self):
        work = 'refs/heads/content/pw/pz-diagnostic'
        product = 'refs/heads/content/integrate-pz-diagnostic'
        expected, target, delivered, foreign = ('a' * 40, 'b' * 40, 'c' * 40, 'd' * 40)
        rows = [(work, expected, target), (product, None, delivered)]
        error = subprocess.CalledProcessError(1, ['git'], stderr=(
            b' ! [rejected] a -> b (stale info)\n ! [rejected] c -> d (atomic push failed)'))
        with guard.use_remote_token('synthetic-credential'), patch.object(guard, 'check_push_url'), patch.object(
                guard.processes, 'check_output', side_effect=[(guard.REMOTE + '\n').encode(), error]) as run, patch.object(
                guard, 'remote_refs', side_effect=[(expected + '\t' + work + '\n').encode(), b'',
                (foreign + '\t' + work + '\n').encode(), OSError('private-path')]):
            with self.assertRaises(guard.RefConflict) as caught:
                with guard.publication_scope(rows):
                    self.assertEqual(guard.remote_head('.', work), expected)
                    self.assertIsNone(guard.remote_head('.', product))
                    try:
                        guard.git('.', 'push', '--atomic', '--force-with-lease=' + work + ':' + expected,
                                  '--force-with-lease=' + product + ':', '--', guard.REMOTE,
                                  target + ':' + work, delivered + ':' + product)
                    except guard.RefConflict:
                        self.assertEqual(guard.remote_head('.', work), foreign)
                        with self.assertRaises(OSError):
                            guard.remote_head('.', product)
                        raise
            result = guard.diagnostics.failure(caught.exception)
            self.assertEqual((result['operation'], result['failure']), ('pair_publish', 'generation_conflict'))
            self.assertEqual([r['before']['state'] for r in result['refs']], ['present', 'absent'])
            self.assertEqual([r['after'] for r in result['refs']],
                             [{'state': 'present', 'sha': foreign}, {'state': 'unreadable', 'sha': None}])
            self.assertNotIn('private-path', guard.diagnostics.encoded(result))
            self.assertEqual(run.call_count, 2)

    def test_publication_diagnostic_planned_and_unconfirmed_readback(self):
        ref = 'refs/heads/content/pw/pz-diagnostic'
        expected, target = 'a' * 40, 'b' * 40
        with patch.object(guard, 'remote_refs', return_value=(expected + '\t' + ref + '\n').encode()):
            with self.assertRaises(guard.RefConflict) as caught:
                with guard.publication_scope([(ref, None, target)]):
                    guard.remote_head('.', ref)
                    raise guard.RefConflict('Remote changed')
        result = guard.diagnostics.failure(caught.exception)
        self.assertEqual((result['dispatch'], result['response'], result['failure']),
                         ('planned', 'none', 'generation_conflict'))
        with guard.use_remote_token('synthetic-credential'), patch.object(guard, 'check_push_url'), patch.object(
                guard.processes, 'check_output', side_effect=[(guard.REMOTE + '\n').encode(), b'']), patch.object(
                guard, 'remote_refs', return_value=b''):
            with self.assertRaises(guard.PushUnconfirmed) as caught:
                with guard.publication_scope([(ref, expected, target)]):
                    guard.git('.', 'push', '--force-with-lease=' + ref + ':' + expected, '--', guard.REMOTE,
                              target + ':' + ref)
                    self.assertIsNone(guard.remote_head('.', ref))
                    raise guard.PushUnconfirmed('Readback missing')
        result = guard.diagnostics.failure(caught.exception)
        self.assertEqual((result['response'], result['failure']), ('success', 'readback_unconfirmed'))
        self.assertEqual(result['refs'][0]['after'], {'state': 'absent', 'sha': None})
        result['refs'][0]['after'] = {'state': 'present', 'sha': target}
        self.assertFalse(guard.diagnostics.valid(result))
        result['failure'] = 'transport_unconfirmed'
        self.assertFalse(guard.diagnostics.valid(result))

    def test_claim_readback_preserves_failure_and_later_evidence(self):
        main, nonce, foreign = 'a' * 40, 'b' * 40, 'c' * 40
        branch = pub.release_catalog.LOCK_BRANCH
        ref = 'refs/heads/' + branch
        main_ref = 'refs/heads/main'
        diag = guard.diagnostics

        def run_git(args, **_):
            if 'commit-tree' in args:
                return nonce.encode()
            if 'rev-parse' in args:
                return main.encode()
            return b''

        for first, later, kept in ((None, nonce, True), (None, foreign, False), (None, None, True),
                                   (nonce, None, True), (nonce, foreign, True)):
            with self.subTest(first=first, later=later), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                denied = guard.RefAccessDenied('synthetic-private initial read')
                later_denied = guard.RefAccessDenied('synthetic-private later read')
                claim_reads = iter((None, None, first or denied, later or later_denied))

                def read_ref(_root, *names, **_):
                    rows = b''
                    for name in names:
                        value = main if name == main_ref else next(claim_reads)
                        if isinstance(value, Exception):
                            raise value
                        rows += (value + '\t' + name + '\n').encode() if value else b''
                    return rows

                with (patch.object(pub.workspace, 'gitdir', return_value=root),
                      patch.object(guard, 'remote_refs', side_effect=read_ref) as reads,
                      patch.object(guard, 'check_range', return_value={}),
                      patch.object(guard.processes, 'check_output', side_effect=run_git) as calls,
                      patch('sys.stdout', StringIO()), self.assertRaises(ValueError) as caught):
                    with pub.catalog_writer(root, main):
                        self.fail('Unconfirmed acquisition was admitted')
                if later is None:
                    self.assertIs(caught.exception, later_denied)
                elif first is None:
                    self.assertIs(caught.exception, denied)
                else:
                    self.assertIs(type(caught.exception), InvalidInput)
                    self.assertEqual(str(caught.exception), 'Catalog lease acquisition not confirmed')
                self.assertEqual((root / pub.CATALOG_OWNER).exists(), kept)
                # Lease and main share one advertisement at the claim and at the push gate;
                # both lease readbacks stay separate reads.
                self.assertEqual([call.args[1:] for call in reads.call_args_list],
                                 [(ref, main_ref), (main_ref, ref), (ref,), (ref,)])
                self.assertEqual(sum('push' in call.args[0] for call in calls.call_args_list), 1)
                result = diag.failure(caught.exception)
                self.assertEqual((result['operation'], result['response'], result['failure']),
                                 ('catalog_claim_acquire', 'success', 'readback_unconfirmed'))
                row, = result['refs']
                self.assertEqual(row['after'], diag.observation('unreadable') if first is None
                                 else diag.observation('present', nonce))
                self.assertEqual(row['follow_up'], [diag.observation('unreadable') if later is None
                                                   else diag.observation('present', later)])
                self.assertNotIn('synthetic-private', diag.encoded(result))

                if first is None and later == nonce:
                    with (patch('sys.argv', ['work_publish', 'publish', 'pz-diagnostic', '--expected', main]),
                          patch.dict(os.environ), patch.object(pub, 'select_token', return_value='synthetic'),
                          patch.object(pub, 'push_job', side_effect=caught.exception),
                          patch('sys.stdout', StringIO()) as out, patch('sys.stderr', StringIO()) as err,
                          self.assertRaises(SystemExit) as exited):
                        pub.main()
                    self.assertEqual(exited.exception.code, 1)
                    self.assertEqual(json.loads(out.getvalue()), result)
                    self.assertNotIn('synthetic-private', err.getvalue())
            self.assertFalse(root.exists())

    def test_bundled_ref_reader_matches_single_reads(self):
        """One advertisement gives every ref the verdict of its own remote_head call."""
        env = dict(os.environ, GIT_AUTHOR_NAME='Synthetic', GIT_AUTHOR_EMAIL='fixture@example.invalid',
                   GIT_COMMITTER_NAME='Synthetic', GIT_COMMITTER_EMAIL='fixture@example.invalid')
        main, work, trapped, doubled = ('refs/heads/main', 'refs/heads/content/pw/pz-bundle',
                                        'refs/heads/content/pw/pz-trapped', 'refs/heads/content/pw/pz-doubled')
        tag, missing = 'refs/tags/work-prod-pz-bundle', 'refs/heads/content/integrate-pz-bundle'
        with tempfile.TemporaryDirectory() as tmp:
            remote = Path(tmp) / 'remote.git'
            def git(*args):
                return subprocess.check_output(['git', '-C', str(remote), *args], env=env, text=True).strip()
            subprocess.run(['git', 'init', '-q', '--bare', str(remote)], check=True)
            tree = git('mktree')
            first, second = (git('commit-tree', tree, '-m', name) for name in ('first', 'second'))
            # ls-remote patterns match name endings: a lone suffix hit and an exact name plus a suffix hit.
            for ref, oid in ((main, first), (work, second), (tag, first), ('refs/heads/x/' + trapped, first),
                             (doubled, first), ('refs/heads/x/' + doubled, second)):
                git('update-ref', ref, oid)
            refs = (main, work, trapped, doubled, tag, missing)
            with patch.object(guard, 'REMOTE', str(remote)):
                def single(ref):
                    try:
                        return guard.remote_head(tmp, ref)
                    except ValueError as exc:
                        return str(exc)
                expected = {ref: single(ref) for ref in refs}
                self.assertEqual(expected, {main: first, work: second, trapped: 'Ambiguous remote binding',
                                            doubled: 'Ambiguous remote binding', tag: first, missing: None})
                clean = [ref for ref in refs if expected[ref] != 'Ambiguous remote binding']
                with patch.object(guard, 'remote_refs', wraps=guard.remote_refs) as reads:
                    self.assertEqual(guard.remote_heads(tmp, *clean), tuple(expected[ref] for ref in clean))
                    self.assertEqual(guard.remote_heads(tmp, work, main, work), (second, first, second))
                self.assertEqual(reads.call_count, 2)
                for ref in (trapped, doubled):
                    with self.assertRaisesRegex(ValueError, 'Ambiguous remote binding'):
                        guard.remote_heads(tmp, main, ref, missing)
        for lines in ([f'{"a" * 40}\t{work}', f'{"a" * 40}\t{work}'], [f'{"g" * 40}\t{work}'], [f'{"a" * 40} {work}']):
            raw = ''.join(line + '\n' for line in lines).encode()
            with self.subTest(lines=lines), patch.object(guard, 'remote_refs', return_value=raw):
                with self.assertRaises(ValueError):
                    guard.remote_head('.', work)
                with self.assertRaisesRegex(ValueError, 'Ambiguous remote binding'):
                    guard.remote_heads('.', work)
        for invalid in ((), ('main',), (work + '*',), ('refs/heads/content/pw/pz-[a]',)):
            with self.subTest(invalid=invalid), patch.object(guard, 'remote_refs') as reads:
                with self.assertRaisesRegex(ValueError, 'Exact remote ref names'):
                    guard.remote_heads('.', *invalid)
                reads.assert_not_called()

    def test_blob_batch_returns_show_bytes_and_leaves_other_objects_to_single_reads(self):
        env = dict(os.environ, GIT_AUTHOR_NAME='Synthetic', GIT_AUTHOR_EMAIL='fixture@example.invalid',
                   GIT_COMMITTER_NAME='Synthetic', GIT_COMMITTER_EMAIL='fixture@example.invalid')
        with tempfile.TemporaryDirectory() as tmp:
            def git(*args, data=None):
                return subprocess.check_output(['git', '-C', tmp, *args], input=data, env=env)
            git('init', '-q')
            (Path(tmp) / 'dir').mkdir()
            (Path(tmp) / 'dir/binary.bin').write_bytes(b'\n\x00blob 3\n' + bytes(range(256)))
            (Path(tmp) / 'name with space.json').write_bytes(b'{}\n')
            git('add', '.')
            git('commit', '-qm', 'fixture')
            head = git('rev-parse', 'HEAD').decode().strip()
            specs = [head + ':dir/binary.bin', head + ':name with space.json', head + ':dir', head + ':absent']
            with patch.object(guard, 'git', wraps=guard.git) as calls:
                batch = guard.blob_batch(tmp, specs + specs[:1])
            self.assertEqual(calls.call_count, 1)
            self.assertEqual(set(batch), set(specs[:2]))
            for spec in specs[:2]:
                self.assertEqual(batch[spec], guard.git(tmp, 'show', spec))
            self.assertEqual(guard.blob_batch(tmp, []), {})
            for invalid in (['no-colon'], [head + ':a\nb']):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    guard.blob_batch(tmp, invalid)

    def test_bundled_readback_records_each_bound_ref(self):
        work = 'refs/heads/content/pw/pz-diagnostic'
        product = 'refs/heads/content/integrate-pz-diagnostic'
        expected, target, delivered = 'a' * 40, 'b' * 40, 'c' * 40
        rows = [(work, expected, target), (product, None, delivered)]
        with patch.object(guard, 'remote_refs', return_value=(expected + '\t' + work + '\n').encode()):
            with self.assertRaises(guard.RefConflict) as caught:
                with guard.publication_scope(rows):
                    self.assertEqual(guard.remote_heads('.', work, product, 'refs/heads/main'), (expected, None, None))
                    raise guard.RefConflict('synthetic')
        result = guard.diagnostics.failure(caught.exception)
        self.assertEqual([r['before'] for r in result['refs']],
                         [{'state': 'present', 'sha': expected}, {'state': 'absent', 'sha': None}])
        ambiguous = (expected + '\t' + work + '\n' + delivered + '\trefs/heads/x/' + product + '\n').encode()
        with patch.object(guard, 'remote_refs', return_value=ambiguous):
            with self.assertRaisesRegex(ValueError, 'Ambiguous') as caught:
                with guard.publication_scope(rows):
                    guard.remote_heads('.', work, product)
        result = guard.diagnostics.failure(caught.exception)
        self.assertEqual([r['before']['state'] for r in result['refs']], ['present', 'unreadable'])
        with patch.object(guard, 'remote_refs', side_effect=OSError('private-path')):
            with self.assertRaises(OSError) as caught:
                with guard.publication_scope(rows):
                    guard.remote_heads('.', work, product)
        result = guard.diagnostics.failure(caught.exception)
        self.assertEqual([r['before']['state'] for r in result['refs']], ['unreadable', 'unreadable'])
        self.assertNotIn('private-path', guard.diagnostics.encoded(result))

    def test_http_errors_and_originals_use_the_selected_token(self):
        token = 'synthetic-rest-credential'
        responses = [HTTPError('unused', 401, '', {}, BytesIO(b'')),
                     HTTPError('unused', 403, '', {}, BytesIO(b'')),
                     HTTPError('unused', 404, '', {}, BytesIO(b'')),
                     HTTPError('unused', 403, '', {'Retry-After': '60'}, BytesIO(b'')),
                     OSError('synthetic-rest-credential must never be printed'), BytesIO(b'original')]
        opener = SimpleNamespace(open=lambda req, **_: respond(req))

        def respond(req):
            self.assertEqual(req.get_header('Authorization'), 'Bearer ' + token)
            result = responses.pop(0)
            if isinstance(result, Exception):
                raise result
            return result

        with (pub.publisher_auth('env', token),
              patch.object(github_rest, 'build_opener', return_value=opener)):
            for wanted in ('auth', 'access', 'access', 'rate_limit', 'network'):
                with self.assertRaises(github_rest.Failure) as error:
                    pub.api('releases/11')
                self.assertEqual(error.exception.kind, wanted)
                self.assertIn('GET releases/11', str(error.exception))
                self.assertNotIn(token, str(error.exception))
            self.assertEqual(work_assets.get('/releases/assets/42', 8, binary=True), b'original')
        self.assertIsNone(github_rest.publisher_token())

    def test_remote_record_binds_the_exact_contents_to_its_git_blob(self):
        job = 'pz-current'
        raw = b'{"synthetic": true}'
        result = {'path': current.path(job), 'size': len(raw), 'type': 'file', 'encoding': 'base64',
                  'content': base64.b64encode(raw).decode(),
                  'sha': sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()}
        with patch.object(pub, 'api', return_value=result) as api:
            self.assertEqual(pub.remote_record('a' * 40, job), raw)
            api.assert_called_once_with(f'contents/{current.path(job)}?ref=' + 'a' * 40)
            result['sha'] = 'b' * 40
            with self.assertRaisesRegex(ValueError, 'differ from the Git blob'):
                pub.remote_record('a' * 40, job)
