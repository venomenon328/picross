"""Package-selected CI. Originals are verified in the producing job, not archived by default."""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

from ci_paths import content_path, idea_request_path, idea_request_scope
import ci_plan
import native_contract
import ci_production_plan as production_plan
from ci_tools import FULL_TOOLS, TOOL_GROUPS

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
FORMAT = 'development-ci-plan/v1'
NATIVE = native_contract.PACKAGE_GROUPS
PRODUCTION = ('solver', 'images', 'adapter', 'catalog')
PLAN_WEB_DATA = 'tools.plan_web.data'
PLAN_WEB_PATHS = frozenset({'tools/plan_web/chapters.json', 'tools/plan_web/candidates.json',
                            'tools/plan_web/puzzles.json'})
MODULES = (FULL_TOOLS, PLAN_WEB_DATA, *TOOL_GROUPS, 'preflight', 'delivery', 'sync.server',
           *(f'native.{g}' for g in NATIVE),
           *(f'production.{g}' for g in PRODUCTION))
# CI-KAT-A: internal execution parts only, derived from native.catalog. Never in MODULES,
# so plans and dispatch inputs cannot select them.
CATALOG_SPLIT_PARTS = tuple('native.' + g for g in native_contract.CATALOG_SPLITS)
CORE_PATHS = {Path(__file__).resolve().relative_to(ROOT).as_posix(), 'tools/test_ci_modular.py',
              '.github/workflows/ci-modular.yml', 'tools/build_main_player.py', 'tools/ci_paths.py',
              'tools/ci_production_plan.py', 'tools/ci_plan.py'}
SOFT_SECONDS = 600
GRAPHICS_ORIGINALS = PurePosixPath('native/groups/graphics/hs186')
WEB_REVIEW_FILE = 'web-review.zip'
PLAN_WEB_REVIEW_FILE = 'plan-web-preview.zip'


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Non-finite JSON number')))


def text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Missing ' + name)
    return value


def selected_modules(value):
    if (not isinstance(value, list) or any(not isinstance(v, str) or v not in MODULES for v in value)
            or len(value) != len(set(value))):
        raise ValueError('Unknown or duplicate CI module')
    native = [m.removeprefix('native.') for m in value if m.startswith('native.')]
    if native:
        native_contract.requested_groups(native)
    overlap = TOOL_GROUPS.keys() & set(value)
    if FULL_TOOLS in value and overlap:
        raise ValueError('tools already includes: ' + ', '.join(sorted(overlap)))
    return [module for module in MODULES if module in value]


def validate_package(plan, changed, *, repository, today=None):
    if (not isinstance(plan, dict) or set(plan) != {'format', 'issue', 'package', 'modules', 'purpose',
            'omitted', 'test_changes', 'core_change', 'evidence'} or plan['format'] != FORMAT):
        raise ValueError('Missing or unsupported package plan')
    if not re.fullmatch(r'https://github\.com/' + re.escape(repository) + r'/issues/[1-9][0-9]*', plan['issue']):
        raise ValueError('Issue must belong to this repository')
    for name in ('package', 'purpose', 'omitted'):
        text(plan[name], name)
    selected_modules(plan['modules'])
    if any(idea_request_scope(path) for path in changed) and PLAN_WEB_DATA not in plan['modules']:
        raise ValueError('Resolution request changes require ' + PLAN_WEB_DATA)
    if CORE_PATHS.intersection(changed):
        text(plan['core_change'], 'reason for a core change')
    elif plan['core_change'] is not None and not isinstance(plan['core_change'], str):
        raise ValueError('Invalid core change')
    rows = plan['test_changes']
    if not isinstance(rows, list):
        raise ValueError('Missing test lifecycle decisions')
    seen = set()
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {'path', 'disposition', 'reason'}
                or row['disposition'] not in {'core', 'change-scoped', 'temporary', 'remove'}):
            raise ValueError('Invalid test lifecycle decision')
        path = text(row['path'], 'test path')
        if path in seen or path not in changed:
            raise ValueError('Duplicate or unchanged lifecycle path: ' + path)
        seen.add(path)
        text(row['reason'], 'test purpose/retirement')
    required = {p for p in changed if re.search(r'(^|/)(test_[^/]+\.py|[^/]*_test\.py)$', p)
                or p.startswith('game/tests/')}
    if required - seen:
        raise ValueError('Missing lifecycle decisions: ' + ', '.join(sorted(required - seen)))
    evidence = plan['evidence']
    if not isinstance(evidence, dict) or set(evidence) != ({'mode', 'purpose', 'expires'} if evidence.get('mode') == 'none' else {'mode', 'purpose', 'expires', 'files'}):
        raise ValueError('Missing evidence lifecycle')
    if evidence['mode'] == 'none':
        if evidence['purpose'] is not None or evidence['expires'] is not None:
            raise ValueError('Unused evidence must not declare retention')
    elif evidence['mode'] in {'failure', 'review'}:
        text(evidence['purpose'], 'evidence recipient and purpose')
        files = evidence['files']
        parts = {'player', 'source', *plan['modules']}
        if not isinstance(files, dict) or not files or set(files) - parts:
            raise ValueError('Select exact review files by execution part')
        for paths in files.values():
            if (not isinstance(paths, list) or not paths or
                    any(not isinstance(p, str) or not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9._/-]*', p)
                        or any(part in ('', '.', '..') for part in p.split('/')) for p in paths)
                    or len(set(paths)) != len(paths)):
                raise ValueError('Select unique relative filenames without patterns')
        expires = date.fromisoformat(text(evidence['expires'], 'evidence deadline'))
        if expires.isoformat() != evidence['expires'] or expires <= (today or date.today()):
            raise ValueError('Expired evidence request')
    else:
        raise ValueError('Unknown evidence mode')
    return plan


