"""Check the campaign file (#935). The game loader enforces the same form and rules.

    python tools/campaign_data.py check [--base COMMIT]

Editorial checks exist only here: planning chapter IDs, miles of drafts against
the current rating, and with --base the promise that a released chapter never
withdraws access. Deviations from the start configuration are only reported.
"""
from __future__ import annotations

import argparse
from collections import Counter, namedtuple
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = 'game/data/campaign.json'
# Neutral chapters of the campaign test mode while the campaign has none.
EXAMPLE = 'game/data/campaign-example.json'
FORMAT = 'picross-campaign-v1'
MAX_BYTES = 2 * 1024**2
ROLES = ('start', 'junction', 'way', 'goal', 'master')
KINDS = ('geographic', 'bonus')
# CAMPAIGN §5.1. Only level 2 distinguishes monochrome from color.
MILES = {'L1': (1, 1), 'L2': (1, 2), 'L3': (2, 2), 'L4': (3, 3), 'L5': (3, 3)}
# Same page geometry as game/model/campaign_data.gd: a centre moves over
# 397×373 pixels at 1280×720 and UI 125, two centres need 65 on one axis.
TRAVEL = (397, 373)
SPACING = 65
START = {
    'roles': {'start': 4, 'junction': 2, 'way': 16, 'goal': 3, 'master': 3},
    'miles': {1: 11, 2: 12, 3: 5}, 'regular': 41, 'total': 50,
    'gates': {'goal': [16, 16, 16], 'master': [22, 22, 22]},
    'chapters': {'geographic': 15, 'bonus': 2},
}

# A master is expected in color and at least at this level (CAMPAIGN §2.1).
MASTER_LEVELS = ('L4', 'L5')

Issue = namedtuple('Issue', 'rule chapter subject text')


def line(issue):
    return f'{issue.chapter or "-"} · {issue.subject or "-"} · {issue.rule}: {issue.text}'


def derive_miles(level, color):
    return MILES[level][bool(color)]


def _pairs(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError('duplicate key')
    return value


def _constant(name):
    raise ValueError(name)


def parse(raw):
    if not raw or len(raw) > MAX_BYTES or b'\r' in raw:
        raise ValueError('empty, larger than 2 MiB or not LF')
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=_constant)
    except RecursionError:
        raise ValueError('nested too deeply') from None


def _fields(value, expected):
    return isinstance(value, dict) and set(value) == set(expected)


def _id(value, limit=48):
    return isinstance(value, str) and len(value) <= limit and re.fullmatch('[a-z][a-z0-9-]*', value) is not None


def _number(value, low, high):
    return type(value) in (int, float) and low <= value <= high


def _integer(value, low, high):
    # JSON does not separate 2 from 2.0, and neither does the game.
    return _number(value, low, high) and value == int(value)


def _chapter_form(chapter):
    if not _fields(chapter, ('id', 'kind', 'status', 'map', 'nodes', 'junctions')) or not _id(chapter['id'], 64):
        return Issue('form', '', '', 'invalid chapter ID or fields')
    name = chapter['id']
    if chapter['kind'] not in KINDS or chapter['status'] not in ('draft', 'released'):
        return Issue('form', name, '', 'invalid kind or status')
    if (chapter['map'] is not None and not _id(chapter['map'], 64)
            or not isinstance(chapter['nodes'], list) or not isinstance(chapter['junctions'], list)):
        return Issue('form', name, '', 'invalid map, nodes or junctions')
    for node in chapter['nodes']:
        if (not _fields(node, ('puzzle', 'role', 'miles', 'gate', 'after', 'at'))
                or not isinstance(node['puzzle'], str) or not node['puzzle']):
            return Issue('form', name, '', 'invalid node puzzle or fields')
        subject = node['puzzle']
        if node['role'] not in ROLES or not _integer(node['miles'], 1, 3) or not _integer(node['gate'], 0, 90):
            return Issue('form', name, subject, 'invalid role, miles or gate')
        if not isinstance(node['after'], list) or not all(isinstance(p, str) for p in node['after']):
            return Issue('form', name, subject, 'invalid predecessors')
        at = node['at']
        if (not _fields(at, ('side', 'x', 'y')) or at['side'] not in ('left', 'right')
                or not _number(at['x'], 0, 1) or not _number(at['y'], 0, 1)):
            return Issue('form', name, subject, 'invalid position')
    for junction in chapter['junctions']:
        if (not _fields(junction, ('id', 'puzzle', 'arms')) or not _id(junction['id'])
                or not isinstance(junction['puzzle'], str)):
            return Issue('form', name, '', 'invalid junction ID or fields')
        if not isinstance(junction['arms'], list) or len(junction['arms']) not in (2, 3):
            return Issue('form', name, junction['id'], 'a junction has two or three arms')
        for arm in junction['arms']:
            if (not _fields(arm, ('id', 'entry', 'sign')) or not _id(arm['id'])
                    or not isinstance(arm['entry'], str) or arm['sign'] not in ('familiar', 'rare', None)):
                return Issue('form', name, junction['id'], 'invalid arm')
    return None


