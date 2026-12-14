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
from test_ci_modular import event_env, package


PLAN = ci.PLAN_PATH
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
        self.base = self.repo.commit(changes={PLAN: encoded(package())})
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
        for raw in (encoded(package()), b' ' + encoded(package()) + b'\n'):
            h = repo.commit(b, changes={PLAN: raw})
            with self.assertRaisesRegex(ValueError, 'Inherited'):
                repo.resolve(b, h, repo.commit(b, h, tree_from=h))
        # H inherited the common ancestor's plan. Only B updated it.
        stale = repo.commit(b, changes={'README.md': b'doc'})
        with self.assertRaisesRegex(ValueError, 'differs between'):
            repo.resolve(head, stale, repo.commit(head, stale, changes={'README.md': b'doc'}))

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
        row = puzzle_record.runtime_row(record)
        catalog = {'format': categories.FORMAT, 'categories': [{'id': 'test', 'name': 'Test', 'order': 1}]}

        def registry(*rows):
            return encoded(dict(format='picross-runtime-registry-v9', categories=catalog['categories'], entries=rows))

        foreign = {'id': 'pz-foreign', 'name': 'Foreign'}
        runtime = production.RUNTIME
        start = repo.commit(self.base, changes={runtime: registry(), categories.PATH: encoded(catalog)})
        base = repo.commit(start, changes={runtime: registry(foreign), 'docs/old.md': b'old'})
        changes = {PLAN: encoded(production.package(job)), runtime: registry(row),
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
        for extra in ({runtime: registry(row)}, {runtime: registry(dict(foreign, name='Changed'), row)},
                      {runtime: registry(foreign, {'id': 'pz-other'}, row)}, {'docs/old.md': None},
                      {'game/main.gd': b'code'}, {record['definition']['file']: b'{}'}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                repo.resolve(base, head, repo.commit(base, head, changes=merged | extra), branch=branch)
        existing = repo.commit(base, changes={runtime: registry(foreign, row)})
        with self.assertRaisesRegex(ValueError, 'Registry'):
            repo.resolve(existing, head, repo.commit(existing, head, changes=merged), branch=branch)

    def test_dispatch_main_and_each_matrix_member(self):
        repo, b = self.repo, self.base
        h = repo.commit(b, changes={PLAN: plan(modules=['tools.ci', 'production.solver']), 'game/main.gd': b'x'})
        m = repo.commit(b, h, tree_from=h)
        for part in ('player', 'tools.ci', 'production.solver'):
            selected = ci.execution_plan(repo.resolve(b, h, m), part)
            self.assertEqual((selected['base_commit'], selected['source_head'], selected['tested_checkout']), (b, h, m))
            with event_env(self.root, b, self.head, m), self.assertRaisesRegex(ValueError, 'Test merge'):
                ci.execution_plan(ci.load_plan(root=self.root), part)
        with self.assertRaisesRegex(ValueError, 'Unrequested'):
            ci.execution_plan(repo.resolve(b, h, m), 'tools')
        for event, modules in (('push', []), ('workflow_dispatch', ['tools.editor'])):
            result = repo.resolve(b, h, m, event=event, modules='tools.editor')
            self.assertEqual(result['modules'], modules)
            self.assertEqual(result['package']['evidence']['mode'], 'none')
            self.assertTrue(result['player']['required'])

    def test_required_gate_rejects_unsuccessful_or_missing_work(self):
        workflow = (ci.ROOT / '.github/workflows/ci-modular.yml').read_text(encoding='utf-8')
        self.assertIn('part: ${{ fromJSON(needs.docs.outputs.parts) }}', workflow)
        gate = workflow.split('  ci-required:', 1)[1].split("python3 - <<'PY'\n", 1)[1].split('\n          PY', 1)[0]
        env = dict(os.environ, DOCS_RESULT='success', PARTS_RESULT='success', EXPECTED_PARTS='["player","tools.ci"]')

        def succeeds(**updates):
            return subprocess.run([sys.executable, '-c', textwrap.dedent(gate)], env=env | updates,
                                  capture_output=True).returncode == 0

        self.assertTrue(succeeds())
        for status in ('failure', 'cancelled', 'skipped', ''):
            self.assertFalse(succeeds(DOCS_RESULT=status))
            self.assertFalse(succeeds(PARTS_RESULT=status))
        for parts in ('', '[]', '["player","player"]'):
            self.assertFalse(succeeds(EXPECTED_PARTS=parts))
