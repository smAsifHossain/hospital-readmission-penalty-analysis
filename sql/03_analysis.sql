-- 03_analysis.sql
-- Queries that answer each business question. Each query starts after a marker line
-- (dash dash at-sign "query" and a name), so scripts and notebooks can run them by name:
--     scripts/run_analysis.py writes each result to outputs/<name>.csv
-- All queries use FY 2027 (the current penalty year) unless they say otherwise.

-- @query q0_program_overview
-- Context: how big is HRRP, nationally and in Illinois? (GROUP BY ROLLUP adds the national total.)
SELECT
    CASE WHEN GROUPING(coalesce(d.is_illinois, false)) = 1 THEN 'All hospitals (US)'
         WHEN coalesce(d.is_illinois, false) THEN 'Illinois' ELSE 'Other states' END AS scope,
    count(*)                                                              AS hospitals,
    sum(p.is_penalized::INT)                                              AS hospitals_penalized,
    round(100.0 * avg(p.is_penalized::INT), 1)                            AS pct_penalized,
    round(100 * avg(p.payment_reduction_rate), 3)                         AS avg_cut_pct,
    round(100 * median(p.payment_reduction_rate), 3)                      AS median_cut_pct,
    sum(p.is_at_cap::INT)                                                 AS hospitals_at_3pct_cap,
    round(sum(p.est_penalty_usd) / 1e6, 1)                                AS est_penalty_musd,
    round(sum(p.est_penalty_upper_usd) / 1e6, 1)                          AS est_penalty_upper_musd
FROM fact_penalty p
JOIN dim_hospital d USING (ccn)
WHERE p.fiscal_year = 2027
-- One hospital (420117) has no state in any file, so it counts under "Other states".
GROUP BY ROLLUP (coalesce(d.is_illinois, false))
ORDER BY GROUPING(coalesce(d.is_illinois, false)) DESC, scope;

-- @query q1_condition_drivers_system
-- Q1. Which conditions push our hospitals over the bar? System total by condition.
SELECT
    c.condition_name,
    count(*) FILTER (WHERE f.is_eligible)                                 AS hospitals_eligible,
    count(*) FILTER (WHERE f.is_penalized)                                AS hospitals_penalized,
    round(sum(f.est_penalty_usd) / 1e3, 1)                                AS est_penalty_kusd,
    round(100 * sum(f.est_penalty_usd) / sum(sum(f.est_penalty_usd)) OVER (), 1) AS pct_of_system_penalty
FROM fact_readmission f
JOIN dim_hospital d  USING (ccn)
JOIN dim_condition c USING (condition_code)
WHERE d.is_our_system AND f.fiscal_year = 2027
GROUP BY c.condition_name, c.sort_order
ORDER BY est_penalty_kusd DESC;

-- @query q1_condition_drivers_by_hospital
-- Q1 detail: every our-system hospital x condition, with the gap to its peer group.
SELECT
    d.hospital_name,
    c.condition_name,
    f.eligible_discharges,
    f.err,
    f.peer_median_err,
    round(f.err_gap_vs_peers, 4)                                          AS err_gap_vs_peers,
    f.is_penalized,
    round(100 * f.share_of_hospital_penalty, 1)                           AS pct_of_hospital_penalty,
    round(f.est_penalty_usd)                                              AS est_penalty_usd
FROM fact_readmission f
JOIN dim_hospital d  USING (ccn)
JOIN dim_condition c USING (condition_code)
WHERE d.is_our_system AND f.fiscal_year = 2027
ORDER BY d.hospital_name, c.sort_order;

