-- 00_load_raw.sql
-- Load the raw CMS files from data/raw/ into DuckDB, exactly as published.
--
-- Rule for this layer: NO cleaning here. Every column is read as text (all_varchar),
-- so nothing is silently converted (for example, CCN "010001" would lose its leading
-- zero if read as a number, and "Too Few to Report" would make a numeric read fail).
-- All cleaning happens in 01_staging.sql, where each decision is visible and logged.
--
-- Run from the repo root (paths are relative to it):
--     python scripts/build_database.py

-- 1. HRRP supplemental files (tab-delimited text exported by CMS from Excel).
--    Line 1 is a title, line 2 is the header. The last line says "End of worksheet",
--    and each row ends with a stray tab (an empty extra column). Both are removed in staging.
CREATE OR REPLACE TABLE raw_hrrp_supplemental_fy2027 AS
SELECT *
FROM read_csv('data/raw/hrrp_fy2027_supplemental.txt',
              delim = '\t', skip = 1, header = true, all_varchar = true);

CREATE OR REPLACE TABLE raw_hrrp_supplemental_fy2026 AS
SELECT *
FROM read_csv('data/raw/hrrp_fy2026_supplemental.txt',
              delim = '\t', skip = 1, header = true, all_varchar = true);

-- 2. Provider Data Catalog HRRP hospital file (FY 2026 program year).
--    Long format: one row per hospital per condition, with predicted/expected rates.
CREATE OR REPLACE TABLE raw_hrrp_hospital_rates_fy2026 AS
SELECT *
FROM read_csv('data/raw/hrrp_fy2026_hospital_rates.csv', header = true, all_varchar = true);

-- 3. Hospital General Information (one row per hospital).
CREATE OR REPLACE TABLE raw_hospital_general_info AS
SELECT *
FROM read_csv('data/raw/hospital_general_info.csv', header = true, all_varchar = true);

-- 4. Medicare Inpatient Hospitals by Provider, calendar year 2024 (one row per hospital).
CREATE OR REPLACE TABLE raw_medicare_inpatient_2024 AS
SELECT *
FROM read_csv('data/raw/medicare_inpatient_by_provider_2024.csv', header = true, all_varchar = true);

-- 5. FY 2027 IPPS impact file (tab-delimited; line 1 is a title).
--    CMS saved this file in Windows-1252, not UTF-8 (two hospital names contain an en dash,
--    byte 0x96), and DuckDB only reads UTF-8/Latin-1 without an extra extension. So
--    scripts/build_database.py first writes a UTF-8 copy to data/interim/ (same bytes otherwise),
--    and we read that copy. The original in data/raw/ is left untouched.
CREATE OR REPLACE TABLE raw_ipps_impact_fy2027 AS
SELECT *
FROM read_csv('data/interim/ipps_fy2027_impact_file_utf8.txt',
              delim = '\t', skip = 1, header = true, all_varchar = true);

-- 6. HCAHPS summary star rating (one row per hospital; extract of the full survey file).
CREATE OR REPLACE TABLE raw_hcahps_star_rating AS
SELECT *
FROM read_csv('data/raw/hcahps_star_rating.csv', header = true, all_varchar = true);
