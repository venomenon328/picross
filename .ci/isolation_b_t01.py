"""One-time Windows proof for ISO-B-PROBE-R01. Remove after the independent review."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PyInstaller.archive.readers import ZlibArchiveReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.app_products import PW, PE


def frozen_workspace(image, work, head):
    from tools.production_workspace.repository import configure
    from tools.production_workspace.smoke_windows import frozen_reader, raster_fixture, stage_writer_probe, wait_for
    repo, state = work / 'data', work / 'state'
    data, _, cases = raster_fixture(repo, work, authoring=True)
    configure(repo, state, refs=['main'])
    stage_writer_probe(state, work / 'inbox', data)
    with frozen_reader(image, state, work, head) as (listing, request):
        assert listing['update']['state'] == 'done' and {job['puzzle_id'] for job in listing['jobs']} == set(cases)
        def stopped():
            status, value = request('/api/inbox/status')
            assert status == 200
            order, = value['orders']
            return order['status'] if order['status'].startswith('Writer unterbrochen (') else None
        reason = wait_for(stopped)
        assert reason.startswith('Writer unterbrochen (Missing or invalid publisher credential)')
        status, final = request('/api/final/status')
        assert status == 200 and not final
    return dict(build=head, local_jobs=sorted(cases), inbox=reason, final=final, stopped=True)


def main():
    head = os.environ['PROBE_HEAD']
    assert sys.platform == 'win32' and subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() == head
    review = Path(os.environ['RUNNER_TEMP']) / 'probe-review'
    review.mkdir()
    tests = ['tools.test_work_publish.WorkPublicationTests.test_isolation_probe_confirmed_plan_and_lost_release_response',
             'tools.test_work_publish.WorkPublicationTests.test_disabled_first_external_publication_stops_before_mutation',
             'tests.puzzle_production.test_current_authoring.CurrentAuthoringTests.test_reserved_probe_requires_confirmed_builder_input',
             'tools.test_production_final.FinalTests.test_pr_scope_and_ci_gate']
    with tempfile.TemporaryDirectory(dir=review.parent) as tmp:
        env = dict(os.environ, TEMP=tmp, TMP=tmp)
        # Reproduce the local operator process, using only private fixture Git/HTTP endpoints.
        for key in ('GITHUB_ACTIONS', 'GH_TOKEN', 'GITHUB_TOKEN', 'PW_ASSET_TOKEN'):
            env.pop(key, None)
        def run(name, args):
            with (review / (name + '.log')).open('wb') as log:
                result = subprocess.run(args, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
            if result.returncode:
                print((review / (name + '.log')).read_text(encoding='utf8', errors='replace'))
                result.check_returncode()

        run('transport', [sys.executable, '-m', 'unittest', '-v', *tests])
        for app in (PW, PE):
            key = app.key.lower()
            build = Path(tmp) / key
            run(key + '-build', [sys.executable, '-m', app.package.replace('/', '.') + '.build_windows',
                                 '--output', str(build)])
            image = build / 'dist' / app.executable
            run(key + '-start', [str(image / (app.executable + '.exe')), '--catalog-svg-self-test'])
            if app == PW:
                workspace = frozen_workspace(image, Path(tmp), head)
                (review / 'pw-reader.json').write_text(json.dumps(workspace, indent=2) + '\n', encoding='utf8')
            else:
                from tools.isolation_b_probe import PIXELS
                work = Path(tmp) / 'pe-worker'
                work.mkdir()
                (work / 'probe.png').write_bytes(PIXELS)
                request = dict(root=str(work), work=str(work), action='validate_upload',
                               body=dict(file='probe.png', kind='reveal'))
                job = work / 'job.json'
                job.write_text(json.dumps(request), encoding='utf8')
                run('pe-worker', [str(image / (app.executable + '.exe')), '--worker', str(job)])
                response = json.loads((work / 'result.json').read_bytes())
                assert response['error'] is None and response['result']['sha256'] == sha256(PIXELS).hexdigest()
                assert response['result']['width'] == response['result']['height'] == 8
                (review / 'pe-worker.json').write_text(json.dumps(response['result'], indent=2) + '\n', encoding='utf8')
            modules = sorted(name for name in ZlibArchiveReader(str(build / 'work' / 'pyinstaller' /
                             app.executable / 'PYZ-00.pyz')).toc if name.startswith('tools.'))
            inputs = json.loads((build / 'inputs.json').read_bytes())
            delivery = json.loads((build / 'delivery.json').read_bytes())
            assert delivery['commit'] == head and delivery['payload_fingerprint'] == inputs['sha256']
            paths = {r['file'] for r in inputs['files']}
            assert {'tools/work_refs.py', 'tools/puzzle_production/current_authoring.py'} <= paths
            assert 'tools/isolation_b_probe.py' not in paths and 'tools.isolation_b_probe' not in modules
            assert not any(name.startswith('tools.test_') for name in modules)
            if app == PW:
                assert {'tools.work_refs', 'tools.work_publish', 'tools.puzzle_production.current_authoring',
                        'tools.production_workspace.inbox_writer', 'tools.production_workspace.final_writer'} <= set(modules)
            for name in ('delivery', 'inputs', 'input-audit'):
                shutil.copyfile(build / (name + '.json'), review / (key + '-' + name + '.json'))
            (review / (key + '-modules.json')).write_text(json.dumps(modules, indent=2) + '\n', encoding='utf8')
    expires = (datetime.now(timezone.utc) + timedelta(days=6)).date().isoformat()
    report = dict(head=head, reviewer='ISO-B-PROBE-R01', expires=expires, tests=tests,
                  frozen_start='PW and PE --catalog-svg-self-test exit 0', files=[])
    for path in sorted(review.iterdir()):
        raw = path.read_bytes()
        report['files'].append(dict(name=path.name, bytes=len(raw), sha256=sha256(raw).hexdigest()))
    manifest = review / 't01.json'
    manifest.write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    print(manifest.read_text())
    print(manifest.name, manifest.stat().st_size, sha256(manifest.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