-- @query q1_condition_drivers_benchmark
-- Q1 benchmark: share of hospitals penalized for each condition, our system vs Chicago metro vs US.
SELECT
    c.condition_name,
    round(100.0 * avg(f.is_penalized::INT) FILTER (WHERE d.is_our_system AND f.is_eligible), 1)    AS our_system_pct_flagged,
    round(100.0 * avg(f.is_penalized::INT) FILTER (WHERE d.is_chicago_metro AND f.is_eligible), 1) AS chicago_pct_flagged,
    round(100.0 * avg(f.is_penalized::INT) FILTER (WHERE f.is_eligible), 1)                         AS us_pct_flagged,
    round(100 * sum(f.penalty_rate * fm.est_base_operating_payment_usd)
          / sum(sum(f.penalty_rate * fm.est_base_operating_payment_usd)) OVER (), 1)             AS us_pct_of_penalty_dollars
FROM fact_readmission f
JOIN dim_hospital d  USING (ccn)
JOIN dim_condition c USING (condition_code)
LEFT JOIN fact_medicare_payments fm USING (ccn)
WHERE f.fiscal_year = 2027
GROUP BY c.condition_name, c.sort_order
ORDER BY c.sort_order;

-- @query q2_penalty_dollars_by_hospital
-- Q2. How many dollars do penalties cost, per hospital, this year and last year?
-- Window functions: rank within the Chicago metro, and the year-over-year change.
WITH yearly AS (
    SELECT p.*, d.hospital_name, d.is_our_system, d.is_chicago_metro,
           LAG(p.est_penalty_usd)        OVER (PARTITION BY p.ccn ORDER BY p.fiscal_year) AS prev_est_penalty_usd,
           LAG(p.payment_reduction_rate) OVER (PARTITION BY p.ccn ORDER BY p.fiscal_year) AS prev_reduction_rate
    FROM fact_penalty p JOIN dim_hospital d USING (ccn)
),
ranked AS (
    SELECT *,
           RANK() OVER (ORDER BY payment_reduction_rate DESC) AS chicago_rank_by_cut
    FROM yearly
    WHERE fiscal_year = 2027 AND is_chicago_metro
)
SELECT
    hospital_name,
    round(100 * payment_reduction_rate, 2)                    AS fy2027_cut_pct,
    round(100 * prev_reduction_rate, 2)                       AS fy2026_cut_pct,
    round(est_penalty_usd)                                    AS fy2027_est_penalty_usd,
    round(est_penalty_upper_usd)                              AS fy2027_est_penalty_upper_usd,
    round(prev_est_penalty_usd)                               AS fy2026_est_penalty_usd,
    round(est_penalty_usd - prev_est_penalty_usd)             AS change_usd,
    chicago_rank_by_cut,
    (SELECT count(*) FROM ranked)                             AS chicago_hospitals,
    conditions_penalized
FROM ranked
WHERE is_our_system
ORDER BY fy2027_est_penalty_usd DESC;

-- @query q2_system_total
SELECT
    p.fiscal_year,
    count(*)                                         AS hospitals,
    sum(p.is_penalized::INT)                         AS hospitals_penalized,
    round(sum(p.est_penalty_usd))                    AS est_penalty_usd,
    round(sum(p.est_penalty_upper_usd))              AS est_penalty_upper_usd
FROM fact_penalty p JOIN dim_hospital d USING (ccn)
WHERE d.is_our_system
GROUP BY p.fiscal_year
ORDER BY p.fiscal_year;

-- @query q3_traits_segments
-- Q3. Which hospital traits go with lower penalties? One block per trait, all US hospitals.
-- (Descriptive; the regression in notebooks/02 checks which traits hold up together.)
WITH base AS (
    SELECT d.*, p.payment_reduction_rate, p.is_penalized, p.peer_group
    FROM fact_penalty p JOIN dim_hospital d USING (ccn)
    WHERE p.fiscal_year = 2027
),
segments AS (
    SELECT 'Bed size' AS trait, bed_size_band AS segment, * FROM base
    UNION ALL SELECT 'Teaching status', teaching_status, * FROM base
    UNION ALL SELECT 'Ownership', ownership_group, * FROM base
    UNION ALL SELECT 'Overall star rating', coalesce(overall_star_rating::VARCHAR || ' stars', 'Not rated'), * FROM base
    UNION ALL SELECT 'Patient survey stars', coalesce(patient_survey_star_rating::VARCHAR || ' stars', 'Not rated'), * FROM base
    UNION ALL SELECT 'Dual-eligible peer group', 'Peer group ' || peer_group, * FROM base
)
SELECT
    trait,
    segment,
    count(*)                                          AS hospitals,
    round(100.0 * avg(is_penalized::INT), 1)          AS pct_penalized,
    round(100 * avg(payment_reduction_rate), 3)       AS avg_cut_pct,
    round(100 * median(payment_reduction_rate), 3)    AS median_cut_pct
