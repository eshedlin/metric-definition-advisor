PURPOSES = {"burden": "hospital workload", "quality": "hospital quality comparison", "risk": "patient risk research"}
H14 = ("Horwitz, L. I., Partovian, C., Lin, Z., Grady, J. N., Herrin, J., Conover, M., Montague, J., Dillaway, C., "
       "Bartczak, K., Suter, L. G., Ross, J. S., Bernheim, S. M., Krumholz, H. M., & Drye, E. E. (2014). Development "
       "and use of an administrative claims measure for profiling hospital-wide performance on 30-day unplanned "
       "readmission. *Annals of Internal Medicine, 161*(10 Suppl), S66-S75. https://doi.org/10.7326/M13-3000")
H15 = ("Horwitz, L. I., Grady, J. N., Cohen, D. B., Lin, Z., Volpe, M., Ngo, C. K., Masica, A. L., Long, T., Wang, J., "
       "Keenan, M., Montague, J., Suter, L. G., Ross, J. S., Drye, E. E., Krumholz, H. M., & Bernheim, S. M. (2015). "
       "Development and validation of an algorithm to identify planned readmissions from claims data. "
       "*Journal of Hospital Medicine, 10*(10), 670-677. https://doi.org/10.1002/jhm.2416")
NQF = ("National Quality Forum. (2018). *Hospital-Wide All-Cause Unplanned Readmission Measure (HWR), NQF #1789: "
       "Measure worksheet* [Measure steward: Centers for Medicare & Medicaid Services]. "
       "https://www.qualityforum.org/Projects/a-b/All_Cause_Admissions_and_Readmissions/1789_Measure_Worksheet.aspx")
STRACK = ("Strack, B., DeShazo, J. P., Gennings, C., Olmo, J. L., Ventura, S., Cios, K. J., & Clore, J. N. (2014). Impact "
          "of HbA1c measurement on hospital readmission rates: Analysis of 70,000 clinical database patient records. "
          "*BioMed Research International, 2014*, Article 781670. https://doi.org/10.1155/2014/781670")
UCI = ("Clore, J., Cios, K., DeShazo, J., & Strack, B. (2014). *Diabetes 130-US hospitals for years 1999-2008* "
       "[Data set]. UCI Machine Learning Repository. https://doi.org/10.24432/C5230J")
REFERENCES = [H15, H14, NQF, STRACK, UCI]
CONV = ("Hospital-wide measures count unplanned readmissions within 30 days per index admission, identifying "
        "planned readmissions with a dedicated algorithm (Horwitz et al., 2014, 2015).")


def both(opt, why_b, why_r=None):
    return {"burden": {"option": opt, "why": why_b}, "quality": {"option": opt, "why": why_b},
            "risk": {"option": opt, "why": why_r or why_b}}


