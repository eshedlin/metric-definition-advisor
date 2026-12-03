# 30-day readmission after inpatient stays of patients with diabetes, 130 US hospitals (1999-2008)

## Bottom line

- **Recommended for hospital workload**: 11.2%; 95% CI: 11.0% to 11.5%
  - differs from the reference in: Discharges to hospice? kept
  - recommended with low certainty: Missing discharge code?
- **Recommended for hospital quality comparison**: 9.9%; 95% CI: 9.7% to 10.1%
  - differs from the reference in: Which readmissions count? unplanned only (approximate); Discharges against medical advice? excluded; Psychiatric and obstetric index admissions? excluded
  - recommended with low certainty: Which readmissions count?; Missing discharge code?
- **Recommended for patient risk research**: 7.7%; 95% CI: 7.5% to 7.9%
  - differs from the reference in: What is counted? each patient's first admission only; Which readmissions count? unplanned only (approximate); Psychiatric and obstetric index admissions? excluded
  - recommended with low certainty: Which readmissions count?; Missing discharge code?
- **Reference definition (fixed in advance as the comparison point; not a recommendation)**: 11.3%; 95% CI: 11.1% to 11.5%
- **What is counted?** decided: differs by purpose, see the recommended definitions above. Alternatives that measure a different quantity, not compared: patients readmitted at least once: 12.5% (% of patients readmitted in the period) (other decisions at the reference)
- **Which readmission window?** decided: within 30 days (recommended for every purpose). Alternatives that measure a different quantity, not compared: at any time: 47.1% (% of index admissions followed by a readmission at any time) (other decisions at the reference)
- **Spread across the recommended definitions (different purposes, not uncertainty about one number)**: 7.7% to 11.2%
- **Decisions that change the result**: 2; **Unresolved (CI of the change crosses ±materiality)**: 0; **materiality**: 1.0 pp (basis: an assumption for this example (about 9% of the rate): roughly the gap between hospitals that a readmission comparison would act on; replace it with the owner's threshold)
- **Uncertainty**: percentile bootstrap, 1000 resamples, paired across scenarios; 71518 clusters; classes are made one decision at a time and are not adjusted for the number of decisions compared

![](forest.png)

## Decisions that change the result

### What is counted?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| every admission | share of discharges followed by a readmission | the question is about hospitals or the system: workload, quality, planning | frequent admitters weigh more; rows of one patient are not independent | 11.3% | reference |
| each patient's first admission only | risk of a patient after an admission | the question is about patients: risk factors, prediction | drops repeat admissions, so the sickest patients count once; lower rate by design. The first admission in the file is not necessarily the patient's first ever (earlier stays may predate the extract) | 8.9% | -2.4 pp (-2.6 pp to -2.3 pp) |
| patients readmitted at least once | share of patients readmitted at least once in the period | describing how many people are affected | grows with the length of the period; a different quantity | 12.5% (% of patients readmitted in the period) | different quantity |

- **For hospital workload**: every admission. Every discharge is a chance to return, and each return is workload. (basis: logic: fit to the purpose; certainty: high)
- **For hospital quality comparison**: every admission. Every discharge is a chance to return, and that is what a hospital is accountable for. (basis: logic: fit to the purpose; certainty: high)
- **For patient risk research**: each patient's first admission only. One row per patient gives independent observations and a patient-level risk. (basis: logic: fit to the purpose; certainty: high)
- **Convention**: Hospital-wide measures count per index admission, so one patient can contribute several index stays (Horwitz et al., 2014).

### Which readmissions count?

| Option | What it measures | Right when | What you give up | Result | Change |
|---|---|---|---|---|---|
| all | every return, including scheduled care | measuring workload | scheduled admissions count as failures of the index stay | 11.3% | reference |
| unplanned only (approximate) | returns whose admission was not elective (when the return is in the file) | judging quality of care or patient risk | approximate, direction of the error unknown: of 11,357 readmissions flagged within 30 days, 8,133 (72%) have a later encounter in the file, and 18% of those were elective; the other 28% count as unplanned. If those were elective in the same proportion, the unplanned rate would be about 0.6 pp lower (at the reference definition); the next-encounter misclassification and the elective-type proxy described next can bias in either direction and cannot be bounded without dates: the next encounter in the file may not be the flagged readmission when that one is missing, and elective admission type is a weak stand-in for the planned-readmission algorithm, which uses procedures and diagnoses (Horwitz et al., 2015) | 9.8% | -1.44 pp (-1.52 pp to -1.36 pp) |

- **For hospital workload**: all. Every return uses beds and staff, planned or not. (basis: logic: fit to the purpose; certainty: high)
- **For hospital quality comparison**: unplanned only (approximate). Planned care is not a failure of the index stay. (basis: convention (hospital-wide measure), applied through an approximate planned flag; certainty: low)
- **For patient risk research**: unplanned only (approximate). A scheduled admission is not an adverse outcome. (basis: logic, applied through an approximate planned flag; certainty: low)
- **Convention**: Hospital-wide measures count unplanned readmissions within 30 days per index admission, identifying planned readmissions with a dedicated algorithm (Horwitz et al., 2014, 2015).
- **tested approximately**: planned = the readmission's admission type is elective; possible only for the 72% of 30-day readmissions that appear in the file


## Decision paths

![](tree.png)

- What is counted?
  - every admission
    - Which readmissions count?
      - all
        - Can a readmission also be an index admission?
          - yes
            - **11.3%** (11.1% to 11.5%) ← Path recommended for hospital workload (plus recommended changes outside the tree: Discharges to hospice? kept; recommended value: 11.2%); reference
          - no
            - **10.4%** (10.2% to 10.6%)
      - unplanned only (approximate)
        - Can a readmission also be an index admission?
          - yes
            - **9.8%** (9.6% to 10.1%) ← Path recommended for hospital quality comparison (plus recommended changes outside the tree: Discharges against medical advice? excluded; Psychiatric and obstetric index admissions? excluded; recommended value: 9.9%)
          - no
            - **9.1%** (8.9% to 9.3%)
  - each patient's first admission only
    - Which readmissions count?
      - all
        - *Can a readmission also be an index admission?: not relevant on this path*
        - **8.9%** (8.6% to 9.1%)
      - unplanned only (approximate)
        - *Can a readmission also be an index admission?: not relevant on this path*
        - **7.7%** (7.5% to 7.9%) ← Path recommended for patient risk research (plus recommended changes outside the tree: Psychiatric and obstetric index admissions? excluded; recommended value: 7.7%)
  - patients readmitted at least once
    - Which readmissions count?
      - all
        - Can a readmission also be an index admission?
          - yes
            - **12.5% (% of patients readmitted in the period)** (12.2% to 12.7%) [different quantity]
          - no
            - **12.4% (% of patients readmitted in the period)** (12.2% to 12.7%) [different quantity]
      - unplanned only (approximate)
        - Can a readmission also be an index admission?
          - yes
            - **11.1% (% of patients readmitted in the period)** (10.9% to 11.4%) [different quantity]
          - no
            - **11.0% (% of patients readmitted in the period)** (10.7% to 11.2%) [different quantity]

Smaller decisions added to show how decisions interact: Can a readmission also be an index admission?

Held at the reference in the tree: Which readmission window?; In-hospital deaths in the denominator?; Discharges to hospice?; Transfers out to another acute hospital as index admissions?; Patients transferred in from another hospital as index admissions?; Discharges against medical advice?; Elective (planned) index admissions?; Psychiatric and obstetric index admissions?; Missing discharge code?

Decisions not shown in the tree are at the reference on every path; each recommended definition, in full, is in the bottom line

## Decisions that do not change the result

| Question | Alternative | Change | Recommended for hospital workload | Recommended for hospital quality comparison | Recommended for patient risk research | Why |
|---|---|---|---|---|---|---|
| Can a readmission also be an index admission? | no (approximated) | -0.86 pp (-0.96 pp to -0.76 pp); near the threshold | yes | yes | yes | hospital workload: A readmission that ends in discharge is a new discharge. hospital quality comparison: A readmission that ends in discharge is a new discharge. patient risk research: Irrelevant once only first admissions are counted. |
| Elective (planned) index admissions? | excluded | +0.3 pp (+0.2 pp to +0.4 pp) | kept | kept | kept | Planned index stays are still discharges at risk; the planned question applies to the readmission, not the index. |
| In-hospital deaths in the denominator? | kept | -0.19 pp (-0.20 pp to -0.18 pp) | excluded | excluded | excluded | A patient who died in hospital cannot be readmitted, and the hospital-wide measure excludes in-hospital deaths (National Quality Forum, 2018). |
| Transfers out to another acute hospital as index admissions? | kept | +0.10 pp (+0.07 pp to +0.14 pp) | excluded | excluded | excluded | A transfer out is part of the same episode, not a discharge. |
| Patients transferred in from another hospital as index admissions? | excluded | +0.08 pp (+0.05 pp to +0.11 pp) | kept | kept | kept | The episode started elsewhere, but the discharge from this hospital is still at risk; keep and note it. |
| Psychiatric and obstetric index admissions? | excluded | +0.07 pp (+0.04 pp to +0.10 pp) | kept | excluded | excluded | hospital workload: Their returns still use beds and staff. hospital quality comparison: Psychiatric and obstetric stays follow different care pathways and are usually measured separately. patient risk research: Psychiatric and obstetric stays follow different care pathways and are usually measured separately. Convention: The CMS hospital-wide measure excludes admissions for primary psychiatric diagnoses (National Quality Forum, 2018); obstetric stays are outside its Medicare population, so their exclusion here is a judgement, not a convention. |
| Discharges to hospice? | kept | -0.04 pp (-0.06 pp to -0.03 pp) | kept | excluded | excluded | hospital workload: Their returns still use beds and staff. hospital quality comparison: Hospice patients are not expected to return for care, so a return is not a care failure. patient risk research: Hospice patients have goals of care that make readmission a different outcome; their risk is not comparable. |
| Missing discharge code? | excluded | -0.02 pp (-0.08 pp to +0.03 pp) | kept | kept | kept | No evidence these differ; excluding loses about 5% of the data. |
| Discharges against medical advice? | excluded | -0.020 pp (-0.039 pp to -0.002 pp) | kept | excluded | kept | hospital workload: They are discharged and their returns are workload. hospital quality comparison: Follows the hospital-wide convention: the hospital could not complete care or discharge planning. patient risk research: They are discharged and at risk; leaving against advice is itself a risk factor. Convention: The CMS hospital-wide measure excludes discharges against medical advice from the denominator (National Quality Forum, 2018). |

## Different quantity (not compared)

| Question | Alternative | Result |
|---|---|---|
| What is counted? | patients readmitted at least once | 12.5% (% of patients readmitted in the period) |
| Which readmission window? | at any time | 47.1% (% of index admissions followed by a readmission at any time) |

## Cannot be checked in these data

- **When does the window start (discharge or admission)?**: no dates in the file; the flag was computed by the data provider; unknown
- **Windows of 60 or 90 days?**: the flag has only 'within 30 days', 'after 30 days' and 'no'; up
- **Does day 30 count?**: the flag is precomputed; small
- **Same-day returns: transfer or readmission?**: no dates; up if transfers were counted as readmissions
- **Discharges in the last 30 days of 2008?**: no dates, so incomplete follow-up at the data end cannot be excluded; down
- **Deaths after discharge without readmission?**: no death linkage; the rate is a crude cumulative incidence that ignores deaths after discharge; excluding those deaths from the denominator would raise it
- **Readmissions to hospitals outside the network?**: the flag covers the data provider's network only; down
- **Risk adjustment for comparing hospitals?**: no hospital identifier in the file; needed before comparing hospitals
- **Which hospital is credited with a readmission?**: no hospital identifier

## Which decisions were considered

| Dimension | Decision | Status | Reason / what it may hide | Likely direction |
|---|---|---|---|---|
| 1. Unit / grain | What is counted? | tested |  |  |
| 2. Denominator eligibility | Discharges to hospice? | tested |  |  |
| 2. Denominator eligibility | Discharges against medical advice? | tested |  |  |
| 2. Denominator eligibility | Elective (planned) index admissions? | tested |  |  |
| 2. Denominator eligibility | Psychiatric and obstetric index admissions? | tested |  |  |
| 2. Denominator eligibility | Age restriction (e.g. 65+ as in Medicare measures)? | not relevant here | the population is fixed by the data provider: inpatient encounters of 1 to 14 days with a diabetes diagnosis, laboratory tests and medications (Strack et al., 2014); a restriction is a different question |  |
| 3. Numerator event | Which readmissions count? | tested approximately | planned = the readmission's admission type is elective; possible only for the 72% of 30-day readmissions that appear in the file |  |
| 3. Numerator event | All-cause or related-diagnosis readmission? | possible, not tested | possible only for readmissions that appear in the file; left for a follow-up | down |
| 4. Time zero | When does the window start (discharge or admission)? | cannot be checked in these data | no dates in the file; the flag was computed by the data provider | unknown |
| 5. Window and boundary | Which readmission window? | tested approximately | fixed by the provider's precomputed flag: 'at any time' is its '>30 days' category plus '<30'; 60 or 90 days cannot be computed |  |
| 5. Window and boundary | Windows of 60 or 90 days? | cannot be checked in these data | the flag has only 'within 30 days', 'after 30 days' and 'no' | up |
| 5. Window and boundary | Does day 30 count? | cannot be checked in these data | the flag is precomputed | small |
| 6. Episode construction | Transfers out to another acute hospital as index admissions? | tested |  |  |
| 6. Episode construction | Patients transferred in from another hospital as index admissions? | tested |  |  |
| 6. Episode construction | Same-day returns: transfer or readmission? | cannot be checked in these data | no dates | up if transfers were counted as readmissions |
| 7. Lookback / washout | Can a readmission also be an index admission? | tested approximately | 'no' drops an encounter when the previous encounter of the same patient is flagged as readmitted within 30 days; when the flagged readmission is missing from the file, a later unrelated stay is dropped instead |  |
| 7. Lookback / washout | History before the index admission? | not relevant here | readmission does not need a washout; prior use is a risk factor, not part of the definition |  |
| 8. Follow-up completeness | Discharges in the last 30 days of 2008? | cannot be checked in these data | no dates, so incomplete follow-up at the data end cannot be excluded | down |
| 9. Competing events | In-hospital deaths in the denominator? | tested |  |  |
| 9. Competing events | Deaths after discharge without readmission? | cannot be checked in these data | no death linkage | the rate is a crude cumulative incidence that ignores deaths after discharge; excluding those deaths from the denominator would raise it |
| 10. Coverage / linkage | Readmissions to hospitals outside the network? | cannot be checked in these data | the flag covers the data provider's network only | down |
| 11. Aggregation / adjustment | Risk adjustment for comparing hospitals? | cannot be checked in these data | no hospital identifier in the file | needed before comparing hospitals |
| Attribution | Which hospital is credited with a readmission? | cannot be checked in these data | no hospital identifier |  |
| Data vintage | Late-arriving records? | not relevant here | a closed historical extract |  |
| Coding changes over time | Coding changes over 1999-2008? | not relevant here | ICD-9 throughout; admission and discharge codes stable in the mapping file |  |
| Measurement validity | Missing discharge code? | tested |  |  |
| Measurement validity | Is the readmission flag consistent with the encounters? | tested | 98.4% of non-final encounters are flagged as readmitted; 1.6% are flagged 'no' although a later encounter exists | small, down |
| Outliers | Outliers | not relevant here | a binary outcome |  |
| Small numbers | Small cells | not relevant here | about 100,000 admissions; no subgroup reporting |  |

## References

- Horwitz, L. I., Grady, J. N., Cohen, D. B., Lin, Z., Volpe, M., Ngo, C. K., Masica, A. L., Long, T., Wang, J., Keenan, M., Montague, J., Suter, L. G., Ross, J. S., Drye, E. E., Krumholz, H. M., & Bernheim, S. M. (2015). Development and validation of an algorithm to identify planned readmissions from claims data. *Journal of Hospital Medicine, 10*(10), 670-677. https://doi.org/10.1002/jhm.2416
- Horwitz, L. I., Partovian, C., Lin, Z., Grady, J. N., Herrin, J., Conover, M., Montague, J., Dillaway, C., Bartczak, K., Suter, L. G., Ross, J. S., Bernheim, S. M., Krumholz, H. M., & Drye, E. E. (2014). Development and use of an administrative claims measure for profiling hospital-wide performance on 30-day unplanned readmission. *Annals of Internal Medicine, 161*(10 Suppl), S66-S75. https://doi.org/10.7326/M13-3000
- National Quality Forum. (2018). *Hospital-Wide All-Cause Unplanned Readmission Measure (HWR), NQF #1789: Measure worksheet* [Measure steward: Centers for Medicare & Medicaid Services]. https://www.qualityforum.org/Projects/a-b/All_Cause_Admissions_and_Readmissions/1789_Measure_Worksheet.aspx
- Strack, B., DeShazo, J. P., Gennings, C., Olmo, J. L., Ventura, S., Cios, K. J., & Clore, J. N. (2014). Impact of HbA1c measurement on hospital readmission rates: Analysis of 70,000 clinical database patient records. *BioMed Research International, 2014*, Article 781670. https://doi.org/10.1155/2014/781670
- Clore, J., Cios, K., DeShazo, J., & Strack, B. (2014). *Diabetes 130-US hospitals for years 1999-2008* [Data set]. UCI Machine Learning Repository. https://doi.org/10.24432/C5230J
