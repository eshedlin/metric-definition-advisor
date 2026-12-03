# Monthly churn, October 2024

## Bottom line

- **Recommended for triggering retention action**: 9.0%; 95% CI: 8.2% to 9.7%
  - differs from the reference in: Which month does a churn belong to? month of last activity
- **Recommended for monthly management reporting**: 6.8%; 95% CI: 6.0% to 7.4%
  - differs from the reference in: After how many days without activity is a customer churned? 90 days
- **Reference definition (fixed in advance as the comparison point; not a recommendation)**: 9.2%; 95% CI: 8.3% to 10.2%
- **Spread across the recommended definitions (different purposes, not uncertainty about one number)**: 6.8% to 9.0%
- **Decisions that change the result**: 2; **Unresolved (CI of the change crosses ±materiality)**: 1 (it has a recommendation in its card); **materiality**: 1.0 pp (basis: an assumption for this example: one percentage point of monthly churn, about the month-to-month change a retention team reacts to)
- **Uncertainty**: percentile bootstrap, 100 resamples, paired across scenarios; 7990 clusters; classes are made one decision at a time and are not adjusted for the number of decisions compared

![](forest.png)

## Decisions that change the result

### After how many days without activity is a customer churned?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| 60 days | customers silent for two months | most active customers return within weeks | seasonal customers with long natural gaps are counted as churned | 9.2% | reference |
| 30 days | customers silent for a month | early warning, when acting early is cheap | many false churners among seasonal and occasional customers | 19.6% | +10.4 pp (+9.0 pp to +11.7 pp) |
| 90 days | customers silent for a quarter | reporting real losses | churn is known later; fewer false churners | 6.8% | -2.4 pp (-3.5 pp to -1.4 pp) |

- **For triggering retention action**: 60 days. Early enough to act, with fewer false alarms than 30 days. (basis: assumption about how long seasonal customers stay silent; certainty: moderate)
- **For monthly management reporting**: 90 days. A loss should be real before it is reported; seasonal gaps reach about two months. (basis: assumption about how long seasonal customers stay silent; certainty: moderate)

### Is a churner who returns within 90 days still a churner?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| yes | every lapse of T days | the churn rule must be final when it fires | quick returners count as churned | 9.2% | reference |
| no | lapses not followed by a return within 90 days | measuring lasting loss | needs 90 more days of data, so results come late | 5.8% | -3.4 pp (-4.0 pp to -2.9 pp) |

- **For triggering retention action**: yes. Retention acts on the lapse; waiting 90 days is too late. (basis: logic: timeliness of the purpose; certainty: high)
- **For monthly management reporting**: yes. Monthly reports cannot wait 90 days. (basis: logic: timeliness of the purpose; certainty: high)


## Unresolved: the CI of the change crosses ±materiality (more data or a narrower question would settle it)

### Which month does a churn belong to?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| when the threshold is reached | the month churn becomes known | monthly reports that must not change later | churn appears T days after the customer stopped | 9.2% | reference |
| month of last activity | the month the customer actually stopped | analysing when and why customers leave | past months are revised as new inactivity is observed | 9.0% | -0.20 pp (-1.33 pp to +1.04 pp); near the threshold |

- **For triggering retention action**: month of last activity. Retention analysis needs the real time of leaving. (basis: logic: fit to the purpose; certainty: high)
- **For monthly management reporting**: when the threshold is reached. A published month should not change afterwards. (basis: logic: fit to the purpose; certainty: high)


## Decision paths

![](tree.png)

- After how many days without activity is a customer churned?
  - 60 days
    - Which month does a churn belong to?
      - when the threshold is reached
        - Is a churner who returns within 90 days still a churner?
          - yes
            - **9.2%** (8.3% to 10.2%) ← reference
          - no
            - **5.8%** (5.0% to 6.5%)
      - month of last activity
        - Is a churner who returns within 90 days still a churner?
          - yes
            - **9.0%** (8.2% to 9.7%) ← Recommended for triggering retention action
          - no
            - **7.4%** (6.7% to 8.2%)
  - 30 days
    - Which month does a churn belong to?
      - when the threshold is reached
        - Is a churner who returns within 90 days still a churner?
          - yes
            - **19.6%** (18.3% to 20.8%)
          - no
            - **7.6%** (6.7% to 8.4%)
      - month of last activity
        - Is a churner who returns within 90 days still a churner?
          - yes
            - **14.3%** (12.7% to 15.2%)
          - no
            - **7.0%** (6.2% to 7.7%)
  - 90 days
    - Which month does a churn belong to?
      - when the threshold is reached
        - Is a churner who returns within 90 days still a churner?
          - yes
            - **6.8%** (6.0% to 7.4%) ← Recommended for monthly management reporting
          - no
            - **5.2%** (4.6% to 5.8%)
      - month of last activity
        - *Is a churner who returns within 90 days still a churner?: not relevant on this path*
        - **7.6%** (6.9% to 8.4%)

Held at the reference in the tree: Do customers who joined this month count?

Decisions not shown in the tree are at the reference on every path; each recommended definition, in full, is in the bottom line

## Decisions that do not change the result

| Question | Alternative | Change | Recommended for triggering retention action | Recommended for monthly management reporting | Why |
|---|---|---|---|---|---|
| Do customers who joined this month count? | yes | -0.7 pp (-0.8 pp to -0.6 pp) | no | no | A stable risk set makes months comparable. |

## Cannot be checked in these data

- **Accounts closed by the company (fraud, non-payment)?**: no closure reason in the logs; up: forced closures count as churn
- **Activity on other channels not logged?**: one activity log only; up
- **Is a logged event real use?**: no event types (e.g. automatic logins); down if automatic events mask churn

## Which decisions were considered

| Dimension | Decision | Status | Reason / what it may hide | Likely direction |
|---|---|---|---|---|
| 1. Unit / grain | Unit of analysis | not relevant here | customer by definition; accounts and customers are the same here |  |
| 2. Denominator eligibility | Do customers who joined this month count? | tested |  |  |
| 3. Numerator event | Is a churner who returns within 90 days still a churner? | tested |  |  |
| 4. Time zero | Which month does a churn belong to? | tested |  |  |
| 5. Window and boundary | After how many days without activity is a customer churned? | tested |  |  |
| 6. Episode construction | Is a churner who returns within 90 days still a churner? | tested |  |  |
| 7. Lookback / washout | History needed to call a customer active | not relevant here | all activity since 2023 is in the data |  |
| 8. Follow-up completeness | Is inactivity observable before the data end? | tested | data run to March 2025; a threshold that cannot be observed is not evaluable |  |
| 9. Competing events | Accounts closed by the company (fraud, non-payment)? | cannot be checked in these data | no closure reason in the logs | up: forced closures count as churn |
| 10. Coverage / linkage | Activity on other channels not logged? | cannot be checked in these data | one activity log only | up |
| 11. Aggregation / adjustment | One month, all customers pooled | not relevant here | a single monthly rate is the question |  |
| Attribution | Which team owns a churn? | not relevant here | no segments in the example |  |
| Data vintage | Late-arriving activity | not relevant here | synthetic closed extract |  |
| Coding changes over time | Changes in what counts as activity | not relevant here | one definition throughout |  |
| Measurement validity | Is a logged event real use? | cannot be checked in these data | no event types (e.g. automatic logins) | down if automatic events mask churn |
| Outliers | Outliers | not relevant here | a binary outcome |  |
| Small numbers | Small numbers | not relevant here | thousands of customers |  |
