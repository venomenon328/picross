"""Targeted PLAN-WEB CI checks using small committed editorial inputs."""
from contextlib import redirect_stdout
from datetime import date, timedelta
from io import StringIO
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import ci_modular as ci
from tools.plan_web import model, publication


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
            'format': 'picross-plan-web-v1', 'produced': {},
            'targets': {'regular': 1, 'master': 1, 'groups': [
                {'kind': 'regular', 'count': 1, 'stars': 0}, {'kind': 'master', 'count': 1, 'stars': 1},
            ]},
            'chapters': [{'id': 'test', 'name': 'Region', 'kind': 'geographic', 'scope': 'Testgebiet'}],
        }
        self.write(model.PLAN, self.chapters)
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
                            'outcome': status, 'note': 'Redaktioneller Testfall', 'matches': [], 'preferred': None}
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

    def run_data(self, name, *, tested=None, review=False, rows=None):
        evidence = {'mode': 'none', 'expires': None, 'purpose': None}
        if review:
            evidence = {'mode': 'review', 'expires': (date.today() + timedelta(days=1)).isoformat(),
                        'files': {ci.PLAN_WEB_DATA: [ci.PLAN_WEB_REVIEW_FILE]}, 'purpose': 'Fixture review'}
        plan = {'tested_checkout': tested or self.source, 'source_head': self.source,
                'package': {'evidence': evidence}}
        target = self.work / name
        ci.run_plan_web_data(plan, target, [] if rows is None else rows, root=self.root)
        return target

    def test_build_and_read_real_report_without_evidence(self):
        target = self.run_data('without-upload')
        report = publication.decode((target / 'plan-web-data/report.json').read_bytes())
        self.assertEqual(report['snapshot']['commit'], self.source)
        self.assertEqual({row['id']: row['assessment']['status'] for row in report['candidates']},
                         {'idee-neu': 'unreviewed', 'idee-alt': 'stale',
                          'idee-offen': 'unresolved', 'idee-ohne': 'no_fit'})
        self.assertFalse((target / ci.PLAN_WEB_REVIEW_FILE).exists())

    def test_review_binds_the_product_head_and_reuses_identical_checkouts(self):
        self.chapters['chapters'][0]['scope'] = 'Erweitertes Testgebiet'
        self.write(model.PLAN, self.chapters)
        tested = self.commit('different test checkout')
        for checkout, commands in ((tested, ['plan-web-data', 'plan-web-review']),
                                   (self.source, ['plan-web-data'])):
            with self.subTest(checkout=checkout):
                rows = []
                target = self.run_data('review-' + checkout, tested=checkout, review=True, rows=rows)
                snapshot = publication.validate(target / 'plan-web-data')
                self.assertEqual((snapshot['commit'], snapshot['kind']), (checkout, 'preview'))
                original = publication.extract(target / ci.PLAN_WEB_REVIEW_FILE, target / 'extracted')
                self.assertEqual((original['commit'], original['kind']), (self.source, 'preview'))
                self.assertEqual([row['module'] for row in rows], commands)

    def test_rejects_failed_or_incorrect_preview_outputs(self):
        command = ci.command

        def manipulate(args, *pos, **kwargs):
            command(args, *pos, **kwargs)
            bundle = Path(args[-1])
            if fault == 'missing':
                shutil.rmtree(bundle)
                return
            report_path = bundle / 'report.json'
            if fault == 'tampered':
                report_path.write_bytes(report_path.read_bytes() + b' ')
                return
            report = publication.decode(report_path.read_bytes())
            report['snapshot'][fault] = {'commit': 'f' * 40, 'kind': 'main'}[fault]
            report_path.write_bytes(publication.encode(report))
            manifest = bundle / publication.MANIFEST
            manifest.unlink()
            manifest.write_bytes(publication.encode(publication.manifest_for(bundle, report['snapshot'])))

        for fault, error in (('missing', FileNotFoundError), ('tampered', ValueError),
                             ('commit', ValueError), ('kind', ValueError)):
            with self.subTest(fault=fault), patch.object(ci, 'command', side_effect=manipulate):
                with self.assertRaisesRegex(error, {
                    'missing': 'manifest.json', 'tampered': 'Dateibindung',
                    'commit': 'Wrong PLAN-WEB preview', 'kind': 'Wrong PLAN-WEB preview',
                }[fault]):
                    self.run_data(fault)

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
                with self.assertRaisesRegex(ValueError, 'plan-web-data failed'):
                    self.run_data(name, tested=checkout)
                self.assertIn(cause, output.getvalue())


if __name__ == '__main__':
    unittest.main()
