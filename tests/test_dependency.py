import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from companion.dependency import install_upstream, InstallationUnavailable
from companion.core import CompatibilityError, UPSTREAM_ID


class DependencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_success_checks_registry_despite_none_return(self):
        store = SimpleNamespace(get_plugin_for_id=AsyncMock(return_value=object()),
                                install_plugin=AsyncMock(return_value=None))
        with patch('companion.dependency.resolve_upstream', return_value=('plugin', {})) as check:
            await install_upstream(store, 'manager')
        store.get_plugin_for_id.assert_awaited_once_with(UPSTREAM_ID)
        store.install_plugin.assert_awaited_once()
        check.assert_called_once_with('manager')

    async def test_backend_missing_uses_notification_fallback(self):
        with self.assertRaises(InstallationUnavailable):
            await install_upstream(None, None)

    async def test_listing_missing_does_not_install(self):
        store = SimpleNamespace(get_plugin_for_id=AsyncMock(return_value=None), install_plugin=AsyncMock())
        with self.assertRaisesRegex(CompatibilityError, 'not found in the Store'):
            await install_upstream(store, None)
        store.install_plugin.assert_not_awaited()

    async def test_network_failure_is_recoverable(self):
        store = SimpleNamespace(get_plugin_for_id=AsyncMock(side_effect=OSError('offline')), install_plugin=AsyncMock())
        with self.assertRaisesRegex(CompatibilityError, 'offline'):
            await install_upstream(store, None)

    async def test_download_error_does_not_report_success(self):
        store = SimpleNamespace(get_plugin_for_id=AsyncMock(return_value=object()), install_plugin=AsyncMock(return_value=404))
        with self.assertRaisesRegex(CompatibilityError, '404'):
            await install_upstream(store, None)

    async def test_unloaded_or_incompatible_install_is_not_success(self):
        store = SimpleNamespace(get_plugin_for_id=AsyncMock(return_value=object()), install_plugin=AsyncMock(return_value=None))
        with patch('companion.dependency.resolve_upstream', side_effect=CompatibilityError('disabled')):
            with self.assertRaisesRegex(CompatibilityError, 'disabled'):
                await install_upstream(store, None)
