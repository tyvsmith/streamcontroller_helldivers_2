"""Automatic stratagem companion using the installed HELLDIVERS 2 plugin."""
import asyncio
from pathlib import Path
import threading

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, GLib
import globals as gl
from src.backend.PluginManager.PluginBase import PluginBase
from src.backend.PluginManager.ActionHolder import ActionHolder
from src.backend.PluginManager.ActionInputSupport import ActionInputSupport
from src.backend.DeckManagement.InputIdentifier import Input
from .core import resolve_upstream, CompatibilityError, UPSTREAM_ID
from .dependency import install_upstream, InstallationUnavailable
from .upstream_runtime import UpstreamRuntime
from .automatic_stratagems.integration import create_integration


class CompanionPlugin(PluginBase):
    def __init__(self):
        super().__init__()
        self.has_plugin_settings = True
        self.busy = False
        self.installing = False
        self.dependency_checked = False
        self.upstream_ready = False
        self.install_button = None
        self.status = None
        self.message = 'Checking the required HELLDIVERS 2 plugin.'
        self.upstream_runtime = UpstreamRuntime(on_display_changed=self.refresh_actions)
        self._catalog = {}
        self.refresh_upstream()
        self._automatic_integration = create_integration(self)
        self._automatic_integration.install()
        # Existing prototype buttons become live page buttons on upgrade.
        page_holder = self.action_holders.get(self.get_plugin_id() + '::AutoStratagems')
        if page_holder is not None:
            self.add_action_holder(ActionHolder(
                plugin_base=self, action_base=page_holder.action_core,
                action_id_suffix='ScanSavedHUD', action_name='Automatic Stratagem Page (legacy)',
                action_support={Input.Key: ActionInputSupport.SUPPORTED}))
        self.register()
        self._automatic_integration.schedule_visibility()
        if gl.app is None:
            gl.app_loading_finished_tasks.append(self.ensure_dependency)
        else:
            GLib.idle_add(self.ensure_dependency)

    def refresh_actions(self):
        coordinator = getattr(self, 'scan_coordinator', None)
        if coordinator is not None:
            for action in coordinator._attached_actions():
                action.displayed = None
                if action.get_is_present():
                    action.show()

    @property
    def input_lock(self):
        return self.upstream_runtime.input_lock

    @property
    def upstream_path(self):
        upstream = self.upstream_runtime.upstream
        return upstream.PATH if upstream is not None else ''

    @property
    def stratagems(self):
        return self._catalog

    @property
    def lm(self):
        upstream = self.upstream_runtime.upstream
        return upstream.lm if upstream is not None else self.locale_manager

    def get_show_labels(self):
        upstream = self.upstream_runtime.upstream
        return upstream.get_show_labels() if upstream is not None else True

    def set_status(self, message, labels=None):
        self.message = message
        if self.status is not None:
            self.status.set_subtitle(message)
        self.refresh_controls()

    def refresh_controls(self):
        present = (UPSTREAM_ID in PluginBase.disabled_plugins or
                   gl.plugin_manager.get_plugin_by_id(UPSTREAM_ID, include_disabled=False) is not None or
                   (Path(gl.PLUGIN_DIR) / UPSTREAM_ID).exists())
        if self.install_button is not None:
            label = ('Installing…' if self.installing else 'Installed' if self.upstream_ready
                     else 'Repair in Store' if present else 'Install HELLDIVERS 2')
            self.install_button.set_label(label)
            self.install_button.set_sensitive(not (self.installing or present or self.upstream_ready))

    def notify(self, title, message):
        notify = getattr(gl.app, 'send_notification', None)
        if callable(notify):
            try:
                notify('dialog-information-symbolic', title, message)
            except Exception:
                pass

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

    def refresh_upstream(self):
        was_ready = self.upstream_ready
        try:
            if UPSTREAM_ID in PluginBase.disabled_plugins:
                raise CompatibilityError('HELLDIVERS 2 is disabled or incompatible. Update it and StreamController in the Store, restart, then Retry.')
            plugin, entries = resolve_upstream(gl.plugin_manager)
            self.upstream_runtime.bind(plugin)
            self._catalog = {key: entry['sequence'] for key, entry in entries.items()}
            self.upstream_ready = True
            coordinator = getattr(self, 'scan_coordinator', None)
            if not was_ready and coordinator is not None:
                coordinator.registry.sessions.clear()
                self.refresh_actions()
            hint = ('Automatic stratagems enabled.' if self.get_settings().get('automatic_stratagems_enabled') is True
                    else 'Enable automatic stratagems below.')
            self.set_status(f'Ready: HELLDIVERS 2 {plugin.plugin_version}, {len(entries)} stratagems. Key settings and Hero mode come from HELLDIVERS 2. {hint}')
            return True
        except (CompatibilityError, RuntimeError, AttributeError) as error:
            self.upstream_ready = False
            coordinator = getattr(self, 'scan_coordinator', None)
            if was_ready and coordinator is not None:
                coordinator.cancel_all()
            self.set_status(str(error))
            if was_ready:
                self.refresh_actions()
            return False

    def retry(self, *_):
        if not self.installing:
            self.refresh_upstream()
        return False

    def get_settings_area(self):
        group = Adw.PreferencesGroup(title='HELLDIVERS 2 Companion')
        self.status = Adw.ActionRow(title='Required plugin', subtitle=self.message)
        group.add(self.status)
        for title, callback in [('Install HELLDIVERS 2', self.install_dependency),
                                ('Retry upstream check', self.retry)]:
            row = Adw.ActionRow(title=title)
            control = Gtk.Button(label=title, valign=Gtk.Align.CENTER)
            if callback == self.install_dependency:
                self.install_button = control
            control.connect('clicked', callback)
            row.add_suffix(control)
            group.add(row)
        link_row = Adw.ActionRow(title='HELLDIVERS 2 dependency',
            subtitle='Keep both plugins installed. Configure direction keys, modifier, delay and Hero mode in HELLDIVERS 2.')
        link_row.add_suffix(Gtk.LinkButton(uri='https://github.com/jslay88/streamcontroller_helldivers_2',
                                          label='Open project', valign=Gtk.Align.CENTER))
        group.add(link_row)
        for row in self._automatic_integration.settings_rows():
            group.add(row)
        self.retry()
        return group

    def on_uninstall(self):
        self._automatic_integration.shutdown(uninstall=True)
        self.upstream_runtime.close()
        super().on_uninstall()
