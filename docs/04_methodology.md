# Methodology

## How HRRP works (in one paragraph)

For each hospital and each of 6 conditions, CMS compares the hospital's **predicted** 30-day
readmission rate (what this hospital's patients are expected to do *at this hospital*) with the
**expected** rate (what the same patients would do at an average hospital). The ratio of the two is
the **excess readmission ratio (ERR)**. CMS turns the ERRs into one **payment adjustment factor**
per hospital (for example 0.9950 = a 0.5% cut), compares each hospital only with peers that treat a
similar share of dual-eligible (low-income) patients, and caps the cut at 3%. The factor is applied
to the hospital's Medicare fee-for-service **base operating DRG payments** for a whole fiscal year.

Source: CMS HRRP program page and the FY 2027 HRRP infographic. From FY 2027, ERRs include Medicare
Advantage as well as fee-for-service patients, but the cut still applies only to fee-for-service
base operating DRG payments.

## Data years used

- **Penalty year analysed: FY 2027** (cuts apply to discharges Oct 1 2026 – Sep 30 2027). The
  FY 2027 supplemental file says its ERRs are based on discharges from Jul 1 2023 to Jun 30 2025.
- **Trend:** the FY 2026 supplemental file (discharges Jul 2021 – Jun 2024) gives last year's
  factor and ERRs for the same hospitals.
- **Rates and counts:** CMS publishes predicted/expected rates and readmission counts only in the
  Provider Data Catalog file, whose latest release is FY 2026. Excess-readmission *counts* are
  therefore from the FY 2026 period and labelled that way.
- **Dollars:** Medicare inpatient payments are calendar year 2024, the latest available.

## The CMS penalty formula (reproduced exactly)

The supplemental file publishes every input to CMS's formula, so we rebuild the factor ourselves:

```
payment_adjustment_factor = 1 - min(0.03, neutrality_modifier *
    SUM over conditions with penalty flag = Y of  drg_payment_ratio * (ERR - peer_group_median_ERR))
```

Rebuilt factors match the published ones for **every** hospital in both years (within 0.0001,
the rounding of the 4-decimal inputs). This is a data test in `sql/04_tests.sql`. It also means
each condition's share of a hospital's penalty is **exact, not estimated**: it is that
condition's term in the sum. Only the conversion to dollars is an estimate.

## Derived measures

```sql
-- Each condition's exact share of the hospital's cut (one term of the CMS formula).
penalty_rate_uncapped = neutrality_modifier * drg_payment_ratio * (err - peer_median_err)   -- flagged conditions only
penalty_rate          = penalty_rate_uncapped * least(1, 0.03 / hospital_total_uncapped)    -- applies the 3% cap

-- Excess readmissions per hospital and condition (FY 2026 period: the only one with counts).
excess_readmissions = discharges * (predicted_rate - expected_rate)    -- rates stored as fractions

-- Penalty rate for the hospital: the share of base payments CMS withholds.
payment_reduction_rate = 1 - payment_adjustment_factor
```

## Penalty-dollar estimate

CMS does not publish the dollar penalty for each hospital. We estimate it from the exact
payment reduction rate and the hospital's Medicare inpatient payments (Medicare Inpatient
Hospitals by Provider, calendar 2024, fee-for-service).

The catch: the cut applies only to **base operating DRG payments**. The payments in the inpatient
file also include add-ons the cut does not touch: teaching (IME), safety-net (DSH), outlier and
capital payments. So we report two numbers, both labelled "estimated":

- **Estimated penalty (headline):**
  `total Medicare payments ÷ (1 + IME factor + DSH factor + outlier share) × reduction rate`.
  The three add-on factors are hospital-specific and come from the FY 2027 IPPS impact file.
  This matters most for large teaching and safety-net hospitals: for Loyola the base share is
  0.68 and for Stroger 0.59, against a median of about 0.95 across all IPPS hospitals.
  It is still slightly high, because capital and uncompensated-care payments are not removed.
- **Upper bound:** `total Medicare payments × reduction rate` (applies the cut to all of it).

Across all hospitals, FY 2027 adds up to an estimated **$323 million** (upper bound $372 million)
from the 2,885 hospitals with payment data. This replaces the flat 70% assumption in the first
draft of this document with a hospital-specific share.

## Assumptions

- The payment-data year and the penalty fiscal year are close enough to combine (both are stated on
  the dashboard). Payments change year to year, so the dollars are an order of magnitude, not a bill.
- Hospitals missing from the inpatient payments file get no dollar estimate (27 in FY 2027). They
  are counted and reported, never set to $0.
- Suppressed values ("Too Few to Report", "N/A") are treated as missing (NULL), never as zero.

## Scenario model (question 4)

Because the formula is reproduced exactly, the scenario re-runs it: if a hospital cuts its
*excess* in a condition (ERR minus the peer median) by *x*%, that condition's term in the sum
shrinks by *x*%, and we recompute the factor (keeping the 3% cap). Two assumptions keep it simple
and are stated on the dashboard: the peer-group medians, payment weights and neutrality modifier
stay at their FY 2027 values (in reality other hospitals improve too, which moves the median), and
the dollar base stays the same.

## Limitations

- **Lag:** the readmission data covers a 3-year window that ends about 2 years before the penalty
  year.
- **Association, not causation:** hospital traits that go with lower ERRs (question 3) do not prove
  that changing those traits would lower readmissions. Patient income, case mix and local
  social factors are possible confounders.
- **Peer grouping:** CMS compares each hospital with its dual-eligibility peer group. Our
  benchmarks against Illinois and US medians are simpler and are labelled as such.
