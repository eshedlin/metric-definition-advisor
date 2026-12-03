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
    assert md.count("- **") == 3 and "reference" in md and "not relevant on this path" in md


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
    assert set(paths) == {"report", "forest", "tree", "table", "warnings"}
    assert any("materiality_note" in w for w in paths["warnings"])
    assert "![](tree.png)" in open(paths["report"]).read()


def test_rtl_fallback_mirrors_brackets(monkeypatch):
    import fork_engine
    monkeypatch.setattr(fork_engine, "_NATIVE_BIDI", [False])
    v = _rtl("מטופלים (חזר) 12%")
    assert v.startswith("12%") and "(רזח)" in v


def test_rationale_cards_and_recommended_paths(tmp_path):
    forks = {k: dict(v) for k, v in FORKS.items()}
    forks["b"]["rationale"] = {0: {"measures": "M0", "use_when": "W0", "cost": "C0"},
                               1: {"measures": "M1", "use_when": "W1", "cost": "C1"}}
    forks["b"]["recommend"] = {"p1": {"option": 1, "why": "because one"}, "p2": {"option": 0, "why": "because two"}}
    forks["b"]["convention"] = "Standard says 1 (Someone, 2020)."
    r = run_forks(DF, compute, forks)
    purposes = {"p1": "purpose one", "p2": "purpose two"}
    tree = decision_tree(DF, compute, forks, r, 0.01, max_forks=2, purposes=purposes)
    md = decision_report(r, forks, "T", 0.01, purposes=purposes,
                         recommended={"p1": (0.24, np.nan, np.nan, None), "p2": (0.2, np.nan, np.nan, None)},
                         tree=tree, references=["Someone, A. (2020). Title. Journal."])
    assert "Recommended for purpose one**: 24.0%" in md
    assert "Reference definition" in md and "not a recommendation" in md
    assert "| yes | M1 | W1 | C1 |" in md and "because two" in md and "Someone, 2020" in md
    assert "## References" in md
    tm = tree_markdown(tree, forks, purposes=purposes)
    assert "Recommended for purpose one" in tm and "Recommended for purpose two" in tm
    assert os.path.getsize(tree_plot(tree, forks, str(tmp_path / "t.png"))) > 1000


def test_missing_rationale_is_flagged():
    r = run_forks(DF, compute, FORKS)
    md = decision_report(r, FORKS, "T", 0.01)
    assert "Missing: no rationale recorded" in md


def test_tree_leaves_in_decision_order_not_value_order():
    forks = {"a": {"options": [0, 1]}, "b": {"options": [0, 1]}}
    f = lambda d, cfg: {"numerator": 10 + 50 * cfg["a"] - 5 * cfg["b"], "denominator": 100}
    r = run_forks(None, f, forks)
    t = decision_tree(None, f, forks, r, 0.01, max_forks=2)
    vals = [lf[0] for lf in __import__("fork_engine")._leaves(t["root"])]
    assert vals == pytest.approx([0.10, 0.05, 0.60, 0.55])             # option order, not sorted by value
    assert vals[0] == pytest.approx(0.10)                               # reference path first


def test_inventory_section_and_missing_dimensions():
    from fork_engine import DIMENSIONS, CROSS_CUTTING, check_inventory
    forks = {"a": {**FORKS["a"], "dimension": "grain"},
             "b": {**FORKS["b"], "dimension": "event", "status": "approximated", "status_note": "only in-file"},
             "c": {**FORKS["c"], "dimension": "eligibility"}}
    inv = [{"dimension": "coverage", "question": "Outside the network?", "status": "not_evaluable",
            "reason": "no linkage", "direction": "down"},
           {"dimension": "outliers", "question": "Outliers", "status": "not_relevant", "reason": "binary"}]
    missing = check_inventory(forks, inv)
    assert "grain" not in missing and "coverage" not in missing and "time_zero" in missing
    assert len(missing) == len(DIMENSIONS) + len(CROSS_CUTTING) - 5
    r = run_forks(DF, compute, forks)
    md = decision_report(r, forks, "T", 0.01, inventory=inv)
    assert "## Which decisions were considered" in md
    assert "| 1. Unit / grain | Count A? | tested |" in md
    assert "tested approximately | only in-file" in md
    assert "**Outside the network?**: no linkage; down" in md            # listed under cannot be checked
    assert "No decision was considered for this dimension" in md          # time zero etc. flagged
    full = [{"dimension": d, "question": d, "status": "not_relevant"} for d in missing]
    assert check_inventory(forks, inv + full) == []
