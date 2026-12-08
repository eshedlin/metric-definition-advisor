"""Comparison helpers: shift between units, ranking change, placebo noise floor, report section."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from fork_engine import (cluster_resampler, placebo_floor, rank_change, rank_table, report_bundle,  # noqa: E402
                         run_forks, unit_shift)


def test_unit_shift_zero_for_equal_shift_and_uses_common_units():
    a = pd.Series({"A": 0.1, "B": -0.1, "C": 0.0})
    assert unit_shift(a, a + 0.0) == 0
    b = pd.Series({"A": 0.3, "B": -0.1, "D": 9.0})
    assert unit_shift(a, b) == pytest.approx(0.1)        # (0.2 + 0) / 2, D and C ignored


def test_rank_change_counts():
    ref = pd.Series(np.arange(8.0), index=list("abcdefgh"))
    same = rank_change(ref, ref * 2)
    assert same == {"n_units": 8, "spearman": pytest.approx(1.0), "quartile_moves": 0, "top_entries": 0,
                    "n_dropped": 0}
    rev = rank_change(ref, -ref)
    assert rev["spearman"] == pytest.approx(-1.0) and rev["quartile_moves"] == 8 and rev["top_entries"] == 2
    lower = rank_change(ref, -ref, higher_first=False)
    assert lower["top_entries"] == 2


def test_rank_change_nan_and_few_units():
    r = pd.Series({"a": 1.0, "b": 2.0, "c": np.nan, "d": 4.0, "e": 5.0, "f": 6.0})
    out = rank_change(r, r)
    assert out["quartile_moves"] == 0 and out["n_dropped"] == 1 and out["n_units"] == 5
    few = rank_change(r.iloc[:3], r.iloc[:3])
    assert np.isnan(few["spearman"]) and np.isnan(few["quartile_moves"])


def test_units_lost_and_unit_shift_ignore_missing():
    from fork_engine import units_lost
    ref = pd.Series({"A": 0.5, "B": -0.5})
    alt = pd.Series({"B": -0.5, "A": np.nan})
    assert unit_shift(ref, alt) == 0.0 and units_lost(ref, alt) == ["A"]


def _toy(seed=0, n=4000):
    rng = np.random.default_rng(seed)
    unit = rng.choice(list("ABCDEFGH"), n)
    same_day = rng.random(n) < np.where(np.isin(unit, list("ABCD")), 0.6, 0.1)
    p = np.where(same_day, 0.02, 0.3)
    return pd.DataFrame({"pid": np.arange(n), "unit": unit, "same_day": same_day, "y": rng.random(n) < p})


def _gaps(d, cfg):
    if cfg["same_day"] == "drop":
        d = d[~d.same_day]
    return d.groupby("unit").y.mean() - d.y.mean()


FORKS = {"same_day": {"options": ["keep", "drop"], "question": "Same-day?", "dimension": "population",
                      "recommend": {"cmp": {"option": "drop", "why": "w", "basis": "assumption",
                                            "certainty": "moderate"}}}}


def test_placebo_floor_is_below_a_real_differential_removal():
    d = _toy()
    k = int(d.same_day.sum())
    ref = lambda x: _gaps(x, {"same_day": "keep"})          # noqa: E731
    fl = placebo_floor(d, ref, k, reps=40, seed=1)
    real = unit_shift(_gaps(d, {"same_day": "keep"}), _gaps(d, {"same_day": "drop"}))
    assert fl["low"] <= fl["mean"] <= fl["high"] and fl["n_remove"] == k and fl["reps"] == 40
    assert real > 3 * fl["high"] and not fl["within_units"]
    # within units: the same per-unit counts as the decision; uneven thinning raises the floor
    per = d[d.same_day].groupby("unit").size()
    fw = placebo_floor(d, ref, per, reps=40, seed=1, unit_col="unit")
    assert fw["within_units"] and fw["n_remove"] == k and fw["mean"] > 2 * fl["mean"] and real > fw["high"]
    with pytest.raises(ValueError):
        placebo_floor(d, ref, 0)
    with pytest.raises(ValueError):
        placebo_floor(d, ref, per)                           # per-unit counts need unit_col


def test_rank_table_takes_top_under_either_definition():
    ref = pd.Series({"a": 5, "b": 4, "c": 3, "d": 1})
    alt = pd.Series({"a": 1, "b": 4, "c": 3, "d": 5})
    t = rank_table(ref, alt, top=1)
    assert list(t.unit) == ["d", "a"] and list(t.alt_rank) == [1, 4] and list(t.ref_rank) == [4, 1]
    assert list(rank_table(ref, alt.where(alt > 1), top=1).unit) == ["d", "b"]   # NaN unit left out, no crash


def test_rank_plot_keeps_units_that_left_the_top(tmp_path):
    pytest.importorskip("matplotlib")
    import matplotlib.pyplot as plt
    from fork_engine import rank_plot
    ref = pd.Series({"a": 5, "b": 4, "c": 3, "d": 1})
    alt = pd.Series({"a": 1, "b": 4, "c": 3, "d": 5})
    seen = []
    orig = plt.Axes.set_yticklabels
    plt.Axes.set_yticklabels = lambda self, labels, **k: seen.extend(labels) or orig(self, labels, **k)
    try:
        rank_plot(rank_table(ref, alt, top=1), str(tmp_path / "r.png"), top=1)
    finally:
        plt.Axes.set_yticklabels = orig
    assert set(seen) == {"a", "d"}


@pytest.mark.parametrize("lang", ["en", "he"])
def test_report_bundle_comparison_section_and_chart(tmp_path, lang):
    pytest.importorskip("matplotlib")
    d = _toy()

    def compute(x, cfg):
        return {"value": 100 * unit_shift(_gaps(x, {"same_day": "keep"}), _gaps(x, cfg))}

    res = run_forks(d, compute, FORKS, kind="statistic", bootstrap=20, resample=cluster_resampler("pid"), seed=1)
    cmp = {"per_unit": _gaps, "values": lambda x, cfg: _gaps(x, cfg) + x.y.mean(), "scale": 100,
           "floors": {"same_day": ("drop", d[d.same_day].groupby("unit").size())}, "unit_col": "unit",
           "reps": 20, "top": 5, "unit": "pp"}
    out = report_bundle(d, compute, FORKS, res, str(tmp_path / lang), "Toy", materiality=1.0, lang=lang,
                        purposes={"cmp": "Compare"}, materiality_note="toy", comparison=cmp)
    md = open(out["report"], encoding="utf-8").read()
    head = "What the recommended definition does to the comparison" if lang == "en" else "מה ההגדרה המומלצת עושה להשוואה"
    assert head in md and "ranks.png" in md and os.path.exists(out["ranks"])
    heads = [ln for ln in md.splitlines() if ln.startswith("## ")]
    assert heads[1].startswith("## " + head)                         # right after the bottom line
    row = [ln for ln in md.splitlines() if ln.startswith("| Same-day?")]
    assert row and "×" in row[0] and row[0].count(" pp") >= 4
    assert ("beyond chance" if lang == "en" else "מעבר למקרה") in row[0]
    assert "(Compare)" in md and not [w for w in out["warnings"] if w.startswith("comparison")]
    with pytest.raises(ValueError):
        report_bundle(d, compute, FORKS, res, str(tmp_path / "x"), "Toy", materiality=1.0,
                      purposes={"cmp": "Compare"}, comparison={"values": _gaps})


@pytest.mark.parametrize("d, lo, hi, cls", [
    (1.05, 1.4, 1.8, "indeterminate (point outside bootstrap CI)"),   # bias-reflected CI is negligible
    (0.9, 0.2, 0.4, "indeterminate (point outside bootstrap CI)"),    # bias-reflected CI is material
    (-0.5, 0.0, 0.0, "indeterminate (point outside bootstrap CI)"),   # degenerate CI: bootstrap failed
])
def test_classify_outside_ci_uses_both_intervals(d, lo, hi, cls):
    from fork_engine import classify
    assert classify(d, lo, hi, 1.0) == cls


def test_point_outside_ci_is_explained_in_report(tmp_path):
    forks = {"f": {"options": [0, 1], "question": "F?", "dimension": "population"}}
    res = run_forks(None, lambda d, cfg: {"value": 0.5 * cfg["f"]}, forks, kind="statistic")
    res["delta_ci_low"], res["delta_ci_high"] = [0.0, 0.6], [0.0, 0.8]
    res.attrs.update(bootstrap=100)
    from fork_engine import decision_report, ranked_decisions
    assert ranked_decisions(res, forks, 1.0).group.iloc[0] == "negligible"
    md = decision_report(res, forks, "T", 1.0)
    assert "outside its own bootstrap CI" in md


def test_comparison_section_lines():
    from fork_engine import comparison_section
    const = rank_change(pd.Series(np.zeros(6), index=list("abcdef")), pd.Series(np.arange(6.0), index=list("abcdef")))
    assert "values are all equal" in comparison_section(const)
    st = {"n_units": 5, "spearman": 0.9, "quartile_moves": 1, "top_entries": 1, "n_dropped": 2}
    md = comparison_section(st, lost=["x"])
    assert "1 other units" in md and "1 units have a value under the reference" in md
    assert "too few" in comparison_section({"n_units": 3, "spearman": np.nan, "quartile_moves": np.nan,
                                            "top_entries": np.nan, "n_dropped": 0})


def test_warns_on_recommendation_without_basis_or_certainty(tmp_path):
    pytest.importorskip("matplotlib")
    forks = {"f": {"options": [0, 1], "question": "F?", "dimension": "population",
                   "recommend": {"p": {"option": 1, "why": "w"}}}}
    res = run_forks(None, lambda d, cfg: {"value": 0.5 * cfg["f"]}, forks, kind="statistic")
    out = report_bundle(None, lambda d, cfg: {"value": 0.5 * cfg["f"]}, forks, res, str(tmp_path), "T",
                        materiality=1.0, purposes={"p": "P"}, materiality_note="n")
    assert any("without basis or certainty: f" in w for w in out["warnings"])


def test_rtl_markdown_wraps_once():
    from fork_engine import rtl_markdown
    out = rtl_markdown("# כותרת\n\n| א | ב |\n|---|---|\n| 1 | 2 |\n")
    assert out.startswith('<div dir="rtl">\n\n# כותרת') and out.endswith("\n\n</div>")
    assert rtl_markdown(out) == out
