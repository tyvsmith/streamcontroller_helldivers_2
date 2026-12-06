"""Exercise dependency UI with real GTK/PluginManager and a controlled Store double.

Run after tools/smoke.py setup, with the same --data and --devel arguments.
"""
import os
import runpy
from pathlib import Path
os.environ['HD2_SMOKE_KEEP_LOADED'] = '1'
runpy.run_path(str(Path(__file__).with_name('full-smoke.py')))
import globals as gl
import time
from types import SimpleNamespace
from gi.repository import GLib
from src.backend.PluginManager.PluginBase import PluginBase

plugin_id = 'net_jslay_helldivers_2'
companion = gl.plugin_manager.get_plugin_by_id('net_ty_helldivers_2_companion')
saved = PluginBase.plugins.pop(plugin_id)
upstream_dir = Path(gl.PLUGIN_DIR) / plugin_id
hidden = upstream_dir.with_name('upstream-preserved')
upstream_dir.rename(hidden)
notifications = []
messages = []
gl.app = SimpleNamespace(send_missing_plugin_notification=notifications.append,
                         send_notification=lambda *args: messages.append(args))

def wait():
    deadline = time.monotonic() + 10
    while companion.installing and time.monotonic() < deadline:
        while GLib.MainContext.default().pending():
            GLib.MainContext.default().iteration(False)
        time.sleep(.01)
    assert not companion.installing, 'install did not finish'

class Store:
    calls = 0
    async def get_plugin_for_id(self, requested):
        assert requested == plugin_id
        return object()
    async def install_plugin(self, data):
        self.calls += 1
        hidden.rename(upstream_dir)
        PluginBase.plugins[plugin_id] = saved
        gl.plugin_manager.generate_action_index()
        return None

gl.store_backend = Store()
companion.install_dependency()
assert companion.install_button.get_label() == 'Installing…'
assert not companion.install_button.get_sensitive()
companion.install_dependency()
wait()
assert gl.store_backend.calls == 1
assert companion.message.startswith('Ready:'), companion.message
assert not companion.install_button.get_sensitive()
assert companion.install_button.get_label() == 'Installed'
assert any(message[1] == 'Installing HELLDIVERS 2' for message in messages)
assert any(message[1] == 'HELLDIVERS 2 installed' for message in messages)
print('PASS GTK direct install: duplicate guarded, None return accepted only after registry validation')
PluginBase.plugins.pop(plugin_id)
upstream_dir.rename(hidden)
gl.store_backend = None
companion.install_dependency()
wait()
assert notifications == [plugin_id]
assert 'Direct installation is unavailable' in companion.message
print('PASS GTK native notification fallback')
PluginBase.disabled_plugins[plugin_id] = saved
companion.install_dependency()
assert not companion.installing and 'disabled or incompatible' in companion.message
PluginBase.disabled_plugins.pop(plugin_id)
PluginBase.plugins[plugin_id] = saved
companion.retry()
print('PASS GTK disabled upstream is not reinstalled')

hidden.rename(upstream_dir)
PluginBase.plugins.pop(plugin_id)
companion.install_dependency()
assert not companion.installing and 'Existing files were preserved' in companion.message
PluginBase.plugins[plugin_id] = saved
print('PASS failed-load upstream files preserved')
