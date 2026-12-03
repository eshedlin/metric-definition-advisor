# Worked example: hospital readmission within N days

This is one illustrative domain, not the focus of the skill. Run it with:

```bash
python make_synthetic_admissions.py --out adm.csv
python readmission_sensitivity.py adm.csv --status-col discharge_status --planned-col planned --death-col death_date \
    --grid chain_transfers readmit_type --bootstrap 100 --materiality 1 --report output
```

## Outputs of this run

- [Reader's report](output/reader_report.md): the findings in plain language, as the skill now delivers them.
- Technical package from `report_bundle`: [report.md](output/report.md), [forest plot](output/forest.png), [decision tree](output/tree.png) and [full table](output/full_table.md).

Generated with the current engine; rerunning the command above reproduces them (seeded).

On the synthetic data (100-replicate cluster bootstrap by patient, paired 95% CIs, materiality m = 1 pp) four forks were material: transfer handling (+5.1 pp, +4.7 to +5.5, when transfers count as readmissions), the time anchor (−3.3 pp, −3.6 to −3.0, from admission instead of discharge), unplanned-only readmissions (−1.5 pp, −1.8 to −1.3) and not letting readmissions serve as new index admissions (−1.5 pp, −1.9 to −1.2). The other forks were negligible at this m. B = 100 is enough to illustrate; use ≥ 1000 for reported classes. The patient-level rate (27.4%, any readmission in the period) is a different quantity, so the engine reports it without a delta. Excluding post-discharge deaths moved the rate exactly as framework §3.2 predicts (unrounded baseline 2240/11662 divided by (1 - 160/11662) = 2240/11502 = 19.47%).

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
| Grain (1) | index admission vs patient | Event-level weights frequent admitters (framework §3.4) | Admission-level > average per-patient risk when frequent admitters are also higher-risk (Cov(k, p) > 0, the usual case); "patient readmitted at least once in the period" is a third quantity that grows with period length | Say which patient-level quantity you mean; with admission-level rows, cluster CIs by patient |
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

Index = acute inpatient episode (transfers merged) ending in a live discharge, excluding discharges in the last 30 days of data. Outcome = any acute admission (to any hospital in the data) with admission date 0–30 days after index discharge date. A same-day return is merged into the index episode only when the index stay is flagged as a transfer; an unflagged same-day return counts as a readmission. Measures differ on this rule, so state it and check the benchmark you must match. Binary per index. Deaths after discharge without readmission stay in the denominator (CIF estimand); 30-day post-discharge mortality reported alongside. Readmissions may serve as new index admissions. Report all-cause and, if codes allow, unplanned.

Every element above is a default, not a rule; Step 1 (estimand) overrides it.

## Script

`readmission_sensitivity.py` (this folder) is a command-line tool built on `scripts/fork_engine.py`: it implements these forks one at a time from a baseline, an optional full grid, and a cluster bootstrap by patient. Overlapping or nested stays are always merged into one episode; a later episode is a readmission of an index only if it starts on or after the index discharge, under the same rule for every fork.

## References

Horwitz, L. I., Grady, J. N., Cohen, D. B., Lin, Z., Volpe, M., Ngo, C. K., Masica, A. L., Long, T., Wang, J., Keenan, M., Montague, J., Suter, L. G., Ross, J. S., Drye, E. E., Krumholz, H. M., & Bernheim, S. M. (2015). Development and validation of an algorithm to identify planned readmissions from claims data. *Journal of Hospital Medicine, 10*(10), 670–677. https://doi.org/10.1002/jhm.2416

Horwitz, L. I., Partovian, C., Lin, Z., Grady, J. N., Herrin, J., Conover, M., Montague, J., Dillaway, C., Bartczak, K., Suter, L. G., Ross, J. S., Bernheim, S. M., Krumholz, H. M., & Drye, E. E. (2014). Development and use of an administrative claims measure for profiling hospital-wide performance on 30-day unplanned readmission. *Annals of Internal Medicine, 161*(10 Suppl), S66–S75. https://doi.org/10.7326/M13-3000

Jencks, S. F., Williams, M. V., & Coleman, E. A. (2009). Rehospitalizations among patients in the Medicare fee-for-service program. *New England Journal of Medicine, 360*(14), 1418–1428. https://doi.org/10.1056/NEJMsa0803563
