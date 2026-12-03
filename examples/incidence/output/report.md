# Incidence 2024 per 1,000 person-years

## Bottom line

- **Recommended for estimating the number of new cases (burden)**: 5.41 per 1,000 PY; 95% CI: 4.46 to 6.49
  - differs from the reference in: What counts as a case? confirmed within 2 years
  - recommended with low certainty: What counts as a case?
- **Recommended for comparing years or regions**: 5.41 per 1,000 PY; 95% CI: 4.46 to 6.49
  - differs from the reference in: What counts as a case? confirmed within 2 years
  - recommended with low certainty: What counts as a case?
- **Reference definition (fixed in advance as the comparison point; not a recommendation)**: 9.15 per 1,000 PY; 95% CI: 7.68 to 10.43
- **Decisions that change the result**: 3; **Unresolved (CI of the change crosses ±materiality)**: 1 (it has a recommendation in its card); **materiality**: 0.5 per 1,000 PY (basis: an assumption for this example: about 8% of a rate of 6 per 1,000 person-years, the size of a year-on-year change worth acting on)
- **Uncertainty**: percentile bootstrap, 200 resamples, paired across scenarios; 30000 clusters; classes are made one decision at a time and are not adjusted for the number of decisions compared

![](forest.png)

## Decisions that change the result

### How many years without a diagnosis make a case new?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| 2 years | cases with no record in the previous 2 years | a chronic disease with visits at least every year or two | prevalent cases with a longer gap between visits still count as new | 9.15 | reference |
| none | anyone diagnosed in the year, new or not | never for incidence: this is closer to a period prevalence | counts existing patients as new cases | 40.3 | +31.2 (+29.1 to +33.9) |
| 1 year | cases with no record in the previous year | conditions with frequent visits | more prevalent cases misclassified as new | 9.67 | +0.52 (-0.02 to +1.11) |
| 5 years | cases with no record in 5 years | rare visits and long enrolment | fewer people have 5 years of history, so the population shrinks | 9.48 | +0.33 (-0.78 to +1.37) |

- **For estimating the number of new cases (burden)**: 2 years. Follow-up visits recur within about a year, so two years separates prevalent from new cases at a moderate cost in eligible people. (basis: the visit pattern of the disease (design); certainty: moderate)
- **For comparing years or regions**: 2 years. Follow-up visits recur within about a year, so two years separates prevalent from new cases at a moderate cost in eligible people. (basis: the visit pattern of the disease (design); certainty: moderate)

### People enrolled for less than the washout?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| exclude | incidence among people with a full washout | history is needed to call a case new | new enrollees are left out; they may differ | 9.15 | reference |
| include, as if no history | everyone covered, with unknown history treated as none | never for incidence unless enrolment is unrelated to illness | prevalent cases of new enrollees count as new | 14.1 | +4.99 (+3.81 to +6.03) |

- **For estimating the number of new cases (burden)**: exclude. A case cannot be called new without the history to check it. (basis: logic: definition of a new case; certainty: high)
- **For comparing years or regions**: exclude. A case cannot be called new without the history to check it. (basis: logic: definition of a new case; certainty: high)

### What counts as a case?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| one diagnosis | anyone with one diagnosis record | diagnoses are rarely recorded without disease | one-off rule-out codes count as cases | 9.15 | reference |
| confirmed within 1 year | diagnoses confirmed by a second record within a year | rule-out codes are common and follow-up is about yearly | misses true cases who die, leave or are not seen again within a year | 4.41 | -4.74 (-5.75 to -3.89) |
| confirmed within 2 years | diagnoses confirmed within two years | follow-up visits are less frequent | needs two years of later data; more chance of a later unrelated record | 5.41 | -3.74 (-4.54 to -2.76) |

- **For estimating the number of new cases (burden)**: confirmed within 2 years. Confirmation removes one-off rule-out codes. Follow-up visits here recur after up to about 14 months, so a one-year window misses many true cases and a two-year window misses fewer; it still misses cases who die, leave or are not seen again. (basis: design logic and the visit pattern; the code itself needs validation (PPV and sensitivity against chart review); certainty: low)
- **For comparing years or regions**: confirmed within 2 years. Confirmation removes one-off rule-out codes. Follow-up visits here recur after up to about 14 months, so a one-year window misses many true cases and a two-year window misses fewer; it still misses cases who die, leave or are not seen again. (basis: design logic and the visit pattern; the code itself needs validation (PPV and sensitivity against chart review); certainty: low)


## Unresolved: the CI of the change crosses ±materiality (more data or a narrower question would settle it)

### Existing cases in the person-time at risk?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| remove | person-time of people who can become a new case | always for incidence | none | 9.15 | reference |
| keep | person-time including people already ill | never for incidence | the denominator includes people not at risk, so the rate is too low | 8.67 | -0.479 (-0.554 to -0.402) |

- **For estimating the number of new cases (burden)**: remove. People already ill are not at risk of becoming a new case. (basis: logic: definition of the population at risk; certainty: high)
- **For comparing years or regions**: remove. People already ill are not at risk of becoming a new case. (basis: logic: definition of the population at risk; certainty: high)


