from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from automatic_stratagems.visibility import (
    ChooserCompatibilityError, ChooserRowsPending, update_visibility)


class VisibilityTests(unittest.TestCase):
    def test_toggle_hides_only_this_plugins_automatic_actions(self):
        rows = []
        for action_id in ('net_ty_helldivers_2_companion::ScanStratagems',
                          'net_ty_helldivers_2_companion::AutoStratagems',
                          'net_ty_helldivers_2_companion::AutomaticStratagem',
                          'net_ty_helldivers_2_companion::TemporaryScanBack',
                          'net_ty_helldivers_2_companion::Railgun', 'other::ScanStratagems'):
            rows.append(SimpleNamespace(action_holder=SimpleNamespace(action_id=action_id), set_visible=Mock()))
        chooser = SimpleNamespace(plugin_group=SimpleNamespace(expander=[SimpleNamespace(get_rows=lambda: rows)]))
        for enabled in (False, True):
            update_visibility(chooser, enabled)
            for row in rows[:3]:
                row.set_visible.assert_called_with(enabled)
            rows[3].set_visible.assert_called_with(False)
            for row in rows[4:]:
                row.set_visible.assert_not_called()

    def test_legacy_scan_is_hidden_when_present(self):
        from automatic_stratagems.visibility import PUBLIC_ACTION_IDS, BACK_ACTION_ID
        rows = [SimpleNamespace(action_holder=SimpleNamespace(action_id=value), set_visible=Mock())
                for value in (*PUBLIC_ACTION_IDS, BACK_ACTION_ID,
                              'net_ty_helldivers_2_companion::ScanSavedHUD')]
        chooser = SimpleNamespace(plugin_group=SimpleNamespace(
            expander=[SimpleNamespace(get_rows=lambda: rows)]))
        update_visibility(chooser, True)
        rows[-1].set_visible.assert_called_with(False)

    def test_missing_private_chooser_shape_fails_without_partial_changes(self):
        valid = SimpleNamespace(
            action_holder=SimpleNamespace(
                action_id='net_ty_helldivers_2_companion::AutomaticStratagem'),
            set_visible=Mock())
        broken_target = SimpleNamespace(action_holder=SimpleNamespace(
            action_id='net_ty_helldivers_2_companion::ScanStratagems'))
        broken = SimpleNamespace(get_rows=lambda: [valid, broken_target])
        chooser = SimpleNamespace(
            plugin_group=SimpleNamespace(expander=[broken]))
        with self.assertRaises(ChooserCompatibilityError):
            update_visibility(chooser, False)
        valid.set_visible.assert_not_called()

    def test_missing_expander_api_is_reported_as_incompatible(self):
        chooser = SimpleNamespace(plugin_group=SimpleNamespace(expander=[object()]))
        with self.assertRaises(ChooserCompatibilityError):
            update_visibility(chooser, False)

    def test_chooser_without_any_plugin_rows_is_pending_not_incompatible(self):
        other = SimpleNamespace(action_holder=SimpleNamespace(
            action_id='other::ScanStratagems'), set_visible=Mock())
        chooser = SimpleNamespace(plugin_group=SimpleNamespace(
            expander=[SimpleNamespace(get_rows=lambda: [other])]))
        with self.assertRaises(ChooserRowsPending) as raised:
            update_visibility(chooser, False)
        self.assertNotIsInstance(raised.exception, ChooserCompatibilityError)
        other.set_visible.assert_not_called()

    def test_missing_registered_holder_is_incompatible(self):
        row = SimpleNamespace(action_holder=SimpleNamespace(
            action_id='net_ty_helldivers_2_companion::AutomaticStratagem'), set_visible=Mock())
        chooser = SimpleNamespace(plugin_group=SimpleNamespace(
            expander=[SimpleNamespace(get_rows=lambda: [row])]))
        with self.assertRaises(ChooserCompatibilityError):
            update_visibility(chooser, False)
        row.set_visible.assert_not_called()
