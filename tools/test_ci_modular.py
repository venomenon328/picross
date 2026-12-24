"""Small permanent contract tests; no engine, browser, network or archived evidence."""
import copy
from datetime import date
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import ci_modular as ci

REPO = 'venomenon328/picross'
PLAN = ci.ci_plan.plan_path(REPO, 'fix/test')


BACKGROUND_PATHS = ('content/puzzles/pz-synthetic.json',
                    'game/art/backgrounds/pz-synthetic.png',
                    'game/art/backgrounds/pz-synthetic.txt')


def package():
    return {'format': ci.FORMAT, 'issue': 'https://github.com/venomenon328/picross/issues/517',
            'package': 'contract-test', 'modules': ['native.history'], 'purpose': 'Save roundtrip',
            'omitted': 'No changed visual or production behavior', 'test_changes': [],
            'core_change': None, 'evidence': {'mode': 'none', 'purpose': None, 'expires': None}}


class PackageContract(unittest.TestCase):
    def test_catalog_parts_are_explicit_and_disjoint(self):
        pages, info = 'native.catalog.pages', 'native.catalog.information'
        full = 'native.catalog'
        for modules in ([], [pages], [info], [full], [pages, info], ['native.export', pages, info]):
            plan = dict(modules=modules, player={'required': True})
            self.assertEqual(ci.execution_parts(plan), ([] if 'native.export' in modules else ['player']) + modules)
            for part in modules:
                selection = ci.execution_plan(plan, part)
                self.assertEqual(ci.legacy_binding(selection)['native_groups'], [part.removeprefix('native.')])
            for other in {pages, info, full} - set(modules):
                with self.assertRaises(ValueError):
                    ci.execution_plan(plan, other)
        for modules in ([full, pages], [info, full], [pages, pages], [info, info],
                        [pages + ',information'], ['native.catalog.rest'], ['native.catalog.kk']):
            with self.assertRaises(ValueError):
                self.validate(dict(package(), modules=modules))

    def test_full_catalog_splits_only_for_pr_plans_without_evidence(self):
        split = ['native.catalog.split-a', 'native.catalog.split-b']
        review = {'mode': 'review', 'purpose': 'Reviewer', 'expires': '2999-01-01', 'files': {'native.catalog': ['x']}}
        def plan(modules, *, event='pull_request', evidence=None, player=True):
            return {'event': event, 'modules': modules, 'player': {'required': player},
                    'package': {'modules': modules, 'evidence': evidence or {'mode': 'none'}}}
        for modules, event, evidence, parts in [
                ([], 'pull_request', None, ['player']),
                (['native.catalog'], 'pull_request', None, ['player', *split]),
                (['tools.ci', 'native.core', 'native.catalog', 'native.export'], 'pull_request', None,
                 ['tools.ci', 'native.core', *split, 'native.export']),
                (['native.catalog.pages', 'native.catalog.information'], 'pull_request', None,
                 ['player', 'native.catalog.pages', 'native.catalog.information']),
                (['native.catalog'], 'pull_request', review, ['player', 'native.catalog']),
                (['native.catalog'], 'pull_request', {'mode': 'failure'}, ['player', 'native.catalog']),
                (['native.catalog'], 'workflow_dispatch', None, ['player', 'native.catalog']),
                ([], 'push', None, ['source'])]:
            with self.subTest(modules=modules, event=event, evidence=evidence):
                selection = plan(modules, event=event, evidence=evidence, player=event != 'push')
                self.assertEqual(ci.execution_parts(selection), parts)
                for part in parts:
                    execution = ci.execution_plan(selection, part)
                    if part in split:
                        group = part.removeprefix('native.')
                        self.assertEqual(execution['modules'], [part])
                        self.assertFalse(execution['player']['required'])
                        self.assertEqual(ci.legacy_binding(execution)['native_groups'], [group])
                        self.assertTrue(ci.setup_flags(execution)['toolchain'])
                for other in {*split, 'native.catalog'} - set(parts):
                    with self.assertRaises(ValueError):
                        ci.execution_plan(selection, other)
        # Internal halves are never plan or dispatch values, alone or mixed.
        for modules in ([split[0]], split, ['native.catalog', split[1]], ['native.catalog.split-c']):
            with self.assertRaises(ValueError):
                self.validate(dict(package(), modules=modules))
            with self.assertRaises(ValueError):
                ci.selected_modules(modules)

    def test_gate_requires_the_exact_bound_matrix(self):
        workflow = (ci.ROOT/'.github/workflows/ci-modular.yml').read_text(encoding='utf-8')
        self.assertIn('part: ${{ fromJSON(needs.docs.outputs.parts) }}', workflow)
        gate = workflow.split('  ci-required:', 1)[1].split('  review-attachment:', 1)[0]
        self.assertIn('uses: actions/checkout@', gate)
        self.assertIn('python3 tools/ci_modular.py gate --binding "$CI_PLAN_BINDING"', gate)
        self.assertNotIn('permissions', gate)
        plan = {'event': 'pull_request', 'modules': ['tools.ci', 'native.catalog'], 'player': {'required': True},
                'package': {'modules': ['tools.ci', 'native.catalog'], 'evidence': {'mode': 'none'}}}
        binding = ci.hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
        parts = ['player', 'tools.ci', 'native.catalog.split-a', 'native.catalog.split-b']
        self.assertEqual(ci.gate(plan, binding, json.dumps(parts), 'success', 'success'), parts)
        for matrix in ([], parts[:-1], parts + parts[-1:], parts[:2] + parts[:1:-1], parts + ['native.core'],
                       ['player', 'tools.ci', 'native.catalog'], parts[:2] + ['native.catalog'] + parts[2:]):
            with self.subTest(matrix=matrix), self.assertRaises(ValueError):
                ci.gate(plan, binding, json.dumps(matrix), 'success', 'success')
        for core, result in [('failure', 'success'), ('', 'success')] + [
                ('success', status) for status in ('failure', 'cancelled', 'skipped', '')]:
            with self.subTest(core=core, result=result), self.assertRaises(ValueError):
                ci.gate(plan, binding, json.dumps(parts), core, result)
        for wrong in ('', 'f' * 64):
            with self.assertRaises(ValueError):
                ci.gate(plan, wrong, json.dumps(parts), 'success', 'success')
        with self.assertRaises(ValueError):
            ci.gate(plan, binding, '{"a": 1, "a": 2}', 'success', 'success')

    def test_only_canonical_plan_paths_are_build_free(self):
        for path in (PLAN, PLAN.upper(), PLAN + '/file', ci.ci_plan.LEGACY, '.ci/plans/bad.json'):
            self.assertFalse(ci.content_path(path))
            self.assertEqual(ci.player_requirement([path], [], event='pull_request')['required'], path != PLAN)
        self.assertTrue(ci.player_requirement([PLAN], [], event='pull_request', nonregular=[PLAN])['required'])

    def test_main_builds_the_player_only_on_manual_dispatch(self):
        for paths, nonregular in ((['game/main.gd'], []), (['unknown.json'], []), ([], []), (['README.md'], ['README.md'])):
            with self.subTest(paths=paths):
                player = ci.player_requirement(paths, [], event='push', nonregular=nonregular)
                self.assertFalse(player['required'])
                self.assertEqual(ci.execution_parts({'player': player, 'modules': []}), ['source'])
                for event in ('pull_request', 'workflow_dispatch'):
                    self.assertTrue(ci.player_requirement(paths, [], event=event, nonregular=nonregular)['required'])

    def test_sync_server_selection_and_results(self):
        plan = dict(modules=['sync.server'], player={'required': True}, source_head='a'*40,
                    base_commit='b'*40, tested_checkout='c'*40, run_id='12', run_attempt='1')
        self.assertEqual(ci.execution_parts(plan), ['player', 'sync.server'])
        # Real Godot clients run against the service: the part restores the pinned toolchain.
        self.assertTrue(ci.setup_flags(ci.execution_plan(plan, 'sync.server'))['toolchain'])
        path = 'server/save_sync/sync/api.py'
        def required(paths, **options):
            return ci.player_requirement(paths, ['sync.server'], event='pull_request', **options)['required']
        self.assertFalse(required([path, PLAN, 'docs/game/SAVE_SYNC.md']))
        self.assertTrue(required([path, 'tools/shared.py']))
        self.assertTrue(required([path, 'content/puzzles/pz-test.json']))
        self.assertTrue(required([path], nonregular=[path]))
        binding = {k: v for k, v in plan.items() if k not in ('modules', 'player')}
        expected = {f'SYNC-A-{n:02}': 'passed' for n in range(1, 10)}
        ci.validate_sync_result(plan, {'binding': binding, 'results': expected})
        for bad in ({}, dict(list(expected.items())[1:]), dict(expected, **{'SYNC-A-01':'skipped'}),
                    dict(expected, **{'SYNC-A-03':'failed'})):
            with self.assertRaises(ValueError):
                ci.validate_sync_result(plan, {'binding': binding, 'results': bad})
        with self.assertRaises(ValueError):
            ci.validate_sync_result(plan, {'binding': dict(binding, tested_checkout='d'*40), 'results': expected})

    def test_execution_parts_cover_exact_selection_and_reuse_export_player(self):
        plan = {'modules': ['production.catalog', 'tools', 'native.core', ci.PLAN_WEB_DATA],
                'player': {'required': True, 'reason': 'Code change'}}
        parts = ci.execution_parts(plan)
        self.assertEqual(parts, ['player', 'tools', ci.PLAN_WEB_DATA, 'native.core', 'production.catalog'])
        original = copy.deepcopy(plan)
        for part in parts:
            selected = ci.execution_plan(plan, part)
            self.assertEqual(selected['modules'], [] if part == 'player' else [part])
            self.assertEqual(selected['player']['required'], part == 'player')
        self.assertEqual(plan, original)
        for part in ('source', 'native.graphics', 'production.images', '', 'tools,production.catalog'):
            with self.assertRaises(ValueError): ci.execution_plan(plan, part)
        plan['modules'].append('native.export')
        self.assertNotIn('player', ci.execution_parts(plan))
        self.assertTrue(ci.execution_plan(plan, 'native.export')['player']['required'])
        self.assertEqual(ci.execution_parts({'modules': [], 'player': {'required': False}}), ['source'])
        with self.assertRaises(ValueError):
            ci.execution_parts({'modules': ['tools', 'tools'], 'player': {'required': False}})

    def validate(self, value, paths=()):
        return ci.validate_package(value, paths, repository='venomenon328/picross', today=date(2026, 11, 5))

    def test_planning_data_part_requests_no_player_or_dependency_install(self):
        plan = {'modules': [ci.PLAN_WEB_DATA], 'player': {'required': True}}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'outputs'
            with patch.object(ci, 'load_plan', return_value=plan), patch.object(ci, 'summary'), \
                 patch.dict(os.environ, {'GITHUB_OUTPUT': str(output)}), \
                 patch.object(sys, 'argv', ['ci_modular.py', 'plan', '--part', ci.PLAN_WEB_DATA]):
                self.assertEqual(ci.main(), 0)
            values = dict(line.split('=', 1) for line in output.read_text().splitlines())
        self.assertEqual(json.loads(values['parts']), ['player', ci.PLAN_WEB_DATA])
        self.assertEqual(values['modules'], ci.PLAN_WEB_DATA)
        for flag in ('player', 'toolchain', 'images', 'cryptography', 'delivery'):
            self.assertEqual(values[flag], 'false', flag)

    def test_tool_groups_route_exact_parts_and_setup(self):
        modules = ['tools.plan_web.generator', 'tools.plan_web.writes', 'tools.pw.remote',
                   'tools.pw.workspace', 'tools.pw.publication', 'tools.editor',
                   'tools.updates', 'tools.production', 'tools.ci']
        plan = {'modules': [ci.PLAN_WEB_DATA, *modules], 'player': {'required': True}}
        self.assertEqual(ci.execution_parts(plan), ['player', ci.PLAN_WEB_DATA, *modules])
        for part in [ci.PLAN_WEB_DATA, *modules]:
            with self.subTest(part=part):
                selected = ci.execution_plan(plan, part)
                self.assertEqual(selected['modules'], [part])
                self.assertEqual(ci.setup_flags(selected), {
                    'player': False, 'toolchain': False, 'delivery': False,
                    'images': part in modules[2:], 'cryptography': part == 'tools.updates',
                })
                self.assertFalse(ci.player_requirement([PLAN], [part], event='pull_request')['required'])
        for part in modules:
            with self.subTest(overlap=part), self.assertRaisesRegex(ValueError, 'tools already includes'):
                ci.selected_modules(['tools', part])
        self.assertEqual(ci.selected_modules(['tools', ci.PLAN_WEB_DATA]), ['tools', ci.PLAN_WEB_DATA])
        self.assertEqual(ci.setup_flags(ci.execution_plan(plan, 'player')), {
            'player': True, 'toolchain': True, 'delivery': False, 'images': True, 'cryptography': False,
        })
        self.assertEqual(ci.setup_flags({'modules': ['tools'], 'player': {'required': False}}), {
            'player': False, 'toolchain': False, 'delivery': False, 'images': True, 'cryptography': True,
        })

    def test_part_executes_only_its_work_but_reports_the_original_full_binding(self):
        plan = {'source_head': 'a'*40, 'base_commit': 'b'*40, 'tested_checkout': 'c'*40,
                'run_attempt': '1', 'modules': ['tools', 'production.catalog'],
                'player': {'required': False}, 'package': package()}
        for failing in (False, True):
            with self.subTest(failing=failing), tempfile.TemporaryDirectory() as directory:
                with patch.object(ci, 'command', side_effect=ValueError('actual module failure') if failing else None) as command, \
                     patch.object(ci, 'summary'), patch.object(ci, 'git', side_effect=['', 'c'*40]), \
                     patch.dict(os.environ, {'GITHUB_OUTPUT': ''}):
                    report = ci.execute(plan, Path(directory)/'output', Path(directory)/'cache', part='tools')
                self.assertEqual(report['accepted'], not failing)
                self.assertEqual([call.args[1] for call in command.call_args_list], ['tools'])
                self.assertEqual(report['binding'], plan)
                self.assertEqual(report['execution']['modules'], ['tools'])

    def test_empty_modules_are_a_valid_explicit_core_only_decision(self):
        p = package(); p['modules'] = []
        self.assertEqual(self.validate(p)['modules'], [])

    def test_core_paths_are_repository_relative_posix_paths_on_this_platform(self):
        self.assertIn('tools/ci_modular.py', ci.CORE_PATHS)
        for path in ci.CORE_PATHS:
            with self.subTest(path=path):
                self.assertFalse(Path(path).is_absolute())
                self.assertNotIn('\\', path)
                self.assertTrue((ci.ROOT / path).is_file())

    def test_current_view_exception_is_exact_and_never_hides_development(self):
        valid = [f'content/authoring/{identity}/current-view.json'
                 for identity in ('pz-synthetic', 'pz-0', 'pz-' + 'a' * 60)]
        invalid = [
            'content/authoring/pz-synthetic/Current-view.json',
            'content/authoring/pz-synthetic/current-view.JSON',
            'content/authoring/pz-Synthetic/current-view.json',
            'content/authoring/PZ-synthetic/current-view.json',
            'content/authoring/pz-/current-view.json',
            'content/authoring/pz-' + 'a' * 61 + '/current-view.json',
            'content/authoring/pz-bad_id/current-view.json',
            'content/authoring/current-view.json',
            'content/authoring//current-view.json',
            'content/authoring/pz-synthetic/current-view.txt',
            'content/authoring/pz-synthetic/current-view.json.py',
            'content/authoring/pz-synthetic/current-view.json/',
            'content/authoring/pz-synthetic/r01/current-view.json',
            'content/authoring/pz-synthetic/current-view.json/extra.json',
            'content/authoring/pz-synthetic/../current-view.json',
            'content/authoring/pz-synthetic/./current-view.json',
            'content/authoring//pz-synthetic/current-view.json',
            r'content/authoring/pz-synthetic\current-view.json',
            'content/packages/pz-synthetic/current-view.json',
            'content/authoring/pz-synthetic/unknown.json',
        ]
        for path in valid + invalid:
            with self.subTest(path=path):
                self.assertEqual(ci.content_path(path), path in valid)
                self.assertEqual(ci.player_requirement([path, PLAN], [], event='pull_request')['required'],
                                 path in invalid)
        pointer = valid[0]
        for path in ('tools/ci_modular.py', 'tools/ci_paths.py', 'tools/helper.py',
                     '.github/workflows/ci-modular.yml', 'game/main.gd'):
            with self.subTest(path=path):
                self.assertTrue(ci.player_requirement([pointer, path], [], event='pull_request')['required'])
        for modules in (['native.core'], ['preflight'], ['delivery']):
            self.assertTrue(ci.player_requirement([pointer], modules, event='pull_request')['required'])
        self.assertTrue(ci.player_requirement([pointer], [], event='workflow_dispatch')['required'])
        self.assertTrue(ci.player_requirement([pointer], [], event='pull_request', nonregular=[pointer])['required'])

    def test_player_exception_is_diff_bound_and_never_hides_development(self):
        cases = [
            (['README.md', PLAN], [], False),
            (['docs/workflow/Entwicklungsworkflow_Cheat-Sheet.html'], [], False),
            (['content/authoring/pz-test/r1/package.zip'], [], False),
            (['content/puzzles/pz-test.json', 'content/packages/pz-test/r1/manifest.json',
              'game/data/content/test.json', 'game/art/content/test.png', 'docs/CI_POLICY.md', PLAN], [], False),
            (['content/puzzles/pz-test.json'], ['production.images'], False),
            (['README.md'], ['tools'], False),
            (['README.md'], ['native.history'], True),
            (['README.md'], ['preflight'], True),
            (['README.md'], ['delivery'], True),
            (['README.md', 'game/main.gd'], [], True),
            (['content/puzzles/pz-test.json', 'tools/puzzle_production/solver.py'], [], True),
            (['.github/workflows/ci-modular.yml'], [], True),
            (['docs/helper.py'], [], True),
            (['examples/rp1/SELECTION.md'], [], True),
            (['game/art/shared.svg'], [], True),
            (['game/data/content/new.gd'], [], True),
            (['unknown'], [], True),
            ([], [], True),
        ]
        cases += [([path], [], False) for path in BACKGROUND_PATHS]
        cases += [(list(BACKGROUND_PATHS), modules, False)
                  for modules in ([], ['tools'], ['production.images'])]
        cases += [([f'{prefix}/{identity}.{suffix}'], [], False)
                  for prefix, suffix in (('content/puzzles', 'json'), ('game/art/backgrounds', 'png'),
                                         ('game/art/backgrounds', 'txt'))
                  for identity in ('pz-0', 'pz-' + 'a' * 60)]
        cases += [(list(BACKGROUND_PATHS), [module], True)
                  for module in ('preflight', 'delivery', *(f'native.{group}' for group in ci.NATIVE))]
        cases += [(list(BACKGROUND_PATHS) + [path], [], True) for path in (
            'content/puzzles/pz-.json', 'content/puzzles/pz-Upper.json',
            'content/puzzles/pz-bad_id.json', 'content/puzzles/pz-' + 'a' * 61 + '.json',
            'content/puzzles/pz-synthetic/record.json', 'content/puzzles/../pz-synthetic.json',
            'content/puzzles/pz-synthetic.json/', 'content/puzzles/pz-synthetic.json.py',
            'content/puzzles/pz-synthetic.JSON', 'content/puzzles/pz-synthetic.png',
            'game/art/backgrounds/pz-synthetic.json', 'game/art/backgrounds/pz-synthetic.PNG',
            'game/art/backgrounds/pz-synthetic.png.import', 'game/art/backgrounds/pz-synthetic.gdshader',
            'game/art/backgrounds/loader.gd', 'game/data/background-capability.json',
            'game/art/backgrounds/shared.png', 'game/art/book/paper.png',
            'tools/ci_paths.py', 'tools/puzzle_production/solver.py',
            '.github/workflows/ci-modular.yml', 'game/main.gd', 'unknown.json')]
        for paths, modules, expected in cases:
            with self.subTest(paths=paths, modules=modules):
                self.assertEqual(ci.player_requirement(paths, modules, event='pull_request')['required'], expected)
        self.assertTrue(ci.player_requirement(['README.md'], [], event='workflow_dispatch')['required'])
        self.assertTrue(ci.player_requirement(['README.md'], [], event='pull_request', nonregular=['README.md'])['required'])
        self.assertTrue(ci.player_requirement(BACKGROUND_PATHS, [], event='workflow_dispatch')['required'])

    def test_isolated_python_test_build_boundary(self):
        tests = ['tools/test_production_inbox.py', 'tests/puzzle_production/test_current_authoring.py']
        paths = tests + ['docs/guide.md', PLAN]
        for extra in ('tools/sub/test_x.py', 'tools/test_.py', 'tools/test_bad-name.py',
                      'tools/test_é.py', 'tools/test_x.PY', 'tests/test_x.py', 'tools/x_test.py',
                      'game/tests/test_x.py', 'game/main.gd', 'tools/build_main_player.py',
                      'tools/ci_modular.py', '.github/workflows/ci-modular.yml', 'unknown',
                      'server/app.py', 'content/categories.json', 'tools/plan_web/puzzles.json'):
            with self.subTest(extra=extra):
                self.assertTrue(ci.player_requirement(paths + [extra], [], event='pull_request')['required'])
        for modules, parts in [([], ['source']), (['tools.pw.workspace', 'production.adapter'],
                                                   ['tools.pw.workspace', 'production.adapter']),
                               (['native.export'], ['native.export'])]:
            player = ci.player_requirement(paths, modules, event='pull_request')
            self.assertEqual(player['required'], 'native.export' in modules)
            self.assertEqual(ci.execution_parts(dict(player=player, modules=modules)), parts)
        for module in ('delivery', 'preflight', *('native.' + group for group in ci.NATIVE)):
            self.assertTrue(ci.player_requirement(paths, [module], event='pull_request')['required'])
        for path in paths:
            self.assertTrue(ci.player_requirement(paths, [], event='pull_request', nonregular=[path])['required'])
        self.assertTrue(ci.player_requirement(paths, [], event='workflow_dispatch')['required'])

    def test_planning_data_build_exception_does_not_expand_other_classes(self):
        request = 'tools/plan_web/idea-resolution-requests/12345678-9abc-4def-8abc-123456789abc.json'
        for path in ('tools/plan_web/chapters.json', 'tools/plan_web/candidates.json', 'tools/plan_web/puzzles.json',
                     request):
            for extra, required in (
                ('docs/production/MOTIF_IDEAS.md', False), ('content/categories.json', False),
                ('server/plan_web/api.py', True), ('tools/plan_web/other.json', True),
                ('tools/plan_web/model.py', True), ('.github/workflows/ci-modular.yml', True),
            ):
                with self.subTest(path=path, extra=extra):
                    self.assertEqual(ci.player_requirement([path, extra, PLAN], [],
                                                           event='pull_request')['required'], required)
            for modules in (['native.core'], ['delivery'], ['preflight']):
                self.assertTrue(ci.player_requirement([path], modules, event='pull_request')['required'])
            self.assertTrue(ci.player_requirement([path], [ci.PLAN_WEB_DATA], event='workflow_dispatch')['required'])
        for bad in (request.replace('4def', '3def'), request.upper(), request + '.md',
                    request.replace('requests/', 'requests/nested/')):
            self.assertTrue(ci.player_requirement([bad], [], event='pull_request')['required'])
        self.assertTrue(ci.player_requirement([request], [], event='pull_request', nonregular=[request])['required'])
        with self.assertRaisesRegex(ValueError, 'require tools.plan_web.data'):
            ci.validate_package(package(), {request}, repository='venomenon328/picross')

    def test_build_free_content_runs_selected_production_without_player_or_upload(self):
        from types import SimpleNamespace
        for modules in ([], ['production.solver']):
            plan = {'source_head': 'a'*40, 'base_commit': 'b'*40, 'tested_checkout': 'c'*40,
                    'player': ci.player_requirement(BACKGROUND_PATHS, modules, event='pull_request'),
                    'run_attempt': '1', 'modules': modules, 'package': package()}
            self.assertFalse(plan['player']['required'])
            with self.subTest(modules=modules), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                binding = {'native_groups': [], 'production_groups': ['solver'] if modules else []}
                validate = Mock()
                with patch.object(ci, 'legacy_binding', return_value=binding), \
                     patch.object(ci, 'command') as command, patch.object(ci, 'summary'), \
                     patch.object(ci, 'git', side_effect=['', plan['tested_checkout']]), \
                     patch.dict('sys.modules', {'production_results': SimpleNamespace(
                         files=lambda *args, **kwargs: [], validate_all=validate)}), \
                     patch.object(ci, 'copy_file'), \
                     patch.dict(os.environ, {'GITHUB_OUTPUT': str(root/'outputs')}):
                    report = ci.execute(plan, root/'out', root/'cache')
                self.assertTrue(report['accepted'], report['error'])
                self.assertEqual([call.args[1] for call in command.call_args_list], ['production'] if modules else [])
                self.assertEqual(report['player_bytes'], 0)
                self.assertEqual(report['diagnostic_bytes'], 0)
                self.assertFalse((root/'out/player').exists())
                self.assertFalse((root/'cache').exists())
                self.assertIn('player=false', (root/'outputs').read_text())
                self.assertIn('diagnostics=false', (root/'outputs').read_text())
                if modules:
                    validate.assert_called_once()
                else:
                    validate.assert_not_called()

    def test_unknown_duplicate_and_nonlist_modules_are_rejected(self):
        for modules in [['native.typo'], ['tools', 'tools'], [ci.PLAN_WEB_DATA, ci.PLAN_WEB_DATA],
                        ['tools.plan_web.typo'], 'tools', [True]]:
            p = package(); p['modules'] = modules
            with self.subTest(modules=modules), self.assertRaises(ValueError):
                self.validate(p)

    def test_schema_repository_and_duplicate_keys_are_not_trusted(self):
        for change in [{'format': 'development-ci-plan/v2'}, {'issue': 'https://github.com/other/repo/issues/1'}, {'extra': True}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.validate({**package(), **change})
        with self.assertRaises(ValueError):
            ci.strict_json('{"modules":[],"modules":["tools"]}')

    def test_core_growth_and_test_changes_need_a_decision(self):
        p = package()
        for path in ('tools/ci_modular.py', 'tools/ci_paths.py'):
            for reason in (None, '', '   '):
                p['core_change'] = reason
                with self.subTest(path=path, reason=reason), self.assertRaisesRegex(ValueError, 'core change'):
                    self.validate(p, [path])
        p['core_change'] = 'A small package contract guard replaces automatic full selection'
        self.validate(p, ['tools/ci_modular.py'])
        with self.assertRaisesRegex(ValueError, 'lifecycle'):
            self.validate(p, ['tools/test_example.py'])
        p['test_changes'] = [{'path': 'tools/test_example.py', 'disposition': 'temporary', 'reason': 'Remove after this feature review'}]
        self.validate(p, ['tools/test_example.py'])

    def test_evidence_has_an_actual_purpose_and_expiry_not_a_byte_limit(self):
        p = package()
        for value in [{'mode': 'review', 'purpose': '', 'expires': '2026-11-12'},
                      {'mode': 'review', 'purpose': 'R01', 'expires': '2026-11-05'},
                      {'mode': 'forever', 'purpose': 'R01', 'expires': None}]:
            p['evidence'] = value
            with self.subTest(value=value), self.assertRaises(ValueError): self.validate(p)
        p['evidence'] = {'mode': 'review', 'purpose': 'R01 reviewer for this implementation', 'expires': '2026-11-12', 'files': {'source': ['tools.log']}}
        self.validate(p)

    def test_review_failure_and_expired_upload_selection(self):
        evidence = {'mode': 'failure', 'purpose': 'Failure investigation', 'expires': '2026-11-12'}
        self.assertFalse(ci.retain_evidence(evidence, True, today=date(2026, 11, 5)))
        self.assertTrue(ci.retain_evidence(evidence, False, today=date(2026, 11, 5)))
        self.assertFalse(ci.retain_evidence(evidence, False, today=date(2026, 11, 12)))
        self.assertFalse(ci.retain_evidence(package()['evidence'], False))

    def test_web_review_download_contains_only_the_validated_site_and_serving_files(self):
        head = 'a' * 40
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkout = root / 'web-source'
            server = checkout / 'tools/web_tests/serve.py'
            server.parent.mkdir(parents=True)
            server.write_text('# loopback fixture', encoding='utf-8')

            def export(args, name, work, rows, *, cwd):
                self.assertEqual(cwd, checkout)
                site = Path(args[args.index('--output-dir') + 1])
                site.mkdir(parents=True)
                (site / 'index.html').write_bytes(b'page')
                (site / 'build-manifest.json').write_text(
                    json.dumps({'source_commit': head, 'kind': 'player'}), encoding='utf-8')
                logs = site.with_name(site.name + '-logs')
                logs.mkdir()
                (logs / 'export.log').write_bytes(b'internal log')

            with patch.object(ci, 'git', return_value=head), patch.object(ci, 'command', side_effect=export):
                ci.build_review_web(head, root, root / 'cache', [])
            with zipfile.ZipFile(root / 'web-review.zip') as archive:
                members = {file.filename for file in archive.infolist() if not file.is_dir()}
                self.assertEqual(members, {'README.txt', 'serve.py', 'site/build-manifest.json', 'site/index.html'})

    def test_player_extraction_rejects_traversal_and_incomplete_exports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for member in ['../escape', 'picross-p1.exe']:
                with zipfile.ZipFile(root / 'player.zip', 'w') as archive: archive.writestr(member, b'content')
                with self.assertRaises(ValueError): ci.extract_player(root / 'player.zip', root / 'player')
            self.assertFalse((root / 'escape').exists())
            with zipfile.ZipFile(root / 'player.zip', 'w') as archive:
                for name in ['picross-p1.exe', 'picross-p1.console.exe', 'picross-p1.pck',
                             'licenses/NOTICE.txt', 'product-report.json', 'rp6-owner.ps1']:
                    archive.writestr(name, b'content')
            ci.extract_player(root / 'player.zip', root / 'player')
            self.assertTrue((root / 'player/licenses/NOTICE.txt').is_file())
            self.assertFalse((root / 'player/product-report.json').exists())
            self.assertFalse((root / 'player/rp6-owner.ps1').exists())

    def test_source_changed_after_tests_is_failure_even_when_commands_return_zero(self):
        plan = {'source_head': 'a'*40, 'base_commit': 'b'*40, 'tested_checkout': 'c'*40,
                'player': {'required': True}, 'run_attempt': '1', 'modules': [], 'package': package()}
        with tempfile.TemporaryDirectory() as directory:
            def build(args, name, work, rows):
                (Path(directory) / 'out/player').mkdir(parents=True)
            with patch.object(ci, 'legacy_binding', return_value={'native_groups': [], 'production_groups': []}), \
                 patch.object(ci, 'command', side_effect=build), patch.object(ci, 'git', return_value='dirty'), \
                 patch.object(ci, 'summary'), patch.dict(os.environ, {'GITHUB_OUTPUT': ''}):
                report = ci.execute(plan, Path(directory)/'out', Path(directory)/'cache')
            self.assertFalse(report['accepted'])
            self.assertIn('sources changed', report['error'])
            self.assertFalse(list(Path(directory).glob('picross-ci-*')))
            self.assertFalse((Path(directory)/'out/diagnostics').exists())

    def test_native_reader_failure_cannot_be_relabelled_as_success(self):
        plan = {'source_head': 'a'*40, 'base_commit': 'b'*40, 'tested_checkout': 'c'*40,
                'player': {'required': True}, 'run_attempt': '1', 'modules': ['native.history'], 'package': package()}
        from types import SimpleNamespace
        def reject(*args): raise ValueError('Missing original save trace')
        with tempfile.TemporaryDirectory() as directory:
            def run(args, name, work, rows):
                (Path(directory)/'out/player').mkdir(parents=True, exist_ok=True)
            with patch.object(ci, 'legacy_binding', return_value={'native_groups': ['history'], 'production_groups': []}), \
                 patch.object(ci, 'command', side_effect=run), patch.object(ci, 'summary'), \
                 patch.dict('sys.modules', {'native_results': SimpleNamespace(validate_all=reject)}), \
                 patch.dict(os.environ, {'GITHUB_OUTPUT': ''}):
                report = ci.execute(plan, Path(directory)/'out', Path(directory)/'cache')
            self.assertFalse(report['accepted'])
            self.assertEqual(report['error'], 'Missing original save trace')

    def test_failed_build_never_publishes_a_partial_player(self):
        plan = {'source_head': 'a'*40, 'base_commit': 'b'*40, 'tested_checkout': 'c'*40,
                'player': {'required': True}, 'run_attempt': '1', 'modules': [], 'package': package()}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def fail(*args):
                (root/'out/player').mkdir(parents=True)
                (root/'out/player/picross-p1.exe').write_bytes(b'partial')
                raise ValueError('Build interrupted')
            with patch.object(ci, 'legacy_binding', return_value={'native_groups': [], 'production_groups': []}), \
                 patch.object(ci, 'command', side_effect=fail), patch.object(ci, 'summary'), \
                 patch.dict(os.environ, {'GITHUB_OUTPUT': str(root/'outputs')}):
                report = ci.execute(plan, root/'out', root/'cache')
            self.assertFalse(report['accepted'])
            self.assertIn('player=false', (root/'outputs').read_text())

    def test_soft_goal_does_not_reject_a_clean_successful_run(self):
        plan = {'source_head': 'a'*40, 'base_commit': 'b'*40, 'tested_checkout': 'c'*40,
                'player': {'required': True}, 'run_attempt': '1', 'modules': [], 'package': package()}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def build(*args): (root/'out/player').mkdir(parents=True)
            with patch.object(ci, 'legacy_binding', return_value={'native_groups': [], 'production_groups': []}), \
                 patch.object(ci, 'command', side_effect=build), patch.object(ci, 'summary'), \
                 patch.object(ci, 'git', side_effect=['', plan['tested_checkout']]), \
                 patch.object(ci.threading, 'Timer') as timer, \
                 patch.dict(os.environ, {'GITHUB_OUTPUT': '', 'CI_STARTED_AT': '1'}):
                report = ci.execute(plan, root/'out', root/'cache')
            self.assertTrue(report['accepted'])
            self.assertTrue(report['soft_goal_exceeded'])
            self.assertEqual(timer.call_args.args[0], 0)


def event_env(root, base, head, checkout, *, event='pull_request', branch='fix/test', modules='', repository=REPO):
    payload = {'repository': {'full_name': 'venomenon328/picross'}}
    if event == 'pull_request':
        payload['pull_request'] = {'base': {'sha': base}, 'head': {'sha': head, 'ref': branch, 'repo': {'full_name': repository}}}
    elif event == 'push':
        payload['before'] = base
    else:
        payload['inputs'] = {'modules': modules}
    path = root / '.git/event.json'
    path.write_text(json.dumps(payload), encoding='utf-8')
    return patch.dict(os.environ, GITHUB_EVENT_NAME=event, GITHUB_EVENT_PATH=str(path),
                      GITHUB_SHA=checkout, GITHUB_REPOSITORY=payload['repository']['full_name'])


def resolve(base, head, event, *, root, **options):
    """Fixtures here are fast-forwardable. Their test merge has exactly the head tree."""
    def git(*args):
        return ci.git(*args, root=root)

    checkout = head
    if event == 'pull_request':
        checkout = git('commit-tree', head + '^{tree}', '-p', base, '-p', head, '-m', 'test merge')
        git('update-ref', '--no-deref', 'HEAD', checkout)
    try:
        with event_env(root, base, head, checkout, event=event, **options):
            return ci.load_plan(root=root)
    finally:
        if event == 'pull_request':
            git('update-ref', 'HEAD', head, checkout)


class GitBinding(unittest.TestCase):
    def test_issue_free_plan_is_bound_to_one_new_puzzle_in_real_git(self):
        production = ci.production_plan
        job = 'pz-synthetic'
        branch = production.product_branch(job)
        path_plan = ci.ci_plan.plan_path(REPO, branch)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, stderr=subprocess.PIPE).decode().strip()

            def put(path, value):
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(json.dumps(value), encoding='utf-8')

            def commit(message, *, stage=True):
                if stage:
                    git('add', '.')
                git('commit', '-qm', message)
                return git('rev-parse', 'HEAD')

            git('init', '-q')
            git('config', 'user.name', 'Synthetic')
            git('config', 'user.email', 'synthetic@example.invalid')
            from tools.puzzle_production import categories, current_content, puzzle_record
            fixture = json.loads((ci.ROOT / "tests/puzzle_production/fixtures/catalog/ci-record.json").read_bytes())
            record = fixture["record"]
            catalog = {"format":categories.FORMAT,"categories":[{"id":"test","name":"Test","order":1}]}
            from tools.puzzle_production import authoring_info
            ref = current_content.ref(record['reveal']['asset']['file'], json.dumps({"id": job}).encode())
            record['reveal']['asset'] = ref
            context = puzzle_record.context(record, catalog)
            note = dict(subject={**context, 'image': ref},
                        draft=dict(text='Ein erfundenes Motiv.', kind='fiction', sources=[], exception='Test'))
            record.update(format=puzzle_record.INFO_FORMAT, info=authoring_info.pair(context, note))
            put(categories.PATH,catalog)
            other = {'id': 'pz-older', 'name': 'Older'}
            runtime = dict(format='picross-runtime-registry-v9', categories=catalog['categories'], entries=[other])
            put(production.RUNTIME, runtime)
            put('game/data/content/pz-older.json', other)
            put(ci.ci_plan.LEGACY, package())
            base = commit('base')
            paths = (f'game/data/content/{job}.json',
                     f'game/art/content/{job}.png', f'game/art/content/{job}.txt',
                     f'game/art/catalog/{job}-ui100.png', f'game/art/catalog/{job}-ui125.png')
            record_path = f'content/puzzles/{job}.json'
            plan = production.package(job)
            put(path_plan, plan)
            for path in paths:
                put(path, {'id': job})
            for status in ('none', 'standard', 'selected'):
                dest = f'game/art/backgrounds/{job}.png'
                asset = current_content.ref(dest, b'{}') if status == 'selected' else None
                record['background'] = {'status':status,'asset':asset,'image_revision':1}
                runtime['entries'] = [other,puzzle_record.runtime_row(record)]
                put(production.RUNTIME, runtime)
                put(record_path,record)
                (root/record_path).write_bytes(puzzle_record.encode(record))
                (root/record['definition']['file']).write_bytes(current_content.encoded(fixture['definition']))
                if asset:
                    put(asset['file'], {})
                    put(f'game/art/backgrounds/{job}.txt', {})
                head = commit('valid integration: ' + status)
                for event in ('pull_request', 'push'):
                    result = resolve(base, head, event, branch=branch, root=root)
                    self.assertEqual(result['modules'], [])
                    self.assertFalse(result['player']['required'])
            put(path_plan, {'format': 'invalid in the worktree'})
            self.assertEqual(resolve(base, head, 'pull_request', branch=branch, root=root)['package'], plan)
            with self.assertRaisesRegex(ValueError, '100644'):
                resolve(base, head, 'pull_request', branch='content/integrate-pz-other', root=root)

            def reject(message, mutate, *, stage=True):
                with self.subTest(message=message):
                    git('reset', '--hard', head)
                    mutate()
                    bad = commit(message, stage=stage)
                    with self.assertRaises(ValueError):
                        resolve(base, bad, 'pull_request', branch=branch, root=root)

            reject('extra issue', lambda: put(path_plan, dict(plan, issue=package()['issue'])))
            reject('missing ID', lambda: put(path_plan, {k: v for k, v in plan.items() if k != 'puzzle_id'}))
            reject('different ID', lambda: put(path_plan, dict(plan, puzzle_id='pz-other')))
            reject('extra module', lambda: put(path_plan, dict(plan, modules=['tools'])))
            reject('code mixed into delivery', lambda: put('game/main.gd', {}))
            reject('second product ID', lambda: put('game/data/content/pz-second.json', {}))
            reject('foreign row change', lambda: put(production.RUNTIME,
                   dict(runtime, entries=[dict(other,name='Modified'),runtime['entries'][1]])))
            reject('foreign file replaced', lambda: put('game/data/content/pz-older.json', {}))
            reject('deleted old file', lambda: (root/'game/data/content/pz-older.json').unlink())
            reject('renamed old file', lambda: git('mv', 'game/data/content/pz-older.json', 'game/data/content/renamed.json'))
            reject('executable mode', lambda: git('update-index', '--chmod=+x', paths[3]), stage=False)
            git('reset', '--hard', head)
            put('README.md', {})
            inherited = commit('inherited production package')
            with self.assertRaisesRegex(ValueError, 'Inherited package plan'):
                resolve(head, inherited, 'pull_request', branch=branch, root=root)

    def test_current_view_production_diff_is_build_free_for_pr_and_main_push(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, stderr=subprocess.DEVNULL).decode().strip()
            def commit(message):
                git('add', '.'); git('commit', '-qm', message)
                return git('rev-parse', 'HEAD')
            git('init', '-q'); git('config', 'user.name', 'test'); git('config', 'user.email', 'test@example.invalid')
            (root/PLAN).parent.mkdir(parents=True); (root/ci.ci_plan.LEGACY).write_text(json.dumps(package()))
            base = commit('base')
            p = package(); p['package'] = 'synthetic-content'; p['modules'] = []
            (root/PLAN).write_text(json.dumps(p))
            pointer = 'content/authoring/pz-synthetic/current-view.json'
            for path in (pointer, 'content/authoring/index.json',
                         'content/authoring/pz-synthetic/r01/record.json',
                         'content/authoring/pz-synthetic/r01/workspace.json',
                         'content/authoring/pz-synthetic/r01/package.zip'):
                target = root/path; target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b'synthetic path classification only\n')
            head = commit('production and package plan')
            for event in ('pull_request', 'push'):
                plan = resolve(base, head, event, root=root)
                self.assertEqual(plan['modules'], [])
                self.assertFalse(plan['player']['required'])
            # All nonregular Git modes stay build-required without OS symlink privileges.
            blob = git('hash-object', '-w', pointer)
            for mode in ('100755', '120000', '160000'):
                oid = head if mode == '160000' else blob
                git('update-index', '--cacheinfo', f'{mode},{oid},{pointer}')
                git('commit', '-qm', 'synthetic nonregular mode')
                changed = git('rev-parse', 'HEAD')
                with self.subTest(mode=mode):
                    self.assertTrue(resolve(base, changed, 'pull_request', root=root)['player']['required'])

    def test_background_production_diff_is_build_free_for_pr_and_main_push(self):
        # CI-PB-T01: real Git metadata, synthetic bytes; no puzzle corpus or engine.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            p = package(); p['modules'] = ['production.solver']
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, stderr=subprocess.DEVNULL).decode().strip()
            def commit(message, *, stage_all=True):
                p['package'] = message
                nonlocal branch
                branch = 'test/' + str(len(list((root/PLAN).parent.iterdir())))
                path = ci.ci_plan.plan_path(REPO, branch)
                (root/path).write_text(json.dumps(p))
                git('add', '.' if stage_all else path)
                git('commit', '-qm', message)
                return git('rev-parse', 'HEAD')
            def assert_player(base, head, required):
                for event in ('pull_request', 'push'):
                    with self.subTest(base=base, head=head, event=event):
                        plan = resolve(base, head, event, root=root, branch=branch)
                        self.assertEqual(plan['player']['required'], required and event == 'pull_request')
                        self.assertEqual(plan['modules'], ['production.solver'] if event == 'pull_request' else [])
            git('init', '-q'); git('config', 'user.name', 'test'); git('config', 'user.email', 'test@example.invalid')
            (root/PLAN).parent.mkdir(parents=True)
            branch = None
            base = commit('base')
            for path in (*BACKGROUND_PATHS, 'content/puzzles/pz-test.json', 'content/authoring/index.json',
                         'content/authoring/pz-synthetic/current-view.json',
                         'content/authoring/pz-synthetic/r01/record.json',
                         'content/packages/pz-synthetic/r01/package.zip',
                         'content/difficulty/reports/synthetic/report.json',
                         'game/data/registry.json', 'game/data/content/synthetic.json',
                         'game/art/content/synthetic.png'):
                target = root/path; target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('synthetic path classification: ' + path + '\n')
            head = commit('add production including backgrounds'); assert_player(base, head, False)
            base = head
            for path in BACKGROUND_PATHS:
                (root/path).write_text('changed synthetic background: ' + path + '\n')
            head = commit('change backgrounds'); assert_player(base, head, False)
            # Both sides of each rename must remain visible, including a source
            # renamed to inert content and the reverse direction.
            source = BACKGROUND_PATHS[1]
            renamed = 'game/art/backgrounds/pz-renamed.png'
            code = 'game/ui/background_loader.gd'
            for old, new, required in ((source, renamed, False), (renamed, code, True), (code, renamed, True)):
                (root/new).parent.mkdir(parents=True, exist_ok=True)
                (root/old).rename(root/new)
                base = head; head = commit('rename ' + old + ' to ' + new)
                paths = ci.changed_metadata(base, head, root=root)
                self.assertTrue({old, new}.issubset(paths))
                assert_player(base, head, required)
            for path in (BACKGROUND_PATHS[0], renamed, BACKGROUND_PATHS[2]):
                (root/path).unlink()
            base = head; head = commit('remove backgrounds'); assert_player(base, head, False)
            source = BACKGROUND_PATHS[0]
            (root/source).write_text('synthetic background\n')
            base = head; head = commit('restore source'); assert_player(base, head, False)
            blob = git('hash-object', '-w', source)
            for mode in ('100755', '120000', '160000'):
                oid = head if mode == '160000' else blob
                git('update-index', '--cacheinfo', f'{mode},{oid},{source}')
                base = head; head = commit('nonregular ' + mode, stage_all=False)
                assert_player(base, head, True)
                git('update-index', '--force-remove', source)
                base = head; head = commit('remove nonregular ' + mode, stage_all=False)
                assert_player(base, head, True)
                base = head; head = commit('restore regular after ' + mode)
                assert_player(base, head, False)

    def test_real_git_diff_includes_renames_and_nonregular_document_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, stderr=subprocess.DEVNULL).decode().strip()
            def commit(message):
                git('add', '.'); git('commit', '-qm', message)
                return git('rev-parse', 'HEAD')
            git('init', '-q'); git('config', 'user.name', 'test'); git('config', 'user.email', 'test@example.invalid')
            (root/PLAN).parent.mkdir(parents=True); p = package(); p['modules'] = []
            (root/ci.ci_plan.LEGACY).write_text(json.dumps(p))
            (root/'game').mkdir(); (root/'game/main.gd').write_text('extends Node\n')
            base = commit('base')
            p['package'] = 'docs'; (root/PLAN).write_text(json.dumps(p))
            (root/'README.md').write_text('Documentation\n')
            head = commit('documents')
            for event in ('pull_request', 'push'):
                self.assertFalse(resolve(base, head, event, root=root)['player']['required'])
            (root/'game/main.gd').rename(root/'game/main.md')
            head = commit('rename code to documentation')
            self.assertTrue(resolve(base, head, 'pull_request', root=root)['player']['required'])
            base = head
            p['package'] = 'link'; (root/ci.ci_plan.plan_path(REPO, 'fix/link')).write_text(json.dumps(p))
            # Set Git mode directly: this needs no Windows symlink privilege.
            (root/'README.md').write_text('game/main.md')
            git('add', '.')
            git('update-index', '--cacheinfo', '120000,' + git('hash-object', '-w', 'README.md') + ',README.md')
            git('commit', '-qm', 'document symlink'); head = git('rev-parse', 'HEAD')
            self.assertTrue(resolve(base, head, 'pull_request', root=root, branch='fix/link')['player']['required'])

    def test_inherited_plan_fails_new_plan_passes_main_does_not_replay_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, stderr=subprocess.DEVNULL).decode().strip()
            git('init', '-q'); git('config', 'user.name', 'test'); git('config', 'user.email', 'test@example.invalid')
            (root/PLAN).parent.mkdir(parents=True); (root/ci.ci_plan.LEGACY).write_text(json.dumps(package()))
            git('add', '.'); git('commit', '-qm', 'base'); base = git('rev-parse', 'HEAD')
            (root/'readme.md').write_text('A new package'); git('add', '.'); git('commit', '-qm', 'change')
            head = git('rev-parse', 'HEAD')
            with self.assertRaisesRegex(ValueError, '100644'):
                resolve(base, head, 'pull_request', root=root)
            p = package(); p['package'] = 'new-package'
            (root/PLAN).write_text(json.dumps(p)); git('add', '.'); git('commit', '-qm', 'plan')
            head = git('rev-parse', 'HEAD')
            self.assertEqual(resolve(base, head, 'pull_request', root=root)['modules'], ['native.history'])
            self.assertEqual(resolve(base, head, 'push', root=root)['modules'], [])
            self.assertEqual(resolve(base, head, 'workflow_dispatch', modules='tools', root=root)['modules'], ['tools'])
            parts = ['native.catalog.pages', 'native.catalog.information']
            self.assertEqual(resolve(base, head, 'workflow_dispatch', modules=','.join(parts), root=root)['modules'], parts)
            with self.assertRaises(ValueError):
                resolve(base, head, 'workflow_dispatch', modules='native.catalog,' + parts[0], root=root)
            # A matching checkout alone is not a PR merge.
            with event_env(root, base, head, head), self.assertRaisesRegex(ValueError, 'Test merge'):
                ci.load_plan(root=root)

    def test_planning_data_real_diff_keeps_both_paths_and_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def git(*args):
                return ci.git(*args, root=root)

            def commit(label, *, mode=None):
                p['package'] = label
                nonlocal branch
                branch = label.replace(' ', '-')
                (root / ci.ci_plan.plan_path(REPO, branch)).write_text(json.dumps(p), encoding='utf-8')
                git('add', '-A')
                if mode:
                    git('update-index', '--cacheinfo', f'{mode},{git("hash-object", str(puzzles))},{puzzles.relative_to(root).as_posix()}')
                git('commit', '-qm', label)
                return git('rev-parse', 'HEAD')

            git('init', '-q')
            git('config', 'user.name', 'test')
            git('config', 'user.email', 'test@example.invalid')
            (root/PLAN).parent.mkdir(parents=True)
            p = package() | {'modules': [ci.PLAN_WEB_DATA]}
            git('config', 'core.autocrlf', 'false')
            prefix = root / 'tools/plan_web'
            prefix.mkdir(parents=True)
            chapters, candidates, puzzles, foreign = (prefix / name for name in
                ('chapters.json', 'candidates.json', 'puzzles.json', 'foreign.json'))
            for path in (chapters, candidates):
                path.write_bytes(b'{}\n')
            branch = None
            base = commit('base')

            def check(head, *, required):
                for event, modules in (('pull_request', [ci.PLAN_WEB_DATA]), ('push', [])):
                    with self.subTest(head=head, event=event):
                        current = resolve(base, head, event, root=root, branch=branch)
                        self.assertEqual(current['player']['required'], required and event == 'pull_request')
                        self.assertEqual(current['modules'], modules)

            candidates.unlink()
            head = commit('delete allowed')
            check(head, required=False)
            self.assertEqual(ci.changed_metadata(base, head, root=root)['tools/plan_web/candidates.json'],
                             ('100644', '000000', 'D'))
            base = head
            chapters.rename(puzzles)
            head = commit('rename between allowed')
            check(head, required=False)
            base = head
            puzzles.rename(foreign)
            head = commit('rename to unknown')
            check(head, required=True)
            base = head
            foreign.rename(puzzles)
            head = commit('rename from unknown')
            check(head, required=True)
            base = head
            for mode in ('100755', '120000'):
                head = commit('change to ' + mode, mode=mode)
                check(head, required=True)
                base = head
            puzzles.unlink()
            check(commit('delete nonregular'), required=True)


if __name__ == '__main__':
    unittest.main()

