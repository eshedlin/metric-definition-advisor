# Worked example on real data: repeat purchase rate of new customers

```bash
pip install lifetimes            # ships the CDNOW transaction data
python run_example.py 1000 output
```

## Outputs of this run

- [Reader's report](output/reader_report.md): the findings in plain language, as the skill now delivers them.
- Technical package from `report_bundle`: [report.md](output/report.md), [forest plot](output/forest.png), [decision tree](output/tree.png) and [full table](output/full_table.md).

Generated with the current engine; rerunning the command above reproduces them (seeded).

Real transactions of 23,570 customers who first bought at the online music store CDNOW in January to March 1997, followed to June 1998. The metric: the share of new customers who buy again within 90 days.

What the run shows (1,000 cluster-bootstrap resamples by customer; materiality 1 percentage point, an assumption for the example):

- **The window length is a choice of purpose, not a detail**: 17.5% within 30 days, 29.2% within 90, 37.4% within 180. Among customers who returned by June 1998, the median time to the second paid purchase was 57 days and 60% returned within 90 days.
- **The two purposes need different quantities.** For re-engagement the recommended definition is the reference itself: 29.2% (95% CI 28.6% to 29.8%). For revenue planning a share of customers is the wrong quantity, so the report recommends repeat spend per new customer within 180 days: 33.64 dollars (32.27 to 35.19), shown as a different quantity and never compared with the rate.
- **Starting the window at the end of the first month instead of the first purchase** adds 1.8 points (1.6 to 2.0), because early-month customers get extra time.
- **Restricting to January customers** is unresolved: +0.7 points (−0.1 to +1.5), a CI that crosses the threshold. It is a scope change, not a better definition.
- **Same-day second orders, zero-amount records, a $5 minimum, very large first orders, the last day of the window and how weekly cohorts are combined** do not change the result.
- Whether the customers were really new is settled by the data source: the cohort is first-ever CDNOW buyers (Fader & Hardie, 2001). The data cannot check customers who could no longer buy, or which channel brought them.

Fader, P. S., & Hardie, B. G. S. (2001). Forecasting repeat sales at CDNOW: A case study. *Interfaces, 31*(3, Suppl.), S94-S107. https://doi.org/10.1287/inte.31.3s.94.9683