def check_form(value):
    if not _fields(value, ('format', 'chapters')) or value['format'] != FORMAT or not isinstance(value['chapters'], list):
        return [Issue('form', '', '', 'expected exactly format and chapters')]
    return [issue for issue in map(_chapter_form, value['chapters']) if issue]


def open_nodes(nodes, solved):
    """Puzzles of an open chapter whose path and gate are met, solved ones included."""
    miles = sum(node['miles'] for node in nodes if node['puzzle'] in solved)
    return {node['puzzle'] for node in nodes if node['puzzle'] in solved
            or (not node['after'] or solved.intersection(node['after'])) and miles >= node['gate']}


def _unreachable(nodes):
    masters = {node['puzzle'] for node in nodes if node['role'] == 'master'}
    solved = set()
    while (reached := open_nodes(nodes, solved) - masters) != solved:
        solved = reached
    return [node['puzzle'] for node in nodes if node['puzzle'] not in open_nodes(nodes, solved)]


def _cycle(nodes):
    waiting = {node['puzzle']: set(node['after']) for node in nodes}
    while ready := {puzzle for puzzle, after in waiting.items() if not after}:
        waiting = {puzzle: after - ready for puzzle, after in waiting.items() if puzzle not in ready}
    return list(waiting)


def _network(chapter):
    nodes = {node['puzzle']: node for node in chapter['nodes']}
    issues = []

    def add(rule, subject, text):
        issues.append(Issue(rule, chapter['id'], subject, text))

    for role in ('start', 'junction', 'goal'):
        if all(node['role'] != role for node in nodes.values()):
            add('roles', '', 'missing role ' + role)
    links = True
    masters = Counter()
    for puzzle, node in nodes.items():
        if (not node['after']) != (node['role'] == 'start'):
            add('after', puzzle, 'only a start has no predecessor')
        if len(set(node['after'])) != len(node['after']) or not set(node['after']) <= nodes.keys():
            add('after', puzzle, 'repeated or foreign predecessor')
            links = False
        for other in node['after']:
            before = nodes.get(other, {}).get('role')
            if before == 'master':
                add('after', puzzle, 'a master has no successor: ' + other)
            elif before == 'goal' and node['role'] != 'master':
                add('after', puzzle, 'only a master follows a goal: ' + other)
        if node['role'] == 'master':
            if len(node['after']) != 1 or nodes.get(node['after'][0], {}).get('role') != 'goal':
                add('after', puzzle, 'a master follows exactly one goal')
            elif masters[node['after'][0]]:
                add('after', puzzle, 'a goal has only one master: ' + node['after'][0])
            masters.update(node['after'])
        if (node['gate'] > 0) != (node['role'] in ('goal', 'master')):
            add('gate', puzzle, 'exactly goals and masters have a gate')
    if links and (looped := _cycle(chapter['nodes'])):
        add('after', looped[0], 'cycle')
    rows = Counter(junction['puzzle'] for junction in chapter['junctions'])
    for junction in chapter['junctions']:
        name, puzzle = junction['id'], junction['puzzle']
        if nodes.get(puzzle, {}).get('role') != 'junction' or rows[puzzle] > 1:
            add('junction', name, 'needs its own junction node')
        if len({arm['id'] for arm in junction['arms']}) != len(junction['arms']):
            add('ids', name, 'duplicate arm ID')
        entries = [arm['entry'] for arm in junction['arms']]
        for entry in entries:
            if entries.count(entry) > 1 or nodes.get(entry, {}).get('after') != [puzzle]:
                add('junction', entry, 'an arm entry follows exactly its own junction')
        for other, node in nodes.items():
            if puzzle in node['after'] and other not in entries:
                add('junction', other, 'every successor of a junction is an arm of ' + name)
    for puzzle, node in nodes.items():
        if node['role'] == 'junction' and not rows[puzzle]:
            add('junction', puzzle, 'junction without arms')
    for puzzle in _unreachable(chapter['nodes']):
        add('reach', puzzle, 'stays closed after all other regular puzzles')
    placed = list(nodes.values())
    for index, node in enumerate(placed):
        for other in placed[:index]:
            a, b = node['at'], other['at']
            if (a['side'] == b['side'] and abs(a['x'] - b['x']) * TRAVEL[0] < SPACING
                    and abs(a['y'] - b['y']) * TRAVEL[1] < SPACING):
                add('distance', node['puzzle'], 'too close to ' + other['puzzle'])
    return issues