def git(*args, root=ROOT):
    return subprocess.check_output(['git', *args], cwd=root).decode('utf-8').strip()


def player_requirement(paths, modules, *, event, nonregular=(), player_evidence=False):
    """Classify the full diff against the closed build-free path classes."""
    if event == 'workflow_dispatch':
        return {'required': True, 'reason': 'Explicit manual build'}
    if any(m == 'preflight' or m == 'delivery' or m.startswith('native.') for m in modules):
        return {'required': True, 'reason': 'Explicit player/toolchain module'}
    def document(path):
        if idea_request_scope(path):
            return False
        suffix = PurePosixPath(path).suffix.lower()
        return (suffix == '.md' and (path.startswith(('docs/', 'game/', 'tools/', '.github/')) or '/' not in path)
                or path.startswith('docs/') and suffix in {'.html', '.css', '.txt', '.png', '.jpg', '.jpeg', '.svg', '.webp', '.pdf'})
    # Keep tests separate from the server and data exceptions, even in mixed diffs.
    if event in ('pull_request', 'push') and not nonregular:
        other = [p for p in paths if not (document(p) or ci_plan.is_plan_path(p))]
        if other and all(re.fullmatch(r'(?:tools|tests/puzzle_production)/test_[A-Za-z0-9_]+\.py', p)
                         for p in other):
            if player_evidence:
                return {'required': True, 'reason': 'Explicit player evidence'}
            return {'required': False, 'reason': 'Only isolated Python tests, documents and package plan'}
    server = any(p.startswith('server/') for p in paths)
    if server and not nonregular and all(ci_plan.is_plan_path(p) or document(p) or
            re.fullmatch(r'server/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+', p)
            and not {'.', '..'}.intersection(p.split('/')) for p in paths):
        return {'required': False, 'reason': 'Only regular server files, documents and package plan'}
    if (paths and not nonregular and all(ci_plan.is_plan_path(p) or p in PLAN_WEB_PATHS or idea_request_path(p)
                                        or content_path(p) or document(p) for p in paths)):
        return {'required': False, 'reason': 'Only documents, inert puzzle content, planning data or package plan'}
    return {'required': True, 'reason': 'Development changes or no safely classifiable diff'}


def changed_metadata(base, head, *, root):
    return production_plan.changed_metadata(base, head, root=root)


def event_payload():
    payload = strict_json(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes())
    repository = text(payload.get('repository', {}).get('full_name'), 'repository identity')
    if repository != os.environ.get('GITHUB_REPOSITORY', repository):
        raise ValueError('Repository differs from the original event')
    return payload


