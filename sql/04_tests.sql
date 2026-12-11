-- 04_tests.sql
-- Data tests. Each query returns ONE row: (test_name, failures).
-- A test passes when failures = 0. scripts/build_database.py runs every test and stops the
-- build if any fails, so a bad number can never reach the dashboard unnoticed.
--
-- Each query starts on the line after a test marker comment (dash dash at-sign "test").
-- The build script splits the file on that marker, so keep one before every query.

-- @test
-- Row counts reconcile: every data row in a raw file reaches staging (no rows lost).
SELECT 'row_count_supplemental_fy2027' AS test_name,
       abs((SELECT count(*) FROM raw_hrrp_supplemental_fy2027 WHERE "Hospital CCN" <> 'End of worksheet')
         - (SELECT count(*) FROM stg_hrrp_hospital_year WHERE fiscal_year = 2027)) AS failures
-- @test
SELECT 'row_count_supplemental_fy2026',
       abs((SELECT count(*) FROM raw_hrrp_supplemental_fy2026 WHERE "Hospital CCN" <> 'End of worksheet')
         - (SELECT count(*) FROM stg_hrrp_hospital_year WHERE fiscal_year = 2026))
-- @test
-- Wide -> long reshape: exactly 6 condition rows per hospital per year.
SELECT 'six_conditions_per_hospital',
       (SELECT count(*) FROM (SELECT fiscal_year, ccn FROM stg_hrrp_condition_year
                              GROUP BY ALL HAVING count(*) <> 6))
-- @test
SELECT 'row_count_rates_fy2026',
       abs((SELECT count(*) FROM raw_hrrp_hospital_rates_fy2026) - (SELECT count(*) FROM stg_readmission_rates_fy2026))
-- @test
SELECT 'row_count_hospital_info',
       abs((SELECT count(*) FROM raw_hospital_general_info) - (SELECT count(*) FROM stg_hospital_info))
-- @test
SELECT 'row_count_medicare_inpatient',
       abs((SELECT count(*) FROM raw_medicare_inpatient_2024) - (SELECT count(*) FROM stg_medicare_inpatient_2024))
-- @test
SELECT 'row_count_hcahps',
       abs((SELECT count(*) FROM raw_hcahps_star_rating) - (SELECT count(*) FROM stg_hcahps_star))

-- @test
-- Primary keys are unique.
SELECT 'unique_hrrp_hospital_year',
       (SELECT count(*) - count(DISTINCT (fiscal_year, ccn)) FROM stg_hrrp_hospital_year)
-- @test
SELECT 'unique_hrrp_condition_year',
       (SELECT count(*) - count(DISTINCT (fiscal_year, ccn, condition_code)) FROM stg_hrrp_condition_year)
-- @test
SELECT 'unique_rates_fy2026',
       (SELECT count(*) - count(DISTINCT (ccn, condition_code)) FROM stg_readmission_rates_fy2026)
-- @test
SELECT 'unique_hospital_info',     (SELECT count(*) - count(DISTINCT ccn) FROM stg_hospital_info)
-- @test
SELECT 'unique_medicare_inpatient', (SELECT count(*) - count(DISTINCT ccn) FROM stg_medicare_inpatient_2024)
-- @test
SELECT 'unique_ipps_impact',       (SELECT count(*) - count(DISTINCT ccn) FROM stg_ipps_impact_fy2027)
-- @test
SELECT 'unique_hcahps',            (SELECT count(*) - count(DISTINCT ccn) FROM stg_hcahps_star)

-- @test
-- CCNs are 6 characters (digits or capital letters) in every table.
SELECT 'ccn_format',
       (SELECT count(*) FROM (
            SELECT ccn FROM stg_hrrp_hospital_year UNION ALL
            SELECT ccn FROM stg_readmission_rates_fy2026 UNION ALL
            SELECT ccn FROM stg_hospital_info UNION ALL
            SELECT ccn FROM stg_medicare_inpatient_2024 UNION ALL
            SELECT ccn FROM stg_ipps_impact_fy2027 UNION ALL
            SELECT ccn FROM stg_hcahps_star)
        WHERE NOT regexp_matches(ccn, '^[0-9A-Z]{6}$'))

