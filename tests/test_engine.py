import math

import numpy as np
import pandas as pd
import pytest

from collections import namedtuple

from fork_engine import (NotEvaluable, aj_cif_at, classify, km_at, cluster_resampler, poisson_count_ci, poisson_rate_ci, rank_forks,
                         rank_markdown, row_resampler, run_forks, to_markdown, wilson_ci)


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
    assert math.isnan(row.delta_numerator)
    assert "unit differs" in row.note
    assert res.iloc[0].note == ""
    assert rank_forks(res).empty


def test_unit_missing_in_baseline_is_an_error():
    # baseline without "unit" but an alternative with it must be an explicit error
    forks = {"den": {"options": ["a", "b"], "description": ""}}

    def c(d, cfg):
        out = {"numerator": 5, "denominator": 100}
        if cfg["den"] == "b":
            out["unit"] = "per person"
        return out

    with pytest.raises(ValueError, match="every scenario"):
        run_forks(None, c, forks)


def test_same_unit_everywhere_is_compared():
    forks = {"den": {"options": ["a", "b"], "description": ""}}

    def c(d, cfg):
        return {"numerator": 5, "denominator": 100 if cfg["den"] == "a" else 50, "unit": "per PY"}

    res = run_forks(None, c, forks, kind="rate")
    assert res.iloc[1].delta_abs == pytest.approx(0.05)


def test_reserved_keys_and_equal_options_rejected():
    with pytest.raises(ValueError, match="reserved"):
        run_forks(None, lambda d, cfg: {"numerator": 1, "denominator": 2, "note": "x"},
                  {"f": {"options": [1, 2], "description": ""}})
    with pytest.raises(ValueError, match="compare equal"):
        run_forks(None, lambda d, cfg: {"numerator": 1, "denominator": 2},
                  {"f": {"options": [1, True, 0], "description": ""}})


def test_zero_baseline_denominator_raises():
    with pytest.raises(NotEvaluable):
        run_forks(None, lambda d, cfg: {"numerator": 0, "denominator": 0},
                  {"f": {"options": [1, 2], "description": ""}})


def test_noop_fork_is_flagged():
    res = run_forks(None, lambda d, cfg: {"numerator": 3, "denominator": 10},
                    {"f": {"options": [1, 2], "description": ""}})
    assert "identical to baseline" in res.iloc[1].note


def test_invalid_arguments():
    with pytest.raises(ValueError):
        run_forks(TOY, toy_compute, FORKS, baseline={"drop_sub": "maybe"})
    with pytest.raises(KeyError):
        run_forks(TOY, toy_compute, FORKS, grid=["nope"])
    with pytest.raises(ValueError):
        run_forks(TOY, toy_compute, FORKS, bootstrap=10)
    with pytest.raises(ValueError):
        run_forks(TOY, toy_compute, FORKS, kind="median")


def test_poisson_exact_known_values():
    # Garwood exact limits (published tables)
    assert poisson_count_ci(1) == pytest.approx((0.0253, 5.5716), abs=1e-4)
    assert poisson_count_ci(10) == pytest.approx((4.7954, 18.3904), abs=1e-3)
    lo, hi = poisson_count_ci(1000)
    assert lo == pytest.approx(938.97, abs=0.1) and hi == pytest.approx(1063.95, abs=0.1)


def test_cluster_resampler_dataframe_and_tuple():
    people = pd.DataFrame({"pid": [1, 2, 3]})
    events = pd.DataFrame({"pid": [1, 1, 2, 3, 3, 3], "t": [1, 2, 1, 1, 2, 3]})
    sizes = {1: 2, 2: 1, 3: 3}
    rs = cluster_resampler("pid")
    for seed in range(20):
        p2, e2 = rs((people, events), np.random.default_rng(seed))
        assert len(p2) == 3                                   # same number of clusters every time
        assert sorted(p2.pid) == [0, 1, 2]
        n_ev = e2.groupby("pid").size()
        assert all(s in sizes.values() for s in n_ev)        # each copy keeps its source's events
        # rows are ordered by new id and keep each cluster's original order
        assert e2.pid.is_monotonic_increasing
        assert all(g.t.is_monotonic_increasing for _, g in e2.groupby("pid"))


