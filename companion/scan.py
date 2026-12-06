"""Saved HUD scanner. Run with the companion's dedicated Python environment."""
import argparse
import json
import os
from pathlib import Path
import sys

if __package__:
    from .core import read_catalog, make_page, write_page
else:
    from core import read_catalog, make_page, write_page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        entries = read_catalog(args.upstream)
        os.environ['HD2_UPSTREAM'] = str(args.upstream.resolve())
        from PIL import Image
        if __package__:
            from .automatic_stratagems.scanner.stratagem_detection import detect_mission_icons, catalog
        else:
            from automatic_stratagems.scanner.stratagem_detection import detect_mission_icons, catalog
        if args.capture.stat().st_size > 64 * 1024 * 1024:
            raise ValueError('Capture exceeds 64 MiB')
        with Image.open(args.capture) as source:
            if source.width * source.height > 32_000_000:
                raise ValueError('Capture exceeds 32 megapixels')
            image = source.convert('RGB')
        rows = detect_mission_icons(image, catalog())
        ids = [row['id'] for row in rows if row.get('id') is not None]
        page = make_page(ids, entries)
        write_page(args.output, page)
        print(json.dumps({'ids': list(dict.fromkeys(ids)), 'unknown_rows': sum(row.get('id') is None for row in rows),
                          'names': [entries[key]['name'] for key in dict.fromkeys(ids)], 'output': str(args.output)}))
        return 0
    except Exception as error:
        print(f'Scan failed: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
