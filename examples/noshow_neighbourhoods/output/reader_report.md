# No-show in Vitória: which definition fits a comparison between neighbourhoods

To compare neighbourhoods, appointments booked for the same day should be left out. It is the only one of six decisions that changes the comparison: it moves a neighbourhood's position relative to the city by **2.1 percentage points** on average (95% CI 2.0 to 2.5), twice the threshold.

- **What it does to the ranking:** 36 of 69 neighbourhoods change quartile, and 7 enter the top quartile while 7 others leave it.
- **What it does to the city rate:** 20.2% becomes 28.5%, because same-day appointments are almost always attended.
- **Four of the other five decisions** move the comparison by less than one point; counting patients is a different quantity.
- **Are the differences real?** Mostly: about 70% exceed chance, and age and programme enrolment explain about a quarter of that part (see the sub-analysis).

*Real data (Hoppen, n.d.). The technical package with every table is in [report.md](report.md).*

## What we checked and why

110,527 appointments of 62,299 patients at public health units in Vitória, Brazil, 29 April to 8 June 2016. The dataset is often used to predict no-shows (Salazar et al., 2022); here it serves a comparison.

| Item | Choice |
|---|---|
| Purpose | comparing neighbourhoods, to find where the problem is largest |
| Materiality | one percentage point (about 5% of the crude rate), set by the user |
| Neighbourhoods compared | the 69 with at least 200 appointments; in the 12 smaller ones a gap is mostly noise |
| Judged on | how far, on average, a neighbourhood's gap from the city rate moves against the reference definition |

Why the gap from the city? A decision that moves every neighbourhood by the same amount leaves the comparison unchanged, so it scores zero. Only a decision that affects neighbourhoods differently moves the ranking.

## The decision that changes the result: same-day appointments

About 35% of appointments were booked and held on the same day, and only **4.6%** of them were missed. Most of them are probably the record of a visit already under way.

The share is not even: 22% of appointments in one neighbourhood, 53% in another. With them kept, a neighbourhood with many walk-in visits looks better only because of how its appointments are booked, not because its patients attend more.

**Excluding same-day appointments reshuffles the top ten: Gurigica goes from 10th to 1st.**

![Neighbourhoods in the top 10 under either definition, before and after](ranks.png)

"Which neighbourhood has the biggest problem?" gets a different answer. Santos Dumont, first under the raw definition, drops to fourth. Gurigica rises from 10th to 1st, and Ariovaldo Favalessa from 16th into the top ten.

**Is this just noise?** Removing the same number of appointments at random from each neighbourhood, 500 times, moves neighbourhoods by 0.72 points on average (95% range 0.59 to 0.86). The real decision moves them 2.5 times the top of that range.

## The other decisions

**Only same-day appointments move neighbourhoods by more than one point.**

![Change of each decision against the one-point materiality](forest.png)

| Decision | What we chose | Why | Certainty |
|---|---|---|---|
| Count appointments or patients | appointments | neighbourhoods are compared on the appointment slots of their health units; counting patients is a different quantity, not compared | high |
| Several appointments of one patient on one day | every appointment counts | nothing shows that records on the same day are one visit; moves the comparison by 0.54 | low |
| Impossible records (booked after the appointment, negative age, age over 100) | dropped | a certain error; almost no effect (0.01) | high |
| Age 0 | kept | plausible for infants; moves the comparison by 0.22 | high |
| Saturday appointments | kept | no established reason to drop them (0.01) | moderate |
| Patients with more than 10 appointments | kept | courses of treatment are slots that can be missed too (0.47) | moderate |

For duplicates and age 0, the estimate lies slightly outside its own CI, because an average of absolute shifts is inflated by noise. Even after correcting for that, both stay well below one point.

## Sub-analysis: what explains the differences between neighbourhoods?

With the definition fixed, the next question is whether the neighbourhoods really differ, or only look different because their patients differ. **About 70% of the differences between neighbourhoods are larger than chance, and age and enrolment in Bolsa Família explain about a quarter of that part.** The ten neighbourhoods at the top stay the same ten after adjusting for both.

**Who misses appointments.** Patients aged 12 to 29 miss about 1.7 times as often as those aged 65 and over.

![No-show rate by age group](subanalysis/fig_age.png)

