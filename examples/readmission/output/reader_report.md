# 30-day readmission: four decisions matter, and the purpose settles only one of them

Four of ten decisions move the 30-day readmission rate by more than one percentage point, and counting a transfer as a readmission matters most. Recommended definitions give **17.4%** (95% CI 16.6% to 18.3%) for comparing hospital quality and **19.2%** (18.4% to 20.2%) for describing system burden.

- Three of the four (transfers, when the window starts, whether a readmission can start a new window) have one right answer for both purposes.
- The purposes part on one decision: whether planned readmissions count.

*Synthetic data (seeded), so the sizes illustrate mechanisms only. The technical package with every table is in [report.md](report.md).*

## What we checked and why

11,662 index discharges of 5,000 patients (synthetic admissions file, 2023 to 2024).

| Item | Choice |
|---|---|
| Purposes | comparing hospital quality; describing system burden |
| Materiality | 1 percentage point: risk-standardized hospital-wide rates ranged from 11.6% to 21.9% (Horwitz et al., 2014), so one point is a small part of the real spread (an assumption) |
| Judged on | the share of index discharges followed by a readmission within 30 days |
| Uncertainty | 100 bootstrap resamples by patient: enough to illustrate, not for reporting |

A share of discharges fits both purposes: a hospital is accountable for each discharge, and each discharge that returns is workload.

## The decisions that change the result

**Across the paths of the tree, the rate runs from 14.6% to 24.3%.**

![Decision tree: how transfers, planned readmissions and the time anchor combine](tree.png)

### Transfers

A transfer to another hospital is care planned as continuous, not a return after discharge. Counted as a readmission, it adds 5.1 points (4.7 to 5.5). Both purposes merge transfers into one episode.

### When the 30 days start

Counting from admission instead of discharge lowers the rate by 3.3 points (3.0 to 3.6). Long stays use up the window in hospital, so sicker patients look better. Readmission is defined after discharge, so both purposes count from discharge.

### Planned readmissions

Counting only unplanned readmissions lowers the rate by 1.5 points (1.3 to 1.8). For quality, planned care is not a failure of the first stay, so it is left out. For burden, planned readmissions still use beds, so they count.

### A readmission as a new starting point

If a readmission cannot start its own 30-day window, the rate falls by 1.5 points (1.2 to 1.9) and 1,736 discharges leave the denominator. Every discharge can return, so both purposes let it.

## The other decisions

**Five more decisions each move the rate by less than one point.**

![Each decision's change against the one-point materiality](forest.png)

| Decision | What we chose | Why | Certainty |
|---|---|---|---|
| Deaths in hospital | excluded from the denominator | only live discharges can return | high |
| Day 30 itself | counted ("within 30 days") | matches the usual wording | high |
| Discharges near the end of the data | excluded | without full follow-up they would count as no return | high |
| Deaths after discharge, without return | kept as not readmitted | the real-world probability; report 30-day mortality beside it | moderate |
| Discharges against medical advice | quality: excluded; burden: kept | the hospital could not finish care, but these patients still use beds | moderate |

Counting patients instead of discharges is a different quantity (27.4% of patients were readmitted at least once) and is not compared.

## What the data cannot answer

- **Differences in case mix**: the rate is not risk-adjusted, so it should be adjusted before hospitals are compared.
- **Readmissions to hospitals outside the data**: depends on the source (one hospital, a network, a country); the rate is likely too low.
- **Which hospital is credited**: the file has no hospital identifier; before comparing hospitals, credit the readmission to the discharging hospital (Horwitz et al., 2014).
- **Whether the planned flag is right**: no gold standard here; a validated algorithm is recommended (Horwitz et al., 2015).

## The recommended definitions

> **Hospital quality:** the share of live discharges followed within 30 days by an unplanned admission, counted from discharge. Transfers are merged into one episode, and a readmission can start its own window. Discharges without full follow-up or against medical advice are left out. Rate: 17.4% (95% CI 16.6% to 18.3%).

> **System burden:** the same, but every readmission counts, planned or not, and discharges against medical advice stay in. Rate: 19.2% (18.4% to 20.2%), which is also the reference definition.

How it was checked:
1. Every decision was written down with its options and a recommendation for each purpose before anything was computed.
2. Each option was run on the full data, one decision at a time, against the reference.
3. Uncertainty came from 100 bootstrap resamples of patients, paired across options.
4. Transfers and planned readmissions were also run in every combination.

## References

- Horwitz, L. I., Partovian, C., Lin, Z., Grady, J. N., Herrin, J., Conover, M., Montague, J., Dillaway, C., Bartczak, K., Suter, L. G., Ross, J. S., Bernheim, S. M., Krumholz, H. M., & Drye, E. E. (2014). Development and use of an administrative claims measure for profiling hospital-wide performance on 30-day unplanned readmission. *Annals of Internal Medicine, 161*(10 Suppl), S66–S75. https://doi.org/10.7326/M13-3000
- Horwitz, L. I., Grady, J. N., Cohen, D. B., Lin, Z., Volpe, M., Ngo, C. K., Masica, A. L., Long, T., Wang, J., Keenan, M., Montague, J., Suter, L. G., Ross, J. S., Drye, E. E., Krumholz, H. M., & Bernheim, S. M. (2015). Development and validation of an algorithm to identify planned readmissions from claims data. *Journal of Hospital Medicine, 10*(10), 670–677. https://doi.org/10.1002/jhm.2416
