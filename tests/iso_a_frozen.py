"""Windows-only ISO-A-T03, run on the committed PW and PE images through R01."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
import tempfile

from PyInstaller.archive.readers import ZlibArchiveReader
from tools.app_products import PW, PE
from tools.production_workspace import smoke_windows as smoke
from tools.production_workspace.payload import fingerprint
from tools.puzzle_editor.diagnostic import frozen as pe_probe


def inventories(build, app, output, commit):
    image = build / 'dist' / app.executable
    inputs = json.loads((build / 'inputs.json').read_bytes())
    audit = json.loads((build / 'input-audit.json').read_bytes())
    components = json.loads((image / 'components.json').read_bytes())
    assert inputs == fingerprint(Path.cwd(), app=app)
    assert components['commit'] == commit and components['payload_fingerprint'] == audit['fingerprint'] == inputs['sha256']
    modules = sorted(ZlibArchiveReader(str(build / 'work' / 'pyinstaller' / app.executable / 'PYZ-00.pyz')).toc)
    assert 'tools.work_refs' in modules and 'tools/work_refs.py' in audit['repository_inputs']
    assert all(not name.startswith(('tests.', 'tools.test_')) for name in modules)
    inventory = {p.relative_to(image).as_posix(): sha256(p.read_bytes()).hexdigest() for p in image.rglob('*') if p.is_file()}
    assert not any('iso_a_probe' in name for name in inventory)
    for name in ('inputs.json', 'input-audit.json'):
        shutil.copyfile(build / name, output / (app.key + '-' + name))
    (output / (app.key + '-image.json')).write_text(json.dumps(dict(commit=commit, modules=modules, files=inventory),
                                                            indent=2), encoding='utf-8')
    return image


def run(pw, pe, output):
    output.mkdir(exist_ok=True)
    commit = smoke.git(Path.cwd(), 'rev-parse', 'HEAD').decode().strip()
    image = inventories(pw, PW, output, commit)
    inventories(pe, PE, output, commit)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repository, state = root / 'fixture', root / 'state'
        revision, _, cases = smoke.raster_fixture(repository, root, authoring=True)
        smoke.configure(repository, state, refs=['main'])
        with smoke.frozen_reader(image, state, root, commit) as (listing, request):
            job, = [j for j in listing['jobs'] if j['puzzle_id'] == 'pz-frozen-qualified']
            status, details = request('/api/jobs/' + job['id'])
            original = details['facts']['originals']['record']
            assert status == 200 and job['commit'] == revision
            assert original == cases[job['puzzle_id']] and original['format'] == 'picross-authoring-current-v3'
        pe_read = pe_probe(pe, root)
    report = dict(commit=commit, system=platform.platform(), pw_record=original['format'],
                  pw_fixture=revision, pe_worker=pe_read)
    print(json.dumps(report, ensure_ascii=True), flush=True)
    (output / 'T03.json').write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('pw', 'pe', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    run(**vars(parser.parse_args()))
