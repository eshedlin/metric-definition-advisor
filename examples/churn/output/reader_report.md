# Monthly churn: the number depends mostly on how long "silent" has to last

For October, two of four decisions move monthly churn by more than one percentage point, and the inactivity threshold matters most. Recommended definitions give **9.0%** (95% CI 8.2% to 9.7%) to trigger retention action and **6.8%** (6.0% to 7.4%) for monthly management reporting.

- How many silent days count as churn is the decision to make carefully.
- Quick returners also matter, but neither purpose can wait the extra months needed to see them.

*Synthetic data (seeded), so the sizes illustrate mechanisms only. The technical package with every table is in [report.md](report.md).*

## What we checked and why

Activity logs of about 8,000 customers (synthetic), churn rate for October.

| Item | Choice |
|---|---|
| Purposes | triggering retention action; monthly management reporting |
| Materiality | 1 percentage point: about the month-to-month change a retention team reacts to (an assumption) |
| Judged on | the October churn rate: churners divided by customers still active on 1 October |
| Uncertainty | 100 bootstrap resamples by customer: enough to illustrate, not for reporting |

A share of active customers is what both purposes act on: retention acts on who left, management tracks how many left. The reference definition (60 days, churn dated when the threshold is reached) is a comparison point fixed in advance, not a recommendation.

## The decisions that change the result

**The silent-days rule moves churn most: 19.6% at 30 days, 9.2% at 60, 6.8% at 90 (other decisions at the reference).**

![Decision tree: how the threshold, the churn month and returners combine](tree.png)

### How many silent days make a churner

A short threshold calls seasonal customers' natural two-month gaps churn. Against 60 days, 30 days adds 10.4 points (9.0 to 11.7) and 90 days removes 2.4 points (1.4 to 3.5). The threshold also decides who is still active on 1 October, so the denominator moves with it.

### Customers who come back within 90 days

Calling a quick returner "not churned" lowers churn by 3.4 points (2.9 to 4.0). It measures lasting loss better, but needs 90 more days of data. Both purposes keep the lapse as churn.

### Unresolved: which month a churn belongs to

Dating churn to the last activity changes October churn by −0.2 points. The uncertainty runs from −1.3 to +1.0, so more data would be needed to settle it. Here the purpose decides. Retention analysis needs the real time of leaving. A published monthly figure must not change later.

## The other decisions

**Counting October's new customers is the only decision that does not change churn.**

![Each decision's change against the one-point materiality](forest.png)

| Decision | What we chose | Why | Certainty |
|---|---|---|---|
| Customers who joined during the month | not counted | a stable risk set keeps months comparable; the change (−0.7 points) is below the one-point materiality | high |

## What the data cannot answer

- **Accounts closed by the company** (fraud, non-payment): no closure reason in the logs; forced closures inflate churn.
- **Activity on other channels**: only one log; unlogged use inflates churn.
- **Whether a logged event is real use**: no event types; automatic logins could hide churn.

## The recommended definitions

> **Retention action:** a customer has churned after 60 days with no activity, dated to the last activity. Returners still count, and customers who joined during the month are left out. October: 9.0% (95% CI 8.2% to 9.7%).

> **Management reporting:** the same, but with 90 silent days. The churn is dated to the day the threshold is reached, so a published month never changes. October: 6.8% (6.0% to 7.4%).

The two purposes differ in the threshold and in which month a churn belongs to.

How it was checked:
1. Every decision was written down with its options and a recommendation for each purpose before anything was computed.
2. Each option was run on the full data, one decision at a time, against the reference.
3. Uncertainty came from 100 bootstrap resamples of customers, paired across options.
4. The threshold and the churn month were also run in every combination.
