"""Real GTK controls and scan callback; deck-label and notification probes, no key input."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name('smoke.py')))
import globals as gl
import time
from gi.repository import GLib
from src.backend.PluginManager.ActionInputSupport import ActionInputSupport
from src.backend.DeckManagement.InputIdentifier import Input

plugin = gl.plugin_manager.get_plugin_by_id('net_ty_helldivers_2_companion', include_disabled=False)
module = __import__('plugins.net_ty_helldivers_2_companion.main', fromlist=['ScanSavedHUD'])
plugin.get_settings_area()
plugin.retry()
assert plugin.install_button.get_label() == 'Installed'
assert not plugin.install_button.get_sensitive()
holder = plugin.action_holders['net_ty_helldivers_2_companion::ScanSavedHUD']
assert holder.action_support[Input.Key] == ActionInputSupport.SUPPORTED

class KeyProbe:
    on_ready = module.ScanSavedHUD.on_ready
    on_key_down = module.ScanSavedHUD.on_key_down
    on_remove = module.ScanSavedHUD.on_remove
    show_status = module.ScanSavedHUD.show_status
    def __init__(self):
        self.plugin_base = plugin
        self.labels = {}
    def set_top_label(self, text, **kwargs): self.labels['top'] = text
    def set_center_label(self, text, **kwargs): self.labels['center'] = text
    def set_bottom_label(self, text, **kwargs): self.labels['bottom'] = text

key = KeyProbe()
key.on_ready()
assert key.labels == {'top':'HD2', 'center':'Scan HUD', 'bottom':'Ready'}
notifications = []
plugin.notify = lambda title, body: notifications.append((title, body))
settings = plugin.get_settings()
saved_settings = dict(settings)
settings['capture'] = '/missing-hud-test.png'
plugin.set_settings(settings)
key.on_key_down()
while GLib.MainContext.default().pending(): GLib.MainContext.default().iteration(False)
assert key.labels['bottom'] == 'See setup'
assert 'Capture missing' in plugin.message
assert notifications[-1][0] == 'HUD scan could not start'
previous = plugin.message
plugin.get_settings_area()
assert plugin.message == previous
assert key.labels['bottom'] == 'See setup'
print('PASS installed/disabled Install control, supported key, visible scan error, retained error after reopening settings')
settings['capture'] = str(Path(plugin.PATH) / 'fixtures/hud.jpg')
settings['python'] = str(Path(plugin.PATH) / '.venv/bin/python')
plugin.set_settings(settings)
key.on_key_down()
# Dispatch the action and inspect its immediate progress before the worker completes.
GLib.MainContext.default().iteration(False)
assert plugin.busy and key.labels['center'] == 'Scanning'
assert not plugin.generate_button.get_sensitive()
deadline = time.monotonic() + 130
while plugin.busy and time.monotonic() < deadline:
    while GLib.MainContext.default().pending(): GLib.MainContext.default().iteration(False)
    time.sleep(.02)
assert not plugin.busy and key.labels['bottom'] == 'Page saved', plugin.message
assert key.labels['center'] == '6 buttons'
path = plugin.get_settings()['last_export']
assert Path(path).is_file()
assert plugin.export_row.get_subtitle() == path
assert plugin.copy_button.get_sensitive()
assert notifications[-1][0] == 'HUD page generated'
previous = plugin.message
plugin.get_settings_area()
assert plugin.message == previous
assert plugin.export_row.get_subtitle() == path
key.on_remove()
assert key not in plugin.scan_buttons
saved_settings['last_export'] = path
plugin.set_settings(saved_settings)
print('PASS action press -> scanning state -> real scanner -> saved page labels, completion notification, persistent export path')
