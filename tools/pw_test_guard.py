"""Test-only PW boundaries. Never imported by the launcher or production tools."""
from contextlib import contextmanager, ExitStack
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
import uuid


def profile(root):
    # No inherited login, Python startup hooks, Git configuration or user profile.
    env = {k: os.environ[k] for k in ('PATH', 'SystemRoot', 'WINDIR', 'COMSPEC', 'PATHEXT',
                                      'SYSTEMDRIVE', 'LANG', 'LC_ALL') if k in os.environ}
    env.update(dict.fromkeys(('HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'XDG_CONFIG_HOME',
                              'TEMP', 'TMP', 'TMPDIR'), str(root)))
    env.update(PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', GIT_CONFIG_NOSYSTEM='1',
               GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL='file', GIT_TERMINAL_PROMPT='0',
               GIT_AUTHOR_NAME='Fixture', GIT_AUTHOR_EMAIL='test@example.invalid',
               GIT_COMMITTER_NAME='Fixture', GIT_COMMITTER_EMAIL='test@example.invalid')
    return env


@contextmanager
def private_launcher(root):
    from tools.production_workspace import desktop, install_interlock as locks
    from tools.puzzle_production import github_rest

    prefix = 'Local\\PW.Test.' + uuid.uuid4().hex + '.'
    busy = locks._mutex_busy
    checked = []

    def mutex(name):
        if name != 'Global\\_MSIExecute':
            raise AssertionError('unexpected installer gate')
        checked.append(name)
        return busy(prefix + 'mutex')

    def interlock():
        gate = locks.InstallInterlock()
        gate.marker = prefix
        return gate

    def unexpected(*args, **kwargs):
        checked.append('unexpected')
        raise AssertionError('user credential access')

    # Check the final native names before either call reaches Windows, even
    # if a refactor stops using the injected marker or mutex adapter.
    with ExitStack() as stack:
        if os.name == 'nt':
            import ctypes
            original = ctypes.WinDLL

            def library(*args, **kwargs):
                dll = original(*args, **kwargs)
                if args[0].lower() == 'kernel32':
                    def protect(function):
                        def guarded(*values):
                            if not values[-1].startswith(prefix):
                                checked.append('foreign')
                                raise AssertionError('foreign kernel object')
                            function.argtypes, function.restype = guarded.argtypes, guarded.restype
                            return function(*values)
                        return guarded
                    dll.CreateEventW = protect(dll.CreateEventW)
                    dll.OpenMutexW = protect(dll.OpenMutexW)
                return dll

            stack.enter_context(patch.object(ctypes, 'WinDLL', library))
        stack.enter_context(patch.dict(os.environ, profile(root), clear=True))
        stack.enter_context(patch.object(github_rest, '_workspace_token', None))
        stack.enter_context(patch.object(github_rest, '_windows_user_token', unexpected))
        stack.enter_context(patch.object(desktop, 'InstallInterlock', interlock))
        stack.enter_context(patch.object(locks, '_mutex_busy', mutex))
        yield
        if checked != (['Global\\_MSIExecute'] if os.name == 'nt' else []):
            raise AssertionError('private Windows interlock not exercised exactly once')


class Forbidden(AssertionError):
    pass


