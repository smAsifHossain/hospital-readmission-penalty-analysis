# Data dictionary

Every column in the cleaned staging tables (`stg_*`, built by
[`sql/01_staging.sql`](../sql/01_staging.sql)). Sources, URLs, download dates and file hashes are
in [`data/raw/MANIFEST.csv`](../data/raw/MANIFEST.csv). The star-schema tables built on top of
these (`sql/02_model.sql`) are at the end.

**Conventions:** `ccn` is the 6-character CMS Certification Number, stored as text. Rates and
shares are fractions (0.153 = 15.3%). NULL always means "not published by CMS", never zero.

## Sources

| Short name | File in `data/raw/` | Publisher and release | Period the data covers |
|------------|---------------------|-----------------------|------------------------|
| HRRP supplemental FY 2027 | `hrrp_fy2027_supplemental.txt` | CMS, FY 2027 IPPS final rule (zip updated Oct 2026) | Discharges Jul 1 2023 – Jun 30 2025; penalty applies Oct 1 2026 – Sep 30 2027 |
| HRRP supplemental FY 2026 | `hrrp_fy2026_supplemental.txt` | CMS, FY 2026 IPPS final rule (Sep 2025) | Discharges Jul 2021 – Jun 2024; penalty applied Oct 2025 – Sep 2026 |
| HRRP rates FY 2026 | `hrrp_fy2026_hospital_rates.csv` | CMS Provider Data Catalog (Jan 2026 refresh) | Jul 1 2021 – Jun 30 2024 |
| Hospital General Information | `hospital_general_info.csv` | CMS Provider Data Catalog (Oct 2026 refresh) | Current |
| Medicare Inpatient by Provider | `medicare_inpatient_by_provider_2024.csv` | CMS data.cms.gov (Apr 2026) | Calendar year 2024, Medicare fee-for-service |
| IPPS impact file FY 2027 | `ipps_fy2027_impact_file.txt` | CMS, FY 2027 IPPS correction notice (Sep 2026) | Latest cost reports and FY 2025 claims |
| HCAHPS star rating | `hcahps_star_rating.csv` (extract of `hcahps_hospital.csv`) | CMS Provider Data Catalog (Oct 2026 refresh) | Patient surveys Jan 1 – Dec 31 2025 |

## `stg_hrrp_hospital_year` — one row per hospital per fiscal year (5,857 rows)

| Column | Type | Source column | Description |
|--------|------|---------------|-------------|
| fiscal_year | INTEGER | (added) | 2026 or 2027: the federal fiscal year the penalty applies to. |
| ccn | VARCHAR | Hospital CCN | Hospital ID. |
| payment_adjustment_factor | DOUBLE | Payment adjustment factor | Multiplier on the hospital's Medicare FFS base operating DRG payments. 1.0 = no penalty, 0.97 = maximum 3% cut. |
| payment_reduction_rate | DOUBLE | Payment reduction percentage | 1 − factor, as a fraction (0.0050 = 0.5% cut). |
| dual_proportion | DOUBLE | Dual proportion | Share of the hospital's Medicare stays for patients eligible for both Medicare and full Medicaid (a poverty proxy). |
| peer_group | INTEGER | Peer group assignment | Quintile of dual proportion, 1 (fewest low-income patients) to 5 (most). Hospitals are only compared with their own peer group. |
| neutrality_modifier | DOUBLE | Neutrality modifier | Scaling constant CMS applies to every hospital so total savings match the pre-2019 method. Same value for all hospitals in a year. |

## `stg_hrrp_condition_year` — one row per hospital × condition × fiscal year (35,142 rows)

| Column | Type | Source column | Description |
|--------|------|---------------|-------------|
| fiscal_year | INTEGER | (added) | Penalty year. |
| ccn | VARCHAR | Hospital CCN | Hospital ID. |
| condition_code | VARCHAR | (column group) | `AMI` heart attack, `COPD`, `HF` heart failure, `PN` pneumonia, `CABG` bypass surgery, `THA_TKA` elective hip/knee replacement. |
| eligible_discharges | INTEGER | Number of eligible discharges for … | Stays counted for the measure. Under 25 = condition cannot add to the penalty. From FY 2027 includes Medicare Advantage patients. |
| err | DOUBLE | ERR for … | Excess readmission ratio = predicted ÷ expected readmission rate. Above the peer median means worse than similar hospitals. |
| peer_median_err | DOUBLE | Peer group median ERR for … | The bar this hospital is measured against (same for every hospital in the peer group). |
| is_penalized | BOOLEAN | Penalty indicator for … | TRUE when discharges ≥ 25 and ERR > peer median, so the condition adds to the penalty. |
| drg_payment_ratio | DOUBLE | DRG payment ratio for … | The condition's share of the hospital's Medicare FFS base operating DRG payments; the weight of that condition in the penalty formula. |

## `stg_readmission_rates_fy2026` — one row per hospital × condition (18,330 rows)