def verified_pr(payload, *, root):
    """Bind the event to the actual merge object, even at shallow boundaries."""
    pr = payload['pull_request']
    base, head, merge = pr['base']['sha'], pr['head']['sha'], os.environ['GITHUB_SHA']
    if not all(isinstance(s, str) and re.fullmatch('[0-9a-f]{40}', s) for s in (base, head, merge)):
        raise ValueError('Full base, head and test merge SHAs are required')
    if git('rev-parse', 'HEAD', root=root) != merge:
        raise ValueError('Checkout differs from the original event SHA')
    types = subprocess.check_output(
        ['git', '--no-replace-objects', 'cat-file', '--batch-check=%(objecttype)'],
        input=f'{base}\n{head}\n{merge}\n'.encode(), cwd=root)
    if types.splitlines() != [b'commit'] * 3:
        raise ValueError('Expected three original commit objects')
    # Revision walks and %P can reflect grafts or shallow history instead.
    headers = git_bytes('cat-file', 'commit', merge, root=root).split(b'\n\n', 1)[0]
    parents = [line[7:] for line in headers.split(b'\n') if line.startswith(b'parent ')]
    if parents != [base.encode(), head.encode()]:
        raise ValueError('Test merge does not bind the original base and head')
    return base, head, merge


def git_bytes(*args, root):
    return subprocess.check_output(['git', '--no-replace-objects', *args], cwd=root)


def plan_blob(commit, path, *, root):
    entry = git_bytes('ls-tree', '-zl', commit, '--', path, root=root)
    if not entry.startswith(b'100644 blob ') or int(entry.split(b'\t')[0].split()[3]) > ci_plan.MAX_FILE:
        raise ValueError('Expected regular 100644 package plan within budget at ' + commit)
    return git_bytes('cat-file', 'blob', f'{commit}:{path}', root=root)


def load_plan(*, root=ROOT):
    """Resolve the original event for both selection and every execution part."""
    event = os.environ['GITHUB_EVENT_NAME']
    payload = event_payload()
    if event == 'pull_request':
        base, head, checkout = verified_pr(payload, root=root)
    elif event in {'push', 'workflow_dispatch'}:
        head = checkout = os.environ['GITHUB_SHA']
        base = payload.get('before') or head
        if base == '0' * 40:
            base = head
        if not all(re.fullmatch('[0-9a-f]{40}', s) for s in (base, head)):
            raise ValueError('A full base/head SHA is required')
        if git('rev-parse', 'HEAD', root=root) != checkout:
            raise ValueError('Checkout differs from the original event SHA')
        if event == 'push' and base != head:
            present = subprocess.run(['git', 'cat-file', '-e', base + '^{commit}'], cwd=root,
                                     capture_output=True)
            if present.returncode:
                # Multi-commit pushes may put the original before-SHA outside depth=2.
                git('fetch', '--no-tags', '--depth=1', 'origin', base, root=root)
    else:
        raise ValueError('Unsupported CI event')

    changed = changed_metadata(base, checkout, root=root)
    nonregular = [p for p, modes in changed.items() if set(modes[:2]) - {'000000', '100644'}]
    path = None
    ci_plan.inventory(lambda *args: subprocess.check_output(['git', *args], cwd=root), checkout)
    if event == 'pull_request':
        source = payload['pull_request']['head']
        repo = source.get('repo')
        repository = repo.get('full_name') if isinstance(repo, dict) else None
        path = ci_plan.plan_path(repository, source.get('ref'))
        owner, name = repository.split('/')
        label = source.get('label', owner + ':' + source['ref'])
        declared_owner = repo.get('owner', {})
        if (not isinstance(declared_owner, dict)
                or str(repo.get('name', name)).lower() != name.lower()
                or str(declared_owner.get('login', owner)).lower() != owner.lower()
                or not isinstance(label, str) or label.partition(':')[0].lower() != owner.lower()
                or label.partition(':')[2] != source['ref']):
            raise ValueError('Inconsistent head identity')
        if git_bytes('ls-tree', '-z', base, '--', path, root=root):
            raise ValueError('Inherited package plan or branch collision: ' + path)
        raw = plan_blob(head, path, root=root)
        if raw != plan_blob(checkout, path, root=root):
            raise ValueError('Package plan differs between PR head and test merge')
        candidate = strict_json(raw.decode())
        if not isinstance(candidate, dict):
            raise ValueError('Expected a package plan')
        ci_plan.check_changes(candidate, changed, path)
        if candidate.get('package') == ci_plan.MAINTENANCE:
            deleted = sorted(changed.keys() - {path})
            # Compare blob IDs in one pass, without loading every retired plan.
            old = git_bytes('ls-tree', '-rz', base, '--', ci_plan.DIRECTORY, ci_plan.LEGACY, root=root)
            oid = git_bytes('rev-parse', f'{head}:{path}', root=root).strip()
            for row in old.split(b'\0')[:-1]:
                meta, name = row.split(b'\t', 1)
                if name.decode() in changed and meta.split()[2] == oid:
                    raise ValueError('Plan rename instead of maintenance')
            summary('Removed package plans: ' + ', '.join(deleted))
        if candidate.get('format') == production_plan.FORMAT:
            def read(path, *, old=False, raw=False):
                sha = base if old else checkout
                data = git_bytes('cat-file', 'blob', f'{sha}:{path}', root=root)
                return data if raw else strict_json(data)

            package = production_plan.validate(candidate, changed, source['ref'], read, repository=repository)
        else:
            package = validate_package(candidate, changed, repository=payload['repository']['full_name'])
        selected = selected_modules(package['modules'])
    else:
        modules = payload.get('inputs', {}).get('modules', '') if event == 'workflow_dispatch' else ''
        selected = selected_modules(modules.split(',') if modules else [])
        # A dispatch is an explicit selection, not permission to reuse old review uploads.
        package = {'package': 'manual' if event == 'workflow_dispatch' else 'main',
                   'purpose': 'Explicit module dispatch' if selected else 'Core integration',
                   'evidence': {'mode': 'none', 'purpose': None, 'expires': None}}
        raw = json.dumps(package, sort_keys=True).encode()
    return {'format': 'development-ci-run/v1', 'source_head': head, 'base_commit': base,
            'tested_checkout': checkout, 'event': event, 'run_id': os.environ.get('GITHUB_RUN_ID', 'local'),
            'run_attempt': os.environ.get('GITHUB_RUN_ATTEMPT', '1'), 'modules': selected,
            'player': player_requirement(changed, selected, event=event, nonregular=nonregular,
                                         player_evidence='player' in package['evidence'].get('files', {})),
            'package': package, 'plan_path': path, 'plan_sha256': hashlib.sha256(raw).hexdigest()}


