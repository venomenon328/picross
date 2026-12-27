"""Dispatch-only TLS test entry for a disposable copy of an inspected onedir image."""
import hashlib
import inspect
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PyInstaller.archive.readers import CArchiveReader
from PyInstaller.archive.writers import CArchiveWriter

from tools.app_products import PE, PG, PW
from tools.update_tls_probe import laboratory, loopback


def probe():
    import socket
    import ssl
    import sys
    import threading
    import time
    import urllib.error
    from tools.app_products import PE, PG, PW
    from tools.production_workspace import update_client as client

    _, key, port, anchor, stale, expected = sys.argv
    app = {'pg': PG, 'pe': PE, 'pw': PW}[key]
    if not sys.frozen or sys.platform != 'win32':
        raise RuntimeError('Expected checked Windows frozen runtime')
    if not all(module.__file__.startswith(sys._MEIPASS + '\\') for module in (client, ssl)):
        raise RuntimeError('Client and SSL must resolve inside candidate')
    stores = []

    def synthetic(name):
        stores.append(name)
        return [(bytes.fromhex(anchor if name == 'ROOT' else stale), 'x509_asn', True)]

    connect = socket.create_connection

    def local(address, *args, **kwargs):
        if address != ('api.github.com', 443):
            raise ValueError('Unexpected destination')
        return connect(('127.0.0.1', int(port)), *args, **kwargs)

    ssl.enum_certificates = synthetic
    socket.create_connection = local
    url = client.repository_url(app) + '/releases?page=1'
    if app == PW:
        from tools.puzzle_production import github_rest
        github_rest._workspace_token = 'synthetic-only'
    transport = client.Transport(app=app, use_workspace_token=True)
    try:
        body = transport.read(url, 20, threading.Event(), time.monotonic() + 8)
    except urllib.error.URLError as error:
        if app == PW or not client.certificate_error(error):
            raise
        outcome = 'certificate'
    except ValueError as error:
        if app != PW or not isinstance(error, github_rest.Failure) or error.kind != 'certificate':
            raise
        outcome = 'certificate'
    else:
        if body != b'[]':
            raise ValueError('Wrong response')
        outcome = 'verified'
    if set(stores) != {'ROOT'} or outcome != expected:
        raise ValueError('Unexpected trust source or handshake')
    with open('result.txt', 'x', encoding='utf8') as report:
        report.write(outcome + ' ' + ssl.OPENSSL_VERSION)


def adapter(executable, work):
    """Keep the original bootloader, runtime hooks, PYZ, interpreter and DLLs.
    Swap only the GUI entry script in a private copy. No product test switch.
    """
    source = CArchiveReader(str(executable))
    script = work / 'probe.py'
    script.write_text(inspect.getsource(probe) + '\nprobe()\n', encoding='utf8')
    entries = [(option, None, False, 'o') for option in source.options]
    for name, (_, _, _, compressed, kind) in source.toc.items():
        entries.append((name, str(script) if name == 'desktop_entry' else None, compressed, kind))
    if 'desktop_entry' not in source.toc:
        raise ValueError('Missing frozen entry')

    class CandidateArchive(CArchiveWriter):
        def _write_entry(self, fp, entry):
            name, path, compressed, kind = entry
            if path or kind == 'o':
                return super()._write_entry(fp, entry)
            return self._write_blob(fp, source.extract(name), name, kind, compress=compressed)

    archive = work / 'adapter.pkg'
    CandidateArchive(archive, entries, f'python{sys.version_info.major}{sys.version_info.minor}.dll')
    target = work / 'probe.exe'
    target.write_bytes(executable.read_bytes()[:source._start_offset] + archive.read_bytes())
    copy = CArchiveReader(str(target))
    if copy.extract('PYZ.pyz') != source.extract('PYZ.pyz'):
        raise ValueError('Frozen module bytes changed')
    shutil.copytree(executable.parent / '_internal', work / '_internal')
    return target


def main():
    key, build, output = sys.argv[1:]
    app = {'pg': PG, 'pe': PE, 'pw': PW}[key]
    image = Path(build) / 'dist' / app.executable
    executable = image / (app.executable + '.exe')
    commit = json.loads((image / 'components.json').read_bytes())['commit']
    if commit != os.environ['GITHUB_SHA']:
        raise ValueError('Unexpected source')
    report = dict(app=key, commit=commit, run=os.environ['GITHUB_RUN_ID'], attempt=os.environ['GITHUB_RUN_ATTEMPT'],
                  windows=sys.getwindowsversion()[:3], exe_sha256=hashlib.sha256(executable.read_bytes()).hexdigest(),
                  scenarios={})
    with tempfile.TemporaryDirectory() as name, laboratory() as ((root, other, stale, _), servers):
        work = Path(name)
        target = adapter(executable, work)
        for case, server in servers.items():
            expected = 'verified' if case == 'valid' else 'certificate'
            anchor = other if case == 'unknown' else root
            with loopback(server) as (address, result):
                completed = subprocess.run([target, key, str(address[1]), anchor.hex(), stale.hex(), expected],
                                           cwd=work, timeout=30)
                if completed.returncode:
                    raise RuntimeError('Frozen update transport failed: ' + case)
                request = result.result()
            marker = work / 'result.txt'
            outcome = marker.read_text(encoding='utf8')
            marker.unlink()
            if not outcome.startswith(expected + ' ') or bool(request) != (case == 'valid'):
                raise ValueError('Unexpected handshake: ' + case)
            if request and (b'Authorization: Bearer synthetic-only' in request) != (app == PW):
                raise ValueError('Unexpected authentication')
            report['scenarios'][case] = outcome
    print(json.dumps(report))
    Path(output).write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
