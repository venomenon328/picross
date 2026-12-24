"""Campaign checker: shared bad forms, access minimums, released chapters and the real file."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import campaign_data as campaign

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'game/tests/fixtures/campaign'


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding='utf-8'))


def edited(value, changes):
    value = deepcopy(value)
    for path, new in changes:
        target = value
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = new
    return value


def pz(*names):
    return ['pz-test-' + name for name in names]


class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.example = load('example.json')
        self.nodes = self.example['chapters'][0]['nodes']
        self.puzzles = {node['puzzle']: True for node in self.nodes} | {'pz-test-hidden': False}

    def node(self, value, name, chapter=0):
        return next(n for n in value['chapters'][chapter]['nodes'] if n['puzzle'] == 'pz-test-' + name)

    def rules(self, raw):
        return {issue.rule for issue in campaign.decode(raw, self.puzzles)[1]}

    def test_shared_forms(self):
        # game/tests/campaign_cases.gd runs the same table through the game loader.
        forms = load('forms.json')
        self.assertEqual(campaign.decode((FIXTURES / 'example.json').read_bytes(), self.puzzles), (self.example, []))
        for row in forms['raw']:
            with self.subTest(row['name']):
                self.assertEqual(self.rules(row['text'].encode()), {row['rule']})
        for row in forms['edits']:
            with self.subTest(row['name']):
                self.assertIn(row['rule'], self.rules(json.dumps(edited(self.example, row['set'])).encode()))
        for row in forms['valid']:
            with self.subTest(row['name']):
                self.assertEqual(self.rules(json.dumps(edited(self.example, row['set'])).encode()), set())
        for raw in (b'\xff', b'"\xed\xa0\x80"', b'[' * 200000, b' ' * (campaign.MAX_BYTES + 1)):
            self.assertEqual(self.rules(raw), {'json'})

    def test_chapter_order_and_release_prefix(self):
        def chapter(name, kind, status):
            value = deepcopy(self.example['chapters'][0])
            value.update(id=name, kind=kind, status=status, map=name)
            for junction in value['junctions']:
                junction['id'] = name + '-' + junction['id']
            text = json.dumps(value).replace('pz-test-', f'pz-{name}-')
            self.puzzles.update({p.replace('pz-test-', f'pz-{name}-'): True for p in list(self.puzzles)})
            return json.loads(text)

        def rules(*chapters):
            return self.rules(json.dumps({'format': campaign.FORMAT, 'chapters': chapters}).encode())
        first, second = chapter('one', 'geographic', 'released'), chapter('two', 'geographic', 'draft')
        bonus = chapter('dream', 'bonus', 'released')
        self.assertEqual(rules(first, second, bonus), set())
        self.assertEqual(rules(second, first), {'release'})
        self.assertEqual(rules(bonus, first), {'order'})
        self.assertIn('ids', rules(first, first))

    def test_miles_table(self):
        expected = {'L1': (1, 1), 'L2': (1, 2), 'L3': (2, 2), 'L4': (3, 3), 'L5': (3, 3)}
        actual = {level: tuple(campaign.derive_miles(level, color) for color in (False, True)) for level in expected}
        self.assertEqual(actual, expected)
        self.assertEqual(sum(map(len, actual.values())), 10)

    def test_editorial_rules(self):
        stored = {node['puzzle']: node['miles'] for node in self.nodes}
        planning = {'ostasien': 'geographic'}
        self.assertEqual(campaign.check_editorial(self.example, stored.get, planning), [])
        changed = stored | {'pz-test-a1': 2, 'pz-test-a2': None}
        issues = campaign.check_editorial(self.example, changed.get, planning)
        self.assertEqual([(i.rule, i.chapter, i.subject) for i in issues],
                         [('miles', 'ostasien', 'pz-test-a1'), ('miles', 'ostasien', 'pz-test-a2')])
        released = edited(self.example, [[['chapters', 0, 'status'], 'released']])
        self.assertEqual(campaign.check_editorial(released, changed.get, planning), [])
        for wrong in ({}, {'ostasien': 'bonus'}):
            self.assertEqual([i.rule for i in campaign.check_editorial(released, changed.get, wrong)], ['planning'])

    def test_example_miles_and_shortest_routes(self):
        regular = [n for n in self.nodes if n['role'] != 'master']
        self.assertEqual((len(self.nodes), sum(n['miles'] for n in regular), sum(n['miles'] for n in self.nodes)), (28, 41, 50))
        self.assertEqual([note for note in campaign.deviations(self.example, lambda puzzle: ('L4', True)) if 'ostasien' in note], [])
        masters = {n['puzzle'] for n in self.nodes if n['role'] == 'master'}
        ends = pz('z3', 'z2', 'z1', 'm3', 'm2', 'm1')

        def shortest(closed):
            """Puzzles up to and including each goal and master, without one arm of the first junction."""
            allowed = {n['puzzle'] for n in self.nodes if n['puzzle'][8:-1] != closed}
            found, states = {}, {frozenset()}
            while len(found) < len(ends):
                states = {solved | {puzzle} for solved in states
                          for puzzle in campaign.open_nodes(self.nodes, solved) & allowed - solved}
                count = len(next(iter(states)))
                for puzzle in ends:
                    if any(puzzle in solved for solved in states):
                        found.setdefault(puzzle, count)
            return [found[puzzle] for puzzle in ends]
        self.assertEqual(shortest('a'), [9, 10, 11, 12, 13, 14])
        self.assertEqual(shortest('b'), [11, 12, 13, 14, 14, 15])
        self.assertLessEqual(masters, campaign.open_nodes(self.nodes, {n['puzzle'] for n in regular}))

    def released_pair(self):
        before = edited(self.example, [[['chapters', 0, 'status'], 'released'], [['chapters', 0, 'map'], 'ostasien']])
        return before, deepcopy(before)

    def test_released_chapter_allows_only_growth(self):
        before, after = self.released_pair()
        self.node(after, 'a1')['miles'] = 3
        self.node(after, 'z1')['gate'] = 14
        self.node(after, 'a3')['after'].append('pz-test-s1')
        self.node(after, 'm1')['at'] = {'side': 'left', 'x': 0.5, 'y': 1}
        after['chapters'][0]['map'] = 'ostasien-neu'
        after['chapters'][0]['junctions'][0]['arms'][0]['sign'] = None
        after['chapters'][0]['nodes'].append(dict(puzzle='pz-test-new', role='way', miles=1, gate=0,
                                                  after=pz('a2'), at={'side': 'left', 'x': 0.1, 'y': 0.2}))
        self.assertEqual(campaign.compare(before, after), ([], []))
        # Every solved state keeps its access, so a draw of random plays must too.
        draw = random.Random(935)
        for _ in range(200):
            solved = set()
            for _ in range(draw.randrange(30)):
                solved.add(draw.choice(sorted(campaign.open_nodes(before['chapters'][0]['nodes'], solved))))
            self.assertLessEqual(campaign.open_nodes(before['chapters'][0]['nodes'], solved),
                                 campaign.open_nodes(after['chapters'][0]['nodes'], solved))

    def test_released_chapter_rejects_withdrawal(self):
        def drop(name):
            return lambda c: c['nodes'].remove(next(n for n in c['nodes'] if n['puzzle'] == 'pz-test-' + name))

        def put(name, field, value):
            return lambda c: next(n for n in c['nodes'] if n['puzzle'] == 'pz-test-' + name).update({field: value})
        cases = [
            (drop('a4'), 'pz-test-a4'), (put('a4', 'puzzle', 'pz-test-new'), 'pz-test-a4'),
            (put('a4', 'role', 'goal'), 'pz-test-a4'), (put('b3', 'miles', 1), 'pz-test-b3'),
            (put('z1', 'gate', 17), 'pz-test-z1'), (put('j2', 'after', pz('a4')), 'pz-test-j2'),
            (lambda c: c['junctions'].pop(0), 'test-first'),
            (lambda c: c['junctions'][0].update(id='other'), 'test-first'),
            (lambda c: c['junctions'][0].update(puzzle='pz-test-j2'), 'test-first'),
            (lambda c: c['junctions'][1]['arms'].pop(), 'test-second'),
            (lambda c: c['junctions'][0]['arms'][0].update(id='other'), 'test-first'),
            (lambda c: c['junctions'][0]['arms'][0].update(entry='pz-test-b1'), 'test-first'),
            (lambda c: c.update(status='draft'), ''), (lambda c: c.update(id='nordeuropa'), ''),
            (lambda c: c.update(kind='bonus'), ''),
        ]
        for index, (change, subject) in enumerate(cases):
            with self.subTest(index):
                before, after = self.released_pair()
                change(after['chapters'][0])
                issues, _ = campaign.compare(before, after)
                self.assertIn(('released', 'ostasien', subject), [(i.rule, i.chapter, i.subject) for i in issues])
        self.assertEqual(campaign.compare(self.example, {'format': campaign.FORMAT, 'chapters': []}), ([], []))

    def test_released_order_and_tour_end(self):
        def file(*names):
            chapters = []
            for name in names:
                chapters.append(deepcopy(self.released_pair()[0]['chapters'][0]) | {'id': name})
            return {'format': campaign.FORMAT, 'chapters': chapters}
        self.assertEqual(campaign.compare(file('one', 'two'), file('one', 'two')), ([], []))
        self.assertEqual({i.chapter for i in campaign.compare(file('one', 'two'), file('two', 'one'))[0]}, {'one', 'two'})
        self.assertEqual({i.chapter for i in campaign.compare(file('one', 'two'), file('one', 'new', 'two'))[0]}, {'two'})
        issues, notes = campaign.compare(file('one'), file('one', 'two'))
        self.assertEqual(issues, [])
        self.assertIn('owner decision', notes[0])

    def test_deviations_are_only_reported(self):
        value = edited(self.example, [[['chapters', 0, 'nodes', 0, 'miles'], 3]])
        notes = campaign.deviations(value, lambda puzzle: ('L5', True))
        self.assertTrue(any('total miles' in note for note in notes))
        self.assertTrue(any('geographic chapters' in note for note in notes))
        self.assertFalse(any('master pz' in note or 'no master' in note for note in notes))
        self.assertEqual(campaign.check_rules(value, self.puzzles), [])

    def test_masters_are_only_reported(self):
        value = deepcopy(self.example)
        value['chapters'][0]['nodes'].remove(self.node(value, 'm1'))
        ratings = dict(zip(pz('m2', 'm3'), [('L4', False), ('L3', True)]))
        notes = [note for note in campaign.deviations(value, ratings.get) if 'pz-test' in note]
        self.assertEqual(notes, ['ostasien: goal pz-test-z1 has no master',
                                 'ostasien: master pz-test-m2 is L4 monochrome, expected color from L4',
                                 'ostasien: master pz-test-m3 is L3 color, expected color from L4'])
        unrated = campaign.deviations(value, lambda puzzle: None)
        self.assertIn('ostasien: master pz-test-m2 is unrated, expected color from L4', unrated)
        self.assertEqual(campaign.check_rules(value, self.puzzles), [])

    def test_base_commit_and_command(self):
        before, after = self.released_pair()
        self.node(after, 'z1')['gate'] = 30
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def git(*arguments):
                return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', '-c', 'core.autocrlf=false',
                                       *arguments], cwd=root, check=True, capture_output=True, text=True).stdout.strip()

            def commit(value):
                for path, content in value.items():
                    (root / path).parent.mkdir(parents=True, exist_ok=True)
                    (root / path).write_text(json.dumps(content), encoding='utf-8', newline='\n')
                git('add', '.')
                git('commit', '-qm', 'x')
                return git('rev-parse', 'HEAD')

            def run(*arguments):
                out, err = io.StringIO(), io.StringIO()
                with patch.object(campaign, 'ROOT', root), redirect_stdout(out), redirect_stderr(err):
                    return campaign.main(['check', *arguments]), out.getvalue(), err.getvalue()
            git('init', '-q')
            levels = {1: 'L1', 2: 'L3', 3: 'L5'}
            files = {'tools/plan_web/chapters.json': {'chapters': [{'id': 'ostasien', 'kind': 'geographic'}]},
                     'game/data/registry.json': {'entries': [
                         {'id': n['puzzle'], 'visible': True, 'definition': 'data/one.json',
                          'difficulty': {'level': levels[n['miles']]}} for n in self.nodes]},
                     campaign.EXAMPLE: {'format': campaign.FORMAT, 'chapters': []},
                     'game/data/one.json': {'palette': [{'id': 1}]}}
            missing = commit(files)
            old = commit({campaign.CAMPAIGN: before})
            broken = commit({campaign.CAMPAIGN: {'format': 'other'}})
            commit({campaign.CAMPAIGN: after})
            self.assertEqual((run()[0], run('--base', missing)[0]), (0, 0))
            self.assertIn('Note: ostasien: master pz-test-m1 is L5 monochrome, expected color from L4', run()[1])
            code, _, error = run('--base', old)
            self.assertEqual((code, error.strip()), (1, 'ostasien · pz-test-z1 · released: a gate may only fall'))
            for base in (broken, 'missing', '--help-me'):
                code, _, error = run('--base=' + base)
                self.assertEqual(code, 1)
                self.assertIn('Campaign check failed', error)
            draft = deepcopy(self.example)
            self.node(draft, 's1')['miles'] = 3
            commit({campaign.CAMPAIGN: draft})
            code, _, error = run()
            self.assertEqual(code, 1)
            self.assertIn('ostasien · pz-test-s1 · miles: 3 stored, 1 derived', error)

    def test_actual_campaign_file(self):
        value, issues, _ = campaign.check()
        self.assertEqual([campaign.line(issue) for issue in issues], [])
        self.assertEqual(value['format'], campaign.FORMAT)
        self.assertTrue((ROOT / campaign.CAMPAIGN).read_bytes().endswith(b'}\n'))


if __name__ == '__main__':
    unittest.main()
