# Domain catalog: the forks that matter most, by metric family

Each entry lists the forks that most often change results, mapped to the framework dimension (number in brackets). This is a starting checklist, not an exhaustive list: always also walk the 11 dimensions and the cross-cutting issues in `framework.md`. Directions are typical, not guaranteed, and are derived from the mechanisms in framework §3 rather than from cited studies; quantify in data mode before relying on them.

Worked, runnable examples: `examples/repeat_purchase/` (real data, complete pattern: rationale, purposes, inventory) and `examples/readmission/` (synthetic, complete pattern); `examples/incidence/` and `examples/churn/` are smaller.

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
- **Case ascertainment** [3]: explicit codes vs implicit (infection + organ dysfunction) vs clinical criteria (e.g. Sepsis-3 for sepsis). More intensive coding of milder cases dilutes the denominator and lowers case fatality, and coding intensity often differs between units.
- **Present on admission** [2,4]: conditions arising in hospital vs on arrival.
- **Risk adjustment** [11]: crude vs case-mix adjusted; required before attributing a gap between units to quality.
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

### Medication persistence
Persistence is the duration from initiation to discontinuation of therapy; compliance/adherence is the extent of conformity to the dosing regimen. They are different constructs (Cramer et al., 2008).
- **Permissible gap** [3,5]: fixed days (30, 60, 90) vs a percentage of the previous fill's days' supply; results are very sensitive to it.
- **Discontinuation date** [4]: the last day of supply vs the end of the permissible gap. Dating at supply end is a convention choice that moves the estimate, and it creates an **ascertainment lag**: a stop can only be confirmed `gap` days later, so follow-up must be censored at the end of observation **minus the gap**, not at the end of observation, or recent stoppers stay wrongly in the risk set.
- **Switching and add-on** [3]: does a switch within the class (or to another class) count as persistent? Drug-level vs class-level persistence.
- **New vs prevalent users and returners** [7]: washout without fills before the index fill; define the washout by fill dates or by supply coverage (a fill before the window whose supply runs into it). People who restart after the washout ("returners") are new users under a fill-date washout. Prevalent users are survivors of early discontinuation (persistence looks higher).
- **Supply accounting** [6]: *carry-over* = an early refill's supply starts when the previous supply ends (stockpiling counts); *no carry-over* = each fill covers fill date to fill date + days' supply, and the end of coverage is the running maximum of those ends (a short early refill does not shorten a long previous fill). Cap carried-over supply if needed.
- **Days' supply quality** [3]: missing, zero or implausible values (impute from the drug's usual supply, exclude, or cap).
- **Inpatient days** [2]: extend supply over hospital stays or not.
- **Censoring and competing events** [8,9]: death, disenrolment or end of data before 365 days. Options: (a) restrict to people observable to day 365 + gap regardless of outcome (an outcome-independent complete-follow-up cohort; restricting on anything that depends on discontinuation selects on the outcome), (b) Kaplan-Meier persistence at day 365 with disenrolment censored (assumes non-informative censoring); censoring death as well makes KM estimate a hypothetical death-free quantity and 1 − KM overstates discontinuation (framework §3.6), or (c) Aalen-Johansen with death as a competing event, the descriptive default when deaths are not rare. Never count censored people as persistent or as non-persistent.
- **Data coverage check**: the data must run to the end of the index period + 365 days + the longest gap considered; otherwise raise `NotEvaluable`.
- **Estimand**: share persistent at 1 year vs median time to discontinuation. In the engine, use `km_at` / `aj_cif_at` from `fork_engine` (tested product-limit and Aalen-Johansen estimators), return the value with `kind="statistic"` (and `relative=True` if Δ rel is wanted), and bootstrap by person.

### Screening / coverage indicators
- **Eligible population** [2]: age bands, exclusions (prior disease, prior procedures), insurance continuity.
- **Lookback window** [5]: screening "up to date" within 2 vs 3 years depends on guideline and test type.
- **Coverage of tests outside the system** [10]: private or out-of-network tests missing (rate down).

### Time-to-event / survival
- **Time zero** [4]: misaligned eligibility and treatment start creates immortal time bias (treated group looks better).
- **Censoring rules** [8]: administrative end, loss to follow-up, switching.
- **Competing events** [9]: 1 − KM (treating competing events as censored) overestimates the cumulative incidence; use Aalen-Johansen for description, Fine-Gray or cause-specific models for regression.

### Standardised rates
- **Direct vs indirect** [11]: direct for comparing populations with each other; indirect (SMR) for small populations, compares each to the standard only.
- **Standard population** [11]: changes the absolute value, can change rankings when age-specific rates cross.
- **Age bands** [11]: coarse bands leave residual confounding.

### Vaccination / coverage of a population
- **Denominator source** [2,10]: registry vs census or projected population. Registries tend to over-count the denominator (people who moved away are not removed), which understates coverage; coverage above 100% usually comes from census or projection denominators that undercount, or from numerator and denominator drawn from different sources.
- **Age at assessment** [4,5]: coverage by age X vs at a calendar date; dose timing windows and minimum intervals.
- **Valid doses** [3]: count doses given too early or not.

