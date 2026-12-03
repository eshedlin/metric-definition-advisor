# Repeat buying of new customers, CDNOW (1997-1998)

## Bottom line

- **Recommended for measuring re-engagement of new customers**: 29.2%; 95% CI: 28.6% to 29.8%
  - same as the reference definition
- **Recommended for revenue planning**: 33.64 dollars per new customer; 95% CI: 32.27 to 35.19 dollars per new customer (different quantity)
  - differs from the reference in: Within how many days must the second purchase happen? 180 days; What is counted? repeat spend per new customer ($)
  - How much the dollar figure depends on the other decisions was not examined: that needs a run with repeat spend as the metric and a dollar materiality.
- **Reference definition (fixed in advance as the comparison point; not a recommendation)**: 29.2%; 95% CI: 28.6% to 29.8%
- **What is counted?** decided: differs by purpose, see the recommended definitions above. Alternatives that measure a different quantity, not compared: repeat spend per new customer ($): 20.39 dollars per new customer (other decisions at the reference)
- **Decisions that change the result**: 2; **Unresolved (CI of the change crosses ±materiality)**: 1 (it has a recommendation in its card); **materiality**: 1.0 pp (basis: an assumption for this example (about 3% of the rate): the smallest change in the repeat rate a campaign team would act on; replace it with the owner's threshold)
- **Uncertainty**: percentile bootstrap, 1000 resamples, paired across scenarios; 23570 clusters; classes are made one decision at a time and are not adjusted for the number of decisions compared

![](forest.png)

## Decisions that change the result

### Within how many days must the second purchase happen?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| 90 days | early repeat buying (descriptive check: among customers who returned by June 1998, i.e. within 15 to 18 months of their first purchase, the median time to the second paid purchase was 57 days and 60% returned within 90 days; customers who never returned are not in these figures) | judging onboarding and the first re-engagement campaign | misses slower buyers who return later | 29.2% | reference |
| 30 days | very fast repeat buying | products bought weekly | most CD buyers have not had a reason to return yet | 17.5% | -11.8 pp (-12.2 pp to -11.4 pp) |
| 180 days | repeat buying over half a year | forecasting revenue from a cohort | slow to report; mixes onboarding with later marketing | 37.4% | +8.2 pp (+7.9 pp to +8.6 pp) |

- **For measuring re-engagement of new customers**: 90 days. Reports within a quarter and covers most early returns; the 90-day campaign horizon is an assumption to confirm with the owner. (basis: assumption: the campaign horizon, to confirm with the owner; certainty: moderate)
- **For revenue planning**: 180 days. Revenue planning needs the fuller picture of repeat buying. (basis: logic: fit to the purpose; certainty: moderate)

### When does the window start?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| at the first purchase | time since the customer's own first purchase | customer-level behaviour | cohort results do not close on calendar month boundaries, so monthly reports must wait for the last customer's window | 29.2% | reference |
| at the end of the first month | returns within a window after the acquisition month | monthly cohort reporting aligned to calendar months | early-month customers get up to a month more to return | 31.0% | +1.8 pp (+1.6 pp to +2.0 pp) |

- **For measuring re-engagement of new customers**: at the first purchase. Every customer gets the same time to return. (basis: logic: equal time for every customer; certainty: high)
- **For revenue planning**: at the first purchase. Every customer gets the same time to return. (basis: logic: equal time for every customer; certainty: high)


## Unresolved: the CI of the change crosses ±materiality (more data or a narrower question would settle it)

### Which new customers are included?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| first purchase in January to March 1997 | the whole acquisition cohort in the data | describing new customers of the quarter | mixes three acquisition months | 29.2% | reference |
| January 1997 only | one acquisition month | the question is about January customers only | a scope change, not a better definition; a third of the customers, so less precise | 29.9% | +0.7 pp (-0.1 pp to +1.5 pp) |

- **For measuring re-engagement of new customers**: first purchase in January to March 1997. The whole acquisition cohort available. (basis: logic: the whole cohort available; certainty: high)
- **For revenue planning**: first purchase in January to March 1997. The whole acquisition cohort available. (basis: logic: the whole cohort available; certainty: high)


## Decision paths

![](tree.png)

- Within how many days must the second purchase happen?
  - 90 days
    - When does the window start?
      - at the first purchase
        - Which new customers are included?
          - first purchase in January to March 1997
            - **29.2%** (28.6% to 29.8%) ← Recommended for measuring re-engagement of new customers; reference
          - January 1997 only
            - **29.9%** (28.8% to 31.0%)
      - at the end of the first month
        - Which new customers are included?
          - first purchase in January to March 1997
            - **31.0%** (30.4% to 31.6%)
          - January 1997 only
            - **31.5%** (30.4% to 32.5%)
  - 30 days
    - When does the window start?
      - at the first purchase
        - Which new customers are included?
          - first purchase in January to March 1997
            - **17.5%** (17.0% to 17.9%)
          - January 1997 only
            - **17.5%** (16.6% to 18.4%)
      - at the end of the first month
        - Which new customers are included?
          - first purchase in January to March 1997
            - **21.8%** (21.2% to 22.3%)
          - January 1997 only
            - **21.7%** (20.7% to 22.6%)
  - 180 days
    - When does the window start?
      - at the first purchase
        - Which new customers are included?
          - first purchase in January to March 1997
            - **37.4%** (36.8% to 38.1%) ← Path recommended for revenue planning (plus recommended changes outside the tree: What is counted? repeat spend per new customer ($); recommended value: 33.64 dollars per new customer)
          - January 1997 only
            - **37.4%** (36.3% to 38.5%)
      - at the end of the first month
        - Which new customers are included?
          - first purchase in January to March 1997
            - **38.5%** (37.9% to 39.1%)
          - January 1997 only
            - **38.7%** (37.6% to 39.8%)

Held at the reference in the tree: Does a second order on the same day as the first count as a repeat purchase?; Which later purchases count?; Does the last day of the window count?; Customers with a very large first order (top 1%)?; How are the acquisition weeks combined?; What is counted?

Decisions not shown in the tree are at the reference on every path; each recommended definition, in full, is in the bottom line

## Decisions that do not change the result

| Question | Alternative | Change | Recommended for measuring re-engagement of new customers | Recommended for revenue planning | Why |
|---|---|---|---|---|---|
| Does a second order on the same day as the first count as a repeat purchase? | yes | +0.81 pp (+0.70 pp to +0.94 pp); near the threshold | no | no | Same-day records are usually one shopping visit. |
| How are the acquisition weeks combined? | average of weekly cohort rates | +0.21 pp (-0.04 pp to +0.49 pp) | all customers together | all customers together | One rate per customer, weeks weighted by size. |
| Customers with a very large first order (top 1%)? | excluded | -0.15 pp (-0.22 pp to -0.09 pp) | kept | kept | measuring re-engagement of new customers: No evidence these are resellers. revenue planning: Large customers are real revenue. |
| Which later purchases count? | only purchases of $5 or more | -0.10 pp (-0.14 pp to -0.06 pp) | only purchases with a positive amount | only purchases with a positive amount | measuring re-engagement of new customers: A free or zero record is not a customer coming back to buy. revenue planning: Only paid purchases carry revenue. |
| Does the last day of the window count? | no | -0.09 pp (-0.14 pp to -0.06 pp) | yes | yes | measuring re-engagement of new customers: 'Within 90 days' includes day 90. revenue planning: 'Within 180 days' includes day 180. |
| Which later purchases count? | any record | +0.004 pp (+0.000 pp to +0.013 pp) | only purchases with a positive amount | only purchases with a positive amount | measuring re-engagement of new customers: A free or zero record is not a customer coming back to buy. revenue planning: Only paid purchases carry revenue. |

## Different quantity (not compared)

| Question | Alternative | Result |
|---|---|---|
| What is counted? | repeat spend per new customer ($) | 20.39 dollars per new customer |

## Why each option, and what to choose: different quantity (not compared)

### What is counted?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| share of customers who buy again | share of new customers who buy again | re-engagement and customer behaviour | a $5 and a $500 customer count the same; says nothing about revenue | 29.2% | reference |
| repeat spend per new customer ($) | average amount spent on repeat purchases in the window, per new customer | revenue planning | a different quantity (dollars, not a share); driven by a few heavy buyers; a model such as Pareto/NBD is better for longer horizons (Fader & Hardie, 2001) | 20.39 dollars per new customer | different quantity |

- **For measuring re-engagement of new customers**: share of customers who buy again. The campaign targets people. (basis: logic: fit to the purpose; certainty: high)
- **For revenue planning**: repeat spend per new customer ($). Planning needs dollars, not a share of customers. (basis: logic: fit to the purpose; certainty: high)

## Cannot be checked in these data

- **Customers who could no longer buy (moved, closed account)?**: no account status in the data; down: they count as not returning
- **Which channel or campaign gets the credit?**: no channel data

## Which decisions were considered

| Dimension | Decision | Status | Reason / what it may hide | Likely direction |
|---|---|---|---|---|
| 1. Unit / grain | What is counted? | tested |  |  |
| 2. Denominator eligibility | Which new customers are included? | tested |  |  |
| 3. Numerator event | Which later purchases count? | tested |  |  |
| 4. Time zero | When does the window start? | tested |  |  |
| 5. Window and boundary | Within how many days must the second purchase happen? | tested |  |  |
| 5. Window and boundary | Does the last day of the window count? | tested |  |  |
| 6. Episode construction | Does a second order on the same day as the first count as a repeat purchase? | tested |  |  |
| 7. Lookback / washout | Are these customers really new? | not relevant here | settled by the data source: the cohort is customers whose first-ever CDNOW purchase was in January to March 1997 (Fader & Hardie, 2001) |  |
| 8. Follow-up completeness | Is every customer followed for the full window? | tested | data run to 1998-06-30; the latest first purchase is 1997-03-25, so even 180 days are complete (a longer window raises 'not evaluable') |  |
| 9. Competing events | Customers who could no longer buy (moved, closed account)? | cannot be checked in these data | no account status in the data | down: they count as not returning |
| 10. Coverage / linkage | Purchases from other stores? | not relevant here | the metric is repeat buying at this store |  |
| 11. Aggregation / adjustment | How are the acquisition weeks combined? | tested |  |  |
| Attribution | Which channel or campaign gets the credit? | cannot be checked in these data | no channel data |  |
| Data vintage | Late-arriving records? | not relevant here | a closed historical extract |  |
| Coding changes over time | Changes in recording over time? | not relevant here | one system, 18 months |  |
| Measurement validity | Are zero-amount records sales? | tested | 80 zero-amount records; handled by the 'which later purchases count' decision |  |
| Outliers | Customers with a very large first order (top 1%)? | tested |  |  |
| Small numbers | Small cells | not relevant here | 23,570 customers; weekly acquisition cohorts have 504 to 2,282 customers each |  |

## References

- Fader, P. S., & Hardie, B. G. S. (2001). Forecasting repeat sales at CDNOW: A case study. *Interfaces, 31*(3, Suppl.), S94-S107. https://doi.org/10.1287/inte.31.3s.94.9683
