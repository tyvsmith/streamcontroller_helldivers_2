"""Delegate companion slots without modifying upstream actions or state."""
import logging
from threading import Lock
from types import SimpleNamespace

from .core import CompatibilityError, UPSTREAM_ID

log = logging.getLogger(__name__)


def _action_class(upstream, key):
    holder = upstream.action_holders[f'{UPSTREAM_ID}::{key}']
    return getattr(holder, 'action_core', None) or getattr(holder, 'action_base', None)


class UpstreamRuntime:
    def __init__(self):
        # Only companion scans and slot presses participate in this lock.
        self.input_lock = Lock()
        self.upstream = None

    def bind(self, upstream):
        try:
            for key in upstream.stratagems:
                if not callable(getattr(_action_class(upstream, key), 'on_key_down', None)):
                    raise ValueError(f'{key} has no execution entrypoint')
        except (AttributeError, KeyError, TypeError, ValueError) as error:
            raise CompatibilityError(f'HELLDIVERS 2 execution is incompatible: {error}. '
                                     'Update HELLDIVERS 2 and restart, then Retry.') from error
        self.upstream = upstream

    def close(self):
        self.upstream = None

    def execute(self, key, sequence, *, guard=None):
        """Return whether dispatch completed, not whether the game accepted input.

        Upstream catches input errors and returns no success result. Its actual
        plugin instance owns keyboard settings, busy state and key cleanup.
        """
        if not self.input_lock.acquire(blocking=False):
            return False
        try:
            upstream = self.upstream
            if upstream is None or upstream.executing or (guard is not None and not guard()):
                return False
            if upstream.ui is None or not isinstance(sequence, (list, tuple)) or not sequence:
                return False
            if any(direction not in ('UP', 'DOWN', 'LEFT', 'RIGHT') for direction in sequence):
                return False
            action = SimpleNamespace(plugin_base=upstream, stratagem_key=key,
                                     stratagem=list(sequence))
            _action_class(upstream, key).on_key_down(action)
            return True
        except Exception:
            log.exception('Unable to dispatch upstream stratagem %s', key)
            return False
        finally:
            self.input_lock.release()
