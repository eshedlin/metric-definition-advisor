# Incidence 2024 per 1,000 person-years

## Baseline definition

- **washout_years** = `2`: Years without a diagnosis required before a 2024 diagnosis counts as new
- **short_lookback** = `exclude`: People enrolled for less than the washout: exclude vs treat as having no history
- **prevalent_in_den** = `exclude`: Prevalent cases (diagnosed in washout): removed from person-time vs kept
- **case_def** = `1dx`: Case = one diagnosis vs confirmed by a second diagnosis within 365 / 730 days
- **denominator** = `person_time`: Person-years at risk vs population covered on 1 July x 1 year (approximation; numerator still includes cases among people not covered on 1 July)

CI method: percentile bootstrap, 200 resamples (paired across scenarios); 30000 clusters, level 95%.

## Results

| Scenario | Estimate | 95% CI | Num | Den | Δ num | Δ den | Δ abs per 1,000 PY | Δ 95% CI | Δ rel | Note |
|---|---|---|---|---|---|---|---|---|---|---|
| BASELINE | 9.151 | 7.680 to 10.429 | 174 | 19014.3 | +0 | +0 | +0.00 |  | +0.0% |  |
| washout_years = 0 [material] | 40.346 | 37.819 to 42.841 | 1092 | 27065.8 | +918 | +8051.44 | +31.20 | +29.05 to +33.92 | +340.9% |  |
| washout_years = 1 [indeterminate] | 9.675 | 8.484 to 10.996 | 214 | 22119 | +40 | +3104.72 | +0.52 | -0.02 to +1.11 | +5.7% |  |
| washout_years = 5 [indeterminate] | 9.478 | 7.823 to 10.982 | 99 | 10445.6 | -75 | -8568.71 | +0.33 | -0.78 to +1.37 | +3.6% |  |
| short_lookback = include [material] | 14.141 | 12.710 to 15.603 | 371 | 26234.8 | +197 | +7220.52 | +4.99 | +3.81 to +6.03 | +54.5% |  |
| prevalent_in_den = keep [indeterminate] | 8.672 | 7.278 to 9.877 | 174 | 20063.5 | +0 | +1049.21 | -0.48 | -0.55 to -0.40 | -5.2% |  |
| case_def = 2dx [material] | 4.408 | 3.529 to 5.368 | 84 | 19056.7 | -90 | +42.3546 | -4.74 | -5.75 to -3.89 | -51.8% |  |
| case_def = 2dx_730 [material] | 5.407 | 4.458 to 6.490 | 103 | 19048 | -71 | +33.6728 | -3.74 | -4.54 to -2.76 | -40.9% |  |
| denominator = midyear_pop [negligible] | 9.128 | 7.668 to 10.392 | 174 | 19063 | +0 | +48.6783 | -0.02 | -0.03 to -0.01 | -0.3% |  |
| grid: washout_years=2, case_def=1dx | 9.151 | 7.680 to 10.429 | 174 | 19014.3 | +0 | +0 | +0.00 | +0.00 to +0.00 | +0.0% | = baseline |
| grid: washout_years=2, case_def=2dx [material] | 4.408 | 3.529 to 5.368 | 84 | 19056.7 | -90 | +42.3546 | -4.74 | -5.75 to -3.89 | -51.8% |  |
| grid: washout_years=2, case_def=2dx_730 [material] | 5.407 | 4.458 to 6.490 | 103 | 19048 | -71 | +33.6728 | -3.74 | -4.54 to -2.76 | -40.9% |  |
| grid: washout_years=0, case_def=1dx [material] | 40.346 | 37.819 to 42.841 | 1092 | 27065.8 | +918 | +8051.44 | +31.20 | +29.05 to +33.92 | +340.9% |  |
| grid: washout_years=0, case_def=2dx [material] | 26.401 | 24.497 to 28.401 | 720 | 27272.1 | +546 | +8257.77 | +17.25 | +15.06 to +19.41 | +188.5% |  |
| grid: washout_years=0, case_def=2dx_730 [material] | 31.330 | 29.395 to 33.560 | 852 | 27194.6 | +678 | +8180.24 | +22.18 | +20.08 to +24.47 | +242.4% |  |
| grid: washout_years=1, case_def=1dx [indeterminate] | 9.675 | 8.484 to 10.996 | 214 | 22119 | +40 | +3104.72 | +0.52 | -0.02 to +1.11 | +5.7% |  |
| grid: washout_years=1, case_def=2dx [material] | 4.464 | 3.742 to 5.267 | 99 | 22176.4 | -75 | +3162.03 | -4.69 | -5.79 to -3.75 | -51.2% |  |
| grid: washout_years=1, case_def=2dx_730 [material] | 5.504 | 4.594 to 6.508 | 122 | 22165.3 | -52 | +3150.98 | -3.65 | -4.56 to -2.68 | -39.9% |  |
| grid: washout_years=5, case_def=1dx [indeterminate] | 9.478 | 7.823 to 10.982 | 99 | 10445.6 | -75 | -8568.71 | +0.33 | -0.78 to +1.37 | +3.6% |  |
| grid: washout_years=5, case_def=2dx [material] | 4.584 | 3.343 to 5.766 | 48 | 10470.3 | -126 | -8544.02 | -4.57 | -5.87 to -3.38 | -49.9% |  |
| grid: washout_years=5, case_def=2dx_730 [material] | 5.446 | 3.850 to 6.752 | 57 | 10465.5 | -117 | -8548.8 | -3.70 | -5.09 to -2.54 | -40.5% |  |

Materiality m = 0.5 per 1,000 PY. Classes use the paired CI of the change: [material] CI entirely beyond ±m; [negligible] CI entirely within ±m; [indeterminate] CI overlaps ±m. When the point lies outside its own CI, the class needs the percentile CI and the basic (bias-reflected) CI both on the same side of ±m. Without bootstrap only point changes ≥ m are marked. Classifications near a boundary can flip with bootstrap noise: use ≥ 1000 resamples for reported classes.

## Diagnostics

| Scenario | prevalent_found | unconfirmed_cut_by_coverage_end |
|---|---|---|
| BASELINE | 1050 | 0 |
| washout_years = 0 | 0 | 0 |
| washout_years = 1 | 918 | 0 |
| washout_years = 5 | 915 | 0 |
| short_lookback = include | 1262 | 0 |
| prevalent_in_den = keep | 1050 | 0 |
| case_def = 2dx | 1050 | 1 |
| case_def = 2dx_730 | 1050 | 2 |
| denominator = midyear_pop | 1050 | 0 |
| grid: washout_years=2, case_def=1dx | 1050 | 0 |
| grid: washout_years=2, case_def=2dx | 1050 | 1 |
| grid: washout_years=2, case_def=2dx_730 | 1050 | 2 |
| grid: washout_years=0, case_def=1dx | 0 | 0 |
| grid: washout_years=0, case_def=2dx | 0 | 7 |
| grid: washout_years=0, case_def=2dx_730 | 0 | 10 |
| grid: washout_years=1, case_def=1dx | 918 | 0 |
| grid: washout_years=1, case_def=2dx | 918 | 1 |
| grid: washout_years=1, case_def=2dx_730 | 918 | 2 |
| grid: washout_years=5, case_def=1dx | 915 | 0 |
| grid: washout_years=5, case_def=2dx | 915 | 1 |
| grid: washout_years=5, case_def=2dx_730 | 915 | 2 |