def test_cluster_resampler_duplicate_draws_stay_contiguous():
    events = pd.DataFrame({"pid": [7, 7, 7], "t": [1, 2, 3]})
    out = cluster_resampler("pid")(events, np.random.default_rng(0))   # one id, drawn once
    assert out.t.tolist() == [1, 2, 3]
    two = pd.DataFrame({"pid": [1, 1, 2, 2], "t": [1, 2, 1, 2]})
    rng = np.random.default_rng(0)
    for _ in range(10):
        o = cluster_resampler("pid")(two, rng)
        assert [g.t.tolist() for _, g in o.groupby("pid")] == [[1, 2], [1, 2]]


def test_cluster_resampler_anchor_and_dtype_and_namedtuple():
    people = pd.DataFrame({"pid": [1, 2]})
    events = pd.DataFrame({"pid": [1, 2, 3, 4, 5]})            # ids 3-5 not in the population
    p2, _ = cluster_resampler("pid")((people, events), np.random.default_rng(1))
    assert len(p2) == 2
    with pytest.raises(TypeError):
        cluster_resampler("pid")((people, events.astype({"pid": str})), np.random.default_rng(1))
    NT = namedtuple("NT", "p e")
    out = cluster_resampler("pid")(NT(people, events), np.random.default_rng(1))
    assert isinstance(out, NT)


def test_row_resampler():
    df = pd.DataFrame({"x": range(50)})
    out = row_resampler()(df, np.random.default_rng(0))
    assert len(out) == 50 and set(out.x) <= set(range(50))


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


def test_bootstrap_failed_baseline_replicates_are_reported():
    forks = {"f": {"options": ["a", "b"], "description": ""}}
    calls = {"n": 0}

    def c(d, cfg):
        calls["n"] += 1
        if cfg["f"] == "a" and len(d) < 50 and calls["n"] > 2:
            raise NotEvaluable("small")
        return {"numerator": int(d.x.sum() % 7), "denominator": 10}

    def rs(d, rng):
        return d.iloc[: rng.integers(40, 61)]

    df = pd.DataFrame({"x": range(60)})
    res = run_forks(df, c, forks, bootstrap=30, resample=rs, seed=1)
    assert (res.delta_boot_valid < 30).all()
    assert "some bootstrap replicates failed" in res.iloc[1].note


def test_materiality_flags_use_uncertainty():
    df = TOY
    forks = {"drop_sub": FORKS["drop_sub"]}
    no_boot = to_markdown(run_forks(df, toy_compute, forks), forks, "t", materiality=0.001)
    assert "[point >= m, uncertainty not assessed]" in no_boot
    boot = to_markdown(run_forks(df, toy_compute, forks, bootstrap=50, resample=row_resampler(), seed=2),
                       forks, "t", materiality=0.001)
    assert "| drop_sub = True [material] |" in boot   # deterministic +2.2 pp shift


def test_mean_kind_grid_baseline_override_and_rank_markdown():
    forks = {"trim": {"options": [False, True], "description": ""},
             "scale": {"options": [1, 2], "description": ""}}
    x = [3, 5, 8, 1, 40, 2, 6]

    def c(d, cfg):
        v = sorted(x)[:-1] if cfg["trim"] else x
        v = [i * cfg["scale"] for i in v]
        m = sum(v) / len(v)
        sd = (sum((i - m) ** 2 for i in v) / (len(v) - 1)) ** 0.5
        return {"value": m, "n": len(v), "sd": sd}

    res = run_forks(None, c, forks, kind="mean", grid=["trim", "scale"], baseline={"scale": 2})
    assert res.iloc[0].estimate == pytest.approx(2 * sum(x) / 7)
    assert (res.fork == "grid").sum() == 4
    md = rank_markdown(res)
    assert "| scale | 1 |" in md and "nan" not in md


def test_ratio_kind_has_no_analytic_ci():
    res = run_forks(None, lambda d, cfg: {"numerator": 120.0 * cfg["f"], "denominator": 10},
                    {"f": {"options": [1, 2], "description": ""}}, kind="ratio")
    assert math.isnan(res.iloc[0].ci_low)
    assert res.iloc[1].delta_abs == pytest.approx(12.0)


