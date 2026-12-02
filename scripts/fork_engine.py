"""
fork_engine: generic definition-sensitivity engine for any metric.

You supply:
  1. data            any object your compute function understands (usually a DataFrame,
                     or a tuple of DataFrames)
  2. compute(data, cfg) -> dict   the metric under one definition. Return one of:
        {"numerator": k, "denominator": n}                     kind="proportion"
        {"numerator": events, "denominator": person_time}      kind="rate"
        {"value": x, "n": n, "sd": s}                          kind="mean"   (n, sd optional)
     Optional keys:
        "unit": str   the unit of the estimate. If an option changes the unit (e.g. per
                      person-year -> per person), its delta vs baseline is not computed.
     Any other keys (e.g. "excluded_died": 12) are kept as diagnostic columns.
     Raise NotEvaluable("reason") when a configuration cannot be computed validly; the
     scenario is reported as not evaluable and the run continues.
  3. forks           {name: {"options": [baseline, alt, ...], "description": str}}

The engine runs the baseline, flips one fork at a time (OFAT) through every
non-baseline option, optionally runs a full grid over a few interacting forks,
and returns a DataFrame plus a Markdown report with deltas vs baseline.

Uncertainty:
  - Default CIs are analytic and assume independent units (Wilson for proportions,
    log-scale Poisson for rates, normal for means).
  - With bootstrap=B and a resample function (e.g. cluster_resampler("patient_id")),
    CIs are percentile cluster-bootstrap intervals, and deltas vs baseline get paired
    bootstrap CIs (every scenario is computed on the same resample).

Pure Python + numpy + pandas.
"""
from __future__ import annotations

import itertools
import math
from statistics import NormalDist
from typing import Callable

import numpy as np
import pandas as pd


class NotEvaluable(Exception):
    """Raise inside compute() when a configuration cannot be computed validly."""


def _z(level: float) -> float:
    return NormalDist().inv_cdf(0.5 + level / 2)


def wilson_ci(k: float, n: float, level: float = 0.95):
    if not n:
        return (math.nan, math.nan)
    z = _z(level)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(max(p * (1 - p) / n + z * z / (4 * n * n), 0.0)) / d
    return (max(c - h, 0.0), min(c + h, 1.0))


def poisson_rate_ci(k: float, t: float, level: float = 0.95):
    """Approximate CI for events / person-time. Log scale for k > 0; exact upper bound for k = 0."""
    if not t:
        return (math.nan, math.nan)
    if k <= 0:
        alpha = 1 - level
        return (0.0, -math.log(alpha / 2) / t)
    z = _z(level)
    r = k / t
    se = 1 / math.sqrt(k)
    return (r * math.exp(-z * se), r * math.exp(z * se))


def _estimate(out: dict, kind: str) -> float:
    if kind in ("proportion", "rate"):
        n = out["denominator"]
        return out["numerator"] / n if n else math.nan
    if kind == "mean":
        return out["value"]
    raise ValueError(f"unknown kind {kind}")


def _analytic_ci(out: dict, kind: str, level: float):
    if kind == "proportion":
        return wilson_ci(out["numerator"], out["denominator"], level)
    if kind == "rate":
        return poisson_rate_ci(out["numerator"], out["denominator"], level)
    n, sd = out.get("n"), out.get("sd")
    if n and sd is not None and n > 1:
        se = sd / math.sqrt(n)
        z = _z(level)
        return (out["value"] - z * se, out["value"] + z * se)
    return (math.nan, math.nan)


# --------------------------------------------------------------------------- resampling

def cluster_resampler(id_col: str) -> Callable:
    """Return resample(data, rng) that resamples clusters (e.g. patients) with replacement.

    Works on a DataFrame or on a tuple/list of DataFrames that all contain id_col (e.g.
    a person table and an event table). Each drawn cluster gets a new unique integer id,
    so a person drawn twice appears as two distinct people, as the bootstrap requires.
    """
    def resample(data, rng: np.random.Generator):
        tables = list(data) if isinstance(data, (tuple, list)) else [data]
        ids = pd.unique(pd.concat([t[id_col] for t in tables], ignore_index=True))
        drawn = rng.choice(ids, size=len(ids), replace=True)
        mapping = pd.DataFrame({id_col: drawn, "__new_id": np.arange(len(drawn))})
        out = []
        for t in tables:
            m = t.merge(mapping, on=id_col, how="inner", sort=False)
            m[id_col] = m.pop("__new_id")
            out.append(m.reset_index(drop=True))
        return type(data)(out) if isinstance(data, (tuple, list)) else out[0]
    return resample


# --------------------------------------------------------------------------- engine

