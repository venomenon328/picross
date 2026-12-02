"""Temporary ISO-B-T01 driver. Load product modules from the inspected Windows EXE."""
import importlib.abc
import importlib.util
import json
from hashlib import sha256
from pathlib import Path
import sys
import unittest

from PyInstaller.archive.readers import CArchiveReader
from PyInstaller.loader.pyimod01_archive import PYZ_ITEM_NSPKG, PYZ_ITEM_PKG

ROOT = Path(__file__).resolve().parents[1]
APP, BUILD, OUTPUT = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True


class EmbeddedTools(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Use checkout test fixtures, and load every available product module from PYZ."""

    def __init__(self, exe):
        self.archive = CArchiveReader(str(exe)).open_embedded_archive('PYZ.pyz')
        self.loaded = set()
        self.internal = exe.parent / '_internal'

    def find_spec(self, fullname, path=None, target=None):
        if not fullname.startswith('tools.') and fullname != 'tools':
            return None
        if fullname not in self.archive.toc:
            return None
        package = self.archive.toc[fullname][0] in (PYZ_ITEM_PKG, PYZ_ITEM_NSPKG)
        spec = importlib.util.spec_from_loader(fullname, self, is_package=package)
        if package:
            # The separately checked-out test harness lives outside the shipped app.
            spec.submodule_search_locations.append(str(ROOT.joinpath(*fullname.split('.'))))
        return spec

    def exec_module(self, module):
        name = module.__name__
        if self.archive.toc[name][0] == PYZ_ITEM_NSPKG:
            return
        path = self.internal.joinpath(*name.split('.'))
        module.__file__ = str(path / '__init__.py' if hasattr(module, '__path__') else path.with_suffix('.py'))
        exec(self.archive.extract(name), module.__dict__)
        self.loaded.add(name)


delivery = json.loads((BUILD / 'delivery.json').read_bytes())
exe, = [path for path in (BUILD / 'dist').glob('*/*.exe') if path.stem == path.parent.name]
report = dict(head=delivery['commit'], version=delivery['version'], fingerprint=delivery['payload_fingerprint'],
              executable=exe.name, exe_sha256=sha256(exe.read_bytes()).hexdigest())
embedded = EmbeddedTools(exe)
if APP == 'pe':
    from tools.puzzle_editor.diagnostic import frozen
    report['frozen_worker'] = frozen(BUILD, OUTPUT.parent)
    if 'tools.work_refs' not in embedded.archive.toc:
        raise RuntimeError('PE shared origin resolver absent')
else:
    sys.meta_path.insert(0, embedded)
    cases = [
        'tools.test_production_inbox.InboxTests.test_new_and_continued_external_inbox_generation',
        'tools.test_production_final.FinalTests.test_external_final_start_and_restart_bind_the_original_generation',
        'tools.test_production_final.FinalTests.test_unpublished_main_change_keeps_declarations_across_restart',
        'tools.test_work_publish.PublisherTransportTests.test_external_access_requires_a_protected_read_on_the_pinned_repository',
        'tools.test_work_publish.PublisherTransportTests.test_role_credentials_are_scoped_and_actions_never_borrows_the_work_token',
        'tools.test_production_remote_reader.ReaderTests.test_external_recovery_originals_bind_repository_tag_and_release',
    ]
    # The independent offline reader is checked against the real embedded pin.
    from tools import work_refs, production_remote_reader as reader
    role = work_refs.external_assets()
    if reader.EXTERNAL_ASSET_ORIGIN != (role.repository, role.repository_id, role.anchor):
        raise RuntimeError('Frozen independent reader pin differs')
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(cases))
    if not result.wasSuccessful() or result.testsRun != len(cases) or result.skipped:
        raise RuntimeError('Frozen role/Import/FINAL cases incomplete')
    required = {'tools.work_refs', 'tools.work_publish', 'tools.puzzle_production.current_authoring',
                'tools.production_remote_reader', 'tools.production_workspace.final_writer',
                'tools.production_workspace.inbox_writer', 'tools.production_workspace.inbox_contract'}
    if not required <= embedded.loaded:
        raise RuntimeError('Expected writer/reader modules did not execute from PYZ')
    report.update(tests=cases, embedded_modules=sorted(required), asset_origin=role.binding())

    # Build a private console entry with the very same Analysis/PYZ as the MSI.
    # The fixture runs in a native PyInstaller bootloader and all product imports
    # are resolved by its regular frozen loader. The MSI was smoked separately.
    import os
    import subprocess
    import sysconfig
    work = BUILD / 'work'
    diagnostic = BUILD / 'offline-writer'
    diagnostic.mkdir()
    spec = work / (exe.stem + '.spec')
    template = spec.read_text(encoding='utf-8')
    entry = ROOT / '.ci/iso_b_writer_proof.py'
    assert template.count('a.scripts,') == template.count('console=False') == 1
    replacement = "a.scripts[:-1] + [('iso_b_writer_proof', " + repr(str(entry)) + ", 'PYSOURCE')],"
    private_spec = diagnostic / spec.name
    private_spec.write_text(template.replace('a.scripts,', replacement).replace('console=False', 'console=True'), encoding='utf-8')
    env = dict(os.environ, PYTHONHASHSEED='0', PYINSTALLER_CONFIG_DIR=str(work / 'cache'))
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--distpath', str(diagnostic / 'dist'),
                    '--workpath', str(work / 'pyinstaller'), str(private_spec)], check=True, env=env)
    probe = diagnostic / 'dist' / exe.parent.name / exe.name
    pyz = CArchiveReader(str(exe)).extract('PYZ.pyz')
    assert pyz == CArchiveReader(str(probe)).extract('PYZ.pyz')
    # The unmodified installed readers consume fixture data. The source-side
    # analyzer writes it ahead of time, with its own complete producer resources.
    subprocess.run([sys.executable, '-B', '-c',
                    "from tests.puzzle_production.current_fixtures import make; from pathlib import Path; "
                    "import sys; make(Path(sys.argv[1]), method='picross-difficulty-0.4')",
                    str(diagnostic / 'input')], cwd=ROOT, check=True)
    output = diagnostic / 'operations.json'
    subprocess.run([str(probe), str(ROOT), str(output), sysconfig.get_path('stdlib'),
                    str(Path(sys.base_prefix) / 'DLLs')], check=True, cwd=diagnostic)
    operations = json.loads(output.read_bytes())
    assert operations['frozen'] and len(operations['scenarios']) == 2
    report.update(operations=operations, product_pyz_sha256=sha256(pyz).hexdigest(),
                  proof_exe_sha256=sha256(probe.read_bytes()).hexdigest(), msi_sha256=delivery['msi_sha256'])
OUTPUT.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
