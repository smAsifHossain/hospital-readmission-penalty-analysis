-- 02_model.sql
-- Star schema for analysis and Power BI.
--
--   dim_hospital ─┬─< fact_penalty      (hospital x fiscal year: the overall cut and its dollars)
--                 └─< fact_readmission  (hospital x condition x fiscal year: what drives the cut)
--   dim_condition ──< fact_readmission
--   dim_hospital ──── fact_medicare_payments (hospital, calendar 2024: the dollar base)
--
-- Why a star schema: Power BI works best with narrow fact tables of numbers joined to
-- descriptive dimension tables by one key. Filters (state, size, condition) live in the
-- dimensions, so every measure respects every slicer without extra DAX.

------------------------------------------------------------------------------------------
-- Reference: the fictional client's hospitals ("our system").
-- The client is made up; these hospitals and their data are real. They were picked to span
-- the segments the analysis compares (size, teaching status, ownership, county, peer group),
-- not for having the biggest penalties. Rationale per hospital is in docs/01_project_brief.md.
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE ref_our_system (ccn VARCHAR PRIMARY KEY, role VARCHAR);
INSERT INTO ref_our_system VALUES
    ('140276', 'Academic flagship: major teaching, large'),
    ('140124', 'Public safety-net teaching hospital'),
    ('140252', 'Large community hospital, non-teaching'),
    ('140062', 'Mid-size community hospital'),
    ('140242', 'Mid-size suburban hospital (internal best-practice benchmark)'),
    ('140200', 'Mid-size suburban hospital, for-profit'),
    ('140291', 'Small suburban hospital'),
    ('140084', 'Small for-profit hospital, high-poverty area');

-- Illinois counties in the Chicago metro area (CBSA 16984, Illinois part).
CREATE OR REPLACE TABLE ref_chicago_metro_county (county VARCHAR PRIMARY KEY);
INSERT INTO ref_chicago_metro_county VALUES
    ('COOK'), ('DU PAGE'), ('LAKE'), ('WILL'), ('KANE'), ('MCHENRY'), ('KENDALL'), ('DEKALB'), ('GRUNDY');

------------------------------------------------------------------------------------------
-- dim_condition: the 6 HRRP conditions.
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_condition AS
SELECT * FROM (VALUES
    ('AMI',     'Heart attack (AMI)',              'Medical',  1),
    ('HF',      'Heart failure',                   'Medical',  2),
    ('PN',      'Pneumonia',                       'Medical',  3),
    ('COPD',    'COPD',                            'Medical',  4),
    ('CABG',    'Bypass surgery (CABG)',           'Surgical', 5),
    ('THA_TKA', 'Hip/knee replacement (THA/TKA)',  'Surgical', 6)
) AS t(condition_code, condition_name, condition_type, sort_order);

------------------------------------------------------------------------------------------
-- dim_hospital: one row per hospital that appears in either HRRP year.
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_hospital AS
WITH hrrp_hospitals AS (
    SELECT DISTINCT ccn FROM stg_hrrp_hospital_year
)
SELECT
    h.ccn,
    coalesce(i.hospital_name, upper(x.hospital_name), upper(m.hospital_name)) AS hospital_name,
    i.city,
    coalesce(i.state, m.state)                                       AS state,
    i.county,
    i.zip5,
    i.hospital_type,
    i.ownership,
    -- 12 CMS ownership labels collapsed into 4 groups that are big enough to compare.
    CASE
        WHEN i.ownership LIKE 'Voluntary non-profit%'             THEN 'Non-profit'
        WHEN i.ownership IN ('Proprietary', 'Physician')          THEN 'For-profit'
        WHEN i.ownership LIKE 'Government%' OR i.ownership IN ('Veterans Health Administration',
             'Department of Defense', 'Tribal')                   THEN 'Government'
        ELSE 'Unknown'
    END                                                              AS ownership_group,
    i.has_emergency_services,
    i.overall_star_rating,
    s.patient_survey_star_rating,
    x.beds,
    CASE
        WHEN x.beds IS NULL THEN 'Unknown'
        WHEN x.beds < 100   THEN '1. Small (<100 beds)'
        WHEN x.beds < 300   THEN '2. Medium (100-299)'
        WHEN x.beds < 500   THEN '3. Large (300-499)'
        ELSE                     '4. Very large (500+)'
    END                                                              AS bed_size_band,
    x.resident_to_bed_ratio,
    -- Teaching intensity: the usual cut-off for "major teaching" is 0.25 residents per bed.
    CASE
        WHEN x.resident_to_bed_ratio IS NULL THEN 'Unknown'
        WHEN x.resident_to_bed_ratio = 0     THEN 'Non-teaching'
        WHEN x.resident_to_bed_ratio < 0.25  THEN 'Minor teaching'
        ELSE                                      'Major teaching'
    END                                                              AS teaching_status,
    x.urban_rural,
    x.dsh_patient_pct,
    x.provider_type,
    -- Share of Medicare inpatient payments that is base operating DRG money (what HRRP cuts):
    -- strip the teaching (IME), safety-net (DSH) and outlier add-ons. See docs/04_methodology.md.
    1 / (1 + x.ime_operating_factor + x.dsh_operating_factor + coalesce(x.outlier_share, 0))
                                                                     AS base_operating_share,
    coalesce(i.state, m.state) = 'IL'                                AS is_illinois,
    coalesce(i.state = 'IL' AND i.county IN (SELECT county FROM ref_chicago_metro_county), false)
                                                                     AS is_chicago_metro,
    o.ccn IS NOT NULL                                                AS is_our_system,
    o.role                                                           AS our_system_role
