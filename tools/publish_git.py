"""Check the exact outgoing history before sending Git objects to origin."""
import argparse
import base64
from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
import re
import subprocess
if __package__:
    from .production_workspace import processes
else:
    from production_workspace import processes
from pathlib import Path

try:
    from .puzzle_production import writer_wait
    from .ci_growth import forbidden, SHA
    from .work_refs import CLEAN_MAIN, REPOSITORY
    from . import publication_diagnostic as diagnostics, work_refs
except ImportError:
    from puzzle_production import writer_wait
    from ci_growth import forbidden, SHA
    from work_refs import CLEAN_MAIN, REPOSITORY
    import publication_diagnostic as diagnostics
    import work_refs

GITHUB_REMOTE = 'https://github.com/' + REPOSITORY + '.git'
REMOTE = GITHUB_REMOTE
_remote_token = ContextVar('git_remote_token', default=None)


class BasisAdvanced(ValueError):
    """The publisher observed a Main mismatch at a bound check."""


class RefConflict(ValueError):
    """The expected ref generation lost a compare-and-swap race."""


class RefAccessDenied(ValueError):
    """Git rejected the authenticated operation."""


class PushUnconfirmed(ValueError):
    """The Git push may have reached the remote."""


def rejected_generation(error):
    return (b'stale info' in error or b'cannot lock ref' in error and
            (b'reference already exists' in error or b'but expected' in error))


@contextmanager
def use_remote_token(token):
    scope = _remote_token.set(token)
    try:
        yield
    finally:
        _remote_token.reset(scope)


def check_push_url(command, env, destination=None):
    try:
        values = processes.run([*command, 'config', '-z', '--get-regexp', r'^url\..*\.pushinsteadof$'],
                                env=env, capture_output=True, timeout=writer_wait.io_timeout(15))
    except (OSError, subprocess.SubprocessError):
        writer_wait.io_timeout()
        raise ValueError('Git push destination could not be verified; inspect the Git configuration') from None
    if values.returncode not in (0, 1):
        raise ValueError('Git push destination could not be verified; inspect the Git configuration')
    for entry in values.stdout.split(b'\0'):
        _, separator, prefix = entry.partition(b'\n')
        if separator and (destination or GITHUB_REMOTE).encode().startswith(prefix):
            raise ValueError('Git push destination may be rewritten; inspect matching pushInsteadOf configuration')

def diagnostic_repository(asset_origin=None):
    if asset_origin is None:
        return REPOSITORY if REMOTE == GITHUB_REMOTE else None
    return asset_origin.repository if asset_origin == work_refs.EXTERNAL_ASSETS else None


def publication_scope(specs, *, asset_origin=None):
    value = diagnostics.new(diagnostic_repository(asset_origin), specs)
    active = diagnostics.active()
    if (value is not None and active is not None and value['repository'] == active['repository']
            and diagnostics.specs(value) == diagnostics.specs(active)):
        value = active
    return diagnostics.scope(value)


def push_context(args, asset_origin):
    # Derive only from the actual checked lease/refspec arguments.
    if 'push' not in args or '--' not in args or not all(isinstance(arg, str) for arg in args):
        return None
    index = args.index('--')
    repo = diagnostic_repository(asset_origin)
    remote = GITHUB_REMOTE if asset_origin is None else 'https://github.com/' + str(repo) + '.git'
    if repo is None or args[index + 1:index + 2] != (remote,):
        return None
    leases = {}
    for arg in args[:index]:
        if arg.startswith('--force-with-lease='):
            ref, sep, expected = arg.removeprefix('--force-with-lease=').partition(':')
            if not sep or ref in leases:
                return None
            leases[ref] = expected or None
    rows = []
    for arg in args[index + 2:]:
        target, sep, ref = arg.partition(':')
        if not sep or ref not in leases:
            return None
        rows.append((ref, leases.pop(ref), target or None))
    if leases or not 1 <= len(rows) <= 2 or len(rows) == 2 and '--atomic' not in args[:index]:
        return None
    return diagnostics.new(repo, rows)


