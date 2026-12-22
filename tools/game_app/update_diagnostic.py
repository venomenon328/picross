"""Excluded Windows diagnosis of the actual PG candidate, launcher and helper."""
import argparse
import base64
from io import BytesIO
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import threading
import time
import tracemalloc
import urllib.request
from urllib.response import addinfourl
import xml.etree.ElementTree as ET
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from tools import p1_preflight as toolchain
from tools.game_app.gate_diagnostic import probe as gate_probe
from tools import app_products
from tools.app_products import PE, PG
from tools.production_workspace import app_updates, update_client as client, update_verifier as verifier
from tools.production_workspace import update_windows as windows
from tools.production_workspace.helper_diagnostic import SyntheticChannel
from tools.production_workspace.payload import canonical
from tools.production_workspace.release import release
from tools.production_workspace.release_manifest import digest, require, strict_json
from tools.production_workspace.update_diagnostic import test_identity
from tools.production_workspace.update_storage import Preferences, Stage, atomic_json


def rejected(operation, description):
    try:
        operation()
    except ValueError:
        return
    raise ValueError('Unexpected acceptance: ' + description)


def frozen_module(archive, module):
    copy = ModuleType(module.__name__)
    copy.__package__ = module.__package__
    copy.__file__ = module.__file__
    with patch.dict(sys.modules, {copy.__name__: copy}):
        exec(archive.extract(copy.__name__), vars(copy))
    return copy


