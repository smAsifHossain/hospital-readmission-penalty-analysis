# Power BI build guide

The dashboard is built in Power BI Desktop from the CSV files in `data/processed/`
(created by `python scripts/export_powerbi.py`). This folder holds everything needed:

| File | What it is |
|------|------------|
| `README.md` | This guide: load the data, set types, relationships, measures |
| `measures.dax` | Every DAX measure, commented, with its format string |
| `page_spec.md` | The 4 report pages: layout, visuals, fields, titles, colours |
| `screenshots/` | Screenshots of the finished pages (for the main README) |

Plan for about 2 hours the first time.

## 1. Load the data

1. Power BI Desktop → **Home → Get data → Text/CSV**. Load each file in `data/processed/`:
   `dim_hospital`, `dim_condition`, `dim_fiscal_year`, `fact_penalty`, `fact_readmission`,
   `fact_medicare_payments`.
2. Click **Transform data** before loading, and in Power Query set these types (Power BI guesses
   most correctly, but check):

| Column(s) | Type | Why |
|-----------|------|-----|
| every `ccn` | **Text** | Otherwise `010001` becomes 10001 and relationships break. |
| `fiscal_year`, `payment_year`, `peer_group`, `beds`, star ratings, discharge and readmission counts | Whole number | |
| `payment_adjustment_factor`, `payment_reduction_rate`, `err`, `peer_median_err`, `err_gap_vs_peers`, `drg_payment_ratio`, `penalty_rate*`, `share_of_hospital_penalty`, `predicted_rate`, `expected_rate`, `base_operating_share`, `dsh_patient_pct`, `dual_proportion` | Decimal number | |
| `est_*_usd`, `total_medicare_payment_usd` | Fixed decimal (currency) | |
| `is_*` columns | True/False | |

Blank cells are real blanks (CMS did not publish the value). Do **not** replace them with 0.

## 2. Relationships (Model view)

Turn off **auto-detect relationships** (File → Options → Current file → Data load), then drag:

| From (one side) | To (many side) | Cardinality | Filter direction |
|-----------------|----------------|-------------|------------------|
| `dim_hospital[ccn]` | `fact_penalty[ccn]` | 1 : * | Single |
| `dim_hospital[ccn]` | `fact_readmission[ccn]` | 1 : * | Single |
| `dim_hospital[ccn]` | `fact_medicare_payments[ccn]` | 1 : 1* | Single |
| `dim_condition[condition_code]` | `fact_readmission[condition_code]` | 1 : * | Single |
| `dim_fiscal_year[fiscal_year]` | `fact_penalty[fiscal_year]` | 1 : * | Single |
| `dim_fiscal_year[fiscal_year]` | `fact_readmission[fiscal_year]` | 1 : * | Single |

*Power BI may call the payments relationship one-to-one; set the filter direction to single
(from `dim_hospital`) either way.

Then:

- Sort `dim_condition[condition_name]` by `sort_order` (select the column → **Sort by column**).
- Hide the key and helper columns in report view (`ccn` on fact tables, `sort_order`).
- Mark `est_*_usd` columns as Currency, `payment_reduction_rate` as Percentage (2 decimals).

## 3. What-if setup (page 4)

1. **Modeling → New parameter → Numeric range.** Name `Excess Cut %`, minimum 0, maximum 0.5,
   increment 0.05, default 0.10, tick "Add slicer to this page". This creates the table
   `'Excess Cut %'` and the measure `[Excess Cut % Value]`.
2. **Modeling → New table:** `Scenario Condition = DISTINCT ( dim_condition[condition_name] )`.
   Leave it **without** relationships; it is only a slicer for choosing conditions to improve.

## 4. Measures

Create a table for measures (**Home → Enter data**, name it `_Measures`, load), then add each
measure from `measures.dax` with **New measure**. Set the format string noted in the comment.

## 5. Check the numbers

After building, these values should match the SQL outputs in `outputs/` (FY 2027 unless noted):

| Visual setting | Measure | Expected |
|----------------|---------|----------|
| No filters, FY 2027 | `[Hospitals]` / `[% Hospitals Penalized]` | 2,912 / 80.2% |
| No filters, FY 2027 | `[Est Penalty $]` | $323.1 million |
| `is_our_system = True`, FY 2027 | `[Est Penalty $]` | $2,607,903 |
| `is_our_system = True`, FY 2026 | `[Est Penalty $]` | $3,110,753 |
| `is_our_system = True` | `[Avg Payment Cut % - Our System]` vs `[... - Chicago Metro]` | 0.55% vs 0.26% |
| `is_our_system = True`, condition = Pneumonia | `[% of Penalty by Condition]` | 42.5% |
| Page 4, our system, Pneumonia + CABG, cut 10% | `[Scenario $ Recovered per Year]` | about $174,000 |

`[Baseline Penalty $ (Formula)]` for our system is $2,609,614: within 0.1% of `[Est Penalty $]`,
the gap being rounding in CMS's 4-decimal inputs.

## 6. Publish

Save as `powerbi/hrrp_dashboard.pbix`, take one screenshot per page into `screenshots/`
(1600 × 900 works well), and add the page 1 screenshot to the main README.
