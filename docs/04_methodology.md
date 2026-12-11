# Methodology

## Derived measures

```sql
-- Excess readmissions per hospital and condition (rates are percentages)
excess_readmissions = discharges * (predicted_rate - expected_rate) / 100

-- Estimated annual penalty in dollars (an upper-bound proxy; label it as such)
est_penalty_usd = total_medicare_payment_usd * (1 - payment_adjustment_factor)
```

## Penalty-dollar estimate

_Explain the method, the upper and lower bounds, and why._

## Assumptions

-

## Limitations

-
