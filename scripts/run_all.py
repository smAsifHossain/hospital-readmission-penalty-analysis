"""
run_all.py
----------
Rebuild every output of the project with one command, in order:
  1. build_database.py         raw CSVs -> DuckDB + 38 data tests (stops if any test fails)
  2. run_analysis.py           business-question queries -> outputs/*.csv
  3. export_powerbi.py         star schema -> data/processed/*.csv
  4. make_dashboard_preview.py dashboard preview images -> docs/dashboard_preview/
  5. make_pbip.py              Power BI project -> powerbi/HRRP/
  6. execute both notebooks    charts -> outputs/figures/

The slide deck is built separately with Node: node scripts/make_exec_deck.js

Usage:
    python scripts/run_all.py            # uses the raw files already in data/raw/
    python scripts/run_all.py --download # re-download the raw CMS files first
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def run(*args: str) -> None:
    print(f"\n$ {' '.join(args)}")
    subprocess.run(args, cwd=REPO_ROOT, check=True)


def main() -> None:
    py = sys.executable
    if "--download" in sys.argv:
        run(py, "scripts/download_data.py")
    run(py, "scripts/build_database.py")
    run(py, "scripts/run_analysis.py")
    run(py, "scripts/export_powerbi.py")
    run(py, "scripts/make_dashboard_preview.py")
    run(py, "scripts/make_pbip.py")
    for nb in ("notebooks/01_eda.ipynb", "notebooks/02_drivers_and_scenarios.ipynb"):
        run(py, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute", "--inplace", nb)
    print("\nAll outputs rebuilt.")


if __name__ == "__main__":
    main()
