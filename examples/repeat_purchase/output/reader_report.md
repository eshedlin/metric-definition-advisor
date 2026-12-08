# Repeat purchase of new customers: the window length is a choice of purpose, not a detail

Two of nine decisions move the repeat purchase rate by more than one percentage point, and the window length dominates. For measuring re-engagement, the recommended definition is the reference itself: **29.2%** (95% CI 28.6% to 29.8%). Revenue planning needs a different quantity: **$33.64 of repeat spend per new customer** within 180 days ($32.27 to $35.19).

- When the window starts also matters, because early-month customers can get extra time.
- Every cleaning decision (same-day orders, zero amounts, very large first orders) moves the rate by less than one point.

*Real data: CDNOW transactions (Fader & Hardie, 2001). The technical package with every table is in [report.md](report.md).*

## What we checked and why

23,570 customers who first bought at the online music store CDNOW in January to March 1997, followed to June 1998.

| Item | Choice |
|---|---|
| Purposes | measuring re-engagement of new customers; revenue planning |
| Materiality | 1 percentage point, about 3% of the rate: the smallest change a campaign team would act on (an assumption to replace with the owner's threshold) |
| Judged on | the share of new customers who buy again within the window |
| Uncertainty | 1,000 bootstrap resamples by customer |

A share of customers fits re-engagement, because a campaign targets people. Revenue planning needs dollars, so its recommended quantity is different and is not compared with the rate.

## The decisions that change the result

**Across the paths of the tree, the rate runs from 17.5% to 38.7%, and the window length drives most of it.**

![Decision tree: how the window, its start and the cohort combine](tree.png)

### How long the window is

The window defines what "coming back" means. Within 30 days, fewer than one in five new customers buy again; within 180 days, 37.4%. Among customers who returned by June 1998, half did so within 57 days and 60% within 90 days. Re-engagement uses 90 days. It reports within a quarter and covers most early returns; the campaign horizon is an assumption to confirm with the owner. Revenue planning needs the fuller picture, so it uses 180 days.

### When the window starts

Starting at the end of the first month gives early-month customers up to 30 extra days. That adds 1.8 points (1.6 to 2.0). Both purposes start at the first purchase, so every customer gets the same time to return.

### Unresolved: January customers only

Restricting the cohort to January changes the rate by +0.7 points, but the uncertainty runs from −0.1 to +1.5. This is a change of scope, not a better definition. Both purposes keep the whole January to March cohort.

## The other decisions

**Five cleaning and counting decisions each move the rate by less than one point.**

![Each decision's change against the one-point materiality](forest.png)

| Decision | What we chose | Why | Certainty |
|---|---|---|---|
| Second order on the same day as the first | not a repeat | same-day records are usually one shopping visit | moderate |
| How weekly cohorts are combined | all customers together | one rate per customer, weeks weighted by size | high |
| Very large first orders (top 1%) | kept | no evidence they are resellers; large customers are real revenue | moderate |
| Which later purchases count | positive amounts only | a zero record is not a customer coming back to buy | high |
| The last day of the window | counted | "within 90 days" includes day 90 | high |

Whether the customers were really new is settled by the data source: the cohort is first-ever CDNOW buyers.

## What the data cannot answer

- **Customers who could no longer buy** (moved, closed account): no account status; they count as not returning, so the rate may be too low.
- **Which channel or campaign gets the credit**: no channel data, so the rate cannot be split by what brought the customer.

## The recommended definitions

> **Re-engagement:** the share of customers whose first CDNOW purchase was in January to March 1997 and who made another paid purchase within 90 days. The second purchase must be on a later day, and day 90 counts. Rate: 29.2% (95% CI 28.6% to 29.8%).

> **Revenue planning:** repeat spend per new customer within 180 days of the first purchase: $33.64 (95% CI $32.27 to $35.19). How much it depends on the other decisions was not examined; that needs a run with spend as the metric and a dollar threshold.

How it was checked:
1. Every decision was written down with its options and a recommendation for each purpose before anything was computed.
2. Each option was run on the full data, one decision at a time, against the reference.
3. Uncertainty came from 1,000 bootstrap resamples of customers, paired across options.
4. The three most important decisions were combined in a decision tree.

## Reference

Fader, P. S., & Hardie, B. G. S. (2001). Forecasting repeat sales at CDNOW: A case study. *Interfaces, 31*(3, Suppl.), S94–S107. https://doi.org/10.1287/inte.31.3s.94.9683
