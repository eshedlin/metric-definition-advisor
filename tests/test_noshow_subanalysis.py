"""Smoke test of the no-show sub-analysis on a small synthetic file in the Kaggle format."""
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "examples", "noshow_neighbourhoods"))


def _fake(path, n=6000, seed=0):
    rng = np.random.default_rng(seed)
    day = pd.Timestamp("2016-05-02") + pd.to_timedelta(rng.integers(0, 30, n), "D")
    wait = rng.integers(0, 40, n)
    sched = day - pd.to_timedelta(wait, "D")
    age = rng.integers(0, 95, n)
    sch = rng.random(n) < 0.1
    sms = (wait >= 3) & (rng.random(n) < 0.6)
    p = 0.15 + 0.1 * (age < 30) + 0.05 * sch - 0.05 * sms + 0.004 * np.minimum(wait, 30)
    pd.DataFrame({
        "PatientId": rng.integers(0, 3000, n), "AppointmentID": np.arange(n),
        "Gender": rng.choice(["F", "M"], n), "ScheduledDay": sched.strftime("%Y-%m-%dT08:00:00Z"),
        "AppointmentDay": day.strftime("%Y-%m-%dT00:00:00Z"), "Age": age,
        "Neighbourhood": rng.choice([f"H{i}" for i in range(12)], n), "Scholarship": sch.astype(int),
        "Hipertension": 0, "Diabetes": 0, "Alcoholism": 0, "Handcap": 0, "SMSreceived": sms.astype(int),
        "Noshow": np.where(rng.random(n) < p, "Yes", "No")}).to_csv(path, index=False)


def test_subanalysis_runs_and_writes_everything(tmp_path):
    pytest.importorskip("matplotlib")
    import subanalysis as S
    f = tmp_path / "fake.csv"
    _fake(f)
    age, factors, hood, summary = S.run(str(f), str(tmp_path / "out"), B=5, lang="en")
    S.charts_from_csv(str(tmp_path / "out"), "he", str(tmp_path / "he"))
    for name in ("age.csv", "factors.csv", "neighbourhood_adjustment.csv", "neighbourhood_rates.csv",
                 "summary.json", "fig_age.png", "fig_factors.png", "fig_explained.png"):
        assert (tmp_path / "out" / name).exists()
    assert (tmp_path / "he" / "fig_factors.png").exists()
    assert len(age) == 7 and len(factors) == 9 and len(hood) == 5
    assert hood[["mean_shift_pp", "variance_explained_pct"]].notna().all().all()
    assert summary["neighbourhoods"] == 12 and json.loads((tmp_path / "out" / "summary.json").read_text())["bootstrap"] == 5
    sch = factors[(factors.variable == "sch") & (factors.estimate == "crude")].iloc[0]
    assert sch.diff_pp > 0                      # built into the fake data


def test_age_mix_alone_is_explained_by_age(tmp_path):
    """Known answer: neighbourhoods differ only in their age mix, no-show depends only on age."""
    pytest.importorskip("matplotlib")
    import subanalysis as S
    rng = np.random.default_rng(3)
    n = 40000
    hood = rng.integers(0, 8, n)
    age = np.where(rng.random(n) < 0.1 + 0.1 * hood, rng.integers(12, 30, n), rng.integers(50, 90, n))
    day = pd.Timestamp("2016-05-02") + pd.to_timedelta(rng.integers(0, 30, n), "D")
    wait = rng.integers(1, 30, n)
    p = np.where(age < 30, 0.40, 0.15)
    pd.DataFrame({
        "PatientId": np.arange(n), "AppointmentID": np.arange(n), "Gender": rng.choice(["F", "M"], n),
        "ScheduledDay": (day - pd.to_timedelta(wait, "D")).strftime("%Y-%m-%dT08:00:00Z"),
        "AppointmentDay": day.strftime("%Y-%m-%dT00:00:00Z"), "Age": age,
        "Neighbourhood": [f"H{h}" for h in hood], "Scholarship": 0, "Hipertension": 0, "Diabetes": 0,
        "Alcoholism": 0, "Handcap": 0, "SMSreceived": 0,
        "Noshow": np.where(rng.random(n) < p, "Yes", "No")}).to_csv(tmp_path / "f.csv", index=False)
    _, _, hood_t, summary = S.run(str(tmp_path / "f.csv"), str(tmp_path / "o"), B=20, lang="en")
    row = hood_t.set_index("adjusted_for")
    assert row.loc["age", "variance_explained_pct"] > 90       # the age mix explains the differences
    assert row.loc["wait", "variance_explained_pct"] < 20      # waiting time is unrelated by construction
    assert 0 < summary["chance_share_of_between_hood_variance_pct"] < 20
