"""APP-B2-T01: synthetic signed channel, bounded transport and cancellation."""
import copy
from dataclasses import replace
import errno
from types import SimpleNamespace
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
import urllib.error
import urllib.request

from tools import test_production_installer as fixtures
from tools.app_products import PE, PG, PW
from tools.game_app import update_diagnostic as game_diagnostic
from tools.puzzle_production import github_rest
from tools.production_workspace import instance, app_updates, update_client as client, update_verifier as verifier
from tools.production_workspace import release_manifest, update_diagnostic, update_windows as windows
from tools.production_workspace.update_storage import Preferences, Stage, recover, atomic_json, no_links
from tools.production_workspace.payload import canonical
from tools.production_workspace.release_manifest import SizeLimit, check_sizes, strict_json
from tools.production_workspace.desktop import Startup


class MemoryTransport:
    def __init__(self, raw, signature, files, *, app=PW):
        manifest = strict_json(raw)
        self.app = app
        self.base = client.repository_url(app)
        self.identity = {'full_name': client.repository_name(app), 'id': app.distribution.repository_id, 'private': False}
        self.anchor = app.distribution.anchor
        self.files = {**files, 'manifest.json': raw, 'manifest.sig.json': signature}
        self.calls = []
        self.row = {'id': 9, 'tag_name': manifest['tag'], 'draft': False, 'prerelease': False,
            'published_at': '2026-11-13T12:00:00Z', 'url': self.base + '/releases/9', 'target_commitish': self.anchor,
            'html_url': 'https://github.com/' + client.repository_name(app) + '/releases/tag/' + manifest['tag'],
            'assets': [{'id': i, 'name': name, 'size': len(raw), 'state': 'uploaded',
                        'url': self.base + '/releases/assets/' + str(i),
                        'browser_download_url': client.download_prefix(app) + manifest['tag'] + '/' + name}
                       for i, (name, raw) in enumerate(self.files.items(), 1)]}
        self.rows = [self.row]

    def read(self, url, limit, cancel, deadline):
        self.calls.append(url)
        client.checkpoint(cancel, deadline)
        if url == self.base:
            return canonical(self.identity)
        if url.startswith(self.base + '/releases?'):
            return canonical(self.rows)
        if url.startswith(self.base + '/git/ref/tags/'):
            return canonical({'ref': 'refs/tags/' + url.rsplit('/', 1)[1],
                              'object': {'sha': self.anchor, 'type': 'commit'}})
        return self.files[url.rsplit('/', 1)[1]]

    def transfer(self, url, output, limit, cancel, deadline, *, expected=None, received=None):
        raw = self.read(url, limit, cancel, deadline)
        if received is None:
            output.write(raw)
        else:
            for offset in range(0, len(raw), 64):
                client.checkpoint(cancel, deadline)
                size = output.write(raw[offset:offset + 64])
                received(size)
            client.checkpoint(cancel, deadline)


class ChannelTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='app-b2-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.api = fixtures.MemoryGitHub()
        self.trust, self.secret = update_diagnostic.test_identity()
        self.planned, self.provenance = fixtures.AppReleaseTests.candidate(self, separated=True)
        self.files = {name: (self.root / name).read_bytes() for name in self.provenance['assets']}
        self.raw, self.signature = verifier._sign(self.provenance, self.files, self.secret, self.trust)
        self.transport = MemoryTransport(self.raw, self.signature, self.files)
        self.cancel = threading.Event()

    def discover(self, version='0.1.0'):
        return client._discover(version, self.cancel, self.transport,
            lambda raw, sig: verifier._verify_metadata(raw, sig, self.trust))

    def test_metadata_first_then_full_bound_download(self):
        metadata, assets = self.discover()
        self.assertIs(type(metadata), verifier.VerifiedMetadata)
        self.assertEqual(len(self.transport.calls), 5)
        self.assertFalse(any(url.endswith('.msi') for url in self.transport.calls))
        stage = Stage(self.root / '.launcher')
        try:
            candidate = client._download(metadata, assets, stage, self.cancel, self.transport,
                lambda raw, sig, files: verifier._verify(raw, sig, files, self.trust))
            self.assertIs(type(candidate), verifier.VerifiedCandidate)
            self.assertEqual(candidate.binding, metadata.binding)
            self.assertEqual(len(list(stage.path.iterdir())), 7)
        finally:
            stage.cleanup()

    def test_progress_aggregates_authenticated_assets_and_stops_on_cancel(self):
        metadata, assets = self.discover()
        total = sum(len(raw) for raw in self.files.values())
        for abort in (False, True):
            with self.subTest(abort=abort):
                observed = []
                cancel = threading.Event()
                stage = Stage(self.root / '.launcher')

                def progress(phase, received, expected):
                    observed.append((phase, received, expected))
                    if abort and received:
                        cancel.set()

                authenticate = Mock(side_effect=lambda raw, sig, files: verifier._verify(raw, sig, files, self.trust))
                try:
                    if abort:
                        with self.assertRaises(client.Cancelled):
                            client._download(metadata, assets, stage, cancel, self.transport,
                                             authenticate, progress=progress)
                        self.assertEqual(len(observed), 2)
                        self.assertLess(observed[-1][1], total)
                        authenticate.assert_not_called()
                    else:
                        client._download(metadata, assets, stage, cancel, self.transport, authenticate, progress=progress)
                        self.assertEqual(observed[-2:], [('download', total, total), ('verify', total, total)])
                        self.assertEqual(sorted({row[1] for row in observed[:-1]}),
                                         [row[1] for row in observed[:-1]])
                        authenticate.assert_called_once()
                    self.assertEqual(observed[0], ('download', 0, total))
                    self.assertTrue(all(row[2] == total for row in observed))
                finally:
                    stage.cleanup()

    def test_empty_production_root_and_v1_never_authorize(self):
        with self.assertRaises(ValueError):
            verifier.verify_metadata(self.raw, self.signature)
        self.transport.files['manifest.json'] = canonical(self.provenance)
        with self.assertRaises(ValueError):
            self.discover()
        self.assertFalse(any(url.endswith('.msi') for url in self.transport.calls))

    def test_highest_broken_release_has_no_older_fallback(self):
        broken = copy.deepcopy(self.transport.row)
        broken.update(id=10, tag_name='pw-v0.1.2', assets=[])
        self.transport.rows.append(broken)
        with self.assertRaises(ValueError):
            self.discover()
        self.assertEqual(len(self.transport.calls), 2)

    def test_foreign_product_release_ignored_but_catalog_exhaustion_fails(self):
        self.transport.rows.insert(0, {'tag_name': 'game-v9', 'draft': False, 'prerelease': False})
        self.discover()
        self.transport.rows = [{'tag_name': 'game-v9', 'draft': False, 'prerelease': False}] * 100
        with self.assertRaisesRegex(ValueError, 'limit'):
            self.discover()

    def test_replay_same_version_without_binding_and_downgrade_reject(self):
        for version in ('0.1.1', '0.1.2'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                self.discover(version)
        self.assertFalse(any(url.endswith('.msi') for url in self.transport.calls))

    def same_release(self):
        self.planned, self.provenance = fixtures.AppReleaseTests.candidate(self, version='0.1.3', separated=True)
        self.files = {name: (self.root / name).read_bytes() for name in self.provenance['assets']}
        self.raw, self.signature = verifier._sign(self.provenance, self.files, self.secret, self.trust)
        self.transport = MemoryTransport(self.raw, self.signature, self.files)

    def test_same_013_signed_publication_starts_work_once_without_staging(self):
        self.same_release(); self.signed_client()
        flow = self.startup(version='0.1.3')
        preference = flow.updates.preferences.path.read_bytes()
        with (patch.object(windows, 'installation', return_value=flow.updates.identity),
              patch.object(app_updates, 'Stage') as stage,
              patch.object(windows, 'prepare') as prepare):
            flow.begin(); flow.updates.thread.join(3)
            self.assertFalse(flow.updates.thread.is_alive())
            for _ in range(3): flow.poll(); flow.begin(); flow.skip(); flow.updates.start()
            stage.assert_not_called(); prepare.assert_not_called()
        self.assertEqual(flow.updates.status, 'Keine neuere Appversion veröffentlicht.')
        self.assertIsNone(flow.updates.stage); self.assertIsNone(flow.updates.take())
        self.assertEqual(len(self.transport.calls), 5, 'only repository, catalog, tag, manifest and signature')
        flow.runtime.open.assert_called_once(); flow.runtime.refresh.assert_called_once()
        self.assertEqual(flow.updates.preferences.path.read_bytes(), preference)
        metadata = verifier._verify_metadata(self.raw, self.signature, self.trust)
        with self.assertRaises(ValueError): verifier.assess_update(metadata, '0.1.3')

    def test_same_013_identity_conflicts_warn_without_download(self):
        self.same_release(); self.signed_client()
        for field, value in (('commit', 'f' * 40), ('payload_fingerprint', 'f' * 64),
                             ('product_code', 'foreign'), ('upgrade_code', 'foreign'),
                             ('payload_fingerprint', None)):
            with self.subTest(field=field, value=value):
                flow = self.startup(version='0.1.3')
                flow.updates.identity = replace(flow.updates.identity, **{field: value})
                with patch.object(app_updates, 'Stage') as stage, patch.object(windows, 'prepare') as prepare:
                    flow.begin(); flow.updates.thread.join(3); flow.poll(); flow.poll()
                    stage.assert_not_called(); prepare.assert_not_called()
                self.assertIn('Installationsidentität passt nicht', flow.updates.status)
                flow.runtime.open.assert_called_once(); flow.runtime.refresh.assert_called_once()
        with self.assertRaises(ValueError):
            self.discover('0.1.3')  # Unknown installed context keeps the original guard.
        self.assertFalse(any(url.endswith('.msi') for url in self.transport.calls))

    def test_same_013_broken_channel_never_reports_no_newer_release(self):
        self.same_release()
        for failure in ('signature', 'manifest', 'asset', 'root', 'blocked', 'catalog',
                        'offline', '404', '429', 'tls', 'timeout', 'older'):
            with self.subTest(failure=failure):
                flow = self.startup(version='0.1.4' if failure == 'older' else '0.1.3')
                transport = MemoryTransport(self.raw, self.signature, self.files)
                trust = copy.deepcopy(self.trust)
                if failure == 'signature': transport.files['manifest.sig.json'] = b'invalid'
                if failure == 'manifest': transport.files['manifest.json'] = self.raw.replace(b'0.1.3', b'0.1.2')
                if failure == 'asset': transport.row['assets'][0]['size'] += 1
                if failure == 'root': trust['accepted'] = {}; trust['active_signer'] = None
                if failure == 'blocked': trust['blocked'] = list(trust['accepted'])
                if failure == 'catalog':
                    transport.rows = [{'tag_name': 'game-v9', 'draft': False, 'prerelease': False}] * 100
                errors = {'offline': OSError('offline'), 'tls': urllib.error.URLError('TLS'),
                          'timeout': TimeoutError(), **{str(code): urllib.error.HTTPError(
                              client.API, code, 'synthetic', {}, None) for code in (404, 429)}}
                if failure in errors: transport.read = Mock(side_effect=errors[failure])
                def discover(version, cancel, **kwargs):
                    return client._discover(version, cancel, transport,
                        lambda raw, sig: verifier._verify_metadata(raw, sig, trust), **kwargs)
                with (patch.object(client, 'discover', side_effect=discover),
                      patch.object(app_updates, 'Stage') as stage, patch.object(windows, 'prepare') as prepare):
                    flow.begin(); flow.updates.thread.join(3); flow.poll(); flow.poll()
                    stage.assert_not_called(); prepare.assert_not_called()
                self.assertIn('nicht möglich', flow.updates.status)
                flow.runtime.open.assert_called_once(); flow.runtime.refresh.assert_called_once()

    def test_same_013_skip_optout_stop_and_changed_installation(self):
        self.same_release(); self.signed_client()
        for action in ('skip', 'optout', 'stop', 'changed'):
            with self.subTest(action=action):
                flow = self.startup(version='0.1.3')
                entered, resume = threading.Event(), threading.Event()
                self.addCleanup(resume.set)
                def installation():
                    entered.set()
                    if not resume.wait(3): raise TimeoutError('test boundary')
                    return replace(flow.updates.identity, commit='f' * 40) if action == 'changed' else flow.updates.identity
                with (patch.object(windows, 'installation', side_effect=installation),
                      patch.object(app_updates, 'Stage') as stage, patch.object(windows, 'prepare') as prepare):
                    try:
                        flow.begin(); self.assertTrue(entered.wait(2))
                        flow.runtime.open_requested.set(); flow.poll()
                        flow.runtime.open.assert_not_called(); flow.runtime.refresh.assert_not_called()
                        if action == 'skip': flow.skip()
                        elif action == 'optout': flow.updates.choose(False)
                        elif action == 'stop': flow.stop()
                    finally:
                        resume.set(); flow.updates.thread.join(3)
                    for _ in range(3): flow.poll(); flow.begin(); flow.updates.start()
                    stage.assert_not_called(); prepare.assert_not_called()
                if action == 'stop':
                    flow.runtime.open.assert_not_called(); flow.runtime.refresh.assert_not_called()
                else:
                    flow.runtime.open.assert_called_once(); flow.runtime.refresh.assert_called_once()
                self.assertNotEqual(flow.updates.status, 'Keine neuere Appversion veröffentlicht.')
                self.assertIs(flow.updates.preferences.read(), action != 'optout')

    def test_distribution_repository_and_anchor_must_match_before_download(self):
        for field in ('id', 'full_name', 'private'):
            with self.subTest(field=field):
                original = self.transport.identity.copy()
                self.transport.identity[field] = 'foreign'
                with self.assertRaisesRegex(ValueError, 'repository'):
                    self.discover()
                self.transport.identity = original
        self.transport.anchor = PE.distribution.anchor
        with self.assertRaisesRegex(ValueError, 'tag'):
            self.discover()
        self.assertFalse(any(url.startswith(client.DOWNLOAD) for url in self.transport.calls))

    def test_release_identity_paths_asset_sizes_and_duplicates(self):
        original = copy.deepcopy(self.transport.row)
        mutations = [lambda r: r.update(url=client.API + '/10'),
                     lambda r: r.update(html_url='https://github.com/foreign/repo/releases/tag/pw-v0.1.1'),
                     lambda r: r['assets'][0].update(browser_download_url='https://evil.invalid/file'),
                     lambda r: r['assets'][0].update(size=True),
                     lambda r: r['assets'][0].update(size=999999),
                     lambda r: r['assets'].append(r['assets'][0]),
                     lambda r: r['assets'][0].update(name='../outside'),
                     lambda r: r['assets'][0].update(state='new'),
                     lambda r: r.update(tag_name='pw-v0.1.01')]
        for mutation in mutations:
            row = copy.deepcopy(original); mutation(row); self.transport.rows = [row]
            with self.subTest(row=row.get('tag_name')), self.assertRaises(ValueError):
                self.discover()

    def test_signature_and_asset_corruption_never_handoff(self):
        self.transport.files['manifest.sig.json'] = self.signature.replace(b'Ed25519', b'Ed25518')
        with self.assertRaises(ValueError):
            self.discover()
        self.transport.files['manifest.sig.json'] = self.signature
        metadata, assets = self.discover()
        msi = next(n for n in self.files if n.endswith('.msi'))
        self.transport.files[msi] += b'bad'
        stage = Stage(self.root / '.launcher')
        try:
            with self.assertRaises(ValueError):
                client._download(metadata, assets, stage, self.cancel, self.transport, Mock())
        finally:
            stage.cleanup()

    def test_cancel_before_download_leaves_existing_state_unchanged(self):
        sentinel = self.root / 'config.json'; sentinel.write_bytes(b'user state')
        metadata, assets = self.discover()
        stage = Stage(self.root / '.launcher')
        try:
            self.cancel.set()
            with self.assertRaises(client.Cancelled):
                client._download(metadata, assets, stage, self.cancel, self.transport, Mock())
            self.assertEqual(sentinel.read_bytes(), b'user state')
        finally:
            stage.cleanup()

    def test_cancel_during_stream_and_short_write_never_verify_candidate(self):
        metadata, assets = self.discover()
        for failure in ('cancel', 'disk', 'short'):
            stage = Stage(self.root / '.launcher')
            authenticate = Mock()
            original = self.transport.transfer
            def partial(url, output, limit, cancel, deadline, *, expected=None):
                if not url.endswith('.msi'):
                    return original(url, output, limit, cancel, deadline, expected=expected)
                output.write(b'partial')
                if failure == 'cancel':
                    cancel.set(); client.checkpoint(cancel, deadline)
                if failure == 'disk':
                    raise OSError('synthetic disk full after partial write')
            try:
                self.cancel.clear()
                with patch.object(self.transport, 'transfer', side_effect=partial), self.assertRaises((OSError, ValueError)):
                    client._download(metadata, assets, stage, self.cancel, self.transport, authenticate)
                authenticate.assert_not_called()
            finally:
                stage.cleanup()

    def test_closed_helper_boundary_rejects_metadata_only(self):
        metadata, _ = self.discover()
        with self.assertRaisesRegex(ValueError, 'Full verified'):
            windows.prepare(metadata, Mock(), Mock(), Mock())

    def local_identity(self, version):
        product = windows.release(version=version)
        return windows.Installation(self.root / 'program/Picross-Start.exe', version,
            product['product_code'], self.provenance['source_commit'], self.root / 'helper.exe', 'e' * 64,
            product['upgrade_code'], self.provenance['payload_fingerprint'])

    def startup(self, enabled=True, version='0.1.0'):
        host = Mock()
        host.lock.state = self.root
        host.lock.directory = self.root / '.launcher'
        host.stop_requested, host.stopped, host.open_requested = (threading.Event() for _ in range(3))
        host.error = None
        host.request_stop.side_effect = host.stop_requested.set
        if enabled is not None:
            Preferences(host.lock.directory).write(enabled)
        with (patch.object(windows, 'installation', return_value=self.local_identity(version)),
              patch.object(app_updates, 'production_trust', return_value=self.trust)):
            updates = app_updates.Updates(host)
        self.addCleanup(updates.close)
        return Startup(host, updates, Mock())

    def signed_client(self):
        """Real metadata/candidate verification; no public channel or key files."""
        discover = patch.object(client, 'discover', side_effect=lambda version, cancel, **kwargs:
            client._discover(version, cancel, self.transport,
                lambda raw, sig: verifier._verify_metadata(raw, sig, self.trust), **kwargs))
        download = patch.object(client, 'download', side_effect=lambda metadata, assets, stage, cancel:
            client._download(metadata, assets, stage, cancel, self.transport,
                lambda raw, sig, files: verifier._verify(raw, sig, files, self.trust)))
        discover.start(); download.start()
        self.addCleanup(discover.stop); self.addCleanup(download.stop)

    def test_start_gate_signed_candidate_handoff_then_go_without_work(self):
        events = []
        self.enterContext(patch.object(instance, 'observer', lambda e, r, _: events.append((e, r))))
        flow = self.startup(); self.signed_client()
        helper = Mock(); helper.poll.return_value = None
        handoff = windows.Handoff(helper, 'a' * 48)
        def prepare(candidate, *_args, **_kwargs):
            self.assertIs(type(candidate), verifier.VerifiedCandidate)
            flow.runtime.open.assert_not_called(); flow.runtime.refresh.assert_not_called()
            return handoff
        with patch.object(windows, 'prepare', side_effect=prepare):
            flow.begin(); flow.updates.thread.join(3)
        self.assertFalse(flow.updates.thread.is_alive())
        flow.poll()
        self.assertIs(flow.handoff, handoff); self.assertTrue(flow.closing)
        flow.skip(); flow.updates.choose(False); flow.poll()
        self.assertTrue(flow.updates.preferences.read(), 'accepted handoff owns the decision')
        flow.runtime.open.assert_not_called(); flow.runtime.refresh.assert_not_called()
        helper.stdin.write.assert_not_called()
        flow.runtime.stopped.set(); handoff.commit(flow.runtime)
        helper.stdin.write.assert_called_once_with(('GO ' + 'a' * 48 + '\n').encode())

        for pair in [('decision', 'enabled'), ('check', 'begin'), ('candidate', 'newer'),
                     ('download', 'ok'), ('handoff', 'accepted'), ('go', 'ok')]:
            self.assertEqual(events.count(pair), 1, pair)

    def test_trace_failure_cannot_change_go_or_cross_products(self):
        observer = self.enterContext(patch.object(instance, 'observer', side_effect=OSError('private')))
        for app in (PE, PG, PW):
            child = Mock()
            child.poll.return_value = None
            windows.Handoff(child, 'a' * 48, app=app).go()
            child.stdin.write.assert_called_once()
            child.stdin.flush.assert_called_once()
            self.assertEqual(observer.call_count, 2 if app == PW else 0)

    def test_failure_and_version_decisions_release_work_once(self):
        for failure in ('offline', '429', 'timeout', 'certificate', 'signature', 'empty', 'same', 'old'):
            with self.subTest(failure=failure):
                flow = self.startup(version={'same': '0.1.1', 'old': '0.1.2'}.get(failure, '0.1.0'))
                transport = MemoryTransport(self.raw, self.signature, self.files)
                if failure == 'signature': transport.files['manifest.sig.json'] = b'invalid'
                if failure == 'empty': transport.rows = []
                errors = {'offline': OSError('offline'), '429': urllib.error.HTTPError(client.API, 429, '', {}, None),
                          'timeout': TimeoutError(), 'certificate': client.ssl.SSLCertVerificationError('private')}
                def discover(version, cancel, **kwargs):
                    if failure in errors: raise errors[failure]
                    # Deliberately omit identity: the original same-version
                    # guard still rejects an unknown installed context.
                    return client._discover(version, cancel, transport,
                        lambda raw, sig: verifier._verify_metadata(raw, sig, self.trust))
                with patch.object(client, 'discover', side_effect=discover), patch.object(windows, 'prepare') as prepare:
                    flow.begin(); flow.updates.thread.join(3)
                    for _ in range(3): flow.poll(); flow.begin(); flow.skip()
                    flow.runtime.open.assert_called_once(); flow.runtime.refresh.assert_called_once()
                    prepare.assert_not_called(); self.assertIn('nicht möglich', flow.updates.status)
                    flow.updates.close()

    def test_skip_optout_stop_at_network_download_and_handoff_boundaries(self):
        self.signed_client()
        events = []
        self.enterContext(patch.object(instance, 'observer', lambda e, r, _: events.append((e, r))))
        for phase in ('metadata', 'download', 'handoff'):
            for action in ('skip', 'optout', 'stop'):
                with self.subTest(phase=phase, action=action):
                    events.clear()
                    flow = self.startup()
                    entered, release = threading.Event(), threading.Event()
                    self.addCleanup(release.set)
                    helper = Mock(); helper.poll.return_value = None
                    helper.stdin.closed = False
                    helper.stdin.close.side_effect = lambda: setattr(helper.stdin, 'closed', True)
                    handoff = windows.Handoff(helper, 'b' * 48)
                    def pause():
                        entered.set()
                        if not release.wait(3): raise TimeoutError('test boundary not released')
                    original = self.transport.transfer
                    def transfer(*args, **kwargs):
                        if phase == 'download' and args[0].endswith('.msi'): pause()
                        return original(*args, **kwargs)
                    def discover(version, cancel, **kwargs):
                        if phase == 'metadata': pause()
                        return client._discover(version, cancel, self.transport,
                            lambda raw, sig: verifier._verify_metadata(raw, sig, self.trust))
                    def prepare(candidate, *_args, **_kwargs):
                        self.assertIs(type(candidate), verifier.VerifiedCandidate)
                        if phase == 'handoff': pause()  # Child began before click, no GO yet.
                        return handoff
                    with (patch.object(client, 'discover', side_effect=discover),
                          patch.object(self.transport, 'transfer', side_effect=transfer),
                          patch.object(windows, 'prepare', side_effect=prepare) as prepared):
                        try:
                            flow.begin(); self.assertTrue(entered.wait(2))
                            flow.runtime.open_requested.set(); flow.poll()
                            flow.runtime.open.assert_not_called(); flow.runtime.refresh.assert_not_called()
                            if action == 'skip': flow.skip()
                            elif action == 'optout': flow.updates.choose(False); flow.poll()
                            else: flow.stop()
                            self.assertTrue(flow.updates.thread.is_alive(), 'GUI must not wait on network/handshake')
                            if action == 'stop':
                                flow.runtime.open.assert_not_called(); flow.runtime.refresh.assert_not_called()
                            else:
                                flow.runtime.open.assert_called_once(); flow.runtime.refresh.assert_called_once()
                            self.assertIs(flow.updates.preferences.read(), action != 'optout')
                        finally:
                            release.set(); flow.updates.close()
                        for _ in range(3): flow.poll(); flow.skip()
                        self.assertIsNone(flow.handoff); self.assertIsNone(flow.updates.take())
                        helper.stdin.write.assert_not_called()
                        self.assertIn(('requested', 'gate'), events)
                        self.assertIn(('check', 'cancelled'), events)
                        self.assertNotIn(('go', 'ok'), events)
                        if phase == 'handoff':
                            self.assertIn(('abort-pipe', 'closed'), events)
                            self.assertTrue(helper.stdin.close.called)
                        else: prepared.assert_not_called()
                        if flow.updates.stage: self.assertFalse(flow.updates.stage.path.exists())

    def test_completed_handoff_can_be_skipped_before_gui_takes_it(self):
        flow = self.startup(); self.signed_client()
        helper = Mock(); handoff = windows.Handoff(helper, 'c' * 48)
        helper.stdin.closed = False
        helper.stdin.close.side_effect = lambda: setattr(helper.stdin, 'closed', True)
        with patch.object(windows, 'prepare', return_value=handoff):
            flow.begin(); flow.updates.thread.join(3)
        self.assertTrue(flow.updates.pending)
        flow.skip(); flow.poll()
        flow.runtime.open.assert_called_once(); flow.runtime.refresh.assert_called_once()
        self.assertIsNone(flow.handoff); helper.stdin.write.assert_not_called()
        helper.stdin.close.assert_called_once()

    def test_completion_between_take_and_pending_cannot_release_browser(self):
        flow = self.startup(); self.signed_client()
        handoff = windows.Handoff(Mock(), 'd' * 48)
        with patch.object(windows, 'prepare', return_value=handoff):
            flow.begin(); flow.updates.thread.join(3)
        # Model the exact poll that observed a live thread just before completion.
        with patch.object(flow.updates, 'take', return_value=None): flow.poll()
        flow.runtime.open.assert_not_called(); flow.runtime.refresh.assert_not_called()
        flow.poll(); self.assertIs(flow.handoff, handoff)

    def test_no_optin_and_browser_error_do_not_repeat_initial_work(self):
        for enabled in (None, False):
            with self.subTest(enabled=enabled):
                flow = self.startup(enabled=enabled)
                flow.runtime.open.side_effect = OSError('no browser')
                with patch.object(client, 'discover') as discover:
                    flow.begin(); flow.begin(); flow.poll()
                    discover.assert_not_called()
                flow.runtime.open.assert_called_once(); flow.runtime.refresh.assert_called_once()
                flow.browser_error.assert_called_once()
                flow.runtime.open.side_effect = None
                flow.runtime.open_requested.set(); flow.poll()
                self.assertEqual(flow.runtime.open.call_count, 2)
                flow.runtime.refresh.assert_called_once()

    def test_cancellation_before_native_spawn_prevents_late_helper(self):
        self.prepare_probe('cancel')

    def test_trace_distinguishes_spawn_failure_and_unconfirmed_process(self):
        for outcome in ('failed', 'bad-reply'):
            with self.subTest(outcome):
                self.prepare_probe(outcome)

    def test_abort_records_local_close_only(self):
        events = []
        self.enterContext(patch.object(instance, 'observer', lambda e, r, _: events.append((e, r))))
        for fails in (False, True):
            with self.subTest(fails=fails):
                events.clear()
                child = Mock()
                child.stdin.closed = False
                handoff = windows.Handoff(child, 'a' * 48)

                def close():
                    self.assertEqual(events, [('abort-pipe', 'begin')])
                    if fails:
                        raise OSError('private close failure')
                    child.stdin.closed = True

                child.stdin.close.side_effect = close
                if fails:
                    with self.assertRaisesRegex(OSError, 'private close failure'):
                        handoff.abort()
                else:
                    handoff.abort()
                    handoff.abort()
                child.stdin.close.assert_called_once()
                child.stdin.write.assert_not_called()
                self.assertFalse(handoff.committed)
                self.assertEqual(child.stdin.closed, not fails)
                self.assertEqual(events, [('abort-pipe', 'begin'),
                                          ('abort-pipe', 'unknown' if fails else 'closed')])

    def test_failed_go_write_then_abort_never_claims_helper_eof(self):
        events = []
        self.enterContext(patch.object(instance, 'observer', lambda e, r, _: events.append((e, r))))
        child = Mock()
        child.poll.return_value = None
        child.stdin.closed = False
        child.stdin.write.side_effect = BrokenPipeError('private write failure')
        handoff = windows.Handoff(child, 'a' * 48)
        with self.assertRaises(BrokenPipeError):
            handoff.go()
        self.assertFalse(handoff.committed)
        child.stdin.flush.assert_not_called()
        child.stdin.close.assert_not_called()
        handoff.abort()
        child.stdin.write.assert_called_once_with(('GO ' + 'a' * 48 + '\n').encode())
        child.stdin.close.assert_called_once()
        self.assertEqual(events, [('go', 'begin'), ('abort-pipe', 'begin'), ('abort-pipe', 'closed')])

    def test_prepare_pipe_errors_preserve_abort_semantics(self):
        for outcome in ('write-error', 'close-error'):
            with self.subTest(outcome):
                self.prepare_probe(outcome)

    def prepare_probe(self, outcome):
        events = []
        # Exercise the real Python prepare path up to Popen with no Windows API
        # or executable process. Trust/installation are isolated test adapters.
        metadata, assets = self.discover()
        stage = Stage(self.root / '.launcher')
        candidate = client._download(metadata, assets, stage, self.cancel, self.transport,
            lambda raw, sig, files: verifier._verify(raw, sig, files, self.trust))
        host = self.startup().runtime
        helper = self.root / 'helper.exe'; helper.write_bytes(b'synthetic, never executed')
        executable = self.root / 'app.exe'; executable.write_bytes(b'synthetic app')
        identity = replace(self.local_identity('0.1.0'), executable=executable, helper=helper, helper_sha256=windows.sha(helper))
        host.metadata = {'instance': 'a' * 48}; host.no_browser = True
        (self.root / 'config.json').write_bytes(b'config')
        (host.lock.directory / 'address.json').write_bytes(b'address')
        report = {**strict_json(self.files['delivery.json']), 'exe_sha256': 'e' * 64, 'exe_bytes': 10}
        def handle():
            if outcome == 'cancel':
                self.cancel.set()  # Skip wins just before spawn.
            return None
        original_json = windows.strict_json
        def decode(raw):
            return report if raw == self.files['delivery.json'] else original_json(raw)
        try:
            with (patch.object(windows, 'installation', return_value=identity),
                  patch.object(windows, 'verify_candidate', return_value=candidate),
                  patch.object(windows, 'strict_json', side_effect=decode),
                  patch.object(windows, 'parent_handle', side_effect=handle),
                  patch.object(windows.ctypes, 'WinDLL', create=True),
                  patch.object(windows.subprocess, 'STARTUPINFO', create=True),
                  patch.object(windows.subprocess, 'CREATE_NO_WINDOW', 0, create=True),
                  patch.object(instance, 'observer', lambda e, r, _: events.append((e, r))),
                  patch.object(windows.subprocess, 'Popen') as spawn):
                if outcome == 'failed':
                    spawn.side_effect = OSError('PRIVATE-PATH')
                child = spawn.return_value
                child.stdout.readline.return_value = b'PRIVATE-REPLY'
                child.stdin.closed = False
                if outcome == 'write-error':
                    child.stdin.write.side_effect = OSError('private write failure')
                if outcome == 'close-error':
                    child.stdin.close.side_effect = OSError('private close failure')
                errors = {'cancel': client.Cancelled, 'failed': OSError, 'bad-reply': ValueError,
                          'write-error': OSError, 'close-error': OSError}
                with self.assertRaises(errors[outcome]) as caught:
                    windows.prepare(candidate, stage, identity, host, cancelled=self.cancel, transition=threading.Lock())
                if outcome == 'cancel':
                    spawn.assert_not_called()
                    self.assertEqual(events, [])
                else:
                    spawn.assert_called_once()
                    expected = [('helper', 'begin')]
                    if outcome == 'failed':
                        expected.append(('helper', 'failed'))
                    else:
                        child.stdin.write.assert_called_once()
                        self.assertFalse(child.stdin.write.call_args.args[0].startswith(b'GO '))
                        child.stdin.close.assert_called_once()
                        expected.extend([('helper', 'ok'), ('handshake', 'failed'), ('abort-pipe', 'begin'),
                                         ('abort-pipe', 'unknown' if outcome == 'close-error' else 'closed')])
                        if outcome == 'close-error':
                            self.assertIs(caught.exception, child.stdin.close.side_effect)
                            child.wait.assert_not_called()
                        else:
                            child.wait.assert_called_once_with(timeout=5)
                        if outcome == 'write-error':
                            self.assertIs(caught.exception, child.stdin.write.side_effect)
                            child.stdout.readline.assert_not_called()
                    self.assertEqual(events, expected)
            self.assertEqual(stage.path.exists(), outcome == 'close-error')
        finally:
            if stage.path.exists(): stage.cleanup()


class LauncherVersionTests(unittest.TestCase):
    def test_frozen_launcher_headings_use_packaged_versions(self):
        from tools.production_workspace import desktop as pw
        from tools.puzzle_editor import desktop as pe
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            (package / 'build.json').write_bytes(canonical({
                'format': 'picross-windows-app-v1', 'version': '0.1.123'}))
            with patch.object(sys, 'frozen', True, create=True), \
                    patch.object(pw, '__file__', str(package / 'desktop.py')), \
                    patch.object(pe, 'VERSION', '0.2.123'):
                for title in ('Picross einmal einrichten', 'Picross Produktionsassistent'):
                    with self.subTest(title=title):
                        widgets = Mock()
                        pw.launcher_heading(Mock(), widgets, title)
                        self.assertEqual([call.kwargs['text'] for call in widgets.Label.call_args_list],
                                         [title, 'Version 0.1.123'])
                        widgets.Label.return_value.pack.assert_called_with(side='right', padx=(12, 0))
                widgets = Mock()
                pe.launcher_heading(Mock(), widgets)
                self.assertEqual([call.kwargs['text'] for call in widgets.Label.call_args_list],
                                 ['Picross · Bestandseditor', 'Version 0.2.123'])
                widgets.Label.return_value.pack.assert_called_with(side='right', padx=(12, 0))

    def test_launcher_versions_distinguish_development_and_invalid_builds(self):
        from tools.production_workspace import desktop as pw
        from tools.puzzle_editor import desktop as pe
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            manifest = package / 'build.json'
            with patch.object(pw, '__file__', str(package / 'desktop.py')), \
                    patch.object(pe, 'VERSION', '0.2.123'):
                with patch.object(sys, 'frozen', False, create=True):
                    manifest.write_bytes(canonical({'format': 'picross-windows-app-v1', 'version': '0.1.123'}))
                    self.assertEqual(pw.launcher_version_text(), 'Entwicklerversion')
                    self.assertEqual(pe.launcher_version_text(), 'Entwicklerversion')
                with patch.object(sys, 'frozen', True, create=True):
                    manifest.unlink()
                    self.assertEqual(pw.launcher_version_text(), 'Version nicht verfügbar')
                    for raw in (b'{invalid', canonical({'format': 'foreign', 'version': '0.1.123'}),
                                canonical({'format': 'picross-windows-app-v1', 'version': '0.2.123'}),
                                canonical({'format': 'picross-windows-app-v1', 'version': 'invalid'})):
                        manifest.write_bytes(raw)
                        self.assertEqual(pw.launcher_version_text(), 'Version nicht verfügbar')
                    with patch.object(pe, 'VERSION', '0.1.123'):
                        self.assertEqual(pe.launcher_version_text(), 'Version nicht verfügbar')


class InstallationTests(unittest.TestCase):
    def test_identity_reads_packaged_build_and_registered_msi(self):
        with tempfile.TemporaryDirectory(prefix='app-b2-n-identity-') as folder:
            root = Path(folder)
            executable = root / 'Programs/Picross-Produktionsassistent/Picross-Start.exe'
            executable.parent.mkdir(parents=True); executable.write_bytes(b'synthetic exe')
            package = root / 'packaged'; package.mkdir()
            helper = package / 'UpdateHelper.exe'; helper.write_bytes(b'synthetic helper')
            product = windows.release(version='0.1.3')
            built = {'format': 'picross-windows-app-v1', 'architecture': 'windows-x64',
                     'version': product['version'], 'product_code': product['product_code'],
                     'upgrade_code': product['upgrade_code'], 'commit': 'a' * 40,
                     'payload_fingerprint': 'b' * 64, 'resources': {'UpdateHelper.exe': windows.sha(helper)}}
            def write(value, components=None):
                (package / 'build.json').write_bytes(canonical(value))
                (executable.parent / 'components.json').write_bytes(canonical(value if components is None else components))
            write(built)
            with (patch.object(windows, 'os', SimpleNamespace(name='nt')),
                  patch.object(windows, 'sys', SimpleNamespace(frozen=True, executable=str(executable))),
                  patch.object(windows, 'PACKAGE', package),
                  patch.object(windows, 'local_appdata', return_value=root),
                  patch.object(windows.ctypes, 'windll', create=True) as dll,
                  patch.object(windows, 'installed_version', return_value='0.1.3') as registered):
                dll.shell32.IsUserAnAdmin.return_value = False
                identity = windows.installation()
                self.assertEqual((identity.version, identity.commit, identity.payload_fingerprint,
                                  identity.product_code, identity.upgrade_code),
                                 ('0.1.3', 'a' * 40, 'b' * 64, product['product_code'], product['upgrade_code']))
                registered.assert_called_once_with(product['product_code'])
                for field, value in (('payload_fingerprint', None), ('payload_fingerprint', 'invalid'),
                                     ('commit', 'short'), ('product_code', 'foreign'), ('upgrade_code', 'foreign')):
                    with self.subTest(field=field, value=value):
                        write({**built, field: value})
                        with self.assertRaises(ValueError): windows.installation()
                write(built, {**built, 'payload_fingerprint': 'c' * 64})
                with self.assertRaises(ValueError): windows.installation()
                write(built); registered.return_value = '0.1.2'
                with self.assertRaises(ValueError): windows.installation()
                registered.side_effect = ValueError('MSI not registered')
                with self.assertRaises(ValueError): windows.installation()


class FrozenImportTests(unittest.TestCase):
    def test_pg_start_transport_and_error_without_production_namespace(self):
        probe = """
import importlib.abc
from io import BytesIO
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch

class FrozenBoundary(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'tools.puzzle_production' or fullname.startswith('tools.puzzle_production.'):
            raise AssertionError('Production namespace requested by PG: ' + fullname)

sys.meta_path.insert(0, FrozenBoundary())
from tools.app_products import PG
from tools.game_app.desktop_entry import main
from tools.production_workspace import app_updates, update_client

url = update_client.repository_url(PG) + '/releases?page=1'
response = BytesIO(b'[]')
response.status = 200
response.headers = {'Content-Length': '2'}
response.geturl = lambda: url
transport = update_client.Transport(app=PG)
transport.opener = Mock()
transport.opener.open.return_value = response
assert transport.read(url, 20, threading.Event(), time.monotonic() + 5) == b'[]'
assert not transport.opener.open.call_args.args[0].has_header('Authorization')

runtime = SimpleNamespace(stop_requested=threading.Event())
with patch.object(app_updates.windows, 'installation', side_effect=ValueError('portable')):
    updates = app_updates.Updates(runtime, app=PG)
updates.preferences = Mock()
updates.preferences.read.return_value = True
updates.identity = SimpleNamespace(version='0.1.1')
with patch.object(update_client, 'discover', side_effect=OSError('offline')):
    updates._run()
assert updates.cancelled.is_set()
assert updates.status.startswith('App-Update nicht')
"""
        result = subprocess.run([sys.executable, '-c', probe], cwd=Path(__file__).resolve().parents[1],
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class UpdateTLSTests(unittest.TestCase):
    def test_empty_or_wrong_root_usage_fails_closed(self):
        import ssl

        with (patch.object(client.sys, 'platform', 'win32'),
              patch.object(ssl, 'enum_certificates', return_value=[
                  (b'not a root', 'x509_asn', {ssl.Purpose.CLIENT_AUTH.oid}),
                  (b'not x509', 'pkcs_7_asn', True)], create=True),
              self.assertRaises(ssl.SSLCertVerificationError)):
            client.update_https()

    def test_isolated_chains(self):
        from tools.update_tls_probe import laboratory, loopback

        with laboratory() as (certs, servers):
            root, other, stale, fresh = certs
            for case, server in servers.items():
                with self.subTest(case=case):
                    anchors = [other] if case == 'unknown' else [root, other]
                    self.handshake(loopback, server, anchors, [stale, fresh], case == 'valid')
            for cache in ([], [stale], [fresh, stale]):
                self.handshake(loopback, servers['valid'], [root, other], cache, True)
            # Recreate the old Windows CA + ROOT selection in memory.
            # A stale local issuer without its parent preempts the usable peer chain.
            self.handshake(loopback, servers['valid'], [root], [stale], False, legacy=True)
            self.handshake(loopback, servers['valid'], [root], [stale], True)
            self.handshake(loopback, servers['expired-only'], [root, other], [stale], False, legacy=True)

    def handshake(self, loopback, server, anchors, cache, success, *, legacy=False):
        import socket
        import ssl

        def enumerate_store(name):
            return [(der, 'x509_asn', True) for der in (anchors if name == 'ROOT' else cache)]

        if legacy:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.verify_flags |= ssl.VERIFY_X509_STRICT
            context.load_verify_locations(cadata=''.join(ssl.DER_cert_to_PEM_cert(der) for der in cache + anchors))
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))
        else:
            with (patch.object(client.sys, 'platform', 'win32'),
                  patch.object(ssl, 'enum_certificates', side_effect=enumerate_store, create=True) as stores):
                opener = client.Transport(app=PG).opener
                stores.assert_called_once_with('ROOT')

        connect = socket.create_connection
        with loopback(server) as (address, result), patch.object(
                socket, 'create_connection', side_effect=lambda _, *args, **kwargs: connect(address, *args, **kwargs)):
            if success:
                with opener.open(client.API, timeout=5) as response:
                    self.assertEqual(response.read(), b'[]')
                self.assertTrue(result.result())
            else:
                with self.assertRaises(urllib.error.URLError) as error:
                    opener.open(client.API, timeout=5)
                self.assertIsInstance(error.exception.reason, ssl.SSLCertVerificationError)
                if legacy:
                    self.assertEqual(error.exception.reason.verify_code, 2 if len(anchors) == 1 else 10)
                self.assertFalse(result.result())


