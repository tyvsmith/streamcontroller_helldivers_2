"""Install through StreamController, then validate the loaded upstream contract."""
from .core import CompatibilityError, UPSTREAM_ID, resolve_upstream


class InstallationUnavailable(CompatibilityError):
    pass


async def install_upstream(store, manager):
    if not all(callable(getattr(store, name, None)) for name in ('get_plugin_for_id', 'install_plugin')):
        raise InstallationUnavailable('Direct installation is unavailable. Use the Install notification or open the Store, install HELLDIVERS 2, then Retry.')
    try:
        plugin = await store.get_plugin_for_id(UPSTREAM_ID)
        if plugin is None:
            raise CompatibilityError('HELLDIVERS 2 was not found in the Store. Refresh the Store catalog, then retry installation.')
        result = await store.install_plugin(plugin)
        if result == 404:
            raise CompatibilityError('HELLDIVERS 2 download failed (404). Refresh the Store catalog, then retry installation.')
        # The Store returns None on success. Its return value is not proof of installation.
        resolve_upstream(manager)
    except CompatibilityError:
        raise
    except Exception as error:
        raise CompatibilityError(f'Could not install HELLDIVERS 2: {error}. Check your connection and retry installation, or use the Store.') from error
