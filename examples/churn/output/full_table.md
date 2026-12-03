# Monthly churn, October 2024

## Baseline definition

- **threshold_days** = `60`: A customer has churned after this many days without activity
- **churn_date** = `inactivity_reached`: Month of churn = month the threshold is reached vs month of last activity
- **include_new** = `False`: Customers whose first activity is during the month enter the denominator
- **returners** = `count`: Churners who return within 90 days of the churn date: still churn vs not churn

CI method: percentile bootstrap, 100 resamples (paired across scenarios); 7990 clusters, level 95%.

## Results

| Scenario | Estimate | 95% CI | Num | Den | Δ num | Δ den | Δ abs pp | Δ 95% CI | Δ rel | Note |
|---|---|---|---|---|---|---|---|---|---|---|
| BASELINE | 9.20% | 8.31% to 10.17% | 406 | 4415 | +0 | +0 | +0.00 |  | +0.0% |  |
| threshold_days = 30 [material] | 19.64% | 18.29% to 20.76% | 767 | 3906 | +361 | -509 | +10.44 | +9.03 to +11.68 | +113.5% |  |
| threshold_days = 90 [material] | 6.75% | 6.02% to 7.37% | 321 | 4754 | -85 | +339 | -2.44 | -3.53 to -1.42 | -26.6% |  |
| churn_date = last_activity [indeterminate] | 9.00% | 8.15% to 9.75% | 325 | 3612 | -81 | -803 | -0.20 | -1.33 to +1.04 | -2.2% |  |
| include_new = True [negligible] | 8.52% | 7.68% to 9.47% | 406 | 4767 | +0 | +352 | -0.68 | -0.78 to -0.59 | -7.4% |  |
| returners = not_churn [material] | 5.75% | 5.04% to 6.51% | 254 | 4415 | -152 | +0 | -3.44 | -4.04 to -2.91 | -37.4% |  |
| grid: threshold_days=60, churn_date=inactivity_reached | 9.20% | 8.31% to 10.17% | 406 | 4415 | +0 | +0 | +0.00 | +0.00 to +0.00 | +0.0% | = baseline |
| grid: threshold_days=60, churn_date=last_activity [indeterminate] | 9.00% | 8.15% to 9.75% | 325 | 3612 | -81 | -803 | -0.20 | -1.33 to +1.04 | -2.2% |  |
| grid: threshold_days=30, churn_date=inactivity_reached [material] | 19.64% | 18.29% to 20.76% | 767 | 3906 | +361 | -509 | +10.44 | +9.03 to +11.68 | +113.5% |  |
| grid: threshold_days=30, churn_date=last_activity [material] | 14.32% | 12.72% to 15.24% | 452 | 3156 | +46 | -1259 | +5.13 | +3.63 to +6.37 | +55.7% |  |
| grid: threshold_days=90, churn_date=inactivity_reached [material] | 6.75% | 6.02% to 7.37% | 321 | 4754 | -85 | +339 | -2.44 | -3.53 to -1.42 | -26.6% |  |
| grid: threshold_days=90, churn_date=last_activity [indeterminate] | 7.61% | 6.92% to 8.37% | 290 | 3812 | -116 | -603 | -1.59 | -2.56 to -0.32 | -17.3% |  |

Materiality m = 1 pp. Classes use the paired CI of the change: [material] CI entirely beyond ±m; [negligible] CI entirely within ±m; [indeterminate] CI overlaps ±m. When the point lies outside its own CI, the class needs the percentile CI and the basic (bias-reflected) CI both on the same side of ±m. Without bootstrap only point changes ≥ m are marked. Classifications near a boundary can flip with bootstrap noise: use ≥ 1000 resamples for reported classes.

## Diagnostics

| Scenario | returners_reclassified |
|---|---|
| BASELINE | 0 |
| threshold_days = 30 | 0 |
| threshold_days = 90 | 0 |
| churn_date = last_activity | 0 |
| include_new = True | 0 |
| returners = not_churn | 152 |
| grid: threshold_days=60, churn_date=inactivity_reached | 0 |
| grid: threshold_days=60, churn_date=last_activity | 0 |
| grid: threshold_days=30, churn_date=inactivity_reached | 0 |
| grid: threshold_days=30, churn_date=last_activity | 0 |
| grid: threshold_days=90, churn_date=inactivity_reached | 0 |
| grid: threshold_days=90, churn_date=last_activity | 0 |
