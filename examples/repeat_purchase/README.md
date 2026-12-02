# Worked example on real data: repeat purchase rate of new customers

```bash
pip install lifetimes            # ships the CDNOW transaction data
python run_example.py 1000 out_repeat
```

Real transactions of 23,570 customers who first bought at the online music store CDNOW in January to March 1997, followed to June 1998. The metric: the share of new customers who buy again within 90 days.

What the run shows (1,000 cluster-bootstrap resamples by customer, materiality 1 percentage point):

- **The window length is a choice of purpose, not a detail**: 17.5% within 30 days, 29.2% within 90, 37.5% within 180. The report recommends 90 days for measuring re-engagement and 180 days for revenue planning, with the reasons.
- **Starting the window at the end of the first month instead of the first purchase** adds 1.8 points, because early-month customers get extra time.
- **Restricting to January customers** is unresolved: +0.7 points with a CI that crosses the threshold.
- **Same-day second orders, zero-amount records, very large first orders, the last day of the window and how weekly cohorts are combined** do not change the result.
- The inventory lists what the data cannot check: whether the customers were really new before 1997, and customers who could no longer buy.
