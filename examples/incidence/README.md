# Worked example: incidence from routine data

```bash
python run_example.py --out incidence_report
```

Synthetic data (seeded, true onset rate 6.0 per 1,000 PY plus 4.0 per 1,000 PY one-off "rule-out" codes). What the run shows:

- **No washout** counts prevalent patients' routine follow-up visits as new cases: 9.9 → 40.7 per 1,000 PY. The single most dangerous fork.
- **Keeping people with short enrolment** as if they had no history: +4.4 per 1,000 PY.
- **Case confirmation (2 records)** removes rule-out codes but also true cases whose second record falls after the data end: 9.9 → 3.0 (365 days) or 3.5 (730 days), both *below* the true 6.0. Neither 1dx nor 2dx is unbiased here; the confirmation window must fit the visit pattern and the available follow-up.
- **Mid-year population vs person-time** barely mattered in this data (-0.03). Small forks are findings too: they can be fixed by convention without debate.
