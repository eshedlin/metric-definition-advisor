# Worked example on real data: 30-day readmission of patients with diabetes

```bash
# 1. Download the data (not included in this repository):
#    https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008
#    and unzip diabetic_data.csv
# 2. Run (about 25 minutes with 1,000 bootstrap resamples; use 50 for a quick look):
python run_example.py path/to/diabetic_data.csv 1000 output
```

## Outputs of this run

- [Reader's report](output/reader_report.md): the findings in plain language, as the skill now delivers them.
- Technical package from `report_bundle`: [report.md](output/report.md), [forest plot](output/forest.png), [decision tree](output/tree.png) and [full table](output/full_table.md).

Generated with the current engine; rerunning the command above reproduces them (seeded).

The data: 101,766 inpatient encounters of 71,518 patients with diabetes in 130 US hospitals, 1999 to 2008. The data provider kept only stays of 1 to 14 days with a diabetes diagnosis, laboratory tests and medications (Strack et al., 2014), and supplies the readmission as a precomputed flag ("within 30 days", "after 30 days", "no"). There are no dates and no hospital identifier, so some decisions can only be approximated or cannot be checked; the report lists them.

What the run shows (1,000 cluster-bootstrap resamples by patient; materiality 1 percentage point, an assumption for the example):

- **Three purposes, three recommended definitions, three numbers.** Hospital workload: 11.2%. Hospital quality comparison: 9.9% (unplanned readmissions only, discharges against medical advice and psychiatric or obstetric stays excluded). Patient risk research: 7.7% (each patient's first admission only, unplanned readmissions). None of them is "the" readmission rate; each answers a different question.
- **Two decisions change the result**: counting each patient's first admission only instead of every admission (about −2.4 points), and counting only unplanned readmissions (about −1.4 points).
- **Unplanned readmissions are approximated**: a readmission counts as planned when the next encounter in the file has an elective admission type. This is possible for the 72% of flagged readmissions that appear in the file; the direction of the error is unknown, and the report says why.
- **Most other decisions do not change the result** at this threshold: in-hospital deaths, transfers in and out, hospice, discharges against medical advice, psychiatric and obstetric stays, missing discharge codes.
- The inventory lists what these data cannot check: when the 30-day window starts and whether day 30 counts, readmissions outside the provider's network, deaths after discharge, and which hospital is credited.

## References

Clore, J., Cios, K., DeShazo, J., & Strack, B. (2014). *Diabetes 130-US hospitals for years 1999-2008* [Data set]. UCI Machine Learning Repository. https://doi.org/10.24432/C5230J

Strack, B., DeShazo, J. P., Gennings, C., Olmo, J. L., Ventura, S., Cios, K. J., & Clore, J. N. (2014). Impact of HbA1c measurement on hospital readmission rates: Analysis of 70,000 clinical database patient records. *BioMed Research International, 2014*, Article 781670. https://doi.org/10.1155/2014/781670

The report also cites Horwitz et al. (2014, 2015) and the National Quality Forum (2018) measure worksheet for the hospital-wide readmission conventions.
