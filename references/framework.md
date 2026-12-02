# Generic framework: forks that exist in (almost) every metric

Any metric of the form *rate = numerator / denominator* (or *mean of a per-unit value*) has the same skeleton. Walk all 11 dimensions and the cross-cutting issues in §1b; most domain-specific forks are instances of these.

## 1. The 11 fork dimensions

| # | Dimension | Question to ask | Typical options |
|---|---|---|---|
| 1 | **Unit / grain** | What is one row of the denominator? | event (admission, visit, session), episode, person, person-time, provider |
| 2 | **Denominator eligibility** | Who could have had the outcome and should count? | inclusion criteria, exclusions (age, residency, status at baseline) |
| 3 | **Numerator event** | What exactly counts as the outcome? | all-cause vs cause-specific; planned vs unplanned; code lists; severity thresholds |
| 4 | **Time zero (anchor)** | When does the clock start? | admission, discharge, diagnosis, first exposure, enrolment, calendar date |
| 5 | **Window and boundary** | How long, and how are days counted? | length; `<` vs `≤`; day 0 counted or not; calendar vs elapsed days |
| 6 | **Episode construction** | When are several records one event? | merging transfers, overlapping stays, duplicates, same-day records |
| 7 | **Lookback / washout** | What history defines "new" or "eligible"? | washout length; first-ever vs first in period; prevalent vs incident |
| 8 | **Follow-up completeness** | Can every unit be observed for the full window? | exclude incomplete follow-up; person-time; survival methods |
| 9 | **Competing events** | What can prevent the outcome from being observed? | death, emigration, loss of coverage: keep, exclude, or model (cumulative incidence) |
| 10 | **Coverage / linkage** | Does the data capture events outside the source? | single site vs network vs national; linkage to death registry |
| 11 | **Aggregation / adjustment** | How are unit values summarised? | crude vs standardised (direct/indirect) vs model-adjusted; mean vs median; pooled vs averaged |

## 1b. Cross-cutting issues (check for every metric)

| Issue | Question to ask | Typical forks |
|---|---|---|
| **Attribution** | Which unit is credited with the event? | provider of index vs of outcome; place of residence vs place of occurrence; first vs last vs shared attribution |
| **Data vintage** | Is the data complete for the latest period? | as-of date; reporting lag; late-arriving or retroactively corrected records; exclude the most recent months |
| **Definition and coding changes over time** | Did codes, systems or policies change during the period? | ICD-9 to ICD-10 or code-list version; new billing rules; bridging or restricting the period. Essential for trends |
| **Measurement validity** | How well does the operational definition capture the true concept? | code-list PPV / sensitivity against a gold standard; misclassification direction; validated algorithm vs ad hoc |
| **Outliers and implausible values** | How are extreme values handled? | cap, winsorise, trim, exclude, or keep with robust summaries (median) |
| **Small numbers** | Are some cells too small to be stable or publishable? | suppression thresholds; pooling years or areas; smoothing / shrinkage; minimum denominator |

Sensitivity analysis shows how much a number **moves**; only measurement-validity evidence (or design logic) shows which option is **closer to the truth**.

## 2. Classifying a fork's effect

For each fork, state:
- **Where it acts**: numerator only, denominator only, both.
- **Who it acts on**: which subgroup is added/removed, and is that subgroup's own rate above or below the overall rate.
- **Differential or not**: does it affect the compared groups (hospitals, years, regions) differently? A fork that barely moves the overall rate can still reverse a ranking if it is differential.

## 3. The mathematics of forks

Notation: overall rate `r = N/D`. Subgroup S has `N_S` events among `D_S` units, rate `r_S = N_S/D_S`, share `p = D_S/D`.

### 3.1 Excluding a subgroup from numerator and denominator
```
r' = (N - N_S) / (D - D_S)
r' - r = D_S (r - r_S) / (D - D_S) = p (r - r_S) / (1 - p)
```
- If the excluded group has a **higher** rate than average, the metric **falls**; if lower, it **rises**.
- Size scales with both the share excluded (p) and how different the group is (r - r_S).

### 3.2 Excluding a subgroup with zero events (denominator only)
Special case `r_S = 0`:
```
r' = r / (1 - p)
```
Example: dropping index admissions whose patient died within the window without being readmitted. With r = 15% and p = 5%: r' = 15.8%.

