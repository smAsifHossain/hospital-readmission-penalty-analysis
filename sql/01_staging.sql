-- 01_staging.sql
-- Staging layer: one clean table per source.
--
-- What happens here (each step is listed with row counts in docs/03_cleaning_log.md):
--   * Rename columns to short snake_case names.
--   * Pad hospital IDs (CCNs) to 6 characters and keep them as TEXT, never numbers.
--   * Turn CMS "no value" markers ("N/A", "Not Available", "Too Few to Report", ".", blank)
--     into NULL. They mean "unknown", not zero, so they must never be counted as 0.
--   * Strip thousands separators ("1,110") and percent signs ("0.04%") before casting.
--   * Drop non-data rows (title/footer lines CMS leaves in its text exports).
--   * Reshape wide files to long format: one row per hospital x condition.

------------------------------------------------------------------------------------------
-- Helper macros
------------------------------------------------------------------------------------------

-- Every "no value" marker CMS uses in these files, mapped to NULL.
CREATE OR REPLACE MACRO cms_null(x) AS
    CASE WHEN trim(x) IN ('', '.', 'N/A', 'NA', 'Not Available', 'Not Applicable', 'Too Few to Report')
         THEN NULL ELSE trim(x) END;

-- Text -> number. Removes "," and "%" first. A value that still fails to parse becomes NULL,
-- and 04_tests.sql checks that this never happens to a real value (so nothing is lost silently).
CREATE OR REPLACE MACRO cms_num(x) AS
    TRY_CAST(replace(replace(cms_null(x), ',', ''), '%', '') AS DOUBLE);

-- CCN: CMS Certification Number, the 6-character hospital ID used to join every file.
CREATE OR REPLACE MACRO ccn(x) AS lpad(trim(x), 6, '0');

------------------------------------------------------------------------------------------
-- 1. HRRP supplemental files (FY 2026 and FY 2027): the official penalty inputs.
------------------------------------------------------------------------------------------

-- Both years have identical columns, so stack them and tag each row with its fiscal year.
-- Rows whose first column is not a 6-digit CCN are the "End of worksheet" footer: dropped.
CREATE OR REPLACE TEMP VIEW _supplemental_both_years AS
SELECT 2027 AS fiscal_year, * EXCLUDE (column36) FROM raw_hrrp_supplemental_fy2027
WHERE regexp_matches(trim("Hospital CCN"), '^[0-9A-Z]{6}$')
UNION ALL
SELECT 2026 AS fiscal_year, * EXCLUDE (column36) FROM raw_hrrp_supplemental_fy2026
WHERE regexp_matches(trim("Hospital CCN"), '^[0-9A-Z]{6}$');

-- 1a. One row per hospital per fiscal year: the hospital's overall penalty.
CREATE OR REPLACE TABLE stg_hrrp_hospital_year AS
SELECT
    fiscal_year,
    ccn("Hospital CCN")                                   AS ccn,
    cms_num("Payment adjustment factor")                  AS payment_adjustment_factor, -- e.g. 0.9950
    cms_num("Payment reduction percentage") / 100         AS payment_reduction_rate,    -- "0.50%" -> 0.0050
    cms_num("Dual proportion")                            AS dual_proportion,           -- share of dual-eligible stays
    CAST(cms_num("Peer group assignment") AS INTEGER)     AS peer_group,                -- 1 (fewest duals) .. 5 (most)
    cms_num("Neutrality modifier")                        AS neutrality_modifier
FROM _supplemental_both_years;