def check_rules(value, puzzles):
    """The rules shared with the game. `puzzles` maps every registered ID to its visibility."""
    issues, seen, chapters, junctions, drafted, bonus = [], set(), set(), set(), set(), False
    for chapter in value['chapters']:
        name = chapter['id']
        if name in chapters:
            issues.append(Issue('ids', name, '', 'duplicate chapter ID'))
        chapters.add(name)
        if chapter['kind'] == 'bonus':
            bonus = True
        elif bonus:
            issues.append(Issue('order', name, '', 'geographic chapters come before bonus chapters'))
        if chapter['status'] == 'draft':
            drafted.add(chapter['kind'])
        elif chapter['map'] is None:
            issues.append(Issue('release', name, '', 'a released chapter needs a map'))
        elif chapter['kind'] in drafted:
            issues.append(Issue('release', name, '', 'a draft of the same kind comes first'))
        for node in chapter['nodes']:
            if not puzzles.get(node['puzzle']):
                issues.append(Issue('puzzle', name, node['puzzle'], 'not registered and visible'))
            if node['puzzle'] in seen:
                issues.append(Issue('puzzle', name, node['puzzle'], 'used more than once'))
            seen.add(node['puzzle'])
        for junction in chapter['junctions']:
            if junction['id'] in junctions:
                issues.append(Issue('ids', name, junction['id'], 'duplicate junction ID'))
            junctions.add(junction['id'])
        issues.extend(_network(chapter))
    return issues


def decode(raw, puzzles):
    """Return the value or None, and everything the game would reject."""
    try:
        value = parse(raw)
    except ValueError as error:
        return None, [Issue('json', '', '', f'not strict UTF-8 JSON with LF: {error}')]
    issues = check_form(value)
    return (None, issues) if issues else (value, check_rules(value, puzzles))


def check_editorial(value, miles, planning):
    """`miles` gives the derived value of a rated puzzle, `planning` the kind of each planned chapter."""
    issues = []
    for chapter in value['chapters']:
        if planning.get(chapter['id']) != chapter['kind']:
            issues.append(Issue('planning', chapter['id'], '', 'no planned chapter of this ID and kind'))
        if chapter['status'] == 'draft':
            for node in chapter['nodes']:
                if (expected := miles(node['puzzle'])) != node['miles']:
                    issues.append(Issue('miles', chapter['id'], node['puzzle'],
                                        f'{node["miles"]} stored, {expected or "no value"} derived from the current rating'))
    return issues


def compare(before, after):
    """Changes to released chapters that could withdraw access. Returns issues and notes."""
    issues, notes = [], []
    current = {chapter['id']: chapter for chapter in after['chapters']}
    for kind in KINDS:
        def released(value):
            return [c['id'] for c in value['chapters'] if c['kind'] == kind and c['status'] == 'released']
        old, new = released(before), released(after)
        for index, name in enumerate(old):
            if new[index:index + 1] != [name]:
                issues.append(Issue('released', name, '', 'a released chapter keeps its ID, kind, status and order'))
        if kind == 'geographic' and old and len(new) > len(old):
            notes.append(f'{", ".join(n for n in new if n not in old)}: another released geographic chapter moves the '
                         'end of the world tour. After the campaign start this needs its own owner decision.')
    for chapter in before['chapters']:
        name = chapter['id']
        if chapter['status'] != 'released' or name not in current:
            continue

        def add(subject, text):
            issues.append(Issue('released', name, subject, text))

        nodes = {node['puzzle']: node for node in current[name]['nodes']}
        for node in chapter['nodes']:
            puzzle, new = node['puzzle'], nodes.get(node['puzzle'])
            if new is None:
                add(puzzle, 'node removed')
                continue
            if new['role'] != node['role']:
                add(puzzle, 'role changed')
            if new['miles'] < node['miles']:
                add(puzzle, 'miles may only rise')
            if new['gate'] > node['gate']:
                add(puzzle, 'a gate may only fall')
            if not set(node['after']) <= set(new['after']):
                add(puzzle, 'predecessors may only be added')
        junctions = {junction['id']: junction for junction in current[name]['junctions']}
        for junction in chapter['junctions']:
            new = junctions.get(junction['id'])
            if new is None or new['puzzle'] != junction['puzzle']:
                add(junction['id'], 'junction removed or moved')
                continue
            arms = {arm['id']: arm['entry'] for arm in new['arms']}
            for arm in junction['arms']:
                if arms.get(arm['id']) != arm['entry']:
                    add(junction['id'], f'arm {arm["id"]} removed or moved')
    return issues, notes


