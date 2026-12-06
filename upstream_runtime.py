"""Serialize companion scans with the loaded upstream keyboard actions."""
import logging
from threading import Lock
from types import SimpleNamespace

from .core import CompatibilityError, UPSTREAM_ID

log = logging.getLogger(__name__)


class _TrackedInput:
    def __init__(self, ui):
        self.ui = ui
        self.pressed = set()
        self.failed = False
        self.writes = 0
        self._released = set()

    def write(self, event_type, code, value):
        # A failed write may already have reached the device.
        if event_type == 1 and value:
            self.pressed.add(code)
        try:
            self.ui.write(event_type, code, value)
            self.writes += 1
        except Exception:
            self.failed = True
            raise
        if event_type == 1 and not value:
            self._released.add(code)

    def syn(self):
        try:
            self.ui.syn()
        except Exception:
            self.failed = True
            raise
        self.pressed.difference_update(self._released)
        self._released.clear()

    def release(self):
        for code in tuple(self.pressed):
            try:
                self.ui.write(1, code, 0)
                self.ui.syn()
            except Exception:
                self.failed = True
                log.exception('Unable to release upstream stratagem key %s', code)
        self.pressed.clear()


class UpstreamRuntime:
    def __init__(self, on_display_changed=None):
        self.on_display_changed = on_display_changed
        self._display_patch = None
        self.input_lock = Lock()
        self.upstream = None
        self._patches = []
        self._executor = None

    def bind(self, upstream):
        if self.upstream is upstream:
            return
        if not self.input_lock.acquire(blocking=False):
            raise CompatibilityError('Wait for the active scan or stratagem before changing HELLDIVERS 2.')
        try:
            if getattr(upstream, 'executing', False):
                raise CompatibilityError('Wait for the active HELLDIVERS 2 stratagem, then Retry.')
            try:
                for name in ('get_direction_key', 'get_key_delay', 'get_modifier_key', 'get_hold_modifier'):
                    if not callable(getattr(upstream, name, None)):
                        raise ValueError(f'missing {name}')
                for name in ('ui', 'hero_mode', 'executing'):
                    getattr(upstream, name)
                if self.on_display_changed is not None and not callable(getattr(upstream, '_refresh_all_actions', None)):
                    raise ValueError('missing _refresh_all_actions')
                holders = upstream.action_holders
                classes = {}
                for key in upstream.stratagems:
                    holder = holders[f'{UPSTREAM_ID}::{key}']
                    cls = getattr(holder, 'action_core', None) or getattr(holder, 'action_base', None)
                    classes[cls] = False
                holder = holders[f'{UPSTREAM_ID}::CustomStratagem']
                custom = getattr(holder, 'action_core', None) or getattr(holder, 'action_base', None)
                classes[custom] = True
                originals = {wrapper: original for _, original, wrapper in self._patches}
                methods = [(cls, originals.get(cls.on_key_down, cls.on_key_down), is_custom)
                           for cls, is_custom in classes.items()]
                if not any(not custom for _, _, custom in methods):
                    raise ValueError('no executable stratagem actions')
                if any(not isinstance(cls, type) or not callable(method) for cls, method, _ in methods):
                    raise ValueError('invalid stratagem action class')
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                raise CompatibilityError(f'HELLDIVERS 2 execution is incompatible: {error}. '
                                         'Update HELLDIVERS 2 and restart StreamController, then Retry.') from error
            self._restore()
            self.upstream = upstream
            self._executor = next(method for _, method, custom in methods if not custom)
            for cls, original, is_custom in methods:
                def wrapper(action, data=None, *, _original=original, _custom=is_custom):
                    if self.upstream is not upstream or action.plugin_base is not upstream:
                        return _original(action, data)
                    sequence = action.get_sequence() if _custom else action.stratagem
                    key = action.get_custom_name() if _custom else action.stratagem_key
                    return self._execute(key, sequence, original=_original)
                setattr(cls, 'on_key_down', wrapper)
                self._patches.append((cls, original, wrapper))
            if self.on_display_changed is not None:
                original_refresh = upstream._refresh_all_actions
                had_instance_method = '_refresh_all_actions' in vars(upstream)
                def refresh(*args, **kwargs):
                    try:
                        return original_refresh(*args, **kwargs)
                    finally:
                        if self.upstream is upstream:
                            try:
                                self.on_display_changed()
                            except Exception:
                                log.exception('Unable to refresh companion stratagem labels')
                upstream._refresh_all_actions = refresh
                self._display_patch = (upstream, original_refresh, refresh, had_instance_method)
        finally:
            self.input_lock.release()

    def _restore(self):
        if self._display_patch is not None:
            upstream, original, wrapper, had_instance_method = self._display_patch
            if upstream._refresh_all_actions is wrapper:
                if had_instance_method:
                    upstream._refresh_all_actions = original
                else:
                    del upstream._refresh_all_actions
            self._display_patch = None
        for cls, original, wrapper in reversed(self._patches):
            if cls.on_key_down is wrapper:
                cls.on_key_down = original
        self._patches.clear()
        self.upstream = None
        self._executor = None

    def close(self):
        if not self.input_lock.acquire(blocking=False):
            raise CompatibilityError('Stop active scans and stratagems before unloading the companion.')
        try:
            self._restore()
        finally:
            self.input_lock.release()

    def execute(self, key, sequence, *, guard=None):
        return self._execute(key, sequence, guard=guard)

    def _execute(self, key, sequence, *, guard=None, original=None):
        if not self.input_lock.acquire(blocking=False):
            return False
        tracked = None
        upstream = self.upstream
        owned = False
        success = False
        try:
            if upstream is None or upstream.executing or (guard is not None and not guard()):
                return False
            if upstream.ui is None or not isinstance(sequence, (list, tuple)) or not sequence:
                return False
            sequence = tuple(sequence)
            if any(direction not in ('UP', 'DOWN', 'LEFT', 'RIGHT') for direction in sequence):
                return False
            directions = {direction: upstream.get_direction_key(direction) for direction in sequence}
            delay = upstream.get_key_delay()
            modifier = upstream.get_modifier_key()
            hold = upstream.get_hold_modifier()
            tracked = _TrackedInput(upstream.ui)
            host = SimpleNamespace(
                ui=tracked, executing=False, hero_mode=upstream.hero_mode,
                get_key_delay=lambda: delay, get_modifier_key=lambda: modifier,
                get_hold_modifier=lambda: hold, get_direction_key=directions.__getitem__,
            )
            action = SimpleNamespace(plugin_base=host, stratagem_key=key, stratagem=sequence,
                                     get_sequence=lambda: sequence, get_custom_name=lambda: key)
            upstream.executing = True
            owned = True
            (original or self._executor)(action)
            success = tracked.writes > 0 and not tracked.failed
        except Exception:
            log.exception('Unable to execute upstream stratagem %s', key)
        finally:
            if tracked is not None:
                tracked.release()
                success = success and not tracked.failed
            if owned:
                upstream.executing = False
            self.input_lock.release()
        return success