### 3.3 Incomplete follow-up (censoring) treated as "no event"
Assume the truncated units have the same risk r as the rest and that truncation is unrelated to risk (non-informative). If a share f of the denominator has truncated follow-up and, on average, only a fraction F of their full-window events fall inside the observed part:
```
r_obs = r [ (1 - f) + f F ]      bias = -r f (1 - F)
```
- With truncation spread uniformly over the window and a constant hazard, F ≈ 0.5 only when events are rare. For common events F is larger (e.g. r = 0.5 gives F = 2(1 - 0.5/ln 2) ≈ 0.56), because the event "fills up" early.
- If events are front-loaded within the window (typical after discharge), F is larger still and the bias smaller, but always downward.
- If truncated units differ in risk (e.g. a recent policy change, informative loss to follow-up), the formula does not hold; quantify on the data.

### 3.4 Event-level vs person-level grain
With person i having k_i index events and per-event risk p_i:
```
event-level rate = Σ k_i p_i / Σ k_i = E[p] + Cov(k, p) / E[k]
```
- If people with more events also have higher risk (Cov > 0, almost always true in health care), the event-level rate is **higher** than the average person-level risk.
- "Person had at least one event in the period" is a third quantity: it rises with period length and with the number of opportunities, and can exceed both. Name which person-level quantity is meant.
- Event-level rows from the same person are not independent: CIs need clustering (robust/sandwich SE, GEE, or bootstrap by person).

### 3.5 Window boundary
For a binary per-unit outcome, `<` vs `≤` moves only the units whose **first** qualifying event falls exactly on the boundary day:
```
Δr = (units whose first event is on the boundary day) / D
```
Shifting the start from day 0 to day 1 moves both ends of the window. Whenever the censoring rule depends on the window (complete follow-up required to the last day inside it), both the `<`/`≤` choice and the start-day shift also change the denominator: e.g. in the readmission example `<` removes 77 readmissions and adds 15 index admissions whose shorter window is now fully observed. Usually small, but it makes comparisons with external benchmarks invalid if not matched.

### 3.6 Competing events
- With complete follow-up, the simple proportion *events / all units* (units with the competing event kept as "no event") equals the **cumulative incidence function (CIF)** of the event at the end of the window: its probability in the real world where the competing event can happen.
- Excluding units that had the competing event (without the event) gives approximately CIF₁ / (1 − CIF₂). It conditions on a post-baseline outcome, so it is not a clean "risk among survivors"; it inflates the rate (see 3.2) and is hard to interpret causally.
- With censoring, 1 − Kaplan-Meier that treats competing events as censoring **overestimates the CIF**. It estimates a different, hypothetical quantity (risk if the competing event were removed), valid only under strong independence assumptions. Use the Aalen-Johansen estimator for the CIF; Fine-Gray is a regression model for covariate effects on the subdistribution hazard, not an alternative descriptive estimator (Austin et al., 2016).
- Comparative danger: a provider with higher mortality looks *better* on an outcome that death prevents. Always report the competing event alongside.

### 3.7 Rule of thumb for "does this fork matter?"
Fix the materiality m first (the smallest change that would alter a decision, ranking or trend). Then look at the paired CI of the change: entirely beyond ±m = material; entirely within ±m = negligible; overlapping ±m = indeterminate. A CI that excludes zero but reaches inside ±m does not establish materiality.

## 4. Data checks before evaluating forks

| Check | Why |
|---|---|
| Duplicate keys / identical records | Inflate numerator and denominator |
| Overlapping or nested stays | Break episode construction and day counting |
| End date before start date | Negative intervals |
| Missingness of each fork's driver field | A fork cannot be evaluated on missing data; report it |
| Data window start and end | Needed for lookback and censoring forks |
| Coverage (which sites/insurers) | Determines dimension 10 |
| Records outside the person's valid window (events after death, before enrolment start, after disenrolment) | Common in dispensing and claims data; decide whether to drop, and report the counts |

## References

Austin, P. C., Lee, D. S., & Fine, J. P. (2016). Introduction to the analysis of survival data in the presence of competing risks. *Circulation, 133*(6), 601–609. https://doi.org/10.1161/CIRCULATIONAHA.115.017719

Benchimol, E. I., Smeeth, L., Guttmann, A., Harron, K., Moher, D., Petersen, I., Sørensen, H. T., von Elm, E., Langan, S. M., & RECORD Working Committee. (2015). The REporting of studies Conducted using Observational Routinely-collected health Data (RECORD) statement. *PLoS Medicine, 12*(10), e1001885. https://doi.org/10.1371/journal.pmed.1001885

Rothman, K. J., Greenland, S., & Lash, T. L. (2008). *Modern epidemiology* (3rd ed.). Lippincott Williams & Wilkins.
