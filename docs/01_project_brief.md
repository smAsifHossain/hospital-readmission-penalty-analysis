# Project brief

## Stakeholder

**Fictional:** the VP of Quality and the CFO of a multi-hospital Chicago-area health system.
The hospitals and all data are real and public (CMS). Only the "client" is made up, so the
analysis has a clear audience and a decision to support.

- **VP of Quality** wants to know *which conditions and which hospitals* to fix first.
- **CFO** wants to know *how many dollars* are at stake and what a fix would be worth.

## "Our system" hospitals

_Chosen after the data is loaded, so the choice is based on real CCNs and real penalty status._
_Rule for choosing: 5 to 8 general acute-care hospitals in Cook, DuPage and Lake counties that are
paid under IPPS (so they are eligible for HRRP), with a mix of sizes and ownership types._

| Hospital | CCN | Why chosen |
|----------|-----|------------|
| _to fill in from `dim_hospital`_ | | |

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