def test_statistic_kind_bootstrap_only():
    df = pd.DataFrame({"x": [1, 2, 3, 4, 100]})
    forks = {"agg": {"options": ["median", "trimmed"], "description": ""}}

    def c(d, cfg):
        v = d.x.median() if cfg["agg"] == "median" else d.x.sort_values().iloc[1:-1].mean()
        return {"value": float(v)}

    res = run_forks(df, c, forks, kind="statistic")
    assert math.isnan(res.iloc[0].ci_low)
    res_b = run_forks(df, c, forks, kind="statistic", bootstrap=30, resample=row_resampler(), seed=0)
    assert res_b.iloc[0].ci_low <= res_b.iloc[0].ci_high


def test_materiality_flag_survives_float_error():
    forks = {"f": {"options": [10, 11], "description": ""}}
    res = run_forks(None, lambda d, cfg: {"numerator": cfg["f"], "denominator": 100}, forks)
    assert "f = 11 [point >= m, uncertainty not assessed]" in to_markdown(res, forks, "t", materiality=0.01)


def test_statistic_kind_has_no_relative_change():
    res = run_forks(None, lambda d, cfg: {"value": 0.01 * cfg["f"]},
                    {"f": {"options": [1, -5], "description": ""}}, kind="statistic")
    assert math.isnan(res.iloc[1].delta_rel)


def test_ranking_pattern_with_patient_resampling_keeps_unit_labels():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"pid": np.arange(600), "hosp": np.repeat(list("ABCDEF"), 100),
                       "y": rng.random(600) < np.repeat([.1, .15, .2, .25, .3, .35], 100),
                       "w": rng.random(600) < .5})
    forks = {"drop_w": {"options": [False, True], "description": ""}}
    base_cfg = {"drop_w": False}

    def rates(d, cfg):
        x = d[~d.w] if cfg["drop_w"] else d
        return x.groupby("hosp").y.mean()

    def c(d, cfg):
        return {"value": float(rates(d, cfg).rank().corr(rates(d, base_cfg).rank()))}

    res = run_forks(df, c, forks, kind="statistic", bootstrap=40, resample=cluster_resampler("pid"), seed=1)
    assert res.iloc[0].estimate == pytest.approx(1.0)
    assert res.iloc[0].ci_low == pytest.approx(1.0) and res.iloc[0].ci_high == pytest.approx(1.0)  # every replicate


@pytest.mark.parametrize("d, lo, hi, cls", [
    (-1.48, -2.54, -0.17, "indeterminate"),   # CI compatible with a 0.17 change
    (0.9, 0.2, 1.8, "indeterminate"),         # point below m, CI reaching past m: not dropped
    (2.0, 1.2, 2.8, "material"),
    (-2.0, -2.8, -1.0, "material"),
    (0.1, -0.5, 0.7, "negligible"),
    (0.0, -1.0, 0.5, "indeterminate"),        # touching -m is not inside
    (-1.0, 0.0, 0.0, "indeterminate (point outside bootstrap CI)"),   # degenerate CI of a median
    (0.54, 0.56, 0.75, "negligible (point outside bootstrap CI)"),     # inflated |shift|, all below m
    (1.6, 1.7, 2.1, "material (point outside bootstrap CI)"),         # percentile and basic CI beyond m
    (1.05, 1.4, 1.8, "indeterminate (point outside bootstrap CI)"),   # basic CI 0.3-0.7: classes disagree
    (0.9, 0.2, 0.4, "indeterminate (point outside bootstrap CI)"),    # basic CI 1.4-1.6: classes disagree
    (0.8, 0.9, 1.3, "indeterminate (point outside bootstrap CI)"),    # span crosses m
])
def test_classify_by_ci_relative_to_materiality(d, lo, hi, cls):
    assert classify(d, lo, hi, 1.0) == cls


def test_non_integer_rate_numerator_gets_no_poisson_ci():
    res = run_forks(None, lambda d, cfg: {"numerator": 0.4 * cfg["f"], "denominator": 100},
                    {"f": {"options": [1, 2], "description": ""}}, kind="rate")
    assert math.isnan(res.iloc[0].ci_low) and "non-integer" in res.iloc[0].note


