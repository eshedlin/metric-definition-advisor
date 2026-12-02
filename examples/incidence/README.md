# Worked example: incidence from routine data

```bash
python run_example.py --bootstrap 200 --out incidence_report
```

Synthetic data (seeded). True onset rate: 6.0 per 1,000 person-years, plus 4.0 per 1,000 PY one-off "rule-out" codes that never recur. 4% of people are already ill when they enrol, and ill people have a follow-up record every 120–420 days (15% stop after each visit). Diagnosis records run to the end of 2026, so confirmation windows for 2024 cases are fully observed.

Results with a 200-replicate cluster bootstrap by person (baseline 9.15 per 1,000 PY; paired 95% CI of each change in brackets):

- **No washout** counts prevalent patients' routine follow-up records as new cases: +31.2 (+29.1 to +33.9). The single most dangerous fork.
- **Keeping people with short enrolment** as if they had no history: +5.0 (+3.8 to +6.0).
- **Case confirmation** removes the rule-out codes but also misses true cases whose second record comes late or never: 4.4 with a 365-day window, 5.4 with 730 days, both below the true 6.0. The visit pattern alone predicts this: P(second record within 365 days) = 0.85 × (365 − 120)/300 ≈ 0.69, so 6.0 × 0.69 ≈ 4.2; within 730 days ≈ 0.85, so ≈ 5.1. Neither 1 record (biased up by rule-outs) nor 2 records (biased down) is unbiased. Choosing between them needs validation evidence (PPV and sensitivity of each definition), not sensitivity analysis alone.
- **Washout of 1 or 5 years instead of 2**: point changes of +0.5 and +0.3 with CIs that include 0. Not a decision-relevant fork in this data.
- **Prevalent cases kept in the denominator**: −0.48 (−0.55 to −0.40). Small but certain, because only the denominator moves.
- **Mid-year population × 1 year instead of person-time**: −0.02. Small forks are findings too: they can be settled by convention without debate.

The `2dx` options raise `NotEvaluable` if the confirmation window would run past the end of the diagnosis data, instead of silently counting unconfirmable cases as non-cases.
