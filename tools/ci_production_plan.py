"""Closed CI plan for one regular first integration, shared by both producers."""
import argparse
import json
from pathlib import Path
import re
import subprocess
if __package__:
    from . import ci_plan
    from .production_workspace import processes
else:
    import ci_plan
    from production_workspace import processes

FORMAT = 'production-ci-plan/v1'
# Original singleton generators on main. Bind storage to the product parent,
# independently of the payload format or the presence of either plan.
OLD_GENERATORS = frozenset({
    '2b4c9b3015af5484faba26aae505567cdbbe91db', '5823f882b38cef29fb9dfaa74d4e405e8d2416c3',
    '5918eebe8eee7583daf531c8ebf39f16ed2d35a0', 'a5ab650f6d36de03d9b926628a07f9bec7937b83',
})
ID = re.compile(r'pz-[a-z0-9][a-z0-9-]{0,59}')
RUNTIME = 'game/data/registry.json'


def product_branch(job):
    return 'content/integrate-' + job


def product_path(repository, job):
    return ci_plan.plan_path(repository, product_branch(job))


def original_path(git, parent, repository, job):
    entry = git('--no-replace-objects', 'ls-tree', '-z', parent, '--', 'tools/ci_production_plan.py')
    if entry.startswith(b'100644 blob ') and entry.split()[2].decode() in OLD_GENERATORS:
        return ci_plan.LEGACY
    return product_path(repository, job)


def prepare_plan(git, base, repository, job, raw):
    path = product_path(repository, job)
    ci_plan.inventory(git, base, addition=(path, raw))
    return path


def changed_metadata(base, head, *, root):
    raw = processes.check_output(['git', '--no-replace-objects', '-C', str(root), 'diff', '--raw',
                                   '--no-abbrev', '--no-renames', '-z', base, head])
    fields = raw.split(b'\0')
    if fields.pop() != b'' or len(fields) % 2:
        raise ValueError('Invalid changed-file metadata')
    changes = {}
    for metadata, path in zip(fields[::2], fields[1::2], strict=True):
        old_mode, new_mode, _, _, status = metadata.decode('ascii').lstrip(':').split()
        changes[path.decode('utf-8')] = (old_mode, new_mode, status)
    return changes


def package(job):
    if not isinstance(job, str) or not ID.fullmatch(job):
        raise ValueError('Expected regular puzzle ID')
    return {'format': FORMAT, 'puzzle_id': job, 'package': 'Integration-' + job, 'modules': [],
            'purpose': 'Gewählte finale Rätseldaten registrieren.',
            'omitted': 'Reine Inhaltsintegration. Adapter und registrierte Lieferung im Produktionslauf geprüft.',
            'test_changes': [], 'core_change': None,
            'evidence': {'mode': 'none', 'purpose': None, 'expires': None}}


