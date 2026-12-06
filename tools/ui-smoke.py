"""Run the full companion GTK regression harness."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name("full-smoke.py")))