def resized(raw, secret, sizes):
    """Test-signed metadata claiming other asset sizes. No matching payload exists."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    manifest = strict_json(raw)
    for name, size in sizes.items():
        manifest['assets'][name]['bytes'] = size
        if name.endswith('.msi'):
            manifest['inspection']['msi_bytes'] = size
    body = canonical(manifest)
    key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(secret))
    signature = key.sign(manifest['format'].encode('ascii') + b'\0' + body)
    return body, canonical({'format': PG.signature, 'algorithm': 'Ed25519', 'key_id': manifest['signing_key_id'],
                            'signature': base64.b64encode(signature).decode('ascii')})


class GameChannel(SyntheticChannel):
    """Model the paginated public history. Only the candidate has downloadable bytes."""

    def __init__(self, raw, signature, files):
        super().__init__(raw, signature, files, app=PG)
        # The catalog publishes the signed sizes, also for metadata without a payload.
        signed = strict_json(raw)['assets']
        for asset in self.row['assets']:
            if asset['name'] in signed:
                asset['size'] = signed[asset['name']]['bytes']
        self.ref = {'ref': 'refs/tags/' + self.row['tag_name'],
                    'object': {'type': 'commit', 'sha': self.row['target_commitish']}}
        if self.row['tag_name'].startswith('pg-v0.1.'):
            return
        for number in range(1, PG.first_patch + 1):
            if number not in app_products.PG_RESERVED_PATCHES:
                self.rows.append(dict(id=1000 + number, tag_name=f'pg-v0.1.{number}', draft=False, prerelease=False))
        identity, manifest, sig = app_products.PG_PIN
        hashes = {'manifest.json': manifest, 'manifest.sig.json': sig, **dict.fromkeys(files, '0' * 64)}
        self.rows[-1].update(id=identity, target_commitish=app_products.PG_SOURCE, published_at='synthetic',
                             assets=[dict(name=k, state='uploaded', digest='sha256:' + v) for k, v in hashes.items()])
        for offset in range(int(self.row['tag_name'].split('.')[-1]) - PG.first_patch):
            self.rows.append(dict(id=2000 + offset, tag_name=PG.prefix + PG.build_version(offset),
                                  draft=False, prerelease=False))

    def metadata_transport(self, client):
        """Keep the real URL checks and streaming reader, replace only HTTP."""
        transport = client.Transport(app=PG)

        def respond(request, *, timeout):
            url = request.full_url
            require(not request.has_header('Authorization'), 'Unexpected PG credentials')
            if url.startswith(self.base + '/'):
                require(request.get_header('Accept') == 'application/vnd.github+json', 'Expected API request')
            else:
                require(url.rsplit('/', 1)[-1] in ('manifest.json', 'manifest.sig.json'), 'Early payload request')
            body = self.read(url, client.PAGE_BYTES, threading.Event(), time.monotonic() + timeout)
            return addinfourl(BytesIO(body), {'Content-Length': str(len(body))}, url, 200)

        transport.opener.open = respond
        return transport

    def read(self, url, limit, cancel, deadline):
        if url.startswith(self.base + '/releases?'):
            start = (int(url.rsplit('=', 1)[1]) - 1) * 100
            with patch.object(self, 'rows', self.rows[start:start + 100]):
                return super().read(url, limit, cancel, deadline)
        return super().read(url, limit, cancel, deadline)


def client_probe(build, work, output, introduction):
    from PyInstaller.archive.readers import CArchiveReader
    launcher = build / 'dist' / PG.executable / (PG.executable + '.exe')
    archive = CArchiveReader(str(launcher)).open_embedded_archive('PYZ.pyz')
    update_client = frozen_module(archive, client)
    update_verifier = frozen_module(archive, verifier)
    update_client.verifier = update_verifier
    return verify_client_bytes(build, work, output, update_client, update_verifier,
                               frozen_module(archive, windows), introduction)


def search_status(work, client, authenticate, installed, raw, signature, files):
    """Status and offer of one real search worker against a signed synthetic channel."""
    transport = GameChannel(raw, signature, files)
    http = transport.metadata_transport(client)
    state = work / PG.state_directory
    directory = state / '.updates'
    Preferences(directory).write(True)
    runtime = SimpleNamespace(lock=SimpleNamespace(state=state, directory=directory), stop_requested=threading.Event())

    def discover(version, cancel, *, installation, app):
        return client._discover(version, cancel, http, authenticate, installation=installation, app=app)

    adapted = SimpleNamespace(**{**vars(app_updates.client), 'discover': discover,
                                 'UpdateTooLarge': client.UpdateTooLarge,
                                 'InstallationMismatch': client.InstallationMismatch})
    with patch.object(app_updates.windows, 'installation', return_value=installed), \
            patch.object(app_updates, 'client', adapted):
        updates = app_updates.Updates(runtime, app=PG)
        require(updates.start(), 'PG search did not start')
        updates.thread.join(30)
        require(not updates.thread.is_alive(), 'PG search did not end')
    require(updates.stage is None and not any('.msi' in url for url in transport.calls), 'Search touched the payload')
    return {'status': updates.status, 'offered': updates.offer is not None}


def status_probe(work, client, authenticate, installed, metadata, oversized, files):
    """Current, newer, oversized and rejected releases must stay distinguishable."""
    current = SimpleNamespace(**{**vars(installed), 'executable': work / 'program' / 'Picross-Game.exe'})
    older = SimpleNamespace(**{**vars(current), 'version': PG.build_version()})
    foreign = SimpleNamespace(**{**vars(current), 'commit': '0' * 40})
    raw, signature = metadata
    cases = {'current': (current, raw, signature, 'Keine neuere Appversion veröffentlicht.', False),
             'current_oversized': (current, *oversized, 'Keine neuere Appversion veröffentlicht.', False),
             'foreign_identity': (foreign, raw, signature, 'Installationsidentität', False),
             'bad_signature': (older, raw, signature.replace(b'Ed25519', b'Ed25518'), 'Signatur, Kanal', False)}
    if current.version != older.version:
        cases['newer'] = (older, raw, signature, 'ist verfügbar', True)
        cases['newer_oversized'] = (older, *oversized, 'zu groß für die automatische Installation', False)
    results = {}
    for name, (identity, body, sig, expected, offered) in cases.items():
        result = results[name] = search_status(work / ('status-' + name), client, authenticate, identity, body, sig, files)
        require(expected in result['status'] and result['offered'] is offered, 'Wrong PG status: ' + name)
    return results


def verify_client_bytes(build, work, output, client, verifier, windows, introduction):
    provenance = strict_json((build / 'manifest.json').read_bytes())
    files = {name: (build / name).read_bytes() for name in provenance['assets']}
    trust, secret = test_identity(app=PG)
    try:
        raw, signature = verifier._sign(provenance, files, secret, trust, app=PG)
        msi = release(version=provenance['version'], app=PG)['filename']
        oversized = resized(raw, secret, {msi: PG.update_bytes + 1})
    finally:
        del secret
    authenticate = lambda body, sig: verifier._verify_metadata(body, sig, trust, app=PG)
    verify = lambda body, sig, assets: verifier._verify(body, sig, assets, trust, app=PG)

    def verify_staged(body, sig, open_asset, *, app, checkpoint):
        return verifier._verify_staged(body, sig, open_asset, trust, app=app, checkpoint=checkpoint)

    def verify_download(body, sig, open_asset, checkpoint):
        return verify_staged(body, sig, open_asset, app=PG, checkpoint=checkpoint)[0]
    transport = GameChannel(raw, signature, files)
    http = transport.metadata_transport(client)
    cancel = threading.Event()
    legacy = provenance['version'].startswith('0.1.')
    reads = len(transport.rows) // 100 + 4  # catalog pages, tag, manifest and signature
    if not legacy:
        rejected(lambda: client._discover(app_products.PG_LAST, cancel, http, authenticate, app=PG),
                 'automatic MSI line change')
        require(len(transport.calls) == reads, 'Expected catalog, tag and signed metadata only')
        transport.calls.clear()
    local_version = PG.anchor if legacy else PG.build_version()
    if provenance['version'] == local_version:
        # The first MSI is installed manually. Authenticate its identity before inspecting its bytes.
        metadata = authenticate(raw, signature)
        assets = client.release_assets(transport.row, app=PG)
    else:
        metadata, assets = client._discover(local_version, cancel, http, authenticate, app=PG)
        require(len(transport.calls) == reads, 'Downloaded payload before metadata authorization')
    stage = Stage(work / '.updates')
    progress = []

    def recheck():
        return windows.recheck_staged(whole, stage, lambda: None, app=PG, verify=verify_staged)

    try:
        tracemalloc.start()
        try:
            whole = client._download(metadata, assets, stage, cancel, transport, verify_download, app=PG,
                                     progress=lambda *row: progress.append(row))
            recheck()
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        total = sum(row['bytes'] for row in provenance['assets'].values())
        require(progress[0] == ('download', 0, total) and progress[-1] == ('verify', total, total), 'Wrong progress')
        require(peak < 64 * app_products.MIB, 'Unbounded client memory')
        staged = stage.path / msi
        with staged.open('r+b') as stream:
            stream.seek(-1, os.SEEK_END)
            last = stream.read(1)
            stream.seek(-1, os.SEEK_END)
            stream.write(bytes([last[0] ^ 1]))
        rejected(recheck, 'staged MSI replaced before handoff')
        with staged.open('r+b') as stream:
            stream.seek(-1, os.SEEK_END)
            stream.write(last + b'x')
        rejected(recheck, 'staged MSI extended before handoff')
        os.truncate(staged, whole.msi_bytes)
        recheck()
        os.truncate(staged, whole.msi_bytes - 1)
        rejected(recheck, 'staged MSI shortened before handoff')
    finally:
        stage.cleanup()
    require(whole.binding == metadata.binding and not stage.path.exists(), 'Incomplete PG stage cleanup')
    local = SimpleNamespace(version=metadata.version, commit=metadata.source_commit,
                            payload_fingerprint=metadata.payload_fingerprint,
                            product_code=provenance['product_code'], upgrade_code=provenance['upgrade_code'])
    transport.calls.clear()
    client._discover(local.version, cancel, http, authenticate, installation=local, app=PG)
    require(len(transport.calls) == reads, 'Equal PG version downloaded payload bytes')
    statuses = status_probe(work, client, authenticate, local, (raw, signature), oversized, files)
    local.commit = '0' * 40
    rejected(lambda: client._discover(local.version, cancel, http, authenticate, installation=local, app=PG),
             'mismatched same-version installation')
    rejected(lambda: client._discover('0.6.65535', cancel, http, authenticate, app=PG), 'older PG release')
    rejected(lambda: verifier.verify_metadata(raw, signature, app=PG), 'test root in production')
    rejected(lambda: verifier._verify_metadata(raw, signature, {**trust, 'format': PE.trust}, app=PE), 'PG in PE')
    rejected(lambda: verify(raw, signature, {**files, msi: files[msi][:-1] + bytes([files[msi][-1] ^ 1])}),
             'tampered real MSI')
    for name, body in {'client-manifest.json': raw, 'client-signature.json': signature,
                       'client-public-test-trust.json': canonical(trust)}.items():
        (output / name).write_bytes(body)
    def download_offer(meta, links, stage, cancelled, *, progress, app):
        return client._download(meta, links, stage, cancelled, transport, verify_download, app=app, progress=progress)

    gate = {'manual_msi': True}
    if local_version != whole.version:
        gate = gate_probe(work / 'gate', output, metadata, assets, download_offer, capture=introduction,
                          installed=local_version)
    (output / 'native-gate.json').write_bytes(canonical(gate))
    return {'commit': whole.source_commit, 'version': whole.version, 'manual_from': None if legacy else app_products.PG_LAST,
            'candidate_bytes': total, 'automatic_update_limit': PG.update_bytes, 'peak_python_bytes': peak,
            'over_512_mib': total > 512 * app_products.MIB, 'statuses': statuses,
            'msi_bytes': whole.msi_bytes, 'msi_sha256': whole.msi_sha256, 'manifest_sha256': whole.binding,
            'positive': 'embedded PYZ client and verifier verified and staged real candidate bytes', 'same_version': 'metadata only',
            'rejected': ['foreign product', 'synthetic key in production', 'tampered MSI', 'replaced, extended or shortened staged MSI', 'local identity mismatch', 'older release']}


def helper_probe(build, work):
    image = build / 'dist' / PG.executable
    helper = image / '_internal' / PG.package / 'UpdateHelper.exe'
    components = strict_json((image / 'components.json').read_bytes())
    sha = digest(helper.read_bytes())
    require(sha == components['resources']['UpdateHelper.exe'], 'Unbound PG helper')
    product = release(version=components['version'], app=PG)
    driver = work / 'GameUpdateDiagnostic.exe'
    compiler = Path(os.environ['SystemRoot']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', '/platform:x64',
                    '/out:' + str(driver), str(Path(__file__).with_name('GameUpdateDiagnostic.cs'))], check=True)
    probe = subprocess.run([str(driver), str(helper), str(build / product['filename']), product['version'],
                            product['product_code'], product['upgrade_code']], check=True, capture_output=True,
                           encoding='utf-8', timeout=180)
    return {'sha256': sha, 'bytes': helper.stat().st_size, 'process_and_msi': probe.stdout.splitlines()}, driver


def legacy_helper(build, work):
    # The compatibility case uses the helper that actually shipped with 0.1.3.
    name = 'Picross-Spiel-0.1.3-windows-x64.msi'
    msi = work / name
    urllib.request.urlretrieve('https://github.com/venomenon328/picross/releases/download/pg-v0.1.3/' + name, msi)
    require(toolchain.sha256_file(msi) == 'd84d33d25264371512b9c58160f3a3bae7f23037054810a8688e12bb4b9a7927',
            'Wrong legacy MSI')
    source = work / 'legacy.wxs'
    extracted = work / 'legacy'
    subprocess.run([str(build / 'work/wix/dark.exe'), '-nologo', '-x', str(extracted),
                    '-o', str(source), str(msi)], check=True)
    files = ET.parse(source).findall('.//{*}File[@Name="UpdateHelper.exe"]')
    require(len(files) == 1, 'Ambiguous legacy helper')
    path = Path(files[0].attrib['Source']).resolve()
    require(path.is_relative_to(extracted.resolve()), 'Unexpected legacy member')
    return path


def restart_probe(build, work, driver, output, *, introduction):
    image = build / 'dist' / PG.executable
    helper = image / '_internal' / PG.package / 'UpdateHelper.exe'
    components = strict_json((image / 'components.json').read_bytes())
    state = work / 'pg-state'
    preferences = Preferences(state / '.updates')
    preferences.write(True)
    before = preferences.path.read_bytes()
    env = toolchain.isolated_environment(work, 'Windows')
    profile = work / 'appdata/Godot/app_userdata/picross · P1'
    save = profile / 'p1/saves/sentinel'
    save.parent.mkdir(parents=True)
    save.write_bytes(b'isolated PG save')
    settings = profile / 'isolated-settings.json'
    settings.write_bytes(b'isolated PG preferences')
    results = []
    modes = ['confirmed', 'identity', 'challenge', 'pid', 'window', 'missing']
    if introduction:
        modes.append('legacy')
    for index, mode in enumerate(modes):
        nonce = str(index) * 48
        stage = state / '.updates/update-staging' / nonce
        stage.mkdir(parents=True)
        adapted = stage / 'UpdateHelper.exe'
        shutil.copyfile(driver, adapted)
        atomic_json(state / '.updates/update-accepted.json', {'nonce': nonce})
        tested_helper = legacy_helper(build, work) if mode == 'legacy' else helper
        msi = release(version=components['version'], app=PG)['filename']
        files = [msi, msi + '.sha256', 'START.txt', 'delivery.json', 'inputs.json',
                 'manifest.json', 'manifest.sig.json', 'UpdateHelper.exe', 'active']
        atomic_json(state / '.updates/update-pending.json', {'format': 'picross-update-pending-v1',
                    'stage': nonce, 'nonce': nonce, 'version': components['version'], 'files': files})
        result = output / f'restart-{mode}.json'
        probe = subprocess.run(
            [str(adapted), '--restart', str(tested_helper), sys._base_executable, str(state), str(image), str(result), mode,
             components['commit'], components['version'], components['payload_fingerprint']],
            env=env, capture_output=True, encoding='utf-8', timeout=100)
        require(probe.returncode == 0, probe.stderr)
        deadline = time.monotonic() + 50
        while not result.is_file() and time.monotonic() < deadline:
            time.sleep(0.1)
        require(strict_json(result.read_bytes())['child_start_count'] == int(mode == 'legacy'),
                'Unexpected restart play count')
        if mode == 'legacy':
            results.append('pg-v0.1.3 UpdateHelper.exe SHA-256 ' + toolchain.sha256_file(tested_helper))
        results.append(probe.stdout.strip())
    require(save.read_bytes() == b'isolated PG save' and settings.read_bytes() == b'isolated PG preferences'
            and preferences.path.read_bytes() == before, 'Protected state changed')
    return results


def run(build, output, *, introduction=False):
    output.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='pg-update-', dir=output) as folder:
        work = Path(folder)
        candidate = client_probe(build, work, output, introduction)
        helper, driver = helper_probe(build, work)
        helper['restart'] = restart_probe(build, work, driver, output, introduction=introduction)
    value = {'client': candidate, 'helper': helper, 'limits': 'Actual MSI and helper methods. Isolated adapter supplies simulated post-MSI context; real PG IPC, child and window.'}
    (output / 'update-client-helper.json').write_bytes(canonical(value))
    print(canonical(value).decode(), end='')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--introduction', action='store_true')
    args = parser.parse_args()
    run(args.build.resolve(), args.output.resolve(), introduction=args.introduction)


if __name__ == '__main__':
    main()