-- 1b. One row per hospital per condition per fiscal year (wide -> long with UNPIVOT).
CREATE OR REPLACE TABLE stg_hrrp_condition_year AS
WITH long AS (
    -- INCLUDE NULLS keeps hospitals with no cases for a condition (otherwise UNPIVOT drops them).
    SELECT *
    FROM _supplemental_both_years
    UNPIVOT INCLUDE NULLS (
        (discharges_txt, err_txt, peer_median_txt, penalty_txt, drg_ratio_txt)
        FOR condition_code IN (
            ("Number of eligible discharges for AMI", "ERR for AMI", "Peer group median ERR for AMI",
             "Penalty indicator for AMI", "DRG payment ratio for AMI") AS 'AMI',
            ("Number of eligible discharges for COPD", "ERR for COPD", "Peer group median ERR for COPD",
             "Penalty indicator for COPD", "DRG payment ratio for COPD") AS 'COPD',
            ("Number of eligible discharges for HF", "ERR for HF", "Peer group median ERR for HF",
             "Penalty indicator for HF", "DRG payment ratio for HF") AS 'HF',
            ("Number of eligible discharges for pneumonia", "ERR for pneumonia", "Peer group median ERR for pneumonia",
             "Penalty indicator for pneumonia", "DRG payment ratio for pneumonia") AS 'PN',
            ("Number of eligible discharges for CABG", "ERR for CABG", "Peer group median ERR for CABG",
             "Penalty indicator for CABG", "DRG payment ratio for CABG") AS 'CABG',
            ("Number of eligible discharges for THA/TKA", "ERR for THA/TKA", "Peer group median ERR for THA/TKA",
             "Penalty indicator for THA/TKA", "DRG payment ratio for THA/TKA") AS 'THA_TKA'
        )
    )
)
SELECT
    fiscal_year,
    ccn("Hospital CCN")                                AS ccn,
    condition_code,
    CAST(cms_num(discharges_txt) AS INTEGER)           AS eligible_discharges, -- "." = no cases -> NULL
    cms_num(err_txt)                                   AS err,                 -- excess readmission ratio
    cms_num(peer_median_txt)                           AS peer_median_err,     -- the bar CMS compares against
    trim(penalty_txt) = 'Y'                            AS is_penalized,        -- 25+ discharges AND err > peer median
    cms_num(drg_ratio_txt)                             AS drg_payment_ratio    -- condition's weight in the formula
FROM long;

------------------------------------------------------------------------------------------
-- 2. Provider Data Catalog HRRP file (FY 2026): predicted/expected rates and readmission counts.
--    Needed because the supplemental file has ratios only, not rates or counts.
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE stg_readmission_rates_fy2026 AS
SELECT
    2026                                                     AS fiscal_year,
    ccn("Facility ID")                                       AS ccn,
    CASE "Measure Name"
        WHEN 'READM-30-AMI-HRRP'      THEN 'AMI'
        WHEN 'READM-30-COPD-HRRP'     THEN 'COPD'
        WHEN 'READM-30-HF-HRRP'       THEN 'HF'
        WHEN 'READM-30-PN-HRRP'       THEN 'PN'
        WHEN 'READM-30-CABG-HRRP'     THEN 'CABG'
        WHEN 'READM-30-HIP-KNEE-HRRP' THEN 'THA_TKA'
    END                                                      AS condition_code,
    CAST(cms_num("Number of Discharges") AS INTEGER)         AS discharges,
    CAST(cms_num("Number of Readmissions") AS INTEGER)       AS readmissions,       -- "Too Few to Report" -> NULL
    cms_num("Excess Readmission Ratio")                      AS err,
    cms_num("Predicted Readmission Rate") / 100              AS predicted_rate,     -- 15.3 -> 0.153
    cms_num("Expected Readmission Rate") / 100               AS expected_rate,
    CAST(cms_null("Footnote") AS INTEGER)                    AS footnote_code,
    strptime("Start Date", '%m/%d/%Y')::DATE                 AS period_start,
    strptime("End Date", '%m/%d/%Y')::DATE                   AS period_end
FROM raw_hrrp_hospital_rates_fy2026;

------------------------------------------------------------------------------------------
-- 3. Hospital General Information: who and where each hospital is.
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE stg_hospital_info AS
SELECT
    ccn("Facility ID")                                       AS ccn,
    trim("Facility Name")                                    AS hospital_name,
    trim("Address")                                          AS address,
    trim("City/Town")                                        AS city,
    trim("State")                                            AS state,
    lpad(trim("ZIP Code"), 5, '0')                           AS zip5,
    trim("County/Parish")                                    AS county,
    trim("Hospital Type")                                    AS hospital_type,
    trim("Hospital Ownership")                               AS ownership,
    trim("Emergency Services") = 'Yes'                       AS has_emergency_services,
    CAST(cms_num("Hospital overall rating") AS INTEGER)      AS overall_star_rating   -- 1-5; "Not Available" -> NULL
FROM raw_hospital_general_info;

