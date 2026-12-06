"""Exercise real StreamController registration and GTK without discovering devices.

Run inside its Flatpak with --nodevice=all and a separate --data directory.
No Store calls, capture, key execution, or application startup occurs here.
"""
import importlib
import os
from pathlib import Path
import sys
from types import SimpleNamespace

source = Path(os.environ.get('SC_SOURCE', '/app/bin/StreamController'))
sys.path.insert(0, str(source))
os.chdir(source)
import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, Gdk
Adw.init()
assert Gdk.Display.get_default() is not None, 'A display connection is required'
import globals as gl
from src.Signals.SignalManager import SignalManager
from src.Signals import Signals
from src.backend.SettingsManager import SettingsManager
from src.backend.PageManagement.PageManagerBackend import PageManagerBackend
from src.backend.PluginManager.PluginManager import PluginManager
from src.backend.PluginManager.PluginBase import PluginBase
from src.backend.PluginManager.ActionInputSupport import ActionInputSupport
from src.backend.DeckManagement.InputIdentifier import Input

gl.settings_manager = SettingsManager()
gl.signal_manager = SignalManager()
gl.page_manager = PageManagerBackend(gl.settings_manager)
gl.deck_manager = SimpleNamespace(deck_controller=[])
gl.plugin_manager = PluginManager()
gl.plugin_manager.load_plugins()
gl.plugin_manager.generate_action_index()
plugin_id = 'net_ty_helldivers_2_companion'
upstream_id = 'net_jslay_helldivers_2'
plugin = gl.plugin_manager.get_plugin_by_id(plugin_id, include_disabled=False)
assert plugin is not None, list(PluginBase.plugins)
integration = plugin._automatic_integration
assert type(integration).__name__ == 'AutomaticIntegration', type(integration).__name__
assert integration.coordinator.compatibility_error is None, integration.coordinator.compatibility_error
assert integration.coordinator.temporary_pages is not None
assert integration.page_callback in gl.signal_manager.connected_signals[Signals.ChangePage]
assert integration.quit_callback in gl.signal_manager.connected_signals[Signals.AppQuit]
assert not integration.coordinator.enabled, 'Fresh settings must leave scanning disabled'
plugin.retry()
assert plugin.upstream_ready, plugin.message
assert plugin.upstream_path
upstream = plugin.upstream_runtime.upstream
for holder in upstream.action_holders.values():
    action_class = holder.action_core
    if hasattr(action_class, 'on_key_down') and action_class.__module__ == f'plugins.{upstream_id}.main':
        assert action_class.on_key_down.__module__ == f'plugins.{upstream_id}.main'
assert upstream._refresh_all_actions.__self__ is upstream
print('PASS upstream action and display methods remain native')
area = plugin.get_settings_area()
assert isinstance(area, Adw.PreferencesGroup)
assert integration.enable_row is not None and integration.settings_section is not None
assert not integration.settings_section.get_sensitive()
specs = importlib.import_module(f'plugins.{plugin_id}.automatic_stratagems.integration').ACTION_SPECS
for suffix, _, icon in specs.values():
    holder = gl.plugin_manager.get_action_holder_from_id(f'{plugin_id}::{suffix}')
    assert holder.plugin_base is plugin
    assert holder.action_support[Input.Key] == ActionInputSupport.SUPPORTED
    root = plugin.upstream_path if icon.startswith('assets/') else plugin.PATH
    assert (Path(root) / icon).is_file(), (root, icon)
legacy = gl.plugin_manager.get_action_holder_from_id(f'{plugin_id}::ScanSavedHUD')
page = gl.plugin_manager.get_action_holder_from_id(f'{plugin_id}::AutoStratagems')
assert legacy.action_core is page.action_core
assert legacy.action_support[Input.Key] == ActionInputSupport.SUPPORTED
print('PASS real registration: four actions, legacy alias, key support, artwork, lifecycle hooks, default-off settings')

# Exercise actual GTK visibility rows against the supported chooser contract.
rows = []
for suffix in [spec[0] for spec in specs.values()] + ['ScanSavedHUD']:
    row = Adw.ActionRow(title=suffix)
    row.action_holder = gl.plugin_manager.get_action_holder_from_id(f'{plugin_id}::{suffix}')
    rows.append(row)
chooser = SimpleNamespace(plugin_group=SimpleNamespace(expander=[SimpleNamespace(get_rows=lambda: rows)]))
visibility = importlib.import_module(f'plugins.{plugin_id}.automatic_stratagems.visibility')
for enabled in (False, True):
    visibility.update_visibility(chooser, enabled)
    for row in rows:
        public = row.action_holder.action_id in visibility.PUBLIC_ACTION_IDS
        assert row.get_visible() == (enabled and public)
print('PASS GTK chooser rows: public actions follow switch; Back and legacy remain hidden')

catalog = dict(plugin.stratagems)
saved = PluginBase.plugins.pop(upstream_id)
try:
    plugin.retry()
    assert not plugin.upstream_ready
    assert 'missing or could not load' in plugin.message, plugin.message
    assert plugin.stratagems == catalog
    assert integration.coordinator.compatibility_error is None
finally:
    PluginBase.plugins[upstream_id] = saved
plugin.retry()
assert plugin.upstream_ready, plugin.message
assert plugin.stratagems == catalog
assert integration.coordinator.compatibility_error is None
print('PASS missing dependency and Retry: recoverable, catalog retained, feature remains available')
# Validate the starter with StreamController's actual bundle importer.
import tempfile
from src.backend.PageManagement import PageBundle
core = importlib.import_module(f'plugins.{plugin_id}.core')
with tempfile.TemporaryDirectory(dir=gl.DATA_PATH) as directory:
    bundle = Path(directory) / 'starter.scpage'
    core.write_starter(bundle)
    manifest = PageBundle.read_manifest(str(bundle))
    assert PageBundle.get_missing_requirements(manifest) == []
    pages = PageBundle.load_bundle(str(bundle))
    for key in pages['HD2 Companion Starter']['keys'].values():
        action_id = key['states']['0']['actions'][0]['id']
        assert gl.plugin_manager.get_action_holder_from_id(action_id) is not None
print('PASS real starter bundle import and both action namespaces')

if os.environ.get('HD2_SMOKE_KEEP_LOADED') != '1':
    integration.shutdown()
    plugin.upstream_runtime.close()
    print('PASS shutdown; no input or live capture attempted')