FROM hrrp_hospitals h
LEFT JOIN stg_hospital_info           i USING (ccn)
LEFT JOIN stg_ipps_impact_fy2027      x USING (ccn)
LEFT JOIN stg_hcahps_star             s USING (ccn)
LEFT JOIN stg_medicare_inpatient_2024 m USING (ccn)
LEFT JOIN ref_our_system              o USING (ccn);

------------------------------------------------------------------------------------------
-- fact_medicare_payments: Medicare FFS inpatient volume and dollars, calendar 2024.
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE fact_medicare_payments AS
SELECT
    m.ccn,
    2024                                              AS payment_year,
    m.total_discharges,
    m.total_beneficiaries,
    m.total_medicare_payment_usd,
    m.total_medicare_payment_usd * d.base_operating_share AS est_base_operating_payment_usd
FROM stg_medicare_inpatient_2024 m
JOIN dim_hospital d USING (ccn);   -- only hospitals in the HRRP program

------------------------------------------------------------------------------------------
-- fact_readmission: hospital x condition x fiscal year, with each condition's exact share
-- of the hospital's penalty (from CMS's formula, rebuilt and tested in 04_tests.sql).
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE fact_readmission AS
WITH terms AS (
    SELECT
        c.*,
        h.neutrality_modifier,
        -- This condition's term in CMS's formula (share of base payments withheld, before the 3% cap).
        CASE WHEN c.is_penalized
             THEN h.neutrality_modifier * coalesce(c.drg_payment_ratio, 0) * (c.err - c.peer_median_err)
             ELSE 0 END                                       AS penalty_rate_uncapped
    FROM stg_hrrp_condition_year c
    JOIN stg_hrrp_hospital_year h USING (fiscal_year, ccn)
),
hospital_totals AS (
    SELECT fiscal_year, ccn, sum(penalty_rate_uncapped) AS total_uncapped
    FROM terms GROUP BY ALL
)
SELECT
    t.ccn,
    t.condition_code,
    t.fiscal_year,
    t.eligible_discharges,
    t.eligible_discharges >= 25                               AS is_eligible,       -- enough cases to count
    t.err,
    t.peer_median_err,
    t.err - t.peer_median_err                                 AS err_gap_vs_peers,  -- > 0 = worse than peers
    t.is_penalized,
    t.drg_payment_ratio,
    t.penalty_rate_uncapped,
    -- If the hospital hits the 3% cap, scale every condition down by the same factor.
    t.penalty_rate_uncapped * least(1, 0.03 / nullif(ht.total_uncapped, 0)) AS penalty_rate,
    t.penalty_rate_uncapped / nullif(ht.total_uncapped, 0)    AS share_of_hospital_penalty,
    -- FY 2026 only: rates and counts from the Provider Data Catalog file.
    r.discharges                                              AS pdc_discharges,
    r.readmissions                                            AS pdc_readmissions,
    r.predicted_rate,
    r.expected_rate,
    -- Readmissions above what an average hospital would have had with the same patients.
    r.discharges * (r.predicted_rate - r.expected_rate)       AS excess_readmissions,
    r.footnote_code
FROM terms t
JOIN hospital_totals ht USING (fiscal_year, ccn)
LEFT JOIN stg_readmission_rates_fy2026 r
       ON r.ccn = t.ccn AND r.condition_code = t.condition_code AND t.fiscal_year = r.fiscal_year;

------------------------------------------------------------------------------------------
-- fact_penalty: one row per hospital per fiscal year, with the estimated dollars.
------------------------------------------------------------------------------------------
CREATE OR REPLACE TABLE fact_penalty AS
WITH condition_summary AS (
    SELECT fiscal_year, ccn,
           count(*) FILTER (WHERE is_eligible)   AS conditions_eligible,
           count(*) FILTER (WHERE is_penalized)  AS conditions_penalized,
           sum(penalty_rate_uncapped)            AS penalty_rate_uncapped
    FROM fact_readmission GROUP BY ALL
)
SELECT
    h.ccn,
    h.fiscal_year,
    h.payment_adjustment_factor,
    h.payment_reduction_rate,
    h.payment_adjustment_factor < 1                    AS is_penalized,
    cs.penalty_rate_uncapped >= 0.03                   AS is_at_cap,
    h.dual_proportion,
    h.peer_group,
    h.neutrality_modifier,
    cs.conditions_eligible,
    cs.conditions_penalized,
    -- Estimated annual penalty in dollars (2024 payments as the base; see methodology).
    p.est_base_operating_payment_usd * h.payment_reduction_rate AS est_penalty_usd,       -- headline
    p.total_medicare_payment_usd     * h.payment_reduction_rate AS est_penalty_upper_usd  -- upper bound
FROM stg_hrrp_hospital_year h
JOIN condition_summary cs USING (fiscal_year, ccn)
LEFT JOIN fact_medicare_payments p USING (ccn);

-- Condition-level dollars: the hospital's estimated penalty split by each condition's share.
ALTER TABLE fact_readmission ADD COLUMN est_penalty_usd DOUBLE;
UPDATE fact_readmission f
SET est_penalty_usd = p.est_penalty_usd * coalesce(f.share_of_hospital_penalty, 0)
FROM fact_penalty p
WHERE p.ccn = f.ccn AND p.fiscal_year = f.fiscal_year;
