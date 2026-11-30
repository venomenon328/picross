"""One-time Windows proof for REC-A-T03. Run in the pinned product checkout."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

root = Path(os.environ['RECOVERY_SOURCE']).resolve()
out = Path(os.environ['RECOVERY_OUTPUT']).resolve()
kind = sys.argv[1]
module, version = {'pw': ('production_workspace', '0.1.1'), 'pe': ('puzzle_editor', '0.2.1')}[kind]
sys.path.insert(0, str(root))
from tools.app_products import PW, PE
from tools.production_workspace import payload, release_channel

app = PW if kind == 'pw' else PE
commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
assert commit == os.environ['RECOVERY_COMMIT']
out.mkdir(parents=True, exist_ok=True)
build = out / (kind + '-build')
inspection = out / (kind + '-inspection')
review = out / (kind + '-diagnostic')
originals = out / ('originals-' + kind)
originals.mkdir()

with (originals / 'windows.log').open('wb') as log:
    def line(value):
        log.write((str(value) + '\n').encode())
        log.flush()

    def run(name, *args):
        command = [sys.executable, '-B', '-m', 'tools.' + name, *map(str, args)]
        line(subprocess.list2cmdline(command))
        subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT, check=True)

    line(f'{platform.platform()} {sys.version} {kind} {commit}')
    run(module+'.build_installer', '--output', build, '--version', version)
    run(module+'.verify_installer', '--build', build, '--output', inspection, '--expected-commit', commit,
        '--version', version, '--compare-build')
    # A local, non-publishing candidate. The same sealer verifies all manifest and MSI bytes.
    inputs = payload.fingerprint(root, app=app)
    base = '88394e5bb37a6ebfa8befa4bde3b71a6aa5c3daa'
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root)
    if subprocess.run(['git', 'cat-file', '-e', base+'^{commit}'],cwd=root,stderr=subprocess.DEVNULL).returncode:
        git('fetch','--no-tags','--depth=1','origin',base)
    touched = set(git('diff','--name-only',base,commit).decode().splitlines())
    frozen = set(json.loads((build/'input-audit.json').read_bytes())['repository_inputs'])
    dependency = dict(base=base, head=commit, fingerprint=inputs['sha256'], changed_inputs=[
        {**r,'observed_in_analysis':r['file'] in frozen} for r in inputs['files'] if r['file'] in touched])
    (originals/'changed-inputs.json').write_text(json.dumps(dependency,indent=2),encoding='utf-8')
    release_channel.seal(build, inspection/'result.json', dict(source_commit=commit, version=version,
                         payload_fingerprint=inputs['sha256']), app=app)
    if kind == 'pw':
        run(module+'.smoke_windows', '--method-build', build, '--inspection', inspection, '--output', review)
    else:
        run(module+'.diagnostic', '--build', build, '--output', review)
    for path, dest in [(build/'inputs.json','inputs.json'),(build/'input-audit.json','input-audit.json'),
                       (build/'delivery.json','delivery.json'),(inspection/'result.json','inspection.json')]:
        shutil.copyfile(path, originals/dest)
    for path in review.glob('*.json'):
        shutil.copyfile(path, originals/('diagnostic-' + path.name))
    assert list(originals.glob('diagnostic-*.json'))
    line('All selected diagnostic boundaries passed.')
for p in sorted(originals.iterdir()):
    print(p.name, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
