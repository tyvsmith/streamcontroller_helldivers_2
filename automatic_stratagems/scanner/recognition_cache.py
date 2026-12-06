"""Bounded, disposable storage for exact icon matches across scanner processes."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
from threading import RLock

from ..shared.bounded_json import loads_bounded_json

# Primary SQLite result codes meaning this process can never write the database,
# unlike SQLITE_BUSY or a constraint failure, which affect one write.
_UNWRITABLE_CODES = (sqlite3.SQLITE_PERM, sqlite3.SQLITE_READONLY, sqlite3.SQLITE_CANTOPEN)


class RecognitionCache:
    """Callers provide a matcher/catalog fingerprint and cache only trusted results."""

    def __init__(self, directory, fingerprint, *, max_entries=512, max_entry_bytes=65536):
        """Open or create the on-disk cache; corrupt or unwritable storage disables it.

        available is False when the directory or table cannot be created, and becomes
        False when a put finds the database read-only (the table can already exist in
        a read-only file, so opening does not prove writability); reason says why.
        While unavailable every get returns None and counts a miss, and put does
        nothing. Other write failures, such as a busy lock, are swallowed.
        """
        self.path = Path(directory) / 'recognition.sqlite3'
        self.fingerprint = fingerprint
        self.max_entries = max(1, max_entries)
        self.max_entry_bytes = max(1, max_entry_bytes)
        self.lock = RLock()
        self.available = False
        self.reason = None
        self.hits = 0
        self.misses = 0
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(self._connect()) as connection, connection:
                connection.execute('''CREATE TABLE IF NOT EXISTS entries (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT UNIQUE NOT NULL,
                    result TEXT NOT NULL)''')
            self.available = True
        except (OSError, sqlite3.Error) as error:
            self.reason = f'open failed: {error}'

    def _connect(self):
        """Open a new short-timeout connection to the cache database."""
        return sqlite3.connect(self.path, timeout=.1)

    def key(self, input_bytes, context):
        """Context must include input shape, candidate IDs, mode and preprocessing."""
        metadata = json.dumps([self.fingerprint, context], sort_keys=True,
                              separators=(',', ':'), allow_nan=False).encode()
        digest = sha256(len(metadata).to_bytes(8, 'big') + metadata)
        digest.update(input_bytes)
        return digest.hexdigest()

    def info(self):
        """Return a diagnostics snapshot: availability, path, and hit/miss counts.

        Adds reason once the cache has been disabled.
        """
        with self.lock:
            info = {'available': self.available, 'path': str(self.path),
                    'hits': self.hits, 'misses': self.misses}
            if self.reason is not None:
                info['reason'] = self.reason
            return info

    def get(self, key):
        """Look up key, counting the result as a hit or a miss.

        Returns the cached dict, or None when unavailable, absent, or malformed.
        """
        with self.lock:
            result = self._get(key)
            if result is None:
                self.misses += 1
            else:
                self.hits += 1
            return result

    def _get(self, key):
        """Read and validate one cached entry, treating any failure as absent.

        Returns None when the cache is unavailable, the key is missing, or the stored
        JSON is malformed, oversized, or not a dict.
        """
        if not self.available:
            return None
        try:
            with self.lock, closing(self._connect()) as connection:
                row = connection.execute('SELECT result FROM entries WHERE key = ?', (key,)).fetchone()
            if row is None:
                return None
            result = loads_bounded_json(row[0], max_bytes=self.max_entry_bytes)
            return result if isinstance(result, dict) else None
        except (OSError, sqlite3.Error, ValueError, TypeError, AttributeError, RecursionError):
            return None

    def put(self, key, result):
        """Store result under key, evicting the oldest entries beyond max_entries.

        Does nothing when the cache is unavailable, result is not a dict, or the
        serialized payload exceeds max_entry_bytes. The insert and eviction run as one
        transaction, so an eviction failure rolls back the whole write. A read-only
        database disables the cache.
        """
        if not self.available or not isinstance(result, dict):
            return
        try:
            payload = json.dumps(result, separators=(',', ':'), allow_nan=False)
            if len(payload.encode()) > self.max_entry_bytes:
                return
            with self.lock, closing(self._connect()) as connection, connection:
                connection.execute('INSERT OR REPLACE INTO entries (key, result) VALUES (?, ?)',
                                   (key, payload))
                connection.execute('''DELETE FROM entries WHERE sequence NOT IN (
                    SELECT sequence FROM entries ORDER BY sequence DESC LIMIT ?)''',
                                   (self.max_entries,))
        except sqlite3.Error as error:
            if getattr(error, 'sqlite_errorcode', 0) & 0xff in _UNWRITABLE_CODES:
                with self.lock:
                    self.available = False
                    self.reason = f'read-only: {error}'
        except (OSError, ValueError, TypeError, RecursionError):
            pass


def scanner_cache(directory=None, *, root=None, matcher_paths=None, upstream_root=None):
    """Create the host scanner cache; unreadable fingerprint inputs disable it."""
    import cv2
    import numpy as np
    import PIL

    root = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    from .resources import catalog_root
    upstream_root = Path(upstream_root) if upstream_root is not None else catalog_root()
    if directory is None:
        cache_home = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache')
        if not cache_home.is_absolute():
            cache_home = Path.home() / '.cache'
        directory = cache_home / 'net_ty_helldivers_2_companion' / 'recognition'
    if matcher_paths is None:
        matcher_paths = [root / 'automatic_stratagems' / 'scanner' / name for name in
                         ('stratagem_detection.py', 'icon_normalization.py',
                          'mission_references.py', 'colorless_icons.py', 'mission_layout.py',
                          'recognize/constants.py', 'recognize/tile.py',
                          'recognize/match_result.py')]
    paths = list(map(Path, matcher_paths)) + sorted((upstream_root / 'assets' / 'icons').glob('*.png'))
    paths += sorted((root / 'automatic_stratagems' / 'scanner' / 'references').glob('*.png'))
    paths += [upstream_root / 'assets' / 'data' / 'stratagems.json', upstream_root / 'locales' / 'en_US.json']
    fingerprint = sha256(json.dumps(['recognition-v2', cv2.__version__, np.__version__, PIL.__version__]).encode())
    try:
        for path in paths:
            name = str(path.relative_to(root) if path.is_relative_to(root) else path).encode()
            data = path.read_bytes()
            fingerprint.update(len(name).to_bytes(8, 'big') + name)
            fingerprint.update(len(data).to_bytes(8, 'big') + data)
    except OSError:
        return None
    return RecognitionCache(directory, fingerprint.hexdigest())
