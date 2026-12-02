import os

import numpy as np
import pandas as pd
import pytest

from fork_engine import (_rtl, decision_report, decision_tree, forest_plot, ranked_decisions, report_bundle,
                         row_resampler, run_forks, tree_markdown, tree_plot)

DF = pd.DataFrame({"x": np.arange(400)})

FORKS = {
    "a": {"options": [0, 1], "question": {"en": "Count A?", "he": "לספור A?"},
          "labels": {"en": {0: "no", 1: "yes"}, "he": {0: "לא", 1: "כן"}}},
    "b": {"options": [0, 1], "question": "Count B?", "labels": {0: "no", 1: "yes"}},
    "c": {"options": [0, 1], "question": "Count C?"},
}


def compute(d, cfg):
    # a: -3 pp (clear), c: +0.2 pp (small); b matters only when a == 0 (interaction)
    n = len(d)
    k = 0.20 * n - 0.03 * n * cfg["a"] + 0.002 * n * cfg["c"] + (0.04 * n * cfg["b"] if cfg["a"] == 0 else 0)
    return {"numerator": round(k), "denominator": n}


@pytest.fixture(scope="module")
def res():
    return run_forks(DF, compute, FORKS, bootstrap=30, resample=row_resampler(), seed=0)


def test_ranked_material_negative_above_small_positive(res):
    rk = ranked_decisions(res, FORKS, 0.01)
    assert list(rk.fork) == ["b", "a", "c"]          # +4 material, -3 material, +0.2 negligible
    assert list(rk.group) == ["material", "material", "negligible"]


def test_tree_picks_most_compact_order_and_marks_baseline(res):
    tree = decision_tree(DF, compute, FORKS, res, 0.01, max_forks=2, fill=False)
    assert tree["forks"] == ["a", "b"]           # a first: b then collapses under a = 1 (3 leaves, not 4)
    md = tree_markdown(tree, FORKS)
    assert md.count("- **") == 3 and "← baseline" in md and "not relevant on this path" in md


def test_tree_detects_interaction_when_a_first():
    forks = {"a": FORKS["a"], "b": FORKS["b"]}
    tree = decision_tree(DF, lambda d, cfg: compute(d, {"c": 0, **cfg}), forks,
                         run_forks(DF, lambda d, cfg: compute(d, {"c": 0, **cfg}), forks), None, max_forks=2)
    md = tree_markdown(tree, forks)
    assert md.count("**") >= 2 * 3   # three distinct leaves: b collapses under a = 1
    assert "not relevant on this path" in md


def test_fill_adds_small_decisions(res):
    tree = decision_tree(DF, compute, FORKS, res, 0.01, max_forks=3, fill=True)
    assert tree["added"] == ["c"]


def test_report_sections_en_and_he(res, tmp_path):
    en = decision_report(res, FORKS, "T", 0.01, lang="en", not_checkable=["window start"])
    for s in ("## Bottom line", "## Decisions that change the result", "## Decisions that do not change the result",
              "## Cannot be checked in these data", "Count A?"):
        assert s in en
    assert en.index("Count B?") < en.index("Count A?") < en.index("Count C?")
    he = decision_report(res, FORKS, "T", 0.01, lang="he")
    assert "## שורה תחתונה" in he and "לספור A?" in he and "כן" in he


def test_plots_and_bundle(res, tmp_path):
    pytest.importorskip("matplotlib")
    p = forest_plot(res, FORKS, str(tmp_path / "f.png"), 0.01)
    assert os.path.getsize(p) > 1000
    tree = decision_tree(DF, compute, FORKS, res, 0.01)
    assert os.path.getsize(tree_plot(tree, FORKS, str(tmp_path / "t.png"), lang="he", materiality=0.01)) > 1000
    paths = report_bundle(DF, compute, FORKS, res, str(tmp_path / "out"), "T", 0.01)
    assert set(paths) == {"report", "forest", "tree", "table"}
    assert "![](tree.png)" in open(paths["report"]).read()


def test_rtl_fallback_mirrors_brackets():
    v = _rtl("מטופלים (חזר) 12%")
    assert v.startswith("12%") and "(רזח)" in v
