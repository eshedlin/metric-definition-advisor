# Worked example: incidence from routine data

```bash
python run_example.py --bootstrap 200 --report output
```

## Outputs of this run

- [Reader's report](output/reader_report.md): the findings in plain language, as the skill now delivers them.
- Technical package from `report_bundle`: [report.md](output/report.md), [forest plot](output/forest.png), [decision tree](output/tree.png) and [full table](output/full_table.md).

Generated with the current engine; rerunning the command above reproduces them (seeded).

Synthetic data (seeded). True onset rate: 6.0 per 1,000 person-years, plus 4.0 per 1,000 PY one-off "rule-out" codes that never recur. 4% of people are already ill when they enrol, and ill people have a follow-up record every 120–420 days (15% stop after each visit). Diagnosis records run to the end of 2026, so confirmation windows for 2024 cases are not cut by the data end; they can still be cut by an individual's coverage ending (1 person under the 365-day and 2 under the 730-day definition in the baseline population, reported as the diagnostic `unconfirmed_cut_by_coverage_end`).

Results with a 200-replicate cluster bootstrap by person, materiality m = 0.5 per 1,000 PY (baseline 9.15 per 1,000 PY; paired 95% CI of each change in brackets; class by where that CI sits relative to ±m). B = 200 is enough to illustrate; use ≥ 1000 for reported classes.

- **No washout** counts prevalent patients' routine follow-up records as new cases: +31.2 (+29.1 to +33.9), material. The single most dangerous fork.
- **Keeping people with short enrolment** as if they had no history: +5.0 (+3.8 to +6.0), material.
- **Case confirmation** removes the rule-out codes but also misses true cases whose second record comes late or never: 4.4 with a 365-day window, 5.4 with 730 days (both material changes), both below the true 6.0. The visit pattern alone predicts this: P(second record within 365 days) = 0.85 × (365 − 120)/300 ≈ 0.69, so 6.0 × 0.69 ≈ 4.2; within 730 days ≈ 0.85, so ≈ 5.1. Neither 1 record (biased up by rule-outs) nor 2 records (biased down) is unbiased. Choosing between them needs validation evidence (PPV and sensitivity of each definition), not sensitivity analysis alone.
- **Washout of 1 or 5 years instead of 2**: +0.52 (−0.02 to +1.11) and +0.33 (−0.78 to +1.37), both indeterminate: this data cannot tell whether the washout length matters at m = 0.5. With people who lack the full washout excluded, a longer washout also shrinks the population (person-time falls by about 45% at 5 years), so these changes mix the washout rule with who is counted; to isolate the rule, compare washout lengths within one population (e.g. people enrolled at least 5 years).
- **Prevalent cases kept in the denominator**: −0.48 (−0.55 to −0.40). Precisely estimated because only the denominator moves, but the CI straddles −m, so it is formally indeterminate; it is also a design question (prevalent cases are not at risk), which settles it regardless.
- **Mid-year population × 1 year instead of person-time**: −0.02 (−0.03 to −0.01), negligible. Small forks are findings too: they can be settled by convention without debate.

The `2dx` options raise `NotEvaluable` if the confirmation window would run past the end of the diagnosis data, instead of silently counting unconfirmable cases as non-cases.
