# Project brief

## Stakeholder

**Fictional:** the VP of Quality and the CFO of a multi-hospital Chicago-area health system.
The hospitals and all data are real and public (CMS). Only the "client" is made up, so the
analysis has a clear audience and a decision to support.

- **VP of Quality** wants to know *which conditions and which hospitals* to fix first.
- **CFO** wants to know *how many dollars* are at stake and what a fix would be worth.

## "Our system" hospitals

The client is fictional, so "our system" is a made-up grouping of 8 real hospitals. They were
chosen from the 53 HRRP hospitals in Cook, DuPage and Lake counties **before looking at which
conditions drive their penalties**, to span the segments the analysis compares: size (166 to 516
beds), teaching status, ownership (non-profit, for-profit, government), county and dual-eligible
peer group (1, 2, 4 and 5). One low-penalty hospital is included on purpose as an internal
best-practice benchmark. All 8 are paid under IPPS and have Medicare payment data, so each gets a
dollar estimate. The list is the `ref_our_system` table in `sql/02_model.sql`.

| Hospital | CCN | County | Beds | Role in the analysis |
|----------|-----|--------|-----:|----------------------|
| Loyola University Medical Center | 140276 | Cook | 516 | Academic flagship: major teaching, large |
| John H Stroger Jr Hospital | 140124 | Cook | 428 | Public safety-net teaching hospital |
| Northwest Community Hospital | 140252 | Cook | 424 | Large community hospital, non-teaching |
| Palos Community Hospital | 140062 | Cook | 318 | Mid-size community hospital |
| Northwestern Medicine Central DuPage Hospital | 140242 | DuPage | 385 | Internal best-practice benchmark (low penalty) |
| Elmhurst Memorial Hospital | 140200 | DuPage | 258 | Mid-size suburban hospital, for-profit per CMS |
| Advocate Good Shepherd Hospital | 140291 | Lake | 176 | Small suburban hospital |
| Vista Medical Center East | 140084 | Lake | 166 | Small for-profit hospital, high-poverty area |

Bed counts are from the FY 2027 IPPS impact file; ownership is as CMS records it.

## Business questions

1. Which of the 6 penalized conditions (heart attack, heart failure, pneumonia, COPD, bypass
   surgery, hip/knee replacement) push our hospitals over the expected readmission rate?
2. How many Medicare dollars do our penalties cost per year, per hospital?
3. Which hospital traits (size, ownership, star rating, patient experience) go with lower excess
   readmissions?
4. If we cut excess readmissions in our top 2 conditions by 10%, how much of the penalty could we
   recover?

## KPIs

| KPI | Definition |
|-----|------------|
| Excess readmission ratio (ERR) | Predicted ÷ expected readmission rate for one hospital and condition. Above 1.0 means more readmissions than an average hospital with similar patients. Published by CMS. |
| Excess readmissions | `discharges × (predicted rate − expected rate)`, a count of readmissions above the expected level. Derived by us. |
| Penalty rate | `1 − payment adjustment factor`. CMS caps it at 3%. |
| Estimated penalty $ | `Medicare payments × penalty rate`. Always labelled **estimated** (see [methodology](04_methodology.md)). |
| Hospitals penalized % | Share of HRRP-eligible hospitals with a payment adjustment factor below 1.0. |

## Scope

**In scope:** public CMS hospital-level data; descriptive and diagnostic analysis; a simple,
clearly labelled scenario model; Illinois and US benchmarks.

**Out of scope:** patient-level data, predictive machine learning, clinical advice, and replicating
CMS's exact peer-group penalty formula.

## Success criteria

- A stranger can clone the repo and rebuild every number from the raw files in under 15 minutes.
- Page 1 of the dashboard alone tells the CFO what to do.
- Every number in the README and deck traces back to a SQL query or a notebook cell.
