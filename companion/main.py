"""StreamController UI for the saved-HUD companion experiment."""
import asyncio
import json
from pathlib import Path
import subprocess
import threading
from weakref import WeakSet
from datetime import datetime

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, GLib, Gdk
import globals as gl
from src.backend.PluginManager.PluginBase import PluginBase
from src.backend.PluginManager.ActionHolder import ActionHolder
from src.backend.PluginManager.ActionInputSupport import ActionInputSupport
from src.backend.DeckManagement.InputIdentifier import Input
from src.backend.PluginManager.InputBases import KeyAction
from .core import resolve_upstream, CompatibilityError, UPSTREAM_ID
from .dependency import install_upstream, InstallationUnavailable


class ScanSavedHUD(KeyAction):
    def on_ready(self):
        self.plugin_base.scan_buttons.add(self)
        self.show_status()

    def show_status(self):
        top, center, bottom = self.plugin_base.deck_labels
        self.set_top_label(top, font_size=12)
        self.set_center_label(center, font_size=12)
        self.set_bottom_label(bottom, font_size=12)

    def on_remove(self):
        self.plugin_base.scan_buttons.discard(self)

    def on_removed_from_cache(self):
        self.plugin_base.scan_buttons.discard(self)
        super().on_removed_from_cache()

    def on_key_down(self, data=None):
        GLib.idle_add(self.plugin_base.start_scan)


