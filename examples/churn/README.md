# Worked example: monthly customer churn

```bash
python run_example.py --bootstrap 100 --out churn_report
```

Synthetic activity logs (seeded) with steady users, seasonal users with long natural gaps, and true leavers.

**Definition used.** A customer has churned after T days without activity. The denominator is everyone active at the start of October 2024 who has not yet churned (last activity less than T days before 1 October). A customer churns in October if their first churn point (last activity followed by a gap longer than T, or by the end of the data) has its churn date in October. "Active at start" therefore uses the same T as the churn rule, so the two cannot contradict each other.

Results with a 100-replicate cluster bootstrap by customer (baseline 8.87%, T = 60 days; paired 95% CI of each change in brackets):

- **Inactivity threshold**: 30 days gives 19.0% (+10.2 pp, +8.8 to +11.4); 90 days gives 6.6% (−2.3 pp, −3.5 to −1.3). Short thresholds call seasonal users' natural gaps churn. The denominator moves too (3,877 / 4,399 / 4,745), because T also decides who is still active at the start.
- **Which month a churn belongs to**: the month the threshold is reached (baseline) or the month of last activity, 7.4% (−1.5 pp, −2.5 to −0.2). Both are defensible; they answer "when did we learn" vs "when did they leave".
- **Quick returners** (back within 90 days of the churn date) reclassified as not churned: 5.6% (−3.3 pp, −3.8 to −2.8). This needs 90 days of data after the month and raises `NotEvaluable` otherwise.
- **Including customers who joined during October**: no new churners (with T = 60 nobody who joins in October can reach 60 inactive days within October), so only the denominator grows: −0.66 pp, with a CI that excludes 0 but stays under the 1 pp materiality threshold.
