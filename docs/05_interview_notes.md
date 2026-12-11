# Interview notes: what each phase does and why

Short answers to "walk me through your project", one section per phase.

## Phase 1: getting and cleaning the data

**What it does.** `scripts/download_data.py` pulls seven public files straight from CMS and
records the URL, date and a SHA-256 hash of each one, so anyone can prove the data is unedited.
`sql/00_load_raw.sql` loads them into DuckDB as plain text, and `sql/01_staging.sql` cleans them
into one tidy table per source. `sql/04_tests.sql` runs 29 checks on the result.

**Why these choices.**

- *Load as text first.* Hospital IDs like `010001` lose their leading zero if read as numbers,
  and the joins break. Keeping the raw layer untouched and cleaning in a separate step means every
  cleaning decision is visible in one file and logged with a row count.
- *Missing is not zero.* CMS hides small counts ("Too Few to Report") to protect patient privacy.
  Turning those into 0 would make small hospitals look perfect. They become NULL and are counted.
- *Long format.* The penalty file has six repeated column groups, one per condition. Reshaping to
  one row per hospital and condition makes every later query and chart a simple filter or group-by.
  A catch I found: a plain `UNPIVOT` silently dropped 103 rows where a hospital had no cases, so
  I used `INCLUDE NULLS` and added a test that every hospital has exactly six rows.
- *DuckDB.* A single-file analytical database: real SQL with window functions and CTEs, no server
  to install, so a reviewer can rebuild everything in a minute.

**The check I'm proudest of.** CMS publishes every input to its penalty formula. I rebuilt each
hospital's payment adjustment factor from those inputs and it matches CMS's published factor for
all 2,912 hospitals in FY 2027 and all 2,945 in FY 2026. That one test proves the reshape, the
NULL handling and the penalty flags are right, and it means I can say exactly how much of each
hospital's penalty comes from each condition.

**Numbers to remember.** 2,912 hospitals in the FY 2027 program; 2,334 of them (80%) get a cut;
the average cut is 0.35% of base operating payments.