def summary(message):
    print(message, flush=True)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as stream:
            stream.write(message + '\n')


def command(args, name, work, rows, *, cwd=ROOT, env=None):
    started = time.monotonic()
    log = work / (name + '.log')
    with log.open('w', encoding='utf-8') as stream:
        process = subprocess.Popen(args, cwd=cwd, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, bufsize=1)
        try:
            with process.stdout:
                for line in process.stdout:
                    stream.write(line)
                    print(line, end='', flush=True)
            result = process.wait()
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
    rows.append({'module': name, 'exit_code': result, 'seconds': round(time.monotonic() - started, 3)})
    if result:
        raise ValueError(f'{name} failed with exit {result}')


def legacy_binding(plan):
    import production_contract
    native = [g for g in (*NATIVE, *native_contract.CATALOG_SPLITS) if 'native.' + g in plan['modules']]
    production = [g for g in PRODUCTION if 'production.' + g in plan['modules']]
    return {**plan, 'native_groups': native, 'native_expected': native_contract.coverage(native),
            'production_groups': production, 'production_expected': production_contract.coverage(production)}


def copy_file(source, destination):
    if source.is_symlink() or not source.is_file():
        raise ValueError('Unsafe diagnostic file: ' + str(source))
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def extract_player(archive, destination):
    with zipfile.ZipFile(archive) as zipped:
        names = zipped.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate player members')
        for info in zipped.infolist():
            path = PurePosixPath(info.filename)
            if (path.is_absolute() or '..' in path.parts or '\\' in info.filename
                    or (info.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError('Unsafe player archive')
        # The native archive also contains its technical product report.
        # Reuse only runtime files, user guidance and licenses in the download.
        for info in zipped.infolist():
            if (info.filename in {'picross-p1.exe', 'picross-p1.console.exe',
                                  'picross-p1.pck', 'README.txt', 'SPIELANLEITUNG.md'}
                    or info.filename.startswith('licenses/')):
                zipped.extract(info, destination)
    required = ('picross-p1.exe', 'picross-p1.console.exe', 'picross-p1.pck')
    if not all((destination / p).is_file() and (destination / p).stat().st_size > 0 for p in required):
        raise ValueError('Missing or empty Windows player exports')


def retain_evidence(evidence, success, *, today=None):
    if evidence['mode'] == 'none':
        return False
    if date.fromisoformat(evidence['expires']) <= (today or date.today()):
        return False
    return evidence['mode'] == 'review' or not success


def build_review_web(source_head, work, cache, rows):
    """Export the product head for manual review, independent of the CI test merge."""
    checkout = work / 'web-source'
    delivery = work / 'web-download'
    site = work / 'web-site'
    git('worktree', 'add', '--detach', str(checkout), source_head)
    try:
        if git('rev-parse', 'HEAD', root=checkout) != source_head:
            raise ValueError('Web review export checkout differs from source head')
        command([sys.executable, 'tools/build_web_player.py', '--cache-dir', str(cache),
                 '--output-dir', str(site)], 'web-review', work, rows, cwd=checkout)
        manifest = strict_json((site / 'build-manifest.json').read_text(encoding='utf-8'))
        if manifest['source_commit'] != source_head or manifest['kind'] != 'player':
            raise ValueError('Wrong web review build identity')
        delivery.mkdir()
        # The exporter writes its logs next to the site. Stage the validated
        # site itself in the download along with the local serving instructions.
        site.rename(delivery / 'site')
        shutil.copyfile(checkout / 'tools/web_tests/serve.py', delivery / 'serve.py')
        (delivery / 'README.txt').write_text(
            'Picross - manueller Web-Pruefbau\n'
            f'Produkt-Head: {source_head}\n'
            'ZIP entpacken und im entpackten Ordner ausfuehren:\n'
            '  python serve.py --build site --port 8765\n'
            'Im Testbrowser http://127.0.0.1:8765/ aufrufen.\n'
            'Ein separates Browserprofil fuer die Abnahme verwenden.\n'
            'Datei-Hashes und Toolchain stehen in site/build-manifest.json.\n',
            encoding='utf-8', newline='\n')
        shutil.make_archive(str(work / 'web-review'), 'zip', root_dir=delivery)
    finally:
        git('worktree', 'remove', str(checkout))


def run_plan_web_data(plan, work, rows, *, root=ROOT):
    from tools.plan_web import publication
    from tools.plan_web.idea_resolution import validate_pr

    evidence = plan['package']['evidence']
    review = (evidence['mode'] == 'review' and retain_evidence(evidence, True)
              and PLAN_WEB_REVIEW_FILE in evidence['files'].get(PLAN_WEB_DATA, []))
    tested, source = plan['tested_checkout'], plan['source_head']
    if plan['event'] == 'pull_request':
        batches = validate_pr(root, plan['base_commit'], tested)
        summary(f'PLAN-WEB resolution batches checked: {batches} at {tested}')
    checks = [(tested, ['tested_checkout'], review and tested == source)]
    if review:
        if tested == source:
            checks[0][1].append('source_head')
        else:
            checks.append((source, ['source_head'], True))
    work.mkdir()
    for commit, purposes, archive in checks:
        label = 'plan-web-review' if purposes == ['source_head'] else 'plan-web-data'
        bundle = work / label
        output = bundle.with_suffix('.zip') if archive else bundle
        command([sys.executable, '-m', 'tools.plan_web', 'build', '--kind', 'preview',
                 '--commit', commit, '--output', str(output)], label, work, rows, cwd=root)
        snapshot = publication.extract(output, bundle) if archive else publication.validate(bundle)
        if snapshot.get('commit') != commit or snapshot.get('kind') != 'preview':
            raise ValueError('Wrong PLAN-WEB preview commit or kind: ' + ', '.join(purposes))
        files = publication.decode((bundle / publication.MANIFEST).read_bytes())['files']
        summary('PLAN-WEB CHECKED ' + json.dumps({
            'purposes': purposes, 'commit': commit, 'kind': snapshot['kind'],
            'files': len(files), 'payload_bytes': sum(ref['bytes'] for ref in files.values()),
            'archive_bytes': output.stat().st_size if archive else 0,
        }))
        if archive:
            output.rename(work / PLAN_WEB_REVIEW_FILE)


def split_catalog(plan):
    """Only PR plans with the complete catalog and no evidence run it as two halves."""
    return (plan.get('event') == 'pull_request' and 'native.catalog' in plan['modules']
            and plan.get('package', {}).get('evidence', {}).get('mode') == 'none')


def execution_parts(plan):
    """Partition requested work without changing any module's proof obligations."""
    modules = selected_modules(plan['modules'])
    player = ['player'] if plan['player']['required'] and 'native.export' not in modules else []
    if split_catalog(plan):
        index = modules.index('native.catalog')
        modules = modules[:index] + list(CATALOG_SPLIT_PARTS) + modules[index + 1:]
    return player + modules or ['source']


def execution_plan(plan, part=None):
    if part is None:
        return plan
    if part not in execution_parts(plan):
        raise ValueError('Unrequested CI execution part: ' + part)
    return {**plan, 'modules': [part] if part in MODULES or part in CATALOG_SPLIT_PARTS else [],
            'player': {**plan['player'], 'required': part in ('player', 'native.export')}}


def gate(plan, binding, parts, docs_result, parts_result):
    """ci-required: the matrix must be exactly the parts of the independently re-read plan."""
    if docs_result != 'success':
        raise ValueError('Core did not succeed')
    if binding != hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest():
        raise ValueError('Gate selection differs from core selection')
    expected = execution_parts(plan)
    actual = strict_json(parts) if isinstance(parts, str) else None
    if (not isinstance(actual, list) or not actual or len(actual) != len(set(actual))
            or actual != expected):
        raise ValueError('Missing, duplicate, reordered or foreign execution parts')
    if parts_result != 'success':
        raise ValueError('Requested execution parts failed, were cancelled or skipped')
    return expected


def setup_flags(selection):
    modules = selection['modules']
    player = selection['player']['required']
    groups = [TOOL_GROUPS[module] for module in modules if module in TOOL_GROUPS]
    return {
        'player': player,
        # sync.server starts real Godot clients against the service (ZEIT-SYNC-B).
        'toolchain': player or any(m in ('preflight', 'delivery', 'sync.server') or m.startswith('native.')
                                   for m in modules),
        'images': player or FULL_TOOLS in modules or any(group.images for group in groups)
                  or any(m.startswith(('native.', 'production.')) for m in modules),
        'cryptography': FULL_TOOLS in modules or any(group.cryptography for group in groups),
        'delivery': 'delivery' in modules,
    }


def validate_sync_result(plan, result):
    binding = {key: plan[key] for key in ('source_head', 'base_commit', 'tested_checkout', 'run_id', 'run_attempt')}
    expected = {f'SYNC-A-{n:02}': 'passed' for n in range(1, 10)}
    if result != {'binding': binding, 'results': expected}:
        raise ValueError('Missing, failed or incorrectly bound sync.server evidence')


def execute(plan, output, cache, *, part=None):
    original = plan
    plan = execution_plan(plan, part)
    output.mkdir(parents=True, exist_ok=False)
    player, diagnostics = output / 'player', output / 'diagnostics'
    started, rows, success, error = time.monotonic(), [], False, None
    player_ready = False
    elapsed_before = max(0, time.time() - float(os.environ.get('CI_STARTED_AT', time.time())))
    warning = threading.Timer(max(0, SOFT_SECONDS - elapsed_before), lambda: print(
        '::warning::CI exceeded the 10 minute soft goal; verification continues.', flush=True))
    warning.daemon = True
    warning.start()
    package = plan['package']
    evidence = package['evidence']
    graphics_review = (evidence.get('files', {}).get('native.graphics', [])
                       if evidence['mode'] == 'review' and retain_evidence(evidence, True) else [])
    player_required = plan['player']['required']
    attempt = plan['run_attempt']
    os.environ.update(P1_PREFLIGHT_SOURCE_COMMIT=plan['source_head'], P1_BASE_COMMIT=plan['base_commit'],
                      RP1_SOURCE_HEAD=plan['source_head'], RP1_BASE_COMMIT=plan['base_commit'],
                      CI_SELECTION_ATTEMPT=attempt)
    try:
        with tempfile.TemporaryDirectory(prefix='picross-ci-', dir=output.parent) as temporary:
            work = Path(temporary)
            binding = legacy_binding(plan)
            try:
                # When required, build before optional tests so failures retain a usable player.
                if player_required and 'native.export' not in plan['modules']:
                    command([sys.executable, 'tools/build_main_player.py', '--cache-dir', str(cache),
                             '--output-dir', str(player)], 'windows-player', work, rows)
                    player_ready = True
                for module in plan['modules']:
                    if module == FULL_TOOLS or module in TOOL_GROUPS:
                        command([sys.executable, 'tools/ci_tools.py', module], module, work, rows)
                if FULL_TOOLS in plan['modules']:
                    preview = PLAN_WEB_REVIEW_FILE
                    if (evidence['mode'] == 'review' and retain_evidence(evidence, True)
                            and preview in evidence.get('files', {}).get(FULL_TOOLS, [])):
                        command([sys.executable, '-m', 'tools.plan_web', 'build', '--commit', plan['source_head'],
                                 '--output', str(work / preview)], 'plan-web-preview', work, rows)
                if PLAN_WEB_DATA in plan['modules']:
                    module_work = work / PLAN_WEB_DATA
                    run_plan_web_data(plan, module_work, rows)
                    command([sys.executable, 'tools/ci_plan_web_data_test.py', '-v'],
                            'plan-web-data-tests', module_work, rows)
                if 'sync.server' in plan['modules']:
                    result = work / 'sync.json'
                    args = [sys.executable, 'server/save_sync/test_integration.py', str(result), '--cache-dir', str(cache)]
                    command(args, 'sync.server', work, rows)
                    validate_sync_result(plan, strict_json(result.read_text(encoding='utf-8')))
                if 'preflight' in plan['modules']:
                    command([sys.executable, 'tools/p1_preflight.py', '--cache-dir', str(cache),
                             '--output-dir', str(work / 'preflight')], 'preflight', work, rows)
                if binding['native_groups']:
                    hs_originals = [path.name for name in graphics_review
                                    if (path := PurePosixPath(name)).parent == GRAPHICS_ORIGINALS
                                    and path.suffix == '.png']
                    native_options = {}
                    if native_contract.CATALOG_GROUPS.keys() & set(binding['native_groups']):
                        native_options['CI_NATIVE_PLAN'] = json.dumps({
                            key: original[key] for key in ('plan_path', 'plan_sha256')})
                    if hs_originals:
                        native_options['P1_HS_REVIEW_ORIGINALS'] = json.dumps(hs_originals)
                    if native_options:
                        native_options = {'env': {**os.environ, **native_options}}
                    command([sys.executable, 'tools/p1_product.py', '--cache-dir', str(cache),
                             '--output-dir', str(work / 'native'), '--groups', ','.join(binding['native_groups'])],
                            'native', work, rows, **native_options)
                    from native_results import validate_all
                    validate_all(binding, work / 'native/technical', work / 'native', {'product_attempt': attempt}, attempt)
                    if 'export' in binding['native_groups']:
                        extract_player(work / 'native/picross-p1-windows-x86_64.zip', player)
                        player_ready = True
                    if 'graphics' in binding['native_groups'] and WEB_REVIEW_FILE in graphics_review:
                        build_review_web(plan['source_head'], work, cache, rows)
                if binding['production_groups']:
                    command([sys.executable, 'tools/production_ci.py', '--groups', ','.join(binding['production_groups']),
                             '--output-dir', str(work / 'production')], 'production', work, rows)
                    from production_results import files, validate_all
                    # The reader consumes compact original evidence, as in the
                    # diagnostic transport, not mutable internal ZA checkouts.
                    evidence = work / 'production-check'
                    for row in files(work / 'production', staging=True):
                        copy_file(work / 'production' / row['file'], evidence / row['file'])
                    copy_file(work / 'production/production-result.json', evidence / 'production-result.json')
                    validate_all(binding, evidence, {'production_attempt': attempt}, attempt)
                if 'delivery' in plan['modules']:
                    command([sys.executable, 'tools/build_web_player.py', '--cache-dir', str(cache),
                             '--output-dir', str(work / 'web-player')], 'delivery-build', work, rows)
                    command([sys.executable, 'tools/web_tests/ssh_reference.py', '--build', str(work / 'web-player'),
                             '--output', str(work / 'delivery')], 'delivery', work, rows)
                if player_required and (not player_ready or not player.is_dir()):
                    raise ValueError('Mandatory Windows player missing')
                if git('status', '--porcelain') or git('rev-parse', 'HEAD') != plan['tested_checkout']:
                    raise ValueError('Tested sources changed during CI')
                success = True
            except Exception as exc:
                error = str(exc)
            finally:
                if retain_evidence(package['evidence'], success):
                    requested = package['evidence']['files']
                    parts = [part] if part else execution_parts(plan)
                    for item in parts:
                        originals = work / item if item == PLAN_WEB_DATA else work
                        for name in requested.get(item, []):
                            source = originals / name
                            if source.resolve() != source.absolute() or not source.is_file():
                                raise ValueError('Selected review original missing or indirect: ' + name)
                            if evidence['mode'] == 'review':
                                with source.open('rb') as stream:
                                    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
                                print('REVIEW ORIGINAL ' + json.dumps({
                                    'source_head': plan['source_head'], 'expires': evidence['expires'],
                                    'file': name, 'bytes': source.stat().st_size, 'sha256': digest,
                                }), flush=True)
                            copy_file(source, diagnostics / item / name)
    except Exception as exc:
        success, error = False, str(exc)
    finally:
        warning.cancel()
        seconds = round(time.monotonic() - started, 3)
        def size(directory):
            return sum(p.stat().st_size for p in directory.rglob('*') if p.is_file()) if directory.exists() else 0
        report = {'accepted': success, 'binding': original,
                  'execution': {'part': part, 'modules': plan['modules'], 'player': plan['player']},
                  'modules': rows, 'seconds': seconds,
                  'ci_seconds_before_upload': round(elapsed_before + seconds, 3),
                  'soft_goal_exceeded': elapsed_before + seconds > SOFT_SECONDS, 'player_bytes': size(player),
                  'diagnostic_bytes': size(diagnostics), 'error': error}
        # Compact metadata is an Actions log/summary, not an additional artifact.
        summary('## Modular CI result\n\n```json\n' + json.dumps(report, indent=2) + '\n```')
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
                stream.write('player=' + str(player_ready).lower() + '\n')
                stream.write('diagnostics=' + str(diagnostics.is_dir()).lower() + '\n')
                if diagnostics.is_dir():
                    stream.write('retention=' + str(max(1, min(7, (date.fromisoformat(package['evidence']['expires']) - date.today()).days))) + '\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'run', 'gate'])
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--cache-dir', type=Path)
    parser.add_argument('--binding', help='Digest of the full plan selected by the core')
    parser.add_argument('--part', help='One exact source-bound execution part; omitted runs the complete plan')
    args = parser.parse_args()
    try:
        plan = load_plan()
        binding = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
        if args.binding is not None and args.binding != binding:
            raise ValueError('Execution plan differs from core selection')
        selected = execution_plan(plan, args.part)
        if args.action == 'gate':
            parts = gate(plan, args.binding, os.environ.get('EXPECTED_PARTS'),
                         os.environ.get('DOCS_RESULT'), os.environ.get('PARTS_RESULT'))
            summary('All requested execution parts succeeded: ' + ', '.join(parts))
            return 0
        if args.action == 'plan':
            summary('## CI selection\n\n```json\n' + json.dumps(plan, indent=2) + '\n```')
            if os.environ.get('GITHUB_OUTPUT'):
                with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
                    if plan.get('plan_path'):
                        stream.write(f"plan_identity=Plan {plan['plan_path']} / {plan['plan_sha256']}\n")
                    for key, value in {'binding': binding, 'parts': json.dumps(execution_parts(plan), separators=(',', ':')),
                                       'modules': ','.join(selected['modules']),
                                       **{flag: str(value).lower() for flag, value in setup_flags(selected).items()}}.items():
                        stream.write(key + '=' + value + '\n')
            return 0
        if not args.output_dir or not args.cache_dir:
            parser.error('run requires output and cache directories')
        return 0 if execute(plan, args.output_dir.resolve(), args.cache_dir.resolve(), part=args.part)['accepted'] else 1
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        print('CI FAIL: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

