#!/usr/bin/env python3
"""Generate a synthetic admissions file to demo/test readmission_sensitivity.py.

Built-in features: frequent admitters with higher risk, transfers (next-day
stays flagged 'transfer'), in-hospital deaths, AMA discharges, planned
readmissions, post-discharge deaths, and a hard data end (censoring).
"""
import argparse
import numpy as np
import pandas as pd

p = argparse.ArgumentParser()
p.add_argument("--patients", type=int, default=5000)
p.add_argument("--seed", type=int, default=7)
p.add_argument("--out", default="synthetic_admissions.csv")
a = p.parse_args()
rng = np.random.default_rng(a.seed)
start, end = pd.Timestamp("2023-01-01"), pd.Timestamp("2024-12-31")
rows = []
deaths = {}
for pid in range(1, a.patients + 1):
    frailty = rng.gamma(1.0, 1.0)                     # heterogeneous risk
    t = start + pd.Timedelta(days=int(rng.integers(0, 700)))
    dod = pd.NaT
    while t <= end:
        los = int(rng.integers(1, 10))
        dis = t + pd.Timedelta(days=los)
        status = "home"
        u = rng.random()
        if u < 0.03 * frailty:
            status = "died"
        elif u < 0.03 * frailty + 0.06:
            status = "transfer"
        elif u < 0.03 * frailty + 0.08:
            status = "ama"
        planned = rng.random() < 0.10
        rows.append([pid, t.date(), dis.date(), status, int(planned)])
        if status == "died":
            dod = dis
            break
        if status == "transfer":
            t = dis + pd.Timedelta(days=int(rng.integers(0, 2)))
            continue
        if rng.random() < 0.02 * frailty:               # death after discharge
            dod = dis + pd.Timedelta(days=int(rng.integers(1, 60)))
            if rng.random() < 0.7:
                break
        hazard = 0.006 * frailty * (1.5 if status == "ama" else 1.0)
        gap = int(min(rng.exponential(1 / hazard), 5000)) + 1
        t = dis + pd.Timedelta(days=gap)
        if pd.notna(dod) and t >= dod:
            break
    deaths[pid] = dod
df = pd.DataFrame(rows, columns=["patient_id", "admit_date", "discharge_date", "discharge_status", "planned"])
df["death_date"] = df["patient_id"].map(lambda p: deaths[p].date() if pd.notna(deaths[p]) else None)
df.to_csv(a.out, index=False)
print(f"wrote {len(df)} stays for {df.patient_id.nunique()} patients to {a.out}")
