#!/usr/bin/env python3
"""Move integrated feature settings and actions to the companion while stopped."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
import os

UPSTREAM = 'net_jslay_helldivers_2'
COMPANION = 'net_ty_helldivers_2_companion'
ACTIONS = {'ScanStratagems', 'AutomaticStratagem', 'AutoStratagems', 'TemporaryScanBack'}
SETTINGS = {'automatic_stratagems_enabled', 'scan_workers', 'screenshot_trigger',
            'screenshot_hotkey', 'screenshot_script', 'screenshot_folder', 'screenshot_delete'}


def remap_paths(value, paths):
    if isinstance(value, str):
        return paths.get(value, value)
    if isinstance(value, list):
        return [remap_paths(item, paths) for item in value]
    if isinstance(value, dict):
        return {key: remap_paths(item, paths) for key, item in value.items()}
    return value


def migrate_page(page, paths):
    page = remap_paths(page, paths)
    for section in ('keys', 'dials', 'touchscreens'):
        for item in page.get(section, {}).values():
            for state in item.get('states', {}).values():
                for action in state.get('actions', []):
                    if action.get('id') in {f'{UPSTREAM}::{suffix}' for suffix in ACTIONS}:
                        action['id'] = action['id'].replace(UPSTREAM, COMPANION, 1)
    marker = page.get('hd2_temporary_scan', {})
    if marker.get('owner') == UPSTREAM:
        marker['owner'] = COMPANION
    return page


def encode(value):
    return (json.dumps(value, indent=4) + '\n').encode()


def migrate(data, apply=False):
    data = Path(data).absolute()
    edits = {}
    generated = {}
    paths = {}
    for source in sorted((data / UPSTREAM / 'temporary-pages').glob('*.json')):
        page = json.loads(source.read_text())
        if page.get('hd2_temporary_scan', {}).get('owner') != UPSTREAM:
            continue
        target = data / COMPANION / 'temporary-pages' / source.name
        paths[str(source)] = str(target)
        generated[target] = page
    for target, original in generated.items():
        page = migrate_page(original, paths)
        if target.exists():
            existing = json.loads(target.read_text()).get('hd2_temporary_scan', {})
            expected = page['hd2_temporary_scan']
            identity = ('owner', 'source_page', 'deck', 'group', 'source_action')
            if any(existing.get(key) != expected.get(key) for key in identity):
                raise ValueError(f'Generated page destination belongs to another page: {target}')
        else:
            edits[target] = encode(page)
    for path in sorted((data / 'pages').glob('*.json')):
        original = json.loads(path.read_text())
        page = migrate_page(original, paths)
        if page != original:
            edits[path] = encode(page)
    page_settings = data / 'settings/pages.json'
    if page_settings.exists():
        original = json.loads(page_settings.read_text())
        updated = dict(original)
        if 'default-pages' in original:
            updated['default-pages'] = remap_paths(original['default-pages'], paths)
        if updated != original:
            edits[page_settings] = encode(updated)
    source = data / 'settings/plugins' / UPSTREAM / 'settings.json'
    target = data / 'settings/plugins' / COMPANION / 'settings.json'
    if source.exists():
        old = json.loads(source.read_text()).get('settings', {})
        current = json.loads(target.read_text()) if target.exists() else {'file-version': '2.0', 'settings': {}}
        before = json.dumps(current, sort_keys=True)
        for key in SETTINGS & old.keys():
            current['settings'].setdefault(key, old[key])
        if json.dumps(current, sort_keys=True) != before:
            edits[target] = (json.dumps(current, indent=4) + '\n').encode()
    for source in sorted((data / UPSTREAM / 'scan-state').glob('*.json')):
        state = remap_paths(json.loads(source.read_text()), paths)
        context = state.get('context')
        if not isinstance(context, dict) or not all(
                isinstance(context.get(key), str) for key in ('deck', 'page', 'group')):
            raise ValueError(f'Invalid scan state context: {source}')
        identity = json.dumps(context, sort_keys=True, separators=(',', ':')).encode()
        target = data / COMPANION / 'scan-state' / (sha256(identity).hexdigest() + '.json')
        if not target.exists():
            edits[target] = encode(state)
    if apply and edits:
        backup = data / 'companion-migration-backups' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        backup.mkdir(parents=True)
        for target in edits:
            if target.exists():
                destination = backup / target.relative_to(data)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, destination)
        for target, content in edits.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, temporary = tempfile.mkstemp(dir=target.parent, prefix='.companion-migration-')
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(content)
                os.replace(temporary, target)
            finally:
                Path(temporary).unlink(missing_ok=True)
        print(f'Backup: {backup}')
    return list(edits)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', required=True)
    parser.add_argument('--apply', action='store_true', help='write changes; StreamController must be stopped')
    args = parser.parse_args()
    for path in migrate(args.data, args.apply):
        print(path)
