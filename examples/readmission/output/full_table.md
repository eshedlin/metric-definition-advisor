# 30-day readmission

## Baseline definition

- **boundary** = `le`: Window boundary: <= N days vs < N days
- **chain_transfers** = `True`: Merge transfers into one episode vs treat each stay separately
- **exclude_inhosp_death** = `True`: Exclude index episodes ending in death vs keep them
- **exclude_ama** = `False`: Keep vs exclude discharges against medical advice
- **post_discharge_death** = `keep`: Deaths within the window without readmission: keep as 'no' vs exclude
- **censor_end** = `True`: Exclude index episodes without full follow-up vs keep them
- **readmit_type** = `all`: Count all readmissions vs unplanned only
- **readmit_can_be_index** = `True`: A readmission can also be a new index vs cannot
- **anchor** = `discharge`: Window starts at index discharge vs index admission
- **unit** = `admission`: Per index admission vs per patient (any readmission in the period)

CI method: percentile bootstrap, 100 resamples (paired across scenarios); 5000 clusters, level 95%.

## Results

| Scenario | Estimate | 95% CI | Num | Den | Δ num | Δ den | Δ abs pp | Δ 95% CI | Δ rel | Note |
|---|---|---|---|---|---|---|---|---|---|---|
| BASELINE | 19.21% | 18.39% to 20.15% | 2240 | 11662 | +0 | +0 | +0.00 |  | +0.0% |  |
| boundary = lt [negligible] | 18.52% | 17.79% to 19.51% | 2163 | 11677 | -77 | +15 | -0.68 | -0.83 to -0.55 | -3.6% |  |
| chain_transfers = False [material] | 24.28% | 23.55% to 25.01% | 3022 | 12444 | +782 | +782 | +5.08 | +4.72 to +5.49 | +26.4% |  |
| exclude_inhosp_death = False [negligible] | 18.41% | 17.65% to 19.34% | 2240 | 12166 | +0 | +504 | -0.80 | -0.87 to -0.73 | -4.1% |  |
| exclude_ama = True [negligible] | 18.96% | 18.12% to 19.93% | 2164 | 11414 | -76 | -248 | -0.25 | -0.39 to -0.14 | -1.3% |  |
| post_discharge_death = exclude [negligible] | 19.47% | 18.64% to 20.43% | 2240 | 11502 | +0 | -160 | +0.27 | +0.23 to +0.32 | +1.4% |  |
| censor_end = False [negligible] | 18.67% | 17.87% to 19.57% | 2273 | 12173 | +33 | +511 | -0.54 | -0.62 to -0.47 | -2.8% |  |
| readmit_type = unplanned [material] | 17.66% | 16.89% to 18.53% | 2060 | 11662 | -180 | +0 | -1.54 | -1.76 to -1.31 | -8.0% |  |
| readmit_can_be_index = False [material] | 17.74% | 16.93% to 18.62% | 1761 | 9926 | -479 | -1736 | -1.47 | -1.85 to -1.18 | -7.6% |  |
| anchor = admission [material] | 15.94% | 15.10% to 16.79% | 1875 | 11765 | -365 | +103 | -3.27 | -3.61 to -2.96 | -17.0% |  |
| unit = patient | 27.4% (% of patients readmitted in the period) | 26.2% to 28.5% | 1328 | 4850 |  |  |  |  |  | unit differs from baseline: not compared |
| grid: chain_transfers=True, readmit_type=all | 19.21% | 18.39% to 20.15% | 2240 | 11662 | +0 | +0 | +0.00 | +0.00 to +0.00 | +0.0% | = baseline |
| grid: chain_transfers=True, readmit_type=unplanned [material] | 17.66% | 16.89% to 18.53% | 2060 | 11662 | -180 | +0 | -1.54 | -1.76 to -1.31 | -8.0% |  |
| grid: chain_transfers=False, readmit_type=all [material] | 24.28% | 23.55% to 25.01% | 3022 | 12444 | +782 | +782 | +5.08 | +4.72 to +5.49 | +26.4% |  |
| grid: chain_transfers=False, readmit_type=unplanned [material] | 22.38% | 21.66% to 23.08% | 2785 | 12444 | +545 | +782 | +3.17 | +2.67 to +3.58 | +16.5% |  |

Materiality m = 1 pp. Classes use the paired CI of the change: [material] CI entirely beyond ±m; [negligible] CI entirely within ±m; [indeterminate] CI overlaps ±m. When the point lies outside its own CI, the class needs the percentile CI and the basic (bias-reflected) CI both on the same side of ±m. Without bootstrap only point changes ≥ m are marked. Classifications near a boundary can flip with bootstrap noise: use ≥ 1000 resamples for reported classes.

## Diagnostics

| Scenario | episodes | excl_is_readmission | excl_inhosp_death | excl_ama | excl_censored | excl_post_discharge_death |
|---|---|---|---|---|---|---|
| BASELINE | 12693 | 0 | 520 | 0 | 511 | 0 |
| boundary = lt | 12693 | 0 | 520 | 0 | 496 | 0 |
| chain_transfers = False | 13499 | 0 | 520 | 0 | 535 | 0 |
| exclude_inhosp_death = False | 12693 | 0 | 0 | 0 | 527 | 0 |
| exclude_ama = True | 12693 | 0 | 520 | 257 | 502 | 0 |
| post_discharge_death = exclude | 12693 | 0 | 520 | 0 | 511 | 160 |
| censor_end = False | 12693 | 0 | 520 | 0 | 0 | 0 |
| readmit_type = unplanned | 12693 | 0 | 520 | 0 | 511 | 0 |
| readmit_can_be_index = False | 12693 | 1933 | 403 | 0 | 431 | 0 |
| anchor = admission | 12693 | 0 | 520 | 0 | 408 | 0 |
| unit = patient | 12693 | 0 | 520 | 0 | 511 | 0 |
| grid: chain_transfers=True, readmit_type=all | 12693 | 0 | 520 | 0 | 511 | 0 |
| grid: chain_transfers=True, readmit_type=unplanned | 12693 | 0 | 520 | 0 | 511 | 0 |
| grid: chain_transfers=False, readmit_type=all | 13499 | 0 | 520 | 0 | 535 | 0 |
| grid: chain_transfers=False, readmit_type=unplanned | 13499 | 0 | 520 | 0 | 535 | 0 |
