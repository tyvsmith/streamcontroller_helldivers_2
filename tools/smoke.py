"""Run inside StreamController's Python environment with --data DIR --devel.

Set SC_SOURCE to a StreamController checkout, or use the installed Flatpak source.
Does not start the application, discover decks, send keys, or contact the Store.
"""
import os
import json
import tempfile
import time
from pathlib import Path
import sys

source = Path(os.environ.get('SC_SOURCE', '/app/bin/StreamController'))
sys.path.insert(0, str(source))
os.chdir(source)
import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk
Gtk.init()
from gi.repository import Gdk
assert Gdk.Display.get_default() is not None, "GTK smoke test requires a display connection"
import globals as gl
from src.backend.SettingsManager import SettingsManager
from src.backend.PluginManager.PluginManager import PluginManager
from src.backend.PluginManager.PluginBase import PluginBase

gl.settings_manager = SettingsManager()
gl.plugin_manager = PluginManager()
gl.plugin_manager.load_plugins()
gl.plugin_manager.generate_action_index()
upstream_id = 'net_jslay_helldivers_2'
companion_id = 'net_ty_helldivers_2_companion'
upstream = gl.plugin_manager.get_plugin_by_id(upstream_id, include_disabled=False)
companion = gl.plugin_manager.get_plugin_by_id(companion_id, include_disabled=False)
assert upstream is not None and companion is not None, list(PluginBase.plugins)
core = __import__(f'plugins.{companion_id}.core', fromlist=['resolve_upstream'])
plugin, entries = core.resolve_upstream(gl.plugin_manager)
page = json.loads((Path(gl.DATA_PATH) / 'recognized.json').read_text())
assert len(page['keys']) == 6
for key in page['keys'].values():
    action_id = key['states']['0']['actions'][0]['id']
    holder = gl.plugin_manager.get_action_holder_from_id(action_id)
    assert holder.plugin_base is upstream
    action_class = getattr(holder, 'action_core', None) or holder.action_base
    assert action_class.__name__ == 'StratagemButton'
print(f'PASS real StreamController {gl.app_version}: two plugins loaded; generated IDs resolve to upstream StratagemButton')
companion.get_settings_area()
companion.retry()
assert companion.message.startswith('Ready:'), companion.message
saved = PluginBase.plugins.pop(upstream_id)
companion.retry()
assert 'missing or could not load' in companion.message, companion.message
PluginBase.plugins[upstream_id] = saved
companion.retry()
assert companion.message.startswith('Ready:'), companion.message
print('PASS real GTK settings: missing upstream, retry, recovery')
# Import uses StreamController code, without Store downloads or page persistence.
try:
    from src.backend.PageManagement import PageBundle
except ImportError:
    print('NOT AVAILABLE: .scpage importer in this StreamController revision')
else:
    bundle_dir = tempfile.TemporaryDirectory(dir=gl.DATA_PATH)
    bundle = Path(bundle_dir.name) / 'starter.scpage'
    core.write_starter(bundle)
    manifest = PageBundle.read_manifest(str(bundle))
    assert PageBundle.get_missing_requirements(manifest) == []
    saved = PluginBase.plugins.pop(upstream_id)
    assert [item.id for item in PageBundle.get_missing_requirements(manifest)] == [upstream_id]
    PluginBase.plugins[upstream_id] = saved
    pages = PageBundle.load_bundle(str(bundle))
    assert len(pages['HD2 Companion Starter']['keys']) == 2
    print('PASS real .scpage importer: both IDs, missing requirement, page import')

if os.environ.get('HD2_SMOKE_SCAN') == '1':
    from gi.repository import GLib
    companion.start_scan()
    deadline = time.monotonic() + 130
    while companion.busy and time.monotonic() < deadline:
        while GLib.MainContext.default().pending():
            GLib.MainContext.default().iteration(False)
        time.sleep(0.02)
    assert not companion.busy and companion.message.startswith('Generated 6 buttons'), companion.message
    print('PASS real GTK callback -> scanner subprocess -> six-button page export')

if os.environ.get('HD2_SMOKE_WINDOW') == '1':
    from gi.repository import GLib
    loop = GLib.MainLoop()
    window = Gtk.Window(title='HELLDIVERS 2 companion sandbox')
    window.set_default_size(760, 540)
    area = companion.get_settings_area()
    for side in ('top', 'bottom', 'start', 'end'):
        getattr(area, f'set_margin_{side}')(24)
    window.set_child(area)
    window.connect('close-request', lambda *_: loop.quit())
    window.present()
    loop.run()
