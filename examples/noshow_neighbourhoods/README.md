# Worked example on real data: no-show rate for comparing neighbourhoods

The full analysis, as a standalone project with its own reports, is at [noshow-vitoria](https://github.com/eshedlin/noshow-vitoria).

```bash
# 1. Download KaggleV2-May-2016.csv from https://www.kaggle.com/datasets/joniarroba/noshowappointments
#    (Hoppen, n.d.; CC BY-NC-SA 4.0, not redistributed here)
# 2. Run (about 12 minutes with 1,000 bootstrap resamples; use 50 for a quick look):
python run_example.py path/to/KaggleV2-May-2016.csv 1000 output        # English report
python run_example.py path/to/KaggleV2-May-2016.csv 1000 output_he he  # Hebrew report
python subanalysis.py path/to/KaggleV2-May-2016.csv output/subanalysis 1000   # sub-analysis, ~25 min
python -c "import subanalysis as S; S.charts_from_csv('output/subanalysis', 'he', 'output_he/subanalysis')"  # Hebrew charts
```

## Outputs of this run

- [Reader's report](output/reader_report.md) ([Hebrew](output_he/reader_report.md)): the findings in plain language, as the skill now delivers them.
- Technical package from `report_bundle`: [report.md](output/report.md), [forest plot](output/forest.png), [decision tree](output/tree.png), [ranking chart](output/ranks.png) and [full table](output/full_table.md); in Hebrew in [output_he](output_he/report.md).

This example shows the skill when **the purpose is a comparison**. 110,527 appointments of 62,299 patients at public health units in Vitória, Brazil (April to June 2016). The question: which definition of the no-show rate should be used to compare neighbourhoods?

A decision that shifts every neighbourhood by the same amount does not change a comparison. So the quantity stress-tested is the comparison itself: how far each neighbourhood's gap from the city rate moves, on average across the 69 neighbourhoods with at least 200 appointments, in percentage points (`unit_shift`). It uses the comparison helpers of the engine (`report_bundle(..., comparison=...)`): the ranking before and after, units changing quartile, and a chance range for every decision that removes records, built by removing the same number of records at random within each neighbourhood (`placebo_floor`).

What the run shows (1,000 cluster-bootstrap resamples by patient; materiality 1 percentage point, set by the user):

- **One decision changes the comparison: excluding same-day appointments.** About 35% of appointments are booked for the same day, and only 4.6% of them are missed; their share ranges from 22% to 53% across neighbourhoods. Excluding them moves neighbourhoods by 2.1 points on average (95% CI 2.0 to 2.5), 2.5 times the top of the chance range. 36 of 69 neighbourhoods change quartile; Gurigica goes from 10th to 1st.
- **Four other decisions do not**, each below one point: several appointments of one patient on one day (0.54), frequent attenders (0.47), suspect records (0.22 when age 0 is also dropped, 0.01 for impossible records alone) and Saturdays (0.01). The first and the third have an estimate outside their own bootstrap CI, which is typical of a mean absolute shift; the engine classes them using the bias-reflected CI as well (negligible).
- Counting patients instead of appointments is a different quantity and is not compared.
- **Sub-analysis: are the differences real?** Mostly. About 70% of the variance between neighbourhoods exceeds chance, and age and enrolment in Bolsa Família explain about a quarter of that part; the top ten stay the same. Patients aged 12 to 29 miss about 1.7 times as often as those 65 and over. Enrolment adds 4.2 points after adjusting for age, an SMS reminder goes with 5.7 points fewer, and sex shows no clear difference. Waiting time differs widely between neighbourhoods but explains none of their differences. See the reader's report and [output/subanalysis](output/subanalysis/).
- The data cannot tell whether a cancellation was recorded as a no-show, and the neighbourhood is where the health unit is, not where the patient lives.

Hoppen, J. (n.d.). *Medical appointment no shows* [Data set]. Kaggle. https://www.kaggle.com/datasets/joniarroba/noshowappointments

The outputs in `output/` and `output_he/` are derived from these data and are licensed CC BY-NC-SA 4.0, like the data; the code is MIT.