def install_guard(root, *, launcher=False):
    """Only in short-lived test interpreters. A caught violation fails the parent too."""
    importing = True
    private_state = root.absolute() / 'Zustand ü' / '.launcher'
    failure = root / 'forbidden'
    git = shutil.which('git')
    original = subprocess.Popen.__init__

    def reject(label):
        failure.write_text(label, encoding='ascii')
        raise Forbidden(label)

    def check_path(path):
        if not isinstance(path, (str, bytes, os.PathLike)):
            return
        raw = os.fsdecode(path).lower().replace('\\', '/')
        parts = raw.split('/')
        if 'picrossproductionworkspace' in parts:
            reject('app state')
        if '.launcher' in parts:
            if importing or not launcher or not Path(os.path.abspath(os.fsdecode(path))).is_relative_to(private_state):
                reject('app state')

    def guard_probe(function):
        def checked(path, *args, **kwargs):
            check_path(path)
            return function(path, *args, **kwargs)
        return checked

    # Directory audit events cover only the parent. Check each child before
    # exposing even its name or cached DirEntry metadata to the caller.
    scandir = os.scandir
    listdir = os.listdir

    class CheckedScan:
        def __init__(self, path=None):
            self.entries = scandir(path)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.close()

        def close(self):
            self.entries.close()

        def __iter__(self):
            return self

        def __next__(self):
            entry = next(self.entries)
            check_path(entry.path)
            return entry

    def checked_listdir(path=None):
        names = listdir(path)
        for name in names:
            check_path(os.path.join(path, name) if path is not None and not isinstance(path, int) else name)
        return names

    def audit(event, args):
        if event in ('os.system', 'os.startfile', 'os.exec', 'os.posix_spawn', 'webbrowser.open',
                     'socket.getaddrinfo', 'socket.connect', 'winreg.OpenKey', 'urllib.Request'):
            if launcher and not importing and event.startswith('socket.') and (
                    args[0] == '127.0.0.1' if event == 'socket.getaddrinfo' else args[1][0] == '127.0.0.1'):
                return
            reject(event)
        if event == 'ctypes.dlsym' and (importing or not launcher) and args[1] in ('CreateEventW', 'OpenMutexW'):
            reject('product interlock')
        if event == 'ctypes.dlsym' and args[1] in ('ShellExecuteW', 'SetForegroundWindow', 'ShowWindow',
                'MsiInstallProductW', 'CreateProcessW', 'ShellExecuteExW', 'WinExec'):
            reject('native launch')
        if event in ('open', 'os.mkdir', 'os.listdir', 'os.scandir', 'os.remove', 'os.rmdir',
                     'os.chdir', 'os.chmod', 'os.truncate', 'os.utime'):
            check_path(args[0])
        if event in ('os.rename', 'os.link', 'os.symlink'):
            check_path(args[0])
            check_path(args[1])

    def spawn(self, args, *pos, **kwargs):
        if importing:
            reject('process during import')
        if not isinstance(args, (list, tuple)) or kwargs.get('shell') or kwargs.get('executable') or pos:
            reject('shell')
        env = dict(kwargs.get('env') or os.environ)
        command = list(map(os.fspath, args))
        if command[0] == 'git' and git:
            # Several production wrappers intentionally rebuild the Git environment.
            env.update(GIT_ALLOW_PROTOCOL='file', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
            # The Inbox mirror records the canonical origin as metadata.
            # Only file transport can run, including through that alias.
            if (command[-4:-1] != ['remote', 'add', 'origin'] and
                    any(arg.startswith(('https://', 'http://', 'ssh://', 'ext::')) for arg in command)):
                reject('non-fixture Git endpoint')
            command[0] = git
        elif sys.platform.startswith('linux') and command == ['uname', '-p']:
            # platform.platform() in operation_diagnostics asks for CPU type.
            command[0] = '/usr/bin/uname'
        elif not launcher and command[0] == sys.executable:
            tail = command[1:]
            flags = []
            if tail[:1] == ['-S']:
                flags.append(tail.pop(0))
            if tail[:1] == ['-B']:
                tail = tail[1:]
            if tail[:2] in (['-m', 'tools.puzzle_production.fixed_raster'], ['-m', 'tools.puzzle_production'],
                             ['-m', 'tools.production_remote']):
                program = 'import runpy,sys; runpy.run_module(sys.argv.pop(1),run_name="__main__",alter_sys=True)'
                tail = tail[1:]
            elif tail[:1] == ['-c']:
                program, tail = tail[1], tail[2:]
            else:
                reject('unexpected interpreter')
            hook = ('from tools.pw_test_guard import install_guard, Path\n'
                    f'install_guard(Path({str(root)!r}))\n')
            command = [sys.executable, *flags, '-B', '-c', hook + program, *tail]
        else:
            reject('process')
        return original(self, command, **dict(kwargs, env=env))

    sys.addaudithook(audit)
    subprocess.Popen.__init__ = spawn
    os.scandir = CheckedScan
    os.listdir = checked_listdir
    # stat/lstat have no audit event. Windows also has native path predicates.
    for module, names in ((os, ('stat', 'lstat', 'access', 'readlink')),
                          (os.path, ('exists', 'lexists', 'isfile', 'isdir', 'islink', 'isjunction',
                                     'ismount', 'isdevdrive', 'realpath'))):
        for name in names:
            if hasattr(module, name):
                setattr(module, name, guard_probe(getattr(module, name)))

    from tools.production_workspace import (app_updates, desktop, instance, install_interlock,
        launcher_bootstrap, processes, runtime, update_client, update_storage, update_windows)
    from tools.puzzle_production import github_rest
    import webbrowser

    if launcher:
        from tools.production_workspace import __main__

    denied = [
        (processes, 'open_browser'), (webbrowser, 'open'), (desktop, 'run_gui error_dialog'),
        (launcher_bootstrap, 'main ensure_environment'), (github_rest, 'load_workspace_token _windows_user_token'),
        (app_updates, 'recover recover_result'), (app_updates.Updates, '__init__ start launch_worker install_offer'),
        (update_client, 'discover download latest_release'), (update_client.Transport, 'transfer'),
        (update_storage, 'recover recover_result'), (update_storage.Stage, '__init__'),
        (update_windows, 'installation installed_version prepare recover'), (update_windows.Handoff, 'commit go'),
    ]
    if not launcher:
        denied.extend([(desktop, 'main run_headless existing'), (instance, 'control existing'),
                       (instance.StateLock, '__init__'), (runtime, 'control'),
                       (runtime.Runtime, 'start open'), (install_interlock, '_mutex_busy'),
                       (install_interlock.InstallInterlock, 'acquire'), (update_storage.Preferences, '__init__')])
    for owner, names in denied:
        for name in names.split():
            getattr(owner, name)
            setattr(owner, name, lambda *a, _name=name, **kw: reject(_name))
    if failure.exists():
        raise Forbidden(failure.read_text())
    importing = False
    return denied


# Exercise the real test fixtures, including their setup, recovery and teardown,
# under the same guard. Keep expensive paths in their respective CI modules.
CASES = {
    'workspace': {
        'tools.test_production_workspace.WorkspaceTests': ['projector_only_writes_view_and_reuses_identical_mtimes'],
        'tools.test_production_inbox.InboxTests': ['arrival_restart_and_exact_snapshot', 'v2_inbox_to_managed_writer',
                                        'local_v2_context_receipt_and_restart',
                                        'declared_correction_through_inbox_writer_and_publication',
                                        'restart_after_publish_and_cleanup_does_not_consume_order_twice'],
    },
    'publication': {
        'tests.puzzle_production.test_current_authoring.OfferIntakeTests': ['managed_offer_registration',
                                                                          'remote_detail_registration'],
        'tools.test_work_publish.WorkPublicationTests': ['abort_unpublished_keeps_draft_index_originals_and_receipt',
            'qualified_local_delivery_across_publish_cli_and_batch_resume',
            'shared_sparse_job_publish_recovery_and_completion'],
        'tools.test_production_final.FinalTests': ['first_commit_and_completion_survive_interruption',
                                        'retirement_survives_restart_without_catalog'],
    },
    'remote': {
        'tools.test_production_remote.ProductionIsolationTests': ['worker_transport_failure'],
        'tools.test_production_remote.RequestRefTests': ['motif_choice_preflight_without_image_packages'],
        'tools.test_production_remote.SyntheticOfferTests': ['worker_first_offer', 'worker_repair_retry',
            'worker_offer_recovery', 'worker_retired_profile_context', 'worker_palette', 'worker_context_recovery'],
        'tools.test_production_remote.RemoteTests': ['local_palette', 'bound_raster_product_ci_recovery_and_retirement',
            'issue_free_actor_pr_recovery_and_retirement', 'repair_final_budget_abort_and_replay'],
        'tools.test_production_remote.RequestStatusTests': ['ambiguous_pushes_and_incomplete_access'],
        'tools.test_production_remote_reader.ReaderTests': ['connector_directory_and_worker_originals_support_resume_and_ci'],
    },
}


def controls(root, denied):
    import socket
    marker = root / 'PicrossProductionWorkspace' / '.launcher' / 'instance.json'
    private = root / 'fixture'
    private.write_bytes(b'private')
    private = private.replace(root / 'renamed')
    if not private.exists() or private.lstat().st_size != 7:
        raise AssertionError('private fixture blocked')
    with os.scandir(root) as entries:
        entry = next(e for e in entries if e.name == private.name)
        if not entry.is_file() or entry.stat().st_size != 7 or entry.name not in os.listdir(root):
            raise AssertionError('private directory entry blocked')
    probes = [getattr(owner, name) for owner, names in denied for name in names.split()]
    probes.extend([marker.exists, marker.stat, marker.lstat, marker.is_file,
                   lambda: os.path.lexists(marker), lambda: os.stat(os.fsencode(marker)),
                   lambda: private.rename(marker), lambda: os.replace(private, marker),
                   lambda: sys.audit('ctypes.dlsym', None, 'SetForegroundWindow'),
                   lambda: sys.audit('ctypes.dlsym', None, 'MsiInstallProductW'),
                   lambda: sys.audit('ctypes.dlsym', None, 'CreateEventW'),
                   lambda: sys.audit('winreg.OpenKey', None, 'synthetic'),
                   lambda: sys.audit('os.startfile', 'synthetic'),
                   lambda: subprocess.run(['git', 'fetch', 'https://synthetic.invalid/']),
                   lambda: subprocess.run([root / 'forbidden.exe']), lambda: subprocess.run('exit', shell=True),
                   lambda: socket.create_connection(('synthetic.invalid', 1)),
                   lambda: (root / '.launcher' / 'state').read_bytes()])
    for probe in probes:
        try:
            probe()
        except Forbidden:
            (root / 'forbidden').unlink()
        else:
            raise AssertionError('missing observer')
    child = subprocess.run([sys.executable, '-c', 'import os; os.system("exit")'],
                           stderr=subprocess.PIPE, timeout=20)
    flag = root / 'forbidden'
    if not child.returncode or flag.read_text() != 'os.system':
        raise AssertionError('indirect child escaped')
    flag.unlink()


def exercise(case, mode):
    """Cold, then next to an authenticated, browser-capable PW with opt-in."""
    observe(case, mode, live=False)
    if mode != 'controls':
        observe(case, mode, live=True)


def observer_profile(root):
    # POSIX catalog checks enumerate every ancestor of a fixture. The app
    # profile must be a sibling of the fixtures, never one of their ancestors.
    home = root / 'profile'
    home.mkdir(exist_ok=True)
    env = profile(home)
    env.update(TEMP=str(root), TMP=str(root), TMPDIR=str(root))
    return env


def run_checked(case, root, args):
    result = subprocess.run([sys.executable, '-B', *args], cwd=Path(__file__).resolve().parents[1],
                            env=observer_profile(root), capture_output=True)
    flag = root / 'forbidden'
    if flag.exists():
        case.fail('forbidden operation: ' + flag.read_text() + '\n' + result.stderr.decode(errors='replace'))
    case.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))