------------------------------------------------------------------------------------------
-- 4. Medicare Inpatient Hospitals by Provider (calendar year 2024): FFS volume and dollars.
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE stg_medicare_inpatient_2024 AS
SELECT
    ccn(Rndrng_Prvdr_CCN)                    AS ccn,
    trim(Rndrng_Prvdr_Org_Name)              AS hospital_name,
    trim(Rndrng_Prvdr_State_Abrvtn)          AS state,
    CAST(cms_num(Tot_Benes) AS INTEGER)      AS total_beneficiaries,
    CAST(cms_num(Tot_Dschrgs) AS INTEGER)    AS total_discharges,
    cms_num(Tot_Submtd_Cvrd_Chrg)            AS total_covered_charges_usd,   -- list-price charges, not money paid
    cms_num(Tot_Pymt_Amt)                    AS total_payment_usd,           -- all payers for these stays
    cms_num(Tot_Mdcr_Pymt_Amt)               AS total_medicare_payment_usd,  -- Medicare's share only
    CAST(cms_num(Bene_Dual_Cnt) AS INTEGER)  AS dual_beneficiaries,          -- suppressed when < 11 -> NULL
    cms_num(Bene_Avg_Risk_Scre)              AS avg_hcc_risk_score
FROM raw_medicare_inpatient_2024;

------------------------------------------------------------------------------------------
-- 5. FY 2027 IPPS impact file: size, teaching, safety-net and payment add-on factors.
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE stg_ipps_impact_fy2027 AS
SELECT
    ccn("Provider Number")                              AS ccn,
    trim("Name")                                        AS hospital_name,
    CAST(cms_num("Region") AS INTEGER)                  AS census_region_code,   -- 3 = East North Central (incl. IL)
    trim("URGEO")                                       AS urban_rural,          -- LURBAN / OURBAN / RURAL
    CAST(cms_num("Beds") AS INTEGER)                    AS beds,
    cms_num("Average Daily Census")                     AS average_daily_census,
    cms_num("Resident to Bed Ratio")                    AS resident_to_bed_ratio, -- teaching intensity
    cms_num("DSHPCT")                                   AS dsh_patient_pct,       -- low-income patient share
    cms_num("TCHOP")                                    AS ime_operating_factor,  -- teaching add-on (share of base)
    cms_num("DSHOPP")                                   AS dsh_operating_factor,  -- safety-net add-on (share of base)
    cms_num("OUTFACT_F")                                AS outlier_share,         -- outliers as share of operating pay
    CAST(cms_num("Provider Type") AS INTEGER)           AS provider_type_code,
    CASE CAST(cms_num("Provider Type") AS INTEGER)
        WHEN 0  THEN 'IPPS'
        WHEN 7  THEN 'Rural Referral Center'
        WHEN 8  THEN 'Indian Health Service'
        WHEN 14 THEN 'Medicare Dependent Hospital'
        WHEN 15 THEN 'MDH/RRC'
        WHEN 16 THEN 'Sole Community Hospital'
        WHEN 17 THEN 'SCH/RRC'
        WHEN 21 THEN 'Essential Access Community Hospital'
        WHEN 22 THEN 'EACH/RRC'
    END                                                 AS provider_type,
    CASE trim("Ownership Control Type")
        WHEN 'G' THEN 'Government' WHEN 'P' THEN 'Proprietary'
        WHEN 'V' THEN 'Voluntary'  WHEN 'X' THEN 'Unknown'
    END                                                 AS ownership_control,
    cms_num("Medicare Percentage")                      AS medicare_days_pct,
    cms_num("Proxy Readmission Adjustment Factor")      AS proxy_readmission_factor
FROM raw_ipps_impact_fy2027
WHERE "Provider Number" IS NOT NULL;   -- 8 blank trailing rows in the CMS export

------------------------------------------------------------------------------------------
-- 6. HCAHPS summary star rating (patient experience, survey year 2025).
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE stg_hcahps_star AS
SELECT
    ccn("Facility ID")                                        AS ccn,
    CAST(cms_num("Patient Survey Star Rating") AS INTEGER)    AS patient_survey_star_rating, -- 1-5 or NULL
    CAST(cms_num("Number of Completed Surveys") AS INTEGER)   AS completed_surveys,
    cms_num("Survey Response Rate Percent") / 100             AS survey_response_rate,
    strptime("Start Date", '%m/%d/%Y')::DATE                  AS period_start,
    strptime("End Date", '%m/%d/%Y')::DATE                    AS period_end
FROM raw_hcahps_star_rating;
