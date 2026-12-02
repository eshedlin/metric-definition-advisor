# Worked example: hospital readmission within N days

This is one illustrative domain, not the focus of the skill. Run it with:

```bash
python make_synthetic_admissions.py --out adm.csv
python readmission_sensitivity.py adm.csv --status-col discharge_status --planned-col planned --death-col death_date --grid chain_transfers readmit_type
```

On the synthetic data the largest forks were grain (+8.2 pp for patient-level "any readmission"), transfer handling (+5.1 pp when transfers are counted as readmissions) and the time anchor (-3.3 pp from admission instead of discharge). Excluding post-discharge deaths moved the rate exactly as framework §3.2 predicts (19.21% / (1 - 160/11662) = 19.47%).

## Estimands (choose first)

| Purpose | Typical estimand | Implications |
|---|---|---|
| Provider quality comparison | Risk of unplanned readmission after discharge from this provider | Unplanned only, all-destination capture, risk adjustment, exclude transfers-out as index |
| System burden / capacity | Share of admissions that are returns | All-cause often acceptable, admission-level grain |
| Patient risk / prediction | Probability a patient is readmitted | Person-level or clustered admission-level, competing death modelled |
| Intervention evaluation | Effect of a programme on readmission | Pre-specified definition, same definition both arms, competing death reported |

The reference standard for quality comparison is the CMS/Yale hospital-wide measure: unplanned readmission to an acute-care hospital within 30 days of discharge from an index admission, identifying planned readmissions with a dedicated algorithm (Horwitz et al., 2014; Horwitz et al., 2015). For scale: in Medicare fee-for-service claims about one in five discharged patients was rehospitalized within 30 days (Jencks et al., 2009), and risk-standardized hospital rates ranged from 11.6% to 21.9% (median 15.8%) in the hospital-wide measure (Horwitz et al., 2014). A fork that moves the rate by 1–3 percentage points is therefore comparable to real differences between providers.

## Forks

| Fork (framework dim.) | Options | Mechanism | Expected direction | Notes |
|---|---|---|---|---|
| Grain (1) | index admission vs patient | Event-level weights frequent admitters (framework §3.4) | Admission-level > average per-patient risk; but "patient readmitted at least once in the period" is usually higher than both and grows with period length | Say which patient-level quantity you mean; cluster CIs at admission level |
| In-hospital death at index (2) | exclude vs keep | Kept: units that cannot be readmitted, zero events | Keeping lowers the rate | Almost always exclude: no "after discharge" exists |
| Discharge against medical advice (2) | exclude vs keep | Group with higher risk | Excluding usually lowers the rate | Quality measures commonly exclude; burden measures keep |
| Transfers (6) | merge into one episode vs separate | Separate: transfer counted as day-0 "readmission" | Separate inflates the rate, sometimes heavily | Use transfer flag if available; else gap rule (same/next day) |
| Same-day readmission vs transfer (6) | gap 0 vs 1 day | Defines which records merge | Larger gap = fewer readmissions | Check against a transfer flag when possible |
| Time zero (4) | discharge date vs admission date | From admission, long stays use up the window | Admission anchor lowers the rate | Discharge is standard for readmission |
| Boundary (5) | ≤ 30 vs < 30 days; day counting | framework §3.5 | `≤` slightly higher | Match the benchmark you compare to |
| Planned readmissions (3) | all-cause vs unplanned only | Removes scheduled care (chemo, staged surgery, delivery) | Unplanned is lower, can be much lower in oncology | Needs procedure/diagnosis codes and a planned algorithm |
| Cause (3) | all-cause vs related diagnosis | Related-only shrinks numerator | Lower | Related-cause definitions are fragile and code-dependent |
| Readmission as new index (2) | yes vs no | "No" removes readmissions from denominator | Usually lowers denominator and changes rate | CMS-type measures allow it in some versions; check the version you follow |
| Multiple readmissions (3) | first only vs count all | Count all = rate of readmissions, not risk | Count-all ≥ binary | Binary is standard |
| Death after discharge, no readmission (9) | keep as "no" vs exclude | framework §3.2, §3.6 | Excluding raises the rate | Keep = CIF estimand; exclude = conditional on survival. Report 30-day mortality alongside |
| Censoring at data end (8) | exclude last N days of discharges vs keep | framework §3.3 | Keeping lowers the rate | Exclude, or use survival methods |
| Coverage (10) | same hospital vs any hospital | Readmissions elsewhere are invisible | Single-site underestimates | Often the largest bias; its size varies by system, so measure it where linked data exist rather than assuming it |
| Observation stays / ED visits (3) | include vs exclude | Adds return events | Including raises | Policy-dependent; state explicitly |
| Psychiatric / rehab / day admissions (2,3) | include vs exclude as index or outcome | Different care types | Depends | Usually exclude as index for acute measures |
| Adjustment (11) | crude vs risk-standardised | Case-mix | Depends | Needed for provider comparisons; not for burden |

## Recommended default (quality/burden, when nothing else is specified)

Index = acute inpatient episode (transfers merged) ending in a live discharge, excluding discharges in the last 30 days of data. Outcome = any acute admission (to any hospital in the data) with admission date 1–30 days after index discharge date; same-day returns treated as transfers only if a transfer flag says so. Binary per index. Deaths after discharge without readmission stay in the denominator (CIF estimand); 30-day post-discharge mortality reported alongside. Readmissions may serve as new index admissions. Report all-cause and, if codes allow, unplanned.

Every element above is a default, not a rule; Step 1 (estimand) overrides it.

## Script

`readmission_sensitivity.py` (this folder) implements these forks one at a time from a baseline, plus an optional full grid.

## References

Horwitz, L. I., Grady, J. N., Cohen, D. B., Lin, Z., Volpe, M., [remaining authors to be completed]. (2015). Development and validation of an algorithm to identify planned readmissions from claims data. *Journal of Hospital Medicine, 10*(10), 670–677. https://doi.org/10.1002/jhm.2416

Horwitz, L. I., Partovian, C., Lin, Z., [remaining authors to be completed]. (2014). Development and use of an administrative claims measure for profiling hospital-wide performance on 30-day unplanned readmission. *Annals of Internal Medicine, 161*(10 Suppl), S66–S75. [DOI to be verified]

Jencks, S. F., Williams, M. V., & Coleman, E. A. (2009). Rehospitalizations among patients in the Medicare fee-for-service program. *New England Journal of Medicine, 360*(14), 1418–1428. https://doi.org/10.1056/NEJMsa0803563

> Bracketed placeholders mark metadata not yet verified against the publisher record. Complete them before publishing; never fill them from memory.