def json_value(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def registry_additions(before, after, job, format_name, tables):
    """Permit one inserted row per table; preserve all other values and row order."""
    if (not isinstance(before, dict) or not isinstance(after, dict) or before.keys() != after.keys()
            or before.get('format') != format_name or any(
                key not in tables and json_value(before[key]) != json_value(after[key]) for key in before)):
        raise ValueError('Unrelated registry change')
    additions = []
    for table in tables:
        prior, rows = before.get(table), after.get(table)
        if (not isinstance(prior, list) or not isinstance(rows, list)
                or any(not isinstance(row, dict) or not isinstance(row.get('id'), str)
                       for row in prior + rows)):
            raise ValueError('Malformed registry table: ' + table)
        added = [row for row in rows if row['id'] == job]
        if (len(added) != 1 or any(row['id'] == job for row in prior)
                or json_value([row for row in rows if row['id'] != job]) != json_value(prior)):
            raise ValueError('Registry must add only ' + job + ' to ' + table)
        additions.append(added[0])
    return additions


def validate(plan, changes, branch, read, *, repository, historical=False):
    job = plan.get('puzzle_id')
    expected = package(job)
    if (plan.keys() != expected.keys() or any(
            plan[key] != expected[key] for key in expected if key not in {'purpose', 'omitted'})
            or any(not isinstance(plan[key], str) or not plan[key].strip() for key in ('purpose', 'omitted'))):
        raise ValueError('Invalid production package plan')
    if branch != product_branch(job):
        raise ValueError('Production package must match the integration branch')
    from tools.puzzle_production import puzzle_record, categories
    runtime, = registry_additions(read(RUNTIME, old=True), read(RUNTIME), job,
        'picross-runtime-registry-v9', ('entries',))
    record_path = f'content/puzzles/{job}.json'
    record = puzzle_record.decode(read(record_path, raw=True), job)
    definition = f'data/content/{job}.json'
    reveal = runtime.get('reveal')
    from tools.puzzle_production import authoring_info as notes, current_content
    from tools import work_refs
    if record["format"] == puzzle_record.FORMAT and not historical and repository != work_refs.TEST_REPO:
        if job != notes.PRIOR[0] or record["reveal"]["asset"]["sha256"] != notes.PRIOR_REVEAL:
            raise ValueError("New production requires a reviewed German note")
    if (record["save_slot"] != job or record["definition"]["file"] != "game/"+definition or
            reveal not in (f"art/content/{job}.png", f"art/content/{job}.svg")):
        raise ValueError("Record or runtime does not match the new puzzle")
    catalog = categories.validate(read(categories.PATH))
    puzzle_record.validate(record, job, read("game/"+definition, raw=True), category_catalog=catalog)
    puzzle_record.initial_info(record, catalog)
    if record["format"] == puzzle_record.INFO_FORMAT or job == notes.PRIOR[0]:
        path = "game/" + reveal
        if current_content.ref(path, read(path, raw=True)) != record["reveal"]["asset"]:
            raise ValueError("Wrong initial reveal bytes")
    if puzzle_record.runtime_row(record) != runtime:
        raise ValueError("Record projection does not match the new runtime row")
    new_runtime = read(RUNTIME)
    if (set(new_runtime) != {"format","entries","categories"} or new_runtime["categories"] != categories.ordered(catalog)
            or [row["id"] for row in new_runtime["entries"]] != sorted({row["id"] for row in new_runtime["entries"]})):
        raise ValueError("Invalid runtime category or row order")
    additions = {record_path, 'game/'+definition, 'game/'+reveal, f'game/art/content/{job}.txt',
                 *(f'game/art/catalog/{job}-ui{scale}.png' for scale in (100,125))}
    preference = record.get('background')
    projected = runtime.get('background')
    if not isinstance(preference,dict) or not isinstance(projected,dict):
        raise ValueError('Missing background decision')
    if preference.get('status') == 'selected':
        asset = f'art/backgrounds/{job}.png'
        ref = preference.get('asset')
        if not isinstance(ref,dict) or ref.get('file') != 'game/'+asset:
            raise ValueError('Foreign background asset')
        preference = {**preference,'asset':{**ref,'file':asset}}
        additions.update({'game/'+asset,f'game/art/backgrounds/{job}.txt'})
    elif preference.get('status') not in ('standard','none') or preference.get('asset') is not None:
        raise ValueError('Invalid background decision')
    if preference != projected:
        raise ValueError('Background projection differs')
    expected_changes = dict.fromkeys(additions, ('000000', '100644', 'A'))
    expected_changes[RUNTIME] = ('100644', '100644', 'M')
    if historical:
        expected_changes[ci_plan.LEGACY] = (('100644', '100644', 'M')
                                           if changes.get(ci_plan.LEGACY, ())[:1] == ('100644',) else ci_plan.ADD)
    else:
        expected_changes[product_path(repository, job)] = ci_plan.ADD
    if changes != expected_changes:
        extra = changes.keys() - expected_changes.keys()
        missing = expected_changes.keys() - changes.keys()
        wrong = {p for p in changes.keys() & expected_changes.keys() if changes[p] != expected_changes[p]}
        raise ValueError('Unexpected first integration diff: ' + ', '.join(sorted(extra | missing | wrong)))
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job')
    args = parser.parse_args()
    plan = package(args.job)
    def git(*args):
        return subprocess.check_output(['git', *args])

    branch = git('branch', '--show-current').decode().removesuffix('\n')
    if branch != product_branch(args.job):
        parser.error('Run on ' + product_branch(args.job))
    url = git('remote', 'get-url', '--push', '--all', 'origin').decode().removesuffix('\n')
    match = re.fullmatch(r'(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([^/]+/[^/]+?)(?:\.git)?', url)
    if not match:
        parser.error('Expected one GitHub origin for the product branch')
    raw = (json_value(plan) + '\n').encode()
    name = prepare_plan(git, 'HEAD', match[1], args.job, raw)
    path = Path(name)
    staged = git('ls-files', '--stage', '-z', '--', name)
    oid = subprocess.check_output(['git', 'hash-object', '--stdin'], input=raw).decode().strip()
    if staged and staged != f'100644 {oid} 0\t{name}\0'.encode():
        parser.error('Foreign staged package plan')
    if any(p.is_symlink() or getattr(p, 'is_junction', lambda: False)() for p in (path, *path.parents)):
        parser.error('Indirect package plan path')
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open('xb') as stream:
            stream.write(raw)
    except FileExistsError:
        if not path.is_file() or path.read_bytes() != raw:
            parser.error('Uncommitted package plan exists')
    print(name)


if __name__ == '__main__':
    main()
