# Worked example: monthly customer churn

```bash
python run_example.py --out churn_report
```

Synthetic activity logs (seeded) with steady users, seasonal users with long natural gaps, and true leavers. What the run shows:

- **"Active at start" with a 90-day lookback** instead of 30 nearly doubles churn (9.8% → 19.6%): customers who had already left enter the denominator and then "churn" again.
- **Inactivity threshold** 30 vs 60 vs 90 days: 14.2% / 9.8% / 8.0%. Short thresholds call seasonal gaps churn.
- **Returners reclassified** as non-churn: 9.8% → 6.7%, and this number keeps changing as more data arrive.
- **Including customers who joined during the month** changed almost nothing here.
