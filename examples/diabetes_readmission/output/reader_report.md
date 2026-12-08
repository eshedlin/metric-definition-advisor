# 30-day readmission of patients with diabetes: three purposes, three numbers

Two of twelve decisions move the 30-day readmission rate by more than one percentage point, and each purpose combines them differently. Hospital workload: **11.2%** (95% CI 11.0% to 11.5%). Hospital quality comparison: **9.9%** (9.7% to 10.1%). Patient risk research: **7.7%** (7.5% to 7.9%).

- None of them is "the" readmission rate: each answers a different question.
- Nine other decisions, from in-hospital deaths to missing discharge codes, each move the rate by less than one point.

*Real data (Clore et al., 2014; Strack et al., 2014). The technical package with every table is in [report.md](report.md).*

## What we checked and why

101,766 inpatient encounters of 71,518 patients with diabetes in 130 US hospitals, 1999 to 2008. The data provider kept only stays of 1 to 14 days with a diabetes diagnosis, laboratory tests and medications. It supplies the readmission as a ready-made flag, with no dates and no hospital identifier.

| Item | Choice |
|---|---|
| Purposes | hospital workload; hospital quality comparison; patient risk research |
| Materiality | 1 percentage point, about 9% of the rate: roughly the gap between hospitals a comparison would act on (an assumption to replace with the owner's threshold) |
| Judged on | the share of index admissions followed by a readmission within 30 days |
| Uncertainty | 1,000 bootstrap resamples by patient |

The same share serves all three purposes, but over different admissions: every discharge for workload and quality, each patient's first stay for risk research.

## The decisions that change the result

**Across the paths of the tree, the rate runs from 7.7% to 11.3%.**

![Decision tree: what is counted and which readmissions count](tree.png)

### Every admission or each patient's first

Counting only each patient's first admission lowers the rate by 2.4 points (2.3 to 2.6). Patients with repeat stays are readmitted more often, and they weigh less when each counts once. Risk research needs one independent row per patient, so it uses first admissions. Workload and quality count every discharge, because each one can return and each return is work. The first stay in the file may not be the patient's first ever, because earlier stays can predate the extract.

### Planned readmissions

Counting only unplanned readmissions lowers the rate by 1.4 points (1.4 to 1.5). Planned care is not a failure of the first stay, so quality and risk research leave it out; for workload every return counts.

There is no planned-readmission flag in these data. A readmission counts as planned when the next stay in the file has an elective admission type. That is possible only for the 72% of flagged readmissions that appear in the file, and the direction of the error is unknown. This recommendation therefore carries **low certainty**.

## The other decisions

**Nine more decisions each move the rate by less than one point.**

![Each decision's change against the one-point materiality](forest.png)

| Decision | What we chose | Why | Certainty |
|---|---|---|---|
| A readmission as a new index admission | yes | a readmission that ends in discharge is a new discharge (−0.86 points if not, the closest to the threshold) | high |
| Planned index admissions | kept | the planned question applies to the readmission, not to the first stay | moderate |
| Deaths in hospital | excluded | a patient who died cannot be readmitted | high |
| Transfers out to another hospital | excluded | part of the same episode, not a discharge | high |
| Transfers in from another hospital | kept | the discharge from this hospital is still at risk | moderate |
| Psychiatric and obstetric stays | workload: kept; quality and risk: excluded | different care pathways, usually measured separately; their returns still use beds | moderate |
| Discharges to hospice | workload: kept; quality and risk: excluded | a return is not a care failure, but it still uses beds | moderate |
| Discharges against medical advice | quality: excluded; workload and risk: kept | the hospital could not complete care, but these patients are at risk | moderate |
| Missing discharge code | kept | no evidence these differ; excluding loses about 5% of the data | low |

Two alternatives measure a different quantity and are not compared: the share of patients readmitted at least once, and readmission at any time instead of within 30 days.

## What the data cannot answer

- **When the window starts, and whether day 30 counts**: the flag was computed by the data provider, with no dates; the effect of the start is unknown, that of day 30 small.
- **Readmissions to hospitals outside the network**: the flag covers the provider's network only, so the rate is likely too low.
- **Deaths after discharge**: no death linkage; excluding them from the denominator would raise the rate.
- **Discharges in the last 30 days of 2008**: no dates, so incomplete follow-up cannot be removed; the rate may be too low.
- **Which hospital is credited**: there is no hospital identifier, so these data cannot compare hospitals without it.

## The recommended definitions

> **Hospital workload:** the share of live discharges, transfers out excluded, followed by any readmission within 30 days. Hospice discharges stay in, and a readmission can start its own window. Rate: 11.2% (95% CI 11.0% to 11.5%).

> **Hospital quality:** the same, but only unplanned readmissions count (approximated), and discharges to hospice, against medical advice and psychiatric or obstetric stays are left out. Rate: 9.9% (9.7% to 10.1%).

> **Patient risk research:** each patient's first live discharge in the file, transfers out excluded, followed by an unplanned readmission (approximated) within 30 days. Hospice, psychiatric and obstetric stays are left out; discharges against medical advice and transfers in stay in. Rate: 7.7% (7.5% to 7.9%).

The purposes differ in what is counted, which readmissions count and which discharges are kept.

How it was checked:
1. Every decision was written down with its options and a recommendation for each purpose before anything was computed.
2. Each option was run on the full data, one decision at a time, against the reference.
3. Uncertainty came from 1,000 bootstrap resamples of patients, paired across options.
4. The three most important decisions were combined in a decision tree.

## References

- Clore, J., Cios, K., DeShazo, J., & Strack, B. (2014). *Diabetes 130-US hospitals for years 1999-2008* [Data set]. UCI Machine Learning Repository. https://doi.org/10.24432/C5230J
- Strack, B., DeShazo, J. P., Gennings, C., Olmo, J. L., Ventura, S., Cios, K. J., & Clore, J. N. (2014). Impact of HbA1c measurement on hospital readmission rates: Analysis of 70,000 clinical database patient records. *BioMed Research International, 2014*, Article 781670. https://doi.org/10.1155/2014/781670