def test_non_integer_proportion_numerator_and_bootstrap_note():
    forks = {"f": {"options": [1, 2], "description": ""}}
    res = run_forks(None, lambda d, cfg: {"numerator": 3.5, "denominator": 10 * cfg["f"]}, forks)
    assert math.isnan(res.iloc[0].ci_low) and "use bootstrap" in res.iloc[0].note
    df = pd.DataFrame({"x": range(20)})
    res_b = run_forks(df, lambda d, cfg: {"numerator": 3.5, "denominator": 10 * cfg["f"]}, forks,
                      bootstrap=10, resample=row_resampler(), seed=0)
    assert "bootstrap CI shown" in res_b.iloc[0].note and "use bootstrap" not in res_b.iloc[0].note


def test_nan_numerator_in_a_scenario_does_not_crash():
    forks = {"f": {"options": [1, 2], "description": ""}}
    for kind in ("proportion", "rate"):
        res = run_forks(None, lambda d, cfg: {"numerator": 3 if cfg["f"] == 1 else float("nan"),
                                              "denominator": 10}, forks, kind=kind)
        assert math.isnan(res.iloc[1].estimate)


def test_cluster_resampler_rejects_missing_ids():
    with pytest.raises(ValueError, match="missing"):
        cluster_resampler("pid")(pd.DataFrame({"pid": [1.0, float("nan")]}), np.random.default_rng(0))


def test_few_clusters_bootstrap_is_flagged_and_not_classified():
    df = pd.DataFrame({"pid": [7, 7, 7], "y": [1, 0, 1]})
    forks = {"f": {"options": [0, 1], "description": ""}}
    res = run_forks(df, lambda d, cfg: {"numerator": int(d.y.sum()) + cfg["f"], "denominator": 5}, forks,
                    bootstrap=20, resample=cluster_resampler("pid"), seed=0)
    assert res.attrs["few_clusters"] == 1
    md = to_markdown(res, forks, "t", materiality=0.01)
    assert "UNRELIABLE" in md and "| f = 1 [material]" not in md
    assert "40.00% to 40.00%" not in md   # zero-width CIs from one cluster are not shown


def test_km_and_aalen_johansen_hand_computed():
    t = [1, 2, 3, 4, 5]
    e = [1, 0, 1, 1, 0]
    # S(1)=4/5, S(3)=0.8*2/3, S(4)=0.5333*1/2
    assert km_at(0.5, t, e) == 1.0
    assert km_at(3, t, e) == pytest.approx(0.8 * 2 / 3)
    assert km_at(4, t, e) == pytest.approx(0.8 * 2 / 3 / 2)
    cause = [1, 0, 2, 1, 0]
    c1, c2 = aj_cif_at(5, t, cause, 1), aj_cif_at(5, t, cause, 2)
    assert c1 == pytest.approx(0.2 + (0.8 * 2 / 3) * 0.5)
    assert c2 == pytest.approx(0.8 / 3)
    assert c1 + c2 == pytest.approx(1 - km_at(5, t, [c != 0 for c in cause]))


def test_km_ties_events_before_censoring_and_no_censoring_equals_proportion():
    # tie at t=2: one event and one censoring; the censored unit is at risk at t=2
    assert km_at(2, [1, 2, 2, 3], [0, 1, 0, 1]) == pytest.approx(1 - 1 / 3)
    rng = np.random.default_rng(0)
    t = rng.integers(1, 400, 300)
    assert km_at(365, t, np.ones(300)) == pytest.approx(np.mean(t > 365))


def test_identical_configs_computed_once_and_grid_baseline_not_classified():
    calls = []
    forks = {"a": {"options": [0, 1], "description": ""}, "b": {"options": [0, 1], "description": ""}}

    def c(d, cfg):
        calls.append(tuple(sorted(cfg.items())))
        return {"numerator": 10 + 5 * cfg["a"] + cfg["b"], "denominator": 100}

    res = run_forks(None, c, forks, grid=["a", "b"])
    assert len(calls) == len(set(calls)) == 4
    md = to_markdown(res, forks, "t", materiality=0.001)
    line = next(l for l in md.splitlines() if l.startswith("| grid: a=0, b=0"))
    assert "= baseline" in line and "[" not in line.split("|")[1]


def test_subset_reruns_selected_forks_only():
    forks = {"a": {"options": [0, 1], "description": ""}, "b": {"options": [0, 1], "description": ""}}
    res = run_forks(None, lambda d, cfg: {"numerator": 3 + cfg["a"] + cfg["b"], "denominator": 10}, forks,
                    subset=["b"])
    assert list(res.scenario) == ["BASELINE", "b = 1"]


