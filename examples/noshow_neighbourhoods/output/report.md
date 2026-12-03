# How far neighbourhoods move relative to the city: appointment no-shows, Vitoria 2016

## Bottom line

- **Recommended for comparing neighbourhoods**: 2.11 pp; 95% CI: 1.96 to 2.45
  - differs from the reference in: Include appointments booked for the same day? no, only appointments booked in advance; What to do with suspect records? drop impossible records (booked after the appointment, negative age, age over 100)
  - recommended with low certainty: Several appointments of one patient on the same day?
- **Reference definition (fixed in advance as the comparison point; not a recommendation)**: 0.00 pp; 95% CI: 0.00 to 0.00
- **What is counted?** decided: appointments (recommended for every purpose). Alternatives that measure a different quantity, not compared: patients who missed at least one appointment: 1.623 pp, per patient (other decisions at the reference)
- **Decisions that change the result**: 1; **Unresolved (CI of the change crosses ±materiality)**: 0; **materiality**: 1 pp (basis: set by the user: one percentage point, about 5% of the crude rate)
- **Uncertainty**: percentile bootstrap, 1000 resamples, paired across scenarios; 62299 clusters; classes are made one decision at a time and are not adjusted for the number of decisions compared; for some decisions the estimate lies outside its own bootstrap CI (typical of a mean absolute shift, which noise inflates); these are classed only where both the percentile CI and the bias-reflected (basic) CI fall on the same side of the materiality

![](forest.png)


## What the recommended definition does to the comparison (comparing neighbourhoods)

- Ranking: Spearman correlation with the reference ranking 0.76; 36 of 69 units change quartile; 7 enter the top quartile and as many leave it

Decisions that remove records, one at a time against the reference, compared with chance: the same number of records removed at random

| Decision | Shift | Shift by chance (95% range) | Times the top of the chance range |
|---|---|---|---|
| Include appointments booked for the same day? | 2.12 pp | 0.72 pp (0.59 pp to 0.86 pp) | ×2.5 (beyond chance) |
| Several appointments of one patient on the same day? | 0.54 pp | 0.29 pp (0.24 pp to 0.35 pp) | ×1.5 (beyond chance) |
| Patients with more than 10 appointments in the period? | 0.47 pp | 0.17 pp (0.13 pp to 0.21 pp) | ×2.2 (beyond chance) |
| What to do with suspect records? | 0.22 pp | 0.17 pp (0.14 pp to 0.21 pp) | ×1.1 (beyond chance) |

A decision changes the comparison beyond chance only if its shift is above the upper end of the chance range (ratio above 1). A shift within chance does not change the comparison, whatever its class; a shift beyond chance changes it only if it is also material.

![](ranks.png)

## Decisions that change the result

### Include appointments booked for the same day?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| yes | every appointment in the system | a same-day appointment is a real slot that can be missed | most same-day appointments are probably the record of a visit already under way, so they are almost never missed; a neighbourhood with more of them looks better without its patients attending more (assumption) | 0.00 | reference |
| no, only appointments booked in advance | no-show among appointments booked in advance, which can really be missed | comparing attendance between neighbourhoods | removes about a third of appointments; real same-day appointments go too | 2.12 | +2.12 (+1.96 to +2.45) |

- **For comparing neighbourhoods**: no, only appointments booked in advance. The comparison should reflect missed appointments that could be missed, not each neighbourhood's share of walk-in visits. (basis: assumption about what same-day records are, supported by their low no-show rate; certainty: moderate)


## Decision paths

![](tree.png)

- Include appointments booked for the same day?
  - yes
    - Several appointments of one patient on the same day?
      - every appointment counts
        - Patients with more than 10 appointments in the period?
          - kept
            - **0.00** (0.00 to 0.00) ← reference
          - dropped
            - **0.466** (0.399 to 0.646)
      - one per patient per day (missed only if all were missed)
        - Patients with more than 10 appointments in the period?
          - kept
            - **0.539** (0.555 to 0.754)
          - dropped
            - **0.654** (0.668 to 0.937)
  - no, only appointments booked in advance
    - Several appointments of one patient on the same day?
      - every appointment counts
        - Patients with more than 10 appointments in the period?
          - kept
            - **2.12** (1.96 to 2.45) ← Path recommended for comparing neighbourhoods (plus recommended changes outside the tree: What to do with suspect records? drop impossible records (booked after the appointment, negative age, age over 100); recommended value: 2.11)
          - dropped
            - **2.11** (1.99 to 2.47)
      - one per patient per day (missed only if all were missed)
        - Patients with more than 10 appointments in the period?
          - kept
            - **2.06** (1.92 to 2.42)
          - dropped
            - **2.04** (1.97 to 2.46)

Smaller decisions added to show how decisions interact: Several appointments of one patient on the same day?; Patients with more than 10 appointments in the period?

Held at the reference in the tree: What is counted?; What to do with suspect records?; Saturday appointments?

Decisions not shown in the tree are at the reference on every path; each recommended definition, in full, is in the bottom line

## Decisions that do not change the result

