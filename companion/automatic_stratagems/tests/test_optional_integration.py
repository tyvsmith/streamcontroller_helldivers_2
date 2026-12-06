import gc
import importlib
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from weakref import ref

from .package_loader import ROOT, plugin_module


class OptionalIntegrationTests(unittest.TestCase):
    def import_without_automatic_actions(self, *, coordinator_factory=None,
                                         missing_optional=None,
                                         app=None, idle_error=None,
                                         signals_available=True,
                                         loading_tasks=None,
                                         automatic_install_error=None):
        main_name = plugin_module('main')
        holder_module = ModuleType('src.backend.PluginManager.ActionHolder')

        class ActionHolder:
            def __init__(self, **values):
                self.__dict__.update(values)
                self.action_id = values.get('action_id') or (
                    values['plugin_base'].get_plugin_id() + '::' + values['action_id_suffix'])
                self.action_core = self.action_base

        holder_module.ActionHolder = ActionHolder
        base_module = ModuleType('src.backend.PluginManager.PluginBase')

        class PluginBase:
            disabled_plugins = {}
            def __init__(self):
                self.PATH = str(ROOT)
                self.registered_pages = []
                self.action_holders = {}
                self.locale_manager = SimpleNamespace(
                    set_to_os_default=lambda: None,
                    get=lambda key, default=None: default or key)

            def add_action_holder(self, holder):
                if (automatic_install_error is not None
                        and holder.action_id in {
                            'net_ty_helldivers_2_companion::ScanStratagems',
                            'net_ty_helldivers_2_companion::AutomaticStratagem',
                            'net_ty_helldivers_2_companion::TemporaryScanBack',
                            'net_ty_helldivers_2_companion::AutoStratagems',
                        }):
                    raise automatic_install_error
                self.action_holders[holder.action_id] = holder

            def register(self, **values):
                self.registration = values

            def get_plugin_id(self):
                return 'net_ty_helldivers_2_companion'

            def get_settings(self):
                return {}

            def on_uninstall(self):
                self.base_uninstalled = True

        base_module.PluginBase = PluginBase
        input_module = ModuleType('src.backend.PluginManager.InputBases')
        support_module = ModuleType('src.backend.PluginManager.ActionInputSupport')
        support_module.ActionInputSupport = SimpleNamespace(SUPPORTED='supported')
        identifier_module = ModuleType('src.backend.DeckManagement.InputIdentifier')
        identifier_module.Input = SimpleNamespace(Key='key')
        upstream = SimpleNamespace(PATH=str(ROOT), lm=Mock(), get_show_labels=lambda: True,
                                   plugin_version='2.4.0')
        core = ModuleType(plugin_module('core'))
        core.CompatibilityError = type('CompatibilityError', (ValueError,), {})
        core.UPSTREAM_ID = 'net_jslay_helldivers_2'
        core.resolve_upstream = Mock(return_value=(upstream, {'Railgun': {'sequence': ['UP']}}))
        runtime = ModuleType(plugin_module('upstream_runtime'))
        class Runtime:
            def __init__(self, **kwargs):
                self.upstream = None
                self.input_lock = Mock()
            def bind(self, plugin):
                self.upstream = plugin
            def close(self):
                pass
        runtime.UpstreamRuntime = Runtime
        input_module.KeyAction = type('KeyAction', (), {
            'show_error': lambda self, duration=-1: None})
        gi = ModuleType('gi')
        gi.require_version = Mock()
        repository = ModuleType('gi.repository')
        repository.Gtk = Mock()
        repository.Adw = Mock()
        repository.Gio = Mock()
        repository.GLib = Mock()
        if idle_error is not None:
            def schedule(callback, *args):
                if callback.__name__ == 'connect_visibility':
                    raise idle_error
                return 1
            repository.GLib.idle_add.side_effect = schedule
        signals = ModuleType('src.Signals')
        signals.Signals = SimpleNamespace(ChangePage=type('ChangePage', (), {}),
                                          AppQuit=type('AppQuit', (), {}))
        globals_module = ModuleType('globals')
        globals_module.DATA_PATH = '/tmp'
        globals_module.PLUGIN_DIR = '/tmp/plugins'
        globals_module.plugin_manager = Mock()
        globals_module.app = app
        globals_module.app_loading_finished_tasks = (loading_tasks if loading_tasks is not None
                                                      else [])
        globals_module.signal_manager = SimpleNamespace(connect_signal=Mock())
        globals_module.page_manager = Mock()
        scan_actions = ModuleType(plugin_module('automatic_stratagems.scan_actions'))
        scan_actions.ScanCoordinator = coordinator_factory or self.coordinator_type()
        scan_actions.AutomaticStratagemScanner = type(
            'AutomaticStratagemScanner', (), {})
        scan_actions.AutomaticStratagemPage = type(
            'AutomaticStratagemPage', (), {})
        scan_actions.AutomaticStratagem = type('AutomaticStratagem', (), {})
        scan_actions.TemporaryScanBack = type('TemporaryScanBack', (), {})
        scan_runner = ModuleType(plugin_module('automatic_stratagems.scan_runner'))
        scan_runner.scan_workers = lambda value=2: 2
        visibility = ModuleType(plugin_module('automatic_stratagems.visibility'))
        visibility.ChooserCompatibilityError = RuntimeError
        visibility.ChooserRowsPending = self.RowsPending
        visibility.update_visibility = Mock()
        capture_source = ModuleType(
            plugin_module('automatic_stratagems.capture_source'))
        capture_source.DEFAULT_SCREENSHOT_HOTKEY = 'KEY_F12'
        capture_source.SCREENSHOT_TRIGGERS = ('hotkey', 'script')

        def screenshot_config(settings):
            settings = settings if isinstance(settings, dict) else {}
            trigger = settings.get('screenshot_trigger', 'hotkey')
            return {
                'kind': 'folder',
                'path': settings.get('screenshot_folder', ''),
                'trigger': trigger if trigger in ('hotkey', 'script') else 'hotkey',
                'hotkey': settings.get('screenshot_hotkey', 'KEY_F12'),
                'script': settings.get('screenshot_script', ''),
                'delete_after_scan': settings.get('screenshot_delete', True),
            }

        capture_source.screenshot_config = screenshot_config
        modules = {
            holder_module.__name__: holder_module,
            support_module.__name__: support_module,
            identifier_module.__name__: identifier_module,
            core.__name__: core,
            runtime.__name__: runtime,
            base_module.__name__: base_module,
            input_module.__name__: input_module,
            'gi': gi,
            'gi.repository': repository,
            'src.Signals': signals if signals_available else None,
            'globals': globals_module,
            'loguru': SimpleNamespace(logger=Mock()),
            scan_actions.__name__: scan_actions,
            scan_runner.__name__: scan_runner,
            visibility.__name__: visibility,
            capture_source.__name__: capture_source,
        }
        if (missing_optional is not None
                and not (missing_optional == 'scan_actions'
                         and coordinator_factory is not None)):
            modules[plugin_module(
                f'automatic_stratagems.{missing_optional}')] = None
        sys.modules.pop(main_name, None)
        with patch.dict(sys.modules, modules):
            module = importlib.import_module(main_name)
            plugin = module.CompanionPlugin()
        self.addCleanup(sys.modules.pop, main_name, None)
        return module, plugin

    def test_coordinator_constructor_failure_retains_unavailable_actions(self):
        class BrokenCoordinator:
            def __init__(self, *args, **kwargs):
                raise PermissionError('state directory denied')

        module, plugin = self.import_without_automatic_actions(
            coordinator_factory=BrokenCoordinator)

        self.assertNotIn('net_ty_helldivers_2_companion::Railgun', plugin.action_holders)
        self.assertNotIn('net_ty_helldivers_2_companion::CustomStratagem', plugin.action_holders)
        self.assertIsInstance(plugin.scan_coordinator,
                              module.create_integration.__globals__['UnavailableScanCoordinator'])

    def test_missing_lifecycle_api_retains_unavailable_actions(self):
        coordinator = self.coordinator_type()

        module, plugin = self.import_without_automatic_actions(
            coordinator_factory=coordinator, signals_available=False)

        self.assertNotIn('net_ty_helldivers_2_companion::Railgun', plugin.action_holders)
        self.assertIsInstance(plugin.scan_coordinator,
                              module.create_integration.__globals__['UnavailableScanCoordinator'])

    def test_visibility_scheduling_failure_disables_only_automatic_actions(self):
        coordinator = self.coordinator_type()

        _, plugin = self.import_without_automatic_actions(
            coordinator_factory=coordinator, app=object(),
            idle_error=RuntimeError('idle queue unavailable'))

        self.assertNotIn('net_ty_helldivers_2_companion::Railgun', plugin.action_holders)
        self.assertIn('idle queue unavailable',
                      plugin.scan_coordinator.compatibility_error)

    def test_deferred_visibility_callback_is_weak_and_ignores_closed_plugin(self):
        loading_tasks = []
        module, plugin = self.import_without_automatic_actions(
            coordinator_factory=self.coordinator_type(), loading_tasks=loading_tasks)
        callback = loading_tasks[0]
        plugin._automatic_integration.closed = True

        with patch.dict(sys.modules, {'globals': ModuleType('globals')}), \
             patch.object(plugin._automatic_integration,
                          'connect_visibility') as connect:
            self.assertFalse(callback())
        connect.assert_not_called()

        loading_tasks.clear()
        plugin_ref = ref(plugin)
        del plugin
        gc.collect()
        self.assertIsNone(plugin_ref())

    def test_toggle_chooser_mismatch_disables_automatic_integration(self):
        _, plugin = self.import_without_automatic_actions()
        integration = plugin._automatic_integration
        integration.coordinator = Mock(enabled=True, compatibility_error=None)
        plugin.scan_coordinator = integration.coordinator
        integration.settings_controls = [Mock()]
        integration.chooser = object()
        integration._save_setting = Mock()
        integration.enable_row = Mock()
        row = Mock()
        integration.update_visibility = Mock(
            side_effect=RuntimeError('chooser changed'))

        integration._automatic_changed(row, None)

        plugin.scan_coordinator.disable_compatibility.assert_called_once()
        integration.enable_row.set_sensitive.assert_called_once_with(False)

    RowsPending = type('RowsPending', (Exception,), {})

    def hot_installed_plugin(self, update_result):
        # A store install initializes the plugin while the app is running and
        # rebuilds the chooser's plugin rows only afterwards.
        chooser = Mock()
        app = SimpleNamespace(main_win=SimpleNamespace(
            sidebar=SimpleNamespace(action_chooser=chooser)))
        _, plugin = self.import_without_automatic_actions(app=app)
        integration = plugin._automatic_integration
        integration.update_visibility = Mock(side_effect=update_result)
        glib = self.feature_namespace(integration)['GLib']
        connect = next(call.args[0] for call in glib.idle_add.call_args_list
                       if call.args[0].__name__ == 'connect_visibility')
        return plugin, chooser, glib, connect

    def test_hot_install_waits_for_chooser_rows_before_checking_compatibility(self):
        plugin, chooser, glib, connect = self.hot_installed_plugin(
            [self.RowsPending(), self.RowsPending(), 4])

        self.assertFalse(connect())
        for _ in range(2):
            self.assertFalse(glib.timeout_add.call_args.args[1]())

        self.assertEqual(glib.timeout_add.call_count, 2)
        self.assertIsNone(plugin.scan_coordinator.compatibility_error)
        self.assertEqual(chooser.connect.call_args.args[0], 'map')

    def test_chooser_rows_that_never_appear_disable_automatic_scanning(self):
        plugin, chooser, glib, connect = self.hot_installed_plugin(
            self.RowsPending())

        self.assertFalse(connect())
        retries = 0
        while glib.timeout_add.call_count > retries and retries < 1000:
            retries = glib.timeout_add.call_count
            self.assertFalse(glib.timeout_add.call_args.args[1]())

        self.assertLess(retries, 1000)
        self.assertIn('never appeared', plugin.scan_coordinator.compatibility_error)
        chooser.connect.assert_not_called()

    def test_chooser_mapped_before_rows_rebuild_keeps_automatic_scanning(self):
        plugin, chooser, glib, connect = self.hot_installed_plugin(
            [4, self.RowsPending()])
        connect()

        chooser.connect.call_args.args[1](chooser)

        self.assertIsNone(plugin.scan_coordinator.compatibility_error)

    def test_global_screenshot_setting_invalidates_only_on_effective_change(self):
        _, plugin = self.import_without_automatic_actions()
        values = {}
        plugin.get_settings = lambda: dict(values)
        plugin.set_settings = lambda updated: (values.clear(), values.update(updated))
        integration = plugin._automatic_integration
        integration.coordinator = Mock()
        plugin.scan_coordinator = integration.coordinator

        integration._save_screenshot_setting('screenshot_hotkey', 'KEY_F12')
        plugin.scan_coordinator.screenshot_settings_changed.assert_not_called()
        integration._save_screenshot_setting('screenshot_hotkey', 'KEY_F11')
        plugin.scan_coordinator.screenshot_settings_changed.assert_called_once_with()

    def test_global_screenshot_rows_default_to_hotkey_steam_folder_and_delete(self):
        module, plugin = self.import_without_automatic_actions()
        rows = self.feature_namespace(plugin._automatic_integration)['settings_rows']
        plugin.get_settings = lambda: {}
        plugin.scan_coordinator = Mock()
        trigger = Mock()
        hotkey, script, folder = Mock(), Mock(), Mock()
        delete, browse = Mock(), Mock()
        heading, help_row = Mock(), Mock()
        rows.Gtk.StringList.new.reset_mock()
        with patch.object(rows.Adw, 'ComboRow', return_value=trigger), \
             patch.object(rows.Adw, 'EntryRow',
                          side_effect=[hotkey, script, folder]), \
             patch.object(rows.Adw, 'SwitchRow', return_value=delete), \
             patch.object(rows.Adw, 'ActionRow',
                          side_effect=[heading, help_row]), \
             patch.object(rows.Gtk, 'Button', return_value=browse):
            self.assertEqual(
                plugin._automatic_integration._screenshot_rows(),
                [heading, trigger, hotkey, script, folder, delete, help_row])

        rows.Gtk.StringList.new.assert_called_once_with(['Hotkey', 'Script'])
        trigger.set_selected.assert_called_once_with(0)
        hotkey.set_text.assert_called_once_with('KEY_F12')
        hotkey.set_visible.assert_called_once_with(True)
        script.set_text.assert_called_once_with('')
        script.set_visible.assert_called_once_with(False)
        folder.set_text.assert_called_once_with('')
        delete.set_active.assert_called_once_with(True)

    def test_global_screenshot_rows_reopen_with_only_script_field_visible(self):
        module, plugin = self.import_without_automatic_actions()
        rows = self.feature_namespace(plugin._automatic_integration)['settings_rows']
        plugin.get_settings = lambda: {'screenshot_trigger': 'script'}
        plugin.scan_coordinator = Mock()
        hotkey, script, folder = Mock(), Mock(), Mock()
        with patch.object(rows.Adw, 'ComboRow', return_value=Mock()), \
             patch.object(rows.Adw, 'EntryRow',
                          side_effect=[hotkey, script, folder]), \
             patch.object(rows.Adw, 'SwitchRow', return_value=Mock()), \
             patch.object(rows.Adw, 'ActionRow', return_value=Mock()), \
             patch.object(rows.Gtk, 'Button', return_value=Mock()):
            plugin._automatic_integration._screenshot_rows()
        hotkey.set_visible.assert_called_once_with(False)
        script.set_visible.assert_called_once_with(True)

    def test_screenshot_folder_browse_saves_the_chosen_path(self):
        module, plugin = self.import_without_automatic_actions()
        plugin.get_settings = lambda: {'screenshot_folder': '/home/user/shots'}
        saved = {}
        plugin.set_settings = lambda updated: saved.update(updated)
        integration = plugin._automatic_integration
        integration.coordinator = Mock()
        settings_rows = self.feature_namespace(integration)['settings_rows']

        trigger = Mock()
        hotkey, script, folder = Mock(), Mock(), Mock()
        text_state = {'value': ''}
        folder.get_text.side_effect = lambda: text_state['value']
        folder.set_text.side_effect = lambda value: text_state.__setitem__(
            'value', value)
        delete, browse, help_row = Mock(), Mock(), Mock()
        dialog = Mock()
        with patch.object(settings_rows.Adw, 'ComboRow', return_value=trigger), \
             patch.object(settings_rows.Adw, 'EntryRow',
                          side_effect=[hotkey, script, folder]), \
             patch.object(settings_rows.Adw, 'SwitchRow', return_value=delete), \
             patch.object(settings_rows.Adw, 'ActionRow', return_value=help_row), \
             patch.object(settings_rows.Gtk, 'Button', return_value=browse), \
             patch.object(settings_rows.Gtk, 'FileDialog') as file_dialog_cls, \
             patch.object(settings_rows.Gio, 'File') as gio_file_cls:
            file_dialog_cls.new.return_value = dialog
            integration._screenshot_rows()

            browse_clicked = browse.connect.call_args.args[1]
            browse_clicked()

            dialog.set_title.assert_called_once_with('Choose screenshot folder')
            gio_file_cls.new_for_path.assert_called_once_with('/home/user/shots')
            dialog.set_initial_folder.assert_called_once()
            chosen = dialog.select_folder.call_args.args[2]

            dialog.select_folder_finish.return_value = Mock(
                get_path=Mock(return_value='/new/path'))
            chosen(dialog, Mock())

        self.assertEqual(text_state['value'], '/new/path')
        self.assertEqual(saved.get('screenshot_folder'), '/new/path')

    def test_screenshot_folder_browse_ignores_a_failed_or_empty_choice(self):
        module, plugin = self.import_without_automatic_actions()
        plugin.get_settings = lambda: {}
        saved = {}
        plugin.set_settings = lambda updated: saved.update(updated)
        integration = plugin._automatic_integration
        integration.coordinator = Mock()
        settings_rows = self.feature_namespace(integration)['settings_rows']

        trigger = Mock()
        hotkey, script, folder = Mock(), Mock(), Mock()
        text_state = {'value': ''}
        folder.get_text.side_effect = lambda: text_state['value']
        folder.set_text.side_effect = lambda value: text_state.__setitem__(
            'value', value)
        delete, browse, help_row = Mock(), Mock(), Mock()
        dialog = Mock()
        with patch.object(settings_rows.Adw, 'ComboRow', return_value=trigger), \
             patch.object(settings_rows.Adw, 'EntryRow',
                          side_effect=[hotkey, script, folder]), \
             patch.object(settings_rows.Adw, 'SwitchRow', return_value=delete), \
             patch.object(settings_rows.Adw, 'ActionRow', return_value=help_row), \
             patch.object(settings_rows.Gtk, 'Button', return_value=browse), \
             patch.object(settings_rows.Gtk, 'FileDialog') as file_dialog_cls, \
             patch.object(settings_rows.Gio, 'File') as gio_file_cls:
            file_dialog_cls.new.return_value = dialog
            integration._screenshot_rows()
            folder.set_text.reset_mock()

            browse_clicked = browse.connect.call_args.args[1]
            browse_clicked()

            gio_file_cls.new_for_path.assert_not_called()
            chosen = dialog.select_folder.call_args.args[2]

            dialog.select_folder_finish.side_effect = RuntimeError('cancelled')
            chosen(dialog, Mock())

        folder.set_text.assert_not_called()
        self.assertNotIn('screenshot_folder', saved)

    def test_automatic_row_shows_compatibility_error_and_disables_switch(self):
        module, plugin = self.import_without_automatic_actions()
        rows = self.feature_namespace(plugin._automatic_integration)['settings_rows']
        integration = plugin._automatic_integration
        integration.coordinator = Mock(
            enabled=False, compatibility_error='chooser unsupported')
        row = Mock()

        with patch.object(rows.Adw, 'SwitchRow', return_value=row) as switch_row:
            result = integration._automatic_row()

        self.assertIs(result, row)
        self.assertIs(integration.enable_row, row)
        switch_row.assert_called_once_with(
            title='Enable automatic stratagems', subtitle='chooser unsupported')
        row.set_active.assert_called_once_with(False)
        row.set_sensitive.assert_called_once_with(False)
        row.connect.assert_called_once_with(
            'notify::active', integration._automatic_changed)

    def test_automatic_row_defaults_active_and_sensitive_without_error(self):
        module, plugin = self.import_without_automatic_actions()
        rows = self.feature_namespace(plugin._automatic_integration)['settings_rows']
        integration = plugin._automatic_integration
        integration.coordinator = Mock(enabled=True, compatibility_error=None)
        row = Mock()

        with patch.object(rows.Adw, 'SwitchRow', return_value=row) as switch_row:
            integration._automatic_row()

        self.assertIn(
            'Captures images of the game screen',
            switch_row.call_args.kwargs['subtitle'])
        row.set_active.assert_called_once_with(True)
        row.set_sensitive.assert_called_once_with(True)

    def test_workers_row_shows_current_worker_count_and_saves_changes(self):
        module, plugin = self.import_without_automatic_actions()
        rows = self.feature_namespace(plugin._automatic_integration)['settings_rows']
        plugin.get_settings = lambda: {'scan_workers': 5}
        saved = {}
        plugin.set_settings = lambda updated: saved.update(updated)
        integration = plugin._automatic_integration
        integration.coordinator = Mock()
        integration.scan_workers = lambda value: value

        row, spin = Mock(), Mock()
        with patch.object(rows.Adw, 'ActionRow', return_value=row), \
             patch.object(rows.Gtk, 'Adjustment') as adjustment_cls, \
             patch.object(rows.Gtk, 'SpinButton', return_value=spin):
            self.assertIs(integration._workers_row(), row)

        adjustment_cls.assert_called_once_with(
            value=5, lower=1, upper=32, step_increment=1, page_increment=1)
        handler = spin.connect.call_args.args[1]
        handler(Mock(get_value_as_int=Mock(return_value=8)))
        self.assertEqual(saved.get('scan_workers'), 8)
        row.add_suffix.assert_called_once_with(spin)

    def test_companion_uses_upstream_catalog_and_execution_lock(self):
        _, plugin = self.import_without_automatic_actions()
        self.assertEqual(plugin.stratagems, {'Railgun': ['UP']})
        self.assertIs(plugin.input_lock, plugin.upstream_runtime.input_lock)
        self.assertTrue(plugin.upstream_ready)
        self.assertEqual(plugin.upstream_path, str(ROOT))
        self.assertNotIn('net_ty_helldivers_2_companion::Railgun', plugin.action_holders)

    def test_legacy_saved_hud_action_uses_live_page_class(self):
        _, plugin = self.import_without_automatic_actions()
        self.assertIs(plugin.action_holders['net_ty_helldivers_2_companion::ScanSavedHUD'].action_core,
                      plugin.action_holders['net_ty_helldivers_2_companion::AutoStratagems'].action_core)
        for holder in plugin.action_holders.values():
            self.assertEqual(holder.action_support, {'key': 'supported'})

    @staticmethod
    def coordinator_type():
        class Coordinator:
            compatibility_error = None
            temporary_pages = None
            closed = False

            def __init__(self, plugin, state_dir=None):
                self.plugin = plugin

            @property
            def enabled(self):
                return (self.compatibility_error is None
                        and self.plugin.get_settings().get(
                            'automatic_stratagems_enabled', False) is True)

            def enable_temporary_pages(self, page_manager):
                pass

            def disable_compatibility(self, message):
                self.compatibility_error = str(message)

            def settings_changed(self):
                pass

            def screenshot_settings_changed(self):
                pass

            def shutdown(self, timeout=3):
                self.closed = True
                return True

        return Coordinator

    def test_page_opener_and_scanner_have_distinct_chooser_actions(self):
        module, plugin = self.import_without_automatic_actions(
            coordinator_factory=self.coordinator_type())
        opener = plugin.action_holders['net_ty_helldivers_2_companion::AutoStratagems']
        scanner = plugin.action_holders['net_ty_helldivers_2_companion::ScanStratagems']
        self.assertEqual(opener.action_name, 'Automatic Stratagem Page')
        self.assertEqual(scanner.action_name, 'Automatic Stratagem Scanner')
        self.assertEqual(opener.action_base.__name__, 'AutomaticStratagemPage')
        self.assertEqual(scanner.action_base.__name__,
                         'AutomaticStratagemScanner')
        classes = plugin._automatic_integration.action_classes
        self.assertIs(opener.action_base, classes[3])
        self.assertIs(scanner.action_base, classes[0])

    def test_available_integration_defaults_off(self):
        _, plugin = self.import_without_automatic_actions(
            coordinator_factory=self.coordinator_type())

        self.assertFalse(plugin.scan_coordinator.enabled)

    def test_missing_optional_import_preserves_saved_action_holders(self):
        module, plugin = self.import_without_automatic_actions(
            missing_optional='scan_actions')
        automatic_ids = {
            'net_ty_helldivers_2_companion::ScanStratagems',
            'net_ty_helldivers_2_companion::AutoStratagems',
            'net_ty_helldivers_2_companion::AutomaticStratagem',
            'net_ty_helldivers_2_companion::TemporaryScanBack',
        }
        self.assertTrue(automatic_ids.issubset(plugin.action_holders))
        self.assertNotIn('net_ty_helldivers_2_companion::Railgun', plugin.action_holders)
        self.assertNotIn('net_ty_helldivers_2_companion::CustomStratagem', plugin.action_holders)
        self.assertFalse(plugin.scan_coordinator.enabled)
        self.assertTrue(all(plugin.action_holders[action_id].action_base
                            is module.create_integration.__globals__['UnavailableAutomaticAction']
                            for action_id in automatic_ids))

    def test_feature_fallback_registers_all_stable_actions_directly(self):
        module, plugin = self.import_without_automatic_actions(
            missing_optional='scan_actions')
        integration_type = module.create_integration.__globals__[
            'UnavailableAutomaticIntegration']
        for action_id in list(plugin.action_holders):
            if action_id.startswith('net_ty_helldivers_2_companion::'):
                plugin.action_holders.pop(action_id)

        integration_type(plugin, 'scan unavailable').install()

        self.assertEqual(set(plugin.action_holders), {
            'net_ty_helldivers_2_companion::ScanStratagems',
            'net_ty_helldivers_2_companion::AutomaticStratagem',
            'net_ty_helldivers_2_companion::TemporaryScanBack',
            'net_ty_helldivers_2_companion::AutoStratagems',
        })

    def test_each_optional_child_import_failure_preserves_companion_setup(self):
        for dependency in ('scan_actions', 'scan_runner',
                           'visibility', 'capture_source'):
            with self.subTest(dependency=dependency):
                module, plugin = self.import_without_automatic_actions(
                    missing_optional=dependency)
                self.assertNotIn('net_ty_helldivers_2_companion::Railgun',
                              plugin.action_holders)
                self.assertNotIn('net_ty_helldivers_2_companion::CustomStratagem',
                              plugin.action_holders)
                self.assertFalse(plugin.scan_coordinator.enabled)
                self.assertTrue(all(
                    plugin.action_holders[action_id].action_base
                    is module.create_integration.__globals__['UnavailableAutomaticAction']
                    for action_id in (
                        'net_ty_helldivers_2_companion::ScanStratagems',
                        'net_ty_helldivers_2_companion::AutoStratagems',
                        'net_ty_helldivers_2_companion::AutomaticStratagem',
                        'net_ty_helldivers_2_companion::TemporaryScanBack')))

    def test_feature_facade_import_failure_is_surfaced(self):
        with self.assertRaises(ImportError):
            self.import_without_automatic_actions(missing_optional='integration')

    def test_action_registration_failure_is_surfaced(self):
        with self.assertRaisesRegex(RuntimeError, 'holder registration failed'):
            self.import_without_automatic_actions(
                automatic_install_error=RuntimeError('holder registration failed'))

    def feature_namespace(self, integration):
        return type(integration).__init__.__globals__

    def inline_thread(self):
        class InlineThread:
            def __init__(self, target=None, daemon=None, name=None):
                self.target = target

            def start(self):
                self.target()

        return InlineThread

    def prepared_integration(self):
        _, plugin = self.import_without_automatic_actions()
        values = {}
        plugin.get_settings = lambda: dict(values)
        plugin.set_settings = lambda updated: (values.clear(),
                                               values.update(updated))
        integration = plugin._automatic_integration
        integration.coordinator = Mock()
        plugin.scan_coordinator = integration.coordinator
        return plugin, integration, self.feature_namespace(integration)

    def test_enabling_the_feature_prepares_the_scanner_runtime(self):
        plugin, integration, feature = self.prepared_integration()
        row = Mock()
        row.get_active.return_value = True

        ensure = Mock()
        with patch.object(feature['runtime_preparation'],
                          'ensure_scanner_runtime', ensure), \
             patch.dict(feature, {'Thread': self.inline_thread()}):
            integration._automatic_changed(row, None)

        ensure.assert_called_once_with(
            plugin.PATH, {'automatic_stratagems_enabled': True})

    def test_disabling_the_feature_does_not_prepare_the_scanner_runtime(self):
        _, integration, feature = self.prepared_integration()
        row = Mock()
        row.get_active.return_value = False

        ensure = Mock()
        with patch.object(feature['runtime_preparation'],
                          'ensure_scanner_runtime', ensure), \
             patch.dict(feature, {'Thread': self.inline_thread()}):
            integration._automatic_changed(row, None)

        ensure.assert_not_called()

    def test_the_setup_status_reports_the_recorded_failure(self):
        _, integration, feature = self.prepared_integration()
        record = {'schema_version': 1, 'state': 'error', 'profile': 'flatpak',
                  'error': 'Cannot download scanner runtime source',
                  'updated_at': '2026-09-12T00:00:00Z'}

        with patch.object(feature['settings_rows'], 'read_status',
                          lambda root: record):
            text = integration.setup_status_text()

        self.assertIn('Cannot download scanner runtime source', text)

    def test_the_setup_status_reports_a_runtime_that_was_never_prepared(self):
        _, integration, feature = self.prepared_integration()

        with patch.object(feature['settings_rows'], 'read_status',
                          lambda root: None):
            text = integration.setup_status_text()

        self.assertIn('not been prepared', text)

    def test_the_setup_row_prepares_the_scanner_runtime_on_demand(self):
        plugin, integration, feature = self.prepared_integration()
        button = Mock()
        settings_rows = feature['settings_rows']

        ensure = Mock()
        with patch.object(settings_rows.Adw, 'ActionRow', return_value=Mock()), \
             patch.object(settings_rows.Gtk, 'Button', return_value=button), \
             patch.object(settings_rows, 'read_status', lambda root: None):
            integration._setup_row()
        handler = button.connect.call_args.args[1]

        with patch.object(feature['runtime_preparation'],
                          'ensure_scanner_runtime', ensure), \
             patch.dict(feature, {'Thread': self.inline_thread()}):
            handler(button)

        ensure.assert_called_once_with(plugin.PATH, {})

    def test_a_second_preparation_is_ignored_while_one_is_running(self):
        _, integration, feature = self.prepared_integration()
        started = []

        class PendingThread:
            def __init__(self, target=None, daemon=None, name=None):
                self.target = target

            def start(self):
                started.append(self.target)

        with patch.dict(feature, {'Thread': PendingThread}):
            integration.prepare_runtime()
            integration.prepare_runtime()

        self.assertEqual(len(started), 1)

    def built_setup_row(self, record, *, enabled=True, preparing=False):
        """Build the setup row against `record`; return (integration, row, button, feature)."""
        _, integration, feature = self.prepared_integration()
        integration.coordinator.enabled = enabled
        integration.preparing = preparing
        row, button = Mock(), Mock()
        settings_rows = feature['settings_rows']
        with patch.object(settings_rows.Adw, 'ActionRow', return_value=row), \
             patch.object(settings_rows.Gtk, 'Button', return_value=button), \
             patch.object(settings_rows, 'read_status', lambda root: record):
            integration._setup_row()
        return integration, row, button, feature

    @staticmethod
    def status(state, **values):
        return {'schema_version': 1, 'state': state, 'profile': 'native',
                'error': None, 'updated_at': '2026-09-12T00:00:00Z', **values}

    def test_run_setup_is_offered_only_when_the_runtime_needs_action(self):
        cases = {
            'never prepared': (None, True),
            'failed': (self.status('error', error='pip failed'), True),
            'unknown state': (self.status('mystery'), True),
            'not prepared while off': (self.status('disabled'), True),
            'ready': (self.status('ready'), False),
            'installed': (self.status('installed'), False),
        }
        for name, (record, visible) in cases.items():
            with self.subTest(name):
                _, row, button, _ = self.built_setup_row(record)
                button.set_visible.assert_called_with(visible)
                row.add_suffix.assert_called_once_with(button)

    def test_run_setup_is_hidden_while_the_feature_is_switched_off(self):
        for record in (None, self.status('error', error='pip failed')):
            with self.subTest(record=record):
                _, _, button, _ = self.built_setup_row(record, enabled=False)
                button.set_visible.assert_called_with(False)

    def test_run_setup_is_hidden_while_preparation_runs(self):
        _, row, button, _ = self.built_setup_row(None, preparing=True)

        button.set_visible.assert_called_with(False)
        row.set_subtitle.assert_called_with("Preparing the scanner runtime…")

    def test_starting_preparation_hides_run_setup(self):
        integration, row, button, feature = self.built_setup_row(None)

        with patch.dict(feature, {'Thread': Mock()}):
            integration.prepare_runtime()

        button.set_visible.assert_called_with(False)
        row.set_subtitle.assert_called_with("Preparing the scanner runtime…")

    def run_preparation(self, before, after):
        """Prepare from the button with `before` recorded; return the refreshed button."""
        integration, row, button, feature = self.built_setup_row(before)
        settings_rows = feature['settings_rows']
        glib = feature['GLib']
        glib.idle_add.reset_mock()
        with patch.dict(feature, {'Thread': self.inline_thread()}), \
             patch.object(feature['runtime_preparation'],
                          'ensure_scanner_runtime', Mock(return_value=after)):
            integration.prepare_runtime()
        refresh = glib.idle_add.call_args.args[0]
        with patch.object(settings_rows, 'read_status', lambda root: after):
            self.assertFalse(refresh())
        return row, button

    def test_a_successful_preparation_hides_run_setup(self):
        row, button = self.run_preparation(
            self.status('error', error='pip failed'), self.status('installed'))

        button.set_visible.assert_called_with(False)
        self.assertIn('Ready', row.set_subtitle.call_args.args[0])

    def test_a_failed_preparation_shows_run_setup(self):
        row, button = self.run_preparation(
            None, self.status('error', error='pip failed'))

        button.set_visible.assert_called_with(True)
        self.assertIn('pip failed', row.set_subtitle.call_args.args[0])

    def test_switching_the_feature_off_hides_run_setup(self):
        integration, _, button, feature = self.built_setup_row(None)
        integration.settings_controls = [integration.setup_row]
        integration.coordinator.enabled = False
        switch = Mock()
        switch.get_active.return_value = False
        button.set_visible.reset_mock()

        with patch.object(feature['settings_rows'], 'read_status',
                          lambda root: None):
            integration._automatic_changed(switch, None)

        button.set_visible.assert_called_with(False)

    def test_switching_the_feature_on_offers_run_setup_after_a_failure(self):
        integration, _, button, feature = self.built_setup_row(
            None, enabled=False)
        integration.settings_controls = [integration.setup_row]
        integration.coordinator.enabled = True
        switch = Mock()
        switch.get_active.return_value = True
        button.set_visible.reset_mock()
        failed = self.status('error', error='pip failed')

        with patch.dict(feature, {'Thread': self.inline_thread()}), \
             patch.object(feature['runtime_preparation'],
                          'ensure_scanner_runtime', Mock(return_value=failed)):
            integration._automatic_changed(switch, None)
        button.set_visible.assert_called_with(False)
        refresh = feature['GLib'].idle_add.call_args.args[0]
        with patch.object(feature['settings_rows'], 'read_status',
                          lambda root: failed):
            refresh()

        button.set_visible.assert_called_with(True)

    def built_settings(self, record, *, enabled=True):
        """Build every settings row against `record`; return (integration, rows, section, feature)."""
        _, integration, feature = self.prepared_integration()
        integration.coordinator.enabled = enabled
        integration.coordinator.compatibility_error = None
        settings_rows = feature['settings_rows']
        section = Mock()

        def titled(**kwargs):
            return Mock(title=kwargs.get('title'))

        with patch.object(settings_rows.Adw, 'ExpanderRow',
                          return_value=section) as expander, \
             patch.object(settings_rows.Adw, 'SwitchRow', side_effect=titled), \
             patch.object(settings_rows.Adw, 'ActionRow', side_effect=titled), \
             patch.object(settings_rows.Adw, 'ComboRow', side_effect=titled), \
             patch.object(settings_rows.Adw, 'EntryRow', side_effect=titled), \
             patch.object(settings_rows, 'read_status', lambda root: record):
            rows = integration.settings_rows()
        expander.assert_called_once_with(title='Automatic stratagem settings')
        return integration, rows, section, feature

    def refresh_with(self, integration, feature, record):
        with patch.object(feature['settings_rows'], 'read_status',
                          lambda root: record):
            integration.refresh_setup_row()

    def test_only_the_enable_switch_sits_outside_the_settings_section(self):
        _, rows, section, _ = self.built_settings(self.status('installed'))

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].title, 'Enable automatic stratagems')
        self.assertIs(rows[1], section)
        self.assertEqual(
            [call.args[0].title for call in section.add_row.call_args_list],
            ['Scanner setup', 'Scan workers', 'Screenshot capture', 'Trigger',
             'Screenshot keycode', 'Absolute screenshot script path',
             'Screenshot folder (blank: Steam folder)',
             'Delete after successful scan', 'Screenshot setup'])

    def test_the_settings_section_follows_the_feature_switch(self):
        for enabled in (True, False):
            with self.subTest(enabled=enabled):
                integration, _, section, _ = self.built_settings(
                    self.status('installed'), enabled=enabled)
                self.assertEqual(integration.settings_controls, [section])
                section.set_sensitive.assert_called_with(enabled)

    def test_the_section_subtitle_tracks_the_setup_status(self):
        integration, _, section, feature = self.built_settings(
            self.status('installed'))
        self.assertIn('Ready', section.set_subtitle.call_args.args[0])

        with patch.dict(feature, {'Thread': Mock()}):
            integration.prepare_runtime()
        section.set_subtitle.assert_called_with("Preparing the scanner runtime…")

        integration.preparing = False
        self.refresh_with(integration, feature,
                          self.status('error', error='pip failed'))
        self.assertIn('failed', section.set_subtitle.call_args.args[0])

        self.refresh_with(integration, feature, None)
        self.assertIn('not been prepared', section.set_subtitle.call_args.args[0])

    def test_the_section_opens_on_build_when_setup_needs_action(self):
        for record in (None, self.status('error', error='pip failed'),
                       self.status('mystery')):
            with self.subTest(record=record):
                _, _, section, _ = self.built_settings(record)
                section.set_expanded.assert_called_once_with(True)

    def test_the_section_stays_collapsed_when_setup_is_verified(self):
        for state in ('ready', 'installed'):
            with self.subTest(state):
                _, _, section, _ = self.built_settings(self.status(state))
                self.assertNotIn(True, [call.args[0] for call in
                                        section.set_expanded.call_args_list])

    def test_the_section_stays_collapsed_while_the_feature_is_off(self):
        _, _, section, _ = self.built_settings(None, enabled=False)

        section.set_expanded.assert_not_called()

    def test_the_section_opens_after_a_failed_preparation(self):
        integration, _, section, feature = self.built_settings(
            self.status('installed'))
        failed = self.status('error', error='pip failed')
        glib = feature['GLib']
        glib.idle_add.reset_mock()

        with patch.dict(feature, {'Thread': self.inline_thread()}), \
             patch.object(feature['runtime_preparation'],
                          'ensure_scanner_runtime', Mock(return_value=failed)):
            integration.prepare_runtime()
        section.set_expanded.assert_not_called()
        refresh = glib.idle_add.call_args.args[0]
        with patch.object(feature['settings_rows'], 'read_status',
                          lambda root: failed):
            refresh()

        section.set_expanded.assert_called_once_with(True)

    def test_the_section_opens_once_per_change_to_needing_action(self):
        failed = self.status('error', error='pip failed')
        integration, _, section, feature = self.built_settings(failed)

        self.refresh_with(integration, feature, failed)
        self.refresh_with(integration, feature, self.status('installed'))

        section.set_expanded.assert_called_once_with(True)

        self.refresh_with(integration, feature, failed)

        self.assertEqual(section.set_expanded.call_count, 2)
        section.set_expanded.assert_called_with(True)

    def test_unavailable_integration_keeps_disabled_settings_rows(self):
        _, plugin = self.import_without_automatic_actions(
            missing_optional='capture_source')

        integration = plugin._automatic_integration
        adw = type(integration).settings_rows.__globals__['Adw']

        def titled(**kwargs):
            return Mock(title=kwargs.get('title'))

        with patch.object(adw, 'SwitchRow', side_effect=titled), \
             patch.object(adw, 'ActionRow', side_effect=titled):
            rows = integration.settings_rows()

        self.assertEqual(
            [row.title for row in rows],
            ['Enable automatic stratagems', 'Automatic stratagem settings'])
        for row in rows:
            row.set_sensitive.assert_called_with(False)

    def test_settings_area_includes_rows_from_feature_facade(self):
        module, plugin = self.import_without_automatic_actions()
        group = Mock()
        feature_rows = [object(), object(), object()]
        plugin._automatic_integration.settings_rows = Mock(
            return_value=feature_rows)
        with patch.object(module.Adw, 'PreferencesGroup', return_value=group):
            self.assertIs(plugin.get_settings_area(), group)

        self.assertEqual(
            [call.args[0] for call in group.add.call_args_list[-3:]],
            feature_rows)

    def test_facade_shutdown_cancels_scans_releases_pages_and_disconnects_gtk(self):
        _, plugin = self.import_without_automatic_actions()
        integration = plugin._automatic_integration
        integration.coordinator = Mock()
        plugin.scan_coordinator = integration.coordinator
        plugin.scan_coordinator.temporary_pages = Mock()
        chooser = Mock()
        integration.chooser = chooser
        integration.chooser_handler = 42
        integration.shutdown()
        plugin.scan_coordinator.shutdown.assert_called_once_with()
        plugin.scan_coordinator.temporary_pages.unregister_all.assert_called_once_with()
        chooser.disconnect.assert_called_once_with(42)

    def test_facade_shutdown_continues_after_scanner_failure(self):
        _, plugin = self.import_without_automatic_actions()
        integration = plugin._automatic_integration
        integration.coordinator = Mock()
        plugin.scan_coordinator = integration.coordinator
        plugin.scan_coordinator.shutdown.side_effect = RuntimeError('shutdown failed')
        plugin.scan_coordinator.temporary_pages = Mock()
        chooser = Mock()
        integration.chooser = chooser
        integration.chooser_handler = 42

        integration.shutdown()

        plugin.scan_coordinator.temporary_pages.unregister_all.assert_called_once_with()
        chooser.disconnect.assert_called_once_with(42)

    def test_uninstall_delegates_feature_cleanup_before_base_uninstall(self):
        module, plugin = self.import_without_automatic_actions()
        integration = Mock()
        plugin._automatic_integration = integration

        plugin.on_uninstall()

        integration.shutdown.assert_called_once_with(uninstall=True)
        self.assertTrue(plugin.base_uninstalled)


if __name__ == '__main__':
    unittest.main()
