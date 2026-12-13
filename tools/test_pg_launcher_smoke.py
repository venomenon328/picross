"""Small source regressions for the separate PG native release gate."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tools.game_app import gate, launcher_smoke as smoke


def widget(**options):
    control = Mock()
    control.winfo_ismapped.return_value = True
    control.configure.side_effect = lambda **values: options.update(values)
    control.cget.side_effect = lambda option: options.get(option, '')
    control.instate.side_effect = lambda states: states == [
        'disabled' if options.get('state') == 'disabled' else '!disabled'
    ]
    return control


class LauncherReadinessTests(unittest.TestCase):
    def make_view(self):
        view = gate.LauncherWindow.__new__(gate.LauncherWindow)
        view.root = widget()
        view.root.wm_frame.return_value = '0x1234'
        view.version = widget()
        view.status = widget()
        view.settings_panel = widget(text='Automatische Update-Suche')
        view.preference = widget()
        view.setting = widget(command='choose')
        view.primary = widget(command='play')
        view.install = widget()
        view.amount = widget()
        view.mode = None
        return view

    def test_idle_readiness_uses_configured_widgets_and_binds_the_outer_window(self):
        view = self.make_view()
        root = view.root
        user = Mock()
        with (patch.object(gate, 'LauncherWindow', return_value=view),
              patch.object(gate.ctypes, 'WinDLL', return_value=user, create=True)):
            startup = gate.StartupGate(None, None, None, '0.1.25')
            startup.search = Mock()

            def run_events():
                mapped = root.bind.call_args.args[1]
                view.primary.winfo_ismapped.return_value = False
                mapped(SimpleNamespace(widget=root))
                root.after_idle.assert_called_once_with(startup.search)
                root.unbind.assert_not_called()
                startup.search()
                view.primary.winfo_ismapped.return_value = True
                mapped(SimpleNamespace(widget=view.primary))
                root.unbind.assert_called_once_with('<Map>', root.bind.return_value)
                user.SetPropW.assert_not_called()
                ready_callback, *args = root.after_idle.call_args.args
                ready_callback(*args)
                user.SetPropW.assert_called_once_with(0x1234, gate.NORMAL_CONTROLS_PROPERTY, 1)

                event, remove = root.bind.call_args.args
                self.assertEqual(event, '<Destroy>')
                remove(SimpleNamespace(widget=view.primary))
                user.RemovePropW.assert_not_called()
                remove(SimpleNamespace(widget=root))
                user.RemovePropW.assert_called_once_with(0x1234, gate.NORMAL_CONTROLS_PROPERTY)

            root.mainloop.side_effect = run_events
            startup.run()
            startup.search.assert_called_once_with()

    def test_early_or_incomplete_controls_do_not_publish_readiness(self):
        view = self.make_view()
        with patch.object(gate.ctypes, 'WinDLL', create=True) as user:
            view.publish_control_readiness(False)
            view.controls(False, False, interactive=True, offered=False)
            view.show('Offline')
            for control, option in ((view.status, 'text'), (view.primary, 'command'),
                                    (view.preference, 'text'), (view.setting, 'state')):
                with self.subTest(option=option):
                    value = control.cget(option)
                    control.configure(**{option: ''})
                    view.publish_control_readiness(False)
                    control.configure(**{option: value})
            view.primary.winfo_ismapped.return_value = False
            view.publish_control_readiness(False)
            user.assert_not_called()

    def test_restart_map_schedules_only_authentication(self):
        view = self.make_view()
        root = view.root
        authenticate = Mock()
        with patch.object(gate, 'LauncherWindow', return_value=view):
            startup = gate.StartupGate(None, None, None, '0.1.25')

            def mapped():
                root.bind.call_args.args[1](SimpleNamespace(widget=root))

            root.mainloop.side_effect = mapped
            startup.run(on_visible=authenticate)
        root.after_idle.assert_called_once_with(authenticate)


class LauncherSmokeTests(unittest.TestCase):
    version = '0.1.25'

    def test_timeout_reports_when_no_window_was_seen(self):
        log = Mock()
        with (patch.object(smoke.time, 'monotonic', side_effect=[0, 0, 46]),
              patch.object(smoke.time, 'sleep'),
              patch.object(smoke, 'windows', return_value=[]) as windows,
              patch.object(smoke, 'has_control_readiness') as ready,
              self.assertRaises(TimeoutError)):
            smoke.observe(123, lambda: None, lambda: 1, log)
        windows.assert_called_once_with(123)
        ready.assert_not_called()
        log.assert_called_once_with('No visible titled window observed for PID=123.')

    def test_only_the_same_responsive_tk_window_with_the_property_is_accepted(self):
        with (patch.object(smoke, 'windows', return_value=[
                  (10, 'Picross', '#32770'), (11, 'Another window', 'TkTopLevel'),
                  (20, 'Picross', 'TkTopLevel'), (30, 'Picross', 'TkTopLevel'),
                  (40, 'Picross', 'TkTopLevel')]) as windows,
              patch.object(smoke, 'responsive', side_effect=[False, True]) as responsive,
              patch.object(smoke, 'has_control_readiness', side_effect=[True, False, True]) as ready):
            handle = smoke.observe(123, lambda: None, lambda: 1, Mock())
        self.assertEqual(handle, 40)
        windows.assert_called_once_with(123)
        self.assertEqual([call.args[0] for call in ready.call_args_list], [20, 30, 40])
        self.assertEqual([call.args[0] for call in responsive.call_args_list], [20, 40])

    def test_ready_but_hung_or_unmarked_windows_still_time_out(self):
        for marked, responding in ((False, True), (True, False), (True, True)):
            with (self.subTest(marked=marked, responding=responding),
                  patch.object(smoke.time, 'monotonic', side_effect=[0, 0, 46, 46]),
                  patch.object(smoke.time, 'sleep'),
                  patch.object(smoke, 'windows', return_value=[(20, 'Picross', 'TkTopLevel')]),
                  patch.object(smoke, 'has_control_readiness', return_value=marked),
                  patch.object(smoke, 'responsive', return_value=responding),
                  self.assertRaises(TimeoutError)):
                smoke.observe(123, lambda: None, lambda: 1, Mock())

    def test_early_process_exit_and_spawned_child_fail(self):
        for code in (0, 23):
            with self.subTest(code=code), self.assertRaisesRegex(smoke.EarlyExit, f'exit {code}'):
                smoke.observe(123, lambda: code, lambda: 1, Mock())
        with self.assertRaisesRegex(RuntimeError, 'spawned'):
            smoke.observe(123, lambda: None, lambda: 2, Mock())

    def test_result_must_bind_inspection_head_and_launcher_observation(self):
        commit = 'a' * 40
        common = {'commit': commit, 'version': self.version,
                  'msi_sha256': 'b' * 64, 'payload_fingerprint': 'c' * 64}
        delivery = {**common, 'exe_sha256': 'd' * 64}
        inspection = {**common, 'compared_to_build': True, 'inventory_files': 3}
        result = {**common, 'format': smoke.FORMAT, 'launcher_sha256': delivery['exe_sha256'],
                  'window_class': 'TkTopLevel', 'readiness': gate.NORMAL_CONTROLS_PROPERTY,
                  'exit_code': 0, 'processes': 1, 'inventory_files': 4}
        smoke.verify_result(result, delivery, inspection, commit)
        for changes in ({'commit': 'e' * 40}, {'msi_sha256': 'e' * 64}, {'version': '0.1.250'},
                        {'payload_fingerprint': 'e' * 64}, {'launcher_sha256': 'e' * 64},
                        {'format': 'picross-pg-launcher-smoke-v1'}, {'window_class': '#32770'},
                        {'readiness': True}, {'exit_code': 1}, {'processes': 2}, {'inventory_files': 5}):
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                smoke.verify_result({**result, **changes}, delivery, inspection, commit)
        del result['readiness']
        with self.assertRaises(RuntimeError):
            smoke.verify_result(result, delivery, inspection, commit)

    def test_missing_result_fails_before_candidate_seal(self):
        with patch('sys.argv', ['launcher_smoke', '--build', '.', '--inspection', 'unused.json',
                               '--output', 'absent-pg-smoke', '--expected-commit', 'a' * 40, '--verify-result']):
            with self.assertRaises(FileNotFoundError):
                smoke.main()