def _scenarios(forks, base, grid):
    sc = [("BASELINE", "", "", dict(base))]
    for name, f in forks.items():
        for opt in f["options"]:
            if opt == base[name]:
                continue
            sc.append((f"{name} = {opt}", name, opt, dict(base, **{name: opt})))
    if grid:
        for combo in itertools.product(*[forks[g]["options"] for g in grid]):
            sc.append(("grid: " + ", ".join(f"{g}={c}" for g, c in zip(grid, combo)), "grid", "",
                       dict(base, **dict(zip(grid, combo)))))
    return sc


def run_forks(data, compute: Callable, forks: dict, baseline: dict | None = None,
              grid: list[str] | None = None, kind: str = "proportion",
              bootstrap: int = 0, resample: Callable | None = None, seed: int = 0,
              level: float = 0.95) -> pd.DataFrame:
    """Run baseline + one-fork-at-a-time (+ optional grid). See module docstring."""
    if kind not in ("proportion", "rate", "mean"):
        raise ValueError(f"unknown kind {kind}")
    base = {k: f["options"][0] for k, f in forks.items()}
    if baseline:
        unknown = set(baseline) - set(forks)
        if unknown:
            raise KeyError(f"baseline has unknown forks: {unknown}")
        bad = [k for k, v in baseline.items() if v not in forks[k]["options"]]
        if bad:
            raise ValueError(f"baseline value not among options for: {bad}")
        base.update(baseline)
    if grid:
        unknown = set(grid) - set(forks)
        if unknown:
            raise KeyError(f"grid has unknown forks: {unknown}")
    if bootstrap and resample is None:
        raise ValueError("bootstrap > 0 needs a resample function, e.g. cluster_resampler('patient_id')")

    scen = _scenarios(forks, base, grid)

    rows = []
    for label, fork, opt, cfg in scen:
        row = {"scenario": label, "fork": fork, "option": opt, "note": ""}
        try:
            out = compute(data, cfg)
        except NotEvaluable as e:
            row.update(estimate=math.nan, ci_low=math.nan, ci_high=math.nan, note=f"not evaluable: {e}")
            rows.append(row)
            continue
        est = _estimate(out, kind)
        lo, hi = _analytic_ci(out, kind, level)
        row.update(estimate=est, ci_low=lo, ci_high=hi)
        row.update(out)
        rows.append(row)
    res = pd.DataFrame(rows)

    base_row = res.iloc[0]
    if base_row["note"]:
        raise NotEvaluable(f"baseline definition is not evaluable: {base_row['note']}")
    base_unit = base_row.get("unit") if "unit" in res else None
    comparable = pd.Series(True, index=res.index)
    if "unit" in res:
        comparable = res["unit"].fillna(base_unit).eq(base_unit)
        res.loc[~comparable, "note"] = res.loc[~comparable].apply(
            lambda r: (r["note"] + "; " if r["note"] else "") + f"unit differs from baseline ({r['unit']}): not compared",
            axis=1)

    b = base_row["estimate"]
    res["delta_abs"] = (res["estimate"] - b).where(comparable)
    res["delta_rel"] = (res["estimate"] / b - 1).where(comparable) if b else math.nan
    for c in ("numerator", "denominator"):
        if c in res:
            res[f"delta_{c}"] = res[c] - base_row[c]
    if "delta_denominator" in res:
        res["delta_denominator"] = res["delta_denominator"].where(comparable)

    res.attrs["ci_method"] = "analytic (assumes independent units)"
    if bootstrap:
        rng = np.random.default_rng(seed)
        boot = np.full((bootstrap, len(scen)), np.nan)
        for i in range(bootstrap):
            d = resample(data, rng)
            for j, (_, _, _, cfg) in enumerate(scen):
                if res.at[j, "note"].startswith("not evaluable"):
                    continue
                try:
                    boot[i, j] = _estimate(compute(d, cfg), kind)
                except NotEvaluable:
                    pass
        a = (1 - level) / 2 * 100
        with np.errstate(all="ignore"):
            res["ci_low"] = np.nanpercentile(boot, a, axis=0)
            res["ci_high"] = np.nanpercentile(boot, 100 - a, axis=0)
            diff = boot - boot[:, [0]]
            res["delta_ci_low"] = pd.Series(np.nanpercentile(diff, a, axis=0)).where(comparable)
            res["delta_ci_high"] = pd.Series(np.nanpercentile(diff, 100 - a, axis=0)).where(comparable)
        res["boot_valid"] = np.sum(~np.isnan(boot), axis=0)
        res.attrs["ci_method"] = f"percentile bootstrap, {bootstrap} resamples (paired across scenarios)"

    res.attrs["baseline"] = base
    res.attrs["kind"] = kind
    res.attrs["level"] = level
    return res


# --------------------------------------------------------------------------- reporting