class CompanionPlugin(PluginBase):
    def __init__(self):
        super().__init__()
        self.has_plugin_settings = True
        self.busy = False
        self.installing = False
        self.dependency_checked = False
        self.upstream_ready = False
        self.scan_buttons = WeakSet()
        self.deck_labels = ('HD2', 'Scan HUD', 'Checking')
        self.generate_button = None
        self.export_row = None
        self.copy_button = None
        self.install_button = None
        self.status = None
        self.message = 'Configure a capture and scanner Python, then Retry or Generate page.'
        self.add_action_holder(ActionHolder(plugin_base=self, action_base=ScanSavedHUD,
                                           action_id_suffix='ScanSavedHUD', action_name='Scan saved HUD',
                                           action_support={Input.Key: ActionInputSupport.SUPPORTED}))
        self.register()
        if gl.app is None:
            gl.app_loading_finished_tasks.append(self.ensure_dependency)
        else:
            GLib.idle_add(self.ensure_dependency)

    def set_status(self, message, labels=None):
        self.message = message
        if labels is not None:
            self.deck_labels = labels
        if self.status is not None:
            self.status.set_subtitle(message)
        self.refresh_controls()
        for action in list(self.scan_buttons):
            action.show_status()

    def refresh_controls(self):
        present = (UPSTREAM_ID in PluginBase.disabled_plugins or
                   gl.plugin_manager.get_plugin_by_id(UPSTREAM_ID, include_disabled=False) is not None or
                   (Path(gl.PLUGIN_DIR) / UPSTREAM_ID).exists())
        if self.install_button is not None:
            label = ('Installing…' if self.installing else 'Installed' if self.upstream_ready
                     else 'Repair in Store' if present else 'Install HELLDIVERS 2')
            self.install_button.set_label(label)
            self.install_button.set_sensitive(not (self.installing or self.busy or present or self.upstream_ready))
        if self.generate_button is not None:
            self.generate_button.set_label('Scanning…' if self.busy else 'Generate new page')
            self.generate_button.set_sensitive(self.upstream_ready and not self.busy and not self.installing)
        if self.export_row is not None:
            path = self.get_settings().get('last_export', '')
            self.export_row.set_subtitle(path or 'No page generated yet')
            self.copy_button.set_sensitive(bool(path))

    def notify(self, title, message):
        notify = getattr(gl.app, 'send_notification', None)
        if callable(notify):
            try:
                notify('dialog-information-symbolic', title, message)
            except Exception:
                pass  # The deck and settings remain usable with notifications disabled.

    def copy_export(self, *_):
        path = self.get_settings().get('last_export', '')
        if path:
            Gdk.Display.get_default().get_clipboard().set(path)

    def ensure_dependency(self):
        if self.dependency_checked:
            return False
        self.dependency_checked = True
        # Run after plugin discovery, never recursively inside PluginBase construction.
        if UPSTREAM_ID not in PluginBase.disabled_plugins and gl.plugin_manager.get_plugin_by_id(UPSTREAM_ID, include_disabled=False) is None and not (Path(gl.PLUGIN_DIR) / UPSTREAM_ID).exists():
            self.install_dependency()
        else:
            self.retry()
        return False

    def notify_missing(self):
        notify = getattr(gl.app, 'send_missing_plugin_notification', None)
        if callable(notify):
            try:
                notify(UPSTREAM_ID)
            except Exception:
                pass  # Settings and the project link remain available without notifications.

    def install_dependency(self, *_):
        if self.installing or self.busy:
            return False
        existing = gl.plugin_manager.get_plugin_by_id(UPSTREAM_ID, include_disabled=False)
        if existing is not None or UPSTREAM_ID in PluginBase.disabled_plugins:
            self.retry()
            return False
        if (Path(gl.PLUGIN_DIR) / UPSTREAM_ID).exists():
            self.upstream_ready = False
            self.set_status('HELLDIVERS 2 files exist but the plugin could not load. Restart StreamController; if it still fails, repair or update it in the Store, then Retry. Existing files were preserved.', ('HD2', 'Repair', 'See setup'))
            return False
        self.installing = True
        if self.install_button is not None:
            self.install_button.set_sensitive(False)
        self.upstream_ready = False
        self.set_status('Installing HELLDIVERS 2 from the Store. Scanning is unavailable until installation finishes.', ('HD2', 'Installing', 'Please wait'))
        self.notify('Installing HELLDIVERS 2', 'The companion is installing its required plugin. Progress and results appear in Companion settings.')
        def worker():
            fallback = False
            try:
                asyncio.run(install_upstream(gl.store_backend, gl.plugin_manager))
                error = None
            except InstallationUnavailable as failure:
                error, fallback = str(failure), True
            except Exception as failure:
                error = str(failure)
            GLib.idle_add(self.finish_install, error, fallback)
        threading.Thread(target=worker, daemon=True).start()
        return False

    def finish_install(self, error, fallback=False):
        self.installing = False
        if self.install_button is not None:
            self.install_button.set_sensitive(True)
        if error is None:
            self.retry()
            self.notify('HELLDIVERS 2 installed' if self.upstream_ready else 'HELLDIVERS 2 setup needs attention', self.message)
        else:
            self.upstream_ready = False
            self.set_status(error, ('HD2', 'Setup error', 'See setup'))
            if fallback:
                self.notify_missing()
            else:
                notify = getattr(gl.app, 'send_notification', None)
                if callable(notify):
                    try:
                        notify('dialog-warning-symbolic', 'HELLDIVERS 2 setup needs attention', error + ' Open Companion settings for recovery options.')
                    except Exception:
                        pass
        return False

    def retry(self, *_, preserve_status=False):
        if self.installing or self.busy:
            return False
        if UPSTREAM_ID in PluginBase.disabled_plugins:
            self.upstream_ready = False
            self.set_status('HELLDIVERS 2 is disabled or incompatible with StreamController. Update it and StreamController in the Store, restart, then Retry.', ('HD2', 'Repair', 'See setup'))
            return False
        try:
            plugin, entries = resolve_upstream(gl.plugin_manager)
            self.upstream_ready = True
            if not preserve_status:
                self.set_status(f'Ready: HELLDIVERS 2 {plugin.plugin_version}, {len(entries)} stratagems. Generate a page, then import its JSON through Pages.', ('HD2', 'Scan HUD', 'Ready'))
            else:
                self.refresh_controls()
        except CompatibilityError as error:
            self.upstream_ready = False
            self.set_status(str(error), ('HD2', 'Setup', 'See setup'))

    def get_settings_area(self):
        group = Adw.PreferencesGroup(title='Saved HUD companion (experiment)')
        self.status = Adw.ActionRow(title='Status', subtitle=self.message)
        group.add(self.status)
        settings = self.get_settings()
        defaults = {'capture': str(Path(self.PATH) / 'fixtures/hud.jpg'),
                    'python': str(Path(self.PATH) / '.venv/bin/python')}
        for key, title in [('capture', 'Saved mission HUD capture'), ('python', 'Scanner Python executable')]:
            row = Adw.EntryRow(title=title)
            row.set_text(settings.get(key, defaults[key]))
            row.connect('changed', self.save_entry, key)
            group.add(row)
        for title, callback in [('Install HELLDIVERS 2', self.install_dependency), ('Retry upstream check', self.retry), ('Generate new page', self.start_scan)]:
            row = Adw.ActionRow(title=title)
            control = Gtk.Button(label=title, valign=Gtk.Align.CENTER)
            if callback == self.install_dependency:
                self.install_button = control
                control.set_sensitive(not self.installing)
            if callback == self.start_scan:
                self.generate_button = control
            control.connect('clicked', callback)
            row.add_suffix(control)
            group.add(row)
        self.export_row = Adw.ActionRow(title='Latest generated page')
        self.copy_button = Gtk.Button(label='Copy path', valign=Gtk.Align.CENTER)
        self.copy_button.connect('clicked', self.copy_export)
        self.export_row.add_suffix(self.copy_button)
        group.add(self.export_row)
        link_row = Adw.ActionRow(title='HELLDIVERS 2 dependency')
        link_row.add_suffix(Gtk.LinkButton(uri='https://github.com/jslay88/streamcontroller_helldivers_2', label='Open project', valign=Gtk.Align.CENTER))
        group.add(link_row)
        group.add(Adw.ActionRow(title='Scanner setup', subtitle='The Store prepares the scanner during install/update. If setup failed, reinstall this companion from the Store. No dependencies are installed during scans.'))
        self.retry(preserve_status=True)
        self.refresh_controls()
        return group

    def save_entry(self, row, key):
        settings = self.get_settings()
        settings[key] = row.get_text()
        self.set_settings(settings)

    def start_scan(self, *_):
        if self.busy or self.installing:
            return False
        try:
            if UPSTREAM_ID in PluginBase.disabled_plugins:
                raise CompatibilityError('HELLDIVERS 2 is disabled. Update it in the Store and restart StreamController.')
            plugin, _ = resolve_upstream(gl.plugin_manager)
            self.upstream_ready = True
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
            self.retry(preserve_status=True)
            self.set_status(str(error), ('HD2', 'Scan error', 'See setup'))
            self.notify('HUD scan could not start', str(error))
            return False
        self.busy = True
        self.set_status('Scanning saved HUD. The exported page path will appear here when finished.', ('HD2', 'Scanning', 'Please wait'))
        def worker():
            report = None
            try:
                result = subprocess.run(command, capture_output=True, text=True, timeout=120)
                if result.returncode:
                    message = 'Scanner failed. If setup is incomplete, reinstall the companion from the Store. ' + (result.stderr[-1600:] or 'Check the capture and retry.')
                else:
                    report = json.loads(result.stdout)
                    if not isinstance(report, dict) or not isinstance(report.get('ids'), list) or not isinstance(report.get('unknown_rows'), int) or not output.is_file():
                        raise ValueError('Scanner returned an invalid result or no page file')
                    message = f"Generated {len(report['ids'])} buttons ({report['unknown_rows']} unknown rows omitted). Import JSON in Pages: {output}"
            except (OSError, ValueError, subprocess.TimeoutExpired) as error:
                report = None
                message = f'Scanner failed: {error}. Check setup and retry.'
            GLib.idle_add(self.finish_scan, message, output if report is not None else None, len(report['ids']) if report is not None else 0)
        threading.Thread(target=worker, daemon=True).start()
        return False

    def finish_scan(self, message, output=None, count=0):
        self.busy = False
        if output is not None:
            settings = self.get_settings()
            settings['last_export'] = str(output)
            self.set_settings(settings)
            self.set_status(message, ('HD2', f'{count} buttons', 'Page saved'))
            self.notify('HUD page generated', message)
        else:
            self.set_status(message, ('HD2', 'Scan failed', 'See setup'))
            self.notify('HUD scan failed', message)
        return False