def deviations(value, rating):
    """Differences from the start configuration of CAMPAIGN, for information only.
    `rating` gives the level of a rated puzzle and whether it has colors."""
    notes = []
    for chapter in value['chapters']:
        nodes = chapter['nodes']
        roles = Counter(node['role'] for node in nodes)
        total = sum(node['miles'] for node in nodes)
        regular = sum(node['miles'] for node in nodes if node['role'] != 'master')
        found = {
            'nodes per role': ({role: roles[role] for role in ROLES}, START['roles']),
            'puzzles per mile value': ({n: sum(node['miles'] == n for node in nodes) for n in (1, 2, 3)}, START['miles']),
            'regular and total miles': ((regular, total), (START['regular'], START['total'])),
        }
        for role, gates in START['gates'].items():
            found[role + ' gates'] = (sorted(node['gate'] for node in nodes if node['role'] == role), gates)
        notes += [f'{chapter["id"]}: {name} {actual}, start configuration {expected}'
                  for name, (actual, expected) in found.items() if actual != expected]
        led = {puzzle for node in nodes if node['role'] == 'master' for puzzle in node['after']}
        for node in nodes:
            if node['role'] == 'goal' and node['puzzle'] not in led:
                notes.append(f'{chapter["id"]}: goal {node["puzzle"]} has no master')
            elif node['role'] == 'master':
                level, color = rating(node['puzzle']) or (None, False)
                if level not in MASTER_LEVELS or not color:
                    actual = f'{level} {"color" if color else "monochrome"}' if level else 'unrated'
                    notes.append(f'{chapter["id"]}: master {node["puzzle"]} is {actual}, expected color from L4')
    if value['chapters']:
        kinds = Counter(chapter['kind'] for chapter in value['chapters'])
        notes += [f'{kinds[kind]} {kind} chapters, start configuration {count}'
                  for kind, count in START['chapters'].items() if kinds[kind] != count]
    return notes


def _load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def registry():
    """Visibility of every registered puzzle and a reader of its level and color."""
    entries = {entry['id']: entry for entry in _load('game/data/registry.json')['entries']}

    def rating(puzzle):
        entry = entries.get(puzzle)
        if entry is None or entry['difficulty'] is None:
            return None
        return entry['difficulty']['level'], len(_load('game/' + entry['definition'])['palette']) > 1
    return {name: entry['visible'] for name, entry in entries.items()}, rating


def _git(*arguments):
    return subprocess.run(['git', *arguments], cwd=ROOT, capture_output=True)


def base_file(commit):
    """The campaign at a commit. A commit without the file has no released chapters."""
    if _git('rev-parse', '--verify', '--quiet', '--end-of-options', commit + '^{commit}').returncode:
        raise ValueError('unknown base commit ' + commit)
    listed = _git('ls-tree', '-z', commit, '--', CAMPAIGN)
    if listed.returncode:
        raise ValueError('unreadable base commit ' + commit)
    if not listed.stdout:
        return {'format': FORMAT, 'chapters': []}
    shown = _git('cat-file', 'blob', f'{commit}:{CAMPAIGN}')
    if shown.returncode:
        raise ValueError('unreadable campaign file at ' + commit)
    value = parse(shown.stdout)
    if issues := check_form(value):
        raise ValueError(f'invalid campaign file at {commit}: {line(issues[0])}')
    return value


def check(base=None):
    puzzles, rating = registry()

    def miles(puzzle):
        found = rating(puzzle)
        return found and derive_miles(*found)
    planning = {chapter['id']: chapter['kind'] for chapter in _load('tools/plan_web/chapters.json')['chapters']}
    value, issues = decode((ROOT / CAMPAIGN).read_bytes(), puzzles)
    notes = []
    if value is not None:
        issues += check_editorial(value, miles, planning)
        notes = deviations(value, rating)
        if base is not None:
            changed, more = compare(base_file(base), value)
            issues += changed
            notes += more
    example, found = decode((ROOT / EXAMPLE).read_bytes(), puzzles)
    if example is not None:
        found += [issue for issue in check_editorial(example, miles, planning) if issue.rule == 'miles']
    issues += found
    return value, issues, notes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    command = commands.add_parser('check', help='check the form, all rules and the current ratings')
    command.add_argument('--base', metavar='COMMIT', help='also compare released chapters with this commit')
    options = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    try:
        value, issues, notes = check(options.base)
    except (OSError, ValueError) as error:
        print(f'Campaign check failed: {error}', file=sys.stderr)
        return 1
    for note in notes:
        print('Note: ' + note)
    for issue in issues:
        print(line(issue), file=sys.stderr)
    if issues:
        return 1
    print(f'Campaign OK: {len(value["chapters"])} chapters, '
          f'{sum(len(chapter["nodes"]) for chapter in value["chapters"])} puzzles')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
