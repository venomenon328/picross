"""PE-APP-A regressions using the existing PW state machine and API fixtures."""
import os
import sys
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET
from tools.app_products import PW, PE
from tools.production_workspace import payload, release_channel as channel, update_verifier as verifier
from tools.production_workspace.release import release
from tools.production_workspace.update_diagnostic import test_identity
from tools import test_production_installer as fixtures
from tools.production_workspace.build_installer import NS, wix_source

class EditorInstallerTests(unittest.TestCase):
    def test_product_signatures_assets_and_versions(self):
        for app in (PW, PE):
            with self.subTest(app=app.key), tempfile.TemporaryDirectory() as folder:
                self.root=Path(folder); self.api=fixtures.MemoryGitHub(app=app)
                self.trust,self.secret=test_identity(app=app)
                planned,manifest=fixtures.AppReleaseTests.candidate(self,app=app)
                files={n:(self.root/n).read_bytes() for n in manifest['assets']}
                raw,sig=verifier._sign(manifest,files,self.secret,self.trust,app=app)
                candidate=verifier._verify(raw,sig,files,self.trust,app=app)
                self.assertEqual(verifier.assess_update(candidate,app.anchor,app=app),'update')
                self.assertEqual(verifier.assess_update(candidate,candidate.version,candidate.binding,app=app),'noop')
                for version,binding in ((candidate.version,None),(candidate.version,'a'*64),(app.anchor[:-1]+'2',None)):
                    with self.assertRaises(ValueError): verifier.assess_update(candidate,version,binding,app=app)
                other=PE if app==PW else PW
                with self.assertRaises(ValueError): verifier._verify(raw,sig,files,self.trust,app=other)
                for name in files:
                    with self.assertRaises(ValueError): verifier._verify(raw,sig,{**files,name:files[name]+b'x'},self.trust,app=app)
                bad={**manifest,'product_code':release(app=other)['product_code']}
                with self.assertRaises(ValueError): verifier._sign(bad,files,self.secret,self.trust,app=app)
                with self.assertRaises(ValueError): verifier.verify_candidate(raw,sig,files,app=app)

    def test_pe_release_recovery_noop_and_source_gates(self):
        with tempfile.TemporaryDirectory() as folder:
            self.root=Path(folder);self.api=fixtures.MemoryGitHub(app=PE)
            self.trust,self.secret=test_identity(app=PE)
            plan,manifest=fixtures.AppReleaseTests.candidate(self,app=PE)
            def publish(): return channel.publish(self.api,self.root,plan,enabled=True,signing_enabled=True,secret=self.secret,app=PE)
            with patch.object(verifier,'production_trust',return_value=self.trust):
                self.api.fail_upload='START.txt'
                with self.assertRaises(RuntimeError): publish()
                self.assertTrue(self.api.entries[0]['draft'])
                publish();self.assertEqual(len(self.api.entries),1)
                previous=channel.authority(self.api,app=PE)
                self.assertIsNone(channel.next_version({'sha256':plan['payload_fingerprint']},previous,app=PE))
                self.assertEqual(channel.next_version({'sha256':'new'},previous,app=PE),'0.2.2')
                self.assertIsNone(channel.authority(self.api,app=PW))
                with self.assertRaises(ValueError): publish()
                self.api.entries=[];self.api.tags={};self.api.blobs={}
                for key,value in [('event','pull_request'),('event','workflow_dispatch'),('conclusion','failure'),('head_branch','feature')]:
                    before=self.api.run[key];self.api.run[key]=value
                    with self.assertRaises(ValueError): publish()
                    self.api.run[key]=before
                with self.assertRaises(ValueError): channel.authorize(self.api,self.root,{**plan,'diagnostic':True},enabled=True,signing_enabled=True,app=PE)
                with self.assertRaises(ValueError): channel.authorize(self.api,self.root,plan,enabled=False,signing_enabled=True,app=PE)
                self.assertEqual(self.api.entries,[])
                self.api.change_main_after_upload=True
                with self.assertRaises(ValueError): publish()
                self.assertTrue(self.api.entries[0]['draft'])

    def test_inputs_and_actual_analysis(self):
        for name in ['tools/puzzle_editor/README.md','tools/puzzle_editor/ui/app.js','tools/puzzle_production/editor_change.py',
                     'tools/puzzle_production/current_content.py','tools/puzzle_production/difficulty_preview_method.json',
                     'game/book/paper.png','game/art/drawing/margins/water.png','tools/production_workspace/packaging/Guard.cs']:
            self.assertTrue(payload.selected(name,app=PE),name)
        for name in ['content/puzzles/pz-test.json','game/art/backgrounds/pz-test.png','game/data/content/pz-test.json',
                     'game/ui/root.gd','docs/tools/PUZZLE_EDITOR.md','tools/puzzle_production/za1_fixtures.py']:
            self.assertFalse(payload.selected(name,app=PE),name)
        with self.assertRaises(ValueError): payload.selected('tools/puzzle_editor/unknown.dat',app=PE)
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            def git(*args): return subprocess.check_output(['git','-C',str(root),*args])
            git('init','-q');git('config','core.autocrlf','false')
            entry=root/'tools/puzzle_editor/desktop_entry.py';entry.parent.mkdir(parents=True);entry.write_bytes(b'# entry')
            git('add','.');git('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','first')
            first=payload.fingerprint(root,app=PE)
            work_refs=root/'tools/work_refs.py';work_refs.write_bytes(b'REPOSITORY = "test/example"\n')
            git('add','.');git('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','reader dependency')
            reader_inputs=payload.fingerprint(root,app=PE)
            self.assertNotEqual(first['sha256'],reader_inputs['sha256'])
            self.assertIn('tools/work_refs.py',{row['file'] for row in reader_inputs['files']})
            toc=root/'analysis.toc';toc.write_text(repr([str(entry),str(work_refs)]),encoding='utf-8')
            payload.audit_analysis(root,toc,reader_inputs,[],app=PE)
            work_refs.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'differs from committed input'):
                payload.audit_analysis(root,toc,reader_inputs,[],app=PE)
            work_refs.write_bytes(b'REPOSITORY = "test/example"\n')
            entry.rename(entry.with_name('renamed.py'));git('add','-A');git('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','rename')
            self.assertNotEqual(reader_inputs['sha256'],payload.fingerprint(root,app=PE)['sha256'])
            entry.write_bytes(b'# entry');toc.write_text(repr([str(entry)]),encoding='utf-8')
            payload.audit_analysis(root,toc,first,[],app=PE)
            foreign=root/'tests/foreign.py';foreign.parent.mkdir();foreign.write_bytes(b'bad')
            toc.write_text(repr([str(entry),str(foreign)]),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'absent from fingerprint'): payload.audit_analysis(root,toc,first,[],app=PE)

    def test_pe_msi_and_workflow_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            image=Path(folder);(image/(PE.executable+'.exe')).write_bytes(b'test')
            value=wix_source(image,release(version='0.2.1',app=PE),image/'Guard.exe',app=PE)
            text=__import__('xml.etree.ElementTree',fromlist=['tostring']).tostring(value.getroot()).decode()
            self.assertIn('Programs\\PicrossPuzzleEditor',text);self.assertNotIn('PicrossProductionWorkspace',text)
            self.assertNotEqual(release(app=PW)['upgrade_code'],release(app=PE)['upgrade_code'])
        root=Path(__file__).resolve().parents[1]
        workflow=(root/'.github/workflows/pe-installer.yml').read_text(encoding='utf-8')
        self.assertNotIn('\n      contents: write', workflow)
        self.assertEqual(workflow.count('permission-contents: write'), 1)
        self.assertEqual(workflow.count('environment: pe-app-release'), 1)
        self.assertIn('repositories: picross-pe', workflow)
        self.assertIn("vars.PE_DISTRIBUTION_ENABLED == 'true'", workflow)
        self.assertNotIn('secrets.',workflow.split('  publish:')[0]);self.assertNotIn('PW_',workflow)
        self.assertIn("vars.PE_UPDATE_SIGNING_ENABLED == 'true'",workflow)
        self.assertIn("github.event_name == 'workflow_run' && github.ref == 'refs/heads/main'",workflow)

    def test_icon_binding_is_product_specific(self):
        for app, other, path in ((PE, PW, 'assets/editor.ico'), (PW, PE, 'assets/launcher.ico')):
            with self.subTest(app=app.key), tempfile.TemporaryDirectory() as folder:
                image = Path(folder)
                icon_path = app.package + '/' + path
                self.assertTrue(payload.selected(icon_path, app=app))
                self.assertFalse(payload.selected(icon_path, app=other))
                tree = wix_source(image, release(app=app), image / 'Guard.exe', app=app)
                ns = {'w': NS}
                icon = tree.find('.//w:Icon[@Id="AppIcon"]', ns)
                self.assertEqual(Path(icon.get('SourceFile')), app.source / path)
                self.assertTrue(Path(icon.get('SourceFile')).is_file())
                self.assertEqual(tree.find('.//w:Property[@Id="ARPPRODUCTICON"]', ns).get('Value'), 'AppIcon')
                self.assertEqual([link.get('Icon') for link in tree.findall('.//w:Shortcut', ns)], ['AppIcon', 'AppIcon'])

    def test_native_start_and_restart_bind_the_actual_stock_selection(self):
        from tools.puzzle_editor import app_updates, desktop, diagnostic
        from tools.puzzle_editor.settings import Settings
        from tools.puzzle_editor.stock import Stock
        from tools.production_workspace import app_updates as shared, update_windows
        from tools.production_workspace.update_storage import Preferences

        for case in ("regular", "restart", "foreign", "no-config", "developer"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                state, legacy = root / "Zustand ü", root / "Altbestand ü"
                stock = Stock(state)
                stock.data.mkdir(parents=True)
                stock.queue.mkdir()
                (stock.queue / "index.json").write_bytes(b"synthetic pending queue")
                (stock.data / "unpublished.txt").write_bytes(b"synthetic unsaved content")
                if case != "no-config":
                    Settings(state).update(checkout=str(legacy), port=43123, theme="dark")
                Preferences(state / ".updates").write(True)
                before = diagnostic.native_restart_snapshot(state)

                environment = {key: value for key, value in os.environ.items()
                               if not key.startswith("PICROSS_PE_READY_")}
                if case in ("restart", "foreign", "no-config"):
                    inherited = legacy if case == "foreign" else stock.data
                    environment.update(PICROSS_PE_READY_SELECTION=app_updates.selection_data(
                        {"checkout": str(inherited), "port": "1234"}),
                        PICROSS_PE_READY_NONCE="a" * 48, PICROSS_PE_READY_KEY="b" * 48)
                arguments = ["editor", "--state", str(state)]
                if case == "developer":
                    arguments.extend(("--root", str(legacy), "--port", "5678"))
                def variable(value):
                    result = Mock()
                    result.get.return_value = value
                    return result

                make_string = Mock(side_effect=variable)
                window = Mock()
                window.after_idle.side_effect = lambda callback: callback()
                tk = SimpleNamespace(Tk=lambda: window, StringVar=make_string, BooleanVar=variable)
                identity = SimpleNamespace(executable=root / "program/editor.exe", commit="a" * 40)
                # Keep the real startup, selection and IPC dispatch, with only the Tk widgets and the wire stubbed.
                with (patch.dict(os.environ, environment, clear=True),
                      patch.object(sys, "argv", arguments),
                      patch.object(desktop, "load_ui"),
                      patch.multiple(desktop, tk=tk, ttk=Mock(), create=True),
                      patch.object(update_windows, "installation", return_value=identity) as installation,
                      patch.object(shared, "production_trust", return_value={"accepted": {"synthetic": {}}}),
                      patch.object(shared.Updates, "launch_worker") as worker,
                      patch.object(app_updates, "restart_ready") as ready,
                      patch.object(desktop, "Service") as service,
                      patch.object(desktop.webbrowser, "open") as browser):
                    desktop._main()
                    if case == "developer":
                        self.assertEqual([call.kwargs["value"] for call in make_string.call_args_list[:2]],
                                         [str(legacy), "5678"])
                        installation.assert_not_called()
                        worker.assert_not_called()
                        ready.assert_not_called()
                    else:
                        port = "43123" if case == "regular" else "1234"
                        ready.assert_called_once_with(stock.base.parent, {"checkout": str(stock.data), "port": port})
                        if case == "foreign":
                            self.assertNotEqual(app_updates.selection_data(ready.call_args.args[1]),
                                                environment["PICROSS_PE_READY_SELECTION"])
                    service.assert_not_called()
                    browser.assert_not_called()
                self.assertEqual(diagnostic.native_restart_snapshot(state), before)

    @unittest.skipUnless(os.name=='nt','Windows liveness event')
    def test_pe_product_wide_liveness(self):
        from tools.production_workspace.install_interlock import InstallInterlock
        a,b=InstallInterlock(app=PE),InstallInterlock(app=PE)
        try:
            a.acquire();b.acquire();self.assertTrue(a.handle and b.handle)
            a.close();self.assertTrue(b.handle);self.assertNotEqual(PE.marker,PW.marker)
        finally: a.close();b.close()