def test_relative_change_for_bounded_statistic_and_scale_unit():
    forks = {"g": {"options": [60, 30], "description": ""}}
    res = run_forks(None, lambda d, cfg: {"value": 0.412 if cfg["g"] == 60 else 0.30}, forks,
                    kind="statistic", relative=True)
    assert res.iloc[1].delta_rel == pytest.approx(0.30 / 0.412 - 1)
    md = to_markdown(res, forks, "KM", scale=100, unit="%")
    assert "41.200%" in md and "Δ abs pp" in md


def test_median_with_degenerate_bootstrap_is_not_negligible():
    df = pd.DataFrame({"x": [0] * 5000 + [1] * 5001})
    forks = {"recode": {"options": [False, True], "description": ""}}

    def c(d, cfg):
        x = d.x.to_numpy().copy()
        if cfg["recode"]:
            x[np.argmax(x == 1)] = 0
        return {"value": float(np.median(x))}

    res = run_forks(df, c, forks, kind="statistic", bootstrap=50, resample=row_resampler(), seed=1)
    md = to_markdown(res, forks, "t", materiality=0.5)
    assert "[negligible]" not in md.split("## Results")[1].split("Materiality m")[0]


def test_cluster_count_reported_and_warned():
    df = pd.DataFrame({"pid": np.repeat(np.arange(30), 2), "y": np.tile([0, 1], 30)})
    forks = {"f": {"options": [0, 1], "description": ""}}
    res = run_forks(df, lambda d, cfg: {"numerator": int(d.y.sum()) + cfg["f"], "denominator": len(d)}, forks,
                    bootstrap=20, resample=cluster_resampler("pid"), seed=0)
    assert res.attrs["n_clusters"] == 30
    assert "30 clusters" in res.attrs["ci_method"] and "anti-conservative" in res.attrs["ci_method"]


def test_no_op_check_skipped_for_statistics():
    res = run_forks(None, lambda d, cfg: {"value": 1.0}, {"f": {"options": [0, 1], "description": ""}},
                    kind="statistic")
    assert "identical to baseline" not in res.iloc[1].note


def _km_loop(t, tt, ev):
    tt, ev = np.asarray(tt, float), np.asarray(ev, bool)
    s = 1.0
    for u in np.unique(tt[ev & (tt <= t)]):
        s *= 1 - np.sum((tt == u) & ev) / np.sum(tt >= u)
    return s


def _aj_loop(t, tt, cs, k):
    tt, cs = np.asarray(tt, float), np.asarray(cs)
    s, cif = 1.0, 0.0
    for u in np.unique(tt[(cs != 0) & (tt <= t)]):
        n = np.sum(tt >= u)
        cif += s * np.sum((tt == u) & (cs == k)) / n
        s *= 1 - np.sum((tt == u) & (cs != 0)) / n
    return cif


def test_vectorised_survival_matches_reference_loop():
    rng = np.random.default_rng(42)
    for _ in range(50):
        n = rng.integers(1, 60)
        tt = rng.integers(1, 30, n)
        cs = rng.choice([0, 1, 2], n)
        t = rng.integers(0, 35)
        assert km_at(t, tt, cs != 0) == pytest.approx(_km_loop(t, tt, cs != 0))
        for k in (1, 2):
            assert aj_cif_at(t, tt, cs, k) == pytest.approx(_aj_loop(t, tt, cs, k))


def test_survival_helpers_reject_missing_times():
    with pytest.raises(ValueError, match="missing follow-up"):
        km_at(10, [1, float("nan"), 3], [1, 0, 1])


def test_mixed_ratio_and_statistic_alternatives():
    forks = {"agg": {"options": ["pooled", "mean_of_groups"]}}

    def c(d, cfg):
        if cfg["agg"] == "pooled":
            return {"numerator": 30, "denominator": 100}
        return {"value": 0.25}

    res = run_forks(None, c, forks)
    row = res.iloc[1]
    assert row.estimate == 0.25 and row.delta_abs == pytest.approx(-0.05)
    assert math.isnan(row.ci_low) and "single statistic" in row.note
    assert math.isnan(row.delta_numerator)
