"""Change-scoped lifecycle regressions; real locks/HTTP, synthetic data only."""
import http.client
import hashlib
import json
import os
from pathlib import Path
import socket
import shutil
import subprocess
import sys
import tempfile
from textwrap import indent
import threading
import time
import unittest
from unittest.mock import Mock, patch

from tools.production_workspace import desktop, instance, runtime, start_trace
from tools.production_workspace.repository import configure
from tools.production_workspace.sources import git
from tools.production_workspace.desktop import Startup


class ProductionIsolationTests(unittest.TestCase):
    def test_production_without_launcher(self):
        from tools.pw_test_guard import exercise
        exercise(self, 'workspace')

    def test_observers(self):
        from tools.pw_test_guard import exercise
        exercise(self, 'controls')

    def test_caught_import_violation_fails_parent_even_on_clean_exit(self):
        from tools.pw_test_guard import run_checked
        # Shadow only the product import in a fresh interpreter.
        for launcher, probe, label in (
                (False, "subprocess.Popen([root / 'absent.exe'])", 'process during import'),
                (True, "(root / 'PicrossProductionWorkspace' / '.launcher' / 'instance.json').exists()", 'app state')):
            with self.subTest(launcher=launcher), tempfile.TemporaryDirectory() as name:
                root = Path(name)
                (root / 'production_workspace.py').write_text(
                    'from tools.pw_test_guard import Forbidden, subprocess, Path, os\n'
                    'root = Path(os.environ["TMPDIR"])\n'
                    f'try:\n    {probe}\nexcept Forbidden:\n    raise SystemExit(0)\n', encoding='utf8')
                program = ('import tools, os\n'
                           'from tools.pw_test_guard import install_guard, Path\n'
                           'tools.__path__ = [os.environ["TMPDIR"], *tools.__path__]\n'
                           f'install_guard(Path(os.environ["TMPDIR"]), launcher={launcher})')
                with self.assertRaisesRegex(AssertionError, 'forbidden operation: ' + label):
                    run_checked(self, root, ['-c', program])

    def test_forbidden_child_fails_parent_even_when_caught(self):
        from tools.pw_test_guard import run_checked

        scan = ('with os.scandir(root) as entries:\n'
                '    entry = next(e for e in entries if e.name == state.name)\n')
        for probe in (scan + '    entry.is_dir()', scan + '    entry.stat()', 'list(root.iterdir())',
                      'os.listdir(root)', 'os.path.realpath(state)'):
            with self.subTest(probe=probe), tempfile.TemporaryDirectory() as name:
                root = Path(name)
                (root / 'PicrossProductionWorkspace').mkdir()
                program = (
                    'from tools.pw_test_guard import Forbidden, install_guard, Path, os\n'
                    'root = Path(os.environ["TMPDIR"])\n'
                    'state = root / "PicrossProductionWorkspace"\n'
                    'install_guard(root)\n'
                    'try:\n'
                    f"{indent(probe, '    ')}\n"
                    'except Forbidden:\n'
                    '    raise SystemExit(0)\n')
                with self.assertRaisesRegex(AssertionError, 'forbidden operation: app state'):
                    run_checked(self, root, ['-c', program])


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pw-p3-')
        self.addCleanup(self.cleanup_profile)
        self.root = Path(self.temp.name)
        from tools.pw_test_guard import profile
        self.enterContext(patch.dict(os.environ, profile(self.root), clear=True))
        self.repository = self.root / 'Daten mit Umlaut ä'; self.repository.mkdir()
        git(self.repository, 'init', '-q', '-b', 'main')
        git(self.repository, '-c', 'user.name=synthetic', '-c', 'user.email=pw@example.invalid',
            'commit', '--allow-empty', '-qm', 'synthetic')
        self.state = self.root / 'Zustand ü'
        self.hosts = []
        self.addCleanup(self.stop_all)

    def cleanup_profile(self):
        # A Git child can briefly retain the checkout on Windows after exit.
        for attempt in range(10):
            try:
                self.temp.cleanup()
                return
            except PermissionError as exc:
                if getattr(exc, 'winerror', None) != 32 or attempt == 9:
                    raise
                time.sleep(0.1)

    def stop_all(self):
        for host in self.hosts:
            if host.thread and host.thread.is_alive():
                host.request_stop()
                self.assertTrue(host.stopped.wait(10))
            host.lock.close()

    def start(self, build='b' * 40, port=None, *, no_browser=True):
        lock = instance.StateLock(self.state)
        self.assertTrue(lock.acquire())
        if not (self.state / 'config.json').exists():
            configure(self.repository, self.state, refs=['main'], launcher=True)
        host = runtime.Runtime(lock, build, no_browser=no_browser)
        self.hosts.append(host)
        host.start(port)
        return host

    def request(self, host, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', host.metadata['port'], timeout=5)
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        value = response.status, response.read()
        connection.close()
        return value

    def test_first_setup_can_cancel_without_config_or_instance(self):
        lock = instance.StateLock(self.state)
        self.assertTrue(lock.acquire()); lock.close()
        self.assertFalse((self.state / 'config.json').exists())
        self.assertFalse(lock.metadata.exists())
        configure(self.repository, self.state, launcher=True)
        self.assertTrue((self.state / 'config.json').exists())

    def test_competing_locks_and_stale_pid_never_authorize_action(self):
        first = instance.StateLock(self.state); second = instance.StateLock(self.state)
        self.assertTrue(first.acquire()); self.assertFalse(second.acquire())
        first.publish({'pid': 123, 'port': 1, 'untrusted': True})
        with self.assertRaises(ValueError):
            second.read()
        first.close()
        second.metadata.write_text('{"pid":1}')
        self.assertTrue(second.acquire())
        self.assertFalse(second.metadata.exists()); second.close()

    def test_authenticated_second_start_and_incompatible_build(self):
        host = self.start(no_browser=False)
        other = instance.StateLock(self.state)
        self.assertFalse(other.acquire())
        instance.existing(other, host.build)
        self.assertTrue(host.open_requested.is_set())
        self.assertIsNone(host.service.update_thread, 'second start must not create a refresh')
        host.open_requested.clear()
        with self.assertRaisesRegex(ValueError, 'Andere Programmversion'):
            instance.existing(other, 'c' * 40)
        self.assertFalse(host.open_requested.is_set())
        bad = {**host.metadata, 'key': 'wrong' * 8}
        with self.assertRaises(ValueError):
            instance.control(bad, 'stop')
        self.assertFalse(host.stop_requested.is_set())

    def launch_again(self, build, *flags):
        # The real held state lock and real signed loopback requests decide the
        # result. No product-wide installer marker, GUI or update is started.
        with patch.object(desktop, 'preflight'), patch.object(desktop, 'build_id', return_value=build), \
                patch.object(desktop, 'InstallInterlock'), patch.object(desktop, 'run_gui') as gui, \
                patch.object(desktop, 'run_headless') as headless, patch.object(desktop, 'headless_error'):
            code = desktop.main(['--state', str(self.state), *flags], console=True)
            gui.assert_not_called(); headless.assert_not_called()
            return code

    def test_start_trace_private_ring_and_interleaving(self):
        from concurrent.futures import ThreadPoolExecutor
        path = self.root / start_trace.NAME
        with patch.object(start_trace, '_root', return_value=self.root), \
                patch.object(start_trace, '_parent', side_effect=OSError('PRIVATE-PARENT.exe')):
            recorder = start_trace.Trace('cli')
        with patch.object(start_trace, 'SLOTS', 8), ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _: recorder('entry'), range(40)))
            recorder('exit', 'ok')
        raw = path.read_bytes()
        self.assertEqual(len(raw), 9 * 256)
        self.assertIn(b'exit ok', raw)
        self.assertNotIn(b'PRIVATE', raw)
        for row in raw.splitlines()[1:]:
            self.assertEqual(len(row), 255)
            self.assertEqual(row.split()[4], b'unknown')
        recorder('entry', 'PRIVATE-TOKEN')
        self.assertEqual(path.read_bytes(), raw)
        fd, _ = start_trace._open(path)
        try:
            recorder('entry')
        finally:
            os.close(fd)
        self.assertEqual(path.read_bytes(), raw)
        other = self.root / 'other'
        os.link(path, other)
        recorder('entry')
        self.assertEqual(other.read_bytes(), raw)
        other.unlink()
        path.write_bytes(b'')
        recorder('entry')
        self.assertEqual(path.read_bytes(), b'')
        path.write_bytes(b'foreign')
        recorder('entry')
        self.assertEqual(path.read_bytes(), b'foreign')
        path.unlink()
        path.mkdir()
        recorder('entry')
        self.assertFalse(list(path.iterdir()))

    def test_trace_early_rejection_and_storage_failure(self):
        from tools.production_workspace import __main__ as application
        with patch.object(start_trace, '_root', return_value=self.root), patch('sys.stderr'), \
                patch.object(desktop, 'InstallInterlock') as gate:
            with self.assertRaises(SystemExit):
                application.main(['--port', 'PRIVATE-ARGUMENT'])
            gate.return_value.acquire.assert_not_called()
            gate.return_value.acquire.side_effect = OSError('PRIVATE-EXCEPTION')
            for broken in (False, True):
                with patch.object(start_trace, '_append', wraps=start_trace._append,
                                  side_effect=PermissionError('PRIVATE-WRITE') if broken else None):
                    self.assertEqual(application.main(['--headless']), 2)
            self.assertEqual(gate.return_value.acquire.call_count, 2)
        raw = (self.root / start_trace.NAME).read_bytes()
        self.assertNotIn(b'PRIVATE', raw)
        self.assertEqual(raw.count(b'exit refused'), 2)
        self.assertEqual(raw.count(b'interlock refused'), 1)
        self.assertIsNone(instance.observer)

    def test_trace_real_control_browser_and_drain(self):
        events = []
        self.enterContext(patch.object(instance, 'observer', lambda e, r, _: events.append((e, r))))
        host = self.start(no_browser=False)
        with patch('tools.production_workspace.processes.open_browser', side_effect=[True, OSError('private')]) as browser:
            flow = Startup(host, None, Mock())
            with patch.object(host, 'refresh') as refresh:
                flow.begin()
                self.assertEqual(self.launch_again(host.build), 0)
                flow.poll()
                refresh.assert_called_once()
            self.assertEqual(browser.call_count, 2)
            flow.browser_error.assert_called_once()
            with self.assertRaises(ValueError):
                instance.control(dict(host.metadata, key='private'), 'stop')
            self.assertFalse(host.stop_requested.is_set())
            self.assertEqual(self.launch_again(host.build, '--stop'), 0)
            flow.poll()
            self.assertTrue(host.stopped.wait(5))
        for action in ('identify', 'open', 'stop'):
            self.assertIn(('send-' + action, 'ok'), events)
            self.assertIn(('receive-' + action, 'accepted'), events)
        for pair in [('ready', 'ok'), ('initial', 'begin'), ('adapter', 'ok'), ('adapter', 'failed'),
                     ('receive', 'refused'), ('send-stop', 'unknown'), ('drain', 'ok')]:
            self.assertEqual(events.count(pair), 1, pair)

    def test_lost_open_reply_is_not_a_refusal(self):
        from tools.production_workspace.server import Handler
        host = self.start(no_browser=False)
        events = []
        self.enterContext(patch.object(instance, 'observer', lambda e, r, _: events.append((e, r))))

        def drop_reply(handler, status, raw, mime):
            # The real receiver has already authenticated and applied the request.
            handler.close_connection = True

        with patch.object(host.open_requested, 'set', wraps=host.open_requested.set) as opened:
            with patch.object(Handler, 'reply', drop_reply):
                with self.assertRaises(http.client.RemoteDisconnected):
                    instance.control(host.metadata, 'open')
            opened.assert_called_once()
            self.assertEqual(events, [('send-open', 'begin'), ('receive-open', 'accepted'),
                                      ('send-open', 'unknown')])
            host.open_requested.clear()
            events.clear()
            instance.control(host.metadata, 'open')
            self.assertEqual(opened.call_count, 2)
            self.assertEqual(events[-1], ('send-open', 'ok'))
            instance.control(host.metadata, 'stop')
            events.clear()
            with self.assertRaises(ValueError):
                instance.control(host.metadata, 'open')
            self.assertEqual(opened.call_count, 2)
            self.assertEqual(events, [('send-open', 'begin'), ('receive-open', 'refused'),
                                      ('send-open', 'unknown')])

    def test_readiness_without_reply_stays_unknown(self):
        from tools.production_workspace.server import Handler
        events = []
        self.enterContext(patch.object(instance, 'observer', lambda e, r, _: events.append((e, r))))
        with patch.object(Handler, 'reply', lambda handler, *_: setattr(handler, 'close_connection', True)):
            with self.assertRaises(http.client.RemoteDisconnected):
                self.start()
        self.assertIn(('receive-identify', 'accepted'), events)
        self.assertIn(('send-identify', 'unknown'), events)
        self.assertEqual([r for e, r in events if e == 'ready'], ['unknown'])
        self.assertFalse(self.hosts[-1].thread.is_alive())

    def test_stop_after_publish_precedes_readiness(self):
        events = []
        self.enterContext(patch.object(instance, 'observer', lambda e, r, _: events.append((e, r))))
        publish = instance.StateLock.publish

        def publish_then_stop(lock, metadata):
            publish(lock, metadata)
            instance.control(lock.read(), 'stop')

        with patch.object(instance.StateLock, 'publish', publish_then_stop):
            host = self.start()
        self.assertTrue(host.stop_requested.is_set())
        self.assertEqual(len(host.server.control_nonces), 2)
        self.assertIn(('send-identify', 'stopping'), events)
        self.assertEqual([r for e, r in events if e == 'ready'], ['stopping'])
        host.request_stop()
        self.assertTrue(host.stopped.wait(5))
        self.assertIsNone(host.error)

    def test_second_start_modes_identify_only_or_open(self):
        host = self.start(no_browser=False)
        with patch.object(instance, 'control', wraps=instance.control) as control, \
                patch.object(host, 'refresh') as refresh, \
                patch('tools.production_workspace.processes.open_browser', return_value=True) as browser:
            for flags in (('--no-browser',), ('--headless',), ('--headless', '--no-browser')):
                with self.subTest(flags=flags):
                    control.reset_mock()
                    self.assertEqual(self.launch_again(host.build, *flags), 0)
                    self.assertEqual([call.args[1] for call in control.call_args_list], ['identify'])
                    self.assertFalse(host.open_requested.is_set())
                    self.assertFalse(host.stop_requested.is_set())
                    self.assertEqual(self.launch_again('c' * 40, *flags), 2)
                    self.assertFalse(host.open_requested.is_set())
            control.reset_mock()
            self.assertEqual(self.launch_again(host.build), 0)
            self.assertEqual([call.args[1] for call in control.call_args_list], ['identify', 'open'])
            self.assertTrue(host.open_requested.is_set())
            refresh.assert_not_called(); browser.assert_not_called()
            self.assertIsNone(host.service.update_thread)
            self.assertEqual(host.lock.read(), host.metadata)

    def test_stop_with_browserless_flags_precedes_identification_only(self):
        for flags in ((), ('--no-browser',), ('--headless',), ('--headless', '--no-browser')):
            with self.subTest(flags=flags):
                host = self.start(no_browser=False)
                with patch.object(instance, 'control', wraps=instance.control) as control:
                    self.assertEqual(self.launch_again('c' * 40, '--stop', *flags), 2)
                    self.assertFalse(host.stop_requested.is_set())
                    control.reset_mock()
                    self.assertEqual(self.launch_again(host.build, '--stop', *flags), 0)
                    self.assertEqual([call.args[1] for call in control.call_args_list], ['identify', 'stop'])
                    self.assertTrue(host.stop_requested.is_set())
                    self.assertFalse(host.open_requested.is_set())
                    self.assertEqual(self.launch_again(host.build, *flags), 2)
                    self.assertEqual(self.launch_again(host.build, '--stop', *flags), 2)
                host.request_stop()
                self.assertTrue(host.stopped.wait(5))

    def test_first_headless_modes_never_open_even_after_interactive_second_start(self):
        configure(self.repository, self.state)
        for flags in (('--headless',), ('--headless', '--no-browser')):
            with self.subTest(flags=flags):
                result, hosts = [], []
                ready = threading.Event()
                def create(*args, **kwargs):
                    host = runtime.Runtime(*args, **kwargs)
                    hosts.append(host); self.hosts.append(host)
                    return host
                with patch.object(desktop, 'Runtime', side_effect=create), \
                        patch.object(desktop, 'preflight'), patch.object(desktop, 'InstallInterlock'), \
                        patch.object(runtime.Runtime, 'refresh', side_effect=ready.set) as refresh, \
                        patch.object(desktop, 'run_gui') as gui, \
                        patch('tools.production_workspace.app_updates.Updates') as updates, \
                        patch('tools.production_workspace.processes.open_browser', return_value=True) as browser:
                    thread = threading.Thread(target=lambda: result.append(desktop.main(
                        ['--state', str(self.state), *flags], console=True)))
                    thread.start()
                    try:
                        self.assertTrue(ready.wait(5))
                        host = hosts[0]
                        self.assertTrue(host.no_browser)
                        self.assertEqual(instance.control(host.metadata, 'identify')['state'], 'ready')
                        self.assertEqual(self.launch_again(host.build), 0)
                        self.assertFalse(host.open_requested.is_set())
                        host.open()  # Even an explicit local request remains browserless.
                        browser.assert_not_called(); refresh.assert_called_once()
                        gui.assert_not_called(); updates.assert_not_called()
                    finally:
                        if hosts and hosts[0].thread and hosts[0].thread.is_alive():
                            instance.control(hosts[0].metadata, 'stop')
                        thread.join(10)
                        self.assertFalse(thread.is_alive())
                    self.assertEqual(result, [0])
                    self.assertFalse(host.lock.metadata.exists())

    def test_first_gui_modes_browserless_and_normal(self):
        # Simulate the native widgets and event pump, not the PW controller,
        # state, server, or lifecycle protocol. No display/Tk install needed.
        tk = Mock()
        configure(self.repository, self.state)
        for flags in (('--no-browser',), ()):
            with self.subTest(flags=flags):
                hosts, callbacks = [], []
                ready = threading.Event()
                root = Mock()
                root.after.side_effect = lambda _delay, fn: callbacks.append(fn)
                def create(*args, **kwargs):
                    host = runtime.Runtime(*args, **kwargs)
                    hosts.append(host); self.hosts.append(host)
                    return host
                def loop():
                    deadline = time.monotonic() + 5
                    dispatched = False
                    while not root.quit.called and time.monotonic() < deadline:
                        if callbacks:
                            callbacks.pop(0)()
                        if ready.is_set() and not dispatched:
                            host = hosts[0]
                            self.assertEqual(host.no_browser, bool(flags))
                            self.assertEqual(self.launch_again(host.build), 0)
                            self.assertEqual(host.open_requested.is_set(), not bool(flags))
                            dispatched = True
                        elif dispatched:
                            instance.control(hosts[0].metadata, 'stop')
                            dispatched = False
                            ready.clear()
                        time.sleep(0.01)
                    self.assertTrue(root.quit.called)
                root.mainloop.side_effect = loop
                tk.Tk.return_value = root
                with patch.dict(sys.modules, {'tkinter': tk}), \
                        patch.object(desktop, 'preflight'), patch.object(desktop, 'InstallInterlock'), \
                        patch.object(desktop, 'Runtime', side_effect=create), \
                        patch.object(runtime.Runtime, 'refresh', side_effect=ready.set) as refresh, \
                        patch('tools.production_workspace.processes.open_browser', return_value=True) as browser:
                    self.assertEqual(desktop.main(['--state', str(self.state), *flags], console=True), 0)
                    refresh.assert_called_once()
                    self.assertEqual(browser.call_count, 0 if flags else 2)
                    self.assertEqual(root.lift.call_count, 0 if flags else 1)
                    self.assertEqual(root.deiconify.call_count, 0 if flags else 1)
                    self.assertFalse(hosts[0].lock.metadata.exists())

    def test_browserless_gui_start_keeps_update_gate_without_browser(self):
        host = self.start(no_browser=True)
        updates = Mock(); updates.start.return_value = True
        updates.take.return_value = None; updates.pending = True; updates.cancel.return_value = True
        flow = Startup(host, updates, self.fail)
        with patch.object(host, 'refresh') as refresh, \
                patch('tools.production_workspace.processes.open_browser', return_value=True) as browser:
            flow.begin()
            updates.start.assert_called_once()
            self.assertTrue(flow.waiting)
            self.assertEqual(self.launch_again(host.build, '--no-browser'), 0)
            self.assertEqual(self.launch_again(host.build), 0)
            flow.poll()
            self.assertFalse(host.open_requested.is_set())
            refresh.assert_not_called(); browser.assert_not_called()
            flow.skip(); flow.skip(); flow.poll()
            self.assertTrue(flow.working)
            refresh.assert_called_once(); browser.assert_not_called()

    def stop_owned_server(self, children, metadata):
        pid = metadata['pid']
        self.assertIs(type(pid), int)
        owners = [child for child in children if child.pid == pid and child.poll() is None]
        self.assertEqual(len(owners), 1)
        # control authenticates the challenge, protocol, instance and build.
        identity = instance.control(metadata, 'identify')
        self.assertEqual(identity['state'], 'ready')
        self.assertIsNone(owners[0].poll())
        instance.control(metadata, 'stop')

    def test_unverified_server_never_receives_stop(self):
        for pid, polls, response, actions in (
                (999999, [None], None, []),
                (1234, [0], None, []),
                (1234, [None], ValueError('authentication failed'), ['identify']),
                (1234, [None], {}, ['identify']),
                (1234, [None], {'state': 'stopping'}, ['identify']),
                (1234, [None, 0], {'state': 'ready'}, ['identify'])):
            child = Mock(pid=1234)
            child.poll.side_effect = polls
            with self.subTest(pid=pid, polls=polls, response=response), \
                    patch.object(instance, 'control', side_effect=[response]) as control:
                with self.assertRaises((AssertionError, KeyError, ValueError)):
                    self.stop_owned_server([child], {'pid': pid})
                self.assertEqual([call.args[1] for call in control.call_args_list], actions)

    def test_near_simultaneous_process_starts_share_one_server(self):
        configure(self.repository, self.state)
        # A Windows venv launcher forwards to another process. Start the
        # interpreter directly so the server PID belongs to our exact handle.
        import sysconfig
        executable = sys._base_executable if os.name == 'nt' else sys.executable
        program = '''
import sys
sys.path.insert(0, sys.argv[2])
from pathlib import Path
from tools.pw_test_guard import install_guard, private_launcher
root = Path(sys.argv[1])
install_guard(root, launcher=True)
from tools.production_workspace import __main__ as application, start_trace
start_trace._root = lambda: root
from tools.production_workspace.runtime import Runtime
refresh = Runtime.refresh
def notify(host):
    refresh(host)
    (root / 'refresh-started').touch()
Runtime.refresh = notify
with private_launcher(root):
    code = application.main(['--headless', '--no-browser', '--state', str(root / 'Zustand ü'), '--port', '0'])
raise SystemExit(code or int((root / 'forbidden').exists()))
'''
        arguments = [executable, '-B', '-c', program, str(self.root), sysconfig.get_path('purelib')]
        children = []
        lock = instance.StateLock(self.state)
        try:
            for _ in range(2):
                children.append(subprocess.Popen(arguments, stdout=subprocess.DEVNULL))
            deadline = time.monotonic() + 15
            # Readiness precedes initial refresh. Stopping in that gap races
            # start_refresh against begin_stop and tests a different case.
            while time.monotonic() < deadline:
                if any(c.poll() == 0 for c in children) and (self.root / 'refresh-started').exists():
                    break
                time.sleep(0.05)
            self.assertTrue((self.root / 'refresh-started').exists())
            self.assertEqual(sum(c.poll() is None for c in children), 1)
            self.assertEqual(sum(c.poll() == 0 for c in children), 1)
            self.assertFalse((self.root / 'forbidden').exists())
            self.stop_owned_server(children, lock.read())
            for child in children:
                self.assertEqual(child.wait(timeout=10), 0)
            self.assertFalse(lock.metadata.exists())
            rows = (self.root / start_trace.NAME).read_bytes().splitlines()[1:]
            starts = [row.split() for row in rows if b'entry begin' in row]
            self.assertEqual(len(starts), 2)
            self.assertEqual({int(row[3].split(b'/')[0]) for row in starts}, {c.pid for c in children})
            if os.name == 'nt':
                self.assertEqual({row[3] for row in starts},
                    {f'{c.pid}/{start_trace._birth(int(c._handle))}'.encode() for c in children})
            self.assertEqual(sum(b'ready ok' in row for row in rows), 1)
            self.assertEqual(sum(b'exit ok' in row for row in rows), 2)
            self.assertFalse((self.root / 'forbidden').exists())
        finally:
            for child in children:
                if child.poll() is None:
                    child.kill(); child.wait(timeout=10)  # Exact owned synthetic source-test child.

    def test_foreign_responder_cannot_learn_key_or_forge_readiness(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        received = []
        class Foreign(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass
            def do_POST(self):
                received.append(self.rfile.read(int(self.headers['Content-Length'])))
                self.send_response(200); self.end_headers(); self.wfile.write(b'{"proof":"fake"}')
        server = HTTPServer(('127.0.0.1', 0), Foreign)
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.1}); thread.start()
        lock = instance.StateLock(self.state)
        try:
            self.assertTrue(lock.acquire())
            value = {'port': server.server_port, 'key': 'secret' * 8, 'instance': 'a' * 48, 'build': 'b' * 40,
                     'protocol': instance.PROTOCOL, 'pid': os.getpid()}
            lock.publish(value)
            with self.assertRaises(ValueError):
                instance.control(value, 'identify')
            for flags in (('--no-browser',), ('--headless',), ('--headless', '--no-browser'), ('--stop', '--headless')):
                self.assertEqual(self.launch_again(value['build'], *flags), 2)
            self.assertEqual([json.loads(raw)['action'] for raw in received], ['identify'] * 5)
            self.assertTrue(all(value['key'].encode() not in raw for raw in received))
        finally:
            lock.close(); server.shutdown(); thread.join(5); server.server_close()

    def test_control_is_closed_and_separate_from_browser_session(self):
        host = self.start()
        status, _ = self.request(host, 'POST', '/control/v1', b'{}', {'Content-Type': 'application/json',
            'X-Workspace-Session': host.service.secret})
        self.assertEqual(status, 400)
        for path in ('/control/v1', '/api/stop'):
            status, _ = self.request(host, 'GET', path)
            self.assertEqual(status, 400)
        status, _ = self.request(host, 'GET', '/api/jobs', headers={'Origin': 'https://foreign.invalid',
            'X-Workspace-Session': host.service.secret})
        self.assertEqual(status, 400)
        self.assertFalse(host.stop_requested.is_set())

    def test_ready_precedes_slow_sync_and_stop_waits_for_worker(self):
        host = self.start()
        entered, release = threading.Event(), threading.Event()
        original = host.service.repository.refresh
        def slow():
            entered.set(); release.wait(5); return original()
        host.service.repository.refresh = slow
        self.addCleanup(release.set)
        with patch('tools.production_workspace.processes.open_browser', return_value=True) as browser:
            host.no_browser = False; host.open(); browser.assert_called_once()
        self.assertFalse(entered.is_set())
        host.refresh(); self.assertTrue(entered.wait(2))
        host.request_stop()
        self.assertFalse(host.stopped.wait(0.2))
        with self.assertRaises(ValueError):
            host.service.start_refresh()
        release.set(); self.assertTrue(host.stopped.wait(5))
        self.assertFalse(host.thread.is_alive()); self.assertFalse(host.lock.metadata.exists())

    def test_update_go_never_starts_slow_initial_git_or_waits_for_it(self):
        from tools.production_workspace.update_windows import Handoff
        host = self.start(no_browser=False)
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        def slow(): entered.set(); release.wait(5)
        host.service.repository.refresh = slow
        updates = Mock(); updates.start.return_value = True
        updates.take.return_value = None; updates.pending = True
        flow = Startup(host, updates, self.fail)
        with patch.object(host, 'open') as browser:
            flow.begin()
            self.assertEqual(self.launch_again(host.build, "--headless", "--no-browser"), 0)
            self.assertFalse(host.open_requested.is_set())
            instance.existing(instance.StateLock(self.state), host.build)
            flow.poll()
            self.assertFalse(entered.is_set()); browser.assert_not_called()
            helper = Mock(); helper.poll.return_value = None
            handoff = Handoff(helper, 'e' * 48)
            updates.take.return_value = handoff
            flow.poll()
            self.assertTrue(host.stopped.wait(2), 'stop must not join an unnecessary initial Git thread')
            self.assertFalse(release.is_set()); self.assertFalse(entered.is_set())
            self.assertIsNone(host.service.update_thread); browser.assert_not_called()
            handoff.commit(host)
            helper.stdin.write.assert_called_once_with(('GO ' + 'e' * 48 + '\n').encode())

    def test_start_gate_skip_starts_git_once_and_stop_still_drains_it(self):
        host = self.start()
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        def slow(): entered.set(); release.wait(5)
        host.service.repository.refresh = slow
        updates = Mock(); updates.start.return_value = True
        updates.take.return_value = None; updates.pending = True; updates.cancel.return_value = True
        flow = Startup(host, updates, self.fail)
        with patch.object(host, 'open') as browser, patch.object(host, 'refresh', wraps=host.refresh) as refresh:
            flow.begin(); flow.skip(); flow.skip(); flow.begin(); flow.poll()
            self.assertTrue(entered.wait(2)); browser.assert_called_once(); refresh.assert_called_once()
            flow.stop(); self.assertFalse(host.stopped.wait(0.2))
            release.set(); self.assertTrue(host.stopped.wait(5))

    def test_stop_before_first_work_never_opens_or_refreshes(self):
        host = self.start()
        instance.control(host.metadata, 'stop')
        flow = Startup(host, None, self.fail)
        with patch.object(host, 'open') as browser, patch.object(host, 'refresh') as refresh:
            flow.begin(); flow.poll(); flow.skip()
            self.assertTrue(host.stopped.wait(5))
            browser.assert_not_called(); refresh.assert_not_called()

    def test_port_reuse_and_explicit_conflict_change_preserve_config(self):
        host = self.start(); port = host.metadata['port']
        config = (self.state / 'config.json').read_bytes()
        host.request_stop(); self.assertTrue(host.stopped.wait(5))
        restarted = self.start(); self.assertEqual(restarted.metadata['port'], port)
        restarted.request_stop(); self.assertTrue(restarted.stopped.wait(5))
        foreign = socket.socket()
        if os.name != 'nt':
            foreign.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        foreign.bind(('127.0.0.1', port)); foreign.listen()
        try:
            with self.assertRaises(runtime.PortConflict):
                self.start()
            self.hosts[-1].lock.close()
            changed = self.start(port=0)
            self.assertNotEqual(changed.metadata['port'], port)
            self.assertEqual((self.state / 'config.json').read_bytes(), config)
        finally:
            foreign.close()

    def test_incomplete_resources_and_unsuitable_git_fail_before_ready(self):
        with patch.object(runtime.ROOT.__class__, 'read_bytes', return_value=b''):
            with self.assertRaisesRegex(ValueError, 'Programmpaket'):
                runtime.preflight()
        with patch('tools.production_workspace.sources.git', side_effect=ValueError('git fail')):
            with self.assertRaisesRegex(ValueError, '--no-lazy-fetch'):
                runtime.preflight()
        self.assertFalse((self.state / 'config.json').exists())

    def test_missing_or_changed_method_originals_fail_before_readiness(self):
        from tools.production_workspace.payload import pw_method_files
        from tools.puzzle_production import difficulty_preview_rating

        source = Path(__file__).resolve().parents[1]
        methods = pw_method_files(lambda name: (source / name).read_bytes())
        sample = self.root / 'method-originals'
        sample.mkdir()
        for name in methods:
            shutil.copyfile(source / name, sample / Path(name).name)
        # The build manifest binds every physical method source (v2 pins only its definition).
        from tools.production_workspace.payload import PW_IMAGE_SOURCES
        manifest = self.root / 'build.json'
        manifest.write_text(json.dumps({'resources': {
            name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in methods | PW_IMAGE_SOURCES}}),
            encoding='utf-8')
        with patch.object(difficulty_preview_rating, 'ROOT', sample), patch.object(runtime, 'BUILD_MANIFEST', manifest):
            runtime.preflight()
            for name in ('difficulty_preview_method.json', 'difficulty_preview_rating.py', 'sd2_verifier.py'):
                for missing in (True, False):
                    with self.subTest(name=name, missing=missing):
                        member = sample / name
                        raw = member.read_bytes()
                        if missing:
                            member.unlink()
                        else:
                            member.write_bytes(b'changed')
                        try:
                            from tools.pw_test_guard import private_launcher
                            from tools.production_workspace.desktop import main
                            with private_launcher(self.root), patch('tools.production_workspace.desktop.StateLock') as lock, \
                                    patch('tools.production_workspace.desktop.headless_error') as error:
                                self.assertEqual(main(['--headless', '--state', str(self.state)]), 2)
                                lock.assert_not_called()
                                error.assert_called_once()
                                self.assertIn('Interne Dateien der Bewertungsmethoden', error.call_args.args[0])
                        finally:
                            member.write_bytes(raw)
        self.assertFalse(self.state.exists())

    def test_unknown_configuration_is_rejected_without_rewrite(self):
        configure(self.repository, self.state)
        file = self.state / 'config.json'
        config = json.loads(file.read_bytes()); config['unknown'] = 'preserve'; file.write_bytes(instance.data(config))
        before = file.read_bytes()
        with self.assertRaises(ValueError):
            self.start()
        self.assertEqual(file.read_bytes(), before)

    def test_stop_drains_begun_synthetic_p2_once_with_unknown_result(self):
        host = self.start()
        service = host.service
        service.current = {'snapshot': 's'}
        service.jobs['j'] = {'title': 'synthetic'}; service.snapshots['s'] = ['j']
        service.plans['p'] = {'expires': time.monotonic() + 60, 'job_id': 'j', 'snapshot': 's',
                              'kind': 'remote', 'facts': {'branch': 'content/pw/pz-test'}}
        entered, release, result = threading.Event(), threading.Event(), []
        calls = []
        def transaction(*_):
            calls.append(1); entered.set(); release.wait(5)
            return {'removed': False, 'message': 'synthetischer unbekannter Ausgang'}
        service.removal.remove = transaction
        body = instance.data({'plan_id': 'p', 'job_id': 'j', 'snapshot': 's', 'confirmation': 'content/pw/pz-test'})
        worker = threading.Thread(target=lambda: result.append(self.request(host, 'POST', '/api/removal/confirm', body,
            {'Content-Type': 'application/json', 'Origin': host.server.origin, 'X-Workspace-Session': service.secret})))
        worker.start()
        try:
            self.assertTrue(entered.wait(2)); host.request_stop()
            self.assertFalse(host.stopped.wait(0.2)); self.assertEqual(calls, [1])
            from unittest.mock import Mock
            from tools.production_workspace.update_windows import Handoff
            helper = Mock(); helper.poll.return_value = None
            handoff = Handoff(helper, 'a' * 48)
            with self.assertRaisesRegex(ValueError, 'drain'):
                handoff.commit(host)
            helper.stdin.write.assert_not_called()
        finally:
            release.set(); worker.join(5)
        self.assertTrue(host.stopped.wait(5)); self.assertEqual(result[0][0], 200)
        self.assertEqual(service.removal_result, 'synthetischer unbekannter Ausgang')
        self.assertEqual(calls, [1])
        handoff.commit(host)
        helper.stdin.write.assert_called_once_with(('GO ' + 'a' * 48 + '\n').encode())


if __name__ == '__main__':
    unittest.main()