-- @test
-- No silent parse failures: a raw value that is NOT a "no value" marker must become a number.
-- (cms_num uses TRY_CAST, which would turn an unexpected format into NULL without this check.)
SELECT 'no_lost_numbers_supplemental',
       (SELECT count(*) FROM raw_hrrp_supplemental_fy2027
        WHERE "Hospital CCN" <> 'End of worksheet'
          AND ((cms_null("Payment adjustment factor") IS NOT NULL AND cms_num("Payment adjustment factor") IS NULL)
            OR (cms_null("ERR for HF") IS NOT NULL AND cms_num("ERR for HF") IS NULL)
            OR (cms_null("Number of eligible discharges for HF") IS NOT NULL
                AND cms_num("Number of eligible discharges for HF") IS NULL)))
-- @test
SELECT 'no_lost_numbers_rates',
       (SELECT count(*) FROM raw_hrrp_hospital_rates_fy2026
        WHERE (cms_null("Number of Discharges") IS NOT NULL AND cms_num("Number of Discharges") IS NULL)
           OR (cms_null("Number of Readmissions") IS NOT NULL AND cms_num("Number of Readmissions") IS NULL)
           OR (cms_null("Predicted Readmission Rate") IS NOT NULL AND cms_num("Predicted Readmission Rate") IS NULL)
           OR (cms_null("Expected Readmission Rate") IS NOT NULL AND cms_num("Expected Readmission Rate") IS NULL))
-- @test
SELECT 'no_lost_numbers_medicare_payments',
       (SELECT count(*) FROM raw_medicare_inpatient_2024
        WHERE (cms_null(Tot_Mdcr_Pymt_Amt) IS NOT NULL AND cms_num(Tot_Mdcr_Pymt_Amt) IS NULL)
           OR (cms_null(Tot_Dschrgs) IS NOT NULL AND cms_num(Tot_Dschrgs) IS NULL))
-- @test
SELECT 'no_lost_numbers_impact',
       (SELECT count(*) FROM raw_ipps_impact_fy2027
        WHERE "Provider Number" IS NOT NULL
          AND ((cms_null("Beds") IS NOT NULL AND cms_num("Beds") IS NULL)
            OR (cms_null("TCHOP") IS NOT NULL AND cms_num("TCHOP") IS NULL)
            OR (cms_null("DSHOPP") IS NOT NULL AND cms_num("DSHOPP") IS NULL)))
-- @test
SELECT 'no_lost_numbers_star_ratings',
       (SELECT count(*) FROM raw_hospital_general_info
        WHERE cms_null("Hospital overall rating") IS NOT NULL AND cms_num("Hospital overall rating") IS NULL)
     + (SELECT count(*) FROM raw_hcahps_star_rating
        WHERE cms_null("Patient Survey Star Rating") IS NOT NULL AND cms_num("Patient Survey Star Rating") IS NULL)

-- @test
-- Value ranges that CMS guarantees.
SELECT 'paf_between_0_97_and_1',
       (SELECT count(*) FROM stg_hrrp_hospital_year
        WHERE payment_adjustment_factor IS NULL OR payment_adjustment_factor NOT BETWEEN 0.97 AND 1.0)
-- @test
SELECT 'reduction_rate_equals_1_minus_paf',
       (SELECT count(*) FROM stg_hrrp_hospital_year
        WHERE abs(payment_reduction_rate - (1 - payment_adjustment_factor)) > 0.00005)
-- @test
SELECT 'peer_group_1_to_5',
       (SELECT count(*) FROM stg_hrrp_hospital_year WHERE peer_group NOT BETWEEN 1 AND 5 OR peer_group IS NULL)
-- @test
SELECT 'err_plausible_range',
       (SELECT count(*) FROM stg_hrrp_condition_year WHERE err NOT BETWEEN 0.3 AND 3.0)
     + (SELECT count(*) FROM stg_readmission_rates_fy2026 WHERE err NOT BETWEEN 0.3 AND 3.0)
-- @test
SELECT 'rates_between_0_and_1',
       (SELECT count(*) FROM stg_readmission_rates_fy2026
        WHERE predicted_rate NOT BETWEEN 0 AND 1 OR expected_rate NOT BETWEEN 0 AND 1)
-- @test
SELECT 'star_ratings_1_to_5',
       (SELECT count(*) FROM stg_hospital_info WHERE overall_star_rating NOT BETWEEN 1 AND 5)
     + (SELECT count(*) FROM stg_hcahps_star WHERE patient_survey_star_rating NOT BETWEEN 1 AND 5)
-- @test
SELECT 'payments_not_negative',
       (SELECT count(*) FROM stg_medicare_inpatient_2024
        WHERE total_medicare_payment_usd < 0 OR total_discharges <= 0)