| Question | Alternative | Change | Recommended for comparing neighbourhoods | Why |
|---|---|---|---|---|
| Several appointments of one patient on the same day? | one per patient per day (missed only if all were missed) | +0.539 (+0.555 to +0.754) | every appointment counts | Nothing in the data shows that records on the same day are one visit; each record is a slot. |
| Patients with more than 10 appointments in the period? | dropped | +0.466 (+0.399 to +0.646) | kept | Appointments in a course of treatment are slots that can be missed too. |
| What to do with suspect records? | also drop age 0 | +0.220 (+0.232 to +0.330) | drop impossible records (booked after the appointment, negative age, age over 100) | A certain error goes; age 0 is plausible for infants, so it stays. |
| What to do with suspect records? | drop impossible records (booked after the appointment, negative age, age over 100) | +0.0085 (+0.0021 to +0.0167) | drop impossible records (booked after the appointment, negative age, age over 100) | A certain error goes; age 0 is plausible for infants, so it stays. |
| Saturday appointments? | dropped | +0.0079 (+0.0035 to +0.0170) | kept | No established reason to remove them. |

## Different quantity (not compared)

| Question | Alternative | Result |
|---|---|---|
| What is counted? | patients who missed at least one appointment | 1.623 pp, per patient |

## Why each option, and what to choose: different quantity (not compared)

### What is counted?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| appointments | the share of slots lost | planning and operations, comparing units by workload | patients with many appointments weigh more | 0.00 | reference |
| patients who missed at least one appointment | the share of patients who missed at least once | interventions aimed at patients | a different quantity: it depends on how many appointments each patient had | 1.623 pp, per patient | different quantity |

- **For comparing neighbourhoods**: appointments. Neighbourhoods are compared on the appointment slots of their health units. (basis: fit to the purpose; certainty: high)

## Cannot be checked in these data

- **When is a no-show recorded?**: only the appointment date is given, with no time, and nothing on when or how the no-show was recorded; unknown
- **Do cancellations or reschedules count as no-shows?**: the data hold no cancellations or reschedules; whether a cancelled appointment stays as a no-show record is unknown; upward if cancellations were recorded as no-shows
- **Patients admitted or deceased before the appointment**: no information on admission or death; slightly upward
- **Are all health units of a neighbourhood in the data?**: the way the data were collected is not fully documented; unknown
- **Neighbourhood of the health unit or of the patient's home?**: the field describes where the appointment is; the home neighbourhood is not in the data. The comparison is between health units in neighbourhoods, not between neighbourhood populations; unknown
- **Records updated late**: one file with no update dates; unknown

## Which decisions were considered

| Dimension | Decision | Status | Reason / what it may hide | Likely direction |
|---|---|---|---|---|
| 1. Unit / grain | What is counted? | tested |  |  |
| 2. Denominator eligibility | Include appointments booked for the same day? | tested |  |  |
| 2. Denominator eligibility | Saturday appointments? | tested |  |  |
| 3. Numerator event | Do cancellations or reschedules count as no-shows? | cannot be checked in these data | the data hold no cancellations or reschedules; whether a cancelled appointment stays as a no-show record is unknown | upward if cancellations were recorded as no-shows |
| 4. Time zero | When is a no-show recorded? | cannot be checked in these data | only the appointment date is given, with no time, and nothing on when or how the no-show was recorded | unknown |
| 5. Window and boundary | Time window | not relevant here | the event is attending the appointment on its day |  |
| 6. Episode construction | Several appointments of one patient on the same day? | tested |  |  |
| 7. Lookback / washout | Patient history | not relevant here | the metric needs no history |  |
| 8. Follow-up completeness | Is the outcome known for every appointment? | not relevant here | every appointment took place before the data end and has an attendance value |  |
| 9. Competing events | Patients admitted or deceased before the appointment | cannot be checked in these data | no information on admission or death | slightly upward |
| 10. Coverage / linkage | Are all health units of a neighbourhood in the data? | cannot be checked in these data | the way the data were collected is not fully documented | unknown |
| 11. Aggregation / adjustment | Rate over the whole period or a weekly average? | possible, not tested | the period is short (six weeks) and a pooled rate fits a comparison | small |
| Attribution | Neighbourhood of the health unit or of the patient's home? | cannot be checked in these data | the field describes where the appointment is; the home neighbourhood is not in the data. The comparison is between health units in neighbourhoods, not between neighbourhood populations | unknown |
| Data vintage | Records updated late | cannot be checked in these data | one file with no update dates | unknown |
| Coding changes over time | Coding changes | not relevant here | a six-week period |  |
| Measurement validity | What to do with suspect records? | tested |  |  |
| Outliers | Patients with more than 10 appointments in the period? | tested |  |  |
| Small numbers | From what size is a neighbourhood compared? | possible, not tested | fixed in advance: the 69 neighbourhoods with at least 200 appointments. Below that the 95% CI of a 20% rate is +-5.5 pp or wider, so gaps between neighbourhoods are mostly noise. 12 small neighbourhoods are not compared |  |

## References

- Hoppen, J. (n.d.). *Medical appointment no shows* [Data set]. Kaggle. https://www.kaggle.com/datasets/joniarroba/noshowappointments
- Salazar, L. H. A., Leithardt, V. R. Q., Parreira, W. D., da Rocha Fernandes, A. M., Barbosa, J. L. V., & Correia, S. D. (2022). Application of machine learning techniques to predict a patient's no-show in the healthcare sector. *Future Internet, 14*(1), Article 3. https://doi.org/10.3390/fi14010003
