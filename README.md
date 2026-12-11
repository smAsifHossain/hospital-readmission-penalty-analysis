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

| # | Dataset | Used for | Downloaded on |
|---|---------|----------|---------------|
| 1 | CMS Hospital Readmissions Reduction Program, hospital file | Excess readmission ratios, predicted and expected rates per condition | _YYYY-MM-DD_ |
| 2 | HRRP Supplemental Data File / IPPS final rule Table 15 | Payment adjustment factor per hospital | _YYYY-MM-DD_ |
| 3 | CMS Hospital General Information | Name, location, ownership, type, star rating | _YYYY-MM-DD_ |
| 4 | Medicare Inpatient Hospitals by Provider | Medicare discharges and payments | _YYYY-MM-DD_ |
| 5 | HCAHPS patient survey (optional) | Patient-experience scores | _YYYY-MM-DD_ |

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
│   ├── 04_methodology.md        # penalty-dollar estimate, assumptions
│   └── exec_deck.pdf            # 5-7 slides (to come)
├── data/
│   ├── raw/                     # untouched CMS downloads
│   └── processed/               # cleaned tables for Power BI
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

_Steps to be finalized. Planned outline:_

1. Clone this repo and install Python packages: `pip install -r requirements.txt`
2. Download the CMS files listed above into `data/raw/`.
3. Run the SQL scripts in order (`00` to `04`) with DuckDB.
4. Run the notebooks in `notebooks/`.
5. Open the Power BI file in `powerbi/`.

## Author

**S M Asif Hossain** · [GitHub](https://github.com/smAsifHossain)

## License

Code is released under the [MIT License](LICENSE). CMS data is public domain U.S. government data.
