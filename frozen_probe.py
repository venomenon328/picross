"""ISO-C-T03. Runs outside the committed product tree."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name('probe_source.py')))['verify']()

import argparse
from copy import deepcopy
from unittest.mock import patch
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile

from PyInstaller.archive.readers import ZlibArchiveReader
from tools.app_products import PE, PW
from tools.production_workspace.instance import StateLock, control
from tools.production_workspace.smoke_windows import wait_for
from tools.production_workspace.payload import canonical
from tools.puzzle_production import current_authoring as current
from tools import work_refs
from tools.test_production_inbox import InboxTests
from tests.puzzle_production.current_fixtures import checkout
from tests.puzzle_production.test_current_authoring import git, commit
from tests.puzzle_production.catalog_fixtures import registered
from tools.puzzle_production import editor_change as edit


def child_env(root):
    env = {name: value for name, value in os.environ.items()
           if name.upper() not in ('GH_TOKEN', 'GITHUB_TOKEN', 'PW_ASSET_TOKEN', 'PYTHONPATH', 'PYTHONHOME')}
    env['TEMP'] = env['TMP'] = env['LOCALAPPDATA'] = str(root)
    return env


def exe_for(build, app):
    return build / 'dist' / app.executable / (app.executable + '.exe')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pw_inbox(build):
    fixture = InboxTests()
    fixture.setUp()
    try:
        root = checkout(fixture.root / 'data')
        git(root, 'init', '-q', '-b', 'main')
        git(root, 'config', 'user.email', 'synthetic@example.invalid')
        git(root, 'config', 'user.name', 'Synthetic')
        main = commit(root, 'Synthetic PW data')
        refs = git(root, 'show-ref')
        state = fixture.inbox.root
        (state / 'config.json').write_bytes(canonical({
            'format': 'picross-production-workspace-config-v1', 'repository': str(root),
            'remote': None, 'refs': ['main']}))
        fixture.order['source']['main_commit'] = main
        fixture.value['source']['main_commit'] = main
        record = fixture.value['request']['record']
        empty = dict(deepcopy(record), state='brief_ready', assets=[], source_commit=main)
        with patch.object(work_refs, 'EXTERNAL_NEW_JOBS', True):
            first = current.new_draft(empty)
        first.update(state=record['state'], assets=record['assets'])
        fixture.value['request']['record'] = first
        fixture.inbox.save()
        fixture.deliver()
        original = fixture.folder / fixture.filename
        original.write_bytes(fixture.png)
        manifest = fixture.folder / fixture.manifest
        lock = StateLock(state)
        exe = exe_for(build, PW)
        with subprocess.Popen([str(exe), '--state', str(state), '--headless', '--no-browser', '--port', '0'],
                              cwd=fixture.root, env=child_env(fixture.root), stderr=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW) as child:
            def ready():
                if child.poll() is not None:
                    detail = child.stderr.read().decode('utf-8', errors='replace').strip()
                    raise RuntimeError(f'PW exited {child.returncode}: {detail}')
                if lock.metadata.exists():
                    metadata = lock.read()
                    try:
                        if control(metadata, 'identify')['state'] == 'ready':
                            return metadata
                    except (OSError, ValueError):
                        pass
                return None

            metadata = None
            try:
                metadata = wait_for(ready)
                def paused():
                    order = json.loads((state / 'inbox-v1.json').read_bytes())['orders'][first['puzzle_id']]
                    return order if order.get('paused') else None
                order = wait_for(paused)
                if 'No publisher credential in GH_TOKEN or GITHUB_TOKEN' not in order['status']:
                    raise RuntimeError('Unexpected frozen Inbox result: ' + order['status'])
                stage = fixture.inbox.stage(order)
                if (stage / fixture.filename).read_bytes() != original.read_bytes():
                    raise RuntimeError('Frozen Inbox staged different original bytes')
                if (stage / fixture.manifest).read_bytes() != manifest.read_bytes():
                    raise RuntimeError('Frozen Inbox staged different manifest bytes')
                if git(root, 'show-ref') != refs or order.get('result') or (state / 'import-writer/picross-production').exists():
                    raise RuntimeError('Rejected frozen delivery changed the source/started an external writer')
                return {'exe_sha256': sha(exe), 'draft': first['format'], 'origin': first['asset_origin'],
                        'manifest_sha256': sha(manifest), 'original_sha256': sha(original),
                        'original_bytes': original.stat().st_size, 'retained_inputs': True,
                        'status': order['status'], 'source_refs_unchanged': True}
            finally:
                if child.poll() is None:
                    if metadata is not None:
                        control(metadata, 'stop')
                        if child.wait(timeout=30):
                            raise RuntimeError('PW regular stop failed')
                    else:
                        child.kill()
                        child.wait(timeout=10)
    finally:
        fixture.doCleanups()


def pe_read(build, home):
    with tempfile.TemporaryDirectory(prefix='pe-', dir=home) as name:
        root = Path(name)
        registered(root / 'fixture', stem='peapp', save_slot='peapp')
        data = root / 'fixture/base'
        work = root / 'requests'
        work.mkdir()
        identifier = json.loads((data / 'game/data/registry.json').read_bytes())['entries'][0]['id']
        index = {name: (data / name).read_bytes() for name in edit.INDEXES}
        before = {p.relative_to(data).as_posix(): sha(p) for p in data.rglob('*') if p.is_file()}
        exe = exe_for(build, PE)
        with subprocess.Popen([str(exe), '--session', str(work)], stdin=subprocess.PIPE, cwd=root,
                              env=child_env(root), creationflags=subprocess.CREATE_NO_WINDOW) as child:
            try:
                job = {'root': str(data), 'work': str(work), 'action': 'detail',
                       'body': {'id': identifier, 'snapshot': edit.token(index)}}
                (work / 'job.json').write_bytes(canonical(job))
                child.stdin.write((str(work / 'job.json') + '\n').encode())
                child.stdin.flush()
                def result():
                    if child.poll() is not None:
                        raise RuntimeError(f'PE worker exited {child.returncode}')
                    path = work / 'result.json'
                    return json.loads(path.read_bytes()) if path.exists() else None
                response = wait_for(result, 90)
                if response['error'] or response['result']['raster']['revision'] != 1:
                    raise RuntimeError('Frozen PE detail failed: ' + str(response['error']))
                after = {p.relative_to(data).as_posix(): sha(p) for p in data.rglob('*') if p.is_file()}
                if before != after:
                    raise RuntimeError('A read changed PE data')
                return {'exe_sha256': sha(exe), 'action': 'detail', 'synthetic_id': identifier,
                        'raster_revision': 1, 'data_unchanged': True}
            finally:
                if child.poll() is None:
                    child.stdin.write(b'stop\n')
                    child.stdin.flush()
                    child.stdin.close()
                    try:
                        if child.wait(timeout=30):
                            raise RuntimeError('PE regular stop failed')
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait(timeout=10)
                        raise


def assets(build, app, output, head):
    delivery = json.loads((build / 'delivery.json').read_bytes())
    inputs = json.loads((build / 'inputs.json').read_bytes())
    if delivery['commit'] != head or delivery['payload_fingerprint'] != inputs['sha256']:
        raise RuntimeError(f'{app.key} build input is not bound to the reviewed Head')
    for src, name in [('inputs.json', 'inputs'), ('input-audit.json', 'analysis'), ('delivery.json', 'delivery')]:
        shutil.copyfile(build / src, output / f'{app.key}-{name}.json')
    pyz = build / 'work/pyinstaller' / app.executable / 'PYZ-00.pyz'
    names = sorted(ZlibArchiveReader(str(pyz)).toc)
    if 'tools.work_refs' not in names or any(name.startswith('tests.') or name in ('tools.isolation_b_probe', 'concurrency', 'fullcheckout', 'faults', 'service_probe', 'frozen_probe') for name in names):
        raise RuntimeError(f'Unexpected actual archive inventory for {app.key}')
    writers = {'tools.production_workspace.inbox_writer', 'tools.production_workspace.final_writer', 'tools.work_publish'}
    writers.update({'tools.production_git_workspace', 'tools.production_recovery', 'tools.production_remote_pr',
                    'tools.production_worktree_publish', 'tools.production_final_prepare'})
    shared = {'tools.puzzle_production.authoring_builder', 'tools.puzzle_production.current_authoring',
              'tools.puzzle_production.writer_wait'}
    if not shared <= set(names):
        raise RuntimeError(f'Missing shared job writer modules for {app.key}: {shared-set(names)}')
    if (app == PW and not writers <= set(names)) or (app == PE and writers & set(names)):
        raise RuntimeError(f'Frozen writer inventory differs for {app.key}')
    (output / f'{app.key}-imports.json').write_bytes(canonical({'head': head, 'modules': names}))
    return {'payload_fingerprint': inputs['sha256'], 'exe_sha256': delivery['exe_sha256'], 'frozen_modules': len(names)}


def main():
    parser = argparse.ArgumentParser()
    for arg in ('pw', 'pe', 'artifact', 'scratch'):
        parser.add_argument('--' + arg, required=True, type=Path)
    parser.add_argument('--head', required=True)
    args = parser.parse_args()
    if sys.platform != 'win32' or subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() != args.head:
        raise RuntimeError('ISO-C-T03 requires Windows at the exact product Head')
    args.artifact.mkdir(exist_ok=True)
    os.environ['TEMP'] = os.environ['TMP'] = str(args.scratch)
    args.scratch.mkdir(exist_ok=True)
    pw = assets(args.pw, PW, args.artifact, args.head)
    pe = assets(args.pe, PE, args.artifact, args.head)
    report = {'scenario': 'ISO-C-T03', 'head': args.head, 'windows': platform.platform(),
              'python': platform.python_version(), 'pw': {**pw, **pw_inbox(args.pw)},
              'pe': {**pe, **pe_read(args.pe, args.scratch)}}
    (args.artifact / 'T03.json').write_bytes(canonical(report))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
