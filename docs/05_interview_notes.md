# Interview notes: what each phase does and why

Short answers to "walk me through your project", one section per phase.

## Phase 1: getting and cleaning the data

**What it does.** `scripts/download_data.py` pulls seven public files straight from CMS and
records the URL, date and a SHA-256 hash of each one, so anyone can prove the data is unedited.
`sql/00_load_raw.sql` loads them into DuckDB as plain text, and `sql/01_staging.sql` cleans them
into one tidy table per source. `sql/04_tests.sql` runs 29 checks on the result.

**Why these choices.**

- *Load as text first.* Hospital IDs like `010001` lose their leading zero if read as numbers,
  and the joins break. Keeping the raw layer untouched and cleaning in a separate step means every
  cleaning decision is visible in one file and logged with a row count.
- *Missing is not zero.* CMS hides small counts ("Too Few to Report") to protect patient privacy.
  Turning those into 0 would make small hospitals look perfect. They become NULL and are counted.
- *Long format.* The penalty file has six repeated column groups, one per condition. Reshaping to
  one row per hospital and condition makes every later query and chart a simple filter or group-by.
  A catch I found: a plain `UNPIVOT` silently dropped 103 rows where a hospital had no cases, so
  I used `INCLUDE NULLS` and added a test that every hospital has exactly six rows.
- *DuckDB.* A single-file analytical database: real SQL with window functions and CTEs, no server
  to install, so a reviewer can rebuild everything in a minute.

**The check I'm proudest of.** CMS publishes every input to its penalty formula. I rebuilt each
hospital's payment adjustment factor from those inputs and it matches CMS's published factor for
all 2,912 hospitals in FY 2027 and all 2,945 in FY 2026. That one test proves the reshape, the
NULL handling and the penalty flags are right, and it means I can say exactly how much of each
hospital's penalty comes from each condition.

**Numbers to remember.** 2,912 hospitals in the FY 2027 program; 2,334 of them (80%) get a cut;
the average cut is 0.35% of base operating payments.

## Phase 2: the SQL model

**What it does.** `sql/02_model.sql` turns the clean tables into a star schema: two dimensions
(`dim_hospital`, `dim_condition`) and three fact tables (`fact_penalty` per hospital and year,
`fact_readmission` per hospital, condition and year, `fact_medicare_payments`). Nine more tests
check keys, orphans and that the pieces add up.

**Why these choices.**

- *Star schema.* It's what Power BI is built for: slicers live on dimensions, numbers live on
  facts, and every measure respects every filter without complicated DAX.
- *Exact condition attribution.* Each condition's slice of a penalty is its term in CMS's formula,
  scaled down if the hospital hits the 3% cap. A test checks the slices add up to the published cut.
- *Better dollar estimate.* HRRP only cuts base operating payments, not teaching, safety-net or
  outlier add-ons. Instead of a flat guess, I used each hospital's own add-on factors from the
  CMS impact file. That matters: for an academic hospital like Loyola only 68% of Medicare
  inpatient dollars are exposed, so a naive estimate would overstate its penalty by about 47%.
- *"Our system".* The client is fictional, so I grouped 8 real Chicago-area hospitals chosen to
  cover every segment (size, teaching, ownership, county, poverty peer group) before looking at
  what drives their penalties, to avoid cherry-picking.

**Numbers to remember.** Estimated FY 2027 HRRP penalties nationally: about $323 million
(upper bound $372 million). Our 8 hospitals: about $2.6 million a year.

## Phase 3: the analysis

**What it does.** `sql/03_analysis.sql` holds one named query per business question;
`scripts/run_analysis.py` saves each result to `outputs/`, so every number in the README traces
to a file. Two notebooks explore the data (`01_eda`) and answer the questions with charts and a
regression (`02_drivers_and_scenarios`).

**Answers in one line each.**