R = {
 "unit": dict(rationale={
    "encounter": {"measures": "share of discharges followed by a readmission",
                  "use_when": "the question is about hospitals or the system: workload, quality, planning",
                  "cost": "frequent admitters weigh more; rows of one patient are not independent"},
    "first_encounter": {"measures": "risk of a patient after an admission",
                        "use_when": "the question is about patients: risk factors, prediction",
                        "cost": "drops repeat admissions, so the sickest patients count once; lower rate by design. The first admission in the file is not necessarily the patient's first ever (earlier stays may predate the extract)"},
    "patient_any": {"measures": "share of patients readmitted at least once in the period",
                    "use_when": "describing how many people are affected",
                    "cost": "grows with the length of the period; a different quantity"}},
    recommend={"burden": {"option": "encounter", "why": "Every discharge is a chance to return, and each return is workload."},
               "quality": {"option": "encounter", "why": "Every discharge is a chance to return, and that is what a hospital is accountable for."},
               "risk": {"option": "first_encounter", "why": "One row per patient gives independent observations and a patient-level risk."}},
    convention="Hospital-wide measures count per index admission, so one patient can contribute several index stays (Horwitz et al., 2014)."),
 "readmit_type": dict(rationale={
    "all": {"measures": "every return, including scheduled care", "use_when": "measuring workload",
            "cost": "scheduled admissions count as failures of the index stay"},
    "unplanned_approx": {"measures": "returns whose admission was not elective (when the return is in the file)",
                         "use_when": "judging quality of care or patient risk",
                         "cost": "approximate, direction of the error unknown: of 11,357 readmissions flagged within 30 days, 8,133 (72%) have a later encounter in the file, and 18% of those were elective; the other 28% count as unplanned. If those were elective in the same proportion, the unplanned rate would be about 0.6 pp lower (at the reference definition); the next-encounter misclassification and the elective-type proxy described next can bias in either direction and cannot be bounded without dates: the next encounter in the file may not be the flagged readmission when that one is missing, and elective admission type is a weak stand-in for the planned-readmission algorithm, which uses procedures and diagnoses (Horwitz et al., 2015)"}},
    recommend={"burden": {"option": "all", "why": "Every return uses beds and staff, planned or not."},
               "quality": {"option": "unplanned_approx", "why": "Planned care is not a failure of the index stay."},
               "risk": {"option": "unplanned_approx", "why": "A scheduled admission is not an adverse outcome."}},
    convention=CONV),
 "readmit_as_index": dict(rationale={
    True: {"measures": "every discharge opens a window, including after a readmission",
           "use_when": "every discharge carries risk", "cost": "chains of readmissions in one patient enter repeatedly"},
    False: {"measures": "a readmission closes the chain", "use_when": "counting each episode of illness once",
            "cost": "second and third returns are lost"}},
    status="approximated",
    status_note="'no' drops an encounter when the previous encounter of the same patient is flagged as readmitted within 30 days; when the flagged readmission is missing from the file, a later unrelated stay is dropped instead",
    recommend=both(True, "A readmission that ends in discharge is a new discharge.", "Irrelevant once only first admissions are counted.")),
 "exclude_expired": dict(recommend=both(True, "A patient who died in hospital cannot be readmitted, and the hospital-wide measure excludes in-hospital deaths (National Quality Forum, 2018).")),
 "exclude_hospice": dict(recommend={**both(True, "Hospice patients are not expected to return for care, so a return is not a care failure.",
                                          "Hospice patients have goals of care that make readmission a different outcome; their risk is not comparable."),
                                    "burden": {"option": False, "why": "Their returns still use beds and staff."}}),
 "exclude_transfer_out": dict(recommend=both(True, "A transfer out is part of the same episode, not a discharge.")),
 "exclude_transfer_in": dict(recommend=both(False, "The episode started elsewhere, but the discharge from this hospital is still at risk; keep and note it.")),
 "exclude_ama": dict(recommend={"burden": {"option": False, "why": "They are discharged and their returns are workload."},
                                "quality": {"option": True, "why": "Follows the hospital-wide convention: the hospital could not complete care or discharge planning."},
                                "risk": {"option": False, "why": "They are discharged and at risk; leaving against advice is itself a risk factor."}},
                     convention="The CMS hospital-wide measure excludes discharges against medical advice from the denominator (National Quality Forum, 2018)."),
 "exclude_elective_index": dict(recommend=both(False, "Planned index stays are still discharges at risk; the planned question applies to the readmission, not the index.")),
 "exclude_psych_obst": dict(recommend={**both(True, "Psychiatric and obstetric stays follow different care pathways and are usually measured separately."),
                                       "burden": {"option": False, "why": "Their returns still use beds and staff."}},
                            convention="The CMS hospital-wide measure excludes admissions for primary psychiatric diagnoses (National Quality Forum, 2018); obstetric stays are outside its Medicare population, so their exclusion here is a judgement, not a convention."),
 "unknown_discharge": dict(recommend=both("keep", "No evidence these differ; excluding loses about 5% of the data.")),
 "outcome": dict(status="approximated",
                 status_note="fixed by the provider's precomputed flag: 'at any time' is its '>30 days' category plus '<30'; 60 or 90 days cannot be computed",
                 recommend=both("30d", "The 30-day window is the standard for this measure."), convention=CONV),
}

