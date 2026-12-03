# Repeat buying of new customers, CDNOW (1997-1998)

## Baseline definition

- **window** = `90`: Within how many days must the second purchase happen?
- **same_day** = `False`: Does a second order on the same day as the first count as a repeat purchase?
- **event** = `positive`: Which later purchases count?
- **time_zero** = `first_purchase`: When does the window start?
- **boundary** = `le`: Does the last day of the window count?
- **cohort** = `q1`: Which new customers are included?
- **large_first** = `keep`: Customers with a very large first order (top 1%)?
- **aggregation** = `pooled`: How are the acquisition weeks combined?
- **unit** = `customer`: What is counted?

CI method: percentile bootstrap, 1000 resamples (paired across scenarios); 23570 clusters, level 95%.

## Results

| Scenario | Estimate | 95% CI | Num | Den | Δ num | Δ den | Δ abs pp | Δ 95% CI | Δ rel | Note |
|---|---|---|---|---|---|---|---|---|---|---|
| BASELINE | 29.22% | 28.64% to 29.82% | 6886 | 23570 | +0 | +0 | +0.00 |  | +0.0% |  |
| window = 30 [material] | 17.45% | 16.97% to 17.94% | 4114 | 23570 | -2772 | +0 | -11.76 | -12.16 to -11.36 | -40.3% |  |
| window = 180 [material] | 37.45% | 36.83% to 38.11% | 8826 | 23570 | +1940 | +0 | +8.23 | +7.87 to +8.58 | +28.2% |  |
| same_day = True [negligible] | 30.03% | 29.45% to 30.62% | 7078 | 23570 | +192 | +0 | +0.81 | +0.70 to +0.94 | +2.8% |  |
| event = any [negligible] | 29.22% | 28.65% to 29.82% | 6887 | 23570 | +1 | +0 | +0.00 | +0.00 to +0.01 | +0.0% |  |
| event = min5 [negligible] | 29.12% | 28.53% to 29.72% | 6863 | 23570 | -23 | +0 | -0.10 | -0.14 to -0.06 | -0.3% |  |
| time_zero = month_end [material] | 31.01% | 30.41% to 31.64% | 7309 | 23570 | +423 | +0 | +1.79 | +1.63 to +1.98 | +6.1% |  |
| boundary = lt [negligible] | 29.12% | 28.53% to 29.72% | 6864 | 23570 | -22 | +0 | -0.09 | -0.14 to -0.06 | -0.3% |  |
| cohort = jan [indeterminate] | 29.89% | 28.84% to 30.96% | 2345 | 7846 | -4541 | -15724 | +0.67 | -0.13 to +1.49 | +2.3% |  |
| large_first = exclude [negligible] | 29.06% | 28.47% to 29.65% | 6782 | 23334 | -104 | -236 | -0.15 | -0.22 to -0.09 | -0.5% |  |
| aggregation = weekly_mean [negligible] | 29.43% | 28.80% to 30.07% |  |  |  |  | +0.21 | -0.04 to +0.49 | +0.7% | computed as a single statistic: CI only via bootstrap |
| unit = repeat_spend | 20.39 dollars per new customer | 19.46 to 21.57 |  |  |  |  |  |  |  | computed as a single statistic: CI only via bootstrap; unit differs from baseline: not compared |

Materiality m = 1 pp. Classes use the paired CI of the change: [material] CI entirely beyond ±m; [negligible] CI entirely within ±m; [indeterminate] CI overlaps ±m. When the point lies outside its own CI, the class needs the percentile CI and the basic (bias-reflected) CI both on the same side of ±m. Without bootstrap only point changes ≥ m are marked. Classifications near a boundary can flip with bootstrap noise: use ≥ 1000 resamples for reported classes.
