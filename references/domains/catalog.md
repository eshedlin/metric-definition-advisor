# Domain catalog: the forks that matter most, by metric family

Each entry lists the forks that most often change results, mapped to the framework dimension (number in brackets). This is a starting checklist, not an exhaustive list: always also walk the 11 dimensions in `framework.md`. Directions are typical, not guaranteed; quantify in data mode.

Worked, runnable examples: `examples/incidence/`, `examples/churn/`, `examples/readmission/`.

---

## A. Population health and epidemiology

### Incidence (risk or rate)
- **Washout / lookback** [7]: too short counts prevalent cases as new (rate up, often dramatically). Longer washout removes people with short enrolment unless handled.
- **People with insufficient lookback** [2,7]: include as "no history" (rate up) vs exclude (smaller, older-enrolled population).
- **Case definition** [3]: 1 vs ≥2 records, inpatient vs any setting, plus medication or lab. Confirmation windows need follow-up after the first record: near the data end they are truncated (censoring again, rate down).
- **Prevalent cases in the denominator** [2]: not at risk, should be removed from person-time.
- **Risk vs rate** [1,11]: cumulative incidence (proportion, needs complete follow-up) vs incidence rate (person-time, handles staggered entry).
- **Denominator source** [10]: registry person-time vs census mid-year population (different coverage, migration).

### Prevalence
- **Point vs period** [5]: period prevalence is larger and grows with period length.
- **Ever-diagnosed vs active** [3]: "ever" overstates resolved conditions.
- **Lookback length** [7]: longer lookback finds more cases among people with sparse contact (rate up, differential by healthcare use).

### Mortality / case fatality
- **Time zero** [4]: from admission vs discharge vs diagnosis; in-hospital only vs 30-day any place.
- **Linkage to death registry** [10]: without it, out-of-hospital deaths are missing (rate down, differential by discharge destination).
- **Unit** [1]: per patient (first episode) vs per episode.
- **Case fatality vs mortality rate** [2]: denominator = cases vs population.

### Length of stay
- **Day counting** [5]: discharge minus admission vs +1; same-day stays = 0 or 1.
- **Episode construction** [6]: transfers merged or not.
- **Summary** [11]: mean (driven by outliers) vs median vs trimmed mean; skewed data usually need median plus IQR.
- **In-hospital deaths and stays still open at data end** [8,9]: excluding open stays biases downward.

### Medication adherence
- **PDC vs MPR** [3,11]: MPR can exceed 100% with early refills; PDC caps overlapping supply.
- **Observation window** [4,5]: fixed (e.g. 365 days) vs first fill to end of supply; start at first fill or at index event.
- **Oversupply carry-over** [6]: shift overlapping supply forward vs ignore.
- **Hospital days** [2]: subtract inpatient days (supplied in hospital) or not.
- **Threshold** [3]: adherent at ≥80% is a convention; report the continuous measure too.

### Screening / coverage indicators
- **Eligible population** [2]: age bands, exclusions (prior disease, prior procedures), insurance continuity.
- **Lookback window** [5]: screening "up to date" within 2 vs 3 years depends on guideline and test type.
- **Coverage of tests outside the system** [10]: private or out-of-network tests missing (rate down).

### Time-to-event / survival
- **Time zero** [4]: misaligned eligibility and treatment start creates immortal time bias (treated group looks better).
- **Censoring rules** [8]: administrative end, loss to follow-up, switching.
- **Competing events** [9]: 1 − KM overestimates; use cumulative incidence.

### Standardised rates
- **Direct vs indirect** [11]: direct for comparing populations with each other; indirect (SMR) for small populations, compares each to the standard only.
- **Standard population** [11]: changes the absolute value, can change rankings when age-specific rates cross.
- **Age bands** [11]: coarse bands leave residual confounding.

---

## B. Business, product and operations

### Churn / retention
- **Inactivity threshold** [3,5]: short thresholds count natural gaps (seasonal users) as churn (rate up).
- **"Active at start" definition** [2]: long lookback brings already-gone customers into the denominator, who then "churn" again (rate up, sometimes doubled).
- **New customers in the month** [2]: in or out of the denominator; mixes early-life churn into the cohort.
- **Returners** [3,8]: still churn vs reclassified; reclassification needs follow-up and changes with data end.
- **Unit** [1,11]: customer count vs revenue-weighted (revenue churn, net revenue retention).
- **Cohort vs period** [4]: cohort retention curves vs monthly period rates answer different questions.

### Conversion / funnel
- **Unit** [1]: session vs user vs visitor-day (sessions inflate denominator).
- **Attribution window** [5]: 1 vs 7 vs 30 days after exposure.
- **Bots and internal traffic** [2]: exclusion rules change denominator.
- **Repeat conversions** [3]: first only vs all.

### Average revenue per user (ARPU) and similar averages
- **Denominator** [2]: all users vs paying users vs active users.
- **Summary** [11]: ratio of totals vs average of per-user ratios (they differ whenever users differ in size).
- **Refunds, currency, tax** [3].

### Service-level / waiting times
- **Clock start and stop** [4,5]: referral vs booking vs first contact; pauses for patient/customer delays.
- **Open cases** [8]: excluding still-waiting cases understates waits.
- **Percentile vs mean vs % within target** [11].

---

## C. Education, social and survey research

### Graduation / completion rates
- **Cohort definition** [2]: entrants vs enrolled at a census date; transfers in and out.
- **Time limit** [5]: on-time vs within 150% of nominal duration.
- **Unknown outcomes** [8]: dropped vs counted as non-completers.

### Survey-based prevalence
- **Weighting** [11]: unweighted vs design weights vs post-stratified.
- **Item non-response** [8]: complete-case vs imputed.
- **Denominator** [2]: all respondents vs those asked (skip logic).

---

## Adding a domain

Create a section (or a file in this folder) with: estimands by purpose, a fork table (fork, dimension, options, mechanism, expected direction, notes), a recommended default with the condition under which it holds, and verified APA references. Contributions should include a runnable example in `examples/` using `scripts/fork_engine.py`.
