# Medicare Hospital Readmission Penalties: Where a Chicago-Area Health System Loses Money

> **Note:** The stakeholder in this project (the VP of Quality and the CFO of a Chicago-area health system) is fictional. The hospitals and all data are real and public, from the Centers for Medicare & Medicaid Services (CMS).

**Status:** Complete: data pipeline, 38 data tests, SQL model, analysis notebooks, executive
deck ([PDF](docs/exec_deck.pdf) · [PowerPoint](docs/exec_deck.pptx)) and a ready-to-open Power BI
project ([`powerbi/HRRP/HRRP.pbip`](powerbi/HRRP)).
Every output rebuilds from the raw CMS files with one command in about 20 seconds.

## Key findings

All numbers are for the FY 2027 penalty year (cuts apply Oct 2026 – Sep 2027). Dollar figures are
**estimates** (CMS publishes the cut, not the dollars; see [methodology](docs/04_methodology.md)).

1. **Our 8 hospitals lose an estimated $2.6 million a year**, and all 8 are penalized. Their
   average cut (0.55% of base Medicare payments) is about double the Chicago-metro average (0.26%).
   Nationally, 2,334 of 2,912 hospitals (80%) are penalized, about $323 million in total.
2. **Two conditions drive two-thirds of our penalty:** pneumonia (42%, about $1.1 million) and
   bypass surgery (24%, about $0.6 million). Three community hospitals (Palos, Good Shepherd,
   Northwest Community) carry 91% of the pneumonia dollars.
3. **Better-rated hospitals get smaller cuts.** Across US hospitals, each extra CMS overall star
   goes with a cut about 0.12 percentage points smaller, after accounting for size, teaching,
   ownership and patient poverty. Teaching status shows no effect, and the poorest peer group is
   not penalized more. (Association, not causation.)

![Power BI dashboard, page 1: executive summary](powerbi/screenshots/page_1_executive_summary.png)

_Power BI dashboard, page 1. All 4 pages:
[summary](powerbi/screenshots/page_1_executive_summary.png) ·
[condition drill-down](powerbi/screenshots/page_2_condition_drilldown.png) ·
[peer benchmark](powerbi/screenshots/page_3_peer_benchmark.png) ·
[what-if](powerbi/screenshots/page_4_whatif.png).
Open [`powerbi/HRRP_dashboard.pbix`](powerbi/HRRP_dashboard.pbix) in Power BI Desktop to use it
(data included), or [`powerbi/HRRP/HRRP.pbip`](powerbi/README.md) for the text-based project._

## Recommendations

| # | Action | Owner | Target | Estimated $ back per year |
|---|--------|-------|--------|--------------------------:|
| 1 | Pneumonia care-transitions program at Palos, Good Shepherd and Northwest Community | VP of Quality | Cut pneumonia readmissions above the peer median by 25% | $252K |
| 2 | Clinical review of bypass-surgery readmissions at Loyola (ERR 1.21 vs peer median 1.01; gap nearly 4× last year) | Chief of Cardiac Surgery, Loyola | Halve the excess | $143K |
| 3 | Rapid review of heart failure at Good Shepherd (went from better than peers to 13% worse in a year; its cut doubled to 1.53%) | CMO, Good Shepherd | Back to the peer median | $217K |

Each figure re-runs CMS's formula with the improvement (`recommendation_sizing` in
[`sql/03_analysis.sql`](sql/03_analysis.sql)), holding other hospitals' performance fixed.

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

- **SQL (DuckDB):** raw → staging → star schema (2 dimensions, 3 fact tables); `UNPIVOT`, CTEs, joins with unmatched-row checks, window functions (`LAG`, `RANK`), `GROUP BY ROLLUP`; 38 data tests in `sql/04_tests.sql`, including rebuilding CMS's penalty formula for every hospital.
- **Python (pandas, statsmodels, matplotlib):** exploratory analysis, segmentation, an OLS regression with robust standard errors, scenario model.
- **Power BI:** 4-page dashboard (executive summary, condition drill-down, peer benchmark, what-if scenarios); a Power BI project (PBIP: TMDL model + PBIR report) generated from code, plus a by-hand build guide, DAX measures and page spec in `powerbi/`.

## Repository structure

```
├── README.md
├── docs/
│   ├── 01_project_brief.md      # stakeholder, questions, KPIs, scope
│   ├── 02_data_dictionary.md    # every column used, source, type
│   ├── 03_cleaning_log.md       # each decision + rows affected
│   ├── 04_methodology.md        # penalty formula, dollar estimate, assumptions
│   ├── 05_interview_notes.md    # what each phase does and why
│   ├── exec_deck.pdf / .pptx    # 7-slide executive deck
│   └── dashboard_preview/       # PNG preview of the 4 dashboard pages
├── data/
│   ├── raw/                     # untouched CMS downloads + MANIFEST.csv
│   └── processed/               # star-schema CSVs for Power BI
├── scripts/
│   ├── download_data.py         # fetch raw CMS files + manifest
│   ├── build_database.py        # rebuild DuckDB and run tests
│   ├── run_analysis.py          # run sql/03 queries -> outputs/*.csv
│   ├── export_powerbi.py        # star schema -> data/processed/*.csv
│   ├── make_dashboard_preview.py# dashboard preview images
│   ├── make_pbip.py             # Power BI project (model + 4 pages)
│   ├── make_exec_deck.js        # executive deck from outputs/*.csv (Node)
│   └── run_all.py               # rebuild everything in one command
├── sql/
│   ├── 00_load_raw.sql
│   ├── 01_staging.sql
│   ├── 02_model.sql
│   ├── 03_analysis.sql
│   └── 04_tests.sql
├── notebooks/
│   ├── 01_eda.ipynb
│   └── 02_drivers_and_scenarios.ipynb
├── outputs/                     # query results (CSV) and figures (PNG)
├── powerbi/
│   ├── HRRP/                    # Power BI project: open HRRP.pbip
│   ├── README.md                # open the project, or build by hand; checks
│   ├── measures.dax             # all DAX measures
│   ├── page_spec.md             # 4 report pages
│   ├── HRRP_dashboard.pbix      # the dashboard, ready to open (data included)
│   └── screenshots/             # the 4 pages, exported from Power BI Desktop
└── requirements.txt
```

## How to reproduce

1. Clone this repo and install Python packages: `pip install -r requirements.txt`
2. Rebuild everything: `python scripts/run_all.py`
   (database + 38 data tests, analysis CSVs, Power BI exports and project, dashboard previews, notebooks).
   Add `--download` to re-fetch the raw files from CMS first; the small ones are already in
   `data/raw/`, the 173 MB HCAHPS file is not.
3. Optional, the slide deck: `npm install pptxgenjs jszip && node scripts/make_exec_deck.js`
4. Open `powerbi/HRRP_dashboard.pbix` in Power BI Desktop, or open `powerbi/HRRP/HRRP.pbip` and click Refresh (steps and a table of
   the values each page should show are in [`powerbi/README.md`](powerbi/README.md)).

## Author

**S M Asif Hossain** · [GitHub](https://github.com/smAsifHossain)

## License

Code is released under the [MIT License](LICENSE). CMS data is public domain U.S. government data.
