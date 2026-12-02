#!/usr/bin/env python3
"""
Worked example: annual incidence of a chronic disease from routine data.

Metric: new cases in 2024 per 1,000 person-years.
Forks: washout length, people with insufficient lookback, prevalent cases in the
denominator, case confirmation (1 vs 2 diagnoses), and denominator type.

Synthetic data (seeded) contain the traps routine data usually have:
recurring diagnosis records for prevalent cases, one-off "rule-out" codes that
never recur, staggered enrolment, and diagnosis data that run to the end of 2026
(so confirmation windows for 2024 cases are not cut by the data end).
Run:  python run_example.py [--out report]
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
from fork_engine import NotEvaluable, cluster_resampler, report_bundle, rank_markdown, run_forks, to_markdown  # noqa: E402

Y0, Y1 = pd.Timestamp("2024-01-01"), pd.Timestamp("2025-01-01")
DX_END = pd.Timestamp("2026-12-31")  # diagnosis records end; leaves full confirmation windows for 2024 cases


def synthetic(n=30000, seed=11):
    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2015-01-01") + pd.to_timedelta(rng.integers(0, 365 * 10, n), "D")
    leave = rng.random(n) < 0.06
    end = np.where(leave, start + pd.to_timedelta(rng.integers(200, 3000, n), "D"), DX_END)
    end = pd.Series(pd.to_datetime(end)).clip(upper=DX_END).to_numpy()
    people = pd.DataFrame({"pid": np.arange(n), "cov_start": start, "cov_end": end})
    dx = []
    for pid, s, e in people.itertuples(index=False):
        t = s
        # true onset: 6 per 1,000 per year
        # 4% already ill at enrolment (first record shortly after joining); others: onset 6 per 1,000 per year
        if rng.random() < 0.04:
            onset = s + pd.Timedelta(days=int(rng.integers(0, 400)))
        else:
            onset = s + pd.Timedelta(days=int(min(rng.exponential(365 / 0.006), 40000)))
        if onset < e:
            d = onset
            while d < e:
                dx.append((pid, d))
                d = d + pd.Timedelta(days=int(rng.integers(120, 420)))  # follow-up visits recur
                if rng.random() < 0.15:
                    break
        # one-off rule-out codes: 4 per 1,000 per year, never recur
        while True:
            t = t + pd.Timedelta(days=int(min(rng.exponential(365 / 0.004), 40000)))
            if t >= e:
                break
            dx.append((pid, t))
    return people, pd.DataFrame(dx, columns=["pid", "date"]).sort_values(["pid", "date"])


FORKS = {
    "washout_years": {"dimension": "lookback", "options": [2, 0, 1, 5],
                      "question": {"en": "How many years without a diagnosis make a case new?", "he": "כמה שנים בלי אבחנה נדרשות כדי שמקרה ייחשב חדש?"},
                      "labels": {"en": {2: "2 years", 0: "none", 1: "1 year", 5: "5 years"}, "he": {2: "שנתיים", 0: "בלי", 1: "שנה", 5: "5 שנים"}},
                      "description": "Years without a diagnosis required before a 2024 diagnosis counts as new"},
    "short_lookback": {"dimension": "eligibility", "options": ["exclude", "include"],
                      "question": {"en": "People enrolled for less than the washout?", "he": "מי שמבוטח פחות זמן מתקופת הניקוי?"},
                      "labels": {"en": {"exclude": "exclude", "include": "include, as if no history"}, "he": {"exclude": "להחריג", "include": "לכלול, כאילו אין היסטוריה"}},
                       "description": "People enrolled for less than the washout: exclude vs treat as having no history"},
    "prevalent_in_den": {"dimension": "eligibility", "options": ["exclude", "keep"],
                      "question": {"en": "Existing cases in the person-time at risk?", "he": "חולים קיימים בזמן החשיפה?"},
                      "labels": {"en": {"exclude": "remove", "keep": "keep"}, "he": {"exclude": "להוציא", "keep": "להשאיר"}},
                         "description": "Prevalent cases (diagnosed in washout): removed from person-time vs kept"},
    "case_def": {"dimension": "event", "options": ["1dx", "2dx", "2dx_730"],
                      "question": {"en": "What counts as a case?", "he": "מה נחשב מקרה?"},
                      "labels": {"en": {"1dx": "one diagnosis", "2dx": "confirmed within 1 year", "2dx_730": "confirmed within 2 years"}, "he": {"1dx": "אבחנה אחת", "2dx": "אבחנה שאושרה תוך שנה", "2dx_730": "אבחנה שאושרה תוך שנתיים"}},
                 "description": "Case = one diagnosis vs confirmed by a second diagnosis within 365 / 730 days"},
    "denominator": {"dimension": "aggregation", "options": ["person_time", "midyear_pop"],
                      "question": {"en": "Which denominator?", "he": "איזה מכנה?"},
                      "labels": {"en": {"person_time": "person-years", "midyear_pop": "mid-year population"}, "he": {"person_time": "שנות אדם", "midyear_pop": "אוכלוסייה באמצע השנה"}},
                    "description": "Person-years at risk vs population covered on 1 July x 1 year "
                                   "(approximation; numerator still includes cases among people not covered on 1 July)"},
}

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rationale import INVENTORY, MATERIALITY_NOTE, PURPOSES, R  # noqa: E402
for _k, _v in R.items():
    FORKS[_k].update(_v)


def compute(data, cfg):
    people, dx = data
    w = pd.DateOffset(years=cfg["washout_years"])
    look_start = Y0 - w
    p = people[(people.cov_start < Y1) & (people.cov_end >= Y0)].copy()
    if cfg["short_lookback"] == "exclude" and cfg["washout_years"] > 0:
        p = p[p.cov_start <= look_start]
    d = dx[dx.pid.isin(p.pid)]
    prior = set(d[(d.date >= look_start) & (d.date < Y0)].pid) if cfg["washout_years"] > 0 else set()
    in_year = d[(d.date >= Y0) & (d.date < Y1) & ~d.pid.isin(prior)]
    if cfg["case_def"].startswith("2dx"):
        win = pd.Timedelta(days=730 if cfg["case_def"].endswith("730") else 365)
        # a 2024 record is a case date if another record follows within the window;
        # the case date is the earliest such record (an earlier unconfirmed rule-out code
        # does not hide a later confirmed onset)
        last_needed = in_year.date.max() + win if len(in_year) else Y0
        if last_needed > DX_END:
            raise NotEvaluable(f"confirmation window runs past the end of diagnosis data ({DX_END.date()})")
        pairs = in_year[["pid", "date"]].merge(d[["pid", "date"]].rename(columns={"date": "nxt"}), on="pid")
        ok = pairs[(pairs.nxt > pairs.date) & (pairs.nxt <= pairs.date + win)]
        first = ok.groupby("pid").date.min()
        # unconfirmed people whose coverage ended before the window closed: status unknown
        unconf = in_year[~in_year.pid.isin(first.index)].groupby("pid").date.min()
        cov_end = people.set_index("pid").cov_end
        cut = int((cov_end.reindex(unconf.index) < unconf + win).sum())
    else:
        cut = 0
    if not cfg["case_def"].startswith("2dx"):
        first = in_year.groupby("pid").date.min()
    p["prevalent"] = p.pid.isin(prior)
    if cfg["prevalent_in_den"] == "exclude":
        p = p[~p.prevalent]
    p = p.merge(first.rename("onset").reset_index(), on="pid", how="left")
    cases = int(p.onset.notna().sum())
    if cfg["denominator"] == "person_time":
        s = p.cov_start.clip(lower=Y0)
        e = p.cov_end.clip(upper=Y1)
        e = e.where(p.onset.isna(), np.minimum(e, p.onset))
        den = float(((e - s).dt.days.clip(lower=0)).sum() / 365.25)
        unit = "per person-year"
    else:
        mid = pd.Timestamp("2024-07-01")
        den = float(((p.cov_start <= mid) & (p.cov_end >= mid)).sum())
        unit = "per person-year"  # mid-year population x 1 year approximates person-years
    return {"numerator": cases, "denominator": den, "unit": unit, "prevalent_found": len(prior),
            "unconfirmed_cut_by_coverage_end": cut}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--bootstrap", type=int, default=0, help="cluster bootstrap resamples (by person)")
    ap.add_argument("--report", help="write the decision report, forest plot and decision tree to this folder")
    ap.add_argument("--lang", default="en", choices=["en", "he"])
    a = ap.parse_args()
    data = synthetic()
    res = run_forks(data, compute, FORKS, grid=["washout_years", "case_def"], kind="rate",
                    bootstrap=a.bootstrap, resample=cluster_resampler("pid"))
    md = to_markdown(res, FORKS, "Incidence 2024 per 1,000 person-years: definition sensitivity",
                     rate_scale=1000, rate_unit="per 1,000 PY", materiality=0.5 / 1000)
    md += "\n\n" + rank_markdown(res, scale=1000, unit="per 1,000 PY")
    md += "\n\nTrue simulated onset rate: 6.0 per 1,000 PY (plus 4.0 per 1,000 PY one-off rule-out codes)."
    print(md)
    if a.report:
        title = {"en": "Incidence 2024 per 1,000 person-years", "he": "היארעות 2024 לאלף שנות אדם"}[a.lang]
        unit = {"en": "per 1,000 PY", "he": "לאלף שנות אדם"}[a.lang]
        print(report_bundle(data, compute, FORKS, res, a.report, title, materiality=0.5 / 1000, lang=a.lang,
                            scale=1000, unit=unit, bootstrap=a.bootstrap, resample=cluster_resampler("pid"),
                            purposes=PURPOSES, inventory=INVENTORY, materiality_note=MATERIALITY_NOTE))
    if a.out:
        open(a.out + ".md", "w").write(md + "\n")
        res.to_csv(a.out + ".csv", index=False)


if __name__ == "__main__":
    main()
