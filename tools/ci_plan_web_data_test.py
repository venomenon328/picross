"""Targeted PLAN-WEB CI checks, run explicitly by the data module."""
from contextlib import redirect_stdout
from datetime import date, timedelta
from io import StringIO
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile

import ci_modular as ci
from tools import test_plan_web as publication_tests
from server.plan_web import resolve_batch
from tools.ci_paths import IDEA_REQUESTS
from tools.plan_web import model, publication
from tools.puzzle_production import catalog_rating, current_content, puzzle_record
from tools.plan_web.idea_resolution import FORMAT, GitSource, parse_batch, validate_pr


class PlanWebData(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name)
        self.root = self.work / 'git'
        self.root.mkdir()
        self.git('init', '-q')
        self.git('config', 'user.name', 'test')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'core.autocrlf', 'false')
        self.enterContext(patch.dict(os.environ, {'PYTHONPATH': str(ci.ROOT)}))
        self.write('content/categories.json', {'format': 'picross-categories-v1',
                   'categories': [{'id': 'test', 'name': 'Test', 'order': 1}]})
        # git archive needs tracked pathspecs, even for this empty fixture inventory.
        self.write('.gitattributes', b'.placeholder export-ignore\n')
        for directory in ('content/puzzles', 'game/data/content', 'game/art/catalog'):
            self.write(directory + '/.placeholder', b'')
        for name in publication.STATIC - {'report.json'}:
            path = 'tools/plan_web/site/' + name
            self.write(path, (ci.ROOT / path).read_bytes())
        self.chapters = {
            'format': model.PLAN_FORMAT, 'produced': {},
            'targets': {'regular': 4, 'master': 1, 'miles': {'1': 2, '2': 2, '3': 1},
                        'roles': {'start': 1, 'junction': 1, 'way': 1, 'goal': 1, 'master': 1}},
            'chapters': [{'id': 'test', 'name': 'Region', 'kind': 'geographic', 'scope': 'Testgebiet'}],
        }
        self.write(model.PLAN, self.chapters)
        self.illustration = 'tools/plan_web/chapter-images/test.png'
        self.write(self.illustration, publication_tests.chapter_png())
        self.write('tools/plan_web/puzzles.json', {})
        header = ('# Ideen\n\n## Test\n\n<!-- category: test -->\n\n'
                  '| ID | Motiv | Rastergröße | Typ | Zusätzlicher Motivhinweis |\n'
                  '| --- | --- | --- | --- | --- |\n')
        self.write(model.IDEAS, (header + ''.join(
            f'| idee-{name} | {name} | 5 × 5 | monochrom | Testmotiv |\n'
            for name in ('neu', 'alt', 'offen', 'ohne'))).encode())
        ideas = model.read_candidates(self.root, {'test'})
        chapters = {'all': model.digest(model.chapter_data(self.chapters))}
        self.assessments = {
            'idee-' + name: {'basis': ideas['idee-' + name]['basis'], 'chapter_basis': chapters,
                            'outcome': status, 'note': 'Redaktioneller Testfall', 'matches': [], 'preferred': None,
                            'familiarity': None}
            for name, status in (('alt', 'no_fit'), ('offen', 'unresolved'), ('ohne', 'no_fit'))
        }
        self.assessments['idee-alt']['basis'] = '0' * 64
        self.write('tools/plan_web/candidates.json', self.assessments)
        self.source = self.commit('product head')

    def git(self, *args):
        return ci.git(*args, root=self.root)

    def commit(self, label):
        self.git('add', '-A')
        self.git('commit', '-qm', label)
        return self.git('rev-parse', 'HEAD')

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value if isinstance(value, bytes) else publication.encode(value))

    def run_data(self, name, *, tested=None, review=False, rows=None, source=None):
        source = source or self.source
        evidence = {'mode': 'none', 'expires': None, 'purpose': None}
        if review:
            evidence = {'mode': 'review', 'expires': (date.today() + timedelta(days=1)).isoformat(),
                        'files': {ci.PLAN_WEB_DATA: [ci.PLAN_WEB_REVIEW_FILE]}, 'purpose': 'Fixture review'}
        plan = {'tested_checkout': tested or source, 'source_head': source,
                'event': 'pull_request', 'base_commit': self.source,
                'package': {'evidence': evidence}}
        target = self.work / name
        ci.run_plan_web_data(plan, target, [] if rows is None else rows, root=self.root)
        return target

    def test_requested_preview_is_built_and_readable(self):
        target = self.run_data('preview', review=True)
        report = publication.decode((target / 'plan-web-review/report.json').read_bytes())
        self.assertEqual(report['snapshot']['commit'], self.source)
        image = target / 'plan-web-review/chapter-images/test.png'
        self.assertEqual(image.read_bytes(), publication_tests.chapter_png())
        self.assertEqual({row['id']: row['assessment']['status'] for row in report['candidates']},
                         {'idee-neu': 'unreviewed', 'idee-alt': 'stale',
                          'idee-offen': 'unresolved', 'idee-ohne': 'no_fit'})

    def test_delivered_ideas_and_chapters_are_no_test_input(self):
        # Without a requested preview even an unbuildable inventory stays unread.
        self.write('tools/plan_web/candidates.json', b'broken')
        rows = []
        target = self.run_data('without-preview', tested=self.commit('unfinished inventory'), rows=rows)
        self.assertEqual((rows, list(target.iterdir())), ([], []))

    def test_illustration_comes_from_the_bound_commit(self):
        chapter_basis = model.chapter_data(model.read_plan(self.root))
        changed = publication_tests.background_png(256, width=256)
        self.write(self.illustration, changed)
        updated = self.commit('change illustration only')
        (self.root / self.illustration).unlink()
        missing = self.commit('remove required illustration')
        self.write(self.illustration, b'uncommitted')
        self.assertEqual(model.chapter_data(model.read_plan(self.root)), chapter_basis)
        for label, checkout, expected in (('old', self.source, publication_tests.chapter_png()),
                                          ('new', updated, changed)):
            image = self.run_data(label, source=checkout, review=True) / 'plan-web-review/chapter-images/test.png'
            self.assertEqual(image.read_bytes(), expected)
        with redirect_stdout(StringIO()) as output, self.assertRaisesRegex(ValueError, 'plan-web-review failed'):
            self.run_data('without-illustration', source=missing, review=True)
        self.assertIn('Kapitelbild', output.getvalue())

    def test_report_backgrounds_use_only_the_bound_record_and_commit(self):
        identifier = 'pz-tasse'
        definition = f'game/data/content/{identifier}.json'
        definition_bytes = publication.encode({
            'id': identifier, 'width': 1, 'height': 1, 'solution': [[1]],
            'palette': [{'id': 1, 'color': '112233'}],
        })
        preview = f'game/art/catalog/{identifier}-ui100.png'
        preview_bytes = publication_tests.background_png(1, width=1)
        self.write(definition, definition_bytes)
        self.write(preview, preview_bytes)
        record = dict.fromkeys(puzzle_record.FIELDS)
        record.update(format=puzzle_record.FORMAT, id=identifier, name='Tasse',
                      category_id='test', mode='mono', visible=True,
                      definition=current_content.ref(definition, definition_bytes),
                      reveal={'catalog': {'profiles': [{'profile': 'catalog-ui100-v1',
                          'asset': current_content.ref(preview, preview_bytes), 'width': 1, 'height': 1}]}},
                      difficulty={'rating': {'method': 'picross-difficulty-orientation-v3',
                          'result': {'level': 1, 'metrics': {'pair_waves': 0}}}})
        path = puzzle_record.path(identifier)
        (self.root / 'content/puzzles/.placeholder').unlink()
        original_basis = None
        for status in ('none', 'standard', 'selected'):
            bg = f'game/art/backgrounds/{identifier}.png'
            selected = status == 'selected'
            raw = publication_tests.background_png(768)
            record['background'] = {'status': status, 'image_revision': 1,
                                    'asset': current_content.ref(bg, raw) if selected else None}
            self.write(path, puzzle_record.encode(record))
            if selected:
                self.write(bg, raw)
                self.write('game/art/backgrounds/ignored.txt', b'not a report resource')
            self.source = self.commit(status)
            if selected:
                self.write(bg, b'uncommitted')
            _, puzzles, _, _ = model.inputs(self.root)
            original_basis = original_basis or puzzles[identifier]
            self.assertEqual(puzzles[identifier], original_basis)
            target = self.run_data(status, review=True) / 'plan-web-review'
            _, report, _ = publication.validate(target, with_report=True)
            file = f'backgrounds/{identifier}.png'
            self.assertEqual(report['puzzles'][0]['background'], dict(
                status=status, file=file if selected else None, width=2304 if selected else None,
                height=768 if selected else None))
            if selected:
                self.assertEqual(list((target / 'backgrounds').iterdir()), [target / file])
                self.assertEqual((target / file).read_bytes(), raw)
            else:
                self.assertFalse((target / 'backgrounds').exists())

        wrong_hash = self.commit('wrong asset bytes')
        record['background']['asset']['file'] = 'game/art/backgrounds/pz-fremd.png'
        self.write(path, puzzle_record.encode(record))
        wrong_path = self.commit('foreign asset reference')
        record['background']['asset'] = current_content.ref(bg, raw)
        self.write(path, puzzle_record.encode(record))
        (self.root / bg).unlink()
        missing = self.commit('missing selected asset')
        for label, checkout, cause in (
            ('hash', wrong_hash, 'Dateibindung'), ('path', wrong_path, 'Fremde Referenz'),
            ('missing', missing, 'Missing catalog file'),
        ):
            with self.subTest(label=label), redirect_stdout(StringIO()) as output:
                with self.assertRaisesRegex(ValueError, 'plan-web-review failed'):
                    self.run_data(label, source=checkout, review=True)
                self.assertIn(cause, output.getvalue())

    def test_review_binds_the_product_head(self):
        self.chapters['chapters'][0]['scope'] = 'Erweitertes Testgebiet'
        self.write(model.PLAN, self.chapters)
        tested = self.commit('different test checkout')
        for checkout in (tested, self.source):
            with self.subTest(checkout=checkout):
                rows = []
                target = self.run_data('review-' + checkout, tested=checkout, review=True, rows=rows)
                original = publication.extract(target / ci.PLAN_WEB_REVIEW_FILE, target / 'extracted')
                self.assertEqual((original['commit'], original['kind']), (self.source, 'preview'))
                self.assertEqual([row['module'] for row in rows], ['plan-web-review'])

    def test_rejects_failed_or_incorrect_preview_outputs(self):
        command = ci.command

        def manipulate(args, *pos, **kwargs):
            command(args, *pos, **kwargs)
            archive = Path(args[-1])
            if fault == 'missing':
                archive.unlink()
                return
            bundle = archive.with_suffix('')
            publication.extract(archive, bundle)
            report_path = bundle / 'report.json'
            if fault == 'tampered':
                report_path.write_bytes(report_path.read_bytes() + b' ')
            else:
                report = publication.decode(report_path.read_bytes())
                report['snapshot'][fault] = {'commit': 'f' * 40, 'kind': 'main'}[fault]
                report_path.write_bytes(publication.encode(report))
                manifest = bundle / publication.MANIFEST
                manifest.unlink()
                manifest.write_bytes(publication.encode(publication.manifest_for(bundle, report['snapshot'])))
            with ZipFile(archive, 'w') as target:
                for path in sorted(bundle.rglob('*')):
                    if path.is_file():
                        target.write(path, path.relative_to(bundle).as_posix())

        for fault, error in (('missing', FileNotFoundError), ('tampered', ValueError),
                             ('commit', ValueError), ('kind', ValueError)):
            with self.subTest(fault=fault), patch.object(ci, 'command', side_effect=manipulate):
                with self.assertRaisesRegex(error, {
                    'missing': 'plan-web-preview.zip', 'tampered': 'Dateibindung',
                    'commit': 'Wrong PLAN-WEB preview', 'kind': 'Wrong PLAN-WEB preview',
                }[fault]):
                    self.run_data(fault, review=True)

    def test_rejects_invalid_reference_and_missing_required_data(self):
        self.assessments['idee-fremd'] = self.assessments['idee-offen']
        self.write('tools/plan_web/candidates.json', self.assessments)
        invalid = self.commit('unknown idea reference')
        (self.root / 'tools/plan_web/candidates.json').unlink()
        missing = self.commit('missing assessments file')
        for name, checkout, cause in (
            ('invalid-input', invalid, 'Unbekannte Kennungen in candidates: idee-fremd'),
            ('missing-input', missing, 'Missing catalog file: tools/plan_web/candidates.json'),
        ):
            with self.subTest(name=name), redirect_stdout(StringIO()) as output:
                with self.assertRaisesRegex(ValueError, 'plan-web-review failed'):
                    self.run_data(name, source=checkout, review=True)
                self.assertIn(cause, output.getvalue())

    def batch_file(self, *decisions):
        identifier = str(uuid4())
        path = f'{IDEA_REQUESTS}/{identifier}.json'
        data = dict(format=FORMAT, batch_id=identifier, observed_data_head='a' * 40, decisions=list(decisions))
        self.write(path, data)
        return path, data

    def decision(self, status='rejected', **result):
        return dict(entry_id=str(uuid4()), operation_id=str(uuid4()), expected_revision=1,
                    status=status, resolution=result or dict(reason='Redaktioneller Testfall'))

    def test_squash_range_and_bound_recovery(self):
        accepted = self.decision('accepted', candidate_id='idee-neu')
        duplicate = self.decision('duplicate', kind='candidate', id='idee-offen', reason='Dasselbe Motiv')
        candidate = model.read_candidates(self.root, {'test'})['idee-neu']
        self.assessments['idee-neu'] = self.assessments['idee-offen'] | {'basis': candidate['basis']}
        self.write('tools/plan_web/candidates.json', self.assessments)
        path, batch = self.batch_file(accepted, duplicate, self.decision())
        authored = self.commit('PR head')
        self.git('reset', '--soft', self.source)
        squash = self.commit('Squash integration')
        _, second = self.batch_file(self.decision())
        pushed = self.commit('Decision-only integration')
        self.run_data('with-resolutions', tested=pushed)
        self.write('unrelated.txt', b'other change\n')
        later = self.commit('A later main advance')
        source = GitSource(self.root, later)
        repo = 'venomenon328/picross'
        payload = dict(repository=dict(full_name=repo), ref=resolve_batch.MAIN_REF, before=self.source,
                       after=pushed, created=False, forced=False, deleted=False)
        detect = resolve_batch.event_batches
        batches = detect(source, repo, 'push', resolve_batch.MAIN_REF, pushed, payload)
        self.assertEqual([(b.identifier, b.integration) for b in batches],
                         [(batch['batch_id'], squash), (second['batch_id'], pushed)])
        self.assertNotEqual(squash, authored)
        request = batches[0].requests[0]
        self.assertEqual(request['resolution']['integration_commit'], squash)
        self.assertEqual(request['operation_id'], accepted['operation_id'])
        self.assertEqual(detect(source, repo, 'push', resolve_batch.MAIN_REF, later,
                                payload | {'before': pushed, 'after': later}), ())
        for event, ref, data in (
            ('pull_request', resolve_batch.MAIN_REF, payload),
            ('push', 'refs/heads/plan-web-data', payload),
            ('push', resolve_batch.MAIN_REF, payload | {'forced': True}),
            ('push', resolve_batch.MAIN_REF, payload | {'before': authored}),
        ):
            with self.subTest(event=event, ref=ref, data=data), self.assertRaises(ValueError):
                detect(source, repo, event, ref, pushed, data)
        recovery = dict(repository=payload['repository'],
                        inputs=dict(batch_id=batch['batch_id'], integration_main=squash))
        self.assertEqual(detect(source, repo, 'workflow_dispatch', resolve_batch.MAIN_REF, later, recovery), batches[:1])
        (self.root / path).unlink()
        withdrawn = self.commit('Remove completed or withdrawn batch')
        source = GitSource(self.root, withdrawn)
        self.assertEqual(detect(source, repo, 'push', resolve_batch.MAIN_REF, withdrawn,
                                payload | {'before': later, 'after': withdrawn}), ())
        with self.assertRaisesRegex(ValueError, 'withdrawn'):
            detect(source, repo, 'workflow_dispatch', resolve_batch.MAIN_REF, withdrawn, recovery)
        self.write(path, batch)
        reused = self.commit('Try to reuse the batch UUID')
        with self.assertRaisesRegex(ValueError, 'already used'):
            detect(GitSource(self.root, reused), repo, 'push', resolve_batch.MAIN_REF, reused,
                   payload | {'before': withdrawn, 'after': reused})

    def test_static_rejects_invalid_schema_modes_or_references(self):
        valid = self.decision()
        path, batch = self.batch_file(valid)
        integration = self.source
        for change in (
            {'format': 'unknown'}, {'batch_id': str(uuid4())}, {'repo': 'elsewhere'},
            {'decisions': []}, {'decisions': [valid, valid | {'operation_id': str(uuid4())}]},
            {'decisions': [valid, valid | {'entry_id': str(uuid4())}]},
            {'decisions': [valid | {'expected_revision': True}]},
            {'decisions': [valid | {'resolution': {'reason': '   '}}]},
        ):
            with self.subTest(change=change), self.assertRaises((ValueError, KeyError, TypeError)):
                parse_batch(publication.encode(batch | change), batch['batch_id'], integration)
        for row in (self.decision('accepted', candidate_id='idee-alt'),
                    self.decision('accepted', candidate_id='idee-offen', integration_commit='a' * 40),
                    self.decision('duplicate', kind='puzzle', id='pz-fremd', reason='Test')):
            self.write(path, batch | {'decisions': [row]})
            bad = self.commit('Invalid main reference')
            with self.assertRaisesRegex(ValueError, 'Invalid main reference|Historical integration'):
                validate_pr(self.root, integration, bad)
        self.git('add', path)
        self.git('update-index', '--chmod=+x', path)
        self.git('commit', '-qm', 'Executable batch')
        with self.assertRaisesRegex(ValueError, 'path, mode'):
            validate_pr(self.root, integration, self.git('rev-parse', 'HEAD'))
        self.git('restore', '--worktree', '--', path)
        self.git('switch', '--detach', integration)
        self.write(f'{IDEA_REQUESTS}/bad.json', batch)
        with self.assertRaisesRegex(ValueError, 'path, mode'):
            validate_pr(self.root, integration, self.commit('Wrong filename'))

    def test_actions_entrypoints_bind_gate_to_writer_without_a_live_token(self):
        _, request = self.batch_file(self.decision())
        head = self.commit('Decision-only integration')
        self.git('update-ref', 'refs/remotes/origin/main', head)
        event_file, output = self.work / 'push.json', self.work / 'actions-output'
        repo = 'venomenon328/picross'
        event = dict(repository=dict(full_name=repo), ref=resolve_batch.MAIN_REF, before=self.source,
                     after=head, created=False, forced=False, deleted=False)
        env = dict(GITHUB_REPOSITORY=repo, GITHUB_EVENT_NAME='push', GITHUB_REF=resolve_batch.MAIN_REF,
                   GITHUB_SHA=head, GITHUB_EVENT_PATH=str(event_file), GITHUB_OUTPUT=str(output),
                   GITHUB_STEP_SUMMARY=str(self.work / 'summary'), PLAN_WEB_RESOLUTION_ENABLED='false',
                   PLAN_WEB_ACTIONS_TOKEN='')
        event_file.write_bytes(publication.encode(event))
        with patch.object(resolve_batch.Path, 'cwd', return_value=self.root), patch.dict(os.environ, env), \
                patch.object(resolve_batch, 'GitHub') as provider, redirect_stdout(StringIO()) as log:
            with patch.object(sys, 'argv', ['resolve_batch', 'detect']):
                with self.assertRaisesRegex(ValueError, 'awaits operator activation'):
                    resolve_batch.main()
                self.assertFalse(output.exists())
                os.environ['PLAN_WEB_RESOLUTION_ENABLED'] = 'true'
                self.assertEqual(resolve_batch.main(), 0)
            gate = dict(row.split('=', 1) for row in output.read_text().splitlines())
            self.assertEqual(gate['has_batches'], 'true')
            with patch.object(sys, 'argv', ['resolve_batch', 'write']):
                os.environ['PLAN_WEB_BATCH_BINDING'] = '0' * 64
                with self.assertRaisesRegex(ValueError, 'differs from the read-only gate'):
                    resolve_batch.main()
                os.environ['PLAN_WEB_BATCH_BINDING'] = gate['binding']
                self.assertEqual(resolve_batch.main(), 1)
            provider.assert_not_called()
        self.assertIn(request['batch_id'], log.getvalue())
        self.assertIn('credential_missing', log.getvalue())


if __name__ == '__main__':
    unittest.main()
