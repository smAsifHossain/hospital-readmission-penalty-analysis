# Medicare Hospital Readmission Penalties: Where a Chicago-Area Health System Loses Money

> **Note:** The stakeholder in this project (the VP of Quality and the CFO of a Chicago-area health system) is fictional. The hospitals and all data are real and public, from the Centers for Medicare & Medicaid Services (CMS).

**Status:** Work in progress

## Key findings

_To be written after the analysis. Three findings, each with a number, go here._

1. _Finding 1_
2. _Finding 2_
3. _Finding 3_

_Dashboard screenshot goes here._

## Recommendations

_Three recommendations, each with an owner, a condition, a target and the estimated dollars at stake._

## Business problem

CMS cuts Medicare payments by up to 3% for hospitals with more 30-day readmissions than expected, under the Hospital Readmissions Reduction Program (HRRP). This project acts as a business analyst for a multi-hospital Illinois system and answers four questions:

1. Which of the 6 penalized conditions (heart attack, heart failure, pneumonia, COPD, bypass surgery, hip/knee replacement) push our hospitals over the expected readmission rate?
2. How many Medicare dollars do our penalties cost per year, per hospital?
3. Which hospital traits (size, ownership, star rating, patient experience) go with lower excess readmissions?
4. If we cut excess readmissions in our top 2 conditions by 10%, how much of the penalty could we recover?

**In scope:** public CMS data, descriptive and diagnostic analysis, a simple scenario model.
**Out of scope:** patient-level data, predictive ML, clinical advice.

See the full [project brief](docs/01_project_brief.md).

## Data

All data is public and downloaded from official CMS sites by `scripts/download_data.py`
(URLs, dates and SHA-256 hashes in [`data/raw/MANIFEST.csv`](data/raw/MANIFEST.csv)).

| # | Dataset | Used for | Period covered | Downloaded on |
|---|---------|----------|----------------|---------------|
| 1 | HRRP Supplemental Data File, FY 2027 (IPPS final rule) | Payment adjustment factor, ERR, peer-group median and payment weight per hospital and condition | Discharges Jul 2023 – Jun 2025; penalty year Oct 2026 – Sep 2027 | 2026-12-11 |
| 2 | HRRP Supplemental Data File, FY 2026 | Same, previous year, for the trend | Discharges Jul 2021 – Jun 2024 | 2026-12-11 |
| 3 | HRRP hospital file (Provider Data Catalog), FY 2026 | Predicted and expected readmission rates, readmission counts | Jul 2021 – Jun 2024 | 2026-12-11 |
| 4 | Hospital General Information | Name, county, type, ownership, overall star rating | Current | 2026-12-11 |
| 5 | Medicare Inpatient Hospitals by Provider | Medicare fee-for-service discharges and payments | Calendar 2024 | 2026-12-11 |
| 6 | FY 2027 IPPS Impact File | Beds, teaching intensity, safety-net share, urban/rural | Latest cost reports | 2026-12-11 |
| 7 | HCAHPS patient survey (summary star rating) | Patient-experience rating | Calendar 2025 | 2026-12-11 |

Hospitals are joined on the 6-digit CMS Certification Number (CCN), stored as text. Column details are in the [data dictionary](docs/02_data_dictionary.md).

## Limitations

- Penalty dollars are an **estimate**. CMS applies the adjustment factor to base operating DRG payments, not total Medicare payments. See [methodology](docs/04_methodology.md).
- Readmission data covers a 3-year window that ends about 2 years before the penalty year.
- CMS suppresses small counts ("Too Few to Report"). These are treated as missing, counted and reported, never set to zero.
- Results show association, not causation.

## Approach

- **SQL (DuckDB):** star schema with 2 dimensions and 3 fact tables; CTEs, joins with unmatched-row checks, window functions, `GROUP BY ROLLUP`; data tests in `sql/04_tests.sql`.
- **Python (pandas, statsmodels, matplotlib):** exploratory analysis, segmentation, one simple regression, scenario model.
- **Power BI:** 4-page dashboard (executive summary, condition drill-down, peer benchmark, what-if scenarios).

## Repository structure

```
├── README.md
├── docs/
│   ├── 01_project_brief.md      # stakeholder, questions, KPIs, scope
│   ├── 02_data_dictionary.md    # every column used, source, type
│   ├── 03_cleaning_log.md       # each decision + rows affected
│   ├── 04_methodology.md        # penalty formula, dollar estimate, assumptions
│   ├── 05_interview_notes.md    # what each phase does and why
│   └── exec_deck.pdf            # 5-7 slides (to come)
├── data/
│   ├── raw/                     # untouched CMS downloads
│   └── processed/               # cleaned tables for Power BI
├── scripts/
│   ├── download_data.py         # fetch raw CMS files + manifest
│   └── build_database.py        # rebuild DuckDB and run tests
├── sql/
│   ├── 00_load_raw.sql
│   ├── 01_staging.sql
│   ├── 02_model.sql
│   ├── 03_analysis.sql
│   └── 04_tests.sql
├── notebooks/
│   ├── 01_eda.ipynb
│   └── 02_drivers_and_scenarios.ipynb
├── powerbi/
│   └── screenshots/
└── requirements.txt
```

## How to reproduce

1. Clone this repo and install Python packages: `pip install -r requirements.txt`
2. Optional: re-download the raw files with `python scripts/download_data.py` (the small ones are
   already committed in `data/raw/`; this also fetches the 173 MB HCAHPS file, which is not).
3. Build the database and run the data tests: `python scripts/build_database.py`
   (creates `data/hrrp.duckdb` from `sql/00` to `sql/02`, then runs `sql/04_tests.sql`).
4. Run the notebooks in `notebooks/` _(to come)_.
5. Open the Power BI file in `powerbi/` _(to come)_.

## Author

**S M Asif Hossain** · [GitHub](https://github.com/smAsifHossain)

## License

Code is released under the [MIT License](LICENSE). CMS data is public domain U.S. government data.
