"""REFACTOR-0 RF0-D (#1018): repeatable performance baseline for game and PW.

Each run uses fresh, isolated user data. Real saves, the real PW state and the
global Godot user dir are never touched. The JSON result holds the median of
each metric over ``--runs`` runs plus the environment.

    python tools/refactor_bench.py game --godot <Godot console exe> [--headless]
    python tools/refactor_bench.py pw          # Pillow required (synthetic fixture)
    python tools/refactor_bench.py all --godot ... --out result.json

The script is a temporary program aid. It is removed when the refactoring
program ends.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import http.client
import io
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent

BENCH_SCRIPT = 'res://tests/refactor_bench.gd'


@contextmanager
def isolated_env():
    """Fresh user-data roots for Godot (Windows + XDG) and TEMP, removed afterwards."""
    with tempfile.TemporaryDirectory(prefix='picross-refactor-bench-') as tmp:
        base = Path(tmp).resolve()  # long path; Windows 8.3 names fail path checks
        env = dict(os.environ)
        for key in ('APPDATA', 'LOCALAPPDATA', 'XDG_DATA_HOME', 'XDG_CONFIG_HOME',
                    'XDG_CACHE_HOME', 'saves', 'temp'):
            (base / key.lower()).mkdir()
        env.update({k: str(base / k.lower()) for k in
                    ('APPDATA', 'LOCALAPPDATA', 'XDG_DATA_HOME', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME')})
        env['TEMP'] = env['TMP'] = env['TMPDIR'] = str(base / 'temp')
        env['REFACTOR_BENCH_SAVES'] = str(base / 'saves')
        yield base, env


def flatten(value, prefix=''):
    out = {}
    for key, item in value.items():
        name = f'{prefix}{key}'
        if isinstance(item, dict):
            out.update(flatten(item, name + '.'))
        else:
            out[name] = item
    return out


def summarize(runs: list[dict]) -> dict:
    numbers, facts = {}, {}
    for key in dict.fromkeys(k for r in runs for k in r):
        values = [r[key] for r in runs if key in r]
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values):
            numbers[key] = {'median': round(statistics.median(values), 3), 'n': len(values),
                            'min': round(min(values), 3), 'max': round(max(values), 3)}
        else:
            facts[key] = values if len(set(map(str, values))) > 1 else values[0]
    return {'metrics': numbers, 'facts': facts, 'runs': len(runs)}


def project_copy(target: Path) -> Path:
    """Copy the working-tree game project (tracked + untracked, not ignored).

    Godot's import rewrites ``.import`` files and adds ``.uid`` files, so the
    benchmark never imports or runs inside the checkout itself.
    """
    listed = subprocess.run(['git', 'ls-files', '-z', '-co', '--exclude-standard', 'game'],
                            cwd=ROOT, check=True, capture_output=True).stdout.decode('utf-8')
    for rel in filter(None, listed.split('\0')):
        source = ROOT / rel
        if source.is_file():
            dest = target / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)
    return target / 'game'


def godot_import(godot: Path, project: Path, env: dict) -> None:
    subprocess.run([str(godot), '--headless', '--path', str(project), '--import'], env=env,
                   check=True, capture_output=True, timeout=900)


def bench_game(godot: Path, runs: int, headless: bool) -> dict:
    with tempfile.TemporaryDirectory(prefix='picross-refactor-game-') as tmp:
        project = project_copy(Path(tmp).resolve())
        with isolated_env() as (_base, env):
            godot_import(godot, project, env)
        return _bench_game(godot, project, runs, headless)


def _bench_game(godot: Path, project: Path, runs: int, headless: bool) -> dict:
    results = []
    for _ in range(runs):
        with isolated_env() as (base, env):
            out = base / 'bench.json'
            cmd = [str(godot), *(['--headless'] if headless else []), '--path', str(project),
                   '--script', BENCH_SCRIPT, '--', '--bench-out', str(out)]
            start = time.perf_counter()
            done = subprocess.run(cmd, env=env, capture_output=True, text=True,
                                  encoding='utf-8', errors='replace', timeout=600)
            wall = (time.perf_counter() - start) * 1000
            if done.returncode != 0 or not out.exists():
                raise RuntimeError(f'game bench failed ({done.returncode}):\n{done.stdout[-2000:]}\n{done.stderr[-2000:]}')
            row = flatten(json.loads(out.read_text(encoding='utf-8')))
            row['process_wall_ms'] = wall
            results.append(row)
    return summarize(results)


def wait_for(check, timeout=60.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = check()
        if value:
            return value
        time.sleep(0.02)
    raise RuntimeError('PW bench: state not reached in time')


def bench_pw(runs: int) -> dict:
    sys.path.insert(0, str(ROOT))
    # The in-process fixture builder rejects Windows 8.3 short TEMP paths (see #1018).
    tempfile.tempdir = str(Path(tempfile.gettempdir()).resolve())
    from tools.production_workspace.instance import StateLock, control
    from tools.production_workspace.repository import configure
    from tools.production_workspace.sources import git
    from tools.test_production_workspace import commit, current_fixture

    results = []
    with tempfile.TemporaryDirectory(prefix='picross-refactor-pw-') as seed_tmp:
        # One snapshot of the real HEAD tree (current catalog) plus one synthetic
        # 0.8 job. Each run clones it, so every run starts from the same data.
        seed = Path(seed_tmp).resolve() / 'seed'
        seed.mkdir()
        archive = subprocess.run(['git', 'archive', '--format=tar', 'HEAD'], cwd=ROOT,
                                 check=True, capture_output=True).stdout
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(seed, filter='data')
        git(seed, 'init', '-q', '-b', 'main')
        current_fixture(seed, Path(seed_tmp).resolve() / 'source')
        git(seed, 'add', '-f', 'content/authoring')  # the real .gitignore hides fixture revisions
        commit(seed)
        # Behave like GitHub for the PW's partial (blob:none) fetches and object reads.
        git(seed, 'config', 'uploadpack.allowFilter', 'true')
        git(seed, 'config', 'uploadpack.allowAnySHA1InWant', 'true')
        git(seed, 'repack', '-a', '-d', '-q', timeout=300)
        for _ in range(runs):
            results.append(_pw_run(seed, StateLock, control, configure, git))
    return summarize(results)


def _pw_run(seed: Path, StateLock, control, configure, git) -> dict:
    with isolated_env() as (base, env):
        repo = base / 'repo'
        git(base, 'clone', '-q', '--local', str(seed), str(repo))
        # The clone is the PW remote. Like GitHub it must serve the PW's blob:none
        # fetches; a local clone does not inherit these settings from the seed.
        git(repo, 'config', 'uploadpack.allowFilter', 'true')
        git(repo, 'config', 'uploadpack.allowAnySHA1InWant', 'true')
        state = base / 'state'
        configure(repo, state, refs=['main'])
        # Remote binding as in the PW Windows smoke. The PW fills its private
        # cache itself, so jobs_sync_ms is a cold first sync from a local remote.
        config = json.loads((state / 'config.json').read_bytes())
        config['remote'] = str(repo)
        (state / 'config.json').write_text(json.dumps(config))
        env.pop('PYTHONPATH', None)
        row: dict[str, float] = {}

        start = time.perf_counter()
        proc = subprocess.Popen([sys.executable, '-m', 'tools.production_workspace', '--headless',
                                 '--no-browser', '--state', str(state)], cwd=ROOT, env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            def ready():
                lock = StateLock(state)
                if not lock.metadata.exists():
                    return None
                meta = lock.read()
                try:
                    return meta if control(meta, 'identify')['state'] == 'ready' else None
                except (ConnectionError, TimeoutError, ValueError, OSError):
                    return None
            identity = wait_for(ready)
            row['ready_ms'] = (time.perf_counter() - start) * 1000
            session = control(identity, 'open')['browser_url'].split('#', 1)[1]

            def get(path):
                c = http.client.HTTPConnection('127.0.0.1', identity['port'], timeout=30)
                c.request('GET', path, headers={'X-Workspace-Session': session})
                response = c.getresponse()
                raw = response.read()
                c.close()
                if response.status != 200:
                    raise RuntimeError(f'PW bench: {path} -> {response.status}')
                return raw

            t = time.perf_counter()
            def synced():
                value = json.loads(get('/api/jobs'))
                return value if value['update']['state'] in ('done', 'error') else None
            listed = wait_for(synced, timeout=600)
            row['jobs_sync_ms'] = (time.perf_counter() - t) * 1000
            # A failed first sync is a PW result, not a bench error (see #1018).
            row['sync_ok'] = int(listed['update']['state'] == 'done' and bool(listed['jobs']))
            if not row['sync_ok']:
                row['sync_error'] = listed['update'].get('error') or listed.get('errors')
            else:
                jid = listed['jobs'][0]['id']
                t = time.perf_counter()
                for _ in range(20):
                    get('/api/jobs')
                row['jobs_cached_ms'] = (time.perf_counter() - t) * 1000 / 20
                t = time.perf_counter()
                detail = json.loads(get('/api/jobs/' + jid))
                row['job_detail_ms'] = (time.perf_counter() - t) * 1000
                t = time.perf_counter()
                for asset in detail['assets']:
                    get('/api/jobs/' + jid + '/assets/' + asset['id'])
                row['job_assets_ms'] = (time.perf_counter() - t) * 1000
                row['job_assets'] = len(detail['assets'])
            t = time.perf_counter()
            control(identity, 'stop')
            proc.wait(timeout=30)
            row['stop_ms'] = (time.perf_counter() - t) * 1000
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        return row


def bench_imports(runs: int) -> dict:
    results = []
    for _ in range(runs):
        row = {}
        for name, module in (('pw_server', 'tools.production_workspace.server'),
                             ('puzzle_production', 'tools.puzzle_production.authoring_workflow')):
            start = time.perf_counter()
            subprocess.run([sys.executable, '-c', f'import {module}'], cwd=ROOT, check=True)
            row[f'import_{name}_ms'] = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        subprocess.run([sys.executable, '-c', 'pass'], check=True)
        row['python_baseline_ms'] = (time.perf_counter() - start) * 1000
        results.append(row)
    return summarize(results)


def environment(godot: Path | None) -> dict:
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT,
                                capture_output=True, text=True).stdout.strip())
    info = {'commit': head, 'dirty': dirty, 'os': platform.platform(), 'machine': platform.machine(),
            'cpu': platform.processor(), 'cpus': os.cpu_count(), 'python': platform.python_version(),
            'date': time.strftime('%Y-%m-%dT%H:%M:%S%z')}
    if godot:
        info['godot'] = subprocess.run([str(godot), '--version'], capture_output=True, text=True).stdout.strip()
    return info


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('target', choices=('game', 'pw', 'all'))
    ap.add_argument('--godot', type=Path, help='Godot 4.7.2 console executable')
    ap.add_argument('--headless', action='store_true', help='Godot without window (CI)')
    ap.add_argument('--runs', type=int, default=5)
    ap.add_argument('--out', type=Path)
    args = ap.parse_args(argv)
    if args.target in ('game', 'all') and not args.godot:
        ap.error('--godot is required for the game benchmark')
    result = {'format': 'picross-refactor-bench-v1', 'environment': environment(args.godot),
              'headless': args.headless}
    if args.target in ('game', 'all'):
        result['game'] = bench_game(args.godot, args.runs, args.headless)
    if args.target in ('pw', 'all'):
        result['python_imports'] = bench_imports(args.runs)
        result['pw'] = bench_pw(args.runs)
    text = json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True) + '\n'
    if args.out:
        args.out.write_text(text, encoding='utf-8', newline='\n')
    print(text)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