class TransportTests(unittest.TestCase):
    class Response(BytesIO):
        status = 200
        def __init__(self, raw, headers=None, final=None):
            super().__init__(raw); self.headers = headers or {}; self.final = final or client.API + '?per_page=100&page=1'
        def geturl(self):
            return self.final

    def transfer(self, response, limit=20, expected=None):
        transport = client.Transport()
        opener = Mock()
        opener.open.return_value = response
        output = BytesIO()
        with patch.object(transport, 'opener', opener):
            transport.transfer(client.API + '?per_page=100&page=1', output, limit, threading.Event(),
                               time.monotonic()+10, expected=expected)
        request = opener.open.call_args.args[0]
        self.assertFalse(request.has_header('Authorization'))
        return output.getvalue()

    def test_bounded_length_encoding_and_stream(self):
        self.assertEqual(self.transfer(self.Response(b'abc', {'Content-Length': '3'}), expected=3), b'abc')
        for raw, headers, expected in [(b'abc', {'Content-Length':'4'},None), (b'abc',{},2),
                                      (b'x'*21,{},None), (b'a',{'Content-Encoding':'gzip'},None),
                                      (b'a',{'Content-Length':'-1'},None)]:
            with self.subTest(headers=headers), self.assertRaises(ValueError):
                self.transfer(self.Response(raw, headers), expected=expected)

    def test_app_catalog_selection_and_download_credentials(self):
        cancel = threading.Event()
        for app in (PW, PE, PG):
            api = client.repository_url(app) + '/releases?page=1'
            download = client.download_prefix(app) + app.prefix + '0.1.1/manifest.json'
            with self.subTest(app=app.key), patch.object(client, '_discover') as discover:
                client.discover('0.1.1', cancel, app=app)
                transport = discover.call_args.args[2]
                anonymous = Mock()
                rest = Mock()
                anonymous.open.side_effect = lambda request, **_: self.Response(b'a', final=request.full_url)
                rest.open.side_effect = anonymous.open.side_effect
                with (patch.object(transport, 'opener', anonymous),
                      patch.object(github_rest, 'build_opener', return_value=rest),
                      patch.object(github_rest, '_workspace_token', 'fixture-only')):
                    deadline = time.monotonic() + 5
                    self.assertEqual(transport.read(api, 10, cancel, deadline), b'a')
                    self.assertEqual(transport.read(download, 10, cancel, deadline), b'a')
                self.assertIsNone(anonymous.open.call_args.args[0].get_header('Authorization'))
                if app == PW:
                    self.assertEqual(rest.open.call_args.args[0].get_header('Authorization'), 'Bearer fixture-only')
                    self.assertEqual(anonymous.open.call_count, 1)
                else:
                    rest.open.assert_not_called()
                    self.assertEqual(anonymous.open.call_count, 2)

    def test_redirects_are_exact_https_release_assets_only(self):
        handler = client.Redirects(PW)
        request = urllib.request.Request(client.DOWNLOAD + 'pw-v0.1.1/manifest.json')
        good = 'https://release-assets.githubusercontent.com/github-production-release-asset/123/abc-def?signature=transport'
        self.assertEqual(handler.redirect_request(request, None, 302, '', {}, good).full_url, good)
        for url in ('http://release-assets.githubusercontent.com/github-production-release-asset/1/abc',
                    'https://release-assets.githubusercontent.com.evil.invalid/a', 'https://github.com/foreign/repo',
                    'https://token@release-assets.githubusercontent.com/github-production-release-asset/1/a',
                    'https://release-assets.githubusercontent.com/github-production-release-asset/1/../a',
                    'https://release-assets.githubusercontent.com:99/github-production-release-asset/1/a'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                handler.redirect_request(request, None, 302, '', {}, url)
        with self.assertRaises(ValueError):
            handler.redirect_request(urllib.request.Request(client.API+'?page=1'),None,302,'',{},good)

    def test_anonymous_catalog_rejects_redirect_and_unescaped_whitespace(self):
        target = 'https://release-assets.githubusercontent.com/github-production-release-asset/123/abc'
        with self.assertRaisesRegex(ValueError, 'Update source changed'):
            self.transfer(self.Response(b'[]', final=target))
        for separator in (' ', chr(9), chr(0), chr(127)):
            with self.subTest(separator=separator), self.assertRaisesRegex(ValueError, 'Untrusted update URL'):
                client.Transport().read(client.API + '?page=' + separator + '1', 10, threading.Event(),
                                        time.monotonic() + 1)

    def test_offline_404_429_tls_timeout_are_errors_not_current(self):
        for error, kind in ((OSError('offline'), 'network'), (TimeoutError(), 'network'),
                            (urllib.error.URLError('TLS'), 'network'),
                            (urllib.error.HTTPError(client.API, 404, 'missing', {}, None), 'source'),
                            (urllib.error.HTTPError(client.API, 429, 'rate limit', {}, None), 'rate_limit')):
            transport = client.Transport(use_workspace_token=True)
            opener = Mock()
            opener.open.side_effect = error
            with self.subTest(error=type(error)), patch.object(github_rest, 'build_opener', return_value=opener):
                with self.assertRaises(github_rest.Failure) as failure:
                    transport.read(client.API+'?page=1', 100, threading.Event(), time.monotonic()+1)
                self.assertEqual(failure.exception.kind, kind)


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='app-b2-state-'); self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_preference_is_explicit_atomic_separate_and_invalid_closed(self):
        config = self.root / 'config.json'; config.write_bytes(b'preserve')
        preferences = Preferences(self.root / '.launcher')
        self.assertIsNone(preferences.read())
        preferences.write(False); self.assertIs(preferences.read(), False)
        preferences.write(True); self.assertIs(preferences.read(), True)
        for value in ({'format':'picross-app-update-preference-v1','enabled':1},
                      {'format':'unknown','enabled':True},
                      {'format':'picross-app-update-preference-v1','enabled':True,'url':'foreign'}):
            preferences.path.write_bytes(canonical(value))
            with self.assertRaises(ValueError): preferences.read()
        self.assertEqual(config.read_bytes(), b'preserve')

    def test_stage_cleanup_preserves_unknown_file(self):
        stage=Stage(self.root / '.launcher'); stage.write('own.txt',b'own')
        (stage.path/'foreign.txt').write_bytes(b'foreign')
        with self.assertRaises(OSError): stage.cleanup()
        self.assertEqual((stage.path/'foreign.txt').read_bytes(),b'foreign')
        for name in ('../outside','x:y','a\\b','a/'):
            with self.assertRaises(ValueError): stage.target(name)

    def test_reparse_directory_is_refused_before_writes(self):
        target=self.root/'target'; target.mkdir()
        link=self.root/'link'
        if os.name=='nt':
            import subprocess
            subprocess.run(['cmd','/c','mklink','/J',str(link),str(target)],check=True,capture_output=True)
        else:
            link.symlink_to(target,target_is_directory=True)
        try:
            with self.assertRaises(ValueError): Preferences(link/'.launcher')
            self.assertFalse((target/'.launcher').exists())
        finally:
            if os.name=='nt': link.rmdir()
            else: link.unlink()

    def test_recovery_only_completed_owned_files_and_no_install(self):
        launcher=self.root/'.launcher'; stage=Stage(launcher)
        from tools.production_workspace.release import release
        msi=release(version='0.1.1')['filename']
        for name in (msi,msi+'.sha256','START.txt','delivery.json','inputs.json','manifest.json','manifest.sig.json','UpdateHelper.exe','active'):
            stage.write(name,b'owned')
        nonce=stage.path.name
        atomic_json(launcher/'update-pending.json', {'format':'picross-update-pending-v1','nonce':nonce,'stage':nonce,'version':'0.1.1','files':sorted(stage.names)})
        self.assertIn('unbestätigt',recover(launcher)); self.assertTrue(stage.path.exists())
        atomic_json(launcher/'update-result.json',{'format':'picross-update-result-v1','nonce':nonce,'status':'failed','version':'0.1.1'})
        self.assertIn('fehlgeschlagen',recover(launcher)); self.assertFalse(stage.path.exists())

    def controller(self, enabled=True):
        runtime=Mock(); runtime.lock.state=self.root; runtime.lock.directory=self.root/'.launcher'; runtime.stop_requested=threading.Event()
        Preferences(runtime.lock.directory).write(enabled)
        with (patch.object(windows,'installation',return_value=Mock(version='0.1.0',executable=self.root/'program'/'Picross-Start.exe')),
              patch.object(app_updates,'production_trust',return_value={'accepted':{'test':'test'}})):
            return app_updates.Updates(runtime)

    def test_http_and_timeout_stay_distinct_from_untrusted_certificates(self):
        for app in (PG, PE, PW):
            for code, expected in ((403, '403'), (429, '429'), (None, 'Zeitlimit')):
                with self.subTest(app=app.key, code=code):
                    updates = self.controller()
                    updates.app = app
                    error = (urllib.error.HTTPError(client.API + '?secret', code, 'private', {}, None)
                             if code else TimeoutError('private'))
                    with (patch.object(client, 'discover', side_effect=error),
                          patch.object(client, 'download') as fetch,
                          patch.object(windows, 'prepare') as prepare):
                        updates._run()
                        self.assertIn(expected, updates.status)
                        self.assertNotIn('Zertifikat', updates.status)
                        self.assertNotIn('private', updates.status)
                        self.assertNotIn('secret', updates.status)
                        fetch.assert_not_called()
                        prepare.assert_not_called()

    def test_certificate_failure_closes_both_phases_without_handoff(self):
        import ssl

        for app in (PG, PE, PW):
            for download in (False, True):
                with self.subTest(app=app.key, download=download):
                    updates = self.controller()
                    updates.app = app
                    error = urllib.error.URLError(ssl.SSLCertVerificationError('private?token=secret'))
                    if app == PW and not download:
                        error = github_rest.Failure('certificate', 'synthetic')
                    with (patch.object(client, 'discover', side_effect=error) as discover,
                          patch.object(windows, 'installation', return_value=updates.identity),
                          patch.object(client, 'download', side_effect=error) as fetch,
                          patch.object(windows, 'prepare') as prepare):
                        updates._run((Mock(), {}) if download else None)
                        self.assertIn('Update-Download' if download else 'Update-Suche', updates.status)
                        self.assertIn('TLS-Zertifikatsprüfung', updates.status)
                        self.assertNotIn('secret', updates.status)
                        self.assertTrue(updates.cancelled.is_set())
                        self.assertIsNone(updates.take())
                        self.assertEqual(discover.call_count, int(not download))
                        self.assertEqual(fetch.call_count, int(download))
                        prepare.assert_not_called()

    def test_no_optin_no_download_and_once_per_instance(self):
        updates=self.controller(False)
        with patch.object(client,'discover',side_effect=OSError('offline')) as discover:
            updates.start(); self.assertIsNone(updates.thread)
            updates.choose(True); updates.thread.join(2); updates.start()
            self.assertEqual(discover.call_count,1)
            self.assertIn('nicht möglich',updates.status)
            self.assertFalse(updates.runtime.request_stop.called)

    def test_optout_cancels_inflight_without_later_helper(self):
        updates=self.controller(); entered=threading.Event(); release=threading.Event()
        def discover(*_, **_kwargs): entered.set(); release.wait(3); return Mock(),{}
        with patch.object(client,'discover',side_effect=discover), patch.object(windows,'prepare') as prepare:
            updates.start(); self.assertTrue(entered.wait(1)); updates.choose(False); release.set(); updates.close()
            prepare.assert_not_called(); self.assertIsNone(updates.take())
            self.assertFalse(updates.runtime.request_stop.called)

    def test_helper_commit_is_explicit_and_abort_is_eof(self):
        process=Mock(); process.poll.return_value=None; process.stdin=BytesIO()
        handoff=windows.Handoff(process,'a'*48); handoff.abort()
        self.assertTrue(process.stdin.closed); self.assertFalse(handoff.committed)
        process.stdin=Mock(); handoff=windows.Handoff(process,'a'*48)
        runtime=Mock(); runtime.stop_requested=threading.Event(); runtime.stopped=threading.Event(); runtime.error=None
        with self.assertRaises(ValueError): handoff.commit(runtime)
        process.stdin.write.assert_not_called()
        runtime.stop_requested.set(); runtime.stopped.set(); handoff.commit(runtime)
        process.stdin.write.assert_called_once_with(('GO '+'a'*48+'\n').encode())
        self.assertTrue(handoff.committed)

    def test_developer_portable_never_installed(self):
        with self.assertRaises(ValueError): windows.installation()

    def test_empty_root_never_starts_check_even_with_stored_optin(self):
        runtime=Mock(); runtime.lock.state=self.root; runtime.lock.directory=self.root/'.launcher'
        runtime.stop_requested = threading.Event(); runtime.open_requested = threading.Event()
        Preferences(runtime.lock.directory).write(True)
        with (patch.object(windows,'installation',return_value=Mock(version='0.1.0',executable=self.root/'program'/'Picross-Start.exe')),
              patch.object(app_updates,'production_trust',return_value={'accepted':{}}),
              patch.object(client,'discover') as discover):
            updates=app_updates.Updates(runtime)
            flow = Startup(runtime, updates, self.fail)
            flow.begin(); flow.poll(); flow.begin()
            runtime.open.assert_called_once(); runtime.refresh.assert_called_once()
            self.assertIn('inaktiv',updates.status); discover.assert_not_called()
            for _ in range(12): updates.poll_result()
            self.assertEqual(updates.recovery_attempts,10)



