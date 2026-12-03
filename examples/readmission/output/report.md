# 30-day readmission

## Bottom line

- **Recommended for comparing hospital quality**: 17.4%; 95% CI: 16.6% to 18.3%
  - differs from the reference in: Discharges against medical advice? exclude; Which readmissions count? unplanned only
- **Recommended for describing system burden**: 19.2%; 95% CI: 18.4% to 20.2%
  - same as the reference definition
- **Reference definition (fixed in advance as the comparison point; not a recommendation)**: 19.2%; 95% CI: 18.4% to 20.2%
- **What is counted?** decided: admissions (recommended for every purpose). Alternatives that measure a different quantity, not compared: patients readmitted at least once: 27.4% (% of patients readmitted in the period) (other decisions at the reference)
- **Spread across the recommended definitions (different purposes, not uncertainty about one number)**: 17.4% to 19.2%
- **Decisions that change the result**: 4; **Unresolved (CI of the change crosses ±materiality)**: 0; **materiality**: 1.0 pp (basis: the default of this example, an assumption: hospital-wide risk-standardized rates ranged from 11.6% to 21.9% (Horwitz et al., 2014), so 1 pp is a small part of the real spread between hospitals)
- **Uncertainty**: percentile bootstrap, 100 resamples, paired across scenarios; 5000 clusters; classes are made one decision at a time and are not adjusted for the number of decisions compared

![](forest.png)

## Decisions that change the result

### Is a transfer part of the same episode?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| yes, merged | one episode of care across hospitals | always, when transfers are flagged | needs a reliable transfer flag | 19.2% | reference |
| no, counted as a readmission | counts a transfer as a day-0 readmission | never for readmission | inflates the rate with care that was planned as continuous | 24.3% | +5.1 pp (+4.7 pp to +5.5 pp) |

- **For comparing hospital quality**: yes, merged. A transfer is not a return after discharge. (basis: logic and convention: one episode of care; certainty: high)
- **For describing system burden**: yes, merged. Same: it is one episode. (basis: logic and convention: one episode of care; certainty: high)

### When does the window start?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| at discharge | risk after the patient leaves | always for readmission | none | 19.2% | reference |
| at admission | returns within N days of admission | rarely | long stays use up the window, so sicker patients look better | 15.9% | -3.3 pp (-3.6 pp to -3.0 pp) |

- **For comparing hospital quality**: at discharge. Readmission is defined after discharge. (basis: convention: readmission is defined after discharge; certainty: high)
- **For describing system burden**: at discharge. Same. (basis: convention: readmission is defined after discharge; certainty: high)
- **Convention**: Hospital-wide measures count unplanned readmissions within 30 days of discharge, identifying planned readmissions with a dedicated algorithm (Horwitz et al., 2014, 2015).

### Which readmissions count?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| all | every return, including scheduled care | measuring workload | chemotherapy, staged surgery and deliveries count as failures | 19.2% | reference |
| unplanned only | returns that were not scheduled | judging quality of care | needs procedure and diagnosis codes and a planned-readmission algorithm | 17.7% | -1.5 pp (-1.8 pp to -1.3 pp) |

- **For comparing hospital quality**: unplanned only. Planned care is not a failure of the index stay. (basis: convention (Horwitz et al., 2014); certainty: high)
- **For describing system burden**: all. Planned readmissions still use beds. (basis: logic: fit to the purpose; certainty: high)
- **Convention**: Hospital-wide measures count unplanned readmissions within 30 days of discharge, identifying planned readmissions with a dedicated algorithm (Horwitz et al., 2014, 2015).

### Can a readmission start a new window?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| yes | every discharge opens a window | every discharge carries risk | chains of readmissions in one patient enter repeatedly | 19.2% | reference |
| no | a readmission closes the chain | counting each episode of illness once | second and third returns are lost | 17.7% | -1.5 pp (-1.9 pp to -1.2 pp) |

- **For comparing hospital quality**: yes. A readmission that ends in discharge is a new discharge. (basis: convention (Horwitz et al., 2014); certainty: high)
- **For describing system burden**: yes. Every discharge can return. (basis: convention (Horwitz et al., 2014); certainty: high)


## Decision paths

![](tree.png)

- Is a transfer part of the same episode?
  - yes, merged
    - When does the window start?
      - at discharge
        - Which readmissions count?
          - all
            - **19.2%** (18.4% to 20.2%) ← Recommended for describing system burden; reference
          - unplanned only
            - **17.7%** (16.9% to 18.5%) ← Path recommended for comparing hospital quality (plus recommended changes outside the tree: Discharges against medical advice? exclude; recommended value: 17.4%)
      - at admission
        - Which readmissions count?
          - all
            - **15.9%** (15.1% to 16.8%)
          - unplanned only
            - **14.6%** (13.9% to 15.4%)
  - no, counted as a readmission
    - When does the window start?
      - at discharge
        - Which readmissions count?
          - all
            - **24.3%** (23.6% to 25.0%)
          - unplanned only
            - **22.4%** (21.7% to 23.1%)
      - at admission
        - Which readmissions count?
          - all
            - **21.4%** (20.6% to 22.1%)
          - unplanned only
            - **19.7%** (19.0% to 20.3%)

Held at the reference in the tree: Does day N count?; In-hospital deaths in the denominator?; Discharges against medical advice?; Patients who die after discharge without returning?; Discharges near the end of the data?; Can a readmission start a new window?; What is counted?

Decisions not shown in the tree are at the reference on every path; each recommended definition, in full, is in the bottom line

## Decisions that do not change the result

