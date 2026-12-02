"""
fork_engine: generic definition-sensitivity engine for any metric.

You supply:
  1. data            any object your compute function understands (usually a DataFrame)
  2. compute(data, cfg) -> dict   the metric under one definition. Return one of:
        {"numerator": k, "denominator": n}                     kind="proportion"
        {"numerator": events, "denominator": person_time}      kind="rate"
        {"value": x, "n": n, "sd": s}                          kind="mean"   (n, sd optional)
     Any extra keys (e.g. "excluded_died": 12) are kept as diagnostic columns.
  3. forks           {name: {"options": [baseline, alt, ...], "description": str}}

The engine runs the baseline, flips one fork at a time (OFAT) through every
non-baseline option, optionally runs a full grid over a few interacting forks,
and returns a DataFrame plus a Markdown report with deltas vs baseline.

Pure Python + pandas. No scipy needed.

Caveat: CIs are naive (independent units). If units are clustered (several
events per person, several people per site), use cluster-robust or bootstrap
inference for any formal claim.
"""
from __future__ import annotations

import itertools
import math
from typing import Callable

import pandas as pd

Z = 1.959963984540054


def wilson_ci(k: float, n: float):
    if not n:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return (c - h, c + h)


def poisson_rate_ci(k: float, t: float):
    """Approximate CI for events/person-time (log scale, k>0)."""
    if not t or k <= 0:
        return (0.0 if t else math.nan, (3.689 / t) if t else math.nan)  # rule-of-three-like upper bound
    r = k / t
    se = 1 / math.sqrt(k)
    return (r * math.exp(-Z * se), r * math.exp(Z * se))


def _summarise(out: dict, kind: str):
    if kind in ("proportion", "rate"):
        k, n = out["numerator"], out["denominator"]
        v = k / n if n else math.nan
        lo, hi = wilson_ci(k, n) if kind == "proportion" else poisson_rate_ci(k, n)
    elif kind == "mean":
        v = out["value"]
        n, sd = out.get("n"), out.get("sd")
        if n and sd is not None and n > 1:
            se = sd / math.sqrt(n)
            lo, hi = v - Z * se, v + Z * se
        else:
            lo = hi = math.nan
    else:
        raise ValueError(f"unknown kind {kind}")
    return v, lo, hi


def run_forks(data, compute: Callable, forks: dict, baseline: dict | None = None,
              grid: list[str] | None = None, kind: str = "proportion") -> pd.DataFrame:
    base = {k: f["options"][0] for k, f in forks.items()}
    if baseline:
        unknown = set(baseline) - set(forks)
        if unknown:
            raise KeyError(f"baseline has unknown forks: {unknown}")
        base.update(baseline)

    rows = []

    def one(label, fork, value, cfg):
        out = compute(data, cfg)
        v, lo, hi = _summarise(out, kind)
        row = {"scenario": label, "fork": fork, "option": value, "estimate": v, "ci_low": lo, "ci_high": hi}
        row.update(out)
        rows.append(row)

    one("BASELINE", "", "", base)
    for name, f in forks.items():
        for opt in f["options"]:
            if opt == base[name]:
                continue
            cfg = dict(base, **{name: opt})
            one(f"{name} = {opt}", name, opt, cfg)
    if grid:
        for combo in itertools.product(*[forks[g]["options"] for g in grid]):
            cfg = dict(base, **dict(zip(grid, combo)))
            one("grid: " + ", ".join(f"{g}={c}" for g, c in zip(grid, combo)), "grid", "", cfg)

    res = pd.DataFrame(rows)
    b = res.iloc[0]
    res["delta_abs"] = res["estimate"] - b["estimate"]
    res["delta_rel"] = res["estimate"] / b["estimate"] - 1 if b["estimate"] else math.nan
    for c in ("numerator", "denominator"):
        if c in res:
            res[f"delta_{c}"] = res[c] - b[c]
    res.attrs["baseline"] = base
    res.attrs["kind"] = kind
    return res


def _fmt(x, kind, scale):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return ""
    if kind == "proportion":
        return f"{100 * x:.2f}%"
    return f"{x * scale:.3f}"


def to_markdown(res: pd.DataFrame, forks: dict, title: str, rate_scale: float = 1.0,
                rate_unit: str = "", materiality: float | None = None) -> str:
    """Markdown report. materiality: |delta_abs| (in estimate units) above which a fork is flagged."""
    kind = res.attrs.get("kind", "proportion")
    base = res.attrs.get("baseline", {})
    unit = " pp" if kind == "proportion" else (f" {rate_unit}" if rate_unit else "")
    dscale = 100 if kind == "proportion" else rate_scale
    L = [f"# {title}", "", "## Baseline definition", ""]
    L += [f"- **{k}** = `{base.get(k)}`: {f['description']}" for k, f in forks.items()]
    has_nd = "numerator" in res
    head = "| Scenario | Estimate | 95% CI (naive) |" + (" Num | Den | Δ num | Δ den |" if has_nd else "") + f" Δ abs{unit} | Δ rel |"
    L += ["", "## Results", "", head, "|" + "---|" * (head.count("|") - 1)]
    for _, r in res.iterrows():
        flag = " ⚠" if materiality is not None and r.scenario != "BASELINE" and abs(r.delta_abs) >= materiality else ""
        cells = [f"{r.scenario}{flag}", _fmt(r.estimate, kind, rate_scale),
                 f"{_fmt(r.ci_low, kind, rate_scale)}–{_fmt(r.ci_high, kind, rate_scale)}"]
        if has_nd:
            cells += [f"{r.numerator:g}", f"{r.denominator:g}", f"{r.delta_numerator:+g}", f"{r.delta_denominator:+g}"]
        cells += [f"{dscale * r.delta_abs:+.2f}", f"{100 * r.delta_rel:+.1f}%"]
        L.append("| " + " | ".join(cells) + " |")
    if materiality is not None:
        L += ["", f"⚠ = change of at least {dscale * materiality:g}{unit} vs baseline."]
    extra = [c for c in res.columns if c not in {
        "scenario", "fork", "option", "estimate", "ci_low", "ci_high", "numerator", "denominator",
        "value", "n", "sd", "delta_abs", "delta_rel", "delta_numerator", "delta_denominator"}]
    if extra:
        L += ["", "## Diagnostics", "", "| Scenario | " + " | ".join(extra) + " |", "|" + "---|" * (len(extra) + 1)]
        for _, r in res.iterrows():
            L.append(f"| {r.scenario} | " + " | ".join(str(r[c]) for c in extra) + " |")
    return "\n".join(L)


def rank_forks(res: pd.DataFrame) -> pd.DataFrame:
    """Largest absolute change per fork (OFAT rows only), sorted."""
    ofat = res[(res.fork != "") & (res.fork != "grid")]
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
    L = ["## Forks ranked by largest change", "", f"| Fork | Worst-case option | Estimate | Δ abs{(' (' + unit + ')') if unit else ''} | Δ rel |", "|---|---|---|---|---|"]
    for _, x in r.iterrows():
        L.append(f"| {x.fork} | {x.option} | {x.estimate * scale:.2f} | {x.delta_abs * scale:+.2f} | {100 * x.delta_rel:+.1f}% |")
    return "\n".join(L)
