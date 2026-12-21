"""Targeted edits on a synthetic registered puzzle."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tests.puzzle_production.catalog_fixtures import registered
from tools.puzzle_production import puzzle_record, editor_change as edit, catalog_io as io
from tools.puzzle_production import content_registry as registry, catalog_background as bg
from tools.puzzle_production.contract import write_json, digest


def current_fixture(root):
    return puzzle_record.entry(puzzle_record.load(root,"pz-current",category_catalog=None))


class EditorChangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory(prefix='pe-edit2-base-')
        home = Path(cls.fixture.name)
        registered(home, stem='edit2', save_slot='edit2')
        cls.entry = current_fixture(home/'base')

    @classmethod
    def tearDownClass(cls): cls.fixture.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pe-edit2-')
        self.home = Path(self.temp.name)
        self.root = self.home/'checkout'
        shutil.copytree(Path(self.fixture.name)/'base', self.root)

    def tearDown(self): self.temp.cleanup()

    def request(self, **changes):
        return {'id': self.entry['id'], 'metadata': None, 'text': None,
                'profile': None, 'reveal': None, 'background': None, **changes}

    def metadata_plan(self):
        return edit.plan(self.root, self.request(metadata={'name': 'Neuer Name', 'category_id': 'voegel'}))

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.root.rglob('*') if p.is_file()}

    def test_metadata_reads_only_indices_and_noop_writes_nothing(self):
        original = io.read
        reads = []
        def bounded(root, name, limit, **kw):
            if Path(root) == self.root:
                self.assertTrue(name in set(edit.INDEXES) | {puzzle_record.path(self.entry["id"]), "game/" + self.entry["definition"]} or name in (edit.LOCK, edit.STAGE) or '/.editor-' in name, name)
                reads.append(name)
            return original(root, name, limit, **kw)
        with patch.object(io, 'read', side_effect=bounded), patch.object(registry, 'check_checkout', side_effect=AssertionError('full scan')):
            edit.listing(self.root)
            plan = self.metadata_plan()
            edit.apply(self.root, plan)
            self.assertEqual(set(plan['reads']), set(edit.INDEXES) | {puzzle_record.path(self.entry['id']), 'game/'+self.entry['definition']})
            before = self.snapshot()
            noop = self.metadata_plan()
            self.assertFalse(noop['changes'])
            self.assertEqual(edit.apply(self.root, noop)['status'], 'noop')
            self.assertEqual(before, self.snapshot())

    def test_visibility_toggle_writes_only_record_and_runtime(self):
        identifier, record_path = self.entry['id'], puzzle_record.path(self.entry['id'])
        before = self.snapshot()
        plan = edit.plan(self.root, self.request(metadata={'visible': False}))
        self.assertEqual(plan['action'], 'metadata')
        self.assertEqual(set(plan['changes']), {record_path, registry.RUNTIME})
        self.assertIsNone(plan['quality'])
        edit.apply(self.root, plan)
        record = puzzle_record.load(self.root, identifier, category_catalog=None)
        self.assertIs(record['visible'], False)
        row = next(r for r in json.loads((self.root/registry.RUNTIME).read_text('utf8'))['entries'] if r['id'] == identifier)
        self.assertIs(row['visible'], False)
        self.assertIs(next(r for r in edit.listing(self.root)['entries'] if r['id'] == identifier)['visible'], False)
        after = self.snapshot()
        self.assertEqual({k for k in after if after[k][0] != before.get(k, (None,))[0]}, {record_path, registry.RUNTIME})
        self.assertEqual(record['definition'], puzzle_record.load(self.root, identifier, category_catalog=None)['definition'])
        self.assertFalse(edit.plan(self.root, self.request(metadata={'visible': False}))['changes'])
        with self.assertRaisesRegex(ValueError, 'boolean'):
            edit.plan(self.root, self.request(metadata={'visible': 'no'}))
        edit.apply(self.root, edit.plan(self.root, self.request(metadata={'visible': True})))
        self.assertEqual({k: v[0] for k, v in self.snapshot().items()}, {k: v[0] for k, v in before.items()})

    def test_relevant_same_mtime_change_rejects_and_releases_own_lock(self):
        plan = self.metadata_plan()
        path = self.root/registry.RUNTIME
        stamp = path.stat()
        raw = path.read_bytes()+b' '
        path.write_bytes(raw); os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        with self.assertRaisesRegex(ValueError, 'Relevant input changed'): edit.apply(self.root, plan)
        self.assertEqual(path.read_bytes(), raw)
        self.assertFalse((self.root/edit.LOCK).exists())

    def test_interruptions_restore_only_bound_files_and_repeat(self):
        for phase in ('before-journal', 'after-journal', 'before-target', 'after-target', 'after-runtime'):
            with self.subTest(phase=phase):
                before = {k: v[0] for k, v in self.snapshot().items()}
                plan = self.metadata_plan()
                def stop(where, name=None):
                    if where == phase: raise RuntimeError('simulated process death')
                with patch.object(edit, 'checkpoint', side_effect=stop), self.assertRaises(RuntimeError):
                    edit.apply(self.root, plan)
                edit.recover(self.root)
                self.assertEqual(edit.recover(self.root)['status'], 'noop')
                self.assertEqual(before, {k: v[0] for k, v in self.snapshot().items()})

    def test_foreign_state_and_unknown_journal_survive(self):
        plan = self.metadata_plan()
        with patch.object(edit, 'checkpoint', side_effect=lambda phase, name=None: (_ for _ in ()).throw(RuntimeError()) if phase == 'after-journal' else None):
            with self.assertRaises(RuntimeError): edit.apply(self.root, plan)
        (self.root/registry.RUNTIME).write_bytes(b'foreign')
        before = self.snapshot()
        with self.assertRaises(ValueError): edit.recover(self.root)
        self.assertEqual(before, self.snapshot())

    def test_hardlink_target_and_forged_path_reject_before_write(self):
        plan = self.metadata_plan()
        os.link(self.root/registry.RUNTIME, self.home/'foreign')
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'hardlink'): edit.apply(self.root, plan)
        self.assertEqual(before, self.snapshot())
        (self.home/'foreign').unlink()
        plan['reads']['game/saves/user.json'] = None
        plan['changes']['game/saves/user.json'] = {'old': None, 'new': edit.pack(b'bad')}
        plan['plan_hash'] = digest({k: v for k, v in plan.items() if k != 'plan_hash'})
        with self.assertRaisesRegex(ValueError, 'Unrelated'): edit.apply(self.root, plan)
        self.assertFalse((self.root/'game/saves').exists())


    def test_same_matrix_needs_no_solver_or_sources(self):
        detail = edit.detail(self.root, self.entry['id'])
        with patch.object(edit, '_prepare_raster', side_effect=AssertionError('solver')):
            plan = edit.plan(self.root, self.request(text=detail['raster']['text'].replace(' ', '  ')+'\n', profile='line'))
        self.assertFalse(plan['changes'])
        self.assertEqual(set(plan['reads']), set(edit.INDEXES)|{puzzle_record.path(self.entry['id']), 'game/'+self.entry['definition']})

    def test_image_change_no_provenance_and_explicit_shared_diagnostic(self):
        from io import BytesIO
        from PIL import Image
        image = BytesIO(); Image.new('RGBA', (128, 128), (20, 30, 40, 128)).save(image, format='PNG')
        image = image.getvalue()
        plan = edit.plan(self.root, self.request(reveal={'upload': 'image'}),
                         uploads={'image': {'raw': image, 'suffix': 'png', 'checked': {'sha256': io.checksum(image), 'width': 128, 'height': 128}}})
        self.assertNotIn('usage_basis', json.dumps(plan))
        edit.apply(self.root, plan)
        registry.check_checkout(self.root)
        self.assertEqual((self.root/'game'/self.entry['reveal']).read_bytes(), image)

    def test_actual_raster_and_shared_diagnostic(self):
        import hashlib
        previous = (self.root/'game'/self.entry['definition']).read_bytes()
        original = hashlib.sha256
        streams = []
        def counted(raw=b'', **kwargs):
            if raw == previous: streams.append(len(raw))
            return original(raw, **kwargs)
        with patch.object(hashlib, 'sha256', side_effect=counted):
            plan = edit.plan(self.root, self.request(text='1 1 1\n0 0 0', profile='line'), work=self.home)
            self.assertIsNotNone(plan['quality'])
            edit.apply(self.root, plan)
        self.assertLessEqual(len(streams), 4)
        registry.check_checkout(self.root)
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError,"Occupied ID"):
            registry.registration(Path(self.fixture.name)/"export", self.root, apply=True)
        self.assertEqual(before, self.snapshot())


    def test_lost_ack_is_a_new_noop_without_new_revision(self):
        request = self.request(metadata={'name': 'Neuer Name', 'category_id': 'voegel'})
        with patch.object(edit, 'checkpoint', side_effect=lambda phase, name=None: (_ for _ in ()).throw(RuntimeError('ack lost')) if phase == 'complete' else None):
            with self.assertRaises(RuntimeError): edit.apply(self.root, edit.plan(self.root, request))
        before = self.snapshot()
        self.assertEqual(edit.apply(self.root, edit.plan(self.root, request))['status'], 'noop')
        self.assertEqual(before, self.snapshot())

    def test_forged_selected_identity_and_unbound_image_delta_reject(self):
        plan = self.metadata_plan()
        plan['entry']['definition'] = 'data/content/foreign.json'
        plan['plan_hash'] = digest({k: v for k, v in plan.items() if k != 'plan_hash'})
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'Selected plan entry lacks bound record or definition'): edit.apply(self.root, plan)
        self.assertEqual(before, self.snapshot())
        raw = b'<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128"/>'
        from tools.puzzle_production.editor_image_input import validate_reveal
        plan = edit.plan(self.root, self.request(reveal={'upload': 'image'}), uploads={
            'image': {'raw': raw, 'suffix': 'svg', 'checked': validate_reveal(raw, '.svg')}})
        self.assertTrue(all("game/art/catalog/" + self.entry["id"] + "-" + label + ".png" in plan["changes"]
                            for label in ("ui100", "ui125")))
        del plan['changes'][puzzle_record.path(self.entry['id'])]
        plan['plan_hash'] = digest({k: v for k, v in plan.items() if k != 'plan_hash'})
        with self.assertRaisesRegex(ValueError, 'Editor projection differs|Unbound asset change'): edit.apply(self.root, plan)
        self.assertEqual(before, self.snapshot())

    def test_reveal_suffix_switch_preserves_foreign_files_and_round_trips(self):
        from tools.puzzle_production.editor_image_input import validate_reveal
        png = self.root / "game" / self.entry["reveal"]
        original = png.read_bytes()
        svg = png.with_suffix(".svg")
        vector = b'<svg xmlns="http://www.w3.org/2000/svg" width="128.25" height="64"><rect width="8" height="8"/></svg>'
        def plan(raw, suffix):
            upload = {"raw": raw, "suffix": suffix, "checked": validate_reveal(raw, "." + suffix)}
            return edit.plan(self.root, self.request(reveal={"upload":"image"}), uploads={"image":upload})
        svg.write_bytes(b"foreign")
        with self.assertRaisesRegex(ValueError, "occupied"):
            plan(vector, "svg")
        self.assertEqual(svg.read_bytes(), b"foreign")
        svg.unlink()
        for raw, suffix, target, removed in ((vector, "svg", svg, png), (original, "png", png, svg)):
            edit.apply(self.root, plan(raw, suffix))
            self.assertEqual(target.read_bytes(), raw)
            self.assertFalse(removed.exists())
            registry.check_checkout(self.root)
            self.assertEqual(edit.apply(self.root, plan(raw, suffix))["status"], "noop")

    def test_hg31_new_prepared_profile_requires_v2_and_preserves_unrelated_bytes(self):
        from io import BytesIO
        from PIL import Image
        from tools.puzzle_production.editor_image_input import validate_background
        image = Image.new('RGBA', (2304,768), (0,0,0,0)); image.putpixel((100,700),(60,60,60,128))
        stream = BytesIO(); image.save(stream, format='PNG'); raw=stream.getvalue()
        checked=validate_background(raw)
        self.assertEqual(checked['profile'], 'picross-prepared-background-png2304x768-v1')
        request=self.request(background={'status':'selected','upload':'background'})
        uploads={'background':{'raw':raw,'suffix':'png','checked':checked}}
        before=self.snapshot()
        with self.assertRaisesRegex(ValueError,'capability'): edit.plan(self.root,request,uploads=uploads)
        self.assertEqual(before,self.snapshot())
        write_json(self.root/bg.CAPABILITY, {'format':'picross-runtime-background-capability-v2',
            'runtime_format':'picross-runtime-registry-v8','profile_ids':['picross-background-png2304-v1','picross-background-png2304x768-v1'],'enabled':True})
        before=self.snapshot()
        plan=edit.plan(self.root,request,uploads=uploads)
        edit.apply(self.root,plan)
        self.assertEqual((self.root/bg.asset_path(self.entry['id'])).read_bytes(),raw)
        changed=set(plan['changes'])
        for name,value in before.items():
            if name not in changed: self.assertEqual(self.snapshot()[name],value,name)
        after=self.snapshot()
        self.assertEqual(edit.apply(self.root,edit.plan(self.root,request,uploads=uploads))['status'],'noop')
        self.assertEqual(after,self.snapshot())
        for status in ('none','standard'):
            plan=edit.plan(self.root,self.request(background={'status':status,'upload':None}))
            edit.apply(self.root,plan)
            self.assertFalse((self.root/bg.asset_path(self.entry['id'])).exists())


class MotifChangeTests(unittest.TestCase):
    def setUp(self):
        from tools import motif_info, motif_stock
        from tests.puzzle_production.current_fixtures import checkout, make
        self.stock = motif_stock
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = checkout(self.home / "base")
        self.ids = ["pz-one", "pz-two"]
        for key in self.ids:
            registry.registration(make(self.home / key, identifier=key), self.root, apply=True)
        self.db = self.enterContext(motif_info.session(self.home / "desk.db"))
        self.work = motif_info.Desk(self.db, self.root)
        self.key = self.ids[0]
        self.path = self.root / puzzle_record.path(self.key)
        for key in self.ids:
            self.approve(key)
        self.data = self.work.export()[0]

    def approve(self, key, reason="INTERNAL"):
        self.work.edit(key, dict(text="Öl 🌙\n\n夢", sources=[], kind="fiction", exception=reason))
        self.work.review(key, self.work.show(key)["revision"])

    def publish(self, *keys, **kwargs):
        return self.stock.process(self.root, self.db, keys or self.ids, data=self.data, apply=True, **kwargs)

    def test_exact_delta_replay_and_visibility(self):
        from tests.puzzle_production.current_fixtures import fingerprints
        from tools.motif_info import Desk
        before = fingerprints(self.root)
        self.assertEqual(self.publish(self.key)[0]["status"], "integrated")
        after = fingerprints(self.root)
        self.assertEqual([k for k in after if after[k] != before.get(k)], [puzzle_record.path(self.key)])
        self.assertEqual(registry.check_checkout(self.root)["entries"], 2)
        self.assertEqual(registry.registration(self.home / self.key, self.root, apply=True)["status"], "no-op")
        self.assertEqual(self.publish(self.key)[0]["status"], "integrated")
        self.assertEqual(fingerprints(self.root), after)
        with self.stock.desk.session(self.home / "empty.db") as db:
            desk = Desk(db, self.root)
            self.assertEqual([r["id"] for r in desk.report(state="missing")], self.ids[1:])
        original = json.loads(self.path.read_bytes())["info"]
        for metadata, status in [({"visible": False}, "integrated"), ({"name": "Neu"}, "recheck")]:
            request = dict(id=self.key, metadata=metadata, text=None, profile=None, reveal=None, background=None)
            edit.apply(self.root, edit.plan(self.root, request))
            self.assertEqual(json.loads(self.path.read_bytes())["info"], original)
            self.assertEqual(self.publish(self.key)[0]["status"], status)

    def test_untrusted_or_stale_transfer_and_limits(self):
        old = deepcopy(self.data)
        self.data["internal"].reverse()
        with self.assertRaises(ValueError):
            self.publish()
        self.data = old
        self.approve(self.ids[1], "Different")
        with self.assertRaisesRegex(ValueError, "desk review"):
            self.publish()
        self.assertNotIn("info", json.loads(self.path.read_bytes()))
        self.approve(self.key, "x" * puzzle_record.LIMIT)
        self.data = self.work.export()[0]
        self.assertIn("128 KiB", self.publish(self.key)[0]["reason"])
        self.assertNotIn("info", json.loads(self.path.read_bytes()))

    def test_recovery_and_correction(self):
        def stop(phase, name=None):
            if phase == "after-target" and name == puzzle_record.path(self.ids[1]):
                raise KeyboardInterrupt
        with patch.object(edit, "checkpoint", stop), self.assertRaises(KeyboardInterrupt):
            self.publish()
        other = self.root / puzzle_record.path(self.ids[1])
        written = other.read_bytes()
        other.write_bytes(b"foreign")
        with self.assertRaises(ValueError):
            edit.recover(self.root)
        self.assertEqual(other.read_bytes(), b"foreign")
        self.assertTrue(edit.pending(self.root))
        other.write_bytes(written)
        edit.recover(self.root)
        self.assertNotIn("info", json.loads(other.read_bytes()))
        self.assertIn("info", json.loads(self.path.read_bytes()))
        self.assertEqual([r["status"] for r in self.publish()], ["integrated"] * 2)
        old = self.data["player"][0]
        self.approve(self.key, "New reason")
        self.data = self.work.export()[0]
        new = self.data["player"][0]
        self.assertEqual(old["version"], new["version"])
        self.assertEqual(self.publish(self.key)[0]["status"], "different")
        for prior, status in [(new, "different"), (old, "integrated")]:
            binding = (prior["revision"], new["revision"])
            self.assertEqual(self.publish(self.key, corrections={self.key: binding})[0]["status"], status)

    def test_dependency_race_and_invalid_records(self):
        image = self.root / self.work.context(self.key)["image"]["file"]

        def race(phase, name=None):
            if phase == "before-journal":
                image.write_bytes(b"other")

        with patch.object(edit, "checkpoint", race):
            self.assertEqual(self.publish(self.key)[0]["status"], "error")
        self.assertFalse(edit.pending(self.root))
        self.assertEqual(image.read_bytes(), b"other")
        self.assertEqual(self.publish(self.key)[0]["status"], "error")
        record = json.loads(self.path.read_bytes())
        note = self.stock.transfer(self.data)[self.key]
        for bad in [dict(record, info=note), dict(record, format=puzzle_record.INFO_FORMAT),
                    dict(record, format=puzzle_record.INFO_FORMAT, info=dict(note, extra=0))]:
            with self.assertRaises(ValueError):
                puzzle_record.decode(puzzle_record.encode(bad), self.key)

    def test_hidden_source_and_forged_approval(self):
        from tools import i18n_sources, i18n_model
        from tools.puzzle_production import categories
        cats = categories.load(self.root / categories.PATH)

        def source():
            return next(r for r in i18n_sources._names(self.root, cats)
                        if r["key"] == f"puzzle.{self.key}.info")

        request = dict(id=self.key, metadata={"visible": False}, text=None, profile=None, reveal=None, background=None)
        edit.apply(self.root, edit.plan(self.root, request))
        self.assertIsNone(source()["text"])
        draft = dict(self.work.latest(self.key)["draft"], text="Forged")
        forged = deepcopy(self.data)
        forged["player"][0], forged["internal"][0] = self.stock.desk.package(self.work.context(self.key), draft)
        with self.assertRaisesRegex(ValueError, "desk review"):
            self.stock.process(self.root, self.db, self.ids, data=forged, apply=True)
        self.assertNotIn("info", json.loads(self.path.read_bytes()))
        self.publish(self.key)
        row = source()
        self.assertEqual(row, self.data["player"][0]["row"])
        self.assertEqual(i18n_model.version(row), self.data["player"][0]["version"])
        self.assertNotIn("INTERNAL", json.dumps(row))
        request["metadata"] = {"name": "Changed"}
        edit.apply(self.root, edit.plan(self.root, request))
        self.assertIsNone(source()["text"])

    def test_interrupted_note_is_not_a_source_or_integrated(self):
        from tools import i18n_sources, motif_info
        from tools.puzzle_production import categories
        cats = categories.load(self.root / categories.PATH)

        def source():
            rows = i18n_sources._names(self.root, cats)
            return next(r["text"] for r in rows if r["key"] == f"puzzle.{self.key}.info")

        def stop(phase, name=None):
            if phase == "after-target":
                raise KeyboardInterrupt

        with patch.object(edit, "checkpoint", stop), self.assertRaises(KeyboardInterrupt):
            self.publish(self.key)
        self.assertTrue(edit.pending(self.root))
        self.assertIn("info", json.loads(self.path.read_bytes()))
        with motif_info.session(self.home / "empty.db") as db:
            for read in (source, lambda: motif_info.Desk(db, self.root)):
                with self.subTest(read=read), self.assertRaisesRegex(ValueError, "publication"):
                    read()
            edit.recover(self.root)
            self.assertIsNone(source())
            self.assertEqual(motif_info.Desk(db, self.root).status(self.key), "missing")
            self.assertEqual(self.publish(self.key)[0]["status"], "integrated")
            self.assertEqual(source(), self.data["player"][0]["row"]["text"])
            self.assertEqual(motif_info.Desk(db, self.root).status(self.key), "integrated")

    def test_publication_started_during_read_blocks_both_consumers(self):
        from tools import i18n_sources, motif_info
        from tools.puzzle_production import categories
        cats = categories.load(self.root / categories.PATH)
        decode = puzzle_record.decode
        stage = self.root / edit.STAGE

        def start(raw, key):
            if key == self.ids[-1]:
                stage.write_bytes(b"pending")
            return decode(raw, key)

        with patch.object(puzzle_record, "decode", start):
            for read in (lambda: i18n_sources._names(self.root, cats), lambda: motif_info.inventory(self.root)):
                with self.assertRaisesRegex(ValueError, "publication"):
                    read()
                self.assertEqual(stage.read_bytes(), b"pending")
                stage.unlink()

    def test_note_references_checked_before_projection(self):
        from tools import i18n_sources
        from tools.puzzle_production import categories
        cats = categories.load(self.root / categories.PATH)
        self.publish(self.key)
        record = json.loads(self.path.read_bytes())
        key = self.key
        asset = io.checksum(b"background")
        record["background"] = dict(status="selected", image_revision=1, asset=dict(
            file=f"game/art/backgrounds/{key}.png", bytes=10, sha256=asset))
        runtime = json.loads((self.root / registry.RUNTIME).read_bytes())
        runtime["entries"][0] = puzzle_record.runtime_row(record)
        write_json(self.root / registry.RUNTIME, runtime)
        self.path.write_bytes(puzzle_record.encode(record))

        def read():
            return i18n_sources._names(self.root, cats)

        self.assertTrue(read())
        profiles = record["reveal"]["catalog"]["profiles"]
        for field, row in [("profiles", profiles[0]), ("profiles", profiles[1]),
                           ("background", record["background"])]:
            path = row["asset"]["file"]
            for bad in (None, path.removeprefix("game/"), path.replace(key, self.ids[1])):
                with self.subTest(path=path, bad=bad), patch.dict(row["asset"], file=bad):
                    raw = puzzle_record.encode(record)
                    self.path.write_bytes(raw)
                    with self.assertRaisesRegex(ValueError, key + ".*" + field):
                        read()
                    with self.assertRaises(ValueError):
                        puzzle_record.decode(raw, key)
                    self.assertEqual(self.path.read_bytes(), raw)
        self.path.write_bytes(puzzle_record.encode(record))
        self.assertTrue(read())


class PaletteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests.puzzle_production.current_fixtures import checkout, make
        from tools.puzzle_production.catalog_integration import integrate
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        home = Path(cls.temp.name)
        cls.base = checkout(home/"base")
        integrate(make(home/"export", colors=2, mode="color"), cls.base, apply=True)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = shutil.copytree(self.base, Path(temp.name)/"checkout")
        self.name = puzzle_record.path("pz-current")
        self.path = "game/data/content/pz-current.json"
        self.request = self.rgb("#202020", "#dd6600")

    def rgb(self, first, second):
        detail = edit.detail(self.root, "pz-current", include_record_hash=True)
        return {"format": edit.RGB_REQUEST, "id": "pz-current",
                "record_sha256": detail["record_sha256"], "definition_sha256": detail["definition_sha256"],
                "updates": [{"id": 1, "from": first, "to": "#000000"},
                            {"id": 2, "from": second, "to": "#FaBcDe"}]}

    def test_multiple_readback_and_noop(self):
        from tests.puzzle_production.current_fixtures import fingerprints
        from tools.puzzle_production.editor_cli import preview
        before = fingerprints(self.root)
        prior = puzzle_record.decode(before[self.name][0], "pz-current")
        with patch.object(edit, "_prepare_raster", side_effect=AssertionError("solver")):
            plan = edit.plan(self.root, self.request)
            self.assertEqual(len(plan["after"]["affected_cells"]), 8)
            html = preview(self.root, plan)
            self.assertIn("Rosa · #fabcde", html)
            self.assertIn("Schwarz · #000000", html)
            self.assertEqual(edit.apply(self.root, plan)["files"], sorted([self.name, self.path]))
            current = puzzle_record.load(self.root, "pz-current", category_catalog=None)
            self.assertEqual(current["difficulty"]["rating_revision"], prior["difficulty"]["rating_revision"])
            self.assertEqual(current["difficulty"]["rating"]["result"], prior["difficulty"]["rating"]["result"])
            for field in ("bytes", "sha256"):
                self.assertEqual(current["definition"][field], current["difficulty"]["rating"]["source"][field])
            detail = edit.detail(self.root, "pz-current")
            self.assertEqual(detail["raster"]["revision"], 1)
            self.assertEqual([x["color"] for x in detail["raster"]["palette"]], ["000000", "fabcde"])
            after = fingerprints(self.root)
            self.assertEqual({k for k in after if before.get(k) != after[k]}, {self.name, self.path})
            with self.assertRaises(ValueError):
                edit.plan(self.root, self.request)
            with self.assertRaises(ValueError):
                edit.apply(self.root, plan)
            noop = edit.plan(self.root, self.rgb("#000000", "#fabcde"))
            self.assertEqual(edit.apply(self.root, noop)["status"], "noop")
            self.assertEqual(after, fingerprints(self.root))

    def test_input_and_pair_boundaries(self):
        from tools.puzzle_production.palette_quality import pair_status
        for fields in ({"id": 0}, {"id": 2}, {"id": 3}, {"id": True}, {"id": "1"},
                       {"from": "#000000"}, {"to": "#ff00ff00"}, {"to": "#fabcde"}, {"symbol": "X"}):
            request = deepcopy(self.request)
            request["updates"][0].update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                edit.plan(self.root, request)
        with self.assertRaises(ValueError):
            edit.plan(self.root, dict(self.request, text="1 2"))
        self.assertEqual([pair_status(n) for n in (9999999999, 10000000000, 22499999999, 22500000000)],
                         ["negative", "borderline", "borderline", "positive"])
        self.request["updates"][1]["to"] = "#080808"
        plan = edit.plan(self.root, self.request)
        self.assertEqual(len(plan["after"]["assessment"]["warning_pairs"]), 1)
        edit.apply(self.root, plan)

    def test_rehashed_mixed_changes_and_recovery(self):
        from tests.puzzle_production.current_fixtures import fingerprints
        from tools.puzzle_production import catalog_publication
        plan = edit.plan(self.root, self.request)
        before = fingerprints(self.root)
        for field in ("symbol", "solution", "revision", "rating", "trace", "metadata", "negative"):
            altered = deepcopy(plan)
            changes = altered["changes"]
            data = json.loads(edit.unpack(changes[self.path]["new"]))
            record = json.loads(edit.unpack(changes[self.name]["new"]))
            if field == "solution": data["solution"][0][0] = 0
            if field == "symbol": data["palette"][0]["symbol"] = "X"
            if field == "revision": data["revision"] += 1
            if field == "rating": record["difficulty"]["rating_revision"] += 1
            if field == "trace": record["difficulty"]["compact_analysis"]["trace_hash"] = "0"*64
            if field == "metadata": record["name"] = "Other"
            if field == "negative": data["palette"][1]["color"] = "000000"
            raw = edit.encoded(data)
            record["definition"] = edit.ref(self.path, raw)
            rating = record["difficulty"]["rating"]
            rating["source"].update(bytes=len(raw), sha256=io.checksum(raw))
            rating.pop("rating_hash")
            rating["rating_hash"] = digest(rating)
            changes[self.name]["new"] = edit.pack(puzzle_record.encode(record))
            changes[self.path]["new"] = edit.pack(raw)
            altered.pop("plan_hash")
            altered["plan_hash"] = digest(altered)
            with self.subTest(field=field), self.assertRaises(ValueError):
                edit.apply(self.root, altered)
            self.assertEqual(before, fingerprints(self.root))
            journal = {k: v for k, v in altered.items() if k not in ("before", "after", "plan_hash")}
            journal["format"] = edit.JOURNAL
            lock = self.root/edit.LOCK
            lock.write_bytes(catalog_publication.journal_bytes(journal))
            with self.assertRaises(ValueError):
                registry.recover(self.root)
            lock.unlink()

        def stop(phase, name=None):
            if phase == "after-target":
                raise RuntimeError("interrupted")
        with patch.object(edit, "checkpoint", side_effect=stop), self.assertRaises(RuntimeError):
            edit.apply(self.root, plan)
        self.assertEqual(registry.recover(self.root)["status"], "rolled-back")
        self.assertEqual({k: v[0] for k, v in fingerprints(self.root).items()}, {k: v[0] for k, v in before.items()})
        self.assertEqual(edit.apply(self.root, plan)["status"], "updated")

    def target(self, colors, mapping=None, cells=None, matrix=None):
        detail = edit.detail(self.root, "pz-current", include_record_hash=True)
        return {"format": edit.PALETTE_REQUEST, "id": "pz-current", "profile": "line",
                "record_sha256": detail["record_sha256"], "definition_sha256": detail["definition_sha256"],
                "colors": colors, "mapping": mapping, "cells": cells, "matrix": matrix}

    def prepare(self, request):
        with tempfile.TemporaryDirectory() as work:
            return edit.plan(self.root, request, work=Path(work))

    def test_merge_add_and_repeat_through_cli(self):
        from tools.puzzle_production import editor_cli
        from tests.puzzle_production.current_fixtures import fingerprints
        request = self.target(["#123456"], [1, 1], [])
        with tempfile.TemporaryDirectory() as work:
            source, output = Path(work)/"request.json", Path(work)/"plan.json"
            write_json(source, request)
            editor_cli.plan_file(self.root, source, output)
            plan = editor_cli.read(output)
        self.assertIn("beim nächsten Laden", editor_cli.preview(self.root, plan))
        self.assertEqual(plan["after"]["definition"]["rows"][0], [{"length": 3, "color": 1}])
        self.assertEqual(len(plan["after"]["affected_cells"]), 8)
        prior = puzzle_record.load(self.root, "pz-current", category_catalog=None)
        for revision, mode in ((2, "mono"), (3, "color")):
            self.assertEqual(plan["after"]["mode"], mode)
            self.assertEqual(plan["after"]["definition"]["revision"], revision)
            edit.apply(self.root, plan)
            current = puzzle_record.load(self.root, "pz-current", category_catalog=None)
            self.assertEqual(current["mode"], mode)
            self.assertEqual(current["difficulty"]["rating_revision"], prior["difficulty"]["rating_revision"]+revision-1)
            with self.assertRaises(ValueError):
                edit.apply(self.root, plan)
            with self.assertRaises(ValueError):
                self.prepare(request)
            saved = fingerprints(self.root)
            colors = ["#"+item["color"] for item in plan["after"]["definition"]["palette"]]
            noop = self.prepare(self.target(colors, matrix=plan["after"]["definition"]["solution"]))
            self.assertEqual(edit.apply(self.root, noop)["status"], "noop")
            self.assertEqual(saved, fingerprints(self.root))
            if mode == "mono":
                request = self.target(["#123456", "#FFCC00"], [1], [{"row": 2, "column": 2, "id": 2}])
                plan = self.prepare(request)
                self.assertEqual(plan["after"]["affected_cells"], [[2, 2]])

    def test_same_id_set_distinguishes_rgb_from_reassignment(self):
        colors = ["#000000", "#dd6600"]
        with patch.object(edit, "_prepare_raster", side_effect=AssertionError("solver")):
            plan = self.prepare(self.target(colors, [1, 2], []))
            self.assertEqual(plan["action"], "palette")
            edit.apply(self.root, plan)
        plan = self.prepare(self.target(colors[::-1], [2, 1], []))
        self.assertEqual(plan["after"]["definition"]["revision"], 2)
        self.assertEqual(len(plan["after"]["affected_cells"]), 8)
        edit.apply(self.root, plan)

    def test_middle_id_and_simultaneous_mapping(self):
        colors = ["#000000", "#dd6600", "#00ffff"]
        edit.apply(self.root, self.prepare(self.target(colors, [1, 2], [{"row": 2, "column": 2, "id": 3}])))
        request = self.target([colors[2], colors[0]], [2, 0, 1], [])
        plan = self.prepare(dict(request, profile="paired"))
        data = plan["after"]["definition"]
        self.assertEqual(data["solution"], [[2, 0, 2], [0, 1, 0], [2, 0, 2]])
        self.assertEqual(data["palette"], [{"id": 1, "color": "00ffff", "symbol": "A"},
                                            {"id": 2, "color": "000000", "symbol": "B"}])
        edit.apply(self.root, plan)

    def test_target_limits_and_invalid_assignments(self):
        colors = ["#000000", "#ffffff", "#ff0000", "#00ff00", "#0000ff", "#ffff00", "#00ffff", "#ff00ff"]
        matrix = [[1, 2, 3], [4, 5, 6], [7, 8, 0]]
        plan = self.prepare(self.target(colors, matrix=matrix))
        self.assertEqual(len(plan["after"]["assessment"]["pairs"]), 28)
        edit.apply(self.root, plan)
        request = self.target(colors, list(range(1, 9)), [])
        cell = {"row": 1, "column": 1, "id": 2}
        for change in (dict(colors=[]), dict(colors=colors+["#abcd00"]), dict(mapping=[1]),
                       dict(mapping=[0]*8), dict(cells=[cell, cell]), dict(matrix=matrix),
                       dict(cells=[dict(cell, row=True)]), dict(cells=[dict(cell, id=9)]),
                       dict(colors=colors[:-1]+["#000000"], cells=[dict(cell, row=3, column=3)])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.prepare(dict(request, **change))

    def test_missing_proof_invalid_clues_and_rollback(self):
        from tests.puzzle_production.current_fixtures import fingerprints
        before = fingerprints(self.root)
        with self.assertRaisesRegex(ValueError, "complete deduction proof"):
            self.prepare(self.target(["#000000"], matrix=[[1,0,0],[0,1,0],[0,0,1]]))
        plan = self.prepare(self.target(["#000000"], [1, 1], []))
        for field in ("clue", "proof", "preview"):
            bad = deepcopy(plan)
            if field == "clue":
                change = bad["changes"][self.path]
                data = json.loads(edit.unpack(change["new"]))
                data["rows"][0][0]["length"] = 1
                change["new"] = edit.pack(edit.encoded(data))
            elif field == "proof":
                bad["quality"]["proof_data"] = None
            else:
                bad["after"]["save"] = "preserved"
            bad.pop("plan_hash")
            bad["plan_hash"] = digest(bad)
            with self.subTest(field=field), self.assertRaises(ValueError):
                edit.apply(self.root, bad)
            self.assertEqual(before, fingerprints(self.root))

        def stop(phase, name=None):
            if phase == "after-target" and name == self.path:
                raise RuntimeError("interrupted")
        with patch.object(edit, "checkpoint", side_effect=stop), self.assertRaises(RuntimeError):
            edit.apply(self.root, plan)
        self.assertEqual(registry.recover(self.root)["status"], "rolled-back")
        self.assertEqual({k: v[0] for k, v in fingerprints(self.root).items()}, {k: v[0] for k, v in before.items()})
        self.assertEqual(edit.apply(self.root, plan)["status"], "updated")