def git(root, *args, data=None, asset_origin=None):
    operation = next((name for name in ('ls-remote', 'push', 'fetch') if name in args), 'git-local')
    with writer_wait.measure(operation):
        try:
            return _dispatch_git(root, args, data, asset_origin)
        except (ValueError, subprocess.TimeoutExpired) as exc:
            if isinstance(exc, subprocess.TimeoutExpired) or str(exc) in (
                    'Git transport timed out', 'Git push: transport timed out; read back the expected ref'):
                writer_wait.count('Timeout-' + operation)
            raise


def _dispatch_git(root, args, data, asset_origin):
    value = push_context(args, asset_origin)
    if value is None:
        return _git(root, *args, data=data, asset_origin=asset_origin)
    active = diagnostics.active()
    if (active is not None and active['repository'] == value['repository']
            and diagnostics.specs(active) == diagnostics.specs(value)):
        return _git(root, *args, data=data, asset_origin=asset_origin, diagnostic=active)
    with diagnostics.scope(value):
        return _git(root, *args, data=data, asset_origin=asset_origin, diagnostic=value)


def _git(root, *args, data=None, asset_origin=None, diagnostic=None):
    command = ['git', '--no-replace-objects', '--no-lazy-fetch', '-C', str(root)]
    token = _remote_token.get()
    remote, https_url = REMOTE, GITHUB_REMOTE
    if asset_origin is not None:
        from . import work_refs
        if asset_origin != work_refs.external_assets():
            raise ValueError('Unbound asset Git origin')
        remote = https_url = 'https://github.com/' + asset_origin.repository + '.git'
        token = work_refs.asset_credential(asset_origin)
    if (asset_origin is None and not token) or remote not in args:
        try:
            return diagnostics.dispatch(diagnostic, processes.check_output, [*command, *args], input=data,
                                        timeout=writer_wait.io_timeout(180),
                                           stderr=subprocess.PIPE if 'push' in args else None)
        except subprocess.TimeoutExpired:
            writer_wait.io_timeout()
            raise
        except subprocess.CalledProcessError as exc:
            if 'push' in args and rejected_generation(exc.stderr.lower()):
                raise RefConflict('Git push: expected ref generation changed') from None
            raise
    # Resolve rewrites without giving Git any publisher credential. The fixed
    # URL is the only destination allowed to receive it.
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(('GIT_', 'GH_', 'GITHUB_TOKEN'))}
    if remote == https_url and ('push' in args or args[-1] == 'refs/heads/main'):
        check_push_url(command, env, https_url)
    try:
        target = processes.check_output([*command, 'ls-remote', '--get-url', remote],
                                         env=env, stderr=subprocess.PIPE, timeout=writer_wait.io_timeout(15)).decode().strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        writer_wait.io_timeout()
        raise ValueError('Git destination could not be verified; inspect the Git configuration') from None
    if target != remote:
        raise ValueError('Git destination differs from the configured publisher repository; inspect URL rewrites')
    config = [('core.hooksPath', os.devnull), ('credential.helper', ''), ('core.askPass', ''),
              ('http.followRedirects', 'false'), ('http.sslVerify', 'true'), ('http.extraHeader', '')]
    if remote == https_url:
        env['GIT_ALLOW_PROTOCOL'] = 'https'
    if remote == https_url and token:
        header = base64.b64encode(('x-access-token:' + token).encode('ascii')).decode('ascii')
        key = 'http.' + https_url + '.extraHeader'
        config.extend([(key, ''), (key, 'Authorization: Basic ' + header)])
    env.update(GIT_CONFIG_COUNT=str(len(config)), GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never')
    for idx, (key, value) in enumerate(config):
        env[f'GIT_CONFIG_KEY_{idx}'] = key
        env[f'GIT_CONFIG_VALUE_{idx}'] = value
    try:
        return diagnostics.dispatch(diagnostic, processes.check_output, [*command, *args], input=data,
                                    env=env, stderr=subprocess.PIPE, timeout=writer_wait.io_timeout(180))
    except subprocess.CalledProcessError as exc:
        # Git, helpers and remote hooks may return sensitive text. Classify it
        # locally and only report the operation and a fixed recovery message.
        error = (exc.stderr or b'').lower()
        operation = next((word for word in args if word in ('ls-remote', 'fetch', 'push')), 'remote')
        if b'401' in error or b'authentication failed' in error:
            raise RefAccessDenied(f'Git {operation}: authentication failed; verify the selected GitHub credential') from None
        elif any(marker in error for marker in (b'403', b'permission', b'not found', b'denied')):
            raise RefAccessDenied(f'Git {operation}: access refused; check the concrete Git ref operation in the selected context') from None
        elif operation == 'push' and rejected_generation(error):
            raise RefConflict('Git push: expected ref generation changed') from None
        elif any(marker in error for marker in (b'rejected', b'non-fast-forward')):
            detail = 'ref update refused; read back the ref and check its expected generation'
        elif b'429' in error or b'rate limit' in error:
            detail = 'rate limited; wait before retrying after checking the ref'
        elif operation == 'push':
            raise PushUnconfirmed('Git push: transport failed; read back the expected ref') from None
        else:
            detail = 'transport failed; check the connection and read back the ref before retrying'
        raise ValueError(f'Git {operation}: {detail}') from None
    except subprocess.TimeoutExpired:
        writer_wait.io_timeout()
        if 'push' in args:
            raise PushUnconfirmed('Git push: transport timed out; read back the expected ref') from None
        raise ValueError('Git transport timed out') from None
    except OSError:
        raise ValueError('Git transport unavailable or timed out; check the connection and read back the ref') from None


def check_range(root, head, bases, *, anchor=None):
    anchor = anchor or CLEAN_MAIN
    if git(root, 'rev-parse', '--is-shallow-repository').strip() != b'false':
        raise ValueError('Complete Git history required')
    try:
        partial = processes.run(['git', '-C', str(root), 'config', '--get-regexp',
                                  r'^(extensions\.partialclone|remote\..*\.(promisor|partialclonefilter))$'],
                                 capture_output=True, timeout=writer_wait.io_timeout(180))
    except subprocess.TimeoutExpired:
        writer_wait.io_timeout()
        raise
    if partial.returncode != 1:
        raise ValueError('Full object database required for pre-publication verification')
    if not bases or not all(SHA.fullmatch(x) for x in [head, anchor, *bases]):
        raise ValueError('Full source and boundary commits required')
    git(root, 'merge-base', '--is-ancestor', anchor, head)
    commits = git(root, 'rev-list', '--reverse', head, '--not', *bases).decode().splitlines()
    sizes = {}
    paths = set()
    for commit in commits:
        # Including every side parent prevents grafting a pre-rewrite lineage.
        git(root, 'merge-base', '--is-ancestor', anchor, commit)
        entries = git(root, 'diff-tree', '-r', '--no-renames', '--no-abbrev', '--raw',
                      '-z', '--no-commit-id', commit + '^1', commit).split(b'\0')
        for meta, name in zip(entries[0:-1:2], entries[1::2], strict=True):
            _, mode, _, oid, status = meta.decode().split()
            if status == 'D':
                continue
            path = name.decode('utf-8')
            reason = forbidden(path)
            if reason:
                raise ValueError(f'{commit} {path}: {reason}')
            if mode not in ('100644', '100755', '120000'):
                raise ValueError('Unsupported Git object at ' + path)
            paths.add(path)
            if oid not in sizes:
                sizes[oid] = int(git(root, 'cat-file', '-s', oid))
            if path.startswith('content/authoring/') and path.endswith('.json'):
                if mode != '100644' or sizes[oid] > (8 if path.endswith('/index.json') else 1) * 1024**2:
                    raise ValueError('Invalid production metadata ' + path)
                value = json.loads(git(root, 'cat-file', 'blob', oid))
                if path.endswith('/current/record.json'):
                    if value.get('format') in ('picross-authoring-current-v4', 'picross-authoring-current-v5'):
                        if __package__:
                            from .puzzle_production import current_authoring
                        else:
                            from tools.puzzle_production import current_authoring
                        current_authoring.validate(value)
                    elif value.get('format') not in ('picross-authoring-current-v2', 'picross-authoring-current-v3'):
                        raise ValueError('Only externally bound current records can be published')
    return {'commits': len(commits), 'changed_paths': len(paths), 'blobs': len(sizes), 'bytes': sum(sizes.values())}


def remote_refs(root, *patterns, asset_origin=None):
    if asset_origin is None:
        return git(root, 'ls-remote', '--refs', '--', REMOTE, *patterns)
    return git(root, 'ls-remote', '--refs', '--', 'https://github.com/' + asset_origin.repository + '.git',
               *patterns, asset_origin=asset_origin)


def remote_head(root, ref, *, asset_origin=None):
    return diagnostics.readback(diagnostic_repository(asset_origin), ref,
                                lambda: _remote_head(root, ref, asset_origin=asset_origin))


def _remote_head(root, ref, *, asset_origin=None):
    raw = remote_refs(root, ref, asset_origin=asset_origin).decode().splitlines()
    if not raw:
        return None
    oid, actual = raw[0].split('\t')
    if len(raw) != 1 or actual != ref or not SHA.fullmatch(oid):
        raise ValueError('Ambiguous remote binding')
    return oid


_GLOB = re.compile(r'[*?\[\\]')


def remote_heads(root, *refs, asset_origin=None):
    """Read several exact refs from one ls-remote advertisement, in argument order.

    Each ref keeps the result of a separate remote_head call: ls-remote patterns
    match ref-name endings, so every advertised name equal to the ref or ending
    in '/' + ref belongs to it. Exactly one equal name with a full SHA gives its
    commit, no row gives None, anything else is an ambiguous binding.
    """
    names = tuple(dict.fromkeys(refs))
    if not names or not all(isinstance(ref, str) and ref.startswith('refs/') and not _GLOB.search(ref)
                            for ref in names):
        raise ValueError('Exact remote ref names required')

    def read():
        rows = []
        for line in remote_refs(root, *names, asset_origin=asset_origin).decode().splitlines():
            oid, separator, name = line.partition('\t')
            if not separator or '\t' in name:
                raise ValueError('Ambiguous remote binding')
            rows.append((oid, name))
        result = {}
        for ref in names:
            hits = [(oid, name) for oid, name in rows if name == ref or name.endswith('/' + ref)]
            if not hits:
                result[ref] = None
            elif len(hits) == 1 and hits[0][1] == ref and SHA.fullmatch(hits[0][0]):
                result[ref] = hits[0][0]
            else:
                result[ref] = ValueError('Ambiguous remote binding')
        return result

    values = diagnostics.readback_many(diagnostic_repository(asset_origin), names, read)
    return tuple(values[ref] for ref in refs)


_BATCH_HEADER = re.compile(rb'([0-9a-f]{40}) (blob|tree|commit|tag) ([0-9]+)')


def blob_batch(root, specs):
    """Read several local '<commit>:<path>' blobs with one cat-file process.

    Returns {spec: bytes} only for regular blob results, which are the bytes
    `git show <commit>:<path>` prints for them. Callers read every other spec
    individually as before, so missing paths and other objects keep their errors.
    """
    specs = list(dict.fromkeys(specs))
    if not specs:
        return {}
    if not all(isinstance(spec, str) and ':' in spec and '\n' not in spec and '\r' not in spec for spec in specs):
        raise ValueError('Invalid local blob specification')
    out = git(root, 'cat-file', '--batch', data=''.join(spec + '\n' for spec in specs).encode('utf-8'))
    result, pos = {}, 0
    for spec in specs:
        end = out.index(b'\n', pos)
        header = _BATCH_HEADER.fullmatch(out[pos:end])
        pos = end + 1
        if header:
            size = int(header[3])
            if out[pos + size:pos + size + 1] != b'\n':
                raise ValueError('Invalid local blob batch')
            if header[2] == b'blob':
                result[spec] = out[pos:pos + size]
            pos += size + 1
    if pos != len(out):
        raise ValueError('Invalid local blob batch')
    return result


def publish(root, branch, head, expected, *, api=False, warm_store=False):
    if api:
        return _publish(root, branch, head, expected, api=True)
    with publication_scope([('refs/heads/' + branch, expected, head)]):
        return _publish(root, branch, head, expected, warm_store=warm_store)


def _publish(root, branch, head, expected, *, api=False, warm_store=False):
    ref = 'refs/heads/' + branch
    git(root, 'check-ref-format', ref)
    if branch == 'main' or branch.startswith('-'):
        raise ValueError('Expected an owned work branch')
    # One advertisement for the control point right before the leased push.
    main, actual = remote_heads(root, 'refs/heads/main', ref)
    if actual != expected:
        raise RefConflict('Remote changed; refresh before publishing')
    if not main:
        raise ValueError('Remote changed; refresh before publishing')
    bases = [main] + ([actual] if actual else [])
    if warm_store:
        from .production_git_workspace import ensure_objects
        ensure_objects(root, *bases)
    else:
        git(root, 'fetch', '--no-tags', '--no-write-fetch-head', '--', REMOTE, *bases)
    git(root, 'merge-base', '--is-ancestor', CLEAN_MAIN, main)
    if actual:
        git(root, 'merge-base', '--is-ancestor', CLEAN_MAIN, actual)
        git(root, 'merge-base', '--is-ancestor', actual, head)
    report = check_range(root, head, bases)
    if actual == head:
        return head
    if api:
        # GraphQL creates a single regular-file commit with a server-side parent lease.
        if not actual or git(root, 'show', '-s', '--format=%P', head).decode().strip() != actual:
            raise ValueError('API publication requires one commit on an existing branch')
        additions, deletions = [], []
        rows = git(root, 'diff', '--no-renames', '--name-status', '-z', actual, head).split(b'\0')[:-1]
        for status, name in zip(rows[::2], rows[1::2], strict=True):
            path = name.decode()
            if status == b'D':
                deletions.append({'path': path})
            else:
                if git(root, 'ls-tree', head, '--', path).split()[0] != b'100644':
                    raise ValueError('API publication supports regular files only')
                raw = git(root, 'show', head + ':' + path)
                additions.append({'path': path, 'contents': base64.b64encode(raw).decode()})
        message = git(root, 'show', '-s', '--format=%B', head).decode().strip().partition('\n')
        payload = {'query': 'mutation($input:CreateCommitOnBranchInput!){createCommitOnBranch(input:$input){commit{oid}}}',
                   'variables': {'input': {'branch': {'repositoryNameWithOwner': REPOSITORY, 'branchName': branch},
                                 'expectedHeadOid': actual, 'message': {'headline': message[0], 'body': message[2]},
                                 'fileChanges': {'additions': additions, 'deletions': deletions}}}}
        response = processes.check_output(['gh', 'api', '--hostname', 'github.com', 'graphql', '--input', '-'], input=json.dumps(payload).encode())
        result = json.loads(response)['data']['createCommitOnBranch']['commit']['oid']
        if not SHA.fullmatch(result):
            raise ValueError('Invalid API commit response')
        git(root, 'fetch', '--no-tags', '--no-write-fetch-head', '--', REMOTE, result)
        if (git(root, 'rev-parse', result + '^{tree}') != git(root, 'rev-parse', head + '^{tree}') or
                git(root, 'show', '-s', '--format=%P', result).decode().strip() != actual):
            raise ValueError('API commit differs from inspected tree or expected parent')
    else:
        git(root, '-c', 'push.followTags=false', 'push', '--no-verify', '--no-follow-tags', '--recurse-submodules=no',
            '--force-with-lease=' + ref + ':' + (expected or ''), '--', REMOTE, head + ':' + ref)
        result = head
    if remote_head(root, ref) != result:
        raise PushUnconfirmed('Remote publication not confirmed')
    print(json.dumps(report))
    return result


def publish_completion(root, job, work, expected, product, main, *, previous_product=None):
    refs = [('refs/heads/content/pw/' + job, expected, work),
            ('refs/heads/content/integrate-' + job, previous_product, product)]
    with publication_scope(refs):
        return _publish_completion(root, job, work, expected, product, main, previous_product=previous_product)


def _publish_completion(root, job, work, expected, product, main, *, previous_product=None):
    """Both refs become visible together, including after a lost push response."""
    from .puzzle_production.current_authoring import path
    path(job)
    work_ref = 'refs/heads/content/pw/' + job
    product_ref = 'refs/heads/content/integrate-' + job
    if (not all(isinstance(oid, str) and SHA.fullmatch(oid) for oid in (work, expected, product, main))
            or git(root, 'show', '-s', '--format=%P', work).decode().strip() != expected
            or git(root, 'show', '-s', '--format=%P', product).decode().strip() != main):
        raise ValueError('Completion requires one bound work commit and one product commit on main')
    if previous_product is not None and (not SHA.fullmatch(previous_product) or previous_product == product):
        raise ValueError('Recovery requires a distinct expected product generation')
    check_range(root, work, [main, expected])
    check_range(root, product, [main])
    # One fresh advertisement right before the atomic push; the typed checks keep their order.
    observed_work, observed_product, observed_main = remote_heads(root, work_ref, product_ref, 'refs/heads/main')
    if observed_work != expected or observed_product != previous_product:
        raise RefConflict('Completion work or product ref changed before atomic publication')
    if observed_main != main:
        raise BasisAdvanced('Main changed before atomic completion publication')
    try:
        git(root, 'push', '--atomic', '--no-follow-tags', '--no-verify', '--recurse-submodules=no',
            '--force-with-lease=' + work_ref + ':' + expected,
            '--force-with-lease=' + product_ref + ':' + (previous_product or ''),
            '--', REMOTE, work + ':' + work_ref, product + ':' + product_ref)
    except (PushUnconfirmed, subprocess.SubprocessError, ConnectionError, TimeoutError):
        # Lost-response readback: a fresh read of both refs after the push attempt.
        if remote_heads(root, work_ref, product_ref) != (work, product):
            raise
        return work
    if remote_heads(root, work_ref, product_ref) != (work, product):
        raise PushUnconfirmed('Read back both completion refs before retrying')
    return work


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('branch')
    parser.add_argument('--expected', required=True, help='Remote commit, or new')
    parser.add_argument('--head', default='HEAD')
    parser.add_argument('--api', action='store_true')
    args = parser.parse_args()
    head = git('.', 'rev-parse', '--verify', '--end-of-options', args.head + '^{commit}').decode().strip()
    try:
        print(publish(Path.cwd(), args.branch, head, None if args.expected == 'new' else args.expected, api=args.api))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        value = diagnostics.failure(exc)
        if value is None:
            raise
        print(diagnostics.encoded(value), flush=True)
        parser.exit(1, 'Git publication failed; check the bound diagnostic and readback.\n')


if __name__ == '__main__':
    main()