FROM segments
GROUP BY trait, segment
ORDER BY trait, segment;

-- @query q4_scenario
-- Q4. If our system cuts excess readmissions in its top 2 conditions by 10%, 25% or 50%,
-- how much penalty comes back? Re-runs CMS's formula with the smaller excess (ERR gap),
-- holding peer medians, payment weights and the neutrality modifier at FY 2027 values.
WITH top2 AS (
    SELECT f.condition_code
    FROM fact_readmission f JOIN dim_hospital d USING (ccn)
    WHERE d.is_our_system AND f.fiscal_year = 2027
    GROUP BY f.condition_code
    ORDER BY sum(f.est_penalty_usd) DESC
    LIMIT 2
),
scenarios AS (SELECT unnest([0.0, 0.10, 0.25, 0.50]) AS reduction),  -- 0.0 = baseline
recalc AS (
    SELECT
        s.reduction,
        f.ccn,
        -- New uncapped total: shrink the top-2 conditions' terms by the reduction.
        sum(f.penalty_rate_uncapped * CASE WHEN f.condition_code IN (SELECT condition_code FROM top2)
                                           THEN 1 - s.reduction ELSE 1 END) AS new_uncapped
    FROM fact_readmission f
    JOIN dim_hospital d USING (ccn)
    CROSS JOIN scenarios s
    WHERE d.is_our_system AND f.fiscal_year = 2027
    GROUP BY s.reduction, f.ccn
),
totals AS (
    -- Re-apply the 3% cap per hospital, then convert to dollars with the base operating payments.
    SELECT r.reduction, sum(fm.est_base_operating_payment_usd * least(0.03, r.new_uncapped)) AS penalty_usd
    FROM recalc r JOIN fact_medicare_payments fm USING (ccn)
    GROUP BY r.reduction
)
-- Baseline and scenarios use the same formula, so the difference is only the improvement.
-- (The formula baseline is within 0.1% of the published-rate estimate; rounding of CMS inputs.)
SELECT
    (SELECT string_agg(condition_code, ' + ' ORDER BY condition_code DESC) FROM top2) AS conditions_targeted,
    round(100 * t.reduction)                                             AS excess_cut_pct,
    round(b.penalty_usd)                                                 AS baseline_est_penalty_usd,
    round(t.penalty_usd)                                                 AS scenario_est_penalty_usd,
    round(b.penalty_usd - t.penalty_usd)                                 AS est_recovered_usd_per_year
FROM totals t
CROSS JOIN (SELECT penalty_usd FROM totals WHERE reduction = 0) b
WHERE t.reduction > 0
ORDER BY t.reduction;

-- @query trend_fy2026_to_fy2027
-- Year over year for our hospitals: did each condition's gap to peers get better or worse?
SELECT
    d.hospital_name,
    c.condition_name,
    max(f.err_gap_vs_peers) FILTER (WHERE f.fiscal_year = 2026)   AS gap_fy2026,
    max(f.err_gap_vs_peers) FILTER (WHERE f.fiscal_year = 2027)   AS gap_fy2027,
    max(f.err_gap_vs_peers) FILTER (WHERE f.fiscal_year = 2027)
      - max(f.err_gap_vs_peers) FILTER (WHERE f.fiscal_year = 2026) AS change,
    bool_or(f.is_penalized) FILTER (WHERE f.fiscal_year = 2026)   AS flagged_fy2026,
    bool_or(f.is_penalized) FILTER (WHERE f.fiscal_year = 2027)   AS flagged_fy2027
