"""Runtime upstream contract and portable page generation."""
import json
from pathlib import Path
import re
import zipfile

UPSTREAM_ID = 'net_jslay_helldivers_2'
PLUGIN_ID = 'net_ty_helldivers_2_companion'


class CompatibilityError(ValueError):
    pass


def read_catalog(root):
    root = Path(root)
    try:
        manifest = json.loads((root / 'manifest.json').read_text())
        if not isinstance(manifest, dict) or manifest.get('id') != UPSTREAM_ID:
            raise ValueError('wrong plugin ID')
        sequences = json.loads((root / 'assets/data/stratagems.json').read_text())
        names = json.loads((root / 'locales/en_US.json').read_text())
        if not isinstance(names, dict):
            raise ValueError('invalid name catalog')
        if not isinstance(sequences, dict) or not sequences:
            raise ValueError('empty or invalid catalog')
        entries = {}
        for key, sequence in sequences.items():
            if not re.fullmatch(r'[A-Za-z0-9_]+', key):
                raise ValueError('invalid catalog key')
            name = names[f'actions.{key}.name']
            if (not isinstance(name, str) or not isinstance(sequence, list) or not sequence
                    or any(direction not in ('UP', 'DOWN', 'LEFT', 'RIGHT') for direction in sequence)):
                raise ValueError(f'invalid entry: {key}')
            icon = root / 'assets/icons' / f'{key}.png'
            if not icon.is_file():
                raise ValueError(f'missing icon: {key}')
            entries[key] = {'name': name, 'sequence': sequence, 'icon': str(icon)}
        return entries
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise CompatibilityError(f'Install or update HELLDIVERS 2 in the Store, restart StreamController, then Retry. {error}') from error


def resolve_upstream(manager):
    plugin = manager.get_plugin_by_id(UPSTREAM_ID, include_disabled=False)
    if plugin is None or not getattr(plugin, 'registered', True):
        raise CompatibilityError('HELLDIVERS 2 is missing or could not load. Click Install HELLDIVERS 2. If already installed, restart StreamController, then Retry.')
    entries = read_catalog(plugin.PATH)
    missing = [key for key in entries if f'{UPSTREAM_ID}::{key}' not in plugin.action_holders]
    if missing:
        raise CompatibilityError('Upstream actions do not match its catalog. Restart StreamController after updating HELLDIVERS 2, then Retry.')
    return plugin, entries


def button(action_id):
    return {'states': {'0': {'actions': [{'id': action_id, 'settings': {}}],
                            'image-control-action': 0, 'label-control-actions': [0, 0, 0],
                            'background-control-action': 0}}}


def make_page(ids, entries):
    ids = list(dict.fromkeys(ids))
    if not ids:
        raise CompatibilityError('No confident stratagem matches. Choose a capture with an open mission HUD and retry.')
    if len(ids) > 15:
        raise CompatibilityError('More than 15 matches; this prototype supports one 5×3 page.')
    if any(key not in entries for key in ids):
        raise CompatibilityError('The catalog changed during scanning. Retry the scan.')
    return {'keys': {f'{i % 5}x{i // 5}': button(f'{UPSTREAM_ID}::{key}') for i, key in enumerate(ids)}}


def write_page(path, page):
    """Never overwrite an existing page."""
    with Path(path).open('x') as output:
        json.dump(page, output, indent=2)
        output.write('\n')


def write_starter(path):
    page = {'keys': {'0x0': button(f'{PLUGIN_ID}::AutoStratagems'),
                     '1x0': button(f'{UPSTREAM_ID}::StratagemHeroToggle')}}
    manifest = {'format': 'streamcontroller-page', 'version': 1,
                'pages': ['HD2 Companion Starter'], 'assets': {},
                'plugins': {PLUGIN_ID: {'name': 'HELLDIVERS 2 Companion'},
                            UPSTREAM_ID: {'name': 'HELLDIVERS 2'}}}
    with zipfile.ZipFile(path, 'x', zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr('manifest.json', json.dumps(manifest))
        bundle.writestr('page.json', json.dumps(page))