INVENTORY = [
 {"dimension": "time_zero", "question": "When does the window start (discharge or admission)?", "status": "not_evaluable",
  "reason": "no dates in the file; the flag was computed by the data provider", "direction": "unknown"},
 {"dimension": "window", "question": "Windows of 60 or 90 days?", "status": "not_evaluable",
  "reason": "the flag has only 'within 30 days', 'after 30 days' and 'no'", "direction": "up"},
 {"dimension": "window", "question": "Does day 30 count?", "status": "not_evaluable",
  "reason": "the flag is precomputed", "direction": "small"},
 {"dimension": "episodes", "question": "Same-day returns: transfer or readmission?", "status": "not_evaluable",
  "reason": "no dates", "direction": "up if transfers were counted as readmissions"},
 {"dimension": "event", "question": "All-cause or related-diagnosis readmission?", "status": "not_tested",
  "reason": "possible only for readmissions that appear in the file; left for a follow-up", "direction": "down"},
 {"dimension": "eligibility", "question": "Age restriction (e.g. 65+ as in Medicare measures)?", "status": "not_relevant",
  "reason": "the population is fixed by the data provider: inpatient encounters of 1 to 14 days with a diabetes diagnosis, laboratory tests and medications (Strack et al., 2014); a restriction is a different question", "direction": ""},
 {"dimension": "lookback", "question": "History before the index admission?", "status": "not_relevant",
  "reason": "readmission does not need a washout; prior use is a risk factor, not part of the definition", "direction": ""},
 {"dimension": "follow_up", "question": "Discharges in the last 30 days of 2008?", "status": "not_evaluable",
  "reason": "no dates, so incomplete follow-up at the data end cannot be excluded", "direction": "down"},
 {"dimension": "competing", "question": "Deaths after discharge without readmission?", "status": "not_evaluable",
  "reason": "no death linkage", "direction": "the rate is a crude cumulative incidence that ignores deaths after discharge; excluding those deaths from the denominator would raise it"},
 {"dimension": "coverage", "question": "Readmissions to hospitals outside the network?", "status": "not_evaluable",
  "reason": "the flag covers the data provider's network only", "direction": "down"},
 {"dimension": "aggregation", "question": "Risk adjustment for comparing hospitals?", "status": "not_evaluable",
  "reason": "no hospital identifier in the file", "direction": "needed before comparing hospitals"},
 {"dimension": "attribution", "question": "Which hospital is credited with a readmission?", "status": "not_evaluable",
  "reason": "no hospital identifier", "direction": ""},
 {"dimension": "vintage", "question": "Late-arriving records?", "status": "not_relevant",
  "reason": "a closed historical extract", "direction": ""},
 {"dimension": "coding_change", "question": "Coding changes over 1999-2008?", "status": "not_relevant",
  "reason": "ICD-9 throughout; admission and discharge codes stable in the mapping file", "direction": ""},
 {"dimension": "validity", "question": "Is the readmission flag consistent with the encounters?", "status": "tested",
  "reason": "98.4% of non-final encounters are flagged as readmitted; 1.6% are flagged 'no' although a later encounter exists",
  "direction": "small, down"},
 {"dimension": "outliers", "question": "Outliers", "status": "not_relevant", "reason": "a binary outcome", "direction": ""},
 {"dimension": "small_numbers", "question": "Small cells", "status": "not_relevant",
  "reason": "about 100,000 admissions; no subgroup reporting", "direction": ""},
]

# Basis and certainty of each recommendation, judged from the reason given for it, not from the
# results. They were added when the examples were updated to the current skill, after an earlier
# run, so unlike the reasons they were not written before any result was seen.
def _add_meta(recs, meta):
    for f, m in meta.items():
        for p, r in recs[f].items():
            b, c = m[p] if isinstance(m, dict) else m
            r.setdefault("basis", b)
            r.setdefault("certainty", c)

META = {
    "unit": ("logic: fit to the purpose", "high"),
    "readmit_type": {"burden": ("logic: fit to the purpose", "high"),
                     "quality": ("convention (hospital-wide measure), applied through an approximate planned flag", "low"),
                     "risk": ("logic, applied through an approximate planned flag", "low")},
    "readmit_as_index": ("convention (hospital-wide measure)", "high"),
    "exclude_expired": ("logic and convention (hospital-wide measure)", "high"),
    "exclude_hospice": ("logic: fit to the purpose", "moderate"),
    "exclude_transfer_out": ("logic: one episode of care", "high"),
    "exclude_transfer_in": ("logic", "moderate"),
    "exclude_ama": {"burden": ("logic", "moderate"), "quality": ("convention (hospital-wide measure)", "moderate"),
                    "risk": ("logic", "moderate")},
    "exclude_elective_index": ("logic", "moderate"),
    "exclude_psych_obst": ("convention: usually measured separately", "moderate"),
    "unknown_discharge": ("assumption: no evidence these differ", "low"),
    "outcome": ("convention: the standard window", "high"),
}
_add_meta({k: v["recommend"] for k, v in R.items()}, META)