FROM fact_readmission f
JOIN dim_hospital d  USING (ccn)
JOIN dim_condition c USING (condition_code)
WHERE d.is_our_system
GROUP BY d.hospital_name, c.condition_name, c.sort_order
ORDER BY d.hospital_name, c.sort_order;

-- @query excess_readmissions_fy2026
-- Readmission counts (FY 2026 period, the only one CMS publishes counts for): how many
-- readmissions above expected did our hospitals have, by condition?
SELECT
    c.condition_name,
    sum(f.pdc_discharges)                                         AS discharges,
    sum(f.pdc_readmissions)                                       AS readmissions,
    round(sum(f.excess_readmissions), 1)                          AS excess_readmissions,
    count(*) FILTER (WHERE f.excess_readmissions IS NULL)         AS hospital_rows_suppressed
FROM fact_readmission f
JOIN dim_hospital d  USING (ccn)
JOIN dim_condition c USING (condition_code)
WHERE d.is_our_system AND f.fiscal_year = 2026
GROUP BY c.condition_name, c.sort_order
ORDER BY c.sort_order;

-- @query recommendation_sizing
-- Dollars behind each README recommendation, using the same formula re-run as q4.
WITH targets(rec, ccn_filter, condition_code, cut) AS (
    VALUES ('1. Pneumonia care transitions, 3 community hospitals: cut excess 25%', 'PN_3', 'PN', 0.25),
           ('2. Loyola bypass surgery review: halve the excess',                 '140276', 'CABG', 0.50),
           ('3. Good Shepherd heart failure: back to the peer median',          '140291', 'HF', 1.00)
),
scoped AS (
    SELECT t.rec, f.ccn, f.condition_code, f.penalty_rate_uncapped,
           CASE WHEN f.condition_code = t.condition_code
                 AND (f.ccn = t.ccn_filter OR (t.ccn_filter = 'PN_3' AND f.ccn IN ('140062', '140252', '140291')))
                THEN 1 - t.cut ELSE 1 END AS multiplier
    FROM targets t
    JOIN fact_readmission f ON f.fiscal_year = 2027
    JOIN dim_hospital d ON d.ccn = f.ccn AND d.is_our_system
),
per_hospital AS (
    SELECT rec, ccn, sum(penalty_rate_uncapped) AS uncapped, sum(penalty_rate_uncapped * multiplier) AS new_uncapped
    FROM scoped GROUP BY rec, ccn
)
SELECT rec AS recommendation,
       round(sum(fm.est_base_operating_payment_usd * (least(0.03, uncapped) - least(0.03, new_uncapped))))
           AS est_recovered_usd_per_year
FROM per_hospital JOIN fact_medicare_payments fm USING (ccn)
GROUP BY rec ORDER BY rec;

-- @query benchmark_avg_cut
-- Average FY 2027 cut: our system vs Chicago metro vs Illinois vs US.
SELECT 'Our system' AS benchmark, count(*) AS hospitals, round(100 * avg(p.payment_reduction_rate), 3) AS avg_cut_pct
FROM fact_penalty p JOIN dim_hospital d USING (ccn) WHERE p.fiscal_year = 2027 AND d.is_our_system
UNION ALL
SELECT 'Chicago metro', count(*), round(100 * avg(p.payment_reduction_rate), 3)
FROM fact_penalty p JOIN dim_hospital d USING (ccn) WHERE p.fiscal_year = 2027 AND d.is_chicago_metro
UNION ALL
SELECT 'Illinois', count(*), round(100 * avg(p.payment_reduction_rate), 3)
FROM fact_penalty p JOIN dim_hospital d USING (ccn) WHERE p.fiscal_year = 2027 AND d.is_illinois
UNION ALL
SELECT 'US', count(*), round(100 * avg(p.payment_reduction_rate), 3)
FROM fact_penalty p WHERE p.fiscal_year = 2027;
