# Cleaning log

Every cleaning decision, with the number of rows affected. All counts come from the build on
2026-12-11 (`python scripts/build_database.py`) using the files listed in
[`data/raw/MANIFEST.csv`](../data/raw/MANIFEST.csv). The SQL for each step is in
[`sql/01_staging.sql`](../sql/01_staging.sql), and [`sql/04_tests.sql`](../sql/04_tests.sql)
checks the result (29 tests, all passing).

**Guiding rule:** a value CMS did not publish is *unknown*, not zero. Every "no value" marker
becomes `NULL`, and NULLs are counted and reported, never filled in.

## Loading (raw layer)

| # | Table | Decision | Reason | Rows affected |
|---|-------|----------|--------|---------------|
| 1 | all raw tables | Read every column as text (`all_varchar`). | Reading CCNs as numbers drops the leading zero (`010001` → `10001`) and breaks joins; text markers like "Too Few to Report" would also make a numeric read fail. Casting happens in staging where it is visible. | all rows |
| 2 | `raw_hrrp_supplemental_*` | Skip line 1 (a title) and read line 2 as the header. | CMS exports the Excel sheet with a title row. | 1 line per file |
| 3 | `raw_ipps_impact_fy2027` | Convert the file from Windows-1252 to UTF-8 into `data/interim/` before loading; raw file left untouched. | DuckDB reads UTF-8; two hospital names contain an en dash saved as byte `0x96`. | 2 rows (names only) |
| 4 | `raw_hcahps_star_rating` | Keep only the `H_STAR_RATING` rows of the HCAHPS file (columns unchanged). | The full file is 173 MB (over GitHub's 100 MB limit) and has ~107 measure rows per hospital; we use one. The full file is still downloaded by `scripts/download_data.py`. | kept 4,787 of 512,209 rows |

## Staging

| # | Table | Decision | Reason | Rows affected |
|---|-------|----------|--------|---------------|
| 5 | `stg_hrrp_hospital_year` | Drop the "End of worksheet" footer row. | Not data. | 1 per year (2 total) |
| 6 | `stg_hrrp_hospital_year` | Drop the empty 37th column. | Every row ends with a stray tab in the CMS export. | all rows (column only) |
| 7 | `stg_hrrp_*` | Stack FY 2026 and FY 2027 into one table with a `fiscal_year` column. | Identical layouts; one table makes the year-over-year trend a simple filter. | 2,945 (FY26) + 2,912 (FY27) = 5,857 hospital-years |
| 8 | `stg_hrrp_condition_year` | Reshape wide → long (`UNPIVOT ... INCLUDE NULLS`): one row per hospital × condition × year. | Six repeated column groups are hard to filter and chart; long format is what Power BI and SQL group-bys want. `INCLUDE NULLS` keeps conditions a hospital does not treat (plain `UNPIVOT` silently dropped 103 FY 2026 pneumonia rows). | 5,857 × 6 = 35,142 rows |
| 9 | `stg_hrrp_condition_year` | `"."` → NULL for discharges, ERR and DRG payment ratio. | CMS uses `.` for "no eligible discharges". | discharges/ERR: 2,990 (FY26), 2,897 (FY27); DRG ratio: 2,995 (FY26), 3,174 (FY27) |
| 10 | `stg_hrrp_condition_year` | Strip thousands separators before casting (`"1,110"` → 1110). | Excel formatting carried into the text export. | all discharge counts ≥ 1,000 |
| 11 | `stg_hrrp_hospital_year` | `"0.04%"` → 0.0004 (`payment_reduction_rate`). | Store rates as fractions so they multiply directly with dollars. Test: equals 1 − factor for every hospital. | all rows |
| 12 | `stg_hrrp_condition_year` | Keep 5 FY 2027 rows flagged as penalized that have no DRG payment ratio (they add $0 to the penalty). | All are Kaiser hospitals in California (CCNs 050137, 050677, 050690, 050767). CMS notes a ratio can be missing when a hospital's eligible discharges are Medicare Advantage only, because the payment weight uses fee-for-service claims. Treated as 0 in the formula, which still reproduces CMS's factor. | 5 rows |
| 13 | `stg_hrrp_condition_year` | Keep 277 FY 2027 rows that have discharges but no DRG payment ratio. | Same reason as #12 (mostly MA-only volumes). They do not affect the penalty. Up from 5 in FY 2026, most likely because FY 2027 is the first year ERRs include MA patients. | 277 rows (FY27), 5 (FY26) |
| 14 | `04_tests.sql` | Penalty-flag test uses `ERR >= peer median`, not `>`. | 8 flagged rows have ERR equal to the peer median at the 4 published decimals; CMS compares unrounded values. | 8 rows (4 per year) |
| 15 | `stg_readmission_rates_fy2026` | Map measure names to short condition codes (`READM-30-HIP-KNEE-HRRP` → `THA_TKA`). | Same codes as the supplemental file so the two join. | 18,330 rows |
| 16 | `stg_readmission_rates_fy2026` | `"N/A"` and `"Too Few to Report"` → NULL. | CMS suppresses counts when readmissions are under 11 (privacy). | discharges NULL: 10,088; readmissions NULL: 10,293 (3,683 "Too Few to Report" + 6,610 "N/A"); ERR NULL: 6,610 |
| 17 | `stg_readmission_rates_fy2026` | Keep rows where discharges are suppressed but ERR and rates are published. | The ratio is still valid and used by CMS; only the count is hidden. Excess-readmission *counts* cannot be computed for these rows and are reported as unknown. | 3,683 rows |
| 18 | `stg_readmission_rates_fy2026` | Rates divided by 100 (15.3 → 0.153). | Store as fractions, consistent with every other rate. | 11,720 non-null rates |
| 19 | `stg_readmission_rates_fy2026` | Keep `footnote_code` (1 = too few cases, 5 = not available, 7 = no cases met criteria, 29 = partial period due to an approved exception). | Explains every NULL; lets the dashboard show *why* a value is missing. | 6,987 rows have a footnote |
| 20 | `stg_hospital_info` | `"Not Available"` overall star rating → NULL. | Mostly critical-access, psychiatric and other hospitals CMS does not rate. | 2,269 of 5,435 |
| 21 | `stg_hcahps_star` | `"Not Available"` patient-survey star rating → NULL. | Too few completed surveys. | 1,606 of 4,787 |
| 22 | `stg_medicare_inpatient_2024` | Blank dual-eligible beneficiary count → NULL. | CMS suppresses cells under 11. | 145 of 3,044 |
| 23 | `stg_ipps_impact_fy2027` | Drop 8 empty rows at the end of the file. | Blank lines in the CMS export. | 8 rows |
| 24 | `stg_ipps_impact_fy2027` | Decode provider type (0 → IPPS, 7 → Rural Referral Center, 16 → Sole Community Hospital, ...) and ownership (G/P/V/X). | Codes taken from the impact file's variable description sheet. | 3,075 rows |
| 25 | `stg_ipps_impact_fy2027` | Blank outlier share → NULL. | Not every hospital has outlier payments estimated. | 69 rows |
| 26 | all `stg_*` | CCN left-padded to 6 characters and kept as text. | One consistent join key. Test `ccn_format` checks every table. | 0 needed padding (all already 6 characters) |

## Join coverage

Starting from the 2,912 hospitals in the FY 2027 HRRP supplemental file (the hospitals that
actually face a penalty decision):

| Joined file | Matched | Unmatched | What we do with unmatched hospitals |
|-------------|--------:|----------:|-------------------------------------|
| Hospital General Information | 2,911 | 1 (`420117`) | Keep; name and location unknown. |
| FY 2027 IPPS impact file | 2,903 | 9 | Keep; size and teaching fields NULL. |
| HCAHPS star rating | 2,911 | 1 | Keep; star rating NULL. |
| Medicare Inpatient by Provider, 2024 | 2,892 | 20 | Keep; **no dollar estimate** (never $0). |
| FY 2026 HRRP supplemental | 2,894 | 18 | Keep; no year-over-year change. |
| FY 2026 rates file | 2,910 | 2 | Keep; no rates or counts. |

## Checks that passed

The strongest single check: for every hospital in both years, rebuilding the payment adjustment
factor from the condition rows with CMS's published formula reproduces the factor CMS published,
within the 0.0001 rounding of the published inputs (2,945 of 2,945 in FY 2026; 2,912 of 2,912 in
FY 2027). This proves the reshape, the NULL handling and the penalty flags are all correct.
