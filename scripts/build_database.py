"""
build_database.py
-----------------
Rebuild the DuckDB database from the raw CMS files, then run the data tests.

Steps:
  1. Make a UTF-8 copy of the one raw file CMS saved in Windows-1252 (see 00_load_raw.sql).
  2. Run sql/00_load_raw.sql  -> raw_* tables (text, exactly as published)
  3. Run sql/01_staging.sql   -> stg_* tables (typed and cleaned)
  4. Run sql/02_model.sql     -> star schema (dim_* and fact_* tables)
  5. Run sql/04_tests.sql     -> every test must return 0 failures, or the build stops.

Usage (from anywhere):
    python scripts/download_data.py   # once, to fetch the raw files
    python scripts/build_database.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = REPO_ROOT / "data" / "hrrp.duckdb"
BUILD_STEPS = ["00_load_raw.sql", "01_staging.sql", "02_model.sql"]


def make_utf8_copies() -> None:
    """CMS's impact file is Windows-1252; DuckDB reads UTF-8. Write a converted copy to data/interim/."""
    source = REPO_ROOT / "data" / "raw" / "ipps_fy2027_impact_file.txt"
    target = REPO_ROOT / "data" / "interim" / "ipps_fy2027_impact_file_utf8.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    text = source.read_text(encoding="cp1252")
    target.write_text(text, encoding="utf-8", newline="")


def run_tests(con: duckdb.DuckDBPyConnection) -> int:
    """Run each test query in 04_tests.sql. Returns the number of failing tests."""
    sql = (REPO_ROOT / "sql" / "04_tests.sql").read_text()
    blocks = [b for b in sql.split("-- @test")[1:] if b.strip()]
    failed = 0
    for block in blocks:
        name, failures = con.execute(block).fetchone()
        status = "PASS" if failures == 0 else "FAIL"
        failed += failures != 0
        print(f"  {status}  {name:<40} failures={failures}")
    print(f"{len(blocks) - failed}/{len(blocks)} tests passed")
    return failed


def main() -> None:
    os.chdir(REPO_ROOT)  # the SQL files use paths relative to the repo root
    make_utf8_copies()

    if DB_PATH.exists():
        DB_PATH.unlink()  # always rebuild from scratch so results never depend on old state
    con = duckdb.connect(str(DB_PATH))

    for step in BUILD_STEPS:
        print(f"Running sql/{step} ...")
        con.execute((REPO_ROOT / "sql" / step).read_text())

    print("\nTables:")
    for (table,) in con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main' AND table_type = 'BASE TABLE' ORDER BY table_name"
    ).fetchall():
        rows = con.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
        print(f"  {table:<36} {rows:>8,} rows")

    print("\nData tests:")
    failed = run_tests(con)
    con.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
