#!/usr/bin/env python3
"""
Worked example (non-health): monthly customer churn from activity logs.

Metric: share of customers active at the start of October 2024 who churned.
Forks: inactivity threshold, how "active at start" is defined, whether customers
who sign up during the month enter the denominator, and how returners are treated.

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
from fork_engine import NotEvaluable, cluster_resampler, rank_markdown, run_forks, to_markdown  # noqa: E402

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


FORKS = {
    "threshold_days": {"options": [60, 30, 90],
                       "description": "Days with no activity from month start that define churn"},
    "active_lookback": {"options": [30, 90],
                        "description": "Active at start = any activity in the previous N days"},
    "include_new": {"options": [False, True],
                    "description": "Customers whose first activity is during the month enter the denominator"},
    "returners": {"options": ["count", "not_churn"],
                  "description": "Customers who come back later (before data end): still churn vs not churn"},
}


def compute(ev, cfg):
    first = ev.groupby("cid").date.min()
    before = ev[(ev.date < M0) & (ev.date >= M0 - pd.Timedelta(days=cfg["active_lookback"]))]
    base = set(before.cid)
    if cfg["include_new"]:
        base |= set(first[(first >= M0) & (first < M1)].index)
    t_end = M0 + pd.Timedelta(days=cfg["threshold_days"])
    if t_end > DATA_END:
        raise NotEvaluable(f"{cfg['threshold_days']}-day window runs past the data end ({DATA_END.date()})")
    e = ev[ev.cid.isin(base)]
    # for new customers, the clock starts at their first activity
    start = pd.Series(M0, index=sorted(base))
    new_ids = first.index.intersection(start.index)[first.loc[first.index.intersection(start.index)] >= M0]
    start.loc[new_ids] = first.loc[new_ids]
    e = e.merge(start.rename("t0").reset_index().rename(columns={"index": "cid"}), on="cid")
    active_window = e[(e.date > e.t0) & (e.date < e.t0 + pd.Timedelta(days=cfg["threshold_days"]))]
    churned = set(base) - set(active_window.cid)
    returned = 0
    if cfg["returners"] == "not_churn":
        later = e[(e.cid.isin(churned)) & (e.date >= e.t0 + pd.Timedelta(days=cfg["threshold_days"]))]
        returned = later.cid.nunique()
        churned -= set(later.cid)
    return {"numerator": len(churned), "denominator": len(base), "returners_reclassified": returned}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--bootstrap", type=int, default=0, help="cluster bootstrap resamples (by customer)")
    a = ap.parse_args()
    ev = synthetic()
    res = run_forks(ev, compute, FORKS, grid=["threshold_days", "returners"], kind="proportion",
                    bootstrap=a.bootstrap, resample=cluster_resampler("cid"))
    md = to_markdown(res, FORKS, "Monthly churn, October 2024: definition sensitivity", materiality=0.01)
    md += "\n\n" + rank_markdown(res)
    print(md)
    if a.out:
        open(a.out + ".md", "w").write(md + "\n")
        res.to_csv(a.out + ".csv", index=False)


if __name__ == "__main__":
    main()
