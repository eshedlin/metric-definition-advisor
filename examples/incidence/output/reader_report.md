# Incidence from routine data: what counts as a "new" case decides the rate

Three of five decisions move the 2024 incidence rate by more than 0.5 per 1,000 person-years, and one of them more than quadruples it. The recommended definition, for both purposes, gives **5.41 per 1,000 person-years** (95% CI 4.46 to 6.49).

- Without a washout, existing patients' follow-up visits count as new cases. This is the most dangerous decision.
- Requiring a second diagnosis removes one-off "rule-out" codes but also misses true cases, so neither option is unbiased.

*Synthetic data (seeded), with a known true onset rate of 6.0 per 1,000 person-years. The technical package with every table is in [report.md](report.md).*

## What we checked and why

Diagnosis and enrolment records of 30,000 people (synthetic), new cases in 2024.

| Item | Choice |
|---|---|
| Purposes | estimating the number of new cases (burden); comparing years or regions |
| Materiality | 0.5 per 1,000 person-years: about 8% of a rate of 6 per 1,000, the size of a year-on-year change worth acting on (an assumption) |
| Judged on | the incidence rate: new cases divided by person-years at risk |
| Uncertainty | 200 bootstrap resamples by person: enough to illustrate, not for reporting |

A rate per person-year is what both purposes need: burden multiplies it by the population, and comparisons need a rate that does not depend on population size.

## The decisions that change the result

**Across the paths of the tree, the rate varies ninefold.**

![Decision tree: how the washout, short enrolment and the case definition combine](tree.png)

### How long without a diagnosis makes a case new

With no washout the rate is 40.3 per 1,000: prevalent patients' routine visits look like new cases. A washout of 1 or 5 years instead of 2 changes the rate by +0.52 and +0.33. In both cases the uncertainty crosses the threshold, so these data cannot say whether the length matters. A 5-year washout also cuts person-time by about 45%, because fewer people have 5 years of history.

### People enrolled for less than the washout

Counting them as if they had no history raises the rate by 5.0 per 1,000 (3.8 to 6.0): their existing disease looks new. They are excluded.

### What counts as a case

A second diagnosis within one year lowers the rate to 4.41; within two years, to the recommended 5.41. Both are below the true rate, because follow-up visits come every 4 to 14 months and some patients are never seen again. One record overcounts (rule-out codes), two records undercount (late or missing follow-up). Choosing between them needs validation data, such as positive predictive value and sensitivity. The two-year window is recommended **with low certainty**.

### Unresolved: existing cases in the person-time

Keeping people already ill in the denominator lowers the rate by 0.48. Its CI (−0.55 to −0.40) crosses the threshold. It is settled by design anyway: people already ill are not at risk of becoming a new case.

## The other decisions

**Only the type of denominator does not change the rate.**

![Each decision's change against the 0.5 per 1,000 materiality](forest.png)

| Decision | What we chose | Why | Certainty |
|---|---|---|---|
| Denominator: person-years or mid-year population | person-years | exact coverage dates are available; the difference is −0.02 per 1,000 | high |

## What the data cannot answer

- **Diagnoses recorded outside the system**: no linkage to other providers; cases diagnosed elsewhere are not seen, so the rate is likely too low.
- **Whether a diagnosis code is right**: no chart review; the case definition only approaches it, and leftover rule-out codes push the rate up.
- **Onset date**: the first record is used; the confirming record would move some December cases into 2025, lowering the rate slightly. Not tested.
- **Deaths during 2024**: no death dates; deaths end coverage, so person-time stops. Likely effect small.

## The recommended definition

> A new case is a person with a diagnosis in 2024 that is confirmed by a second record within two years. It is dated to the first such confirmed record, and there must be no diagnosis in the previous two years. Only people enrolled for the full two-year washout count, and the denominator is person-years of people not already ill. Rate: 5.41 per 1,000 person-years (95% CI 4.46 to 6.49), for both purposes.

How it was checked:
1. Every decision was written down with its options and a recommendation for each purpose before anything was computed.
2. Each option was run on the full data, one decision at a time, against the reference (2-year washout, one diagnosis).
3. Uncertainty came from 200 bootstrap resamples of people, paired across options.
4. Washout and case definition were also run in every combination.
