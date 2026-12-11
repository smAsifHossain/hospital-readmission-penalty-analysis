"""
run_analysis.py
---------------
Run every named query in sql/03_analysis.sql against data/hrrp.duckdb and save each result
to outputs/<query_name>.csv, so every number quoted in the README traces back to a file.

Usage (after scripts/build_database.py):
    python scripts/run_analysis.py
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "outputs"


def load_queries() -> dict[str, str]:
    """Split 03_analysis.sql on its '-- @query <name>' markers."""
    sql = (REPO_ROOT / "sql" / "03_analysis.sql").read_text()
    parts = re.split(r"^-- @query (\w+)\s*$", sql, flags=re.MULTILINE)
    # parts = [header, name1, body1, name2, body2, ...]
    return {parts[i]: parts[i + 1].strip().rstrip(";") for i in range(1, len(parts), 2)}


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    con = duckdb.connect(str(REPO_ROOT / "data" / "hrrp.duckdb"), read_only=True)
    for name, query in load_queries().items():
        df = con.execute(query).df()
        df.to_csv(OUT_DIR / f"{name}.csv", index=False)
        print(f"\n=== {name} ({len(df)} rows) ===")
        print(df.to_string(index=False, max_rows=60))
    con.close()


if __name__ == "__main__":
    main()
