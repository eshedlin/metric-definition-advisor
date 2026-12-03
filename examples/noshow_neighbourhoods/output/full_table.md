# How far neighbourhoods move relative to the city: appointment no-shows, Vitoria 2016

## Baseline definition

- **same_day** = `keep`: Include appointments booked for the same day?
- **grain** = `appointment`: What is counted?
- **same_day_dups** = `keep`: Several appointments of one patient on the same day?
- **validity** = `keep`: What to do with suspect records?
- **saturday** = `keep`: Saturday appointments?
- **frequent** = `keep`: Patients with more than 10 appointments in the period?

CI method: percentile bootstrap, 1000 resamples (paired across scenarios); 62299 clusters, level 95%.

## Results

| Scenario | Estimate | 95% CI | Δ abs pp | Δ 95% CI | Δ rel | Note |
|---|---|---|---|---|---|---|
| BASELINE | 0.000 | 0.000 to 0.000 | +0.00 |  |  |  |
| same_day = drop [material] | 2.117 | 1.958 to 2.450 | +2.12 | +1.96 to +2.45 |  |  |
| grain = patient | 1.623 pp, per patient | 1.616 to 2.119 |  |  |  | unit differs from baseline: not compared |
| same_day_dups = one [negligible (point outside bootstrap CI)] | 0.539 | 0.555 to 0.754 | +0.54 | +0.56 to +0.75 |  |  |
| validity = drop_impossible [negligible] | 0.009 | 0.002 to 0.017 | +0.01 | +0.00 to +0.02 |  |  |
| validity = drop_impossible_age0 [negligible (point outside bootstrap CI)] | 0.220 | 0.232 to 0.330 | +0.22 | +0.23 to +0.33 |  |  |
| saturday = drop [negligible] | 0.008 | 0.004 to 0.017 | +0.01 | +0.00 to +0.02 |  |  |
| frequent = drop [negligible] | 0.466 | 0.399 to 0.646 | +0.47 | +0.40 to +0.65 |  |  |

Materiality m = 1 pp. Classes use the paired CI of the change: [material] CI entirely beyond ±m; [negligible] CI entirely within ±m; [indeterminate] CI overlaps ±m. When the point lies outside its own CI, the class needs the percentile CI and the basic (bias-reflected) CI both on the same side of ±m. Without bootstrap only point changes ≥ m are marked. Classifications near a boundary can flip with bootstrap noise: use ≥ 1000 resamples for reported classes.
