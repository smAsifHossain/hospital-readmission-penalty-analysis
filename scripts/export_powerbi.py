"""
export_powerbi.py
-----------------
Export the star-schema tables from data/hrrp.duckdb to CSV files in data/processed/,
ready to load into Power BI Desktop (Get Data > Text/CSV). See powerbi/README.md.

Usage (after scripts/build_database.py):
    python scripts/export_powerbi.py
"""

from __future__ import annotations

from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "data" / "processed"

# Table name -> query. Columns are listed explicitly so the Power BI model stays stable
# even if the SQL model gains columns later.
EXPORTS = {
    "dim_hospital": """
        SELECT ccn, hospital_name, city, state, county, hospital_type, ownership, ownership_group,
               overall_star_rating, patient_survey_star_rating, beds, bed_size_band, teaching_status,
               urban_rural, round(dsh_patient_pct, 4) AS dsh_patient_pct, provider_type,
               round(base_operating_share, 4) AS base_operating_share,
               is_illinois, is_chicago_metro, is_our_system, our_system_role
        FROM dim_hospital ORDER BY ccn""",
    "dim_condition": "SELECT * FROM dim_condition ORDER BY sort_order",
    # Small year table so one slicer filters both fact tables.
    "dim_fiscal_year": """
        SELECT * FROM (VALUES (2026, 'FY 2026', 'Discharges Jul 2021 - Jun 2024'),
                              (2027, 'FY 2027', 'Discharges Jul 2023 - Jun 2025'))
               AS t(fiscal_year, fiscal_year_label, performance_period)""",
    "fact_penalty": """
        SELECT ccn, fiscal_year, payment_adjustment_factor, payment_reduction_rate, is_penalized,
               is_at_cap, dual_proportion, peer_group, conditions_eligible, conditions_penalized,
               round(est_penalty_usd, 2) AS est_penalty_usd,
               round(est_penalty_upper_usd, 2) AS est_penalty_upper_usd
        FROM fact_penalty ORDER BY ccn, fiscal_year""",
    "fact_readmission": """
        SELECT ccn, condition_code, fiscal_year, eligible_discharges, is_eligible, err, peer_median_err,
               round(err_gap_vs_peers, 4) AS err_gap_vs_peers, is_penalized, drg_payment_ratio,
               round(penalty_rate_uncapped, 6) AS penalty_rate_uncapped,
               round(penalty_rate, 6) AS penalty_rate,
               round(share_of_hospital_penalty, 4) AS share_of_hospital_penalty,
               round(est_penalty_usd, 2) AS est_penalty_usd,
               pdc_discharges, pdc_readmissions,
               round(predicted_rate, 6) AS predicted_rate, round(expected_rate, 6) AS expected_rate,
               round(excess_readmissions, 2) AS excess_readmissions
        FROM fact_readmission ORDER BY ccn, fiscal_year, condition_code""",
    "fact_medicare_payments": """
        SELECT ccn, payment_year, total_discharges, total_beneficiaries,
               round(total_medicare_payment_usd, 2) AS total_medicare_payment_usd,
               round(est_base_operating_payment_usd, 2) AS est_base_operating_payment_usd
        FROM fact_medicare_payments ORDER BY ccn""",
}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(REPO_ROOT / "data" / "hrrp.duckdb"), read_only=True)
    for name, query in EXPORTS.items():
        path = OUT_DIR / f"{name}.csv"
        # Empty string for NULL, so Power BI reads "unknown" as blank, never as 0.
        con.execute(f"COPY ({query}) TO '{path.as_posix()}' (HEADER, DELIMITER ',', NULLSTR '')")
        rows = con.execute(f"SELECT count(*) FROM ({query})").fetchone()[0]
        print(f"  {path.relative_to(REPO_ROOT)}  {rows:,} rows  {path.stat().st_size / 1e6:.1f} MB")
    con.close()


if __name__ == "__main__":
    main()
