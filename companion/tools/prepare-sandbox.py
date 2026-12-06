#!/usr/bin/env python3
"""Copy the experiment and pinned, unmodified upstream into a NEW data directory."""
import argparse
import io
from pathlib import Path
import shutil
import subprocess
import tarfile

BASE = 'e9eaa2e25ae8298342ca2c5adb94c87022c9244e'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--data', type=Path, required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
repo = root.parent
args.data.mkdir(parents=True, exist_ok=False)
plugins = args.data / 'plugins'
upstream = plugins / 'net_jslay_helldivers_2'
upstream.mkdir(parents=True)
archive = subprocess.check_output(['git', '-C', str(repo), 'archive', BASE])
with tarfile.open(fileobj=io.BytesIO(archive)) as source:
    source.extractall(upstream, filter='data')
shutil.copytree(root, plugins / 'net_ty_helldivers_2_companion',
                ignore=shutil.ignore_patterns('.venv', '__pycache__'))
print(args.data.resolve())
