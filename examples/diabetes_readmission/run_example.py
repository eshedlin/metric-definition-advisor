"""Worked example on real data: 30-day readmission after inpatient stays of patients with diabetes.

Data: "Diabetes 130-US Hospitals for Years 1999-2008" (101,766 encounters), UCI Machine
Learning Repository, CC BY 4.0, https://doi.org/10.24432/C5230J. Download the zip from
https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008
and pass the path of diabetic_data.csv. The data are not included in this repository.

Run:  python run_example.py path/to/diabetic_data.csv 1000 out_diabetes   (about 25 minutes)
      python run_example.py path/to/diabetic_data.csv 50 out_diabetes     (quick look)
"""
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
sys.path.insert(0, HERE)
from fork_engine import cluster_resampler, report_bundle, run_forks  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
df = pd.read_csv(sys.argv[1], na_values="?", low_memory=False)
df = df.sort_values(["patient_nbr", "encounter_id"]).reset_index(drop=True)
num = pd.to_numeric(df.diag_1.astype(str).str.extract(r"^(\d+)")[0], errors="coerce")
df["psych_obst"] = num.between(290, 319) | num.between(630, 679)
df["next_elective"] = df.groupby("patient_nbr").admission_type_id.shift(-1).eq(3)
df = df[["encounter_id", "patient_nbr", "discharge_disposition_id", "admission_source_id",
         "admission_type_id", "readmitted", "psych_obst", "next_elective"]]

EXPIRED, HOSPICE, TRANSFER_OUT, AMA, UNKNOWN = [11, 19, 20, 21], [13, 14], [2], [7], [18, 25, 26]
TRANSFER_IN = [4, 10, 22]
EXL = {True: "excluded", False: "kept"}

FORKS = {
 "unit": {"options": ["encounter", "first_encounter", "patient_any"], "dimension": "grain",
          "question": "What is counted?",
          "labels": {"encounter": "every admission", "first_encounter": "each patient's first admission only",
                     "patient_any": "patients readmitted at least once"}},
 "readmit_type": {"options": ["all", "unplanned_approx"], "dimension": "event", "status": "approximated",
          "status_note": "planned = the readmission's admission type is elective; possible only for the 72% of 30-day readmissions that appear in the file",
          "question": "Which readmissions count?", "labels": {"all": "all", "unplanned_approx": "unplanned only (approximate)"}},
 "outcome": {"options": ["30d", "any"], "dimension": "window", "question": "Which readmission window?",
          "labels": {"30d": "within 30 days", "any": "at any time"}},
 "exclude_expired": {"options": [True, False], "dimension": "competing", "question": "In-hospital deaths in the denominator?", "labels": EXL},
 "exclude_hospice": {"options": [True, False], "dimension": "eligibility", "question": "Discharges to hospice?", "labels": EXL},
 "exclude_transfer_out": {"options": [True, False], "dimension": "episodes",
          "question": "Transfers out to another acute hospital as index admissions?", "labels": EXL},
 "exclude_transfer_in": {"options": [False, True], "dimension": "episodes",
          "question": "Patients transferred in from another hospital as index admissions?", "labels": EXL},
 "exclude_ama": {"options": [False, True], "dimension": "eligibility", "question": "Discharges against medical advice?", "labels": EXL},
 "exclude_elective_index": {"options": [False, True], "dimension": "eligibility",
          "question": "Elective (planned) index admissions?", "labels": EXL},
 "exclude_psych_obst": {"options": [False, True], "dimension": "eligibility",
          "question": "Psychiatric and obstetric index admissions?", "labels": EXL},
 "unknown_discharge": {"options": ["keep", "exclude"], "dimension": "validity",
          "question": "Missing discharge code?", "labels": {"keep": "kept", "exclude": "excluded"}},
 "readmit_as_index": {"options": [True, False], "dimension": "lookback",
          "question": "Can a readmission also be an index admission?", "labels": {True: "yes", False: "no"}},
}
from rationale import R, PURPOSES, INVENTORY, REFERENCES  # noqa: E402
for k, v in R.items():
    FORKS[k].update(v)
BASE = {k: v["options"][0] for k, v in FORKS.items()}


def compute(d, cfg):
    cfg = {**BASE, **cfg}
    d = d.sort_values(["patient_nbr", "encounter_id"], kind="stable")
    prev_lt30 = d.groupby("patient_nbr").readmitted.shift().eq("<30")
    code, src = d.discharge_disposition_id, d.admission_source_id
    keep = pd.Series(True, index=d.index)
    for flag, codes in (("exclude_expired", EXPIRED), ("exclude_hospice", HOSPICE),
                        ("exclude_transfer_out", TRANSFER_OUT), ("exclude_ama", AMA)):
        if cfg[flag]:
            keep &= ~code.isin(codes)
    if cfg["exclude_transfer_in"]:
        keep &= ~src.isin(TRANSFER_IN)
    if cfg["exclude_elective_index"]:
        keep &= d.admission_type_id.ne(3)
    if cfg["exclude_psych_obst"]:
        keep &= ~d.psych_obst
    if cfg["unknown_discharge"] == "exclude":
        keep &= ~code.isin(UNKNOWN)
    if not cfg["readmit_as_index"]:
        keep &= ~prev_lt30
    if cfg["unit"] == "first_encounter":
        keep &= ~d.patient_nbr.duplicated()
    y = d.readmitted.eq("<30") if cfg["outcome"] == "30d" else d.readmitted.ne("NO")
    if cfg["readmit_type"] == "unplanned_approx":
        y &= ~d.next_elective
    unit = "per index admission"
    if cfg["unit"] == "patient_any":
        per = y[keep].groupby(d.patient_nbr[keep]).any()
        num_, den, unit = int(per.sum()), int(len(per)), "% of patients readmitted in the period"
    else:
        num_, den = int(y[keep].sum()), int(keep.sum())
    if cfg["outcome"] == "any":
        unit = ("% of patients readmitted at any time" if cfg["unit"] == "patient_any"
                else "% of index admissions followed by a readmission at any time")
    return {"numerator": num_, "denominator": den, "unit": unit}


if __name__ == "__main__":
    B = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    out = sys.argv[3] if len(sys.argv) > 3 else "out_diabetes"
    rs = cluster_resampler("patient_nbr")
    res = run_forks(df, compute, FORKS, bootstrap=B, resample=rs, seed=1)
    print(report_bundle(df, compute, FORKS, res, out,
                        "30-day readmission after inpatient stays of patients with diabetes, 130 US hospitals (1999-2008)",
                        materiality=0.01, lang="en", bootstrap=B, resample=rs, seed=1,
                        purposes=PURPOSES, references=REFERENCES, inventory=INVENTORY,
                        materiality_note=("an assumption for this example (about 9% of the rate): roughly the gap between "
                                          "hospitals that a readmission comparison would act on; replace it with the "
                                          "owner's threshold")))
