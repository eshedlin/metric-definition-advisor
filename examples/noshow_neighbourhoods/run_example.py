"""No-show rate for comparing neighbourhoods, Vitoria (Brazil), April to June 2016.

Real data: "Medical Appointment No Shows" (Hoppen, Kaggle), 110,527 appointments of 62,299
patients. Download KaggleV2-May-2016.csv from
https://www.kaggle.com/datasets/joniarroba/noshowappointments (licence CC BY-NC-SA 4.0; the file
is not redistributed here).

Estimand: the share of scheduled appointments the patient did not attend, per neighbourhood of
the health unit, so that neighbourhoods can be compared and those with a larger problem found.
The purpose is a comparison, so the quantity stress-tested is the comparison itself: how far each
neighbourhood's gap from the city rate moves under a definition, as the mean absolute change
across the 69 neighbourhoods with at least 200 appointments (percentage points). A decision that
shifts every neighbourhood equally scores 0. The forks, rationale and recommendations in
rationale.py were written before any result was computed.

Run (about 12 minutes with 1,000 bootstrap resamples; use 50 for a quick look):
    python run_example.py path/to/KaggleV2-May-2016.csv 1000 output [en|he]
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fork_engine import cluster_resampler, report_bundle, run_forks, unit_shift  # noqa: E402
from rationale import FORKS, INVENTORY, MATERIALITY_NOTE, PURPOSES, REFERENCES  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
raw = pd.read_csv(sys.argv[1])
sd = pd.to_datetime(raw.ScheduledDay).dt.tz_localize(None).dt.normalize()
ad = pd.to_datetime(raw.AppointmentDay).dt.tz_localize(None)
D = pd.DataFrame({
    "pid": raw.PatientId.astype(str), "hood": raw.Neighbourhood, "day": ad,
    "lead": (ad - sd).dt.days, "age": raw.Age,
    "y": raw.Noshow.eq("Yes").astype(int),          # "Yes" = the patient did NOT attend
    "sat": ad.dt.dayofweek.eq(5),
})
D["n_pt"] = D.groupby("pid").pid.transform("size")
BASE = {k: f["options"][0] for k, f in FORKS.items()}
_n = D.groupby("hood").size()
HOODS = _n[_n >= 200].index                           # fixed in advance, see the inventory


def prepare(d, cfg):
    if cfg["validity"] != "keep":
        d = d[(d.lead >= 0) & (d.age >= 0) & (d.age <= 100)]
        if cfg["validity"] == "drop_impossible_age0":
            d = d[d.age > 0]
    if cfg["same_day"] == "drop":
        d = d[d.lead > 0]
    if cfg["saturday"] == "drop":
        d = d[~d.sat]
    if cfg["frequent"] == "drop":
        d = d[d.n_pt <= 10]
    if cfg["same_day_dups"] == "one":
        d = d.groupby(["pid", "day", "hood"], as_index=False).y.min()
    return d


def gaps(d, cfg):
    """Each neighbourhood's no-show rate minus the city rate, under one definition."""
    d = prepare(d, cfg)
    if cfg["grain"] == "patient":
        y = d.groupby(["hood", "pid"]).y.max()
        g = y.groupby("hood").mean() - y.mean()
    else:
        g = d.groupby("hood").y.mean() - d.y.mean()
    return g.reindex(HOODS).dropna()


def rates(d, cfg):
    return prepare(d, cfg).groupby("hood").y.mean().reindex(HOODS).dropna()


LANG = sys.argv[4] if len(sys.argv) > 4 else "en"
UNITS = {"en": ("pp", "pp, per patient"), "he": ("נק' אחוז", "נק' אחוז, לפי מטופל")}[LANG]


def compute(d, cfg):
    # the reference is computed on the same data (or bootstrap replicate) as the alternative
    return {"value": 100 * unit_shift(gaps(d, BASE), gaps(d, cfg)),
            "unit": UNITS[1] if cfg["grain"] == "patient" else UNITS[0]}


def removed(option):
    """Records each neighbourhood loses under one option, compared with the reference."""
    f, o = option
    kept = prepare(D, {**BASE, f: o}).groupby("hood").size().reindex(_n.index, fill_value=0)
    lost = _n - kept
    return lost[lost > 0]


if __name__ == "__main__":
    B = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    out = sys.argv[3] if len(sys.argv) > 3 else "output"
    lang = LANG
    res = run_forks(D, compute, FORKS, kind="statistic", bootstrap=B, resample=cluster_resampler("pid"), seed=1)
    he = lang == "he"
    comparison = {
        "per_unit": gaps, "values": rates, "purpose": "compare", "unit_col": "hood",
        "scale": 100, "unit": "נק' אחוז" if he else "pp", "value_scale": 100, "value_unit": "%",
        "overall": lambda d, cfg: prepare(d, cfg).y.mean(),
        "title": ("השכונות בעשירייה העליונה בהגדרה אחת לפחות, לפני ואחרי" if he
                  else "Neighbourhoods in the top 10 under either definition, before and after"),
        "floors": {f: (o, removed((f, o))) for f, o in
                   [("same_day", "drop"), ("same_day_dups", "one"), ("frequent", "drop"),
                    ("validity", "drop_impossible_age0")]},
    }
    title = ("כמה זז מיקום השכונות לעומת העיר: אי-הגעה לתורים, ויטוריה 2016" if he
             else "How far neighbourhoods move relative to the city: appointment no-shows, Vitoria 2016")
    print(report_bundle(D, compute, FORKS, res, out, title, materiality=1.0, lang=lang,
                        unit="נק' אחוז" if he else "pp", purposes=PURPOSES, references=REFERENCES,
                        inventory=INVENTORY, materiality_note=MATERIALITY_NOTE, comparison=comparison))