-- @test
-- CMS's own rule for the penalty flag: Y only with 25+ discharges and ERR above the peer median.
-- ">=" not ">": CMS compares unrounded values, and 8 flagged rows have an ERR that equals the
-- median once both are rounded to the 4 published decimals (see cleaning log).
SELECT 'penalty_flag_follows_cms_rule',
       (SELECT count(*) FROM stg_hrrp_condition_year
        WHERE is_penalized AND NOT (eligible_discharges >= 25 AND err >= peer_median_err))
-- @test
-- The strongest check: rebuild every hospital's payment adjustment factor from its condition rows
-- with CMS's published formula, and compare it with the factor CMS published.
--   factor = 1 - min(3%, neutrality_modifier * SUM over flagged conditions of
--                         DRG_payment_ratio * (ERR - peer_median_ERR))
-- Inputs are published to 4 decimals, so we allow a rounding gap of 0.0001.
SELECT 'cms_penalty_formula_reproduces_paf',
       (SELECT count(*) FROM (
            SELECT h.fiscal_year, h.ccn,
                   any_value(h.payment_adjustment_factor) AS paf_published,
                   1 - least(0.03, any_value(h.neutrality_modifier) *
                       coalesce(sum(CASE WHEN c.is_penalized
                                         THEN coalesce(c.drg_payment_ratio, 0) * (c.err - c.peer_median_err) END), 0))
                       AS paf_rebuilt
            FROM stg_hrrp_hospital_year h
            JOIN stg_hrrp_condition_year c USING (fiscal_year, ccn)
            GROUP BY h.fiscal_year, h.ccn)
        WHERE abs(paf_published - paf_rebuilt) > 0.0001)

-- ======================== Model (02_model.sql) ========================

-- @test
SELECT 'unique_dim_hospital', (SELECT count(*) - count(DISTINCT ccn) FROM dim_hospital)
-- @test
SELECT 'unique_fact_penalty', (SELECT count(*) - count(DISTINCT (ccn, fiscal_year)) FROM fact_penalty)
-- @test
SELECT 'unique_fact_readmission',
       (SELECT count(*) - count(DISTINCT (ccn, condition_code, fiscal_year)) FROM fact_readmission)
-- @test
-- Referential integrity: every fact row points to a real dimension row (no orphans).
SELECT 'fk_facts_to_dim_hospital',
       (SELECT count(*) FROM fact_penalty           WHERE ccn NOT IN (SELECT ccn FROM dim_hospital))
     + (SELECT count(*) FROM fact_readmission       WHERE ccn NOT IN (SELECT ccn FROM dim_hospital))
     + (SELECT count(*) FROM fact_medicare_payments WHERE ccn NOT IN (SELECT ccn FROM dim_hospital))
-- @test
SELECT 'fk_fact_readmission_to_dim_condition',
       (SELECT count(*) FROM fact_readmission WHERE condition_code NOT IN (SELECT condition_code FROM dim_condition))
-- @test
-- The condition-level penalty rates add up to the hospital's published cut (within rounding).
SELECT 'condition_rates_sum_to_hospital_rate',
       (SELECT count(*) FROM (
            SELECT p.ccn, p.fiscal_year, any_value(p.payment_reduction_rate) AS published,
                   sum(f.penalty_rate) AS rebuilt
            FROM fact_penalty p JOIN fact_readmission f USING (ccn, fiscal_year)
            GROUP BY ALL)
        WHERE abs(published - rebuilt) > 0.0001)
-- @test
-- Condition dollars add up to the hospital's estimated dollars.
SELECT 'condition_dollars_sum_to_hospital_dollars',
       (SELECT count(*) FROM (
            SELECT p.ccn, p.fiscal_year, any_value(p.est_penalty_usd) AS hosp, sum(f.est_penalty_usd) AS cond
            FROM fact_penalty p JOIN fact_readmission f USING (ccn, fiscal_year)
            WHERE p.est_penalty_usd > 0 GROUP BY ALL)
        WHERE abs(hosp - cond) > 1)
-- @test
-- Headline estimate is never above the upper bound, and the base share is a valid fraction.
SELECT 'estimate_within_bounds',
       (SELECT count(*) FROM fact_penalty WHERE est_penalty_usd > est_penalty_upper_usd + 0.01)
     + (SELECT count(*) FROM dim_hospital WHERE base_operating_share NOT BETWEEN 0 AND 1)
-- @test
-- All 8 "our system" hospitals are in the FY 2027 program and have a dollar estimate.
SELECT 'our_system_complete',
       8 - (SELECT count(*) FROM fact_penalty p JOIN dim_hospital d USING (ccn)
            WHERE d.is_our_system AND p.fiscal_year = 2027 AND p.est_penalty_usd IS NOT NULL)
