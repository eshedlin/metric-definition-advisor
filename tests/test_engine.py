import math

import numpy as np
import pandas as pd
import pytest

from fork_engine import (NotEvaluable, cluster_resampler, poisson_rate_ci, rank_forks,
                         run_forks, to_markdown, wilson_ci)


def test_wilson_known_value():
    lo, hi = wilson_ci(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-4)
    assert hi == pytest.approx(0.7634, abs=1e-4)


def test_wilson_bounds_and_empty():
    assert wilson_ci(0, 10)[0] == pytest.approx(0.0, abs=1e-12)
    assert wilson_ci(10, 10)[1] == pytest.approx(1.0, abs=1e-12)
    assert all(math.isnan(x) for x in wilson_ci(0, 0))


def test_poisson_zero_events_exact_upper():
    lo, hi = poisson_rate_ci(0, 100)
    assert lo == 0.0
    assert hi == pytest.approx(-math.log(0.025) / 100)


# toy data: 100 units, 20 events; a subgroup of 10 units with zero events
TOY = pd.DataFrame({"id": range(100), "event": [1] * 20 + [0] * 80, "sub": [0] * 90 + [1] * 10})
FORKS = {"drop_sub": {"options": [False, True], "description": "exclude zero-event subgroup"}}


def toy_compute(d, cfg):
    x = d[d["sub"] == 0] if cfg["drop_sub"] else d
    return {"numerator": int(x.event.sum()), "denominator": len(x)}


def test_framework_formula_3_2_zero_event_exclusion():
    res = run_forks(TOY, toy_compute, FORKS)
    r, p = 0.20, 0.10
    assert res.loc[1, "estimate"] == pytest.approx(r / (1 - p))
    assert res.loc[1, "delta_numerator"] == 0
    assert res.loc[1, "delta_denominator"] == -10


def test_not_evaluable_scenario_is_reported_not_raised():
    forks = {"w": {"options": [1, 2, 3], "description": ""}}

    def c(d, cfg):
        if cfg["w"] == 3:
            raise NotEvaluable("window past data end")
        return {"numerator": cfg["w"], "denominator": 10}

    res = run_forks(None, c, forks)
    row = res[res.option == 3].iloc[0]
    assert math.isnan(row.estimate)
    assert "not evaluable" in row.note
    assert res[res.option == 2].iloc[0].estimate == 0.2
    assert "not evaluable" in to_markdown(res, forks, "t")
    assert 3 not in set(rank_forks(res).option)


def test_not_evaluable_baseline_raises():
    forks = {"w": {"options": [1, 2], "description": ""}}

    def c(d, cfg):
        raise NotEvaluable("nope")

    with pytest.raises(NotEvaluable):
        run_forks(None, c, forks)


def test_unit_change_is_not_compared():
    forks = {"den": {"options": ["pt", "pop"], "description": ""}}

    def c(d, cfg):
        return {"numerator": 5, "denominator": 100 if cfg["den"] == "pt" else 90,
                "unit": "per person-year" if cfg["den"] == "pt" else "per person"}

    res = run_forks(None, c, forks, kind="rate")
    row = res.iloc[1]
    assert math.isnan(row.delta_abs) and math.isnan(row.delta_rel) and math.isnan(row.delta_denominator)
    assert row.delta_numerator == 0
    assert "unit differs" in row.note
    assert rank_forks(res).empty


def test_invalid_arguments():
    with pytest.raises(ValueError):
        run_forks(TOY, toy_compute, FORKS, baseline={"drop_sub": "maybe"})
    with pytest.raises(KeyError):
        run_forks(TOY, toy_compute, FORKS, grid=["nope"])
    with pytest.raises(ValueError):
        run_forks(TOY, toy_compute, FORKS, bootstrap=10)
    with pytest.raises(ValueError):
        run_forks(TOY, toy_compute, FORKS, kind="median")


def test_cluster_resampler_dataframe_and_tuple():
    people = pd.DataFrame({"pid": [1, 2, 3]})
    events = pd.DataFrame({"pid": [1, 1, 2, 3, 3, 3]})
    rs = cluster_resampler("pid")
    rng = np.random.default_rng(1)
    p2, e2 = rs((people, events), rng)
    assert len(p2) == 3 and p2.pid.is_unique
    sizes = {1: 2, 2: 1, 3: 3}
    drawn_sizes = e2.groupby("pid").size()
    # every resampled person keeps exactly the events of the person it was drawn from
    assert set(drawn_sizes.index) == set(p2.pid)
    assert all(s in sizes.values() for s in drawn_sizes)
    assert len(e2) == drawn_sizes.sum()
    single = rs(events, np.random.default_rng(2))
    assert single.pid.nunique() <= 3


def test_bootstrap_paired_delta_and_reproducible():
    forks = {"same": {"options": ["a", "b"], "description": "identical computation"},
             "drop_sub": {"options": [False, True], "description": ""}}

    def c(d, cfg):
        return toy_compute(d, {"drop_sub": cfg["drop_sub"]})

    kw = dict(kind="proportion", bootstrap=40, resample=cluster_resampler("id"), seed=3)
    r1 = run_forks(TOY, c, forks, **kw)
    r2 = run_forks(TOY, c, forks, **kw)
    pd.testing.assert_frame_equal(r1, r2)
    same = r1[r1.fork == "same"].iloc[0]
    assert same.delta_ci_low == 0 and same.delta_ci_high == 0
    assert "bootstrap" in r1.attrs["ci_method"]
    assert (r1.boot_valid == 40).all()