1. **Conditions:** pneumonia (42% of our estimated penalty) and bypass surgery (24%).
2. **Dollars:** about $2.6 million a year across 8 hospitals in FY 2027, down from $3.1 million;
   Good Shepherd's cut nearly doubled to 1.53% while Palos and Elmhurst roughly halved theirs.
3. **Traits:** each extra CMS overall star goes with a 0.12-point smaller cut; teaching status
   doesn't matter once size and stars are included; the poorest peer group gets *smaller* cuts.
4. **Scenario:** cutting pneumonia and CABG excess by 10% returns about $174K a year.

**Why these choices.**

- *Peer median, not 1.0.* About half of eligible hospitals are flagged on every condition
  because the bar is the peer median. So "get below 1.0" is the wrong goal; "beat similar
  hospitals" is the right one.
- *Regression with robust errors.* Segments one at a time can mislead (big hospitals are also
  teaching hospitals). One model with all traits shows which ones still matter together.
  HC3 standard errors because the cut is skewed with many zeros. It's association, not causation.
- *Scenario from the real formula.* Shrinking a condition's term in CMS's formula and re-applying
  the 3% cap is more honest than a rule of thumb, and the assumptions (peer medians fixed) are
  written next to the result.

## Phase 4: Power BI prep

**What it does.** `scripts/export_powerbi.py` writes the star schema to `data/processed/` as CSV.
`powerbi/README.md` walks through loading it, setting types, drawing relationships and checking
the numbers; `powerbi/measures.dax` has every measure; `powerbi/page_spec.md` lays out 4 pages.

**Why these choices.**

- *CSV export, model built in Power BI.* Power BI Desktop has no DuckDB connector out of the box;
  CSVs keep it simple and the SQL stays the single source of truth.
- *A small year table.* One `dim_fiscal_year` slicer filters both fact tables at once.
- *Benchmarks with `REMOVEFILTERS`.* "Chicago metro average" must ignore the page filter that
  limits visuals to our hospitals, so the measure removes the hospital filter and applies its own.
- *What-if in DAX.* A numeric parameter (cut %) and a disconnected condition slicer feed a measure
  that re-runs CMS's formula per hospital with `SUMX` and re-applies the 3% cap, so the page
  matches the SQL scenario exactly. A check table in the guide lists the expected values.
- *The Power BI project is generated from code.* `scripts/make_pbip.py` writes a PBIP project
  (TMDL model, PBIR report) from the CSV headers, `measures.dax` and the page spec. Power BI's
  project format is plain text, so the dashboard lives in git like the SQL: changes show up in a
  diff and the report can be rebuilt instead of hand-edited. The model reads the CSVs from the
  repo's public GitHub copy by default, so it opens with one Refresh; a `DataFolder` parameter
  switches it to local files.

## Phase 5: telling the story

**What it does.** A 7-slide executive deck (`docs/exec_deck.pptx` and `.pdf`) built by a script
straight from the query results, so the slides can't drift from the data. Preview images of the
4 dashboard pages (`docs/dashboard_preview/`). `scripts/run_all.py` rebuilds every output in about
20 seconds.

**How the deck is structured.** Answer first, then evidence, then the ask: $2.6M a year and twice
the Chicago-area rate (slide 2); which conditions (3) and hospitals (4) drive it; what goes with
low penalties (5); three fixes with owners and dollars, about $611K a year in total (6); method
and limits (7).

**Likely interview questions.**

- *"How do you know your numbers are right?"* I rebuilt CMS's own formula and matched the
  published factor for every hospital, and 38 automated tests run on every build.
- *"Why is the dollar figure an estimate?"* CMS publishes the cut, not the dollars. I used each
  hospital's 2024 Medicare payments and removed the add-ons the cut doesn't touch, and I show an
  upper bound too.
- *"What would you do with more time or data?"* Use patient-level claims to find *why* patients
  come back (discharge timing, follow-up visits), and model how peer medians shift each year.
- *"What surprised you?"* The program is built so that about half of hospitals are flagged on
  every condition, because the bar is the peer median. Improving isn't enough; you have to
  improve faster than your peers.
