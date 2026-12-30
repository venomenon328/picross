"""P4-T01: inexpensive source/metadata guards, never build or install an MSI."""
from contextlib import contextmanager, nullcontext
import json
from dataclasses import replace
import subprocess
from types import SimpleNamespace
from pathlib import Path
import tempfile
import unittest
import os
import re
import threading
import uuid
import urllib.error
from unittest.mock import patch, MagicMock
import xml.etree.ElementTree as ET

from tests.release_channel_fixtures import DistributionGitHub, MemoryGitHub
from tools.app_products import PE, PW
from tools.production_workspace import build_installer as installer
from tools.production_workspace.release import release, version_tuple
from tools.production_workspace import payload, release_channel as channel, verify_installer, update_verifier
from tools.production_workspace.update_diagnostic import test_identity

ROOT = Path(__file__).resolve().parents[1]
NS = {'w': installer.NS}


class InstallerContractTests(unittest.TestCase):
    def test_pw_raster_fixture_keeps_committed_marker_and_v3_and_stale_ratings(self):
        from tools.production_workspace.smoke_windows import check_raster_data_tree, git, raster_fixture
        from tools.puzzle_production.catalog_integration import TEST_CATALOG

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            repo = root / 'data'
            commit_id, paths, cases = raster_fixture(repo, root)
            marker, expected = TEST_CATALOG
            self.assertIn(marker, paths)
            self.assertEqual(git(repo, 'show', f'{commit_id}:{marker}'), expected)
            methods = {}
            for puzzle_id in cases:
                path = f'content/authoring/{puzzle_id}/current/record.json'
                raw = git(repo, 'show', f'{commit_id}:{path}')
                record = json.loads(raw)
                difficulty = record['rasters'][0]['difficulty']['file']
                methods[puzzle_id] = json.loads(git(repo, 'show', f'{commit_id}:{difficulty}'))['method']
            self.assertEqual(methods, {'pz-frozen-v3': 'picross-difficulty-orientation-v3',
                                       'pz-frozen-stale': 'picross-difficulty-orientation-v2'})
            from tools.puzzle_production import current_authoring as current
            read = lambda name, limit: git(repo, 'show', f'{commit_id}:{name}')
            current.Checked(cases['pz-frozen-v3'], read)
            with self.assertRaisesRegex(Exception, 'new orientation-v3 analysis required'):
                current.Checked(cases['pz-frozen-stale'], read)
            previous = git(repo, 'rev-parse', 'HEAD^').decode('ascii').strip()
            with self.assertRaisesRegex(RuntimeError, 'anderen Commit'):
                check_raster_data_tree(repo, previous)

    def test_pw_raster_fixture_rejects_invalid_marker_and_foreign_files(self):
        from tests.puzzle_production import current_fixtures
        from tools.production_workspace.smoke_windows import raster_fixture
        from tools.puzzle_production.catalog_integration import TEST_CATALOG
        from tools.puzzle_production.contract import InvalidInput

        checkout = current_fixtures.checkout
        marker = TEST_CATALOG[0]
        marker_error = 'Test-only input cannot enter product catalog'
        for name, raw, error, message in (
            (marker, b'wrong marker\n', InvalidInput, marker_error),
            (marker, None, InvalidInput, marker_error),
            ('content/unexpected', b'foreign', RuntimeError, 'content/unexpected'),
            ('game/data/unexpected.py', b'raise RuntimeError\n', RuntimeError, r'game/data/unexpected\.py'),
        ):
            with self.subTest(path=name, raw=raw), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)

                def modified_checkout(repo):
                    checkout(repo)
                    if raw is None:
                        (repo / name).unlink()
                    else:
                        current_fixtures.put(repo, name, raw)

                with patch.object(current_fixtures, 'checkout', side_effect=modified_checkout):
                    with self.assertRaisesRegex(error, message):
                        raster_fixture(root / 'data', root)

    @unittest.skipUnless(os.name == 'nt', 'Actual Windows kernel mutex regression')
    def test_idle_versus_held_kernel_mutex_without_touching_real_msi(self):
        import ctypes
        from ctypes import wintypes as w
        from tools.production_workspace.install_interlock import _mutex_busy
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateMutexW.argtypes = [ctypes.c_void_p, w.BOOL, w.LPCWSTR]
        kernel.CreateMutexW.restype = w.HANDLE
        kernel.CloseHandle.argtypes = [w.HANDLE]
        kernel.ReleaseMutex.argtypes = [w.HANDLE]
        name = 'Local\\Picross.P4.Test.' + uuid.uuid4().hex
        self.assertFalse(_mutex_busy(name))
        idle = kernel.CreateMutexW(None, False, name)
        try:
            self.assertTrue(idle)
            self.assertFalse(_mutex_busy(name))
        finally:
            kernel.CloseHandle(idle)
        entered, release = threading.Event(), threading.Event()
        def owner():
            handle = kernel.CreateMutexW(None, True, name)
            try:
                entered.set(); release.wait(10)
            finally:
                kernel.ReleaseMutex(handle); kernel.CloseHandle(handle)
        thread = threading.Thread(target=owner); thread.start()
        try:
            self.assertTrue(entered.wait(5))
            self.assertTrue(_mutex_busy(name))
        finally:
            release.set(); thread.join(5)
        self.assertFalse(_mutex_busy(name))

    def test_release_checkout_uses_shallow_bounded_git_without_history_scan(self):
        # The signed published release, not every intermediate Git commit, is version authority.
        for source in ('tools/production_workspace/release.py',
                       'tools/production_workspace/build_windows.py'):
            self.assertNotIn('check_history', (ROOT / source).read_text(encoding='utf-8'))
        for name in ('pe-installer.yml', 'pw-installer.yml'):
            workflow = (ROOT / '.github/workflows' / name).read_text(encoding='utf-8')
            checkouts = workflow.split('      - uses: actions/checkout@')[1:]
            self.assertEqual(len(checkouts), 4, name)
            self.assertNotIn('fetch-depth: 0', workflow)
            for checkout in checkouts:
                self.assertIn('\n        timeout-minutes: 10\n        with:\n', checkout[:210], name)
                self.assertIn('\n          fetch-depth: 1\n', checkout[:400], name)
                self.assertIn('\n          persist-credentials: false\n', checkout[:470], name)

    def test_strict_msi_versions_and_identity(self):
        for invalid in ('01.2.3', '1.0', '1.2.3.4', '1.2.3-rc1', '256.0.0', '1.256.0', '1.0.65536', '0.0.0', '1.2.3\n'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                version_tuple(invalid)
        product = release()
        self.assertIn(product['version'], product['filename'])
        self.assertEqual(product['product_code'], release()['product_code'])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'release.json'
            other = {**product, 'version': '255.255.65535'}
            path.write_text(json.dumps(other))
            updated = release(path)
            self.assertEqual(updated['upgrade_code'], product['upgrade_code'])
            self.assertNotEqual(updated['product_code'], product['product_code'])
            self.assertGreater(version_tuple(updated['version']), version_tuple(product['version']))

    def test_generated_installer_is_per_user_preserves_state_and_refuses_running_or_same_version(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder); (app / 'Picross-Start.exe').write_bytes(b'synthetic')
            (app / 'LICENSES').mkdir(); (app / 'LICENSES/Python.txt').write_text('synthetic')
            root = installer.wix_source(app, release(), app / 'guard.dll').getroot()
            package = root.find('.//w:Package', NS)
            self.assertEqual(package.get('InstallScope'), 'perUser')
            self.assertEqual(package.get('InstallPrivileges'), 'limited')
            self.assertEqual(root.find('.//w:MajorUpgrade', NS).get('Schedule'), 'afterInstallInitialize')
            self.assertIn('NOT SAMEVERSION', root.find('.//w:Product/w:Condition', NS).text)
            self.assertEqual(root.find('.//w:UpgradeVersion', NS).get('IncludeMaximum'), 'yes')
            check = root.find('.//w:InstallExecuteSequence/w:Custom', NS)
            self.assertEqual(check.get('Before'), 'InstallValidate')
            self.assertEqual(check.text, '1')  # Includes fresh install, upgrade AND uninstall.
            self.assertIsNone(root.find('.//w:RemoveFile', NS))
            self.assertEqual(len(root.findall('.//w:File', NS)), 2)
            self.assertTrue(all(e.get('Root') == 'HKCU' for e in root.findall('.//w:RegistryValue', NS)))
            text = ET.tostring(root).decode()
            self.assertNotIn('PicrossProductionWorkspace/.launcher', text)
            guard = (ROOT / 'tools/production_workspace/packaging/Guard.cs').read_text()
            self.assertIn('RmGetList', guard)
            self.assertIn('FileShare.None', guard)
            self.assertNotIn('RmShutdown(', guard)

    def test_release_workflow_is_isolated_and_write_access_is_gated(self):
        workflow = (ROOT / '.github/workflows/pw-installer.yml').read_text()
        triggers = workflow.split('\non:\n', 1)[1].split('\npermissions:', 1)[0]
        self.assertIn('workflow_dispatch:', triggers)
        self.assertNotIn('inputs:', triggers)
        self.assertIn('workflow_run:', triggers)
        self.assertIn('workflows: [Package CI]', triggers)
        self.assertIn("vars.PW_RELEASE_ENABLED == 'true'", workflow)
        self.assertIn("vars.PW_UPDATE_SIGNING_ENABLED == 'true'", workflow)
        self.assertEqual(workflow.count('environment: pw-app-release'), 1)
        self.assertEqual(workflow.count('secrets.PW_UPDATE_SIGNING_KEY'), 1)
        self.assertNotIn('secrets.PW_UPDATE_SIGNING_KEY', workflow.split('\n  publish:', 1)[0])
        self.assertIn("needs.publication-gate.outputs.authorized == 'true'", workflow)
        self.assertIn("github.event_name == 'workflow_run' && github.ref == 'refs/heads/main'", workflow)
        self.assertNotIn('\n      contents: write', workflow)
        self.assertIn("vars.PW_DISTRIBUTION_ENABLED == 'true'", workflow)
        self.assertIn('repositories: picross-pw', workflow)
        self.assertEqual(workflow.count('PW_RECOVERY_PLAN_SHA256: ${{ vars.PW_RECOVERY_PLAN_SHA256 }}'), 2)
        self.assertEqual(workflow.count('permission-contents: write'), 1)
        self.assertNotIn('permission-contents: write', workflow.split('\n  publish:', 1)[0])
        self.assertIn('-m tools.production_workspace.verify_installer', workflow)
        self.assertIn('--compare-build', workflow)
        self.assertNotIn('smoke-user.ps1', workflow)
        for forbidden in ('pull_request:', 'push:', 'schedule:', 'workflow_call:'):
            self.assertNotIn(forbidden, triggers)
        for path in (ROOT / '.github/workflows/ci-modular.yml', ROOT / 'tools/ci_modular.py'):
            self.assertNotIn('build_installer', path.read_text())
            self.assertNotIn('smoke_installer', path.read_text())

    def test_build_version_is_injected_without_changing_start_anchor(self):
        before = channel.release.__globals__['SOURCE'].read_bytes()
        product = release(version='0.1.1')
        self.assertEqual(product['version'], '0.1.1')
        self.assertEqual(product['upgrade_code'], release()['upgrade_code'])
        self.assertNotEqual(product['product_code'], release()['product_code'])
        self.assertEqual(channel.release.__globals__['SOURCE'].read_bytes(), before)
        for version in ('0.0.9', '1.0.0', '0.2.0', '0.1.65536'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                release(version=version)

    def test_checksum_producer_uses_canonical_bytes_on_windows_and_linux(self):
        with tempfile.TemporaryDirectory() as folder:
            msi = Path(folder) / 'synthetic.msi'
            msi.write_bytes(b'Synthetic MSI bytes')
            checksum = installer.write_checksum(msi)
            raw = (msi.parent / (msi.name + '.sha256')).read_bytes()
            self.assertEqual(raw, (checksum + '  synthetic.msi\n').encode('utf-8'))
            self.assertNotIn(b'\r', raw)


class DistributionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='iso-d-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def origin(self, name, files=None):
        root = self.root / name
        root.mkdir()
        self.git(root, 'init', '-q')
        for path, data in (files or {'marker': name.encode()}).items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.git(root, 'add', '.')
        self.git(root, 'commit', '-qm', name)
        return root, self.git(root, 'rev-parse', 'HEAD')

    def git(self, root, *args):
        return subprocess.check_output(
            ['git', '-c', 'core.autocrlf=false', '-c', 'user.name=ISO D', '-c',
             'user.email=iso-d@example.invalid', *args], cwd=root, text=True, stderr=subprocess.PIPE).strip()

    def setup_channels(self):
        # Replay the historical takeover with synthetic repositories and no later cuts.
        self.enterContext(patch.object(channel, 'BUILD_CUT', {'pe': None, 'pw': None}))
        read = lambda path: payload.git(ROOT, 'show', 'HEAD:' + path)
        methods = payload.pw_method_files(read)
        source, source_sha = self.origin('source', {
            name: read(name) for name in methods | {'tools/app_products.py'}})
        source_api = MemoryGitHub()
        source_api.source = source_sha
        source_api.run['head_sha'] = source_sha
        channels, roots, floors = [], {}, {}
        for app in (PW, PE):
            path, anchor = self.origin(app.key)
            app = replace(app, distribution=replace(app.distribution, anchor=anchor))
            with self.assertRaises(subprocess.CalledProcessError):
                self.git(path, 'cat-file', '-e', source_sha)
            target = DistributionGitHub(app, git_root=path)
            trust, secret = test_identity(app=app)
            roots[app.key] = trust
            build = self.root / (app.key + '-candidate')
            build.mkdir()
            context = SimpleNamespace(api=source_api, root=build, trust=trust)
            floor = '.'.join(map(str, (*app.line, 10)))
            _, old = AppReleaseTests.candidate(context, floor, app=app)
            files = {name: (build / name).read_bytes() for name in old['assets']}
            raw, signature = update_verifier._sign(old, files, secret, trust, app=app)
            entry = source_api.request(channel.PREFIX + '/releases', method='POST', value={
                'draft': True, 'tag_name': old['tag'], 'target_commitish': source_sha, 'prerelease': False})
            endpoint = channel.PREFIX + f'/releases/{entry["id"]}'
            for name, data in {**files, channel.MANIFEST: raw, update_verifier.SIGNATURE: signature}.items():
                source_api.request(endpoint + '/assets?name=' + name, method='POST', raw=data)
            source_api.request(endpoint, method='PATCH', value={'draft': False})
            floors[app.key] = (entry['id'], old['tag'], channel.digest(raw), channel.digest(signature))
            channels.append((app, target, context, secret))
        source_api.writes.clear()
        # Substitute only the role pins for the two synthetic Git origins.
        product_pins = patch.multiple(payload, PW=channels[0][0], PE=channels[1][0])
        product_pins.start()
        self.addCleanup(product_pins.stop)
        trust_patch = patch.object(update_verifier, 'production_trust', side_effect=lambda *, app: roots[app.key])
        trust_patch.start()
        self.addCleanup(trust_patch.stop)
        self.addCleanup(self.assertEqual, source_api.writes, [])
        floor_patch = patch.dict(channel.TAKEOVER, floors)
        floor_patch.start()
        self.addCleanup(floor_patch.stop)
        return source, source_api, channels

    def prepare(self, source, api, channel_info):
        app, target, context, _ = channel_info
        api.app = app
        plan = channel.plan(api, source, api.source, 9, app=app, target=target)
        generated, manifest = AppReleaseTests.candidate(
            context, plan['version'], previous=plan['authority'], app=app, separated=True,
            inventory=payload.fingerprint(source, app=app))
        self.assertEqual(generated, plan)
        return plan, manifest

    def publish(self, api, channel_info, plan):
        app, target, context, secret = channel_info
        return channel.publish(api, context.root, plan, enabled=True, signing_enabled=True,
                               secret=secret, app=app, target=target)

    def test_manual_minor_cut_and_signed_followup(self):
        from tools.production_workspace import helper_diagnostic, update_client
        for app in (PW, PE):
            with self.subTest(product=app.key):
                first, second = ('0.7.95', '0.7.96') if app == PW else ('0.7.69', '0.7.70')
                with self.assertRaises(ValueError):
                    release(version=app.build_version(-1), app=app)
                old, identity, raw_hash = channel.BUILD_CUT[app.key]
                prior = {'id': identity, 'sha256': raw_hash, 'manifest': {
                    'version': old, 'payload_fingerprint': 'old', 'distribution': app.distribution.binding()}}
                self.assertEqual(channel.plan_version({'sha256': 'changed'}, prior, app=app), first)
                with (patch.object(channel, 'git', side_effect=[b'a' * 40, b'']),
                      patch.object(channel, 'fingerprint', return_value={'sha256': 'changed'}),
                      patch.object(channel, 'legacy_authority', return_value=prior)):
                    dispatch = channel.plan(None, self.root, 'a' * 40, app=app, target=app.distribution)
                self.assertTrue(dispatch['diagnostic'])
                self.assertEqual(dispatch['version'], second)
                with self.assertRaises(ValueError):
                    channel.plan_version({'sha256': 'changed'}, dict(prior, id=1), app=app)
                self.assertEqual(release(version=old, app=app)['upgrade_code'],
                                 release(version=first, app=app)['upgrade_code'])
                trust, secret = test_identity(app=app)
                context = SimpleNamespace(api=MemoryGitHub(app=app), root=self.root, trust=trust)
                rows = [{'id': identity, 'tag_name': app.prefix + old, 'draft': False, 'prerelease': False}]
                for version in (first, second):
                    _, manifest = AppReleaseTests.candidate(context, version, app=app, separated=True)
                    files = {n: (self.root / n).read_bytes() for n in manifest['assets']}
                    raw, sig = update_verifier._sign(manifest, files, secret, trust, app=app)
                    candidate = update_verifier._verify(raw, sig, files, trust, app=app)
                    with self.assertRaises(ValueError):
                        update_verifier.assess_update(candidate, old, app=app)
                    cancel = threading.Event()
                    if version == first:
                        transport = helper_diagnostic.SyntheticChannel(raw, sig, files, app=app)
                        with self.assertRaisesRegex(ValueError, 'manually via MSI'):
                            update_client._discover(old, cancel, transport,
                                lambda data, signature: update_verifier._verify_metadata(
                                    data, signature, trust, app=app), app=app)
                        self.assertEqual(len(transport.calls), 5)
                        self.assertFalse(any(url.endswith('.msi') for url in transport.calls))
                    else:
                        _, metadata, assets = helper_diagnostic.discover_patch(
                            raw, sig, files, trust, cancel, app=app)
                        self.assertEqual(metadata.binding, candidate.binding)
                        self.assertEqual(set(assets), set(files) | {'manifest.json', 'manifest.sig.json'})
                    rows.append(dict(rows[0], id=len(rows), tag_name=app.prefix + version))
                    previous = {'manifest': manifest}
                    self.assertIsNone(channel.plan_version({'sha256': manifest['payload_fingerprint']},
                                                           previous, app=app))
                    if version == first:
                        self.assertEqual(channel.plan_version({'sha256': 'changed'}, previous, app=app), second)
                    else:
                        self.assertEqual(update_verifier.assess_update(candidate, first, app=app), 'update')
                transport = MagicMock()
                transport.read.return_value = payload.canonical(rows[::-1])
                self.assertEqual(update_client.latest_release(transport, None, 60, app=app), rows[-1])
                transport.read.return_value = payload.canonical([rows[0], rows[2]])
                self.assertEqual(update_client.latest_release(transport, None, 60, app=app), rows[2])
                for bad in (rows + [rows[1]], rows + [dict(rows[0], id=88, tag_name=app.prefix + '0.8.0')]):
                    transport.read.return_value = payload.canonical(bad)
                    with self.assertRaises(ValueError):
                        update_client.latest_release(transport, None, 60, app=app)

    def test_pe_diagnostic_resumes_only_after_synthetic_read_failure(self):
        from tools.puzzle_editor import diagnostic
        trust, _ = test_identity(app=PE)
        context = SimpleNamespace(api=MemoryGitHub(app=PE), root=self.root, trust=trust)
        plan, _ = AppReleaseTests.candidate(context, PE.build_version(1), app=PE, separated=True)
        with (patch.object(channel, 'git', side_effect=[context.api.source.encode(), b'']),
              patch.object(channel, 'fingerprint', return_value={'sha256': plan['payload_fingerprint']})):
            self.assertTrue(diagnostic.signatures(self.root, self.root)['partial_upload_resume'])

    def test_minor_inventory_respects_frozen_history_and_first_patch(self):
        for app in (PW, PE):
            old, identity, raw_hash = channel.BUILD_CUT[app.key]
            floor = version_tuple(channel.TAKEOVER[app.key][1].removeprefix(app.prefix))[2]
            history = {app.prefix + old.rsplit('.', 1)[0] + '.' + str(i)
                       for i in range(floor + 1, version_tuple(old)[2] + 1) if app != PE or i != 66}
            bindings = {app.prefix + old: (identity, raw_hash)}
            first, second = app.prefix + app.build_version(), app.prefix + app.build_version(1)
            self.assertEqual(channel.distribution_sequence(app, history, bindings), (app.prefix + old, first))
            self.assertEqual(channel.distribution_sequence(app, history | {first}, bindings), (first, second))
            for bad in (history - {app.prefix + old}, history | {second},
                        history | {app.prefix + app.build_version(-1)}, history | {first, app.prefix + app.build_version(2)},
                        history | {app.prefix + old.rsplit('.', 1)[0] + '.100'}):
                with self.assertRaises(ValueError):
                    channel.distribution_sequence(app, bad, bindings)
            with self.assertRaises(ValueError):
                channel.distribution_sequence(app, history, {})

    def pw_recovery(self):
        api, target = MemoryGitHub(), DistributionGitHub(PW)
        trust, secret = test_identity(app=PW)
        self.enterContext(patch.object(update_verifier, 'production_trust', return_value=trust))
        ctx = SimpleNamespace(api=api, root=self.root, trust=trust)
        anchor = PW.distribution.anchor
        prefix = channel.repository_prefix(target)
        pins = []
        for number in (129, 130):
            plan, m = AppReleaseTests.candidate(ctx, f'0.7.{number}', separated=True)
            files = {n: (self.root / n).read_bytes() for n in m['assets']}
            raw, sig = update_verifier._sign(m, files, secret, trust, app=PW)
            tag = m['tag']
            entry = target.request(prefix + '/releases', method='POST', value=dict(
                tag_name=tag, name=tag, target_commitish=anchor, draft=True, prerelease=False,
                body=channel.draft_body(PW, m, raw, sig, plan)))
            identity = entry['id']
            pins.append((identity, channel.digest(raw), channel.digest(sig)))
            path = prefix + f'/releases/{identity}'
            for name, data in {**files, channel.MANIFEST: raw, update_verifier.SIGNATURE: sig}.items():
                target.request(path + '/assets?name=' + name, method='POST', raw=data)
            target.reservations[f'{tag}/{identity}/{channel.digest(raw)}'] = anchor
            target.tags[tag] = anchor
            if number == 129:
                target.request(path, method='PATCH', value={'draft': False})
        historical = target.entries[-1]
        self.enterContext(patch.multiple(channel, PW_BASE=pins[0], PW_RESERVED=pins[1],
            PW_TRUST=plan['trust_sha256'], PW_DRAFT_ASSETS={a['name']: a['id'] for a in historical['assets']}))
        # Earlier releases supply only catalog rows and reservations.
        for n in range(68, 129):
            tag = f'pw-v0.{1 if n < 95 else 7}.{n}'
            identity, sha = (channel.BUILD_CUT['pw'][1:] if n == 94 else (n, 'a' * 64))
            target.entries.append(dict(target.entries[0], tag_name=tag, name=tag, id=identity, assets=[]))
            target.tags[tag] = anchor
            target.reservations[f'{tag}/{identity}/{sha}'] = anchor
        previous, draft, pending = channel.distribution_inventory(target, PW)
        self.assertEqual((draft, pending), (None, None))
        self.assertIsNone(channel.plan_version({'sha256': m['payload_fingerprint']}, previous, app=PW))
        self.assertEqual(channel.plan_version({'sha256': 'changed'}, previous, app=PW), '0.7.131')
        rows = [{'file': 'next.py', 'mode': '100644', 'bytes': 1, 'sha256': '1' * 64}]
        inputs = {'format': 'picross-app-inputs-v1', 'sha256': channel.digest(payload.canonical(rows)), 'files': rows}
        planned, _ = AppReleaseTests.candidate(ctx, '0.7.131', previous, separated=True, inventory=inputs)
        target.journal.clear()
        return api, (PW, target, ctx, secret), planned

    def test_pw_recovery_guards_before_signing(self):
        api, info, plan = self.pw_recovery()
        target = info[1]
        base, draft = target.entries[:2]
        with patch.object(update_verifier, 'sign_candidate', side_effect=AssertionError):
            for value in ('', '0' * 64):
                with patch.dict(os.environ, PW_RECOVERY_PLAN_SHA256=value), self.assertRaisesRegex(ValueError, 'approval'):
                    self.publish(api, info, plan)
            self.enterContext(patch.dict(os.environ, PW_RECOVERY_PLAN_SHA256=channel.digest(payload.canonical(plan))))
            for row, key, wrong in (
                    (api.run, 'run_attempt', 2), (api.run, 'head_sha', 'b' * 40), (base, 'id', 333),
                    (draft, 'name', 'other'), (draft, 'draft', False), (draft, 'published_at', 'now'),
                    (draft, 'id', 444), (draft, 'target_commitish', 'b' * 40), (draft, 'body', 'other source'),
                    (draft['assets'][0], 'id', 777), (target.tags, draft['tag_name'], 'b' * 40),
                    (target.reservations, 'pw-v0.7.132/123/' + 'a' * 64, PW.distribution.anchor)):
                with self.subTest(field=key), patch.dict(row, {key: wrong}), self.assertRaises(ValueError):
                    self.publish(api, info, plan)
            for asset in draft['assets']:
                with patch.dict(target.blobs, {asset['id']: b'bad'}), self.assertRaises(ValueError):
                    self.publish(api, info, plan)
            for missing in (draft, target.entries[-1]):
                with patch.object(target, 'entries', [r for r in target.entries if r != missing]), self.assertRaises(ValueError):
                    self.publish(api, info, plan)
            for refs in (target.tags, target.reservations):
                with patch.dict(refs), self.assertRaises(ValueError):
                    del refs[next(k for k in refs if k.startswith(draft['tag_name']))]
                    self.publish(api, info, plan)
            with self.assertRaises(ValueError):
                channel.distribution_authority(api, target, PE)
        self.assertEqual(target.journal, [])

    def test_pw_recovery_public_gate_claim_race_and_continuation(self):
        api, info, plan = self.pw_recovery()
        target = info[1]
        original = target.entries[1]
        with patch.object(target, 'token', None), patch.object(target, 'asset', side_effect=lambda a: target.blobs[a['id']]):
            with patch.dict(os.environ, PW_RECOVERY_PLAN_SHA256=''), self.assertRaisesRegex(ValueError, 'approval'):
                channel.authorize(api, self.root, plan, enabled=True, signing_enabled=True, target=target)
            self.enterContext(patch.dict(os.environ, PW_RECOVERY_PLAN_SHA256=channel.digest(payload.canonical(plan))))
            self.assertEqual(channel.authorize(api, self.root, plan, enabled=True, signing_enabled=True,
                                               target=target), (None, None))
        with patch.object(target, 'catalog_owner', 'b' * 40), self.assertRaisesRegex(ValueError, 'busy'):
            self.publish(api, info, plan)
        self.assertEqual(target.journal, [])
        request = target.request

        def race(path, **options):
            result = request(path, **options)
            if options.get('upload'):
                original['body'] = 'changed'
            return result

        with patch.dict(original), patch.object(target, 'request', side_effect=race), self.assertRaises(ValueError):
            self.publish(api, info, plan)
        partial = target.entries[-1]
        self.assertEqual(len(partial['assets']), 1)
        self.assertIsNone(target.catalog_owner)
        target.journal.clear()
        with patch.dict(partial, body='foreign'), self.assertRaises(ValueError):
            self.publish(api, info, plan)
        self.assertEqual(target.journal, [])
        target.failure = ('PATCH', f"/releases/{partial['id']}")
        self.publish(api, info, plan)
        self.assertEqual(sum(m == 'PATCH' for m, _, _ in target.journal), 1)
        self.assertTrue(original['draft'])
        with patch.object(target, 'token', None), patch.object(target, 'asset', side_effect=lambda a: target.blobs[a['id']]):
            latest, draft, reserved = channel.distribution_inventory(target, PW)
        self.assertEqual((latest['manifest']['version'], draft, reserved), ('0.7.131', None, None))
        self.assertEqual(channel.plan_version({'sha256': 'changed'}, latest, app=PW), '0.7.132')
        with patch.dict(original, name='changed'), self.assertRaises(ValueError):
            channel.distribution_inventory(target, PW)

    def test_pw_claim_generation_and_preflight_failure_stop_writes(self):
        api, info, plan = self.pw_recovery()
        target = info[1]
        request = target.request
        self.enterContext(patch.dict(os.environ, PW_RECOVERY_PLAN_SHA256=channel.digest(payload.canonical(plan))))

        def lose_claim(path, **options):
            result = request(path, **options)
            if path.endswith('/git/refs') and options.get('method') == 'POST':
                target.catalog_owner = 'b' * 40
            return result

        with patch.object(target, 'request', side_effect=lose_claim), self.assertRaisesRegex(ValueError, 'owned'):
            self.publish(api, info, plan)
        self.assertEqual(target.catalog_owner, 'b' * 40)
        self.assertEqual([m for m, _, _ in target.journal], ['POST', 'POST'])
        target.catalog_owner = None
        target.journal.clear()

        def revoke(path, **options):
            result = request(path, **options)
            if options.get('upload'):
                os.environ['PW_RECOVERY_PLAN_SHA256'] = ''
                target.journal.clear()
            return result

        with patch.object(target, 'request', side_effect=revoke), self.assertRaisesRegex(ValueError, 'approval'):
            self.publish(api, info, plan)
        self.assertEqual([m for m, _, _ in target.journal], ['DELETE'])
        self.assertEqual(len(target.entries[-1]['assets']), 1)

    def test_pw_ref_readback_repeats_only_missing_observations(self):
        target = DistributionGitHub(PW)
        anchor = PW.distribution.anchor
        for ref in ('refs/tags/pw-v0.7.131', channel.RESERVATION_PREFIX + 'pw-v0.7.131/3/' + '1' * 64):
            own = {'ref': ref, 'object': {'type': 'commit', 'sha': anchor}}
            for error in (None, RuntimeError('lost response')):
                for reads in ([None, None, own], [None] * 3, [dict(own, ref='foreign')],
                              [dict(own, object={'type': 'commit', 'sha': '0' * 40})]):
                    write = MagicMock(side_effect=error)
                    with patch.object(target, 'request', side_effect=[None, *reads]) as get, patch('time.sleep'):
                        if reads[-1] == own:
                            channel.confirm_distribution_ref(target, ref, anchor, write)
                        else:
                            with self.assertRaises(ValueError):
                                channel.confirm_distribution_ref(target, ref, anchor, write)
                        write.assert_called_once()
                        self.assertEqual(get.call_count, len(reads) + 1)

    def test_sparse_catalog_reservations_duplicates_and_paging(self):
        from tools.app_products import PG
        from tools.production_workspace import update_client

        def row(tag, identity):
            return dict(id=identity, tag_name=tag, draft=False, prerelease=False)

        transport = MagicMock()
        for app, reserved in ((PW, '0.7.130'), (PE, '0.2.66'), (PG, '0.1.126'),
                              (PG, '0.1.127'), (PG, '0.1.129')):
            latest = row(app.prefix + app.build_version(100), 1)
            for other in (row(app.prefix + reserved, 2), row(latest['tag_name'], 2),
                          row(app.prefix + app.build_version(), 1), dict(latest, id=3, prerelease=True)):
                transport.read.return_value = payload.canonical([latest, other])
                with self.subTest(other=other), self.assertRaises(ValueError):
                    update_client.latest_release(transport, None, 60, app=app)

        full = payload.canonical([row(f'pw-v0.7.{n}', n) for n in range(200, 300)])
        for last in (TimeoutError(), payload.canonical([row('pw-v0.7.200', 400)])):
            transport.read.side_effect = [full, last]
            with self.assertRaises((TimeoutError, ValueError)):
                update_client.latest_release(transport, None, 60)
        transport.read.side_effect = [full, payload.canonical([row('pw-v0.7.1000', 400)])]
        self.assertEqual(update_client.latest_release(transport, None, 60)['id'], 400)

    def test_sparse_signed_updates_and_staging(self):
        from tools.app_products import PG
        from tools.game_app.update_diagnostic import GameChannel
        from tools.production_workspace import helper_diagnostic, update_client
        from tools.production_workspace.update_storage import Stage

        cancel = threading.Event()
        for app, local, version in ((PW, '0.7.131', '0.7.132'), (PW, '0.7.140', '0.7.200'),
                                    (PE, '0.7.140', '0.7.200'), (PG, '0.6.140', '0.6.200')):
            with self.subTest(product=app.key, version=version):
                trust, secret = test_identity(app=app)
                context = SimpleNamespace(api=MemoryGitHub(app=app), root=self.root, trust=trust)

                def signed(number):
                    _, manifest = AppReleaseTests.candidate(context, number, app=app, separated=app != PG)
                    files = {n: (self.root / n).read_bytes() for n in manifest['assets']}
                    raw, sig = update_verifier._sign(manifest, files, secret, trust, app=app)
                    return (GameChannel(raw, sig, files) if app == PG else
                            helper_diagnostic.SyntheticChannel(raw, sig, files, app=app))

                transport = signed(version)
                transport.rows = [transport.row]
                with patch.object(update_verifier, 'production_trust', return_value=trust):
                    def discover(number, installation=None):
                        return update_client.discover(number, cancel, transport=transport,
                                                      installation=installation, app=app)

                    metadata, assets = discover(local)
                    self.assertEqual(metadata.version, version)
                    stage = Stage(self.root / '.updates')
                    try:
                        candidate = update_client.download(metadata, assets, stage, cancel, transport=transport, app=app)
                        self.assertEqual(candidate.binding, metadata.binding)
                        for name, data in transport.files.items():
                            self.assertEqual((stage.path / name).read_bytes(), data)
                    finally:
                        stage.cleanup()
                    self.assertFalse(stage.path.exists())
                    if local != '0.7.131':
                        continue
                    previous = signed(local)
                    transport = previous
                    manifest = channel.strict_json(previous.files['manifest.json'])
                    identity = SimpleNamespace(version=local, commit=manifest['source_commit'],
                                               payload_fingerprint=manifest['payload_fingerprint'],
                                               product_code=manifest['product_code'], upgrade_code=manifest['upgrade_code'])
                    self.assertEqual(discover(local, identity)[0].version, local)
                    with self.assertRaises(ValueError):
                        discover(local)
                    with self.assertRaises(ValueError):
                        discover(version)
                    with patch.object(identity, 'commit', '0' * 40), self.assertRaises(update_client.InstallationMismatch):
                        discover(local, identity)
                    # A valid lower offer cannot rescue an invalid higher one.
                    transport = signed(version)
                    transport.rows.append(dict(previous.row, id=2, url=previous.base + '/releases/2'))
                    transport.files['manifest.sig.json'] = b'!' * len(transport.files['manifest.sig.json'])
                    with self.assertRaises(ValueError):
                        discover('0.7.128')
                    self.assertFalse(any('pw-v0.7.131' in url or url.endswith('.msi') for url in transport.calls))

    def test_pe_permanent_reservation_across_public_and_private_views(self):
        self.enterContext(patch.object(channel, 'BUILD_CUT', {'pe': None, 'pw': None}))
        from tools.production_workspace import update_client
        api, target = MemoryGitHub(app=PE), DistributionGitHub(PE)
        trust, secret = test_identity(app=PE)
        context = SimpleNamespace(api=api, root=self.root, trust=trust)
        info = PE, target, context, secret
        hashes = []
        anchor = PE.distribution.anchor
        with patch.object(update_verifier, 'production_trust', return_value=trust), patch.dict(
                channel.TAKEOVER, pe=(1, 'pe-v0.2.64', 'unused', 'unused')):
            for patch_number in (65, 66):
                original, v = AppReleaseTests.candidate(context, f'0.2.{patch_number}', app=PE, separated=True)
                files = {n: (self.root / n).read_bytes() for n in v['assets']}
                raw, sig = update_verifier._sign(v, files, secret, trust, app=PE)
                prefix = channel.repository_prefix(target)
                entry = target.request(prefix + '/releases', method='POST', value=dict(
                    tag_name=v['tag'], name=v['tag'], target_commitish=anchor, draft=True, prerelease=False,
                    body=channel.draft_body(PE, v, raw, sig, original)))
                identity = entry['id']
                hashes.append((identity, channel.digest(raw)))
                path = prefix + f'/releases/{identity}'
                for n, b in {**files, channel.MANIFEST: raw, update_verifier.SIGNATURE: sig}.items():
                    target.request(path + '/assets?name=' + n, method='POST', raw=b)
                target.reservations[f"{v['tag']}/{identity}/{channel.digest(raw)}"] = anchor
                target.tags[v['tag']] = anchor
                if patch_number == 65:
                    target.request(path, method='PATCH', value={'draft': False})

            def inventory():
                return channel.distribution_inventory(target, PE)

            with patch.multiple(channel, PE_BASE=hashes[0], PE_RESERVED=hashes[1],
                                PE_SIGNATURE=channel.digest(sig), PE_TRUST=original['trust_sha256']):
                previous, draft, pending = inventory()
                self.assertIsNone(draft)
                self.assertIsNone(pending)
                with patch.object(target, 'token', None), patch.object(
                        target, 'asset', side_effect=lambda row: target.blobs[row['id']]):
                    self.assertEqual(inventory(), (previous, None, None))
                self.assertIsNone(channel.plan_version({'sha256': v['payload_fingerprint']}, previous, app=PE))
                self.assertEqual(channel.plan_version({'sha256': 'changed'}, previous, app=PE), '0.2.67')
                historical = target.entries.pop()
                with self.assertRaisesRegex(ValueError, 'missing|Missing'):
                    inventory()
                target.entries.append(historical)
                for key, bad in [('id', 333), ('body', ''), ('draft', False), ('target_commitish', 'b' * 40)]:
                    with patch.dict(historical, {key: bad}), self.assertRaises(ValueError):
                        inventory()
                with patch.dict(target.tags, {'pe-v0.2.66': 'b' * 40}), self.assertRaises(ValueError):
                    inventory()
                rogue = 'pe-v0.2.67/3/' + '1' * 64
                with patch.dict(target.reservations, {rogue: anchor}), self.assertRaises(ValueError):
                    inventory()
                with patch.dict(channel.TAKEOVER, pe=(1, 'pe-v0.2.63', '', '')), self.assertRaisesRegex(
                        ValueError, 'version gap'):
                    inventory()
                with self.assertRaises(ValueError):
                    channel.distribution_authority(api, target, PW)
                for collection in (target.tags, target.reservations):
                    with patch.dict(collection, {}, clear=True), self.assertRaises(ValueError):
                        inventory()
                for asset in historical['assets']:
                    with patch.dict(target.blobs, {asset['id']: b'bad'}), self.assertRaises(ValueError):
                        inventory()
                rows = [{'file': 'next.py', 'mode': '100644', 'bytes': 1, 'sha256': '1' * 64}]
                inputs = {'format': 'picross-app-inputs-v1', 'sha256': channel.digest(payload.canonical(rows)),
                          'files': rows}
                planned, _ = AppReleaseTests.candidate(context, '0.2.67', previous, app=PE,
                                                       separated=True, inventory=inputs)
                target.journal.clear()
                with self.assertRaisesRegex(ValueError, 'approval'):
                    self.publish(api, info, planned)
                self.assertEqual(target.journal, [])
                with patch.dict(os.environ, PE_RECOVERY_PLAN_SHA256=channel.digest(payload.canonical(planned))):
                    with patch.dict(planned, run_attempt=2), self.assertRaises(ValueError):
                        self.publish(api, info, planned)
                    with patch.object(target, 'catalog_owner', 'b' * 40), self.assertRaisesRegex(ValueError, 'busy'):
                        self.publish(api, info, planned)
                    with patch.dict(historical, body='other source'), self.assertRaises(ValueError):
                        self.publish(api, info, planned)
                    self.assertEqual(target.journal, [])
                    with patch.object(target, 'token', None), patch.object(
                            target, 'asset', side_effect=lambda row: target.blobs[row['id']]):
                        self.assertEqual(channel.authorize(api, self.root, planned, enabled=True,
                                         signing_enabled=True, app=PE, target=target), (None, None))
                    request = target.request

                    def lose_claim(path, **options):
                        result = request(path, **options)
                        if path.endswith('/git/refs') and options.get('method') == 'POST':
                            target.catalog_owner = 'b' * 40
                        return result

                    with patch.object(target, 'request', side_effect=lose_claim), self.assertRaisesRegex(
                            ValueError, 'no longer owned'):
                        self.publish(api, info, planned)
                    self.assertEqual(target.catalog_owner, 'b' * 40)
                    self.assertEqual(len(target.entries), 2)
                    target.catalog_owner = None

                    # B01: even an exact reservation is premature during a partial upload.
                    def reserve_after_first_upload(path, **options):
                        result = request(path, **options)
                        if options.get('upload') and len(target.entries[-1]['assets']) == 1:
                            draft = target.entries[-1]
                            digest = draft['body'].split('Manifest: ')[1].splitlines()[0]
                            target.reservations[f"{draft['tag_name']}/{draft['id']}/{digest}"] = anchor
                            target.journal.clear()
                        return result

                    with (
                        patch.object(target, 'entries', target.entries.copy()),
                        patch.dict(target.reservations),
                        patch.dict(target.blobs),
                        patch.object(target, 'request', side_effect=reserve_after_first_upload),
                    ):
                        with self.assertRaisesRegex(ValueError, 'reserved during upload'):
                            self.publish(api, info, planned)
                        self.assertEqual(len(target.entries[-1]['assets']), 1)
                        self.assertEqual(target.journal, [
                            ('DELETE', '/git/refs/heads/' + channel.release_catalog.LOCK_BRANCH, None)])
                        self.assertIsNone(target.catalog_owner)

                    # Change history after the first upload. The next upload must stop.
                    original_body = historical['body']

                    def race(path, **options):
                        result = request(path, **options)
                        if options.get('upload'):
                            historical['body'] = 'changed'
                        return result

                    with patch.object(target, 'request', side_effect=race), self.assertRaisesRegex(
                            ValueError, 'historical originals'):
                        self.publish(api, info, planned)
                    historical['body'] = original_body
                    partial = inventory()[1]
                    self.assertEqual(len(partial['assets']), 1)
                    self.assertIsNone(target.catalog_owner)
                    target.journal.clear()
                    with patch.dict(target.blobs, {partial['assets'][0]['id']: b'bad'}), self.assertRaises(ValueError):
                        self.publish(api, info, planned)
                    self.assertEqual(target.journal, [])

                    def interrupt(path, **options):
                        if options.get('method') == 'PATCH':
                            raise RuntimeError('interrupted')
                        return request(path, **options)

                    with patch.object(target, 'request', side_effect=interrupt):
                        with self.assertRaisesRegex(ValueError, 'Publication not confirmed'):
                            self.publish(api, info, planned)
                    self.assertEqual(inventory()[1]['id'], 3)
                    with patch.object(target, 'token', None), patch.object(
                            target, 'asset', side_effect=lambda row: target.blobs[row['id']]), self.assertRaises(
                                ValueError):
                        inventory()  # A second hidden reservation is never a public placeholder.
                    target.failure = ('PATCH', '/releases/3')
                    self.publish(api, info, planned)
                self.assertTrue(historical['draft'])
                latest = inventory()[0]
                self.assertEqual(latest['id'], 3)
                with patch.object(target, 'token', None), patch.object(
                        target, 'asset', side_effect=lambda row: target.blobs[row['id']]):
                    self.assertEqual(inventory(), (latest, None, None))
                self.assertIsNone(channel.plan_version(inputs, latest, app=PE))
                self.assertEqual(channel.plan_version({'sha256': 'changed'}, latest, app=PE), '0.2.68')
                transport = MagicMock()
                transport.read.return_value = payload.canonical(target.entries)
                self.assertEqual(update_client.latest_release(transport, None, 60, app=PE)['id'], 3)
                # Switch this same signed inventory, including the hidden PE draft.
                with patch.dict(channel.BUILD_CUT, pe=('0.2.67', latest['id'], latest['sha256'])):
                    self.check_minor_publication(api, info, latest)
                    self.assertTrue(historical['draft'])

    def check_minor_publication(self, api, info, previous):
        app, target, context, _ = info
        for version in (app.build_version(), app.build_version(1)):
            rows = [{'file': version + '.py', 'mode': '100644', 'bytes': 1, 'sha256': '2' * 64}]
            inputs = {'format': 'picross-app-inputs-v1', 'sha256': channel.digest(payload.canonical(rows)),
                      'files': rows}
            self.assertEqual(channel.plan_version(inputs, previous, app=app), version)
            plan, _ = AppReleaseTests.candidate(context, version, previous, app=app, separated=True,
                                                inventory=inputs)
            self.publish(api, info, plan)
            previous, draft, pending = channel.distribution_inventory(target, app)
            self.assertIsNone(draft)
            self.assertIsNone(pending)
            self.assertEqual(previous['manifest']['version'], version)
            self.assertIsNone(channel.plan_version(inputs, previous, app=app))

    def test_pw_distribution_minor_publication(self):
        source, api, channels = self.setup_channels()
        info = channels[0]
        app, target, _, _ = info
        plan, _ = self.prepare(source, api, info)
        self.publish(api, info, plan)
        latest = channel.distribution_inventory(target, app)[0]
        with patch.dict(channel.BUILD_CUT, pw=(latest['manifest']['version'], latest['id'], latest['sha256'])):
            self.check_minor_publication(api, info, latest)


    def test_isolated_authority_and_verified_roundtrip(self):
        from tools.production_workspace import update_client
        from tools.production_workspace.helper_diagnostic import SyntheticChannel
        source, api, channels = self.setup_channels()
        original = self.git(source, 'show-ref')
        for app, target, context, secret in channels:
            with self.subTest(app=app.key):
                target.repository_id += 1
                with self.assertRaisesRegex(ValueError, 'repository identity'):
                    channel.plan(api, source, api.source, 9, app=app, target=target)
                target.repository_id -= 1
                self.assertEqual(target.journal, [])
                with patch.object(target, 'request', side_effect=AssertionError('Diagnostic read target API')):
                    diagnostic = channel.plan(api, source, api.source, app=app, target=target)
                self.assertTrue(diagnostic['diagnostic'])
                self.assertEqual(diagnostic['distribution'], app.distribution.binding())
                planned, manifest = self.prepare(source, api, (app, target, context, secret))
                self.assertEqual(manifest['version'], '.'.join(map(str, (*app.line, 11))))
                self.publish(api, (app, target, context, secret), planned)
                previous = channel.authority(target, app=app, bound=True)
                self.assertIsNone(channel.plan(api, source, api.source, 9, app=app, target=target)['version'])
                self.assertEqual(channel.next_version({'sha256': 'changed'}, previous, app=app),
                                 '.'.join(map(str, (*app.line, 12))))
                self.assertEqual(self.git(target.git_root, 'rev-parse', manifest['tag']), app.distribution.anchor)
                stored = {row['name']: target.asset(row) for row in target.entries[0]['assets']}
                raw, signature = stored.pop(channel.MANIFEST), stored.pop(update_verifier.SIGNATURE)
                transport = SyntheticChannel(raw, signature, stored, app=app)
                metadata, assets = update_client.discover(app.anchor, threading.Event(), transport=transport, app=app)
                self.assertEqual(metadata.manifest_bytes, raw)
                self.assertEqual(set(assets), set(manifest['assets']) | {channel.MANIFEST, update_verifier.SIGNATURE})
                tampered = channel.strict_json(signature)
                encoded = tampered['signature']
                tampered['signature'] = ('A' if encoded[0] != 'A' else 'B') + encoded[1:]
                with self.assertRaisesRegex(ValueError, 'Invalid Ed25519'):
                    update_verifier.verify_candidate(raw, payload.canonical(tampered), stored, app=app)
                with self.assertRaisesRegex(ValueError, 'Asset hash mismatch'):
                    update_verifier.verify_candidate(raw, signature, {**stored, 'START.txt': b'changed'}, app=app)
                self.assertEqual(self.git(source, 'show-ref'), original)

    def test_isolated_writer_concurrency_and_lost_responses(self):
        source, api, channels = self.setup_channels()
        pw, pe = channels
        pw_plan, _ = self.prepare(source, api, pw)
        pe_plan, _ = self.prepare(source, api, pe)
        # Both environment replies need to refer to the product which requested them.
        api.request = source_request_by_environment(api.request)
        entered, unblock = threading.Event(), threading.Event()
        pw_target, pe_target = pw[1], pe[1]
        original = pw_target.asset
        peer_ref = self.git(pe_target.git_root, 'show-ref', '--heads').splitlines()
        errors = []

        def hold(row):
            if row['name'] == 'START.txt' and not entered.is_set():
                entered.set()
                if not unblock.wait(25):
                    raise RuntimeError('Test rendezvous failed')
            return original(row)

        def publish_pw():
            try:
                self.publish(api, pw, pw_plan)
            except Exception as error:
                errors.append(error)

        pw_target.asset = hold
        pw_target.failure = ('POST', '/git/refs')
        thread = threading.Thread(target=publish_pw)
        thread.start()
        try:
            self.assertTrue(entered.wait(25))
            owner = pw_target.catalog_owner
            with patch.object(channel.time, 'monotonic', side_effect=[0, 301]):
                with self.assertRaisesRegex(ValueError, 'claim busy'):
                    with channel.distribution_writer(pw_target, pw_plan, pw[0]):
                        self.fail('Competing writer acquired same target')
            self.assertEqual(owner, pw_target.catalog_owner)
            pe_target.failure = ('POST', '/releases')
            self.publish(api, pe, pe_plan)
            self.assertFalse(pe_target.entries[0]['draft'])
            self.assertTrue(pw_target.entries[0]['draft'])
            self.assertEqual(pw_target.catalog_owner, owner)
            peer_heads = self.git(pe_target.git_root, 'show-ref', '--heads').splitlines()
            self.assertEqual([row for row in peer_heads if not row.split()[1].startswith(channel.RESERVATION_PREFIX)],
                             peer_ref)
        finally:
            unblock.set()
            thread.join(30)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertTrue(all(info[1].catalog_owner is None for info in channels))
        self.assertTrue(all(not info[1].entries[0]['draft'] for info in channels))
        self.assertTrue(any(row[0] == 'lost' for row in pw_target.journal))
        self.assertTrue(any(row[0] == 'lost' for row in pe_target.journal))
        for info in channels:
            self.assertEqual(sum(r[0] == 'POST' and r[1] == '/releases' for r in info[1].journal), 1)

    def test_changed_source_authority_and_missing_target_credential_stop_before_mutation(self):
        source, api, channels = self.setup_channels()
        info = channels[0]
        planned, _ = self.prepare(source, api, info)
        app, target, context, secret = info
        target.token = None
        with self.assertRaisesRegex(ValueError, 'target write credential'):
            self.publish(api, info, planned)
        target.token = 'synthetic-target-write'
        with patch.dict(api.run, {'event': 'pull_request'}):
            with self.assertRaisesRegex(ValueError, 'main pushes'):
                self.publish(api, info, planned)
        old_id, tag, digest, signature = channel.TAKEOVER[app.key]
        with patch.dict(channel.TAKEOVER, {app.key: (old_id + 1, tag, digest, signature)}):
            with self.assertRaisesRegex(ValueError, 'Legacy release authority changed'):
                self.publish(api, info, planned)
        self.assertEqual(target.journal, [])

    def test_isolated_draft_recovers_after_binary_failure_and_publish_response_loss(self):
        source, api, channels = self.setup_channels()
        info = channels[0]
        planned, _ = self.prepare(source, api, info)
        target = info[1]
        target.fail_upload = 'START.txt'
        target.failure = ('DOWNLOAD', 'delivery.json')
        with self.assertRaisesRegex(RuntimeError, 'failed binary readback'):
            self.publish(api, info, planned)
        self.assertTrue(target.entries[0]['draft'])
        draft = dict(target.blobs)
        target.failure = ('PATCH', '/releases/1')
        self.publish(api, info, planned)
        self.assertFalse(target.entries[0]['draft'])
        self.assertEqual(target.blobs, draft)
        self.assertIsNone(target.catalog_owner)
        self.assertEqual(sum(r[0] == 'PATCH' for r in target.journal), 1)

    def test_missing_published_authority_blocks_both_products_before_mutation(self):
        source, api, channels = self.setup_channels()
        first_plans = {}
        for info in channels:
            app, target, _, _ = info
            self.assertEqual(target.entries, [])
            self.assertEqual(target.tags, {})
            self.assertEqual(target.reservations, {})
            first, _ = self.prepare(source, api, info)
            first_plans[app.key] = first
            self.assertEqual(first['version'], '.'.join(map(str, (*app.line, 11))))
            self.publish(api, info, first)
            self.assertIsNone(channel.plan(api, source, api.source, 9, app=app, target=target)['version'])

        changed = source / 'tools/app_products.py'
        changed.write_bytes(changed.read_bytes() + b'\n# Changed synthetic payload\n')
        self.git(source, 'add', '.')
        self.git(source, 'commit', '-qm', 'next synthetic payload')
        api.source = api.run['head_sha'] = self.git(source, 'rev-parse', 'HEAD')

        def assert_stopped(info, planned):
            app, target, _, _ = info
            journal = list(target.journal)
            refs = self.git(target.git_root, 'show-ref')
            with patch.object(channel, 'legacy_authority', side_effect=AssertionError('Unexpected legacy fallback')):
                with self.assertRaisesRegex(ValueError, 'inventories disagree'):
                    channel.plan(api, source, api.source, 9, app=app, target=target)
                with self.assertRaisesRegex(ValueError, 'inventories disagree'):
                    self.publish(api, info, planned)
            self.assertEqual(target.journal, journal)
            self.assertEqual(self.git(target.git_root, 'show-ref'), refs)

        for info in channels:
            app, target, _, _ = info
            with self.subTest(app=app.key):
                planned, manifest = self.prepare(source, api, info)
                first_tag = app.prefix + first_plans[app.key]['version']
                self.assertEqual(planned['version'], '.'.join(map(str, (*app.line, 12))))
                first = target.entries.pop()
                assert_stopped(info, planned)
                ref = 'refs/tags/' + first_tag
                self.git(target.git_root, 'update-ref', '-d', ref, target.tags.pop(first_tag))
                assert_stopped(info, planned)  # The independent reservation survives ordinary tag loss.
                self.git(target.git_root, 'update-ref', ref, app.distribution.anchor)
                target.tags[first_tag] = app.distribution.anchor
                target.entries.append(first)
                self.publish(api, info, planned)
                self.assertIsNone(channel.plan(api, source, api.source, 9, app=app, target=target)['version'])
                latest = target.entries.pop()
                self.assertEqual(latest['tag_name'], manifest['tag'])
                assert_stopped(info, planned)
                target.entries.append(latest)

    def test_reserved_draft_recovers_only_the_identical_candidate(self):
        source, api, channels = self.setup_channels()
        for info in channels:
            app, target, _, _ = info
            with self.subTest(app=app.key):
                planned, manifest = self.prepare(source, api, info)
                request = target.request

                def interrupted(path, **options):
                    if options.get('method') == 'PATCH':
                        raise RuntimeError('Synthetic interrupted before publication')
                    return request(path, **options)

                with patch.object(target, 'request', side_effect=interrupted):
                    with self.assertRaisesRegex(ValueError, 'Publication not confirmed'):
                        self.publish(api, info, planned)
                entry = target.entries[0]
                self.assertTrue(entry['draft'])
                self.assertEqual(target.tags[manifest['tag']], app.distribution.anchor)
                self.assertEqual(len(target.reservations), 1)
                journal = list(target.journal)
                with patch.object(target, 'token', None):
                    with self.assertRaisesRegex(ValueError, 'inventories disagree'):
                        channel.plan(api, source, api.source, 9, app=app, target=target)
                body = entry['body']
                entry['body'] = 'foreign candidate'
                with self.assertRaisesRegex(ValueError, 'not this recoverable draft'):
                    self.publish(api, info, planned)
                entry['body'] = body
                self.assertEqual(target.journal, journal)
                original = dict(target.blobs)
                target.failure = ('PATCH', '/releases/1')
                self.publish(api, info, planned)
                self.assertFalse(entry['draft'])
                self.assertEqual(target.blobs, original)
                self.assertEqual([row for row in target.journal if row[0] == 'POST' and row[1].startswith('/releases')],
                                 [row for row in journal if row[0] == 'POST' and row[1].startswith('/releases')])


def source_request_by_environment(request):
    def bound(path, **options):
        for app in (PW, PE):
            prefix = channel.PREFIX + '/environments/' + app.environment
            if path == prefix:
                return {'name': app.environment, 'deployment_branch_policy':
                        {'protected_branches': False, 'custom_branch_policies': True}}
            if path.startswith(prefix + '/'):
                return {'branch_policies': [{'name': 'main', 'type': 'branch'}]}
        return request(path, **options)
    return bound


class PGOrphanGitHub(MemoryGitHub):
    """PG-PUB-STAU: adds asset deletion, draft PATCH without a tag, compare and bot authorship.

    Like GitHub, an unfinished upload keeps its full size, has no digest, blocks its name
    and appears only in the asset view (`show_starter`: in all views).
    """
    BOT = 'github-actions[bot]'

    def __init__(self):
        from tools.app_products import PG
        super().__init__(app=PG)
        self.ancestors = set()
        self.move_main = None  # (method, route prefix, count, new source)
        self.lose = None  # (method, route prefix, applied)
        self.interrupt = None  # Name whose next upload stays unfinished.
        self.answer = False  # Whether the interrupted upload still gets a response.
        self.finish_after = None  # Asset-view reads until the unfinished upload completes.
        self.show_starter = False
        self.view_change = {}  # Deviating starter fields in the catalog and release views.

    def starter(self):
        return next(a for a in self.entries[0]['assets'] if a['state'] == 'starter')

    def upload_unfinished(self, path, name, raw):
        super().request(path, method='POST', raw=raw, upload=True)
        row = self.entries[0]['assets'][-1]
        row.update(state='starter', digest=None, uploader={'login': self.BOT})
        if not self.answer:
            raise RuntimeError('synthetic aborted upload')
        return payload.canonical(row)

    def views(self, route, result):
        if route == '/releases/1/assets':
            if self.finish_after is not None and any(a['state'] == 'starter' for a in result):
                self.finish_after -= 1
                if self.finish_after == 0:
                    row = self.starter()
                    row.update(state='uploaded', digest='sha256:' + channel.digest(self.blobs[row['id']]))
            return result
        for entry in result if isinstance(result, list) else [result]:
            entry['assets'] = [dict(a, **self.view_change) if a['state'] == 'starter' else a
                               for a in entry['assets'] if self.show_starter or a['state'] != 'starter']
        return result

    def move(self, sha):
        self.ancestors.add(self.source)
        self.source = sha

    def request(self, path, *, method='GET', value=None, raw=None, binary=False, upload=False):
        route = urllib.parse.urlsplit(path.removeprefix(channel.PREFIX)).path
        lost = self.lose and method == self.lose[0] and route.startswith(self.lose[1])
        if lost:
            applied, self.lose = self.lose[2], None
            if not applied:
                raise RuntimeError('synthetic lost mutation')
        if upload:
            name = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)['name'][0]
            if any(a['name'] == name for a in self.entries[0]['assets']):
                self.writes.append((method, route))
                raise RuntimeError('GitHub POST failed (422); already_exists')
            if name == self.interrupt:
                self.interrupt = None
                return self.upload_unfinished(path, name, raw)
        if binary:
            asset_id = int(route.rsplit('/', 1)[1])
            assert all(a['id'] != asset_id or a['state'] == 'uploaded'
                       for r in self.entries for a in r['assets']), 'Unfinished bytes were read'
        if route.startswith('/compare/'):
            old, new = route.removeprefix('/compare/').split('...')
            ahead = new == self.source and old in self.ancestors
            result = {'status': 'ahead' if ahead else 'diverged', 'ahead_by': 1, 'behind_by': 0 if ahead else 1,
                      'merge_base_commit': {'sha': old if ahead else 'f' * 40}}
        elif method == 'DELETE' and route.startswith('/releases/assets/'):
            self.writes.append((method, '/releases/assets'))
            asset_id = int(route.rsplit('/', 1)[1])
            for entry in self.entries:
                entry['assets'] = [a for a in entry['assets'] if a['id'] != asset_id]
            result = None
        elif method == 'PATCH' and value.get('draft') is True:
            # A draft PATCH never creates a git tag.
            self.writes.append((method, route))
            entry = next(r for r in self.entries if r['id'] == int(route.rsplit('/', 1)[1]))
            # GitHub drops the tag of a draft when the PATCH omits tag_name.
            entry.update({'tag_name': 'untagged-' + 'f' * 20, **value})
            result = json.loads(json.dumps(entry))
        else:
            result = super().request(path, method=method, value=value, raw=raw, binary=binary, upload=upload)
        for entry in self.entries:
            entry.setdefault('author', {'login': self.BOT})
            for asset in entry['assets']:
                asset.setdefault('uploader', {'login': self.BOT})
        if self.move_main and method == self.move_main[0] and route.startswith(self.move_main[1]):
            count = self.move_main[2] - 1
            self.move_main = (*self.move_main[:2], count, self.move_main[3])
            if count == 0:
                self.move(self.move_main[3])
                self.move_main = None
        if lost:
            raise RuntimeError('synthetic lost mutation response')
        if not upload and not binary and method != 'DELETE' and re.fullmatch(r'/releases(/\d+(/assets)?)?', route):
            return self.views(route, result)
        return result


class AppReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='app-a-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.api = MemoryGitHub()
        self.trust, self.secret = test_identity()
        roots = patch.object(update_verifier, 'production_trust', return_value=self.trust)
        roots.start(); self.addCleanup(roots.stop)

    def publish(self, *args, **kwargs):
        return channel.publish(*args, signing_enabled=True, secret=self.secret, **kwargs)

    def signed(self, manifest):
        files = {name: (self.root / name).read_bytes() for name in manifest['assets']}
        return channel.strict_json(update_verifier._sign(manifest, files, self.secret, self.trust)[0])

    def candidate(self, version=None, previous=None, *, app=None, separated=False, inventory=None):
        from tools.app_products import PW
        app = app or PW
        version = version or app.anchor[:-1] + '1'
        product = release(version=version, app=app)
        rows = [{'file': 'synthetic.py', 'mode': '100644', 'bytes': 1, 'sha256': '0' * 64}]
        inputs = inventory or {'format': 'picross-app-inputs-v1', 'sha256': channel.digest(payload.canonical(rows)), 'files': rows}
        planned = {'version': version, 'source_commit': self.api.source, 'run_id': 9, 'run_attempt': 1,
                   'payload_fingerprint': inputs['sha256'], 'diagnostic': False, 'authority': previous,
                   'trust_sha256': channel.digest(payload.canonical(self.trust))}
        if separated:
            planned.update(channel.distribution_binding(app), format='picross-' + app.key + '-plan-v2')
        raw = b'SYNTHETIC MSI; not an installation test'
        report = {'version': version, 'commit': self.api.source, 'payload_fingerprint': inputs['sha256'],
                  'product_code': product['product_code'], 'upgrade_code': product['upgrade_code'],
                  'msi_file': product['filename'], 'msi_bytes': len(raw), 'msi_sha256': channel.digest(raw)}
        files = {product['filename']: raw, product['filename'] + '.sha256':
                 (channel.digest(raw) + '  ' + product['filename'] + '\n').encode(),
                 'START.txt': b'Synthetic instructions', 'inputs.json': payload.canonical(inputs),
                 'delivery.json': payload.canonical(report)}
        for name, data in files.items():
            (self.root / name).write_bytes(data)
        inspection = {'commit': self.api.source, 'version': version, 'payload_fingerprint': inputs['sha256'],
                      'compared_to_build': True, 'msi_sha256': channel.digest(raw), 'msi_bytes': len(raw),
                      'format': 'picross-installer-inspection-v1', 'product_code': product['product_code'],
                      'upgrade_code': product['upgrade_code'], 'inventory_files': 10, 'license_files': 2,
                      'limits': 'Synthetic API regression; no installation.'}
        inspection_file = self.root / 'inspection.json'
        inspection_file.write_bytes(payload.canonical(inspection))
        manifest = channel.seal(self.root, inspection_file, planned, app=app)
        return planned, manifest

    def test_first_version_noop_and_monotone_continuation(self):
        self.assertEqual(channel.next_version({'sha256': 'x'}, None), '0.1.1')
        with patch.object(channel, 'release', return_value={'version': '0.1.20'}):
            with self.assertRaisesRegex(ValueError, 'start anchor'):
                channel.next_version({'sha256': 'x'}, None)
        planned, _ = self.candidate()
        self.publish(self.api, self.root, planned, enabled=True)
        previous = channel.authority(self.api)
        self.assertIsNone(channel.next_version({'sha256': planned['payload_fingerprint']}, previous))
        self.assertEqual(channel.next_version({'sha256': 'new'}, previous), '0.1.2')
        previous['manifest']['version'] = '0.1.65535'
        with self.assertRaisesRegex(ValueError, 'exhausted'):
            channel.next_version({'sha256': 'new'}, previous)

    def test_signed_publication_checks_catalog_before_draft_and_at_visibility(self):
        planned, _ = self.candidate()
        self.api.entries = [{'id': i + 1, 'tag_name': 'work-prod-' + str(i), 'assets': []}
                            for i in range(399)]
        with self.assertRaisesRegex(ValueError, 'terminating page'):
            self.publish(self.api, self.root, planned, enabled=True)
        self.assertEqual(self.api.writes, [])
        self.api.entries.pop()
        self.api.entries[0]['body'] = 'x' * (4 * 1024**2 - 64000)
        with self.assertRaisesRegex(ValueError, 'metadata page'):
            self.publish(self.api, self.root, planned, enabled=True)
        del self.api.entries[0]['body']
        self.publish(self.api, self.root, planned, enabled=True)
        self.assertEqual(len(self.api.entries), 399)
        self.assertEqual(channel.authority(self.api)['manifest']['version'], planned['version'])

    @patch.object(channel, 'check_pg_empty', return_value=None)
    @patch.object(channel, 'pg_history', return_value=None)
    def test_work_then_three_signed_apps_remain_visible_to_installed_clients(self, _history, _empty):
        # Capacity fixture models the first release of each product.
        from tools.app_products import PW, PE, PG, PRODUCTS
        from tools.production_workspace import update_client
        from unittest.mock import Mock
        self.api.entries = [{'tag_name': 'work-prod-' + str(i), 'id': i + 1, 'assets': [],
                             'prerelease': True, 'draft': False} for i in range(395)]
        channel.release_catalog.capacity(self.api.entries, 1, 'work-prod-new', 1, reserved_apps=len(PRODUCTS))
        self.api.entries.append(dict(self.api.entries[-1], tag_name='work-prod-new', id=396))
        for app in (PW, PE, PG):
            self.api.app = app
            self.trust, self.secret = test_identity(app=app)
            planned, _ = self.candidate(app=app)
            with patch.object(update_verifier, 'production_trust', return_value=self.trust):
                self.publish(self.api, self.root, planned, enabled=True, app=app)
        self.assertEqual(len(self.api.entries), 399)

        def page(url, limit, cancel, deadline):
            result = self.api.request(channel.PREFIX + '/releases?' + url.split('?')[1])
            raw = payload.canonical(result)
            self.assertLess(len(raw), limit)
            return raw

        transport = Mock(read=page)
        for before_removal in (True, False):
            if not before_removal:
                del self.api.entries[:396]
            for app, expected_id in ((PW, 397), (PE, 398)):
                row = update_client.latest_release(transport, None, 60, app=app)
                self.assertEqual(row['id'], expected_id)

    @patch.object(channel, 'check_pg_empty', return_value=None)
    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_authority_requires_signed_correct_product_and_main_push(self, _history, _empty):
        # Synthetic bootstrap predates the fixed 125–127 history.
        from tools.app_products import PE, PG, PW
        self.api.app = PG
        self.trust, self.secret = test_identity(app=PG)
        with patch.object(update_verifier, 'production_trust', return_value=self.trust):
            planned, provenance = self.candidate(app=PG)
            for app in (PW, PE):
                with self.assertRaises(ValueError):
                    channel.validate_manifest(provenance, app=app)
            self.api.run['event'] = 'pull_request'
            with self.assertRaisesRegex(ValueError, 'main pushes'):
                self.publish(self.api, self.root, planned, enabled=True, app=PG)
            self.assertEqual(self.api.writes, [])
            self.api.run['event'] = 'push'
            self.publish(self.api, self.root, planned, enabled=True, app=PG)
            previous = channel.authority(self.api, app=PG)
            self.assertEqual(previous['manifest']['format'], 'picross-pg-release-v2')
            self.assertIsNone(channel.next_version({'sha256': planned['payload_fingerprint']}, previous, app=PG))
            self.assertEqual(channel.next_version({'sha256': 'runtime-change'}, previous, app=PG), '0.1.2')
            self.assertIsNone(channel.authority(self.api, app=PE))

    def check_pg_130(self, latest, inventory):
        from tools.app_products import PG
        from tools.production_workspace import update_client
        api = self.api
        empty = dict(id=487247862, tag_name='pg-v0.1.129', name='pg-v0.1.129', draft=True,
                     prerelease=False, published_at=None, target_commitish=channel.PG_129_SOURCE,
                     body=channel.PG_129_BODY, assets=[])
        api.entries.append(empty)
        api.writes.clear()

        def public():
            visible = [r for r in api.entries if not r['draft']]
            with patch.object(api, 'entries', visible):
                return channel.authority(api, app=PG, public=True)

        def publish():
            self.publish(api, self.root, plan, enabled=True, app=PG)

        def gate():
            channel.authorize(api, self.root, plan, enabled=True, signing_enabled=True, app=PG, public=True)

        self.assertEqual(public(), latest)
        self.assertEqual(channel.authority(api, app=PG), latest)
        self.assertIsNone(channel.next_version({'sha256': latest['manifest']['payload_fingerprint']}, latest, app=PG))
        self.assertEqual(channel.next_version({'sha256': 'changed'}, latest, app=PG), '0.1.130')
        for field in ('id', 'sha256', 'signature_sha256'):
            with patch.dict(latest, {field: None}), self.assertRaises(ValueError):
                channel.next_version({'sha256': 'changed'}, latest, app=PG)
        with patch.object(channel, 'git', side_effect=[api.source.encode(), b'']), patch.object(
                channel, 'fingerprint', return_value={'sha256': latest['manifest']['payload_fingerprint']}):
            self.assertIsNone(channel.plan(api, self.root, api.source, 9, app=PG)['version'])
        plan, _ = self.candidate('0.1.130', latest, app=PG)
        plan['format'] = 'picross-pg-plan-v1'
        for check in (gate, publish):
            with self.assertRaisesRegex(ValueError, 'approval'):
                check()
        with patch.dict(os.environ, PG_RECOVERY_PLAN_SHA256=channel.digest(payload.canonical(plan))):
            gate()
            for check in (gate, publish):
                with patch.dict(plan, run_id=10), self.assertRaisesRegex(ValueError, 'approval'):
                    check()
            for key, bad in [('id', 333), ('body', empty['body'] + '\n'), ('draft', False),
                             ('target_commitish', 'b' * 40), ('prerelease', True), ('name', 'other'),
                             ('assets', [{}]), ('published_at', 'now'), ('tag_name', 'pg-v0.1.131')]:
                with self.subTest(key=key), patch.dict(empty, {key: bad}), self.assertRaises(ValueError):
                    publish()
            for tag in [empty['tag_name'], 'pg-v0.1.130', 'pg-v0.1.131']:
                with patch.dict(api.tags, {tag: api.source}), self.assertRaises(ValueError):
                    publish()
            with patch.object(api, 'entries', api.entries[:-1]), self.assertRaisesRegex(ValueError, 'reservation'):
                publish()
            self.assertEqual(api.writes, [])
            publish()
        self.assertEqual(len(api.writes), 9)
        self.assertEqual(api.entries[-2], empty)
        current = channel.authority(api, app=PG)
        self.assertEqual(current, public())
        self.assertEqual(channel.next_version({'sha256': 'changed'}, current, app=PG), '0.1.131')
        transport = MagicMock()
        transport.read.return_value = payload.canonical(api.entries[-3:])
        self.assertEqual(update_client.latest_release(transport, None, 60, app=PG)['id'], 130)
        with patch.object(api, 'entries', api.entries[:-2] + api.entries[-1:]), self.assertRaises(ValueError):
            channel.authority(api, app=PG)
        plan, _ = self.candidate('0.1.131', current, app=PG, inventory=inventory)
        publish()
        return channel.release_files(api, api.entries[-1], app=PG, authority_record=True)

    def test_pg_tag_transport_boundary(self):
        from tools.app_products import PG
        from tools.production_workspace import update_client as client

        http = client.Transport(app=PG, use_workspace_token=True)
        self.assertFalse(http.use_workspace_token)
        base = client.repository_url(PG)
        tag = '/git/ref/tags/pg-v0.6.132'
        cancel = threading.Event()
        deadline = channel.time.monotonic() + 60
        with patch.object(http.opener, 'open') as opener:
            for url in (base, client.repository_url(PE) + tag, base + tag.replace('pg-', 'pe-'),
                        base + tag + '/extra', base + tag + '?other', base + tag.replace('0.6.', '0.7.')):
                with self.subTest(url=url), self.assertRaises(ValueError):
                    http.read(url, client.PAGE_BYTES, cancel, deadline)
            opener.assert_not_called()
            redirected = 'https://release-assets.githubusercontent.com/github-production-release-asset/1/abc'
            opener.return_value.__enter__.return_value.geturl.return_value = redirected
            with self.assertRaisesRegex(ValueError, 'Update source changed'):
                http.read(base + tag, client.PAGE_BYTES, cancel, deadline)
            request = opener.call_args.args[0]
            with self.assertRaisesRegex(ValueError, 'API redirect rejected'):
                client.Redirects(PG).redirect_request(request, None, 302, '', {}, redirected)

    def check_pg_switch(self, last, inventory):
        from tools import app_products
        from tools.app_products import PG
        from tools.game_app.update_diagnostic import GameChannel
        from tools.production_workspace import update_client

        api = self.api
        pin = (last['id'], last['sha256'], last['signature_sha256'])
        with patch.multiple(app_products, PG_PIN=pin, PG_SOURCE=api.source):
            previous = channel.authority(api, app=PG)
            self.assertEqual(previous, last)
            self.assertEqual(previous['manifest']['version'], '0.1.131')
            for key in ('id', 'sha256', 'signature_sha256'):
                with patch.dict(last, {key: None}), self.assertRaises(ValueError):
                    channel.next_version({'sha256': 'changed'}, last, app=PG)
            with patch.object(api, 'entries', api.entries[:-1]), self.assertRaises(ValueError):
                channel.authority(api, app=PG)
            cut = api.entries[-1]
            for version, inputs in [('0.6.131', None), ('0.6.132', inventory)]:
                with self.subTest(version=version):
                    self.assertIsNone(channel.next_version({'sha256': previous['manifest']['payload_fingerprint']},
                                                           previous, app=PG))
                    self.assertEqual(channel.next_version({'sha256': 'changed'}, previous, app=PG), version)
                    plan, provenance = self.candidate(version, previous, app=PG, inventory=inputs)
                    plan['format'] = 'picross-pg-plan-v1'
                    with (patch.object(channel, 'git', side_effect=[api.source.encode(), b'']),
                          patch.object(channel, 'fingerprint', return_value={'sha256': plan['payload_fingerprint']})):
                        self.assertEqual(channel.plan(api, self.root, api.source, 9, app=PG), plan)
                    files = {n: (self.root / n).read_bytes() for n in provenance['assets']}
                    raw, sig = update_verifier._sign(provenance, files, self.secret, self.trust, app=PG)
                    transport = GameChannel(raw, sig, files)
                    http = transport.metadata_transport(update_client)

                    def discover(local, installation=None):
                        return update_client.discover(local, threading.Event(), transport=http,
                                                      installation=installation, app=PG)

                    installed = SimpleNamespace(version=version, commit=provenance['source_commit'],
                                                payload_fingerprint=provenance['payload_fingerprint'],
                                                product_code=provenance['product_code'], upgrade_code=provenance['upgrade_code'])
                    self.assertEqual(discover(version, installed)[0].version, version)
                    self.assertEqual(len(transport.calls), 5)
                    transport.calls.clear()
                    with self.assertRaisesRegex(ValueError, 'manually'):
                        discover('0.1.131')
                    self.assertEqual(len(transport.calls), 5)
                    with patch.dict(transport.ref['object'], sha='0' * 40), self.assertRaises(ValueError):
                        discover('0.6.131')
                    for bad in ('0.1.132', '0.6.130', '0.7.131', '0.6.0131'):
                        with self.assertRaises(ValueError):
                            release(version=bad, app=PG)
                        with patch.dict(transport.row, tag_name=PG.prefix + bad), self.assertRaises(ValueError):
                            update_client.latest_release(transport, threading.Event(), channel.time.monotonic() + 60, app=PG)
                    if version == '0.6.132':
                        self.assertEqual(discover('0.6.131')[0].version, version)
                        with patch.object(transport, 'rows', transport.rows[:-1]):
                            self.assertEqual(discover('0.6.131')[0].version, version)
                        with patch.dict(transport.rows[-2], id=42), self.assertRaisesRegex(ValueError, 'Changed final PG'):
                            discover('0.6.131')
                    with self.assertRaisesRegex(ValueError, 'Downgrade'):
                        discover('0.6.133')
                    def publish():
                        self.publish(api, self.root, plan, enabled=True, app=PG)
                    api.writes.clear()
                    with patch.dict(cut, id=900), self.assertRaises(ValueError):
                        publish()
                    with patch.dict(api.tags, {provenance['tag']: api.source}), self.assertRaises(ValueError):
                        publish()
                    with patch.dict(plan, version='0.6.133'), self.assertRaises(ValueError):
                        publish()
                    self.assertFalse(api.writes)
                    original = api.request

                    def interrupt(path, **options):
                        if path.endswith('/assets?name=START.txt'):
                            raise OSError('interrupted before upload')
                        return original(path, **options)

                    with patch.object(api, 'request', side_effect=interrupt), patch.object(
                            channel.time, 'sleep'), self.assertRaises(ValueError):
                        publish()
                    draft = api.entries[-1]
                    self.assertTrue(draft['draft'])
                    self.assertIsNone(api.catalog_owner)
                    with patch.dict(draft, body='foreign'), self.assertRaises(ValueError):
                        publish()
                    publish()
                    self.assertFalse(draft['draft'])
                    self.assertIsNone(api.catalog_owner)
                    previous = channel.authority(api, app=PG)
                    self.assertEqual(previous['manifest']['version'], version)
                    self.assertEqual(previous['manifest']['upgrade_code'], last['manifest']['upgrade_code'])
                    self.assertNotEqual(previous['manifest']['product_code'], last['manifest']['product_code'])
            with patch.object(api, 'entries', api.entries[:-2] + api.entries[-1:]), self.assertRaises(ValueError):
                channel.authority(api, app=PG)
            with patch.dict(cut['assets'][-1], digest='sha256:' + '0' * 64), self.assertRaises(ValueError):
                channel.authority(api, app=PG)

    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_mutation_reconciliation(self, _history):
        from tools.app_products import PG
        self.trust, self.secret = test_identity(app=PG)
        plan, _ = self.candidate(app=PG)
        for scenario in ('lag', 'direct', 'assets', 'lost', 'utf8', 'utf8-corrupt', 'utf8-conflict',
                         'missing', 'deadline', 'duplicate', 'duplicate-variant', 'foreign', 'body', 'bytes',
                         'asset-id', 'partial', 'owner', 'main', 'attempt', 'publish-stuck'):
            with self.subTest(scenario=scenario), patch.object(update_verifier, 'production_trust',
                                                             return_value=self.trust):
                api = MemoryGitHub(app=PG)
                original = api.request
                clock, delays = [0], []
                stale, public_reads, deletes = [], [], []

                def sleep(seconds):
                    delays.append(seconds)
                    clock[0] += 45 if scenario == 'deadline' else seconds
                    if scenario == 'owner':
                        api.catalog_owner = 'b' * 40
                    if scenario == 'main':
                        api.source = 'b' * 40
                    if scenario == 'attempt':
                        api.run['run_attempt'] += 1

                def request(path, **options):
                    route = path.removeprefix(channel.PREFIX)
                    mutation = options.get('method', 'GET') != 'GET' and route.startswith('/releases')
                    if mutation and scenario == 'lag':
                        stale.append(json.loads(json.dumps(api.entries)))
                    if scenario == 'partial' and mutation and len(api.writes) == 2:
                        raise RuntimeError('uncertain')
                    if options.get('method') == 'DELETE':
                        deletes.append(route)
                    result = original(path, **options)
                    if scenario.startswith('utf8'):
                        if mutation:
                            if options['method'] == 'PATCH':
                                verify.reset_mock()
                            # Apply the write once, then truncate its HTTP response inside a character.
                            with patch.object(channel.urllib.request, 'build_opener') as opener:
                                response = opener.return_value.open.return_value.__enter__.return_value
                                response.read.return_value = b'{"name":"\xc3'
                                return channel.GitHub.request(api, path, **options)
                        if options.get('binary') and not api.entries[0]['draft']:
                            asset_id = int(route.rsplit('/', 1)[1])
                            asset = next(a for a in api.entries[0]['assets'] if a['id'] == asset_id)
                            public_reads.append(asset['name'])
                            if scenario == 'utf8-corrupt' and asset['name'] == update_verifier.SIGNATURE:
                                return b'!' + result[1:]
                    if scenario == 'direct' and route == '/releases/1' and not delays and not mutation:
                        return None
                    if scenario == 'assets' and route.startswith('/releases/1/assets?per_page=') and result and not delays:
                        return []
                    if mutation and scenario == 'lost':
                        raise RuntimeError('lost')
                    if route.startswith('/releases?') and api.writes:
                        if stale:
                            return stale.pop()
                        if scenario in ('missing', 'deadline', 'owner', 'main', 'attempt'):
                            return []
                        if scenario == 'duplicate':
                            # PG-PUB-STAU D1: identical repeated rows are merged.
                            return result * 2
                        if scenario == 'duplicate-variant':
                            return result + [dict(result[0], id=998)]
                        if scenario == 'foreign':
                            result[0]['id'] = 999
                        if scenario == 'body':
                            result[0]['body'] = 'PRIVATE'
                        if scenario in ('asset-id', 'utf8-conflict') and result[0]['assets']:
                            result[0]['assets'][0]['id'] += 1
                        if scenario == 'publish-stuck':
                            result[0].update(draft=True, published_at=None)
                    if mutation and scenario == 'bytes' and options.get('upload'):
                        api.blobs[1] = b'wrong'
                    return result

                def publish():
                    self.publish(api, self.root, plan, enabled=True, app=PG)

                with patch.object(api, 'request', side_effect=request), patch.object(
                        channel.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(
                            channel.time, 'sleep', side_effect=sleep), patch.object(
                                update_verifier, 'verify_candidate', wraps=update_verifier.verify_candidate) as verify:
                    if scenario in ('lag', 'direct', 'assets', 'lost', 'utf8', 'duplicate'):
                        publish()
                        self.assertEqual(delays, [1] * {'lag': 9, 'lost': 0, 'utf8': 0, 'duplicate': 0}.get(scenario, 1))
                        self.assertEqual(len(api.writes), 9)
                        self.assertFalse(api.entries[0]['draft'])
                        if scenario == 'utf8':
                            files = {a['name']: api.blobs[a['id']] for a in api.entries[0]['assets']}
                            manifest = files.pop(channel.MANIFEST)
                            signature = files.pop(update_verifier.SIGNATURE)
                            verify.assert_called_once_with(manifest, signature, files, app=PG)
                    else:
                        with self.assertRaises(ValueError) as error:
                            publish()
                        count = {'bytes': 2, 'asset-id': 2, 'partial': 2, 'utf8-conflict': 2,
                                 'publish-stuck': 9, 'utf8-corrupt': 9}.get(scenario, 1)
                        self.assertEqual(len(api.writes), count)
                        if scenario in ('partial', 'missing', 'publish-stuck'):
                            self.assertEqual(delays, [1, 2, 4])
                        elif scenario in ('deadline', 'owner', 'main', 'attempt'):
                            self.assertEqual(delays, [1])
                        else:
                            self.assertEqual(delays, [])
                        if scenario == 'owner':
                            self.assertEqual(str(error.exception), 'PG create view=claim attempt=2 field=owner.sha')
                            self.assertEqual(deletes, [])
                        if scenario == 'utf8-conflict':
                            self.assertIn('upload view=release attempt=1 field=asset.id', str(error.exception))
                        if scenario == 'utf8-corrupt':
                            self.assertIn('digest mismatch', str(error.exception))
                        if scenario == 'duplicate-variant':
                            self.assertEqual('PG create view=catalog attempt=1 field=duplicate', str(error.exception))
                        if scenario == 'body':
                            self.assertIn('create view=catalog attempt=1 field=body', str(error.exception))
                            self.assertNotIn('PRIVATE', str(error.exception))
                self.assertEqual(api.catalog_owner, 'b' * 40 if scenario == 'owner' else None)
                if scenario in ('utf8', 'utf8-corrupt'):
                    self.assertEqual(api.writes, [('POST', '/releases')] + [('POST', '/releases/1/assets')] * 7
                                     + [('PATCH', '/releases/1')])
                    self.assertCountEqual(public_reads, [a['name'] for a in api.entries[0]['assets']])
                if scenario == 'partial':
                    with patch.dict(api.entries[0], body='other'), self.assertRaisesRegex(ValueError, 'field=body'):
                        publish()
                    self.assertEqual(len(api.writes), 2)
                    publish()
                    self.assertEqual(len(api.writes), 9)
                    self.assertFalse(api.entries[0]['draft'])

    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_size_policy_stops_before_any_mutation(self, _history):
        from unittest.mock import PropertyMock
        from tools.app_products import PG, Product
        from tools.production_workspace.release_manifest import SizeLimit
        self.trust, self.secret = test_identity(app=PG)
        plan, manifest = self.candidate(app=PG)
        sizes = {name: row['bytes'] for name, row in manifest['assets'].items()}
        sidecar = max(size for name, size in sizes.items() if not name.endswith('.msi'))

        def limited(**limits):
            return patch.multiple(Product, **{name: PropertyMock(return_value=value) for name, value in limits.items()})

        api = MemoryGitHub(app=PG)
        too_small = ({'update_bytes': sum(sizes.values()) - 1}, {'sidecar_bytes': sidecar - 1})
        with patch.object(update_verifier, 'production_trust', return_value=self.trust):
            def operate(operation, **options):
                return operation(api, self.root, plan, enabled=True, signing_enabled=True, app=PG, **options)

            def publish():
                return operate(channel.publish, secret=self.secret)

            for limits in too_small:
                (self.root / channel.MANIFEST).unlink()
                with self.subTest(limits=limits), limited(**limits):
                    with self.assertRaises(SizeLimit):
                        channel.seal(self.root, self.root / 'inspection.json', plan, app=PG)
                    self.assertFalse((self.root / channel.MANIFEST).exists())
                channel.seal(self.root, self.root / 'inspection.json', plan, app=PG)
                with self.subTest(limits=limits), limited(**limits), patch.object(api, 'request') as request:
                    for operation in (lambda: operate(channel.authorize), publish):
                        with self.assertRaises(SizeLimit):
                            operation()
                    request.assert_not_called()

            original = api.request

            def interrupt(path, **options):
                if path.endswith('/assets?name=START.txt'):
                    raise OSError('interrupted before upload')
                return original(path, **options)

            with patch.object(api, 'request', side_effect=interrupt), patch.object(
                    channel.time, 'sleep'), self.assertRaises(ValueError):
                publish()
            self.assertTrue(api.entries[0]['draft'])
            writes = list(api.writes)
            with limited(**too_small[0]), self.assertRaises(SizeLimit):
                publish()
            self.assertEqual(api.writes, writes)
            self.assertIsNone(api.catalog_owner)

            # Exactly at both limits the same draft resumes.
            with limited(update_bytes=sum(sizes.values()), sidecar_bytes=sidecar):
                publish()
            self.assertFalse(api.entries[0]['draft'])
            # A later policy never disqualifies published version authority.
            with limited(**too_small[0]):
                record = channel.release_files(api, api.entries[0], app=PG, authority_record=True)
            self.assertEqual(record['manifest']['version'], plan['version'])

    def pg_run(self, api, *, failure=None):
        """One PG publisher run on the current synthetic main; returns its plan."""
        from tools.app_products import PG
        api.run['head_sha'] = api.source
        plan, _ = self.candidate(app=PG)
        with patch.object(update_verifier, 'production_trust', return_value=self.trust):
            if failure is None:
                self.publish(api, self.root, plan, enabled=True, app=PG)
            else:
                with self.assertRaisesRegex(ValueError, failure):
                    self.publish(api, self.root, plan, enabled=True, app=PG)
        return plan

    def pg_orphan(self, uploads):
        """A real superseded own draft: main moves after `uploads` uploads (0: after create)."""
        api = PGOrphanGitHub()
        self.api = api
        api.move_main = ('POST', '/releases/1/assets' if uploads else '/releases', uploads or 1, 'c' * 40)
        failure = 'Source has been superseded' if uploads == 7 else 'upload view=ci attempt=1 field=main/push'
        self.pg_run(api, failure=failure)
        entry = api.entries[0]
        self.assertEqual((entry['draft'], entry['target_commitish'], len(entry['assets'])), (True, 'a' * 40, uploads))
        self.assertEqual(api.tags, {})
        return api

    def assert_pg_bound(self, api, source, writes):
        from tools.app_products import PG
        entry = api.entries[0]
        self.assertEqual(api.writes, writes)
        self.assertEqual([r['id'] for r in api.entries], [1])
        self.assertFalse(entry['draft'])
        self.assertEqual((entry['target_commitish'], api.tags), (source, {entry['tag_name']: source}))
        self.assertIn('Source: ' + source, entry['body'])
        self.assertEqual(len(entry['assets']), 7)
        with patch.object(update_verifier, 'production_trust', return_value=self.trust):
            manifest = channel.release_files(api, entry, app=PG)
        self.assertEqual(manifest['source_commit'], source)

    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_superseded_own_draft_is_adopted(self, _history):
        # AC3/AC4: partial and empty orphans from a main/push abort are retargeted in place.
        from tools.app_products import PG
        self.trust, self.secret = test_identity(app=PG)
        for uploads in (4, 0):
            with self.subTest(uploads=uploads):
                api = self.pg_orphan(uploads)
                before = list(api.writes)
                self.pg_run(api)
                self.assert_pg_bound(api, 'c' * 40, before + [('DELETE', '/releases/assets')] * uploads +
                                     [('PATCH', '/releases/1')] + [('POST', '/releases/1/assets')] * 7 +
                                     [('PATCH', '/releases/1')])

    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_adoption_resumes_after_interrupted_deletion_or_retarget(self, _history):
        # AC5: every intermediate adoption state is adoptable by the next run.
        from tools.app_products import PG
        self.trust, self.secret = test_identity(app=PG)
        tail = [('POST', '/releases/1/assets')] * 7 + [('PATCH', '/releases/1')]
        for case in ('deletion', 'patch-applied', 'patch-lost'):
            with self.subTest(case=case):
                api = self.pg_orphan(4)
                before = list(api.writes)
                clock, delays = [0], []

                def sleep(seconds):
                    delays.append(seconds)
                    clock[0] += seconds
                with patch.object(channel.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(
                        channel.time, 'sleep', side_effect=sleep):
                    if case == 'deletion':
                        api.move_main = ('DELETE', '/releases/assets/', 2, 'd' * 40)
                        self.pg_run(api, failure='adopt view=ci attempt=1 field=main/push')
                        self.assertEqual((len(api.entries[0]['assets']), api.entries[0]['target_commitish']),
                                         (2, 'a' * 40))
                        self.pg_run(api)
                        expected = before + [('DELETE', '/releases/assets')] * 4 + [('PATCH', '/releases/1')] + tail
                        self.assert_pg_bound(api, 'd' * 40, expected)
                    elif case == 'patch-applied':
                        api.lose = ('PATCH', '/releases/1', True)
                        self.pg_run(api)
                        expected = before + [('DELETE', '/releases/assets')] * 4 + [('PATCH', '/releases/1')] + tail
                        self.assert_pg_bound(api, 'c' * 40, expected)
                        self.assertEqual(delays, [])
                    else:
                        api.lose = ('PATCH', '/releases/1', False)
                        self.pg_run(api, failure='retarget view=catalog attempt=4 field=retarget')
                        self.assertEqual(delays, [1, 2, 4])
                        self.assertEqual((api.entries[0]['assets'], api.entries[0]['target_commitish']), ([], 'a' * 40))
                        api.move('e' * 40)
                        self.pg_run(api)
                        expected = before + [('DELETE', '/releases/assets')] * 4 + [('PATCH', '/releases/1')] + tail
                        self.assert_pg_bound(api, 'e' * 40, expected)

    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_changed_or_foreign_draft_is_never_adopted(self, _history):
        # AC6: any single D2 violation stops before the first write and changes nothing.
        from tools.app_products import PG
        self.trust, self.secret = test_identity(app=PG)
        manifest_name, signature_name = channel.MANIFEST, update_verifier.SIGNATURE
        trust = channel.digest(payload.canonical(self.trust))

        def asset(api, name):
            return next(a for a in api.entries[0]['assets'] if a['name'] == name)

        def replace_bytes(api, name, raw):
            row = asset(api, name)
            api.blobs[row['id']] = raw
            row.update(size=len(raw), digest='sha256:' + channel.digest(raw))

        def foreign_asset(api):
            api.blobs[99] = b'x'
            api.entries[0]['assets'].append({'id': 99, 'name': 'other.txt', 'state': 'uploaded', 'size': 1,
                                             'digest': 'sha256:' + channel.digest(b'x'),
                                             'uploader': {'login': PGOrphanGitHub.BOT}})

        def rebind_manifest(api):
            # Correct digest in the body, but the manifest names a different source.
            row = asset(api, manifest_name)
            manifest = json.loads(api.blobs[row['id']])
            manifest['source_commit'] = 'f' * 40
            raw = payload.canonical(manifest)
            old = row['digest'].removeprefix('sha256:')
            replace_bytes(api, manifest_name, raw)
            api.entries[0]['body'] = api.entries[0]['body'].replace(old, channel.digest(raw))

        cases = {
            'author': (4, lambda api: api.entries[0].update(author={'login': 'someone'}), 'field=author'),
            'uploader': (4, lambda api: api.entries[0]['assets'][0].update(uploader={'login': 'someone'}),
                         'field=asset.uploader'),
            'ancestor': (4, lambda api: api.ancestors.clear(), 'view=compare attempt=1 field=ancestor'),
            'trust': (4, lambda api: api.entries[0].update(
                body=api.entries[0]['body'].replace(trust, '0' * 64)), 'field=body'),
            'body': (4, lambda api: api.entries[0].update(body=api.entries[0]['body'] + '\n'), 'field=body'),
            'target': (4, lambda api: api.entries[0].update(target_commitish='f' * 40), 'field=target_commitish'),
            'foreign-asset': (4, foreign_asset, 'field=asset.name'),
            'manifest': (7, lambda api: replace_bytes(api, manifest_name, b'{}'), 'view=manifest attempt=1 field=sha256'),
            'manifest-binding': (7, rebind_manifest, 'view=manifest attempt=1 field=binding'),
            'signature': (7, lambda api: replace_bytes(api, signature_name, b'sig'),
                          'view=signature attempt=1 field=sha256'),
            'tag': (4, lambda api: api.tags.update({api.entries[0]['tag_name']: 'a' * 40}), 'Conflicting PG release tag'),
            'reserved-tag': (4, None, 'field=reserved'),
            'reserved-id': (4, None, 'field=id'),
            'published': (4, lambda api: api.entries[0].update(published_at='2026-01-01T00:00:00Z'),
                          'field=published_at'),
        }
        for case, (uploads, change, failure) in cases.items():
            with self.subTest(case=case):
                api = self.pg_orphan(uploads)
                if change:
                    change(api)
                writes, entries = list(api.writes), json.loads(json.dumps(api.entries))
                tag = api.entries[0]['tag_name']
                guards = {'reserved-tag': patch.object(channel, 'PG_RESERVED_TAGS', frozenset({tag})),
                          'reserved-id': patch.object(channel, 'PG_RESERVED_IDS', frozenset({1}))}
                with guards.get(case, nullcontext()):
                    self.pg_run(api, failure=failure)
                self.assertEqual(api.writes, writes)
                self.assertEqual(api.entries, entries)

    @contextmanager
    def pg_clock(self):
        clock, delays = [0], []

        def sleep(seconds):
            delays.append(seconds)
            clock[0] += seconds
        with patch.object(channel.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(
                channel.time, 'sleep', side_effect=sleep):
            yield delays

    def pg_starter(self, name=None, *, moved, show=False):
        """A real aborted upload of `name` (default: the MSI); returns the API and the finished count."""
        from tools.app_products import PG
        api = self.api = PGOrphanGitHub()
        api.show_starter = show
        _, manifest = self.candidate(app=PG)
        api.interrupt = name or next(n for n in manifest['assets'] if n.endswith('.msi'))
        interrupted = api.interrupt
        with self.pg_clock():
            self.pg_run(api, failure=r'^PG upload view=\w+ attempt=\d field=asset\.state$')
        row = api.starter()
        self.assertEqual((row['name'], row['digest'], api.entries[0]['draft']), (interrupted, None, True))
        self.assertNotIn(('DELETE', '/releases/assets'), api.writes)
        if moved:
            api.move('c' * 40)
        return api, len(api.entries[0]['assets']) - 1

    def pg_recovery(self, finished, *, moved):
        """The writes of one complete recovery run."""
        kept = 0 if moved else finished
        return ([('DELETE', '/releases/assets')] * (finished + 1 - kept) + [('PATCH', '/releases/1')] * moved +
                [('POST', '/releases/1/assets')] * (7 - kept) + [('PATCH', '/releases/1')])

    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_unfinished_upload_is_cleaned(self, _history):
        # C-AC1/2/3: the next run on newer main or the same source removes the own starter asset.
        from tools.app_products import PG
        self.trust, self.secret = test_identity(app=PG)
        for moved in (True, False):
            for name, show in ((None, False), (None, True), ('inputs.json', False), (channel.MANIFEST, False),
                               (update_verifier.SIGNATURE, False), (update_verifier.SIGNATURE, True)):
                with self.subTest(moved=moved, name=name, show=show):
                    api, finished = self.pg_starter(name, moved=moved, show=show)
                    before = list(api.writes)
                    kept = [a['id'] for a in api.entries[0]['assets'] if a['state'] == 'uploaded']
                    with self.pg_clock() as delays:
                        self.pg_run(api)
                    self.assertEqual(delays, [])
                    self.assert_pg_bound(api, api.source, before + self.pg_recovery(finished, moved=moved))
                    ids = {a['id'] for a in api.entries[0]['assets']}
                    self.assertEqual(ids & set(kept), set() if moved else set(kept))

    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_unfinished_upload_within_the_run(self, _history):
        # C-AC4: a starter right after its upload is lag; it is never deleted or repeated in this run.
        from tools.app_products import PG
        self.trust, self.secret = test_identity(app=PG)
        for answer in (False, True):
            for show in (False, True):
                with self.subTest(answer=answer, show=show):
                    api = self.api = PGOrphanGitHub()
                    api.interrupt, api.finish_after = 'START.txt', 2
                    api.answer, api.show_starter = answer, show
                    with self.pg_clock() as delays:
                        self.pg_run(api)
                    self.assertEqual(delays, [1, 2])
                    self.assert_pg_bound(api, 'a' * 40, [('POST', '/releases')] + [('POST', '/releases/1/assets')] * 7 +
                                         [('PATCH', '/releases/1')])
        api = self.api = PGOrphanGitHub()
        api.interrupt = 'START.txt'
        with self.pg_clock() as delays:
            self.pg_run(api, failure='^PG upload view=assets attempt=4 field=asset.state$')
        self.assertEqual(delays, [1, 2, 4])
        self.assertEqual(api.writes, [('POST', '/releases')] +
                         [('POST', '/releases/1/assets')] * len(api.entries[0]['assets']))

    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_unfinished_cleanup_resumes(self, _history):
        # C-AC5: aborts around the deletion and unknown outcomes stay recoverable.
        from tools.app_products import PG
        self.trust, self.secret = test_identity(app=PG)
        for moved in (True, False):
            for case in ('before', 'after', 'lost', 'applied', 'finished'):
                with self.subTest(moved=moved, case=case):
                    api, finished = self.pg_starter('START.txt', moved=moved)
                    before = list(api.writes)
                    phase = 'adopt' if moved else 'cleanup'
                    source, written = api.source, []
                    failure = f'^PG {phase} view=ci attempt=1 field=main/push$'
                    if case == 'before':
                        # Main moves on the last read before the first deletion.
                        api.move_main = (('GET', '/compare/', 1, 'd' * 40) if moved else
                                         ('GET', '/releases/assets/', finished, 'd' * 40))
                    elif case == 'after':
                        api.move_main = ('DELETE', '/releases/assets/', 1, 'd' * 40)
                        written = [('DELETE', '/releases/assets')]
                        if not moved:
                            failure = '^PG upload view=ci attempt=1 field=main/push$'
                    elif case == 'finished':
                        # The upload completes while it is being observed.
                        api.finish_after = 1 if moved else 2
                        failure = f'^PG {phase} view=\\w+ attempt=1 field=asset.identity$'
                    else:
                        api.lose = ('DELETE', '/releases/assets/', case == 'applied')
                        failure = None if case == 'applied' else (
                            f'^PG {phase} view=\\w+ attempt=4 field=asset.deleted$')
                    with self.pg_clock() as delays:
                        self.pg_run(api, failure=failure)
                    self.assertEqual(delays, [1, 2, 4] if case == 'lost' else [])
                    if failure:
                        self.assertEqual(api.writes, before + written)
                        with self.pg_clock():
                            self.pg_run(api)
                    if case in ('before', 'after'):
                        source, expected = 'd' * 40, self.pg_recovery(finished, moved=True)
                    elif case == 'finished' and not moved:
                        # The completed upload is an ordinary finished asset now.
                        expected = self.pg_recovery(finished + 1, moved=False)[1:]
                    else:
                        expected = self.pg_recovery(finished, moved=moved)
                    self.assert_pg_bound(api, source, before + expected)

    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_foreign_or_changed_unfinished_upload_is_kept(self, _history):
        # C-AC6: every deviation stops before the first write and changes nothing.
        from tools.app_products import PG
        self.trust, self.secret = test_identity(app=PG)

        def entry(**fields):
            return lambda api: api.entries[0].update(fields)

        def starter(**fields):
            return lambda api: api.starter().update(fields)

        def view(**fields):
            def change(api):
                api.show_starter, api.view_change = True, fields
            return change

        def duplicate(api):
            api.entries[0]['assets'].append(dict(api.starter(), id=99))

        def corrupt(api):
            api.blobs[api.entries[0]['assets'][0]['id']] = b'wrong'

        both = {
            'uploader': (starter(uploader={'login': 'someone'}), 'asset.uploader'),
            'no-uploader': (starter(uploader=None), 'asset.uploader'),
            'name': (starter(name='other.txt'), 'asset.name'),
            'duplicate': (duplicate, 'asset.name'),
            'open': (starter(state='open'), 'asset.state'),
            'id': (starter(id=0), 'asset.id'),
            'view-id': (view(id=98), 'asset.identity'),
            'view-uploader': (view(uploader={'login': 'someone'}), 'asset.uploader'),
            'view-state': (view(state='open'), 'asset.state'),
        }
        superseded = {
            'view-name': (view(name='delivery.json'), 'asset.(identity|name)'),
            'author': (entry(author={'login': 'someone'}), 'author'),
            'body': (entry(body='other'), 'body'),
            'target': (entry(target_commitish='f' * 40), 'target_commitish'),
            'published': (entry(published_at='2026-01-01T00:00:00Z'), 'published_at'),
            'ancestor': (lambda api: api.ancestors.clear(), 'ancestor'),
        }
        same = {'view-name': (view(name='delivery.json'), 'asset.(state|name)'),
                'body': (entry(body='other'), 'body'), 'bytes': (corrupt, 'bytes')}
        for moved, cases in ((True, both | superseded), (False, both | same)):
            for case, (change, field) in cases.items():
                with self.subTest(moved=moved, case=case):
                    api, _ = self.pg_starter('START.txt', moved=moved)
                    change(api)
                    writes, entries = list(api.writes), json.loads(json.dumps(api.entries))
                    with self.pg_clock() as delays:
                        self.pg_run(api, failure=f'^PG {"adopt" if moved else "resume"} .* field={field}$')
                    self.assertEqual((api.writes, api.entries, delays), (writes, entries, []))

    @patch.object(channel, 'pg_history', return_value=None)
    def test_pg_stale_catalog_page_after_create(self, _history):
        # AC1/AC2: one shifted page is tolerated without extra writes; changed history still stops.
        from tools.app_products import PG
        self.trust, self.secret = test_identity(app=PG)
        plan, _ = self.candidate(app=PG)
        scenarios = {'gap': ([], 9), 'shift': ([1], 9), 'gap4': ([1], 9), 'foreign': ('field=history', 1),
                     'changed': ('field=history', 1), 'gone': ('field=history', 1),
                     'variant': ('field=duplicate id', 1), 'tag-variant': ('field=duplicate', 1)}
        for scenario, (expected, writes) in scenarios.items():
            with self.subTest(scenario=scenario):
                api = MemoryGitHub(app=PG)
                api.entries = [{'id': i, 'tag_name': f'work-prod-{i}', 'assets': [], 'draft': False,
                                'prerelease': True, 'body': str(i)} for i in range(1, 151)]
                original = api.request
                clock, delays, observations = [0], [], [0]

                def sleep(seconds):
                    delays.append(seconds)
                    clock[0] += seconds

                def request(path, **options):
                    route = path.removeprefix(channel.PREFIX)
                    if scenario == 'gone' and route == '/releases/120' and api.writes:
                        return None
                    result = original(path, **options)
                    if not route.startswith('/releases?') or api.writes != [('POST', '/releases')]:
                        return result
                    first = route.endswith('&page=1')
                    observations[0] += first
                    if observations[0] != 1 and scenario in ('gap', 'shift', 'gap4'):
                        return result
                    ids = {r['id'] for r in result}
                    # A full first page must stay full, or the reader stops paging early.
                    if scenario in ('gap', 'gone'):
                        return [r for r in result if r['id'] != 120]
                    if scenario == 'gap4':
                        return [r for r in result if r['id'] not in (110, 120, 130, 140)]
                    if scenario == 'shift' and not first:
                        # Stale first page: the boundary entry repeats and the new draft is missing.
                        return [dict(api.entries[99])] + [r for r in result if r['id'] != 151]
                    if scenario == 'foreign' and not first:
                        return result + [{'id': 999, 'tag_name': 'work-prod-x', 'assets': []}]
                    if scenario == 'changed' and 5 in ids:
                        return [dict(r, body='changed') if r['id'] == 5 else r for r in result]
                    if scenario == 'variant' and not first:
                        return result + [dict(api.entries[4], body='other')]
                    if scenario == 'tag-variant' and not first:
                        return result + [dict(result[-1], id=998)]
                    return result

                with patch.object(api, 'request', side_effect=request), patch.object(
                        update_verifier, 'production_trust', return_value=self.trust), patch.object(
                            channel.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(
                                channel.time, 'sleep', side_effect=sleep):
                    if isinstance(expected, list):
                        self.publish(api, self.root, plan, enabled=True, app=PG)
                        self.assertEqual(delays, expected)
                        self.assertFalse(api.entries[-1]['draft'])
                        self.assertEqual(len(api.entries), 151)
                    else:
                        with self.assertRaisesRegex(ValueError, 'PG create view=catalog attempt=1 ' + expected):
                            self.publish(api, self.root, plan, enabled=True, app=PG)
                        self.assertEqual(delays, [])
                self.assertEqual(len(api.writes), writes)

    def test_pg_reserved_draft_and_bound_recovery(self):
        from tools.app_products import PG
        from tools.production_workspace import update_client
        api = self.api
        api.app = PG
        self.trust, self.secret = test_identity(app=PG)
        trust = channel.digest(payload.canonical(self.trust))
        with patch.object(update_verifier, 'production_trust', return_value=self.trust):
            for i in range(1, 125):
                api.tags[f'pg-v0.1.{i}'] = api.source
                api.entries.append(dict(id=i, tag_name=f'pg-v0.1.{i}', draft=False, prerelease=False,
                                        target_commitish=api.source, assets=[], body='old'))
            pins = []
            for i in (125, 126):
                _, v = self.candidate(f'0.1.{i}', app=PG)
                files = {n: (self.root / n).read_bytes() for n in v['assets']}
                raw, sig = update_verifier._sign(v, files, self.secret, self.trust, app=PG)
                pins.append((i, channel.digest(raw), channel.digest(sig)))
                body = channel.draft_body(PG, v, raw, sig, {'trust_sha256': trust})
                api.request(channel.PREFIX + '/releases', method='POST', value=dict(
                    name=v['tag'], tag_name=v['tag'], target_commitish=api.source, draft=True, prerelease=False, body=body))
                path = channel.PREFIX + f'/releases/{i}'
                for n, b in {**files, channel.MANIFEST: raw, update_verifier.SIGNATURE: sig}.items():
                    api.request(path + '/assets?name=' + n, method='POST', raw=b)
                if i == 125:
                    api.request(path, method='PATCH', value={'draft': False})

            validate_cut = channel.pg_cut
            # Replay the historical recovery before the final old build existed.
            with patch.multiple(channel, PG_BASE=pins[0][:2], PG_RESERVED=pins[1], PG_TRUST=trust), patch.object(
                    channel, 'pg_cut') as cut:
                api.writes.clear()
                reserved = dict(id=487184982, tag_name='pg-v0.1.127', name='pg-v0.1.127', draft=True,
                                prerelease=False, published_at=None, target_commitish=channel.PG_EMPTY_SOURCE,
                                body=channel.PG_EMPTY_BODY, assets=[])
                api.entries.append(dict(reserved))
                base = channel.authority(api, app=PG)
                self.assertIsNone(channel.next_version({'sha256': v['payload_fingerprint']}, base, app=PG))
                self.assertEqual(channel.next_version({'sha256': 'changed'}, base, app=PG), '0.1.128')
                rows = [{'file': 'next.py', 'mode': '100644', 'bytes': 1, 'sha256': '1' * 64}]
                inventory = {'format': 'picross-app-inputs-v1', 'sha256': channel.digest(payload.canonical(rows)),
                             'files': rows}
                plan, _ = self.candidate('0.1.128', base, app=PG, inventory=inventory)
                plan['format'] = 'picross-pg-plan-v1'

                def publish():
                    self.publish(api, self.root, plan, enabled=True, app=PG)

                with self.assertRaisesRegex(ValueError, 'approval'):
                    publish()
                empty = api.entries.pop()
                with patch('builtins.print') as report:
                    self.assertEqual(channel.authority(api, app=PG, public=True), base)
                    report.assert_called_once_with(
                        'PG 127 draft hidden or missing. Authenticated verification required before signing.')
                with self.assertRaisesRegex(ValueError, 'reservation'):
                    channel.authority(api, app=PG)
                draft = api.entries.pop()
                self.assertEqual(channel.authority(api, app=PG, public=True), base)
                with self.assertRaisesRegex(ValueError, 'reservation'):
                    channel.authority(api, app=PG)
                api.entries.extend([draft, empty])
                for key, bad in [('id', 333), ('body', ''), ('draft', False), ('target_commitish', 'b' * 40),
                                 ('prerelease', True), ('name', 'other'), ('assets', [{}]), ('published_at', 'now')]:
                    with self.subTest(key=key), patch.dict(empty, {key: bad}), self.assertRaises(ValueError):
                        channel.authority(api, app=PG)
                with patch.dict(api.tags, {empty['tag_name']: api.source}), self.assertRaises(ValueError):
                    channel.authority(api, app=PG)
                for key, bad in [('id', 333), ('body', ''), ('draft', False), ('target_commitish', 'b' * 40)]:
                    with patch.dict(draft, {key: bad}), self.assertRaises(ValueError):
                        channel.authority(api, app=PG)
                with patch.dict(api.tags, {draft['tag_name']: api.source}), self.assertRaises(ValueError):
                    channel.authority(api, app=PG)
                for asset in draft['assets']:
                    with patch.dict(api.blobs, {asset['id']: b'bad'}), self.assertRaises(ValueError):
                        channel.authority(api, app=PG)
                self.assertEqual(api.writes, [])
                with patch.dict(os.environ, PG_RECOVERY_PLAN_SHA256=channel.digest(payload.canonical(plan))):
                    with patch.dict(plan, run_attempt=2), self.assertRaisesRegex(ValueError, 'approval'):
                        publish()
                    original = api.request

                    def lose_claim(path, **options):
                        result = original(path, **options)
                        if path.endswith('/git/refs') and options.get('method') == 'POST':
                            api.catalog_owner = 'b' * 40
                        return result

                    with patch.object(api, 'request', side_effect=lose_claim), self.assertRaisesRegex(ValueError, 'lease'):
                        publish()
                    self.assertEqual(api.catalog_owner, 'b' * 40)
                    self.assertEqual(api.writes, [])
                    api.catalog_owner = None
                    api.fail_upload = 'START.txt'
                    publish()
                self.assertEqual(len(api.entries), 128)
                self.assertEqual(api.entries[-2], reserved)
                self.assertNotIn(empty['tag_name'], api.tags)
                self.assertTrue(draft['draft'])
                self.assertNotIn(draft['tag_name'], api.tags)
                latest = channel.release_files(api, api.entries[-1], app=PG, authority_record=True)
                self.assertEqual(latest['manifest']['version'], '0.1.128')
                transport = MagicMock()
                transport.read.return_value = payload.canonical(api.entries[-4:])
                self.assertEqual(update_client.latest_release(transport, None, 60, app=PG)['id'], 128)
                pin = latest['id'], latest['sha256'], latest['signature_sha256']
                with patch.object(channel, 'PG_128', pin):
                    last = self.check_pg_130(latest, inventory)
                    cut.side_effect = validate_cut
                    self.check_pg_switch(last, inventory)
                del api.entries[1]
                with self.assertRaisesRegex(ValueError, 'gap'):
                    channel.authority(api, app=PG)

    def test_published_history_binding_is_specific_to_release_and_original_manifest(self):
        planned, manifest = self.candidate()
        self.publish(self.api, self.root, planned, enabled=True)
        entry = self.api.entries[0]
        signed = self.signed(manifest)
        identity = (entry['id'], channel.digest(payload.canonical(signed)))
        migrated = 'd' * 40
        self.api.tags[manifest['tag']] = migrated
        with patch.dict(channel.MIGRATED_RELEASE_TAGS, {identity: migrated}, clear=True):
            self.assertEqual(channel.release_files(self.api, entry), signed)
            with self.assertRaisesRegex(ValueError, 'Conflicting'):
                channel.verify_tag(self.api, signed, allow_missing=True)
            with self.assertRaisesRegex(ValueError, 'Conflicting'):
                channel.release_files(self.api, {**entry, 'draft': True})
            with patch.dict(channel.MIGRATED_RELEASE_TAGS, {(entry['id'], '0' * 64): migrated}, clear=True):
                with self.assertRaisesRegex(ValueError, 'Conflicting'):
                    channel.release_files(self.api, entry)
            with patch.dict(channel.MIGRATED_RELEASE_TAGS, {(entry['id'] + 1, identity[1]): migrated}, clear=True):
                with self.assertRaisesRegex(ValueError, 'Conflicting'):
                    channel.release_files(self.api, entry)
            self.api.tags[manifest['tag']] = 'e' * 40
            with self.assertRaisesRegex(ValueError, 'Conflicting'):
                channel.release_files(self.api, entry)

    def test_trust_gates_reject_pr_fork_dispatch_failed_and_nonmain(self):
        channel.trusted_run(self.api, 9, self.api.source)
        cases = [('event', 'pull_request'), ('event', 'workflow_dispatch'), ('conclusion', 'failure'),
                 ('conclusion', 'skipped'), ('status', 'in_progress'), ('head_branch', 'feature'),
                 ('head_sha', 'c' * 40), ('workflow_id', 99)]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                before = self.api.run[key]; self.api.run[key] = value
                with self.assertRaises(ValueError):
                    channel.trusted_run(self.api, 9, 'a' * 40)
                self.api.run[key] = before
        self.api.run['head_repository']['id'] = 1
        with self.assertRaisesRegex(ValueError, 'Foreign'):
            channel.trusted_run(self.api, 9, 'a' * 40)
        self.assertEqual(self.api.writes, [])

    def test_missing_required_check_and_stale_main_fail(self):
        self.api.jobs[1]['conclusion'] = 'skipped'
        with self.assertRaisesRegex(ValueError, 'required check'):
            channel.trusted_run(self.api, 9, self.api.source)
        self.api.jobs[1]['conclusion'] = 'success'; self.api.source = 'b' * 40
        with self.assertRaisesRegex(ValueError, 'superseded'):
            channel.trusted_run(self.api, 9, 'a' * 40)

    def test_partial_upload_is_hidden_and_resumes_without_overwriting(self):
        planned, manifest = self.candidate()
        self.api.fail_upload = 'START.txt'
        with self.assertRaisesRegex(RuntimeError, 'lost upload'):
            self.publish(self.api, self.root, planned, enabled=True)
        self.assertTrue(self.api.entries[0]['draft'])
        self.assertIsNone(channel.authority(self.api))
        self.publish(self.api, self.root, planned, enabled=True)
        self.assertFalse(self.api.entries[0]['draft'])
        self.assertEqual(channel.authority(self.api)['manifest'], self.signed(manifest))
        self.assertEqual(len(self.api.blobs), 7)
        self.assertTrue(all(method in {'POST', 'PATCH'} for method, _ in self.api.writes))
        # A duplicate event is planned as a no-op; a stale pre-publication plan
        # cannot overwrite the already published same version.
        writes = list(self.api.writes)
        with self.assertRaisesRegex(ValueError, 'authority changed'):
            self.publish(self.api, self.root, planned, enabled=True)
        self.assertEqual(writes, self.api.writes)

    def test_same_version_conflicting_assets_or_tags_are_not_overwritten(self):
        planned, manifest = self.candidate()
        self.api.fail_upload = 'START.txt'
        with self.assertRaises(RuntimeError):
            self.publish(self.api, self.root, planned, enabled=True)
        self.api.blobs[1] = b'changed'
        writes = len(self.api.writes)
        with self.assertRaises(ValueError):
            self.publish(self.api, self.root, planned, enabled=True)
        self.assertEqual(len(self.api.writes), writes)
        self.api.tags[manifest['tag']] = 'c' * 40
        with self.assertRaisesRegex(ValueError, 'Conflicting PW release tag'):
            self.publish(self.api, self.root, planned, enabled=True)

    def test_activation_diagnostic_and_main_race_cannot_publish(self):
        planned, _ = self.candidate()
        with self.assertRaisesRegex(ValueError, 'gate is closed'):
            self.publish(self.api, self.root, planned, enabled=False)
        with self.assertRaisesRegex(ValueError, 'gate is closed'):
            self.publish(self.api, self.root, {**planned, 'diagnostic': True}, enabled=True)
        self.assertEqual(self.api.writes, [])
        self.api.change_main_after_upload = True
        with self.assertRaisesRegex(ValueError, 'superseded'):
            self.publish(self.api, self.root, planned, enabled=True)
        self.assertTrue(self.api.entries[0]['draft'])

    def test_wrong_msi_manifest_inventory_and_foreign_versions_fail_closed(self):
        planned, manifest = self.candidate()
        for name in manifest['assets']:
            files = {n: (self.root / n).read_bytes() for n in manifest['assets']}
            files[name] += b'corrupted'
            with self.subTest(name=name), self.assertRaises(ValueError):
                channel.verify_files(manifest, files)
        for version in ('0.1.0', '0.0.9', '1.0.0', '0.1.01'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                channel.validate_manifest({**manifest, 'version': version, 'tag': 'pw-v' + version})
        with self.assertRaises(ValueError):
            channel.validate_manifest({**manifest, 'repository': 'foreign/repo'})
        with self.assertRaises(ValueError):
            channel.strict_json(b'{"version":1,"version":2}')

    def test_signing_activation_missing_secret_roots_and_main_environment_fail_before_writes(self):
        planned, _ = self.candidate()
        for enabled, signing in ((False, False), (False, True), (True, False)):
            with self.subTest(enabled=enabled, signing=signing), self.assertRaises(ValueError):
                channel.publish(self.api, self.root, planned, enabled=enabled, signing_enabled=signing, secret=self.secret)
        for secret in (None, 'malformed', test_identity()[1]):
            with self.subTest(secret_present=bool(secret)), self.assertRaises(ValueError):
                channel.publish(self.api, self.root, planned, enabled=True, signing_enabled=True, secret=secret)
        for trust in ({'format': 'picross-pw-trust-v1', 'accepted': {}, 'blocked': [], 'active_signer': None},
                      {**self.trust, 'blocked': [self.trust['active_signer']]}):
            with patch.object(update_verifier, 'production_trust', return_value=trust), self.assertRaises(ValueError):
                self.publish(self.api, self.root, planned, enabled=True)
        original = self.api.request
        for environment in (None, {'name': self.api.app.environment, 'deployment_branch_policy': None}):
            def request(path, **kwargs):
                return environment if path.endswith('/environments/pw-app-release') else original(path, **kwargs)
            with patch.object(self.api, 'request', side_effect=request), self.assertRaises(ValueError):
                self.publish(self.api, self.root, planned, enabled=True)
        with patch.object(self.api, 'pages', wraps=self.api.pages) as pages:
            original_pages = self.api.pages._mock_wraps
            pages.side_effect = lambda path, key=None: [{'name': '*', 'type': 'branch'}] if 'deployment-branch-policies' in path else original_pages(path, key)
            with self.assertRaisesRegex(ValueError, 'only the main'):
                self.publish(self.api, self.root, planned, enabled=True)
        self.assertEqual(self.api.writes, [])

    def test_signature_partial_upload_conflict_and_changed_trust_do_not_overwrite(self):
        planned, _ = self.candidate()
        self.api.fail_upload = update_verifier.SIGNATURE
        with self.assertRaises(RuntimeError):
            self.publish(self.api, self.root, planned, enabled=True)
        self.assertTrue(self.api.entries[0]['draft'])
        writes = list(self.api.writes)
        other, _ = test_identity()
        changed = {**self.trust, 'accepted': {**self.trust['accepted'], **other['accepted']}}
        with patch.object(update_verifier, 'production_trust', return_value=changed), self.assertRaisesRegex(ValueError, 'configuration changed'):
            self.publish(self.api, self.root, planned, enabled=True)
        signature_asset = next(a for a in self.api.entries[0]['assets'] if a['name'] == update_verifier.SIGNATURE)
        self.api.blobs[signature_asset['id']] += b'changed'
        with self.assertRaises(ValueError):
            self.publish(self.api, self.root, planned, enabled=True)
        self.assertEqual(self.api.writes, writes)

    def test_historical_v1_authority_remains_readable_but_cannot_authorize_installation(self):
        _, manifest = self.candidate()
        entry = {'id': 1, 'tag_name': manifest['tag'], 'target_commitish': manifest['source_commit'],
                 'draft': False, 'prerelease': False, 'assets': []}
        self.api.entries.append(entry)
        self.api.tags[manifest['tag']] = manifest['source_commit']
        for name in [*manifest['assets'], 'manifest.json']:
            raw = (self.root / name).read_bytes()
            identity = len(self.api.blobs) + 1; self.api.blobs[identity] = raw
            entry['assets'].append({'id': identity, 'name': name, 'state': 'uploaded',
                                    'size': len(raw), 'digest': 'sha256:' + channel.digest(raw)})
        self.assertEqual(channel.authority(self.api)['manifest'], manifest)
        self.assertEqual(channel.next_version({'sha256': 'changed'}, channel.authority(self.api)), '0.1.2')
        with self.assertRaisesRegex(ValueError, 'Legacy'):
            update_verifier.verify_candidate((self.root / 'manifest.json').read_bytes(), b'', {})
        # A corrupt published v2 authority cannot be skipped/reset to the anchor.
        raw, signed = update_verifier._sign(manifest, {name: (self.root / name).read_bytes() for name in manifest['assets']},
                                            self.secret, self.trust)
        manifest_asset = next(a for a in entry['assets'] if a['name'] == 'manifest.json')
        self.api.blobs[manifest_asset['id']] = raw
        manifest_asset.update(size=len(raw), digest='sha256:' + channel.digest(raw))
        with self.assertRaisesRegex(ValueError, 'Unexpected release assets'):
            channel.authority(self.api)  # Missing signature; no unsigned fallback.

    def test_real_inspector_rejects_wrong_portable_zip_hash_before_msi_access(self):
        planned, manifest = self.candidate()
        report = json.loads((self.root / 'delivery.json').read_bytes())
        report.update(zip_bytes=7, zip_sha256='0' * 64)
        (self.root / 'delivery.json').write_bytes(payload.canonical(report))
        (self.root / 'Picross-Start-windows-x64.zip').write_bytes(b'bad-zip')
        (self.root / 'input-audit.json').write_bytes(payload.canonical(
            {'fingerprint': planned['payload_fingerprint'], 'repository_inputs': ['synthetic.py']}))
        inputs = json.loads((self.root / 'inputs.json').read_bytes())
        with patch.object(verify_installer, 'fingerprint', return_value=inputs), \
                patch.object(verify_installer, 'msi_properties') as msi:
            with self.assertRaisesRegex(RuntimeError, 'ZIP byte mismatch'):
                verify_installer.verify(self.root, self.root / 'inspection-output', planned['source_commit'],
                                        compare_build=True, version=planned['version'])
            msi.assert_not_called()

    def test_authority_change_during_upload_leaves_draft_unpublished(self):
        planned, _ = self.candidate()
        original = channel.authority
        calls = []
        def changed(api, **kwargs):
            calls.append(1)
            return original(api) if len(calls) <= 2 else {'changed': True}
        with patch.object(channel, 'authority', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'authority changed'):
                self.publish(self.api, self.root, planned, enabled=True)
        self.assertTrue(self.api.entries[0]['draft'])

    def test_transient_get_is_retried_but_mutation_is_not(self):
        error = urllib.error.HTTPError('https://api.github.com', 503, 'synthetic', {}, None)
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"id":1}'
        opener = MagicMock()
        opener.open.side_effect = [error, response]
        with patch.object(channel.urllib.request, 'build_opener', return_value=opener), patch.object(channel.time, 'sleep'):
            self.assertEqual(channel.GitHub('synthetic').request(channel.PREFIX + '/releases/1'), {'id': 1})
            self.assertEqual(opener.open.call_count, 2)
            opener.open.side_effect = error
            with self.assertRaises(RuntimeError):
                channel.GitHub('synthetic').request(channel.PREFIX + '/releases', method='POST', value={})
            self.assertEqual(opener.open.call_count, 3)

    def test_read_only_distribution_target_authenticates_reads_but_never_writes(self):
        target = channel.GitHub('synthetic', distribution=channel.PW.distribution, read_only=True)
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"id":1}'
        opener = MagicMock()
        opener.open.return_value = response
        prefix = channel.repository_prefix(target)
        with patch.object(channel.urllib.request, 'build_opener', return_value=opener):
            self.assertEqual(target.request(prefix + '/releases/1'), {'id': 1})
            self.assertEqual(opener.open.call_args.args[0].get_header('Authorization'), 'Bearer synthetic')
            with self.assertRaisesRegex(ValueError, 'Target write credential required'):
                target.request(prefix + '/releases', method='POST', value={})
        self.assertEqual(opener.open.call_count, 1)
        with self.assertRaisesRegex(ValueError, 'Separate target write credential required'):
            channel.publish(channel.GitHub('source'), self.root, {}, enabled=True, target=target)
        with self.assertRaisesRegex(ValueError, 'only for a distribution target'):
            channel.GitHub('synthetic', read_only=True)

    def test_committed_fingerprint_ignores_irrelevant_changes_and_includes_new_modules_modes(self):
        root = self.root
        def write(name, raw):
            path = root / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        def commit():
            payload.git(root, 'add', '.')
            payload.git(root, '-c', 'user.name=synthetic', '-c', 'user.email=synthetic@example.invalid', 'commit', '-qm', 'synthetic')
        payload.git(root, 'init', '-q')
        source = Path(__file__).resolve().parents[1]
        methods = payload.pw_method_files(lambda name: (source / name).read_bytes())
        for name in sorted(methods):
            write(name, (source / name).read_bytes())
        for name in ('tools/ci_modular.py', 'tools/ci_growth.py'):
            write(name, (source / name).read_bytes())
        write('tools/puzzle_production/reader.py', b'reader=1\n'); commit()
        first = payload.fingerprint(root)
        self.assertTrue(methods <= {row['file'] for row in first['files']})
        for name in ('tools/puzzle_production/za1_fixtures.py', 'tools/production_workspace/smoke_windows.py'):
            write(name, b'test-only fixture\n')
        commit()
        self.assertEqual(first, payload.fingerprint(root), 'Test-only code must not trigger an app update')
        for name in ('content/a.json', 'game/main.gd', 'docs/NOT-PACKAGED.md', 'tools/ci_modular.py',
                     'tools/work_ref_check.py'):
            write(name, b'irrelevant'); commit()
            self.assertEqual(first, payload.fingerprint(root))
        for name in ('tools/ci_growth.py', 'tools/publish_git.py', 'tools/work_publish.py',
                     'tools/puzzle_production/difficulty_preview_method.json',
                     'tools/puzzle_production/difficulty_preview_rating.py'):
            with self.subTest(name=name):
                write(name, (source / name).read_bytes() + b'\n')
                self.assertEqual(first, payload.fingerprint(root), 'Working bytes must not define the fingerprint')
                commit()
                updated = payload.fingerprint(root)
                self.assertNotEqual(first['sha256'], updated['sha256'])
                first = updated
        write('tools/work_refs.py', b'CLEAN_MAIN = "anchor"\n'); commit()
        with_anchor = payload.fingerprint(root)
        self.assertNotEqual(first['sha256'], with_anchor['sha256'])
        self.assertIn('tools/work_refs.py', {row['file'] for row in with_anchor['files']})
        write('tools/puzzle_production/new_reader.py', b'new=1\n'); commit()
        second = payload.fingerprint(root)
        self.assertNotEqual(with_anchor['sha256'], second['sha256'])
        payload.git(root, 'update-index', '--chmod=+x', 'tools/puzzle_production/new_reader.py')
        payload.git(root, '-c', 'user.name=synthetic', '-c', 'user.email=synthetic@example.invalid', 'commit', '-qm', 'mode')
        self.assertNotEqual(second['sha256'], payload.fingerprint(root)['sha256'])
        blob = payload.git(root, 'rev-parse', 'HEAD:tools/puzzle_production/new_reader.py').decode().strip()
        payload.git(root, 'update-index', '--add', '--cacheinfo', '120000,' + blob + ',tools/puzzle_production/link.py')
        payload.git(root, '-c', 'user.name=synthetic', '-c', 'user.email=synthetic@example.invalid', 'commit', '-qm', 'link')
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            payload.fingerprint(root)

    def test_plan_helpers_in_both_committed_app_inventories(self):
        import sys
        from tools.production_workspace import build_windows
        root = self.root
        payload.git(root, 'init', '-q')
        helpers = {'tools/ci_plan.py', 'tools/ci_paths.py'}
        methods = payload.pw_method_files(lambda name: (ROOT / name).read_bytes())
        for name in helpers | methods | {app.package + '/desktop_entry.py' for app in (PW, PE)}:
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        payload.git(root, 'add', '.')
        payload.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'inputs')
        for app in (PW, PE):
            inventory = payload.fingerprint(root, app=app)
            files = {row['file'] for row in inventory['files']}
            expected = helpers | {app.package + '/desktop_entry.py'}
            self.assertLessEqual(expected, files)
            toc = root / 'Analysis.toc'
            toc.write_text(repr([str(root / name) for name in expected]), encoding='utf-8')
            checked = payload.audit_analysis(root, toc, inventory, [], app=app)
            self.assertEqual(set(checked['repository_inputs']), expected)
            with tempfile.TemporaryDirectory() as folder:
                for name in helpers & files:
                    self.assertNotIn(name[:-3].replace('/', '.'), build_windows.frozen_excludes(app))
                    target = Path(folder) / name
                    target.parent.mkdir(exist_ok=True)
                    target.write_bytes((root / name).read_bytes())
                subprocess.run([sys.executable, '-I', '-S', '-c',
                                "import sys; sys.path.insert(0, '.'); from tools.ci_plan import plan_path; "
                                "assert plan_path('fork/picross','feat/Ä') == "
                                "'.ci/plans/231f704abb2a6a21c580bd0d1725f1a501d9b79598d2cf384721829e57b868cf.json'"],
                               cwd=folder, check=True)
            self.assertFalse(Path(folder).exists())

    def test_pw_payload_matches_input_bytes_and_reader_paths(self):
        from tools.puzzle_production import background_assets, background_render, image_normalization

        source = Path(__file__).resolve().parents[1]
        methods = payload.pw_method_files(lambda name: (source / name).read_bytes())
        images = set(background_assets._MODULES) | {
            payload.PRODUCTION + Path(module.__file__).name for module in (background_render, image_normalization)
        }
        self.assertEqual(payload.PW_IMAGE_SOURCES, images)
        # Orientation v3: its 20 hashed implementation sources and one definition.
        self.assertEqual(sum(name.endswith('.py') for name in methods), 20)
        self.assertEqual({name for name in methods if name.endswith('.json')},
                         {payload.PRODUCTION + 'difficulty_preview_method.json'})
        self.assertFalse(any('_0_3' in name or '_0_4' in name or 'sd2_rating' in name or
                             'difficulty_rating' in name for name in methods))
        files, hashes, rows = {}, {}, []
        for name in sorted(methods | images):
            raw = (source / name).read_bytes()
            file = self.root / '_internal' / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(raw)
            files[name] = file
            hashes[name] = channel.digest(raw)
            rows.append({'file': name, 'bytes': len(raw), 'sha256': hashes[name]})
        self.assertEqual(payload.verify_pw_reader_resources({'files': rows}, hashes, files),
                         {'method_resources': {name: hashes[name] for name in methods},
                          'image_resources': {name: hashes[name] for name in images}})
        extra = self.root / '_internal' / payload.PRODUCTION / 'sd2_method_0_4.json'
        extra.write_bytes(b'{}\n')
        with self.assertRaisesRegex(ValueError, 'Incomplete or extra'):
            payload.verify_pw_reader_resources({'files': rows}, hashes,
                                               {**files, payload.PRODUCTION + 'sd2_method_0_4.json': extra})
        with self.assertRaisesRegex(ValueError, 'Unclassified'):
            payload.selected(payload.PRODUCTION + 'sd2_method_0_4.json', app=payload.PW,
                             method_files=methods)
        for leaf in ('difficulty_preview_method.json', 'difficulty_preview_rating.py', 'sd2_verifier.py',
                     'image_normalization.py', 'background_render.py', 'background_io.py'):
            name = payload.PRODUCTION + leaf
            with self.subTest(resource=name):
                with self.assertRaisesRegex(ValueError, 'Incomplete'):
                    payload.verify_pw_reader_resources({'files': rows}, hashes,
                                                       {k: file for k, file in files.items() if k != name})
                with self.assertRaisesRegex(ValueError, 'Incomplete'):
                    payload.verify_pw_reader_resources({'files': rows}, {k: h for k, h in hashes.items() if k != name}, files)
                with self.assertRaisesRegex(ValueError, 'Unbound'):
                    payload.verify_pw_reader_resources({'files': rows}, {**hashes, name: '0' * 64}, files)
                original = files[name].read_bytes()
                files[name].write_bytes(original + b'\n')
                with self.assertRaisesRegex(ValueError, 'differs from committed input'):
                    payload.verify_pw_reader_resources({'files': rows}, hashes, files)
                files[name].write_bytes(original)

    def test_pe_frozen_excludes_pw_motifs_but_retains_strict_source_binding(self):
        # PROD-SLIM added a PW-only phase-label import to current_authoring.
        # PyInstaller discovers imports in functions even when PE never calls them.
        from tools.app_products import PE, PW
        from tools.production_workspace import build_windows
        self.assertIn('motifs', build_windows.PE_WORKSPACE_EXCLUDES)
        self.assertEqual(len(build_windows.PE_WORKSPACE_EXCLUDES),
                         len(set(build_windows.PE_WORKSPACE_EXCLUDES)))
        self.assertFalse(payload.selected('tools/production_workspace/motifs.py', app=PE))
        self.assertTrue(payload.selected('tools/production_workspace/motifs.py', app=PW))
        self.assertTrue(payload.selected('tools/puzzle_production/current_authoring.py', app=PE))
        self.assertTrue(payload.selected('tools/puzzle_production/editor_change.py', app=PE))
        self.assertFalse(set(build_windows.PE_WORKSPACE_EXCLUDES) &
                         {Path(name).stem for name in payload.PE_SHARED if name.endswith('.py')})

    def test_production_writers_excluded_from_frozen_apps_not_fingerprinted(self):
        from tools.app_products import PE, PG, PW
        from tools.production_workspace import build_windows
        expected = {
            'tools.production_git_workspace', 'tools.production_worktree_publish',
            'tools.production_worktree_resume',
            'tools.publish_git', 'tools.work_publish', 'tools.production_remote',
            'tools.production_remote_pr', 'tools.production_remote_steps', 'tools.production_final_prepare',
            'tools.production_remote_basis',
            'tools.production_offer', 'tools.production_offer_context', 'tools.production_offer_detail',
            'tools.production_remote_raster',
        }
        self.assertEqual(set(build_windows.PRODUCTION_WRITER_EXCLUDES), expected)
        for app in (PW, PE):
            with self.subTest(app=app.key):
                excluded = expected - payload.PW_WRITER_MODULES if app == PW else expected
                self.assertTrue(excluded <= set(build_windows.frozen_excludes(app)))
                if app == PW:
                    self.assertFalse(payload.PW_WRITER_MODULES & set(build_windows.frozen_excludes(app)))
                    for name in payload.PW_WRITER_MODULES:
                        self.assertTrue(payload.selected(name.replace('.', '/') + '.py', app=app))
                self.assertTrue(payload.selected('tools/work_refs.py', app=app))
                self.assertTrue(payload.selected('tools/puzzle_production/writer_wait.py', app=app))
                for name in excluded:
                    self.assertFalse(payload.selected(name.replace('.', '/') + '.py', app=app))
                    with self.assertRaisesRegex(RuntimeError, 'Produktionswriter'):
                        build_windows.verify_no_production_writers({name}, app)
                build_windows.verify_no_production_writers({'tools.work_refs'}, app)
        self.assertEqual(build_windows.frozen_excludes(PG), build_windows.FROZEN_EXCLUDES)

    def test_pw_can_validate_saved_raster_corrections_without_derivation_worker(self):
        from tools.production_workspace import build_windows

        # raster_offers imports this lazily when projecting fixed and RP-5 records.
        reader = 'tools.production_remote_raster'
        self.assertIn(reader, payload.PW_WRITER_MODULES)
        self.assertNotIn(reader, build_windows.frozen_excludes(PW))
        self.assertIn(reader, build_windows.frozen_excludes(PE))
        self.assertIn('tools.production_remote_derivation', build_windows.frozen_excludes(PW))

    def test_pw_excludes_ci_runner_only(self):
        from tools.app_products import PG
        from tools.production_workspace import build_windows

        required = {'tools.ci_growth', 'tools.publish_git', 'tools.ci_plan',
                    'tools.ci_paths', 'tools.ci_production_plan'}
        required.update({'tools.production_offer', 'tools.production_offer_context',
                         'tools.production_offer_detail', 'tools.production_remote_inspect'})
        self.assertLessEqual(required, payload.PW_WRITER_MODULES)
        build_windows.verify_no_production_writers(payload.PW_WRITER_MODULES, PW)
        for name in ('ci_modular', 'tools.ci_modular'):
            with self.subTest(name=name):
                self.assertIn(name, build_windows.frozen_excludes(PW))
                self.assertNotIn(name, build_windows.frozen_excludes(PE))
                self.assertNotIn(name, build_windows.frozen_excludes(PG))
                with self.assertRaisesRegex(RuntimeError, 'Produktionswriter'):
                    build_windows.verify_no_production_writers(required | {name}, PW)

    def test_writer_module_imports_are_fingerprinted(self):
        """PyInstaller also follows imports inside functions such as ci_growth.main."""
        import ast
        from tools.production_workspace import build_windows

        def imports(tree):
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    yield from (alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom):
                    prefix = 'tools.' if node.level else ''
                    if node.module is None or node.module == 'tools':
                        yield from ('tools.' + alias.name for alias in node.names)
                    else:
                        yield prefix + node.module

        unselected = set()
        for module in payload.PW_WRITER_MODULES:
            source = ROOT / (module.replace('.', '/') + '.py')
            for name in imports(ast.parse(source.read_bytes())):
                path = 'tools/' + name.removeprefix('tools.').replace('.', '/') + '.py'
                if (ROOT / path).is_file() and not payload.selected(path, app=PW):
                    unselected.add((module, name))

        def missing(excludes):
            return {(module, name) for module, name in unselected if name not in excludes}

        excludes = set(build_windows.frozen_excludes(PW))
        self.assertEqual(missing(excludes - {'ci_modular'}), {('tools.ci_growth', 'ci_modular')})
        self.assertEqual(missing(excludes), set())

    def test_unknown_inputs_and_actual_collector_drift_are_errors(self):
        from tools.production_workspace import build_windows
        self.assertEqual(build_windows.FROZEN_EXCLUDES, ('tools.puzzle_production.za1_fixtures', 'tests'))
        self.assertFalse(payload.selected('tools/puzzle_production/za1_fixtures.py'))
        self.assertFalse(payload.selected('tests/puzzle_production/current_fixtures.py'))
        self.assertTrue(payload.selected('tools/puzzle_production/current_content.py'))
        with self.assertRaisesRegex(ValueError, 'Unclassified'):
            payload.selected('tools/puzzle_production/new-resource.bin')
        entry = self.root / 'tools/production_workspace/desktop_entry.py'
        entry.parent.mkdir(parents=True); entry.write_bytes(b'entry')
        row = {'file': 'tools/production_workspace/desktop_entry.py', 'sha256': channel.digest(b'entry')}
        toc = self.root / 'Analysis.toc'
        toc.write_text(repr([('entry', str(entry), 'PYSOURCE')]))
        result = payload.audit_analysis(self.root, toc, {'sha256': 'x', 'files': [row]}, [])
        self.assertEqual(result['repository_inputs'], [row['file']])
        entry.write_bytes(b'different working bytes')
        with self.assertRaisesRegex(ValueError, 'differs from committed input'):
            payload.audit_analysis(self.root, toc, {'sha256': 'x', 'files': [row]}, [])
        entry.write_bytes(b'entry')
        unknown = self.root / 'outside.py'; unknown.write_bytes(b'not fingerprinted')
        toc.write_text(repr([('entry', str(entry), 'PYSOURCE'), ('new', str(unknown), 'PYMODULE')]))
        with self.assertRaisesRegex(ValueError, 'absent'):
            payload.audit_analysis(self.root, toc, {'sha256': 'x', 'files': [row]}, [])
        runner = self.root / 'tools/ci_modular.py'
        runner.write_bytes(b'CI only')
        toc.write_text(repr([('entry', str(entry), 'PYSOURCE'), ('ci_modular', str(runner), 'PYMODULE')]))
        with self.assertRaisesRegex(ValueError, r'^Frozen input absent from fingerprint: tools/ci_modular[.]py$'):
            payload.audit_analysis(self.root, toc, {'sha256': 'x', 'files': [row]}, [])
        # The exact failure observed in the real Windows PyInstaller Analysis.
        leaked = self.root / 'tests/puzzle_production/current_fixtures.py'
        leaked.parent.mkdir(parents=True); leaked.write_bytes(b'test-only')
        toc.write_text(repr([('entry', str(entry), 'PYSOURCE'), ('leaked', str(leaked), 'PYMODULE')]))
        with self.assertRaisesRegex(ValueError, 'Frozen input absent from fingerprint: tests/puzzle_production/current_fixtures.py'):
            payload.audit_analysis(self.root, toc, {'sha256': 'x', 'files': [row]}, [])


if __name__ == '__main__':
    unittest.main()
