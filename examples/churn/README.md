# Worked example: monthly customer churn

```bash
python run_example.py --bootstrap 100 --report output
```

## Outputs of this run

- [Reader's report](output/reader_report.md): the findings in plain language, as the skill now delivers them.
- Technical package from `report_bundle`: [report.md](output/report.md), [forest plot](output/forest.png), [decision tree](output/tree.png) and [full table](output/full_table.md).

Generated with the current engine; rerunning the command above reproduces them (seeded).

Synthetic activity logs (seeded) with steady users, seasonal users with long natural gaps, and true leavers.

**Definition used.** A customer has churned when a gap after an activity exceeds T days. The churn date is last activity + T (baseline) or, as an alternative, the last activity itself. The risk set for October is everyone seen before October whose first churn date, under the same assignment, is not before 1 October (not yet churned), so each churner enters exactly one month's numerator and is not kept in later months' denominators.

Results with a 100-replicate cluster bootstrap by customer, materiality m = 1 pp (baseline 9.20%, T = 60 days; paired 95% CI of each change in brackets; class by where that CI sits relative to ±m). B = 100 is enough to illustrate; use ≥ 1000 for reported classes.

- **Inactivity threshold**: 30 days gives 19.6% (+10.4 pp, +9.0 to +11.7); 90 days gives 6.8% (−2.4 pp, −3.5 to −1.4). Both material. Short thresholds call seasonal users' natural gaps churn. The denominator moves too (3,906 / 4,415 / 4,754), because T also decides who is still active at the start.
- **Which month a churn belongs to**: the month the threshold is reached (baseline) or the month of last activity: 9.0% (−0.2 pp, −1.3 to +1.0), indeterminate. The risk set changes with the assignment (4,415 vs 3,612 customers), and once it does, the two conventions give almost the same rate. The risk set must follow the same assignment as the numerator: keeping customers who already churned before October (under the last-activity convention) in the denominator would make this fork look like a real difference when it is an artefact of an inconsistent risk set.
- **Quick returners** (back within 90 days of the churn date) reclassified as not churned: 5.8% (−3.4 pp, −4.0 to −2.9), material. This needs 90 days of data after the month and raises `NotEvaluable` otherwise.
- **Including customers who joined during October**: no new churners (with T = 60 nobody who joins in October can reach 60 inactive days within October), so only the denominator grows: −0.68 pp (−0.78 to −0.59), negligible: the CI lies entirely within ±1 pp.
