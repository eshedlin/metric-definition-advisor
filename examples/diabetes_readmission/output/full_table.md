# 30-day readmission after inpatient stays of patients with diabetes, 130 US hospitals (1999-2008)

## Baseline definition

- **unit** = `encounter`: What is counted?
- **readmit_type** = `all`: Which readmissions count?
- **outcome** = `30d`: Which readmission window?
- **exclude_expired** = `True`: In-hospital deaths in the denominator?
- **exclude_hospice** = `True`: Discharges to hospice?
- **exclude_transfer_out** = `True`: Transfers out to another acute hospital as index admissions?
- **exclude_transfer_in** = `False`: Patients transferred in from another hospital as index admissions?
- **exclude_ama** = `False`: Discharges against medical advice?
- **exclude_elective_index** = `False`: Elective (planned) index admissions?
- **exclude_psych_obst** = `False`: Psychiatric and obstetric index admissions?
- **unknown_discharge** = `keep`: Missing discharge code?
- **readmit_as_index** = `True`: Can a readmission also be an index admission?

CI method: percentile bootstrap, 1000 resamples (paired across scenarios); 71518 clusters, level 95%.

## Results

| Scenario | Estimate | 95% CI | Num | Den | Δ num | Δ den | Δ abs pp | Δ 95% CI | Δ rel | Note |
|---|---|---|---|---|---|---|---|---|---|---|
| BASELINE | 11.29% | 11.05% to 11.53% | 10972 | 97215 | +0 | +0 | +0.00 |  | +0.0% |  |
| unit = first_encounter [material] | 8.86% | 8.63% to 9.07% | 6065 | 68434 | -4907 | -28781 | -2.42 | -2.60 to -2.26 | -21.5% |  |
| unit = patient_any | 12.5% (% of patients readmitted in the period) | 12.2% to 12.7% | 8590 | 68797 |  |  |  |  |  | unit differs from baseline: not compared |
| readmit_type = unplanned_approx [material] | 9.84% | 9.62% to 10.07% | 9569 | 97215 | -1403 | +0 | -1.44 | -1.52 to -1.36 | -12.8% |  |
| outcome = any | 47.1% (% of index admissions followed by a readmission at any time) | 46.7% to 47.5% | 45806 | 97215 |  |  |  |  |  | unit differs from baseline: not compared |
| exclude_expired = False [negligible] | 11.10% | 10.87% to 11.34% | 10972 | 98867 | +0 | +1652 | -0.19 | -0.20 to -0.18 | -1.7% |  |
| exclude_hospice = False [negligible] | 11.24% | 11.01% to 11.49% | 11015 | 97986 | +43 | +771 | -0.04 | -0.06 to -0.03 | -0.4% |  |
| exclude_transfer_out = False [negligible] | 11.39% | 11.16% to 11.64% | 11314 | 99343 | +342 | +2128 | +0.10 | +0.07 to +0.14 | +0.9% |  |
| exclude_transfer_in = True [negligible] | 11.37% | 11.12% to 11.62% | 10703 | 94169 | -269 | -3046 | +0.08 | +0.05 to +0.11 | +0.7% |  |
| exclude_ama = True [negligible] | 11.27% | 11.03% to 11.52% | 10882 | 96592 | -90 | -623 | -0.02 | -0.04 to -0.00 | -0.2% |  |
| exclude_elective_index = True [negligible] | 11.55% | 11.29% to 11.81% | 9101 | 78803 | -1871 | -18412 | +0.26 | +0.17 to +0.36 | +2.3% |  |
| exclude_psych_obst = True [negligible] | 11.36% | 11.12% to 11.61% | 10721 | 94377 | -251 | -2838 | +0.07 | +0.04 to +0.10 | +0.7% |  |
| unknown_discharge = exclude [negligible] | 11.26% | 11.03% to 11.51% | 10421 | 92535 | -551 | -4680 | -0.02 | -0.08 to +0.03 | -0.2% |  |
| readmit_as_index = False [negligible] | 10.43% | 10.22% to 10.64% | 9344 | 89585 | -1628 | -7630 | -0.86 | -0.96 to -0.76 | -7.6% |  |

Materiality m = 1 pp. Classes use the paired CI of the change: [material] CI entirely beyond ±m; [negligible] CI entirely within ±m; [indeterminate] CI overlaps ±m. When the point lies outside its own CI, the class needs the percentile CI and the basic (bias-reflected) CI both on the same side of ±m. Without bootstrap only point changes ≥ m are marked. Classifications near a boundary can flip with bootstrap noise: use ≥ 1000 resamples for reported classes.
