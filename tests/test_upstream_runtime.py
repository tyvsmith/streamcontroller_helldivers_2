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

    def tearDown(self):
        self.runtime.close()

    def test_delegates_upstream_sequence(self):
        self.assertTrue(self.runtime.execute('A', ['UP']))
        self.assertEqual(self.upstream.ui.events, [(29, 1), (103, 1), (103, 0), (29, 0)])
        self.assertFalse(self.upstream.executing)

    def test_scan_lock_blocks_both_action_kinds_and_companion(self):
        self.runtime.input_lock.acquire()
        try:
            ordinary = self.standard()
            ordinary.plugin_base = self.upstream
            ordinary.stratagem_key, ordinary.stratagem = 'A', ['UP']
            custom_cls = self.upstream.action_holders[f'{UPSTREAM_ID}::CustomStratagem'].action_base
            custom = custom_cls()
            custom.plugin_base = self.upstream
            custom.get_sequence, custom.get_custom_name = lambda: ['UP'], lambda: 'Custom'
            self.assertFalse(ordinary.on_key_down())
            self.assertFalse(custom.on_key_down())
            self.assertFalse(self.runtime.execute('A', ['UP']))
            self.assertEqual(self.upstream.ui.events, [])
        finally:
            self.runtime.input_lock.release()

    def test_custom_action_executes_without_nested_lock(self):
        cls = self.upstream.action_holders[f'{UPSTREAM_ID}::CustomStratagem'].action_base
        action = cls()
        action.plugin_base = self.upstream
        action.get_sequence, action.get_custom_name = lambda: ['DOWN'], lambda: 'Custom'
        self.assertTrue(action.on_key_down())
        self.assertEqual(self.upstream.ui.events, [(29, 1), (108, 1), (108, 0), (29, 0)])

    def test_rebind_with_same_action_classes_does_not_retain_old_wrapper(self):
        replacement = make_upstream()
        replacement.action_holders = self.upstream.action_holders
        self.runtime.bind(replacement)
        self.assertTrue(self.runtime.execute('A', ['UP']))
        self.runtime.close()
        self.assertIs(self.standard.on_key_down, self.original)

    def test_later_wrapper_can_keep_calling_restored_executor(self):
        ours = self.standard.on_key_down
        self.standard.on_key_down = lambda action, data=None: ours(action, data)
        self.runtime.close()
        action = self.standard()
        action.plugin_base = self.upstream
        action.stratagem_key, action.stratagem = 'A', ['UP']
        action.on_key_down()
        self.assertTrue(self.upstream.ui.events)

    def test_current_action_holder_action_core_contract(self):
        replacement = make_upstream()
        for holder in replacement.action_holders.values():
            holder.action_core = holder.action_base
            del holder.action_base
        self.runtime.bind(replacement)
        self.assertTrue(self.runtime.execute('A', ['UP']))

    def test_missing_contract_keeps_existing_binding_usable(self):
        for missing in ('get_key_delay', 'get_hold_modifier', 'hero_mode'):
            replacement = make_upstream()
            delattr(replacement, missing)
            with self.subTest(missing=missing), self.assertRaises(CompatibilityError):
                self.runtime.bind(replacement)
            self.assertIs(self.runtime.upstream, self.upstream)
        replacement = make_upstream()
        del replacement.action_holders[f'{UPSTREAM_ID}::CustomStratagem']
        with self.assertRaises(CompatibilityError):
            self.runtime.bind(replacement)
        self.assertTrue(self.runtime.execute('A', ['UP']))

    def test_display_refresh_forwarded_and_restored_on_close(self):
        self.runtime.close()
        callback = Mock()
        original = Mock(return_value='refreshed')
        self.upstream._refresh_all_actions = original
        self.runtime = UpstreamRuntime(on_display_changed=callback)
        self.runtime.bind(self.upstream)
        self.assertEqual(self.upstream._refresh_all_actions(), 'refreshed')
        original.assert_called_once_with()
        callback.assert_called_once_with()
        self.runtime.close()
        self.assertIs(self.upstream._refresh_all_actions, original)

    def test_display_refresh_rebind_detaches_old_instance(self):
        self.runtime.close()
        callback = Mock()
        self.upstream._refresh_all_actions = Mock()
        original = self.upstream._refresh_all_actions
        self.runtime = UpstreamRuntime(on_display_changed=callback)
        self.runtime.bind(self.upstream)
        replacement = make_upstream()
        replacement._refresh_all_actions = Mock()
        self.runtime.bind(replacement)
        self.upstream._refresh_all_actions()
        self.assertIs(self.upstream._refresh_all_actions, original)
        callback.assert_not_called()
        replacement._refresh_all_actions()
        callback.assert_called_once_with()

    def test_display_refresh_restores_inherited_method(self):
        self.runtime.close()
        class Plugin:
            def _refresh_all_actions(self):
                return 'refreshed'
        upstream = Plugin()
        upstream.__dict__.update(vars(self.upstream))
        callback = Mock()
        self.runtime = UpstreamRuntime(on_display_changed=callback)
        self.runtime.bind(upstream)
        self.assertEqual(upstream._refresh_all_actions(), 'refreshed')
        callback.assert_called_once_with()
        self.runtime.close()
        self.assertNotIn('_refresh_all_actions', vars(upstream))
        self.assertEqual(upstream._refresh_all_actions(), 'refreshed')

    def test_guard_runs_under_lock(self):
        def guard():
            self.assertTrue(self.runtime.input_lock.locked())
            return False
        self.assertFalse(self.runtime.execute('A', ['UP'], guard=guard))
        self.assertEqual(self.upstream.ui.events, [])

    def test_caught_upstream_error_reports_failure_and_releases_keys(self):
        self.upstream.ui.fail_code = 103
        self.assertFalse(self.runtime.execute('A', ['UP']))
        self.assertIn((103, 0), self.upstream.ui.events)
        self.assertIn((29, 0), self.upstream.ui.events)
        self.assertFalse(self.upstream.executing)
        self.assertFalse(self.runtime.input_lock.locked())

    def test_snapshots_hero_and_direction_mapping(self):
        def change_settings():
            self.upstream.hero_mode = True
            self.upstream.get_direction_key = lambda direction: 'KEY_DOWN'
        self.upstream.ui.callback = change_settings
        self.assertTrue(self.runtime.execute('A', ['UP']))
        self.assertEqual(self.upstream.ui.events, [(29, 1), (103, 1), (103, 0), (29, 0)])

    def test_invalid_sequence_has_no_side_effect(self):
        self.assertFalse(self.runtime.execute('A', ['UP', 'INVALID']))
        self.assertEqual(self.upstream.ui.events, [])

    def test_bind_is_idempotent_and_close_restores(self):
        wrapper = self.standard.on_key_down
        self.runtime.bind(self.upstream)
        self.assertIs(self.standard.on_key_down, wrapper)
        self.runtime.close()
        self.assertIs(self.standard.on_key_down, self.original)

    def test_rebind_restores_old_class(self):
        replacement = make_upstream()
        self.runtime.bind(replacement)
        self.assertIs(self.standard.on_key_down, self.original)
        self.assertTrue(self.runtime.execute('A', ['UP']))
        self.assertEqual(self.upstream.ui.events, [])
        self.assertTrue(replacement.ui.events)

    def test_close_does_not_overwrite_later_wrapper(self):
        newer = lambda action, data=None: None
        self.standard.on_key_down = newer
        self.runtime.close()
        self.assertIs(self.standard.on_key_down, newer)

    def test_close_refuses_to_remove_active_scan_exclusion(self):
        self.runtime.input_lock.acquire()
        try:
            with self.assertRaises(CompatibilityError):
                self.runtime.close()
        finally:
            self.runtime.input_lock.release()

    def test_wrapper_does_not_affect_other_plugin_instances(self):
        other = make_upstream()
        action = self.standard()
        action.plugin_base = other
        action.stratagem_key, action.stratagem = 'A', ['UP']
        action.on_key_down()
        self.assertTrue(other.ui.events)
        self.assertEqual(self.upstream.ui.events, [])


if __name__ == '__main__':
    unittest.main()
