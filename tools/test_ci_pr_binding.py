"""Change-scoped Package CI checks with real commits and synthetic event payloads."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest

import ci_modular as ci
from test_ci_modular import event_env, package, PLAN, REPO


LEGACY = ci.ci_plan.LEGACY
REQUEST = 'tools/plan_web/idea-resolution-requests/12345678-1234-4234-8234-123456789abc.json'


def encoded(value):
    return json.dumps(value).encode() + b'\n'


def plan(**fields):
    return encoded(package() | {'package': 'own', 'modules': ['tools.ci']} | fields)


class Repository:
    def __init__(self, root):
        self.root = root
        self.git('init', '-q')
        self.git('config', 'user.name', 'Synthetic')
        self.git('config', 'user.email', 'synthetic@example.invalid')
        self.git('config', 'core.symlinks', 'false')

    def git(self, *args, data=None):
        return subprocess.check_output(['git', *args], input=data, cwd=self.root, stderr=subprocess.PIPE).decode().strip()

    def commit(self, *parents, changes=None, tree_from=None):
        # Build the index directly so byte endings and modes survive any host configuration.
        source = tree_from or (parents[0] if parents else '--empty')
        self.git('read-tree', source)
        for path, value in (changes or {}).items():
            if value is None:
                self.git('update-index', '--force-remove', path)
                continue
            mode, data = value if isinstance(value, tuple) else ('100644', value)
            oid = self.git('hash-object', '-w', '--stdin', data=data)
            self.git('update-index', '--add', '--cacheinfo', f'{mode},{oid},{path}')
        args = [arg for parent in parents for arg in ('-p', parent)]
        return self.git('commit-tree', self.git('write-tree'), *args, '-m', 'fixture')

    def merge(self, base, head):
        tree = self.git('merge-tree', '--write-tree', base, head)
        return self.git('commit-tree', tree, '-p', base, '-p', head, '-m', 'test merge')

    def checkout(self, commit):
        self.git('checkout', '--detach', '--force', '-q', commit)

    def resolve(self, base, head, merge, **options):
        self.checkout(merge)
        with event_env(self.root, base, head, merge, **options):
            return ci.load_plan(root=self.root)


class PullRequestBinding(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo = Repository(self.root)
        self.base = self.repo.commit(changes={LEGACY: encoded(package())})
        self.head = self.repo.commit(self.base, changes={PLAN: plan()})
        self.merge = self.repo.commit(self.base, self.head, tree_from=self.head)

    def test_event_checkout_and_exact_original_parents_even_at_depth_two(self):
        b, h, m = self.base, self.head, self.merge
        repo = self.repo
        repo.checkout(m)
        shallow = self.root / 'clone'
        repo.git('clone', '--depth=2', self.root.as_uri(), str(shallow))
        with event_env(shallow, b, h, m):
            self.assertTrue((shallow / '.git/shallow').exists())
            result = ci.load_plan(root=shallow)
            self.assertEqual((result['base_commit'], result['source_head'], result['tested_checkout']), (b, h, m))

        for coords in ((b[:8], h, m), (b, h[:8], m), (b, h, m[:8]), (h, b, m),
                       (b, m, m), (b, h, h), (b, h, repo.commit(b, h, tree_from=h, changes={'x': b'x'}))):
            with self.subTest(coords=coords), event_env(self.root, *coords), self.assertRaises(ValueError):
                ci.load_plan(root=self.root)
        for parents in ((), (b,), (h, b), (b, h, m)):
            bad = repo.commit(*parents, tree_from=h)
            with self.subTest(parents=parents), self.assertRaisesRegex(ValueError, 'Test merge'):
                repo.resolve(b, h, bad)

    def test_grafts_and_replacements_cannot_supply_parents_or_hide_bytes(self):
        b, h, m = self.base, self.head, self.merge
        repo = self.repo
        wrong = repo.commit(h, b, tree_from=h)
        repo.git('replace', wrong, m)
        with self.assertRaisesRegex(ValueError, 'Test merge'):
            repo.resolve(b, h, wrong)
        repo.git('replace', '-d', wrong)
        repo.git('config', 'advice.graftFileDeprecated', 'false')
        (self.root / '.git/info/grafts').write_bytes(f'{wrong} {b} {h}\n'.encode())
        with self.assertRaisesRegex(ValueError, 'Test merge'):
            repo.resolve(b, h, wrong)
        bad = repo.commit(b, h, tree_from=h, changes={PLAN: plan() + b' '})
        for suffix in (':' + PLAN, '^{tree}', ''):
            old, new = (repo.git('rev-parse', commit + suffix) for commit in (bad, m))
            repo.git('replace', old, new)
            with self.subTest(suffix=suffix), self.assertRaisesRegex(ValueError, 'differs between'):
                repo.resolve(b, h, bad)
            repo.git('replace', '-d', old)

    def test_exact_hash_inheritance_and_plan_types(self):
        b, repo = self.base, self.repo
        raw = b' \n' + plan().rstrip() + b'\r\n'
        head = repo.commit(b, changes={PLAN: raw})
        merge = repo.commit(b, head, tree_from=head)
        result = repo.resolve(b, head, merge)
        self.assertEqual(result['plan_sha256'], sha256(raw).hexdigest())
        self.assertFalse(result['player']['required'])
        for value in (None, ('100755', raw), ('120000', raw)):
            bad_head = repo.commit(b, changes={PLAN: value})
            for h, source in ((bad_head, head), (head, bad_head)):
                with self.subTest(value=value, h=h), self.assertRaisesRegex(ValueError, '100644'):
                    repo.resolve(b, h, repo.commit(b, h, tree_from=source))
        for changed in (raw.rstrip(), raw.replace(b'\r\n', b'\n'), raw.lstrip(), encoded(package())):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, 'differs between'):
                repo.resolve(b, head, repo.commit(b, head, changes={PLAN: changed}))
        # Identical payload at a different historical location is fine.
        same = repo.commit(b, changes={PLAN: encoded(package())})
        repo.resolve(b, same, repo.commit(b, same, tree_from=same))
        for value in (raw, plan(), None):
            h = repo.commit(head, changes={PLAN: value, 'README.md': b'doc'})
            with self.assertRaisesRegex(ValueError, 'Inherited'):
                repo.resolve(head, h, repo.commit(head, h, tree_from=h))

    def test_advanced_base_and_own_obligations(self):
        repo = self.repo
        paths = {'tools/test_other.py': 'lifecycle', 'tools/ci_paths.py': 'core change',
                 REQUEST: 'Resolution request'}
        foreign = dict.fromkeys([*paths, 'game/main.gd'], b'foreign')
        advanced = repo.commit(self.base, changes=foreign)
        own = {PLAN: plan(), 'docs/own.md': b'own'}
        head = repo.commit(self.base, changes=own)
        result = repo.resolve(advanced, head, repo.commit(advanced, head, changes=own))
        self.assertEqual(result['modules'], ['tools.ci'])
        self.assertFalse(result['player']['required'])
        for path, reason in paths.items():
            own = {PLAN: plan(), path: b'own'}
            head = repo.commit(self.base, changes=own)
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, reason):
                repo.resolve(advanced, head, repo.commit(advanced, head, changes=own))
        for path, value in (('game/own.gd', b'code'), ('.ci/other.json', b'{}'),
                            ('docs/own.md', ('100755', b'executable'))):
            own = {PLAN: plan(), path: value}
            head = repo.commit(self.base, changes=own)
            with self.subTest(path=path):
                self.assertTrue(repo.resolve(advanced, head, repo.commit(advanced, head, changes=own))['player']['required'])

    def test_production_projects_the_merged_registry_and_preserves_a_new_base_row(self):
        from tools.puzzle_production import categories, current_content, puzzle_record

        repo, production, job = self.repo, ci.production_plan, 'pz-synthetic'
        fixture = json.loads((ci.ROOT / 'tests/puzzle_production/fixtures/catalog/ci-record.json').read_bytes())
        record = fixture['record']
        record['background'] = {'status': 'none', 'asset': None, 'image_revision': 1}
        catalog = {'format': categories.FORMAT, 'categories': [{'id': 'test', 'name': 'Test', 'order': 1}]}

        from tools.puzzle_production import authoring_info
        ref = current_content.ref(record['reveal']['asset']['file'], b"image")
        record['reveal']['asset'] = ref
        context = puzzle_record.context(record, catalog)
        note = dict(subject={**context, 'image': ref},
                    draft=dict(text='Ein erfundenes Motiv.', kind='fiction', sources=[], exception='Test'))
        record.update(format=puzzle_record.INFO_FORMAT, info=authoring_info.pair(context, note))
        row = puzzle_record.runtime_row(record)

        def registry(*rows):
            return encoded(dict(format='picross-runtime-registry-v9', categories=catalog['categories'], entries=rows))

        foreign = {'id': 'pz-foreign', 'name': 'Foreign'}
        runtime = production.RUNTIME
        start = repo.commit(self.base, changes={runtime: registry(), categories.PATH: encoded(catalog)})
        base = repo.commit(start, changes={runtime: registry(foreign), 'docs/old.md': b'old'})
        changes = {production.product_path(REPO, job): encoded(production.package(job)), runtime: registry(row),
                   f'content/puzzles/{job}.json': puzzle_record.encode(record),
                   record['definition']['file']: current_content.encoded(fixture['definition']),
                   f'game/art/content/{job}.png': b'image', f'game/art/content/{job}.txt': b'notice',
                   f'game/art/catalog/{job}-ui100.png': b'100', f'game/art/catalog/{job}-ui125.png': b'125'}
        head = repo.commit(start, changes=changes)
        merged = changes | {runtime: registry(foreign, row)}
        branch = production.product_branch(job)
        merge = repo.commit(base, head, changes=merged)
        result = repo.resolve(base, head, merge, branch=branch)
        self.assertEqual(ci.execution_parts(result), ['source'])
        legacy = {key: value for key, value in record.items() if key != 'info'}
        legacy['format'] = puzzle_record.FORMAT
        for extra in ({puzzle_record.path(job): puzzle_record.encode(legacy)},
                      {record['reveal']['asset']['file']: b'foreign image'}, {runtime: registry(row)}, {runtime: registry(dict(foreign, name='Changed'), row)},
                      {runtime: registry(foreign, {'id': 'pz-other'}, row)}, {'docs/old.md': None},
                      {'game/main.gd': b'code'}, {record['definition']['file']: b'{}'}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                repo.resolve(base, head, repo.commit(base, head, changes=merged | extra), branch=branch)
        existing = repo.commit(base, changes={runtime: registry(foreign, row)})
        with self.assertRaisesRegex(ValueError, 'Registry'):
            repo.resolve(existing, head, repo.commit(existing, head, changes=merged), branch=branch)

    def test_branch_vectors_forks_and_foreign_paths(self):
        path = ci.ci_plan.plan_path
        self.assertEqual(path(REPO.upper(), 'feat/1168-ci-plan-b'),
                         '.ci/plans/0b23eb3b8183b2b4d58080f638b8d2d4868994b188e2ea9dace1bf7680b24c7e.json')
        self.assertEqual(path('fork/picross', 'feat/Ä'),
                         '.ci/plans/231f704abb2a6a21c580bd0d1725f1a501d9b79598d2cf384721829e57b868cf.json')
        self.assertNotEqual(path(REPO, 'fix/Test'), PLAN)
        self.assertNotEqual(path(REPO, 'fix/Ä'), path(REPO, 'fix/A\u0308'))
        for branch in (None, '', '/x', 'bad ', 'x//y', '.x', 'x/.a', 'x.lock', 'a:b', 'a[b', 'a\\b', 'x..y'):
            with self.subTest(branch=branch), self.assertRaises(ValueError):
                path(REPO, branch)
        repo, b, h, m = self.repo, self.base, self.head, self.merge
        repo.checkout(m)
        with event_env(self.root, b, h, m):
            event = Path(os.environ['GITHUB_EVENT_PATH'])
            payload = json.loads(event.read_bytes())
            source = payload['pull_request']['head']
            original = source.copy()
            for field in ('repo', 'ref', 'label'):
                source.clear()
                source.update(original)
                if field == 'label':
                    source[field] = 'fork:fix/test'
                else:
                    del source[field]
                event.write_bytes(encoded(payload))
                with self.assertRaises(ValueError):
                    ci.load_plan(root=self.root)
        for repository in (None, '', 'bad', 'x/y/z', 'x/..', 'fork/picross'):
            with self.subTest(repository=repository), self.assertRaises(ValueError):
                repo.resolve(b, h, m, repository=repository)
        fork = path('fork/picross', 'fix/test')
        self.assertNotEqual(PLAN, fork)
        good = repo.commit(b, changes={fork: plan()})
        result = repo.resolve(b, good, repo.merge(b, good), repository='Fork/Picross')
        self.assertEqual(result['plan_path'], fork)
        for extra in ({fork: plan()}, {LEGACY: None}, {LEGACY: plan()}, {PLAN.upper(): plan()},
                      {'.ci/plans/bad': b'x'}, {'.ci/plans/sub/entry': b'x'}, {'.ci/plans': b'bad'}):
            if '.ci/plans' in extra:
                changes = extra
            else:
                changes = {PLAN: plan(), **extra}
            bad = repo.commit(b, changes=changes)
            with self.subTest(extra=extra.keys()), self.assertRaises(ValueError):
                repo.resolve(b, bad, repo.commit(b, bad, tree_from=bad))
        base = repo.commit(b, changes={fork: plan()})
        for value in (None, plan() + b' ', ('100755', plan())):
            bad = repo.commit(base, changes={fork: value, PLAN: plan()})
            with self.assertRaises(ValueError):
                repo.resolve(base, bad, repo.merge(base, bad))

    def test_two_merge_orders_maintenance_and_open_pr_transition(self):
        repo, path = self.repo, ci.ci_plan.plan_path
        retired = path(REPO, 'fix/old')
        base = repo.commit(self.base, changes={retired: plan(), 'game/code.gd': b'base\n'})
        test = 'tools/test_own.py'
        decisions = [dict(path=test, disposition='change-scoped', reason='test the change')]
        code = plan(modules=['tools.editor'], test_changes=decisions, core_change='selection')
        doc = plan(modules=['tools.ci'])
        changes = {test: b'test', 'tools/ci_paths.py': b'core', 'game/code.gd': b'own\n'}
        heads = [repo.commit(base, changes={PLAN: doc, 'docs/a.md': b'a'}),
                 repo.commit(base, changes={path(REPO, 'feat/code'): code, **changes})]

        def check(b, which):
            branch, raw, modules = [('fix/test', doc, ['tools.ci']), ('feat/code', code, ['tools.editor'])][which]
            head = heads[which]
            m = repo.merge(b, head)
            result = repo.resolve(b, head, m, branch=branch)
            self.assertEqual(result['modules'], modules)
            self.assertEqual(result['package'], json.loads(raw))
            self.assertEqual(result['player']['required'], bool(which))
            self.assertEqual(result['plan_path'], path(REPO, branch))
            self.assertEqual(result['plan_sha256'], sha256(raw).hexdigest())
            return m

        for first in (0, 1):
            advanced = check(base, first)
            merged = check(advanced, 1-first)
            for name in (PLAN, path(REPO, 'feat/code')):
                self.assertEqual(repo.git('rev-parse', merged + ':' + name),
                                 repo.git('rev-parse', (advanced if (name == PLAN) == (first == 0)
                                                       else heads[1-first]) + ':' + name))
        conflict = repo.commit(base, changes={'game/code.gd': b'conflict\n'})
        with self.assertRaises(subprocess.CalledProcessError):
            repo.merge(conflict, heads[1])

        # An old open PR carries its own decision across a target update.
        old = repo.commit(base, changes={LEGACY: code, **changes})
        maintenance = plan(package=ci.ci_plan.MAINTENANCE)
        target = repo.commit(heads[0], changes={retired: None, path(REPO, 'chore/cleanup'): maintenance})
        self.assertFalse(repo.git('ls-tree', check(target, 1), '--', retired))
        taken = repo.merge(old, target)
        own = repo.git('show', taken + ':' + LEGACY).encode() + b'\n'
        inherited = repo.git('show', target + ':' + LEGACY).encode() + b'\n'
        heads[1] = repo.commit(taken, changes={LEGACY: inherited, path(REPO, 'feat/code'): own})
        self.assertEqual(repo.git('rev-parse', check(target, 1) + ':' + LEGACY),
                         repo.git('rev-parse', target + ':' + LEGACY))

    def test_budget_and_explicit_maintenance_on_full_tree(self):
        from unittest.mock import patch
        limits, repo = ci.ci_plan, self.repo
        with patch('builtins.print') as report:
            limits.budget([1] * 767)
            limits.budget([65536] * 95 + [65535])
            report.assert_not_called()
            for sizes in ([1] * 768, [65536] * 96, [65536] * 128, [1] * 1024):
                limits.budget(sizes)
                self.assertIn(f'{len(sizes)} files, {sum(sizes)} bytes', report.call_args.args[0])
        for sizes in ([65537], [1] * 1025, [65536] * 128 + [1]):
            with self.assertRaisesRegex(ValueError, 'budget'):
                limits.budget(sizes)
        repo.git('read-tree', self.base)
        blob = repo.git('hash-object', '-w', '--stdin', data=plan())
        names = [f'.ci/plans/{i:064x}.json' for i in range(1024)]
        repo.git('update-index', '--index-info', data=''.join(f'100644 {blob}\t{p}\n' for p in names).encode())
        base = repo.git('commit-tree', repo.git('write-tree'), '-p', self.base, '-m', 'full')
        maintenance = plan(package=limits.MAINTENANCE)
        h = repo.commit(base, changes={names[0]: None, LEGACY: None, PLAN: maintenance})
        with patch.object(ci, 'summary') as report, patch('builtins.print'):
            result = repo.resolve(base, h, repo.merge(base, h))
            self.assertIn(names[0], report.call_args.args[0])
        self.assertEqual(result['modules'], ['tools.ci'])
        h = repo.commit(base, changes={PLAN: plan()})
        with self.assertRaisesRegex(ValueError, 'budget'):
            repo.resolve(base, h, repo.merge(base, h))
        changes = {names[0]: limits.DELETE, PLAN: limits.ADD}
        for extra in ({names[0]: ('100644', '100644', 'M')}, {names[0]: ('100755', '000000', 'D')},
                      {'README.md': limits.ADD}, {names[1]: limits.ADD}):
            with self.assertRaises(ValueError):
                limits.check_changes(json.loads(maintenance), changes | extra, PLAN)
        for value in (plan(), encoded(ci.production_plan.package('pz-other')),
                      plan(package=limits.MAINTENANCE, modules=[]), plan(package=limits.MAINTENANCE, core_change='x')):
            with self.assertRaises(ValueError):
                limits.check_changes(json.loads(value), changes, PLAN)
        with self.assertRaises(ValueError):
            limits.check_changes(json.loads(maintenance), {PLAN: limits.ADD, LEGACY: limits.DELETE}, PLAN)

    def test_local_generator_matches_remote_and_protects_sparse_and_dirty_paths(self):
        from tools.production_remote_steps import package as remote_package
        from tools.puzzle_production.current_authoring import encoded as canonical
        repo, job = self.repo, 'pz-synthetic'
        branch = ci.production_plan.product_branch(job)
        name = ci.production_plan.product_path(REPO, job)
        self.assertEqual(name, '.ci/plans/717d7181edaa0e49ee84d14593cabb499366e6d6205059bc8439162d2cba2b2a.json')
        repo.checkout(self.base)
        repo.git('checkout', '-qb', branch)
        repo.git('remote', 'add', 'origin', 'https://github.com/' + REPO + '.git')
        target = self.root / name
        command = [sys.executable, ci.production_plan.__file__, job]
        raw = canonical(remote_package(dict(format='pw-remote-v2', job=job)))
        for _ in range(2):
            out = subprocess.check_output(command, cwd=self.root)
            self.assertEqual(out.decode().strip(), name)
            self.assertEqual(target.read_bytes(), raw)
        target.write_bytes(b'foreign')
        self.assertNotEqual(subprocess.run(command, cwd=self.root, capture_output=True).returncode, 0)
        self.assertEqual(target.read_bytes(), b'foreign')
        target.write_bytes(raw)
        repo.git('add', name)
        repo.git('commit', '-qm', 'occupied')
        repo.git('sparse-checkout', 'set', '--no-cone', '/.ci/package.json')
        self.assertFalse(target.exists())
        self.assertNotEqual(subprocess.run(command, cwd=self.root, capture_output=True).returncode, 0)
        self.assertFalse(target.exists())

    def test_python_test_diff_and_build_precedence(self):
        repo = self.repo
        test, other, helper = 'tools/test_one.py', 'tests/puzzle_production/test_two.py', 'tools/helper.py'
        modules = ['tools.pw.workspace', 'production.adapter']
        for before, after, build in [
            ({}, {test: b'a'}, False),
            ({test: b'a'}, {test: b'b'}, False),
            ({other: b'a'}, {other: None}, False),
            ({test: b'a'}, {test: None, other: b'a'}, False),
            ({test: b'a'}, {test: None, helper: b'a'}, True),
            ({helper: b'a'}, {helper: None, test: b'a'}, True),
            ({test: b'a'}, {test: ('100755', b'a')}, True),
            ({test: ('120000', b'link')}, {test: b'a'}, True),
            ({}, {test: b'a', 'game/main.gd': b'b'}, True),
        ]:
            with self.subTest(before=before, after=after):
                b = repo.commit(self.base, changes=before)
                rows = [dict(path=p, disposition='remove' if after[p] is None else 'change-scoped',
                             reason='fixture') for p in after if p in (test, other)]
                h = repo.commit(b, changes={**after, PLAN: plan(modules=modules, test_changes=rows)})
                m = repo.commit(b, h, tree_from=h)
                for event, selected in [('pull_request', modules), ('push', [])]:
                    result = repo.resolve(b, h, m, event=event)
                    self.assertEqual(result['modules'], selected)
                    self.assertEqual(ci.execution_parts(result), (['player'] if build and event != 'push' else []) + selected or ['source'])
                    if not build or event == 'push':
                        for part in ci.execution_parts(result):
                            flags = ci.setup_flags(ci.execution_plan(result, part))
                            self.assertFalse(flags['player'] or flags['toolchain'])
                        with self.assertRaisesRegex(ValueError, 'Unrequested'):
                            ci.execution_plan(result, 'player')

    def test_python_test_evidence_dispatch_and_event_binding(self):
        repo, b = self.repo, self.base
        test = 'tools/test_one.py'
        rows = [dict(path=test, disposition='change-scoped', reason='fixture')]
        for mode, part in [('review', 'player'), ('failure', 'player'), ('review', 'tools.ci')]:
            evidence = dict(mode=mode, purpose='fixture', expires='2099-01-01', files={part: ['output.log']})
            h = repo.commit(b, changes={test: b'a', PLAN: plan(test_changes=rows, evidence=evidence)})
            m = repo.commit(b, h, tree_from=h)
            result = repo.resolve(b, h, m)
            self.assertEqual(result['player']['required'], part == 'player')
            self.assertEqual(ci.execution_parts(repo.resolve(b, h, m, event='push')), ['source'])
            self.assertEqual(ci.execution_parts(repo.resolve(b, h, m, event='workflow_dispatch')), ['player'])
            with event_env(self.root, b, self.head, m), self.assertRaisesRegex(ValueError, 'Test merge'):
                ci.load_plan(root=self.root)

    def test_dispatch_main_and_each_matrix_member(self):
        repo, b = self.repo, self.base
        h = repo.commit(b, changes={PLAN: plan(modules=['tools.ci', 'production.solver']), 'game/main.gd': b'x'})
        m = repo.commit(b, h, tree_from=h)
        for part in ('player', 'tools.ci', 'production.solver'):
            selected = ci.execution_plan(repo.resolve(b, h, m), part)
            self.assertEqual((selected['plan_path'], selected['plan_sha256']),
                             (PLAN, sha256(plan(modules=['tools.ci', 'production.solver'])).hexdigest()))
            self.assertEqual((selected['base_commit'], selected['source_head'], selected['tested_checkout']), (b, h, m))
            with event_env(self.root, b, self.head, m), self.assertRaisesRegex(ValueError, 'Test merge'):
                ci.execution_plan(ci.load_plan(root=self.root), part)
        with self.assertRaisesRegex(ValueError, 'Unrequested'):
            ci.execution_plan(repo.resolve(b, h, m), 'tools')
        for event, modules in (('push', []), ('workflow_dispatch', ['tools.editor'])):
            result = repo.resolve(b, h, m, event=event, modules='tools.editor')
            self.assertEqual(result['modules'], modules)
            self.assertIsNone(result['plan_path'])
            self.assertEqual(result['package']['evidence']['mode'], 'none')
            self.assertEqual(result['player']['required'], event == 'workflow_dispatch')

    def test_gate_exposes_selected_original_for_pe(self):
        from unittest.mock import patch
        original = self.repo.resolve(self.base, self.head, self.merge)
        output = self.root / 'outputs'
        with (patch.object(ci, 'load_plan', return_value=original), patch.object(ci, 'summary'),
              patch.dict(os.environ, GITHUB_OUTPUT=str(output)), patch.object(sys, 'argv', ['ci_modular.py', 'plan'])):
            self.assertEqual(ci.main(), 0)
        self.assertIn(f'plan_identity=Plan {PLAN} / {sha256(plan()).hexdigest()}', output.read_text().splitlines())
        workflow = (ci.ROOT / '.github/workflows/ci-modular.yml').read_text(encoding='utf-8')
        self.assertIn('plan_identity: ${{ steps.selection.outputs.plan_identity }}', workflow)
        self.assertIn('name: ${{ needs.docs.outputs.plan_identity ', workflow.split('  ci-required:', 1)[1])

    def test_required_gate_rejects_unsuccessful_or_missing_work(self):
        workflow = (ci.ROOT / '.github/workflows/ci-modular.yml').read_text(encoding='utf-8')
        # Both verify steps and the gate re-read the same core selection digest.
        self.assertEqual(workflow.count('--binding "$CI_PLAN_BINDING"'), 3)
        self.assertIn('part: ${{ fromJSON(needs.docs.outputs.parts) }}', workflow)
        self.assertIn('python3 tools/ci_modular.py gate', workflow.split('  ci-required:', 1)[1])
        plan = {'event': 'pull_request', 'modules': ['tools.ci'], 'player': {'required': True},
                'package': {'evidence': {'mode': 'none'}}}
        binding = sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
        values = dict(docs_result='success', parts_result='success', parts='["player","tools.ci"]')

        def succeeds(**updates):
            try:
                ci.gate(plan, binding, **{**values, **updates})
            except ValueError:
                return False
            return True

        self.assertTrue(succeeds())
        for status in ('failure', 'cancelled', 'skipped', '', None):
            self.assertFalse(succeeds(docs_result=status))
            self.assertFalse(succeeds(parts_result=status))
        for parts in ('', '[]', '["player","player"]', None):
            self.assertFalse(succeeds(parts=parts))
