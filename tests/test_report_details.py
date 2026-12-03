"""Report details: bottom line, recommended definitions, tree markers, robustness."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from fork_engine import (NotEvaluable, _rtl, decision_report, decision_tree, estimate_config,  # noqa: E402
                         report_bundle, row_resampler, run_forks, tree_markdown)

DF = pd.DataFrame({"x": range(400)})


def comp(d, cfg):
    k = 80 + 16 * cfg["a"] + 4 * cfg["b"] + 2 * cfg["c"] + 1 * cfg["d"]
    return {"numerator": k * len(d) / 400, "denominator": len(d)}


FORKS = {f: {"options": [0, 1], "question": f"Use {f.upper()}?", "labels": {0: "no", 1: "yes"},
             "dimension": dim} for f, dim in zip("abcd", ["grain", "event", "window", "eligibility"])}


def test_no_materiality_is_not_called_at_least_materiality():
    r = run_forks(DF, comp, FORKS)
    md = decision_report(r, FORKS, "T", None)
    assert "No materiality threshold set" in md and "point change at least the materiality" not in md
    assert "Changes compared without a materiality threshold" in md


def test_point_only_counted_in_bottom_line():
    r = run_forks(DF, comp, FORKS)
    md = decision_report(r, FORKS, "T", 0.01)
    assert "Possibly important, uncertainty not assessed**: 2" in md   # a (+4 pp) and b (+1 pp)


def test_recommended_definition_listed_with_departures_and_defaults():
    forks = {k: dict(v) for k, v in FORKS.items()}
    forks["d"]["recommend"] = {"p": {"option": 1, "why": "w"}}
    forks["a"]["recommend"] = {"p": {"option": 0, "why": "w"}}
    r = run_forks(DF, comp, forks)
    rec = {"p": estimate_config(DF, comp, {"a": 0, "b": 0, "c": 0, "d": 1})}
    md = decision_report(r, forks, "T", 0.01, purposes={"p": "P"}, recommended=rec)
    assert "differs from the reference in: Use D? yes" in md
    assert "no recommendation recorded, reference used for: Use B?; Use C?" in md


def test_tree_leaf_marks_path_only_when_recommendation_changes_off_tree_decisions():
    forks = {k: dict(v) for k, v in FORKS.items()}
    for f in forks:
        forks[f]["recommend"] = {"p": {"option": 1 if f in ("a", "d") else 0, "why": ""}}
    r = run_forks(DF, comp, forks)
    t = decision_tree(DF, comp, forks, r, 0.01, max_forks=1, fill=False, purposes={"p": "P"})
    assert t["forks"] == ["a"]
    rec = {"p": estimate_config(DF, comp, {"a": 1, "b": 0, "c": 0, "d": 1})}
    tm = tree_markdown(t, forks, purposes={"p": "P"}, recommended=rec)
    assert "Path recommended for P (plus recommended changes outside the tree: Use D? yes; recommended value: 24.2%)" in tm
    assert "Decisions not shown in the tree are at the reference" in tm


def test_few_clusters_hide_bottom_line_ci_and_level_label():
    small = pd.DataFrame({"x": range(10)})
    r = run_forks(small, comp, FORKS, bootstrap=30, resample=row_resampler(), level=0.9)
    md = decision_report(r, FORKS, "T", 0.01)
    assert "CI:" not in md.split("## Bottom line")[1].split("\n- **Decisions")[0]
    r2 = run_forks(DF, comp, FORKS, level=0.9)
    assert "90% CI" in decision_report(r2, FORKS, "T", 0.01)


def test_estimate_config_not_evaluable_and_failed_replicates():
    def bad(d, cfg):
        raise NotEvaluable("combo")
    info = {}
    e = estimate_config(DF, bad, {}, info=info)
    assert np.isnan(e[0]) and "combo" in info["note"]
    calls = {"n": 0}

    def flaky(d, cfg):
        calls["n"] += 1
        if calls["n"] > 1 and calls["n"] % 2:
            raise NotEvaluable("x")
        return {"numerator": 10, "denominator": 100}
    info = {}
    estimate_config(DF, flaky, {}, bootstrap=20, resample=row_resampler(), info=info)
    assert info["boot_valid"] < 20 and "failed" in info["note"]


def test_bundle_survives_uncomputable_recommendation(tmp_path):
    pytest.importorskip("matplotlib")
    forks = {k: dict(v) for k, v in FORKS.items()}
    forks["a"]["recommend"] = {"p": {"option": 1}}
    forks["b"]["recommend"] = {"p": {"option": 1}}

    def c2(d, cfg):
        if cfg["a"] and cfg["b"]:
            raise NotEvaluable("combination undefined")
        return comp(d, cfg)
    r = run_forks(DF, c2, forks)
    p = report_bundle(DF, c2, forks, r, str(tmp_path), "T", 0.01, purposes={"p": "P"})
    md = open(p["report"]).read()
    assert "could not be computed (combination undefined)" in md


def test_card_shows_not_evaluable_reason_not_different_quantity():
    forks = {"a": {"options": [0, 1, 2], "rationale": {0: {"measures": "m"}}}}

    def c(d, cfg):
        if cfg["a"] == 2:
            raise NotEvaluable("no data")
        return {"numerator": 10 + 10 * cfg["a"], "denominator": 100}
    md = decision_report(run_forks(DF, c, forks), forks, "T", 0.01)
    assert "could not be computed: no data" in md


def test_bilingual_labels_per_option_and_fallback():
    forks = {"a": {"options": [0, 1], "labels": {0: {"en": "no", "he": "לא"}, 1: {"en": "yes", "he": "כן"}}},
             "b": {"options": [0, 1], "labels": {"en": {0: "no", 1: "yes"}, "he": {0: "לא"}}}}
    r = run_forks(DF, lambda d, c: {"numerator": 10 + 10 * c["a"] + 5 * c["b"], "denominator": 100}, forks)
    md = decision_report(r, forks, "T", 0.01, lang="he")
    assert "{'en'" not in md and "| כן | 20.0% |" in md
    assert "| yes | 15.0% |" in md                                          # missing he label -> English


def test_unknown_lang_and_status_raise_clearly(tmp_path):
    r = run_forks(DF, comp, FORKS)
    with pytest.raises(ValueError):
        decision_report(r, FORKS, "T", 0.01, lang="fr")
    with pytest.raises(ValueError, match="unknown status"):
        report_bundle(DF, comp, FORKS, r, str(tmp_path), "T", 0.01,
                      inventory=[{"dimension": "coverage", "status": "tested_approx"}])


def test_inventory_list_dimension_accepted():
    from fork_engine import check_inventory
    assert "coverage" not in check_inventory(FORKS, [{"dimension": ["coverage", "lookback"], "status": "not_tested"}])


def test_rtl_neutrals_follow_paragraph_direction(monkeypatch):
    import builtins
    import fork_engine
    monkeypatch.setattr(fork_engine, "_NATIVE_BIDI", [False])
    real = builtins.__import__

    def no_bidi(name, *a, **k):
        if name.startswith("bidi"):
            raise ImportError
        return real(name, *a, **k)
    builtins.__import__ = no_bidi
    try:
        assert _rtl("ב-2020") == "2020-ב"
        assert _rtl("לספור A? כן") == "ןכ ?A רופסל"
    finally:
        builtins.__import__ = real


def test_irrelevance_note_keeps_condition_when_paths_share_none(tmp_path):
    pytest.importorskip("matplotlib")
    from fork_engine import tree_plot
    forks = {f: {"options": [0, 1]} for f in "ABC"}

    def c(d, cfg):   # C matters only when exactly one of A, B is 1
        return {"numerator": 20 + 10 * cfg["A"] + 6 * cfg["B"] + (5 * cfg["C"] if cfg["A"] != cfg["B"] else 0),
                "denominator": 100}
    r = run_forks(None, c, forks)
    t = decision_tree(None, c, forks, r, 0.01)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    seen = []
    orig = plt.Figure.text

    def grab(self, x, y, s, *a, **k):
        seen.append(s)
        return orig(self, x, y, s, *a, **k)
    plt.Figure.text = grab
    try:
        tree_plot(t, forks, str(tmp_path / "t.png"))
    finally:
        plt.Figure.text = orig
    note = "\n".join(seen)
    line = [x for x in note.split("\n") if "C not relevant on this path" in x]
    assert line and " or " in line[0]


def test_different_unit_rows_not_shown_as_percent_in_full_table():
    from fork_engine import to_markdown
    forks = {"u": {"options": ["share", "dollars"]}}

    def c(d, cfg):
        if cfg["u"] == "dollars":
            return {"value": 20.39, "unit": "dollars"}
        return {"numerator": 30, "denominator": 100, "unit": "share"}
    r = run_forks(DF, c, forks)
    md = to_markdown(r, forks, "T")
    assert "20.39 dollars" in md and "2039" not in md
    rep = decision_report(r, forks, "T", 0.01)
    assert ("- **u** not decided (no recommendation recorded); reference used: share. Alternatives that measure a different quantity, not compared: "
            "dollars: 20.39 dollars (other decisions at the reference)") in rep


def test_estimate_config_non_integer_numerator_has_no_analytic_ci():
    info = {}
    e = estimate_config(DF, lambda d, c: {"numerator": 2.5, "denominator": 10}, {}, info=info)
    assert np.isnan(e[1]) and "non-integer" in info["note"]


def test_basis_certainty_and_hebrew_uncertainty_line():
    forks = {k: dict(v) for k, v in FORKS.items()}
    forks["a"]["recommend"] = {"p": {"option": 1, "why": "w", "basis": "assumption", "certainty": "low"}}
    r = run_forks(DF, comp, forks, bootstrap=20, resample=row_resampler())
    md = decision_report(r, forks, "T", 0.01, purposes={"p": "P"},
                         recommended={"p": estimate_config(DF, comp, {"a": 1, "b": 0, "c": 0, "d": 0})})
    assert "(basis: assumption; certainty: low)" in md and "recommended with low certainty: Use A?" in md
    he = decision_report(r, forks, "T", 0.01, lang="he")
    line = [x for x in he.splitlines() if x.startswith("- **אי ודאות**")][0]
    assert "resamples" not in line and "דגימות" in line
    assert "(basis not stated)" in md and "basis: basis" not in md


def test_decision_report_validates_status():
    forks = {**FORKS, "a": {**FORKS["a"], "status": "tested_approx"}}
    with pytest.raises(ValueError, match="unknown status"):
        decision_report(run_forks(DF, comp, FORKS), forks, "T", 0.01)


def test_untranslated_labels_are_reported():
    from fork_engine import _untranslated
    forks = {"a": {"options": [0, 1], "labels": {"en": {0: "no", 1: "yes"}, "he": {0: "לא"}}}}
    assert "a.labels[he][1]" in _untranslated(forks, {}, [], "he")


def test_bundle_uses_the_runs_uncertainty_method(tmp_path):
    pytest.importorskip("matplotlib")
    r = run_forks(DF, comp, FORKS)
    p = report_bundle(DF, comp, FORKS, r, str(tmp_path), "T", 0.01, bootstrap=50, resample=row_resampler())
    assert any("differs from the run" in w for w in p["warnings"])


def test_other_unit_format_from_unit_not_value():
    from fork_engine import _other_unit, _plain
    assert _other_unit(0.5, "dollars") == "0.5000 dollars"
    assert _other_unit(0.274, "% of patients") == "27.4% (% of patients)"
    assert _plain(32.8, False, 33.64) == "32.80"


def test_near_threshold_decimals_and_flag():
    from fork_engine import _near_nd
    assert _near_nd(0.000995, 0.000995, 0.001, True) == 4      # 0.0995 vs 0.1000 pp
    assert _near_nd(-0.0095, -0.0080, 0.01, True) == 2
    assert _near_nd(0.002, 0.003, 0.01, True) is None


def test_why_labelled_when_purposes_differ_or_reason_missing():
    forks = {"a": {"options": [0, 1], "question": "A?",
                   "recommend": {"p1": {"option": 1, "why": "Only p1 reason."}, "p2": {"option": 0}}}}
    r = run_forks(DF, lambda d, c: {"numerator": 100, "denominator": 400 + c["a"]}, forks)
    md = decision_report(r, forks, "T", 0.01, purposes={"p1": "P1", "p2": "P2"})
    assert "P1: Only p1 reason." in md


def test_near_threshold_for_a_per_1000_rate():
    from fork_engine import _TXT, _dci, _near_nd
    nd = _near_nd(-0.0001, 0.0004998, 0.0005, False, 1000, 0.0002)
    out = _dci(0.0002, -0.0001, 0.0004998, 1000, False, _TXT["en"], nd=nd)
    assert "+0.5000" not in out and "+0.4998" in out


def test_ci_never_prints_as_zero_width_and_note_in_bottom_line():
    from fork_engine import _TXT, _dci
    out = _dci(-0.0019, -0.0020, -0.0018, 1, True, _TXT["en"], nd=1)
    assert out == "-0.19 pp (-0.20 pp to -0.18 pp)"
    forks = {k: dict(v) for k, v in FORKS.items()}
    forks["a"]["recommend"] = {"p": {"option": 0, "why": "w", "note": "Sensitivity not examined."}}
    r = run_forks(DF, comp, forks)
    md = decision_report(r, forks, "T", 0.01, purposes={"p": "P"},
                         recommended={"p": estimate_config(DF, comp, {"a": 0, "b": 0, "c": 0, "d": 0})})
    assert "  - Sensitivity not examined." in md


def test_equal_bound_not_padded_and_note_translation_checked():
    from fork_engine import _TXT, _dci, _untranslated
    assert _dci(0.03, 0.03, 0.045, 1, True, _TXT["en"]) == "+3.0 pp (+3.0 pp to +4.5 pp)"
    forks = {"a": {"options": [0, 1], "question": {"en": "A?", "he": "א?"},
                   "recommend": {"p": {"option": 0, "why": {"en": "w", "he": "ו"}, "note": "English only note"}}}}
    assert "a.recommend[p].note" in _untranslated(forks, {"p": {"en": "P", "he": "פ"}}, None, "he")


def test_bound_rounding_to_zero_keeps_its_sign_and_approx_not_doubled():
    from fork_engine import _TXT, _dci, _mark_approx
    assert _dci(-0.0002, -0.0004, 0.00003, 1, True, _TXT["en"]) == "-0.020 pp (-0.040 pp to +0.003 pp)"
    f = {"x": {"status": "approximated"}}
    assert not _mark_approx(f, "x", "unplanned only (approximate)", _TXT["en"])
    assert _mark_approx(f, "x", "no", _TXT["en"])


def test_rtl_is_identity_when_matplotlib_handles_bidi(monkeypatch):
    import fork_engine
    monkeypatch.setattr(fork_engine, "_NATIVE_BIDI", [True])
    assert _rtl("שלום (עולם) 2016") == "שלום (עולם) 2016"
