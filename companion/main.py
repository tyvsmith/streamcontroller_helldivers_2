"""StreamController UI for the saved-HUD companion experiment."""
import json
from pathlib import Path
import subprocess
import threading
from datetime import datetime

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, GLib
import globals as gl
from src.backend.PluginManager.PluginBase import PluginBase
from src.backend.PluginManager.ActionHolder import ActionHolder
from src.backend.PluginManager.InputBases import KeyAction
from .core import resolve_upstream, CompatibilityError


class ScanSavedHUD(KeyAction):
    def on_ready(self):
        self.set_center_label('Scan saved HUD')
        self.set_bottom_label('Plugin settings')

    def on_key_down(self, data=None):
        GLib.idle_add(self.plugin_base.start_scan)


class CompanionPlugin(PluginBase):
    def __init__(self):
        super().__init__()
        self.has_plugin_settings = True
        self.busy = False
        self.status = None
        self.message = 'Configure a capture and scanner Python, then Retry or Generate page.'
        self.add_action_holder(ActionHolder(plugin_base=self, action_base=ScanSavedHUD,
                                           action_id_suffix='ScanSavedHUD', action_name='Scan saved HUD'))
        self.register()

    def set_status(self, message):
        self.message = message
        if self.status is not None:
            self.status.set_subtitle(message)

    def retry(self, *_):
        try:
            plugin, entries = resolve_upstream(gl.plugin_manager)
            self.set_status(f'Ready: HELLDIVERS 2 {plugin.plugin_version}, {len(entries)} stratagems. Generate a page, then import its JSON through Pages.')
        except CompatibilityError as error:
            self.set_status(str(error))

    def get_settings_area(self):
        group = Adw.PreferencesGroup(title='Saved HUD companion (experiment)')
        self.status = Adw.ActionRow(title='Upstream status', subtitle=self.message)
        group.add(self.status)
        settings = self.get_settings()
        defaults = {'capture': str(Path(self.PATH) / 'fixtures/hud.jpg'),
                    'python': str(Path(self.PATH) / '.venv/bin/python')}
        for key, title in [('capture', 'Saved mission HUD capture'), ('python', 'Scanner Python executable')]:
            row = Adw.EntryRow(title=title)
            row.set_text(settings.get(key, defaults[key]))
            row.connect('changed', self.save_entry, key)
            group.add(row)
        for title, callback in [('Retry upstream check', self.retry), ('Generate new page', self.start_scan)]:
            row = Adw.ActionRow(title=title)
            control = Gtk.Button(label=title, valign=Gtk.Align.CENTER)
            control.connect('clicked', callback)
            row.add_suffix(control)
            group.add(row)
        group.add(Adw.ActionRow(title='Scanner setup', subtitle='Create .venv in this companion folder and install scanner-requirements.txt before scanning. No dependencies are installed during scans.'))
        self.retry()
        return group

    def save_entry(self, row, key):
        settings = self.get_settings()
        settings[key] = row.get_text()
        self.set_settings(settings)

    def start_scan(self, *_):
        if self.busy:
            return False
        try:
            plugin, _ = resolve_upstream(gl.plugin_manager)
            settings = self.get_settings()
            python = Path(settings.get('python', str(Path(self.PATH) / '.venv/bin/python')))
            capture = Path(settings.get('capture', str(Path(self.PATH) / 'fixtures/hud.jpg')))
            if not python.is_file():
                raise CompatibilityError('Scanner Python missing. Create the companion .venv using scanner-requirements.txt, or set an existing scanner Python executable above, then retry.')
            if not capture.is_file():
                raise CompatibilityError('Capture missing. Set a readable saved mission HUD capture above, then retry.')
            output_dir = Path(gl.DATA_PATH) / 'companion-exports'
            output_dir.mkdir(parents=True, exist_ok=True)
            output = output_dir / f'HD2 Scan {datetime.now():%Y%m%d-%H%M%S-%f}.json'
            command = [str(python), str(Path(self.PATH) / 'scan.py'), '--upstream', plugin.PATH,
                       '--capture', str(capture), '--output', str(output)]
        except (CompatibilityError, OSError) as error:
            self.set_status(str(error))
            return False
        self.busy = True
        self.set_status('Scanning saved HUD…')
        def worker():
            try:
                result = subprocess.run(command, capture_output=True, text=True, timeout=120)
                if result.returncode:
                    message = result.stderr[-2000:] or 'Scanner failed. Check the scanner environment and retry.'
                else:
                    report = json.loads(result.stdout)
                    message = f"Generated {len(report['ids'])} buttons ({report['unknown_rows']} unknown rows omitted). Import JSON in Pages: {output}"
            except (OSError, ValueError, subprocess.TimeoutExpired) as error:
                message = f'Scanner failed: {error}. Check setup and retry.'
            GLib.idle_add(self.finish_scan, message)
        threading.Thread(target=worker, daemon=True).start()
        return False

    def finish_scan(self, message):
        self.busy = False
        self.set_status(message)
        return False
