# Worked example: monthly customer churn

```bash
python run_example.py --bootstrap 100 --out churn_report
```

Synthetic activity logs (seeded) with steady users, seasonal users with long natural gaps, and true leavers.

**Definition used.** A customer has churned after T days without activity. The denominator is everyone active at the start of October 2024 who has not yet churned (last activity at most T days before 1 October). A customer churns in October if their first churn point (last activity followed by a gap longer than T, or by the end of the data) has its churn date in October; the churn date is last activity + T. "Active at start" therefore uses the same T as the churn rule, so the two cannot contradict each other.

Results with a 100-replicate cluster bootstrap by customer, materiality m = 1 pp (baseline 9.20%, T = 60 days; paired 95% CI of each change in brackets; class by where that CI sits relative to ±m). B = 100 is enough to illustrate; use ≥ 1000 for reported classes.

- **Inactivity threshold**: 30 days gives 19.6% (+10.4 pp, +9.0 to +11.7); 90 days gives 6.8% (−2.4 pp, −3.5 to −1.4). Both material. Short thresholds call seasonal users' natural gaps churn. The denominator moves too (3,906 / 4,415 / 4,754), because T also decides who is still active at the start.
- **Which month a churn belongs to**: the month the threshold is reached (baseline) or the month of last activity, 7.4% (−1.8 pp, −2.9 to −0.6), indeterminate: the CI crosses −1 pp. Both are defensible; they answer "when did we learn" vs "when did they leave".
- **Quick returners** (back within 90 days of the churn date) reclassified as not churned: 5.8% (−3.4 pp, −4.0 to −2.9), material. This needs 90 days of data after the month and raises `NotEvaluable` otherwise.
- **Including customers who joined during October**: no new churners (with T = 60 nobody who joins in October can reach 60 inactive days within October), so only the denominator grows: −0.68 pp (−0.78 to −0.59), negligible: the CI lies entirely within ±1 pp.