| Column | Type | Source column | Description |
|--------|------|---------------|-------------|
| fiscal_year | INTEGER | (added) | 2026. |
| ccn | VARCHAR | Facility ID | Hospital ID. |
| condition_code | VARCHAR | Measure Name | Same six codes as above. |
| discharges | INTEGER | Number of Discharges | NULL when suppressed (fewer than 11 readmissions) or not available. |
| readmissions | INTEGER | Number of Readmissions | 30-day readmissions. NULL when "Too Few to Report" or "N/A". |
| err | DOUBLE | Excess Readmission Ratio | Same definition as above, FY 2026 period. |
| predicted_rate | DOUBLE | Predicted Readmission Rate ÷ 100 | Readmission rate CMS predicts for this hospital's patients at this hospital. |
| expected_rate | DOUBLE | Expected Readmission Rate ÷ 100 | Rate the same patients would have at an average hospital. |
| footnote_code | INTEGER | Footnote | 1 too few cases; 5 not available; 7 no cases met criteria; 29 partial period (approved exception). |
| period_start, period_end | DATE | Start Date, End Date | 2021-07-01 to 2024-06-30. |

## `stg_hospital_info` — one row per hospital (5,435 rows)

| Column | Type | Source column | Description |
|--------|------|---------------|-------------|
| ccn | VARCHAR | Facility ID | Hospital ID. |
| hospital_name | VARCHAR | Facility Name | Name as CMS spells it (upper case). |
| address, city, state, zip5, county | VARCHAR | Address, City/Town, State, ZIP Code, County/Parish | Location. |
| hospital_type | VARCHAR | Hospital Type | e.g. Acute Care Hospitals, Critical Access Hospitals. |
| ownership | VARCHAR | Hospital Ownership | 12 categories, e.g. Voluntary non-profit - Private, Proprietary. |
| has_emergency_services | BOOLEAN | Emergency Services | TRUE if the hospital has an emergency department. |
| overall_star_rating | INTEGER | Hospital overall rating | CMS overall quality star rating, 1–5. NULL if not rated. |

## `stg_medicare_inpatient_2024` — one row per hospital (3,044 rows)

| Column | Type | Source column | Description |
|--------|------|---------------|-------------|
| ccn | VARCHAR | Rndrng_Prvdr_CCN | Hospital ID. |
| hospital_name, state | VARCHAR | Rndrng_Prvdr_Org_Name, Rndrng_Prvdr_State_Abrvtn | Name and state. |
| total_beneficiaries | INTEGER | Tot_Benes | Distinct Medicare FFS patients with an inpatient stay. |
| total_discharges | INTEGER | Tot_Dschrgs | Medicare FFS inpatient discharges in 2024. |
| total_covered_charges_usd | DOUBLE | Tot_Submtd_Cvrd_Chrg | Hospital list-price charges (not what was paid). |
| total_payment_usd | DOUBLE | Tot_Pymt_Amt | Total paid for these stays, all payers incl. patient cost-sharing. |
| total_medicare_payment_usd | DOUBLE | Tot_Mdcr_Pymt_Amt | Medicare's share. Includes add-ons the HRRP cut does not touch (capital, outliers, teaching, DSH), so it is the base for an *estimated* penalty only. |
| dual_beneficiaries | INTEGER | Bene_Dual_Cnt | Patients eligible for Medicare and Medicaid. NULL when under 11. |
| avg_hcc_risk_score | DOUBLE | Bene_Avg_Risk_Scre | Average patient risk score (1.0 = average Medicare patient). |

## `stg_ipps_impact_fy2027` — one row per IPPS hospital (3,075 rows)

| Column | Type | Source column | Description |
|--------|------|---------------|-------------|
| ccn | VARCHAR | Provider Number | Hospital ID. |
| hospital_name | VARCHAR | Name | Name (mixed case). |
| census_region_code | INTEGER | Region | Census division; 3 = East North Central (IL, IN, MI, OH, WI). |
| urban_rural | VARCHAR | URGEO | LURBAN large urban, OURBAN other urban, RURAL. |
| beds | INTEGER | Beds | Total beds from the latest cost report. Used for hospital size. |
| average_daily_census | DOUBLE | Average Daily Census | Average inpatients per day. |
| resident_to_bed_ratio | DOUBLE | Resident to Bed Ratio | Medical residents per bed; above 0 = teaching hospital. |
| dsh_patient_pct | DOUBLE | DSHPCT | Disproportionate-share patient percentage (low-income patients). |
| ime_operating_factor | DOUBLE | TCHOP | Teaching (IME) add-on as a share of base operating payments. |
| dsh_operating_factor | DOUBLE | DSHOPP | Safety-net (DSH) add-on as a share of base operating payments. |
| outlier_share | DOUBLE | OUTFACT_F | Estimated outlier payments as a share of federal operating payments. |
| provider_type_code, provider_type | INTEGER, VARCHAR | Provider Type | Payment category, e.g. IPPS, Rural Referral Center, Sole Community Hospital. |
| ownership_control | VARCHAR | Ownership Control Type | Government, Proprietary, Voluntary or Unknown. |
| medicare_days_pct | DOUBLE | Medicare Percentage | Medicare share of inpatient days. |
| proxy_readmission_factor | DOUBLE | Proxy Readmission Adjustment Factor | HRRP factor used in the impact model (a cross-check only; the supplemental file is the source of truth). |

