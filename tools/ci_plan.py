"""Branch-owned package plans. No checkout or network needed for identity."""
from hashlib import sha256
import re

if __package__:
    from .ci_paths import is_plan_path
else:
    from ci_paths import is_plan_path


LEGACY = '.ci/package.json'
DIRECTORY = '.ci/plans'
MAINTENANCE = 'CI-PLAN-MAINTENANCE'
ADD = ('000000', '100644', 'A')
DELETE = ('100644', '000000', 'D')
MAX_FILE = 64 * 1024


def plan_path(repository, branch):
    if (not isinstance(repository, str)
            or not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?/[A-Za-z0-9_.-]+', repository)
            or repository.split('/')[1] in ('.', '..')):
        raise ValueError('Invalid head repository')
    if (not isinstance(branch, str) or branch.startswith('-') or branch.endswith('.')
            or '..' in branch or '@{' in branch or re.search(r'[\x00-\x20\x7f~^:?*\\[]', branch)
            or any(not part or part.startswith('.') or part.endswith('.lock') for part in branch.split('/'))):
        raise ValueError('Invalid head branch')
    raw = f'picross-ci-plan-path/v1\n{repository.lower()}\nrefs/heads/{branch}\n'.encode()
    return f'{DIRECTORY}/{sha256(raw).hexdigest()}.json'


def reserved(path):
    name = path.lower().replace('\\', '/')
    return any(name == p or name.startswith(p + '/') for p in (LEGACY, DIRECTORY))


def budget(sizes):
    count, total = len(sizes), sum(sizes)
    message = f'CI plan maintenance needed ({count} files, {total} bytes)'
    if any(size > MAX_FILE for size in sizes) or count > 1024 or total > 8 * 1024**2:
        raise ValueError(message + ': plan budget exceeded')
    if count >= 768 or total >= 6 * 1024**2:
        print('::warning::' + message, flush=True)


def inventory(git, commit, *, addition=None):
    """Check the flat archive including tree entries invisible in a recursive diff."""
    raw = git('--no-replace-objects', 'ls-tree', '-zl', commit, '--', DIRECTORY + '/')
    sizes = {}
    for row in raw.split(b'\0')[:-1]:
        meta, name = row.split(b'\t', 1)
        path = name.decode()
        mode, kind, _, size = meta.split()
        if not is_plan_path(path) or (mode, kind) != (b'100644', b'blob') or path in sizes:
            raise ValueError('Expected canonical regular 100644 package plan: ' + path)
        sizes[path] = int(size)
    if addition:
        path, data = addition
        if path in sizes or not is_plan_path(path):
            raise ValueError('CI plan path already occupied or invalid: ' + path)
        sizes[path] = len(data)
    budget(sizes.values())


def check_changes(plan, changes, path):
    """Only explicit maintenance may remove existing regular plans."""
    if changes.get(path) != ADD:
        raise ValueError('Expected one new 100644 package plan: ' + path)
    other = changes.keys() - {path}
    if plan.get('package') != MAINTENANCE:
        if any(reserved(p) for p in other):
            raise ValueError('Foreign or legacy plan mutation')
        return
    if (set(plan) != {'format', 'issue', 'package', 'modules', 'purpose', 'omitted',
                      'test_changes', 'core_change', 'evidence'}
            or any(not isinstance(plan[k], str) or not plan[k].strip() for k in ('issue', 'purpose', 'omitted'))
            or plan.get('format') != 'development-ci-plan/v1' or plan.get('modules') != ['tools.ci']
            or plan.get('test_changes') != [] or plan.get('core_change') is not None
            or plan.get('evidence') != {'mode': 'none', 'purpose': None, 'expires': None}
            or not other - {LEGACY}
            or any(changes[p] != DELETE or not (is_plan_path(p) or p == LEGACY) for p in other)):
        raise ValueError('Expected only explicit regular plan deletions for maintenance')
