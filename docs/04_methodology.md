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

## Derived measures

```sql
-- Excess readmissions per hospital and condition.
-- CMS publishes the rates as percentages (e.g. 15.3 means 15.3%), so divide by 100.
excess_readmissions = discharges * (predicted_rate - expected_rate) / 100

-- Penalty rate: the share of payments CMS withholds.
penalty_rate = 1 - payment_adjustment_factor

-- Estimated annual penalty in dollars (upper-bound proxy, always labelled "estimated").
est_penalty_usd_upper = total_medicare_payment_usd * penalty_rate
```

## Penalty-dollar estimate: why it is a range

CMS does not publish the dollar penalty for each hospital. We estimate it from two public numbers:
the payment adjustment factor (exact, from CMS) and the hospital's Medicare inpatient payments
(from the Medicare Inpatient Hospitals by Provider file).

The catch: the factor applies only to **base operating DRG payments**. Total Medicare payments in the
inpatient file also include things the factor does not touch, such as capital payments, outlier
payments, and add-ons for teaching (IME) and low-income patients (DSH). So:

- **Upper bound:** `total Medicare payments × penalty rate`. Too high, because it applies the cut to
  money CMS does not cut.
- **Lower bound:** `total Medicare payments × 70% × penalty rate`. The 70% is a stated assumption
  for the base-operating share of payments, not a CMS figure. It is lower for large teaching and
  safety-net hospitals, which get bigger add-ons.

We report both, call the result "estimated penalty", and never present it as exact.

## Assumptions

- The payment-data year and the penalty fiscal year are close enough to combine (both are stated on
  the dashboard). Payments change year to year, so the dollars are an order of magnitude, not a bill.
- Hospitals missing from the inpatient payments file get no dollar estimate. They are counted and
  reported, never set to $0.
- Suppressed values ("Too Few to Report", "N/A") are treated as missing (NULL), never as zero.

## Scenario model (question 4)

If excess readmissions in a condition fall by *x*%, we assume the hospital's penalty rate falls in
proportion to that condition's share of the hospital's total excess readmissions. This is a
**directional simplification**: CMS's real formula weights each condition by its share of payments,
compares hospitals with their peer group median rather than 1.0, and the 3% cap can bind. The
scenario shows which fixes matter most, not the exact dollars a hospital would get back.

## Limitations

- **Lag:** the readmission data covers a 3-year window that ends about 2 years before the penalty
  year.
- **Association, not causation:** hospital traits that go with lower ERRs (question 3) do not prove
  that changing those traits would lower readmissions. Patient income, case mix and local
  social factors are possible confounders.
- **Peer grouping:** CMS compares each hospital with its dual-eligibility peer group. Our
  benchmarks against Illinois and US medians are simpler and are labelled as such.