**Programme enrolment and SMS reminders are linked to no-show; sex shows no clear difference.** Bolsa Família, a cash-transfer programme for poor families, is the only socioeconomic variable in the file. It marks enrolment, not poverty. Enrolled patients miss 4.2 percentage points more often after adjusting for age (95% CI 2.7 to 5.9). About 40% of the crude gap disappears in that adjustment, because enrolled patients are younger. An SMS reminder goes with 5.7 points fewer missed appointments (4.9 to 6.4). Reminders went only to appointments booked 3 or more days ahead. Those are missed more often, so the comparison uses only them, within bands of waiting time.

![Differences in no-show by enrolment, SMS reminder and sex](subanalysis/fig_factors.png)

**What each factor does to the comparison.** Each neighbourhood gets an expected rate from the city's rate in each age and enrolment group (indirect standardisation).

![Share of the differences between neighbourhoods explained by each factor](subanalysis/fig_explained.png)

| Adjusted for | Mean shift of neighbourhoods (pp) | Share of all observed differences explained (chance included) |
|---|---|---|
| Age | 0.73 (0.59 to 0.76) | 14% (11% to 24%) |
| Age and programme | 0.91 (0.77 to 0.99) | 17% (12% to 27%) |
| Waiting time (a service factor) | 0.74 (0.63 to 0.81) | −1% (−6% to 4%) |
| Age, programme and waiting time | 0.93 (0.76 to 0.98) | 19% (15% to 31%) |

- **The comparison probably holds on average.** Adjusting for age and the programme moves neighbourhoods by 0.91 points on average. The bias-corrected CI (0.77 to 0.99) is below one point, but the uncorrected one reaches 1.06, so this is likely rather than settled. Even so, 21 of 69 neighbourhoods move by more than a point, so a conclusion about one neighbourhood should check its adjusted rate too.
- **Part of the differences is chance.** The shares in the table include it. About 30% of the variance between neighbourhoods is what sampling alone would produce. Of the rest, age and the programme explain about 23%. About half of all the observed differences remain unexplained by anything in the file. They may lie in how each health unit books appointments and records a no-show.
- **Waiting time** differs widely between neighbourhoods (median 6 to 26 days). Adjusting for it moves many of them, a third change quartile, but does not narrow the gaps overall. It is reported separately because it describes the service, not the patients, like the SMS reminder.

All of this is descriptive, not causal. Age, for instance, may stand for work, school or who books the appointment. Indirectly standardised rates are each weighted by the neighbourhood's own population, so a ranking of them is a guide, not an exact comparison.

The CIs come from 1,000 bootstrap resamples of patients. For the shift and the share explained they are bias-corrected (basic intervals), because resampling noise inflates the first and deflates the second. Tables: [subanalysis/](subanalysis/); code: [subanalysis.py](../subanalysis.py).

## What the data cannot answer

- **Neighbourhood of the health unit, not of the patient.** The comparison is between health units in neighbourhoods, not between neighbourhood populations.
- **Cancellations.** The data hold no cancellations; if a cancelled appointment was recorded as a no-show, the rate is too high.
- **When the no-show was recorded.** Appointments have a date but no time, and nothing says how a no-show was marked; if units mark it differently, part of a gap between neighbourhoods is recording, not attendance.
- **Admissions or deaths before the appointment**: no information; they would count as no-shows, so the rate is slightly too high.
- **Coverage of each neighbourhood's units**: the data collection is not fully documented; a neighbourhood with units missing from the file would be compared on part of its appointments.

## The recommended definition

> The no-show rate of a neighbourhood is the share of appointments booked at least one day in advance that the patient did not attend. Every appointment counts on its own, impossible records are dropped, and only neighbourhoods with at least 200 appointments are compared.

It moves neighbourhoods relative to the city by 2.1 percentage points (95% CI 2.0 to 2.5) compared with the raw definition.

How it was checked:
1. For each decision, two or three options were written down in advance, with what each measures and a recommendation for comparing neighbourhoods.
2. Each option was computed on all the data, and its effect measured as how far it moves neighbourhoods relative to the city.
3. Uncertainty came from 1,000 bootstrap resamples of patients, paired across options.
4. A chance check: the same number of appointments removed at random within each neighbourhood, 500 times, to see how far neighbourhoods move by chance alone.

## References

- Hoppen, J. (n.d.). *Medical appointment no shows* [Data set]. Kaggle. https://www.kaggle.com/datasets/joniarroba/noshowappointments
- Salazar, L. H. A., Leithardt, V. R. Q., Parreira, W. D., da Rocha Fernandes, A. M., Barbosa, J. L. V., & Correia, S. D. (2022). Application of machine learning techniques to predict a patient's no-show in the healthcare sector. *Future Internet, 14*(1), Article 3. https://doi.org/10.3390/fi14010003
