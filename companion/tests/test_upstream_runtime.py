import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from companion.core import CompatibilityError, UPSTREAM_ID
from companion.upstream_runtime import UpstreamRuntime


def upstream_action(name):
    """Exercise the real upstream executor without GTK or a keyboard device."""
    tree = ast.parse((Path(__file__).resolve().parents[2] / 'main.py').read_text())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == name)
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == 'on_key_down')
    module = ast.Module(body=[method], type_ignores=[])
    namespace = dict(log=Mock(), sleep=lambda _: None,
                     ecodes=SimpleNamespace(EV_KEY=1, KEY_LEFTCTRL=29,
                                            ecodes={'KEY_LEFTCTRL': 29, 'KEY_UP': 103, 'KEY_DOWN': 108}))
    exec(compile(module, '<upstream executor>', 'exec'), namespace)
    return type(name, (), {'on_key_down': namespace['on_key_down']})


class Device:
    def __init__(self):
        self.events = []
        self.fail_code = None
        self.callback = None

    def write(self, event_type, code, value):
        self.events.append((code, value))
        if self.callback:
            self.callback()
        if self.fail_code == code and value:
            raise OSError('input unavailable')

    def syn(self):
        pass


def make_upstream():
    standard = upstream_action('StratagemButton')
    custom = upstream_action('CustomStratagemButton')
    return SimpleNamespace(
        action_holders={f'{UPSTREAM_ID}::A': SimpleNamespace(action_base=standard),
                        f'{UPSTREAM_ID}::CustomStratagem': SimpleNamespace(action_base=custom)},
        stratagems={'A': ['UP']}, ui=Device(), executing=False, hero_mode=False,
        get_direction_key=lambda direction: 'KEY_' + direction,
        get_key_delay=lambda: 0, get_modifier_key=lambda: 'KEY_LEFTCTRL',
        get_hold_modifier=lambda: True)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.upstream = make_upstream()
        self.standard = self.upstream.action_holders[f'{UPSTREAM_ID}::A'].action_base
        self.original = self.standard.on_key_down
        self.runtime = UpstreamRuntime()
        self.runtime.bind(self.upstream)

    def ordinary(self):
        action = self.standard()
        action.plugin_base = self.upstream
        action.stratagem_key, action.stratagem = 'A', ['UP']
        return action

    def test_bind_and_close_never_modify_upstream(self):
        self.assertIs(self.standard.on_key_down, self.original)
        refresh = Mock()
        self.upstream._refresh_all_actions = refresh
        self.runtime.bind(self.upstream)
        self.runtime.close()
        self.assertIs(self.standard.on_key_down, self.original)
        self.assertIs(self.upstream._refresh_all_actions, refresh)

    def test_scan_blocks_companion_but_not_ordinary_upstream(self):
        with self.runtime.input_lock:
            self.assertFalse(self.runtime.execute('A', ['UP']))
            self.assertEqual(self.upstream.ui.events, [])
            self.ordinary().on_key_down()
            self.assertEqual(self.upstream.ui.events, [(29, 1), (103, 1), (103, 0), (29, 0)])

    def test_delegates_to_real_upstream_instance(self):
        method = Mock()
        self.standard.on_key_down = method
        self.assertTrue(self.runtime.execute('A', ['UP']))
        action = method.call_args.args[0]
        self.assertIs(action.plugin_base, self.upstream)
        self.assertEqual(action.stratagem_key, 'A')
        self.assertEqual(action.stratagem, ['UP'])

    def test_real_upstream_execution_and_busy_rejection(self):
        self.assertTrue(self.runtime.execute('A', ['UP']))
        self.assertEqual(self.upstream.ui.events, [(29, 1), (103, 1), (103, 0), (29, 0)])
        self.upstream.ui.events.clear()
        self.upstream.executing = True
        self.assertFalse(self.runtime.execute('A', ['UP']))
        self.assertEqual(self.upstream.ui.events, [])
        self.assertTrue(self.upstream.executing)

    def test_guard_runs_under_companion_lock(self):
        def guard():
            self.assertTrue(self.runtime.input_lock.locked())
            return False
        self.assertFalse(self.runtime.execute('A', ['UP'], guard=guard))
        self.assertEqual(self.upstream.ui.events, [])
        self.assertFalse(self.runtime.input_lock.locked())

    def test_rebind_uses_new_plugin_without_mutating_old(self):
        replacement = make_upstream()
        self.runtime.bind(replacement)
        self.assertTrue(self.runtime.execute('A', ['UP']))
        self.assertEqual(self.upstream.ui.events, [])
        self.assertTrue(replacement.ui.events)
        self.assertIs(self.standard.on_key_down, self.original)

    def test_action_core_holder_and_missing_action(self):
        holder = self.upstream.action_holders[f'{UPSTREAM_ID}::A']
        holder.action_core = holder.action_base
        del holder.action_base
        self.assertTrue(self.runtime.execute('A', ['UP']))
        self.assertFalse(self.runtime.execute('Missing', ['UP']))

    def test_invalid_sequence_and_missing_device_rejected(self):
        self.assertFalse(self.runtime.execute('A', ['INVALID']))
        self.upstream.ui = None
        self.assertFalse(self.runtime.execute('A', ['UP']))

    def test_incompatible_action_does_not_replace_binding(self):
        replacement = make_upstream()
        replacement.action_holders[f'{UPSTREAM_ID}::A'].action_base = object()
        with self.assertRaises(CompatibilityError):
            self.runtime.bind(replacement)
        self.assertIs(self.runtime.upstream, self.upstream)

    def test_upstream_swallowed_failure_has_no_success_signal(self):
        self.upstream.ui.fail_code = 103
        # True means dispatched: upstream catches the input failure itself.
        self.assertTrue(self.runtime.execute('A', ['UP']))
        self.assertNotIn((103, 0), self.upstream.ui.events)
        self.assertFalse(self.runtime.input_lock.locked())

    def test_uncaught_upstream_error_releases_local_lock(self):
        self.standard.on_key_down = Mock(side_effect=RuntimeError('upstream failure'))
        self.assertFalse(self.runtime.execute('A', ['UP']))
        self.assertFalse(self.runtime.input_lock.locked())


if __name__ == '__main__':
    unittest.main()