| Question | Alternative | Change | Recommended for comparing hospital quality | Recommended for describing system burden | Why |
|---|---|---|---|---|---|
| In-hospital deaths in the denominator? | kept | -0.8 pp (-0.9 pp to -0.7 pp) | excluded | excluded | Only live discharges are at risk. |
| Does day N count? | no, fewer than N days | -0.7 pp (-0.8 pp to -0.5 pp) | yes, up to N days | yes, up to N days | comparing hospital quality: Matches 'within 30 days'. describing system burden: Same. |
| Discharges near the end of the data? | kept | -0.54 pp (-0.62 pp to -0.47 pp) | excluded, follow-up incomplete | excluded, follow-up incomplete | comparing hospital quality: Discharges without full follow-up would count as no return. describing system burden: Same. |
| Patients who die after discharge without returning? | excluded | +0.27 pp (+0.23 pp to +0.32 pp) | kept as not readmitted | kept as not readmitted | comparing hospital quality: Keeps the real-world probability; report 30-day mortality alongside (framework §3.6). describing system burden: Same. |
| Discharges against medical advice? | exclude | -0.2 pp (-0.4 pp to -0.1 pp) | exclude | keep | comparing hospital quality: The hospital could not complete the planned care. describing system burden: These patients still return and use beds. |

## Different quantity (not compared)

| Question | Alternative | Result |
|---|---|---|
| What is counted? | patients readmitted at least once | 27.4% (% of patients readmitted in the period) |

## Why each option, and what to choose: different quantity (not compared)

### What is counted?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| admissions | share of discharges followed by a readmission | the question is about hospitals or the system | frequent admitters weigh more; rows are clustered by patient | 19.2% | reference |
| patients readmitted at least once | share of patients readmitted at least once in the period | describing how many people are affected | grows with the length of the period; a different quantity | 27.4% (% of patients readmitted in the period) | different quantity |

- **For comparing hospital quality**: admissions. A hospital is accountable for each discharge. (basis: logic: fit to the purpose; certainty: high)
- **For describing system burden**: admissions. Each discharge that returns is workload. (basis: logic: fit to the purpose; certainty: high)
- **Convention**: Hospital-wide measures count unplanned readmissions within 30 days of discharge, identifying planned readmissions with a dedicated algorithm (Horwitz et al., 2014, 2015).

## Cannot be checked in these data

- **Readmissions to hospitals outside the data?**: depends on the source: single hospital, network or national; down
- **Which hospital is credited with the readmission?**: the synthetic file has no hospital identifier; before comparing hospitals, credit a readmission to the discharging hospital (Horwitz et al., 2014)
- **Is the planned flag valid?**: no gold standard here; a validated algorithm is recommended (Horwitz et al., 2015)

## Which decisions were considered

| Dimension | Decision | Status | Reason / what it may hide | Likely direction |
|---|---|---|---|---|
| 1. Unit / grain | What is counted? | tested |  |  |
| 2. Denominator eligibility | Discharges against medical advice? | tested |  |  |
| 2. Denominator eligibility | Can a readmission start a new window? | tested |  |  |
| 3. Numerator event | Which readmissions count? | tested |  |  |
| 4. Time zero | When does the window start? | tested |  |  |
| 5. Window and boundary | Does day N count? | tested |  |  |
| 6. Episode construction | Is a transfer part of the same episode? | tested |  |  |
| 7. Lookback / washout | History before the index admission? | not relevant here | readmission needs no washout; prior use is a risk factor, not part of the definition |  |
| 8. Follow-up completeness | Discharges near the end of the data? | tested |  |  |
| 9. Competing events | In-hospital deaths in the denominator? | tested |  |  |
| 9. Competing events | Patients who die after discharge without returning? | tested |  |  |
| 10. Coverage / linkage | Readmissions to hospitals outside the data? | cannot be checked in these data | depends on the source: single hospital, network or national | down |
| 11. Aggregation / adjustment | Risk adjustment? | possible, not tested | needed before comparing hospitals; not part of this crude rate |  |
| Attribution | Which hospital is credited with the readmission? | cannot be checked in these data | the synthetic file has no hospital identifier; before comparing hospitals, credit a readmission to the discharging hospital (Horwitz et al., 2014) |  |
| Data vintage | Late-arriving records? | not relevant here | synthetic, closed data |  |
| Coding changes over time | Coding changes over time? | not relevant here | synthetic data, stable codes |  |
| Measurement validity | Is the planned flag valid? | cannot be checked in these data | no gold standard here; a validated algorithm is recommended (Horwitz et al., 2015) |  |
| Outliers | Outliers | not relevant here | binary outcome |  |
| Small numbers | Small cells | not relevant here | one population, thousands of admissions |  |

## References

- Horwitz, L. I., Grady, J. N., Cohen, D. B., Lin, Z., Volpe, M., Ngo, C. K., Masica, A. L., Long, T., Wang, J., Keenan, M., Montague, J., Suter, L. G., Ross, J. S., Drye, E. E., Krumholz, H. M., & Bernheim, S. M. (2015). Development and validation of an algorithm to identify planned readmissions from claims data. *Journal of Hospital Medicine, 10*(10), 670-677. https://doi.org/10.1002/jhm.2416
- Horwitz, L. I., Partovian, C., Lin, Z., Grady, J. N., Herrin, J., Conover, M., Montague, J., Dillaway, C., Bartczak, K., Suter, L. G., Ross, J. S., Bernheim, S. M., Krumholz, H. M., & Drye, E. E. (2014). Development and use of an administrative claims measure for profiling hospital-wide performance on 30-day unplanned readmission. *Annals of Internal Medicine, 161*(10 Suppl), S66-S75. https://doi.org/10.7326/M13-3000