class EditorUpdateTests(unittest.TestCase):
    """PE exercises the same signed channel and GUI controller, without MSI execution."""
    def setUp(self):
        from tools.app_products import PE
        self.app = PE
        temp = tempfile.TemporaryDirectory(prefix="pe-app-b-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.api = fixtures.MemoryGitHub(app=PE)
        self.trust, self.secret = update_diagnostic.test_identity(app=PE)
        self.plan, manifest = fixtures.AppReleaseTests.candidate(self, app=PE, separated=True)
        self.files = {n: (self.root/n).read_bytes() for n in manifest["assets"]}
        self.raw, self.signature = verifier._sign(manifest, self.files, self.secret, self.trust, app=PE)
        self.transport = MemoryTransport(self.raw, self.signature, self.files, app=PE)
        self.cancel = threading.Event()

    def discover(self, version="0.2.0", **kwargs):
        return client._discover(version, self.cancel, self.transport,
            lambda raw, sig: verifier._verify_metadata(raw, sig, self.trust, app=self.app), app=self.app, **kwargs)

    def identity(self):
        m = strict_json(self.raw)
        return SimpleNamespace(version=m["version"], commit=m["source_commit"], payload_fingerprint=m["payload_fingerprint"],
            product_code=m["product_code"], upgrade_code=m["upgrade_code"], executable=self.root/"program"/"editor.exe")

    def test_editor_channel_full_bytes_and_cross_app(self):
        metadata, assets = self.discover()
        self.assertEqual(len(self.transport.calls), 5)
        stage = Stage(self.root/"state"/".updates")
        try:
            result = client._download(metadata, assets, stage, self.cancel, self.transport,
                lambda raw, sig, files: verifier._verify(raw, sig, files, self.trust, app=self.app))
            self.assertIs(type(result), verifier.VerifiedCandidate)
            with self.assertRaises(ValueError): verifier.assess_update(result, "0.1.0")
            with self.assertRaises(ValueError): verifier.assess_update(result, "0.2.2", app=self.app)
        finally: stage.cleanup()
        self.transport.rows = [{**self.transport.row, "tag_name":"pw-v0.1.99"}]
        with self.assertRaises(ValueError): self.discover()

    def test_same_version_authenticates_local_source_and_never_downloads(self):
        local = self.identity()
        result, _ = self.discover(local.version, installation=local)
        self.assertEqual(result.version, local.version)
        self.assertEqual(len(self.transport.calls), 5)
        self.transport.calls.clear()
        for field in ("commit", "payload_fingerprint", "product_code", "upgrade_code"):
            with self.subTest(field=field):
                different = SimpleNamespace(**{**vars(local), field:"foreign"})
                with self.assertRaises(client.InstallationMismatch): self.discover(local.version, installation=different)
        self.assertFalse(any(u.endswith(".msi") for u in self.transport.calls))

    def controller(self, enabled=True):
        from tools.puzzle_editor.app_updates import Controller
        state = self.root/"state"
        if enabled is not None: Preferences(state/".updates").write(enabled)
        identity = self.identity(); identity.version="0.2.0"
        with patch.object(windows,"installation",return_value=identity), patch.object(verifier,"production_trust",return_value=self.trust):
            # Delay starting until each test has attached its controlled worker.
            with patch.object(app_updates.Updates,"start",return_value=False): controller=Controller(state)
        self.addCleanup(lambda: controller.finish("test cleanup"))
        return controller

    def test_no_consent_portable_and_invalid_preference_never_request(self):
        from tools.puzzle_editor.app_updates import Controller
        with patch.object(windows,"installation",side_effect=ValueError("portable")), patch.object(client,"discover") as request:
            portable=Controller(self.root/"portable-state")
            portable.poll(); portable.choose(True); portable.finish()
            self.assertFalse((self.root/"portable-state").exists()); request.assert_not_called()
        controller=self.controller(None)
        self.assertTrue(controller.waiting)
        with patch.object(client,"discover") as request:
            controller.poll(); request.assert_not_called()
            controller.skip(); self.assertFalse(controller.waiting)
            controller.choose(True); request.assert_not_called()
            self.assertTrue(controller.updates.preferences.read())
        controller.finish()
        (self.root/"state"/".updates"/"app-updates.json").write_bytes(b'{"enabled":"yes"}')
        controller=self.controller(None)
        with patch.object(client,"discover") as request:
            self.assertFalse(controller.updates.start()); request.assert_not_called()
            self.assertIsNone(controller.updates.enabled)

    def test_skip_and_optout_before_helper_take_prevent_go(self):
        for action in ("skip", "optout", "stop"):
            with self.subTest(action=action):
                controller=self.controller()
                entered, release = threading.Event(), threading.Event()
                def delayed(*a, **kw):
                    entered.set(); self.assertTrue(release.wait(5))
                    return self.discover()
                with patch.object(client,"discover",side_effect=delayed), patch.object(windows,"prepare") as prepare:
                    controller.waiting=controller.updates.start()
                    self.assertTrue(entered.wait(5))
                    if action=="skip": controller.skip()
                    elif action=="optout": controller.choose(False)
                    else: controller.stopping()
                    release.set(); controller.updates.thread.join(5); controller.poll()
                    prepare.assert_not_called(); self.assertIsNone(controller.handoff)
                self.assertEqual(controller.updates.preferences.read(), action!="optout")
                controller.finish()

    def test_taken_handoff_locks_choice_and_requires_successful_finally(self):
        controller=self.controller()
        handoff=Mock(committed=False,selection=controller.runtime.selection)
        controller.updates.thread=Mock(); controller.updates.thread.is_alive.return_value=False
        controller.updates.handoff=handoff
        self.assertIs(controller.poll(),handoff)
        controller.skip(); controller.choose(False)
        self.assertTrue(controller.waiting); self.assertTrue(controller.updates.preferences.read())
        controller.finish("drain failed")
        handoff.commit.assert_not_called(); handoff.abort.assert_called()

    def test_editor_recovery_inventory_cannot_accept_pw_or_foreign_files(self):
        from tools.production_workspace.release import release
        launcher=self.root/"state"/".updates"
        stage=Stage(launcher)
        msi=release(version="0.2.1",app=self.app)["filename"]
        names={msi,msi+".sha256","START.txt","delivery.json","inputs.json","manifest.json","manifest.sig.json","UpdateHelper.exe","active"}
        for name in names: stage.write(name,b"test")
        pending={"format":"picross-update-pending-v1","nonce":stage.path.name,"stage":stage.path.name,"version":"0.2.1","files":sorted(names)}
        atomic_json(launcher/"update-pending.json",pending)
        self.assertIn("unbestätigt",recover(launcher,app=self.app))
        with self.assertRaises(ValueError): recover(launcher)
        atomic_json(launcher/"update-result.json",{"format":"picross-update-result-v1","nonce":stage.path.name,"version":"0.2.1","status":"cancelled"})
        (stage.path/"foreign.txt").write_bytes(b"preserve")
        with self.assertRaises(OSError): recover(launcher,app=self.app)
        self.assertEqual((stage.path/"foreign.txt").read_bytes(),b"preserve")
        (stage.path/"foreign.txt").unlink()
        self.assertIn("abgebrochen",recover(launcher,app=self.app))
        self.assertFalse(stage.path.exists())

    def test_hardlink_update_input_rejected_without_touching_original(self):
        original=self.root/"original"; original.write_bytes(b"preserve")
        alias=self.root/"alias"
        try: os.link(original,alias)
        except OSError as exc: self.skipTest(str(exc))
        with self.assertRaises(ValueError): no_links(alias)
        self.assertEqual(original.read_bytes(),b"preserve")

    def test_changed_selection_aborts_before_drain_and_config_is_untouched(self):
        controller=self.controller()
        handoff=Mock(committed=False,selection=controller.runtime.selection)
        controller.updates.thread=Mock(); controller.updates.thread.is_alive.return_value=False
        controller.updates.handoff=handoff
        controller.select({"checkout": "C:/other ü", "port": "1234"})
        self.assertIsNone(controller.poll())
        self.assertFalse(controller.waiting); handoff.abort.assert_called()
        controller.finish(); handoff.commit.assert_not_called()
        self.assertFalse((self.root/"state/config.json").exists())

    def test_restart_selection_is_canonical_and_only_display_data(self):
        from tools.puzzle_editor.app_updates import restored_selection, selection_data
        selection={"checkout": 'C:/path ü \"quoted\"', "port": "bad"}
        raw=selection_data(selection)
        with patch.dict(os.environ,{"PICROSS_PE_READY_SELECTION":raw,"PICROSS_PE_READY_KEY":"a"*48,"PICROSS_PE_READY_NONCE":"b"*48}):
            self.assertEqual(restored_selection("ignored",0),selection)
            self.assertNotIn("PICROSS_PE_READY_SELECTION",os.environ)
        for value in ({"checkout":"", "port":0}, {"checkout":"","port":"0","command":"bad"}):
            with self.assertRaises(ValueError): selection_data(value)


    def test_first_editor_start_and_late_selection_change_cannot_install(self):
        controller=self.controller(False)
        with patch.object(client,"discover") as network:
            controller.skip()  # Same release called by the first manual editor start.
            controller.choose(True)
            network.assert_not_called()
            self.assertTrue(controller.updates.preferences.read())
        controller.finish()
        controller=self.controller()
        handoff=Mock(committed=False,selection=controller.runtime.selection)
        controller.updates.thread=Mock(); controller.updates.thread.is_alive.return_value=False
        controller.updates.handoff=handoff
        self.assertIs(controller.poll(),handoff)
        controller.select({"checkout":"late","port":"12"})
        controller.finish()
        handoff.commit.assert_not_called(); handoff.abort.assert_called()


class GameUpdateSizeTests(unittest.TestCase):
    """PG-UPDATE-SIZE-A: freshness, size policy and streamed staged files, small synthetic bytes only."""
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pg-size-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.api = fixtures.MemoryGitHub(app=PG)
        self.trust, self.secret = update_diagnostic.test_identity(app=PG)
        _, self.provenance = fixtures.AppReleaseTests.candidate(self, '0.6.132', app=PG)
        self.files = {name: (self.root / name).read_bytes() for name in self.provenance['assets']}
        self.raw, self.signature = verifier._sign(self.provenance, self.files, self.secret, self.trust, app=PG)
        self.msi = next(name for name in self.files if name.endswith('.msi'))
        self.cancel = threading.Event()
        self.local = SimpleNamespace(
            version='0.6.132', commit=self.provenance['source_commit'], executable=self.root / 'program/Picross-Game.exe',
            **{key: self.provenance[key] for key in ('payload_fingerprint', 'product_code', 'upgrade_code')})
        self.older = SimpleNamespace(**{**vars(self.local), 'version': '0.6.131'})

    def authenticate(self, raw, signature):
        return verifier._verify_metadata(raw, signature, self.trust, app=PG)

    def staged(self, raw, signature, open_asset, *, app=PG, checkpoint=lambda: None):
        return verifier._verify_staged(raw, signature, open_asset, self.trust, app=app, checkpoint=checkpoint)

    def search(self, installed, raw=None, signature=None):
        folder = Path(tempfile.mkdtemp(dir=self.root))
        return game_diagnostic.search_status(folder, client, self.authenticate, installed,
                                             raw or self.raw, signature or self.signature, self.files)

    def with_total(self, total, **sidecars):
        sizes = {name: len(raw) for name, raw in self.files.items()} | sidecars
        sizes[self.msi] = total - sum(size for name, size in sizes.items() if name != self.msi)
        return game_diagnostic.resized(self.raw, self.secret, sizes)

    def test_policy_values_and_inclusive_limits(self):
        for app, total in ((PG, 2147483648), (PW, 536870912), (PE, 536870912)):
            sidecar = 8388608
            self.assertEqual((app.update_bytes, app.sidecar_bytes), (total, sidecar))
            self.assertEqual(app.download_seconds, 1800 if app == PG else 300)
            check_sizes({'app.msi': total}, app=app)
            check_sizes({'app.msi': total - 2 * sidecar, 'a': sidecar, 'b': sidecar}, app=app)
            for sizes in ({'app.msi': total + 1}, {'app.msi': total, 'a': 1}, {'app.msi': 1, 'a': sidecar + 1}):
                with self.subTest(app=app.key, sizes=sizes), self.assertRaises(SizeLimit):
                    check_sizes(sizes, app=app)
            for size in (0, -1, True, 1.0):
                with self.assertRaisesRegex(ValueError, 'Invalid asset size'):
                    check_sizes({'app.msi': size}, app=app)
        helper = (Path(windows.__file__).parent / 'packaging/UpdateHelper.cs').read_text(encoding='utf-8')
        self.assertEqual([line.strip() for line in helper.splitlines() if 'const long MaxFileBytes' in line],
                         ['const long MaxFileBytes=2049L*1024*1024;', 'const long MaxFileBytes=513L*1024*1024;'])

    def test_same_build_is_current_at_any_payload_size(self):
        # 625242025 bytes are the five payload assets published as pg-v0.6.135.
        for total in (625242025, PG.update_bytes, PG.update_bytes + 1, 5 * PG.update_bytes):
            with self.subTest(total=total):
                self.assertEqual(self.search(self.local, *self.with_total(total)),
                                 {'status': 'Keine neuere Appversion veröffentlicht.', 'offered': False})
        with self.subTest('sidecar'):
            result = self.search(self.local, *self.with_total(625242025, **{'START.txt': PG.sidecar_bytes + 1}))
            self.assertIn('Keine neuere', result['status'])

    def test_higher_build_is_offered_up_to_the_limit(self):
        for total in (625242025, PG.update_bytes):
            with self.subTest(total=total):
                self.assertEqual(self.search(self.older, *self.with_total(total)),
                                 {'status': 'Version 0.6.132 ist verfügbar.', 'offered': True})
        for total, sidecars in ((PG.update_bytes + 1, {}), (625242025, {'START.txt': PG.sidecar_bytes + 1})):
            with self.subTest(total=total, sidecars=sidecars):
                result = self.search(self.older, *self.with_total(total, **sidecars))
                self.assertFalse(result['offered'])
                self.assertIn('zu groß für die automatische Installation', result['status'])
                self.assertIn('https://github.com/venomenon328/picross/releases/tag/pg-v0.6.132', result['status'])

    def test_unconfirmed_metadata_never_claims_freshness(self):
        body, signature = self.with_total(625242025)
        foreign = SimpleNamespace(**{**vars(self.local), 'payload_fingerprint': 'f' * 64})
        newer = SimpleNamespace(**{**vars(self.local), 'version': '0.6.133'})
        for name, args, expected in (
                ('signature', (self.local, body, self.signature), 'Signatur, Kanal'),
                ('foreign', (foreign, body, signature), 'Installationsidentität'),
                ('downgrade', (newer, body, signature), 'Signatur, Kanal')):
            with self.subTest(name):
                result = self.search(*args)
                self.assertFalse(result['offered'])
                self.assertIn(expected, result['status'])
                self.assertNotIn('Keine neuere', result['status'])
        for change in (lambda assets: assets.pop(), lambda assets: assets[0].update(size=assets[0]['size'] + 1)):
            channel = game_diagnostic.GameChannel(body, signature, self.files)
            change(channel.row['assets'])
            with self.assertRaises(ValueError):
                client._discover('0.6.132', self.cancel, channel.metadata_transport(client), self.authenticate,
                                 installation=self.local, app=PG)

    def download(self, stage, *, transport=None, checkpoint=None):
        transport = transport or game_diagnostic.GameChannel(self.raw, self.signature, self.files)
        return client._download(self.authenticate(self.raw, self.signature), client.release_assets(transport.row, app=PG),
                                stage, self.cancel, transport,
                                lambda raw, sig, source, check: self.staged(raw, sig, source, checkpoint=checkpoint or check)[0],
                                app=PG)

    def stage(self):
        stage = Stage(self.root / 'state/.updates')
        self.addCleanup(lambda: stage.path.exists() and stage.cleanup())
        return stage

    def recheck(self, candidate, stage, check=lambda: None):
        return windows.recheck_staged(candidate, stage, check, app=PG, verify=self.staged)

    def test_both_boundaries_stream_the_msi_and_bind_the_actual_bytes(self):
        stage = self.stage()
        reads = []
        original = Stage.open

        def observed(self_, name):
            stream = original(self_, name)
            read = stream.read
            wrapper = Mock(wraps=stream)
            wrapper.__enter__ = lambda _: wrapper
            wrapper.__exit__ = lambda *_: stream.close()
            wrapper.read.side_effect = lambda size: reads.append((name, size)) or read(size)
            return wrapper

        with patch.object(Stage, 'open', observed), patch.object(release_manifest, 'CHUNK', 8), \
                patch.object(Path, 'read_bytes', side_effect=AssertionError('whole staged file read')):
            candidate = self.download(stage)
            self.recheck(candidate, stage)
        chunks = [size for name, size in reads if name == self.msi]
        self.assertGreater(len(chunks), 2 * len(self.files[self.msi]) // 8)
        self.assertLessEqual(max(chunks), 8)
        self.assertEqual(candidate, verifier._verify(self.raw, self.signature, self.files, self.trust, app=PG))
        for name in (*self.files, 'manifest.json', 'manifest.sig.json'):
            path = stage.path / name
            body = path.read_bytes()
            for changed in (body[:-1], body + b'x', bytes([body[0] ^ 1]) + body[1:]):
                path.write_bytes(changed)
                with self.subTest(name=name, size=len(changed)), self.assertRaises(ValueError):
                    self.recheck(candidate, stage)
            path.unlink()
            with self.assertRaises(OSError):
                self.recheck(candidate, stage)
            path.write_bytes(body)
        self.recheck(candidate, stage)
        os.link(stage.path / self.msi, self.root / 'alias')
        with self.assertRaisesRegex(ValueError, 'link'):
            self.recheck(candidate, stage)
        (self.root / 'alias').unlink()

    def test_cancel_and_time_budget_stop_both_hash_passes(self):
        stage = self.stage()
        candidate = self.download(stage)
        stage.cleanup()

        def cancelled():
            self.cancel.set()
            client.checkpoint(self.cancel, time.monotonic() + 60)

        for check, error in ((cancelled, client.Cancelled),
                             (lambda: client.checkpoint(threading.Event(), 0), TimeoutError)):
            self.cancel.clear()
            stage = self.stage()
            with self.subTest(error=error), self.assertRaises(error):
                self.download(stage, checkpoint=check)
            stage.cleanup()
            self.cancel.clear()
            stage = self.stage()
            self.download(stage)
            with self.assertRaises(error):
                self.recheck(candidate, stage, check)
            stage.cleanup()
            self.assertFalse(stage.path.exists())

    def test_failed_download_reports_its_cause_and_removes_the_stage(self):
        state = self.root / PG.state_directory
        Preferences(state / '.updates').write(True)
        runtime = SimpleNamespace(lock=SimpleNamespace(state=state, directory=state / '.updates'),
                                  stop_requested=threading.Event())
        cases = {'disk': (OSError(errno.ENOSPC, 'PRIVATE path'), 'Speicherplatz'),
                 'reset': (ConnectionResetError('PRIVATE'), 'Netzwerkfehler'),
                 'timeout': (TimeoutError('PRIVATE'), 'Zeitlimit'),
                 'offline': (urllib.error.URLError('PRIVATE'), 'Netzwerkfehler'),
                 'locked': (PermissionError('PRIVATE'), 'nicht speicherbar'),
                 'short': (None, 'Download unvollständig'),
                 'handoff': (ValueError('PRIVATE'), 'Übergabe')}
        for name, (failure, expected) in cases.items():
            transport = game_diagnostic.GameChannel(self.raw, self.signature, self.files)
            transfer = transport.transfer

            def partial(url, output, *args, **options):
                if url.endswith('.msi') and name != 'handoff':
                    output.write(b'partial')
                    if failure:
                        raise failure
                    return
                transfer(url, output, *args, **options)

            transport.transfer = partial

            def download(metadata, assets, stage, cancel, *, app, progress):
                return self.download(stage, transport=transport)

            with (self.subTest(name), patch.object(windows, 'installation', return_value=self.older),
                  patch.object(client, 'download', side_effect=download),
                  patch.object(windows, 'prepare', side_effect=failure) as prepare):
                updates = app_updates.Updates(runtime, app=PG)
                updates.offer = (Mock(), Mock())
                updates.thread = Mock(is_alive=lambda: False)
                self.assertTrue(updates.install_offer())
                updates.thread.join(10)
                self.assertEqual(prepare.called, name == 'handoff')
            self.assertIn(expected, updates.status)
            self.assertIn('bleibt spielbar', updates.status)
            self.assertNotIn('PRIVATE', updates.status)
            self.assertIsNone(updates.take())
            self.assertFalse(updates.stage.path.exists())
            self.assertTrue(updates.preferences.read())

    def test_waiting_for_the_hashing_helper_is_bounded_and_cancellable(self):
        for outcome in ('ready', 'cancel', 'timeout'):
            self.cancel.clear()
            stage = self.stage()
            candidate = self.download(stage)
            directory = self.root / 'state/.updates'
            Preferences(directory).write(True)
            helper = self.root / 'helper.exe'
            helper.write_bytes(b'synthetic, never executed')
            self.older.helper, self.older.helper_sha256 = helper, windows.sha(helper)
            self.older.executable = helper
            runtime = SimpleNamespace(lock=SimpleNamespace(state=self.root / 'state', directory=directory),
                                      stop_requested=threading.Event())
            release = threading.Event()
            self.addCleanup(release.set)
            process = Mock()
            process.stdin.closed = False

            def readline(_):
                if outcome != 'ready':
                    if outcome == 'cancel':
                        self.cancel.set()
                    release.wait(10)
                return ('READY ' + stage.path.name + '\n').encode()

            process.stdout.readline.side_effect = readline
            # The synthetic delivery report has no executable binding.
            report = {**strict_json(self.files['delivery.json']), 'exe_sha256': 'e' * 64, 'exe_bytes': 10}
            decode = lambda raw: report if raw == self.files['delivery.json'] else strict_json(raw)
            seconds = 0 if outcome == 'timeout' else PG.handshake_seconds
            with (self.subTest(outcome), patch.object(windows, 'installation', return_value=self.older),
                  patch.object(windows, 'verify_staged', self.staged), patch.object(windows, 'strict_json', decode),
                  patch.object(windows.recheck_staged, '__kwdefaults__', {'verify': self.staged}),
                  patch.object(type(PG), 'handshake_seconds', seconds),
                  patch.object(windows, 'parent_handle', return_value=None),
                  patch.object(windows.ctypes, 'WinDLL', create=True),
                  patch.object(windows.subprocess, 'STARTUPINFO', create=True),
                  patch.object(windows.subprocess, 'CREATE_NO_WINDOW', 0, create=True),
                  patch.object(windows.subprocess, 'Popen', return_value=process)):
                def prepare():
                    return windows.prepare(candidate, stage, self.older, runtime, cancelled=self.cancel, app=PG)
                if outcome == 'ready':
                    self.assertFalse(prepare().committed)
                    process.stdin.close.assert_not_called()
                    (directory / 'update-pending.json').unlink()
                else:
                    with self.assertRaises(client.Cancelled if outcome == 'cancel' else TimeoutError):
                        prepare()
                    process.stdin.close.assert_called()
                    self.assertFalse(stage.path.exists())
                self.assertEqual(process.stdin.write.call_count, 1, 'handoff order only, never GO')
            release.set()

    def test_installer_diagnosis_accepts_the_streaming_client(self):
        output = self.root / 'output'
        output.mkdir()
        with patch.object(game_diagnostic, 'gate_probe', return_value={}):
            result = game_diagnostic.verify_client_bytes(self.root, self.root / 'work', output, client, verifier,
                                                         windows, False)
        self.assertEqual(set(result['statuses']), {'current', 'current_oversized', 'foreign_identity', 'bad_signature',
                                                   'newer', 'newer_oversized'})
        self.assertFalse(result['over_512_mib'])


if __name__ == '__main__':
    unittest.main()