### Test positivity
- **Unit** [1]: tests vs people tested; a per-person deduplication window (e.g. one test per person per N days). Repeat testing of positives inflates per-test positivity.
- **Time anchor** [4]: collection vs result vs report date decides which month a test belongs to.
- **Invalid / indeterminate results** [2,3]: excluded vs counted as negative (counting them as negative lowers positivity).
- **Denominator** [2]: all tests vs diagnostic only (screening tests dilute); test type and specimen.
- **Data vintage**: late-reported negatives lower positivity retrospectively. It can only be evaluated if the file has a received/report date or several snapshots; otherwise mark it not evaluable.

### Bed occupancy / utilisation
- **Census time** [4]: midnight census vs time-weighted occupancy (day cases invisible at midnight).
- **Capacity denominator** [2]: staffed vs available vs licensed beds.

### Costs
- **Perspective** [3]: payer vs provider vs societal; charges vs costs.
- **Year and currency** [11]: inflation adjustment, base year.
- **Skew and zeros** [11]: mean (budget impact) vs median; two-part models.

### Excess mortality and life expectancy
- **Baseline** [11]: years used for expected deaths, trend adjustment, age-standardisation.
- **Population exposure** [2]: mid-year estimates vs person-time; registry vs census.

### Change and gap metrics (any family)
- **Absolute vs relative difference** [11]: can rank groups differently; report both.
- **Base period** [4]: a single year vs an average of years; a base year that is itself unusual.

---

## B. Business, product and operations

### Churn / retention
- **Inactivity threshold** [3,5]: short thresholds count natural gaps (seasonal users) as churn (rate up).
- **"Active at start" definition** [2]: long lookback brings already-gone customers into the denominator, who then "churn" again (rate up; the size depends on how many inactive customers the lookback brings in).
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
- **Summary** [11]: ratio of totals vs average of per-user ratios. They differ when per-user ratios vary with user size (e.g. heavy users spend less per item); the ratio of totals needs a bootstrap or delta-method CI, not a binomial or Poisson one.
- **Refunds, currency, tax** [3].

### Service-level / waiting times
- **Clock start and stop** [4,5]: referral vs booking vs first contact; pauses for patient/customer delays.
- **Open cases** [8]: excluding still-waiting cases understates waits.
- **Percentile vs mean vs % within target** [11].

### Engagement (DAU/MAU, stickiness)
- **Active definition** [3]: any event vs a meaningful action; bots and internal users [2].
- **Window length** [5]: 1 / 7 / 28 days. Longer windows raise and smooth the count and change what "active" means (breadth of reach vs habitual use); stickiness (DAU/MAU) depends on both lengths.
- **Window alignment** [5]: calendar month vs rolling 28/30 days.

### Customer lifetime value
- **Horizon and discounting** [5,11]; **margin vs revenue** [3]; **churn assumption** (observed vs modelled).

### Satisfaction / NPS
- **Respondent base** [2,10]: who is invited and who responds (non-response bias); **weighting** [11]; NPS discards the middle of the scale, so report the distribution too.

### Employee attrition
- **Which leavers count** [3]: voluntary only, all leavers, or regretted leavers; retirement, death and end of a fixed-term contract are separate exit types (competing events [9], not voluntary leaving).
- **Denominator** [1,2]: headcount at the start of the year (a proportion: share of employees who left) vs average headcount (leavers per average headcount, an events-per-person-time quantity that can exceed 1, so a different `unit`); full-time equivalents vs people.
- **Eligibility** [2]: interns, temporary and contract staff; employees on long leave; new hires during the year (in an average-headcount denominator, not in a start cohort).
- **Episodes** [6]: rehires and boomerangs (one person, two exits?), internal transfers between units (an exit for the unit, not for the company), mergers and reorganisations.
- **Time zero and window** [4,5]: calendar year vs rolling 12 months; date of resignation vs last day worked.
- **Attribution** [cross-cutting]: which unit or manager is credited with an exit after a transfer.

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

### Labour market / poverty rates
- **Population base** [2]: labour force vs working-age population; household vs person.
- **Threshold** [3]: relative (share of median) vs absolute line; equivalence scale.

### Chronic absenteeism
- **Threshold** [3]: share of enrolled days missed (e.g. 10%); excused vs all absences; minimum enrolment days [2].

---

## D. Model and composite metrics

### Classifier performance
- **Threshold** [3]: metrics other than AUC depend on the cut-off.
- **Prevalence dependence** [2]: PPV/NPV change with prevalence; sensitivity/specificity do not (in principle). Report the prevalence of the evaluation set.
- **Unit and leakage** [1,7]: patient-level vs record-level splits.

### Composite indices
- **Normalisation** [11]: min-max vs z-scores vs ranks.
- **Weights** [11]: equal vs expert vs data-driven; report rank sensitivity to weights.
- **Missing components** [8]: re-weighting vs imputation vs exclusion.

---

## References

Cramer, J. A., Roy, A., Burrell, A., Fairchild, C. J., Fuldeore, M. J., Ollendorf, D. A., & Wong, P. K. (2008). Medication compliance and persistence: Terminology and definitions. *Value in Health, 11*(1), 44–47. https://doi.org/10.1111/j.1524-4733.2007.00213.x

## Adding a domain

Create a section (or a file in this folder) with: estimands by purpose, a fork table (fork, dimension, options, mechanism, expected direction, notes), a recommended default with the condition under which it holds, and verified APA references. Contributions should include a runnable example in `examples/` using `scripts/fork_engine.py`.