## `stg_hcahps_star` — one row per hospital (4,787 rows)

| Column | Type | Source column | Description |
|--------|------|---------------|-------------|
| ccn | VARCHAR | Facility ID | Hospital ID. |
| patient_survey_star_rating | INTEGER | Patient Survey Star Rating | HCAHPS summary star rating, 1–5. NULL if too few surveys. |
| completed_surveys | INTEGER | Number of Completed Surveys | Surveys behind the rating. |
| survey_response_rate | DOUBLE | Survey Response Rate Percent ÷ 100 | Response rate. |
| period_start, period_end | DATE | Start Date, End Date | 2025-01-01 to 2025-12-31. |

# Star schema (`sql/02_model.sql`)

These are the tables exported to Power BI.

## `dim_hospital` — one row per hospital in either HRRP year (2,963 rows)

Descriptive columns from the staging tables above (`hospital_name`, `city`, `state`, `county`,
`zip5`, `hospital_type`, `ownership`, `has_emergency_services`, `overall_star_rating`,
`patient_survey_star_rating`, `beds`, `resident_to_bed_ratio`, `urban_rural`, `dsh_patient_pct`,
`provider_type`) plus these derived columns:

| Column | Type | Description |
|--------|------|-------------|
| ownership_group | VARCHAR | Non-profit, For-profit (incl. physician-owned), Government (incl. VA, DoD, tribal) or Unknown. |
| bed_size_band | VARCHAR | Small (<100), Medium (100–299), Large (300–499), Very large (500+), Unknown. Numbered so they sort. |
| teaching_status | VARCHAR | Non-teaching (0 residents per bed), Minor (< 0.25), Major (≥ 0.25), Unknown. |
| base_operating_share | DOUBLE | 1 ÷ (1 + IME + DSH + outlier factors): share of Medicare inpatient payments the HRRP cut applies to. |
| is_illinois | BOOLEAN | State = IL. |
| is_chicago_metro | BOOLEAN | Illinois county in the Chicago metro area (Cook, DuPage, Lake, Will, Kane, McHenry, Kendall, DeKalb, Grundy). |
| is_our_system, our_system_role | BOOLEAN, VARCHAR | The 8 hospitals of the fictional client (see project brief). |

## `dim_condition` (6 rows)

`condition_code`, `condition_name`, `condition_type` (Medical or Surgical), `sort_order`.

## `fact_penalty` — hospital × fiscal year (5,857 rows)

| Column | Type | Description |
|--------|------|-------------|
| ccn, fiscal_year | VARCHAR, INTEGER | Key. |
| payment_adjustment_factor, payment_reduction_rate | DOUBLE | As published by CMS. |
| is_penalized | BOOLEAN | Factor below 1.0. |
| is_at_cap | BOOLEAN | Uncapped formula total ≥ 3%, so the cap applies. |
| dual_proportion, peer_group, neutrality_modifier | | As published. |
| conditions_eligible | INTEGER | Conditions with 25+ discharges. |
| conditions_penalized | INTEGER | Conditions with the penalty flag. |
| est_penalty_usd | DOUBLE | Estimated annual penalty: 2024 Medicare payments × base share × reduction rate. NULL if no payment data. |
| est_penalty_upper_usd | DOUBLE | Upper bound: 2024 Medicare payments × reduction rate. |

## `fact_readmission` — hospital × condition × fiscal year (35,142 rows)

| Column | Type | Description |
|--------|------|-------------|
| ccn, condition_code, fiscal_year | | Key. |
| eligible_discharges, err, peer_median_err, is_penalized, drg_payment_ratio | | As in `stg_hrrp_condition_year`. |
| is_eligible | BOOLEAN | 25+ discharges. |
| err_gap_vs_peers | DOUBLE | ERR − peer median. Positive = more readmissions than similar hospitals. |
| penalty_rate_uncapped | DOUBLE | This condition's term in CMS's formula (0 if not flagged). |
| penalty_rate | DOUBLE | Same after the 3% cap; sums to the hospital's reduction rate. |
| share_of_hospital_penalty | DOUBLE | This condition's share of the hospital's penalty (NULL if no penalty). |
| est_penalty_usd | DOUBLE | Hospital's estimated dollars × share. |
| pdc_discharges, pdc_readmissions, predicted_rate, expected_rate, footnote_code | | FY 2026 rows only, from the rates file. |
| excess_readmissions | DOUBLE | FY 2026 only: discharges × (predicted − expected rate). NULL when discharges are suppressed. |

## `fact_medicare_payments` — hospital, calendar 2024 (2,934 rows)

`ccn`, `payment_year`, `total_discharges`, `total_beneficiaries`, `total_medicare_payment_usd`,
`est_base_operating_payment_usd` (= payments × base share).
