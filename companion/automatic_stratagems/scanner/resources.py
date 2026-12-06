"""Locate catalog assets supplied by the installed HELLDIVERS 2 plugin."""
import os
from pathlib import Path


def catalog_root():
    configured = os.environ.get("HD2_UPSTREAM")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[3] / "net_jslay_helldivers_2"
