#!/usr/bin/env python3
"""
Worked example (non-health): monthly customer churn from activity logs.

Metric: share of customers active at the start of October 2024 who churned in October.
Forks: inactivity threshold, which month a churn is assigned to, whether customers
who join during the month enter the denominator, and how quick returners are treated.

Synthetic data (seeded) mix steady users, seasonal users with long natural gaps,
and true leavers, so the inactivity threshold matters.
Run:  python run_example.py [--out report]
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
from fork_engine import NotEvaluable, cluster_resampler, rank_markdown, report_bundle, run_forks, to_markdown  # noqa: E402

M0, M1 = pd.Timestamp("2024-10-01"), pd.Timestamp("2024-11-01")
DATA_END = pd.Timestamp("2025-03-31")


def synthetic(n=8000, seed=5):
    rng = np.random.default_rng(seed)
    rows = []
    for cid in range(n):
        signup = pd.Timestamp("2023-01-01") + pd.Timedelta(days=int(rng.integers(0, 700)))
        kind = rng.choice(["steady", "seasonal"], p=[0.75, 0.25])
        mean_gap = 7 if kind == "steady" else 45
        leave_at = signup + pd.Timedelta(days=int(min(rng.exponential(365 * 1.5), 5000)))
        t = signup
        while t < min(leave_at, DATA_END):
            rows.append((cid, t))
            t = t + pd.Timedelta(days=int(rng.exponential(mean_gap)) + 1)
    return pd.DataFrame(rows, columns=["cid", "date"])


HORIZON = 90  # days after the churn date within which a return reclassifies churn

FORKS = {
    "threshold_days": {"dimension": "window", "options": [60, 30, 90],
                       "question": {"en": "After how many days without activity is a customer churned?",
                                    "he": "אחרי כמה ימים בלי פעילות לקוח נחשב נוטש?"},
                       "labels": {"en": {60: "60 days", 30: "30 days", 90: "90 days"},
                                  "he": {60: "60 יום", 30: "30 יום", 90: "90 יום"}},
                       "description": "A customer has churned after this many days without activity"},
    "churn_date": {"dimension": "time_zero", "options": ["inactivity_reached", "last_activity"],
                   "question": {"en": "Which month does a churn belong to?", "he": "לאיזה חודש שייכת הנטישה?"},
                   "labels": {"en": {"inactivity_reached": "when the threshold is reached", "last_activity": "month of last activity"},
                              "he": {"inactivity_reached": "כשמגיעים לסף", "last_activity": "חודש הפעילות האחרונה"}},
                   "description": "Month of churn = month the threshold is reached vs month of last activity"},
    "include_new": {"dimension": "eligibility", "options": [False, True],
                    "question": {"en": "Do customers who joined this month count?", "he": "לקוחות שהצטרפו החודש נספרים?"},
                    "labels": {"en": {False: "no", True: "yes"}, "he": {False: "לא", True: "כן"}},
                    "description": "Customers whose first activity is during the month enter the denominator"},
    "returners": {"dimension": "event", "options": ["count", "not_churn"],
                  "question": {"en": f"Is a churner who returns within {HORIZON} days still a churner?",
                               "he": f"נוטש שחזר תוך {HORIZON} יום עדיין נוטש?"},
                  "labels": {"en": {"count": "yes", "not_churn": "no"}, "he": {"count": "כן", "not_churn": "לא"}},
                  "description": f"Churners who return within {HORIZON} days of the churn date: still churn vs not churn"},
}

DAY = np.timedelta64(1, "D")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rationale import INVENTORY, MATERIALITY_NOTE, PURPOSES, R  # noqa: E402
for _k, _v in R.items():
    FORKS[_k].update(_v)


def compute(ev, cfg):
    """Monthly churn for October 2024.

    A customer churns when a gap after an activity exceeds T days. The churn date is
    last activity + T ("inactivity_reached") or the last activity itself ("last_activity").
    Denominator (risk set): customers seen before October whose first churn date, under the
    same assignment, is not before Oct 1 (not yet churned), plus new customers if include_new.
    So each churner enters exactly one month's numerator and is not kept in later months'
    denominators.
    Numerator: those whose first churn point (last activity followed by a gap > T, or by
    the data end) has its churn date inside October.
    """
    T = cfg["threshold_days"]
    m0, m1, end = (np.datetime64(x.date(), "D") for x in (M0, M1, DATA_END))
    ev = ev.sort_values(["cid", "date"], kind="stable")
    cid = ev["cid"].to_numpy()
    dates = ev["date"].to_numpy("datetime64[D]")
    starts = np.r_[0, np.flatnonzero(cid[1:] != cid[:-1]) + 1, len(cid)]
    den = num = returned = 0
    for a, b in zip(starts[:-1], starts[1:]):
        d = np.unique(dates[a:b])
        k0 = np.searchsorted(d, m0)            # first activity on/after Oct 1
        if k0 > 0:                             # existing customer: start from last activity before Oct 1
            k = k0 - 1
        elif k0 < len(d) and d[k0] < m1 and cfg["include_new"]:
            k = k0                             # new this month
        else:
            continue
        while True:                            # walk to the first churn point
            nxt = d[k + 1] if k + 1 < len(d) else None
            if nxt is None or (nxt - d[k]) / DAY > T:
                break
            k += 1
            if d[k] >= m1:
                break
        active_through = d[k] >= m1            # no churn point before November
        if not active_through and nxt is None and d[k] + T * DAY > end:
            raise NotEvaluable(f"{T}-day inactivity cannot be observed before the data end ({DATA_END.date()})")
        cdate = d[k] + T * DAY if cfg["churn_date"] == "inactivity_reached" else d[k]
        if not active_through and cdate < m0:
            continue                           # already churned before October: not at risk
        den += 1
        if active_through or cdate >= m1:
            continue
        if cfg["returners"] == "not_churn":
            if cdate + HORIZON * DAY > end:
                raise NotEvaluable(f"{HORIZON}-day return horizon runs past the data end")
            if nxt is not None and (nxt - cdate) / DAY <= HORIZON:
                returned += 1
                continue
        num += 1
    return {"numerator": num, "denominator": den, "returners_reclassified": returned}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--bootstrap", type=int, default=0, help="cluster bootstrap resamples (by customer)")
    ap.add_argument("--report", help="write the decision report, forest plot and decision tree to this folder")
    ap.add_argument("--lang", default="en", choices=["en", "he"])
    a = ap.parse_args()
    ev = synthetic()
    res = run_forks(ev, compute, FORKS, grid=["threshold_days", "churn_date"], kind="proportion",
                    bootstrap=a.bootstrap, resample=cluster_resampler("cid"))
    md = to_markdown(res, FORKS, "Monthly churn, October 2024: definition sensitivity", materiality=0.01)
    md += "\n\n" + rank_markdown(res)
    print(md)
    if a.report:
        title = {"en": "Monthly churn, October 2024", "he": "נטישה חודשית, אוקטובר 2024"}[a.lang]
        print(report_bundle(ev, compute, FORKS, res, a.report, title, materiality=0.01, lang=a.lang,
                            bootstrap=a.bootstrap, resample=cluster_resampler("cid"), seed=0,
                            purposes=PURPOSES, inventory=INVENTORY, materiality_note=MATERIALITY_NOTE))
    if a.out:
        open(a.out + ".md", "w").write(md + "\n")
        res.to_csv(a.out + ".csv", index=False)


if __name__ == "__main__":
    main()