def _isnan(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def _fmt(x, kind, scale):
    if _isnan(x):
        return ""
    if kind == "proportion":
        return f"{100 * x:.2f}%"
    return f"{x * scale:.3f}"


_CORE = {"scenario", "fork", "option", "note", "estimate", "ci_low", "ci_high", "numerator",
         "denominator", "value", "n", "sd", "unit", "delta_abs", "delta_rel", "delta_numerator",
         "delta_denominator", "delta_ci_low", "delta_ci_high", "boot_valid"}


def to_markdown(res: pd.DataFrame, forks: dict, title: str, rate_scale: float = 1.0,
                rate_unit: str = "", materiality: float | None = None) -> str:
    """Markdown report. materiality: |delta_abs| (in estimate units) above which a scenario is flagged."""
    kind = res.attrs.get("kind", "proportion")
    base = res.attrs.get("baseline", {})
    level = res.attrs.get("level", 0.95)
    unit = " pp" if kind == "proportion" else (f" {rate_unit}" if rate_unit else "")
    dscale = 100 if kind == "proportion" else rate_scale
    L = [f"# {title}", "", "## Baseline definition", ""]
    L += [f"- **{k}** = `{base.get(k)}`: {f['description']}" for k, f in forks.items()]
    L += ["", f"CI method: {res.attrs.get('ci_method', 'analytic')}, level {level:.0%}."]
    has_nd = "numerator" in res
    has_dci = "delta_ci_low" in res
    head = f"| Scenario | Estimate | {level:.0%} CI |"
    if has_nd:
        head += " Num | Den | Δ num | Δ den |"
    head += f" Δ abs{unit} |" + (f" Δ {level:.0%} CI |" if has_dci else "") + " Δ rel | Note |"
    L += ["", "## Results", "", head, "|" + "---|" * (head.count("|") - 1)]
    for _, r in res.iterrows():
        flag = ""
        if materiality is not None and r.scenario != "BASELINE" and not _isnan(r.delta_abs) \
                and abs(r.delta_abs) >= materiality:
            flag = " ⚠"
        ci = "" if _isnan(r.ci_low) else f"{_fmt(r.ci_low, kind, rate_scale)} to {_fmt(r.ci_high, kind, rate_scale)}"
        cells = [f"{r.scenario}{flag}", _fmt(r.estimate, kind, rate_scale), ci]
        if has_nd:
            if _isnan(r.get("numerator")):
                cells += ["", "", "", ""]
            else:
                dd = "" if _isnan(r.delta_denominator) else f"{r.delta_denominator:+.6g}"
                cells += [f"{r.numerator:.6g}", f"{r.denominator:.6g}", f"{r.delta_numerator:+.6g}", dd]
        cells.append("" if _isnan(r.delta_abs) else f"{dscale * r.delta_abs:+.2f}")
        if has_dci:
            cells.append("" if _isnan(r.delta_ci_low) or r.scenario == "BASELINE"
                         else f"{dscale * r.delta_ci_low:+.2f} to {dscale * r.delta_ci_high:+.2f}")
        cells.append("" if _isnan(r.delta_rel) else f"{100 * r.delta_rel:+.1f}%")
        cells.append(r.note)
        L.append("| " + " | ".join(cells) + " |")
    if materiality is not None:
        L += ["", f"⚠ = change of at least {dscale * materiality:g}{unit} vs baseline."]
    extra = [c for c in res.columns if c not in _CORE]
    if extra:
        L += ["", "## Diagnostics", "", "| Scenario | " + " | ".join(extra) + " |", "|" + "---|" * (len(extra) + 1)]
        for _, r in res.iterrows():
            L.append(f"| {r.scenario} | " + " | ".join("" if _isnan(r[c]) else str(r[c]) for c in extra) + " |")
    return "\n".join(L)


def rank_forks(res: pd.DataFrame) -> pd.DataFrame:
    """Largest absolute change per fork (OFAT rows with a comparable delta only), sorted."""
    ofat = res[(res.fork != "") & (res.fork != "grid") & res.delta_abs.notna()]
    return (ofat.assign(abs_delta=ofat.delta_abs.abs())
                .sort_values("abs_delta", ascending=False)
                .groupby("fork", sort=False).head(1)[["fork", "option", "estimate", "delta_abs", "delta_rel"]]
                .reset_index(drop=True))


def rank_markdown(res: pd.DataFrame, scale: float | None = None, unit: str = "") -> str:
    """Markdown table of forks ranked by their largest absolute change (no extra dependencies)."""
    kind = res.attrs.get("kind", "proportion")
    if scale is None:
        scale = 100 if kind == "proportion" else 1
    unit = unit or ("pp" if kind == "proportion" else "")
    r = rank_forks(res)
    ulabel = f" ({unit})" if unit else ""
    L = ["## Forks ranked by largest change", "",
         f"| Fork | Option with largest change | Estimate | Δ abs{ulabel} | Δ rel |", "|---|---|---|---|---|"]
    for _, x in r.iterrows():
        L.append(f"| {x.fork} | {x.option} | {x.estimate * scale:.2f} | {x.delta_abs * scale:+.2f} | "
                 f"{100 * x.delta_rel:+.1f}% |")
    return "\n".join(L)
