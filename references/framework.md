# Generic framework: forks that exist in (almost) every metric

Any metric of the form *rate = numerator / denominator* (or *mean of a per-unit value*) has the same skeleton. Walk all 11 dimensions; most domain-specific forks are instances of these.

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
If a share f of the denominator has truncated follow-up and, on average, only a fraction F of their events fall inside the observed part:
```
r_obs = r [ (1 - f) + f F ]      bias = -r f (1 - F)
```
- With uniformly distributed truncation and a constant hazard, F ≈ 0.5, so bias ≈ -r f / 2.
- If events are front-loaded within the window (typical after discharge), F > 0.5 and the bias is smaller, but always downward.

### 3.4 Event-level vs person-level grain
With person i having k_i index events and per-event risk p_i:
```
event-level rate = Σ k_i p_i / Σ k_i = E[p] + Cov(k, p) / E[k]
```
- If people with more events also have higher risk (Cov > 0, almost always true in health care), the event-level rate is **higher** than the average person-level risk.
- "Person had at least one event in the period" is a third quantity: it rises with period length and with the number of opportunities, and can exceed both. Name which person-level quantity is meant.
- Event-level rows from the same person are not independent: CIs need clustering (robust/sandwich SE, GEE, or bootstrap by person).

### 3.5 Window boundary
`<` vs `≤`, or counting from day 0 vs day 1, moves exactly the events on the boundary day:
```
Δr = (events on boundary day) / D
```
Usually small, but it makes comparisons with external benchmarks invalid if not matched.

### 3.6 Competing events
- With complete follow-up, the simple proportion *events / all units* (competing events kept in the denominator as "no event") equals the **cumulative incidence function (CIF)** at the end of the window: the probability of the event in the real world where the competing event can happen.
- Excluding units with the competing event estimates the probability **among those who survived the competing event**, a different (conditional) estimand, and inflates the rate (see 3.2).
- With censoring, 1 minus Kaplan-Meier (treating competing events as censored) **overestimates** the CIF; use Aalen-Johansen / Fine-Gray where follow-up is incomplete (Austin et al., 2016).
- Comparative danger: a provider with higher mortality looks *better* on an outcome that death prevents. Always report the competing event alongside.

### 3.7 Rule of thumb for "does this fork matter?"
A fork matters when `|Δr|` is large relative to (a) the CI of r, or (b) the differences the metric is meant to detect (between providers, years, groups). Report both comparisons.

## 4. Data checks before evaluating forks

| Check | Why |
|---|---|
| Duplicate keys / identical records | Inflate numerator and denominator |
| Overlapping or nested stays | Break episode construction and day counting |
| End date before start date | Negative intervals |
| Missingness of each fork's driver field | A fork cannot be evaluated on missing data; report it |
| Data window start and end | Needed for lookback and censoring forks |
| Coverage (which sites/insurers) | Determines dimension 10 |

## References

Austin, P. C., Lee, D. S., & Fine, J. P. (2016). Introduction to the analysis of survival data in the presence of competing risks. *Circulation, 133*(6), 601–609. https://doi.org/10.1161/CIRCULATIONAHA.115.017719

Benchimol, E. I., Smeeth, L., Guttmann, A., Harron, K., Moher, D., Petersen, I., Sørensen, H. T., von Elm, E., Langan, S. M., & RECORD Working Committee. (2015). The REporting of studies Conducted using Observational Routinely-collected health Data (RECORD) statement. *PLoS Medicine, 12*(10), e1001885. https://doi.org/10.1371/journal.pmed.1001885

Rothman, K. J., Greenland, S., & Lash, T. L. (2008). *Modern epidemiology* (3rd ed.). Lippincott Williams & Wilkins.