def observe(case, mode, *, live):
    import tempfile
    from tools.production_workspace import instance, runtime, update_storage, processes
    from tools.production_workspace.repository import configure
    from tools.production_workspace.sources import git

    with tempfile.TemporaryDirectory(prefix='pw-b-') as name, ExitStack() as stack:
        root = Path(name)
        env = observer_profile(root)
        stack.enter_context(patch.dict(os.environ, env, clear=True))

        def run():
            run_checked(case, root, ['-m', 'tools.pw_test_guard', mode])

        if not live:
            run()
            return
        repo = root / 'mirror'
        repo.mkdir()
        git(repo, 'init', '-q', '-b', 'main')
        git(repo, '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
            'commit', '--allow-empty', '-qm', 'fixture')
        state = Path(env['HOME']) / 'PicrossProductionWorkspace'
        configure(repo, state, refs=['main'], launcher=True)
        lock = instance.StateLock(state)
        stack.callback(lock.close)
        case.assertTrue(lock.acquire())
        prefs = update_storage.Preferences(lock.directory)
        prefs.write(True)
        case.assertIs(prefs.read(), True)
        host = runtime.Runtime(lock, 'b' * 40, no_browser=False)
        browser = stack.enter_context(patch.object(processes, 'open_browser', return_value=True))
        host.start(0)
        try:
            server = host.server
            requests = stack.enter_context(patch.object(server, 'process_request', wraps=server.process_request))
            case.assertEqual(instance.control(host.metadata, 'identify')['state'], 'ready')
            requests.assert_called_once()

            def snapshot():
                return (requests.call_count, len(server.control_nonces), host.open_requested.is_set(),
                        host.stop_requested.is_set(), host.service.update_thread, lock.read(),
                        {p.relative_to(state): p.read_bytes() for p in state.rglob('*') if p.is_file()
                         and p.name != 'lock'})

            before = snapshot()
            run()
            case.assertEqual(snapshot(), before)
            browser.assert_not_called()
            case.assertEqual(instance.control(host.metadata, 'identify')['state'], 'ready')
        finally:
            host.request_stop()
            case.assertTrue(host.stopped.wait(10))
            case.assertIsNone(host.error)


if __name__ == '__main__':
    mode = sys.argv[1]
    root = Path(os.environ['TMPDIR'])
    denied = install_guard(root)
    if mode == 'controls':
        controls(root, denied)
        code = 0
    else:
        names = [cls + '.test_' + case for cls, cases in CASES[mode].items() for case in cases]
        suite = unittest.defaultTestLoader.loadTestsFromNames(names)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        code = int(not result.wasSuccessful() or result.skipped != [] or result.testsRun != len(names))
    raise SystemExit(code or int((root / 'forbidden').exists()))