## Decision paths

![](tree.png)

- How many years without a diagnosis make a case new?
  - 2 years
    - People enrolled for less than the washout?
      - exclude
        - What counts as a case?
          - one diagnosis
            - **9.15** (7.68 to 10.43) ← reference
          - confirmed within 1 year
            - **4.41** (3.53 to 5.37)
          - confirmed within 2 years
            - **5.41** (4.46 to 6.49) ← Recommended for estimating the number of new cases (burden); Recommended for comparing years or regions
      - include, as if no history
        - What counts as a case?
          - one diagnosis
            - **14.1** (12.7 to 15.6)
          - confirmed within 1 year
            - **7.68** (6.65 to 8.71)
          - confirmed within 2 years
            - **9.16** (7.81 to 10.30)
  - none
    - *People enrolled for less than the washout?: not relevant on this path*
    - What counts as a case?
      - one diagnosis
        - **40.3** (37.8 to 42.8)
      - confirmed within 1 year
        - **26.4** (24.5 to 28.4)
      - confirmed within 2 years
        - **31.3** (29.4 to 33.6)
  - 1 year
    - People enrolled for less than the washout?
      - exclude
        - What counts as a case?
          - one diagnosis
            - **9.67** (8.48 to 11.00)
          - confirmed within 1 year
            - **4.46** (3.74 to 5.27)
          - confirmed within 2 years
            - **5.50** (4.59 to 6.51)
      - include, as if no history
        - What counts as a case?
          - one diagnosis
            - **14.4** (13.0 to 15.8)
          - confirmed within 1 year
            - **7.67** (6.67 to 8.71)
          - confirmed within 2 years
            - **9.22** (7.93 to 10.38)
  - 5 years
    - People enrolled for less than the washout?
      - exclude
        - What counts as a case?
          - one diagnosis
            - **9.48** (7.82 to 10.98)
          - confirmed within 1 year
            - **4.58** (3.34 to 5.77)
          - confirmed within 2 years
            - **5.45** (3.85 to 6.75)
      - include, as if no history
        - What counts as a case?
          - one diagnosis
            - **14.3** (12.9 to 15.8)
          - confirmed within 1 year
            - **7.79** (6.75 to 8.86)
          - confirmed within 2 years
            - **9.30** (7.96 to 10.44)

Held at the reference in the tree: Existing cases in the person-time at risk?; Which denominator?

Decisions not shown in the tree are at the reference on every path; each recommended definition, in full, is in the bottom line

## Decisions that do not change the result

| Question | Alternative | Change | Recommended for estimating the number of new cases (burden) | Recommended for comparing years or regions | Why |
|---|---|---|---|---|---|
| Which denominator? | mid-year population | -0.0234 (-0.0344 to -0.0126) | person-years | person-years | Exact coverage dates are available, so the exact denominator is possible. |

## Cannot be checked in these data

- **Deaths during 2024?**: no death dates; deaths end coverage, so person-time stops; small
- **Diagnoses recorded outside the system?**: no linkage to other providers; down

## Which decisions were considered

| Dimension | Decision | Status | Reason / what it may hide | Likely direction |
|---|---|---|---|---|
| 1. Unit / grain | Unit of analysis | not relevant here | first onset per person is the event by definition |  |
| 2. Denominator eligibility | People enrolled for less than the washout? | tested |  |  |
| 2. Denominator eligibility | Existing cases in the person-time at risk? | tested |  |  |
| 3. Numerator event | What counts as a case? | tested |  |  |
| 4. Time zero | Onset date: first record or confirming record? | possible, not tested | the first record is used; using the confirming date would move some December cases into 2025 | small, down |
| 5. Window and boundary | Calendar year 2024 | not relevant here | fixed by the question |  |
| 6. Episode construction | Recurrence after remission? | not relevant here | a chronic disease: first onset only |  |
| 7. Lookback / washout | How many years without a diagnosis make a case new? | tested |  |  |
| 8. Follow-up completeness | Confirmation window cut by the data end? | tested | diagnosis data run to the end of 2026; a window past the data end is not evaluable |  |
| 9. Competing events | Deaths during 2024? | cannot be checked in these data | no death dates; deaths end coverage, so person-time stops | small |
| 10. Coverage / linkage | Diagnoses recorded outside the system? | cannot be checked in these data | no linkage to other providers | down |
| 11. Aggregation / adjustment | Which denominator? | tested |  |  |
| Attribution | Region of a case | not relevant here | one population, no regional split in the example |  |
| Data vintage | Late-recorded diagnoses | not relevant here | synthetic closed extract |  |
| Coding changes over time | Coding changes | not relevant here | one code throughout |  |
| Measurement validity | Positive predictive value of the code | tested approximately | approached by the confirmation decision; no chart review | up if rule-out codes remain |
| Outliers | Outliers | not relevant here | counts of people |  |
| Small numbers | Small numbers | not relevant here | about 150 cases; no subgroup reporting |  |
