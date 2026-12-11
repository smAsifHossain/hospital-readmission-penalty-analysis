# Dashboard page spec

Four pages, one question each. Canvas 16:9 (1280 × 720). Measures are in `measures.dax`.

## Shared design rules

- **Colours:** one accent for "our system" (blue `#257de0`), grey `#9c9c9c` for benchmarks,
  orange `#f47230` only to highlight the one thing a page is about. Text `#191919`, secondary
  text `#666666`, white background, light grid `#e6e6e6`. No red/green good/bad pairs.
- **Every dollar figure is labelled "Estimated"** and the `[Estimate Note]` measure appears as a
  small text box at the bottom of pages 1, 2 and 4.
- **Titles say the finding**, not the chart type ("Pneumonia drives 42% of our penalty",
  not "Penalty by condition"). Use dynamic titles where noted.
- **Filters row** across the top of each page: `dim_fiscal_year[fiscal_year_label]` (single
  select, default FY 2027) and, where noted, `dim_hospital[hospital_name]`.
- **Page-level filter** on pages 1, 2 and 4: `dim_hospital[is_our_system] = True`.
  Benchmark measures ignore it on purpose (they use `REMOVEFILTERS(dim_hospital)`).
- Blank means "not published by CMS". Turn on "Show items with no data" only where a blank is
  meaningful; never format blanks as 0.

---

## Page 1 · Executive summary ("What is this costing us?")

Audience: CFO. Should answer the question on its own in 10 seconds.

| Area | Visual | Fields / measures | Notes |
|------|--------|-------------------|-------|
| Top row, 4 cards | Card (new) | `[Est Penalty $]` (title "Estimated annual penalty"); `[Hospitals Penalized]` & `[Hospitals]` ("8 of 8 hospitals penalized"); `[Avg Payment Cut %]` vs `[Avg Payment Cut % - Chicago Metro]` (reference label); `[Est Penalty $ Change]` ("vs FY 2026") | Expected FY 2027: $2.61M; 8 of 8; 0.55% vs 0.26% Chicago metro; −$0.50M vs FY 2026. |
| Left, large | Clustered bar (horizontal) | Y: `dim_condition[condition_name]`; X: `[Est Penalty $ by Condition]`; data labels: `[% of Penalty by Condition]` | Title: "Pneumonia and bypass surgery are two-thirds of our penalty". Sort descending. Bars blue; top bar orange. |
| Right, large | Bar (horizontal) | Y: `dim_hospital[hospital_name]`; X: `[Est Penalty $]`; tooltip: `[Avg Payment Cut %]`, `[Est Penalty Upper $]`, `dim_hospital[our_system_role]` | Title: "Good Shepherd has the largest penalty". Sort descending. |
| Bottom strip | Text box | 3 bullet recommendations (copy from README once final) + `[Estimate Note]` | |

## Page 2 · Condition drill-down ("Where exactly do we fall short?")

Audience: VP of Quality.

| Area | Visual | Fields / measures | Notes |
|------|--------|-------------------|-------|
| Top | Slicer (tiles) | `dim_condition[condition_name]` | Single select; default none = all. |
| Left | Matrix (heatmap) | Rows: `dim_hospital[hospital_name]`; Columns: `dim_condition[condition_name]`; Values: `[Avg ERR Gap vs Peers]` | Conditional formatting: diverging background, blue (better than peers, negative) → white at 0 → orange (worse). Title: "Gap to peer median: orange = more readmissions than similar hospitals". Blank cells = fewer than 25 discharges; add a footnote saying so. |
| Right top | Clustered bar | Y: `dim_condition[condition_name]`; X: `[% Flagged (of Eligible)]` (our system) and `[% Flagged - US]` | Blue = our system, grey = US. Constant line at 50% labelled "Peer median: ~half of hospitals are always flagged". |
| Right bottom | Table | `dim_hospital[hospital_name]`, `dim_condition[condition_name]`, `[Weighted ERR]`, `fact_readmission[peer_median_err]` (Min), `[Est Penalty $ by Condition]`, `[% of Penalty by Condition]` | Filter: `fact_readmission[is_penalized] = True`. Sort by dollars. |
| Footer | Card | `[Excess Readmissions (FY2026)]` | Title: "Readmissions above expected (FY 2026 period)". Changes with the condition slicer. |

## Page 3 · Peer benchmark ("How do we compare, and what goes with low penalties?")

No page-level our-system filter on this page.

| Area | Visual | Fields / measures | Notes |
|------|--------|-------------------|-------|
| Top | Slicers | `dim_hospital[state]` (default IL), `dim_hospital[bed_size_band]`, `dim_hospital[teaching_status]` | |
| Left | Scatter | X: `dim_hospital[overall_star_rating]` (or Avg of it); Y: `[Avg Payment Cut %]`; Details: `dim_hospital[hospital_name]`; Legend: `dim_hospital[is_our_system]` | Our system blue, others grey, small markers. Title: "Better-rated hospitals get smaller cuts". Add trend line (Analytics pane). |
| Right top | Clustered column | X: `dim_hospital[overall_star_rating]`; Y: `[Avg Payment Cut %]` | Title: "Each extra star ≈ 0.12 points smaller cut (US regression)". |
| Right middle | Clustered column | X: `fact_penalty[peer_group]`; Y: `[Avg Payment Cut %]`, `[% Hospitals Penalized]` as tooltip | Title: "Poorest peer group is not penalized more". |
| Bottom | Table | `dim_hospital[hospital_name]`, `dim_hospital[county]`, `dim_hospital[beds]`, `dim_hospital[teaching_status]`, `[Avg Payment Cut %]`, `[Chicago Rank by Cut]`, `[Est Penalty $]` | Filter `dim_hospital[is_chicago_metro] = True`; highlight our rows with conditional formatting on `is_our_system`. |
| Cards | Card ×4 | `[Avg Payment Cut % - Our System]`, `[... - Chicago Metro]`, `[... - Illinois]`, `[... - US]` | One row, same format. |

## Page 4 · What-if ("What is a fix worth?")

| Area | Visual | Fields / measures | Notes |
|------|--------|-------------------|-------|
| Left column | Slicers | `'Excess Cut %'[Excess Cut %]` (slider, default 10%); `'Scenario Condition'[condition_name]` (multi-select tiles, default Pneumonia + Bypass surgery) | Label: "Cut in readmissions above the peer median". |
| Top right | Cards | `[Baseline Penalty $ (Formula)]`, `[Scenario Penalty $]`, `[Scenario $ Recovered per Year]` (orange), `[Scenario % of Penalty Recovered]` | Dynamic title on the recovered card: `"Recovered per year at " & FORMAT([Excess Cut % Value], "0%")`. |
| Middle right | Bar (horizontal) | Y: `dim_hospital[hospital_name]`; X: `[Scenario $ Recovered per Year]` | Title: "Where the savings land". |
| Bottom | Text box | Assumptions: peer medians, payment weights and neutrality modifier held at FY 2027 values; dollar base is 2024 payments with add-ons removed; estimates only. | Required: the scenario is only defensible with its assumptions next to it. |

Expected at default settings: about $174K recovered per year (10% cut, Pneumonia + CABG).
