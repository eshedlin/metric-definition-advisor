"""
fork_engine: generic definition-sensitivity engine for any metric.

You supply:
  1. data            any object your compute function understands (usually a DataFrame,
                     or a tuple of DataFrames)
  2. compute(data, cfg) -> dict   the metric under one definition. Return one of:
        {"numerator": k, "denominator": n}                     kind="proportion"
        {"numerator": events, "denominator": person_time}      kind="rate"
        {"numerator": total, "denominator": units}             kind="ratio"  (e.g. revenue per user)
        {"value": x, "n": n, "sd": s}                          kind="mean"   (n, sd optional)
        {"value": x}                                           kind="statistic" (any scalar)
     Optional keys:
        "unit": str   the unit of the estimate. If any option changes the unit, return
                      "unit" in EVERY scenario; scenarios whose unit differs from the
                      baseline are shown but not compared.
     Any other keys (e.g. "excluded_died": 12) are kept as diagnostic columns.
     Raise NotEvaluable("reason") when a configuration cannot be computed validly; the
     scenario is reported as not evaluable and the run continues.
  3. forks           {name: {"options": [baseline, alt, ...], "description": str}}

The engine runs the baseline, flips one fork at a time (OFAT) through every
non-baseline option, optionally runs a full grid over a few interacting forks,
and returns a DataFrame plus a Markdown report with deltas vs baseline.

Uncertainty:
  - Default CIs are analytic and assume independent units (Wilson for proportions,
    exact Poisson for rates, normal for means; none for ratios of totals).
  - With bootstrap=B and a resample function (cluster_resampler("patient_id") for
    clustered data, row_resampler() for independent rows),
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


def _poisson_cdf(k: int, mu: float) -> float:
    """P(X <= k) for X ~ Poisson(mu), summed in log space."""
    if mu <= 0:
        return 1.0
    term = math.exp(-mu)
    if term == 0.0:  # very large mu: use log terms
        logs = [-mu + i * math.log(mu) - math.lgamma(i + 1) for i in range(k + 1)]
        m = max(logs)
        return min(1.0, math.exp(m) * sum(math.exp(x - m) for x in logs))
    total = term
    for i in range(1, k + 1):
        term *= mu / i
        total += term
    return min(1.0, total)


def _bisect(f, lo, hi, it=200):
    for _ in range(it):
        mid = (lo + hi) / 2
        if f(mid):
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def poisson_count_ci(k: int, level: float = 0.95):
    """Exact (Garwood) CI for a Poisson count. Byar's approximation above k = 300."""
    a = (1 - level) / 2
    if k < 0:
        raise ValueError("negative count")
    if k > 300:
        z = _z(level)
        lo = k * (1 - 1 / (9 * k) - z / (3 * math.sqrt(k))) ** 3
        k1 = k + 1
        hi = k1 * (1 - 1 / (9 * k1) + z / (3 * math.sqrt(k1))) ** 3
        return (lo, hi)
    hi_bound = k + 20 + 10 * math.sqrt(k + 1)
    # upper: P(X <= k | mu) = a
    hi = _bisect(lambda mu: _poisson_cdf(k, mu) > a, 0.0, hi_bound)
    if k == 0:
        return (0.0, hi)
    # lower: P(X >= k | mu) = a  <=>  P(X <= k-1 | mu) = 1 - a
    lo = _bisect(lambda mu: _poisson_cdf(k - 1, mu) > 1 - a, 0.0, hi_bound)
    return (lo, hi)


def poisson_rate_ci(k: float, t: float, level: float = 0.95):
    """CI for events / person-time: exact Poisson limits for the count divided by t.

    Requires an integer count. Weighted or expected counts are not Poisson: the CI is
    returned as NaN and run_forks notes it (use the bootstrap).
    """
    if not t:
        return (math.nan, math.nan)
    if not math.isfinite(k) or abs(k - round(k)) > 1e-9:
        return (math.nan, math.nan)
    lo, hi = poisson_count_ci(int(round(k)), level)
    return (lo / t, hi / t)


def _estimate(out: dict, kind: str) -> float:
    if kind in ("proportion", "rate", "ratio"):
        n = out["denominator"]
        return out["numerator"] / n if n else math.nan
    if kind in ("mean", "statistic"):
        return out["value"]
    raise ValueError(f"unknown kind {kind}")


def _analytic_ci(out: dict, kind: str, level: float):
    if kind == "proportion":
        return wilson_ci(out["numerator"], out["denominator"], level)
    if kind == "rate":
        return poisson_rate_ci(out["numerator"], out["denominator"], level)
    if kind in ("ratio", "statistic"):
        return (math.nan, math.nan)  # no valid generic analytic CI: use the bootstrap
    n, sd = out.get("n"), out.get("sd")
    if n and sd is not None and n > 1:
        se = sd / math.sqrt(n)
        z = _z(level)
        return (out["value"] - z * se, out["value"] + z * se)
    return (math.nan, math.nan)


# --------------------------------------------------------------------------- survival helpers

def _surv_table(time, status):
    t = np.asarray(time, dtype=float)
    st = np.asarray(status)
    if np.isnan(t).any():
        raise ValueError(f"{int(np.isnan(t).sum())} missing follow-up times: decide how to handle them "
                         "explicitly (never drop them silently)")
    return t, st


def _risk_and_counts(tt, mask, t):
    """Unique event times <= t among `mask`, number at risk at each, and event counts."""
    srt = np.sort(tt)
    u, d = np.unique(tt[mask & (tt <= t)], return_counts=True)
    n = len(srt) - np.searchsorted(srt, u, side="left")
    return u, n, d


def km_at(t: float, time, event) -> float:
    """Kaplan-Meier survival S(t) (product-limit), vectorised.

    time: follow-up times; event: 1/True = event, 0/False = censored. At tied times
    events are counted before censorings (censored units are at risk at their own time).
    """
    tt, ev = _surv_table(time, event)
    _, n, d = _risk_and_counts(tt, ev.astype(bool), t)
    return float(np.prod(1 - d / n)) if len(n) else 1.0


def aj_cif_at(t: float, time, cause, k) -> float:
    """Aalen-Johansen cumulative incidence of cause k at time t, vectorised.

    cause: 0 = censored, any other value = the cause of the event (e.g. 1 = discontinued,
    2 = died). CIF_k(t) = sum over event times u <= t of S(u-) * d_k(u) / n(u), where S is
    the all-cause Kaplan-Meier survival.
    """
    tt, cs = _surv_table(time, cause)
    any_ev = cs != 0
    u, n, d_all = _risk_and_counts(tt, any_ev, t)
    if not len(u):
        return 0.0
    uk, dk_counts = np.unique(tt[(cs == k) & (tt <= t)], return_counts=True)
    d_k = np.zeros(len(u))
    d_k[np.searchsorted(u, uk)] = dk_counts
    s_prev = np.concatenate([[1.0], np.cumprod(1 - d_all / n)[:-1]])
    return float(np.sum(s_prev * d_k / n))


# --------------------------------------------------------------------------- resampling

def cluster_resampler(id_col: str, anchor_table: int = 0) -> Callable:
    """Return resample(data, rng) that resamples clusters (e.g. patients) with replacement.

    data: a DataFrame, or a tuple/list (or namedtuple) of DataFrames that all contain id_col
    (e.g. a person table and an event table). Cluster ids are drawn from the table at
    position `anchor_table` (the population table), so every replicate has the same
    number of clusters. Each drawn cluster gets a new unique integer id, so a person drawn
    twice appears as two distinct people. Output rows are ordered by new id, keeping each
    cluster's original row order.
    """
    def resample(data, rng: np.random.Generator):
        multi = isinstance(data, (tuple, list))
        tables = list(data) if multi else [data]
        dtypes = {str(t[id_col].dtype) for t in tables}
        if len(dtypes) > 1:
            raise TypeError(f"id column '{id_col}' has different dtypes across tables: {dtypes}")
        if any(t[id_col].isna().any() for t in tables):
            raise ValueError(f"id column '{id_col}' has missing values; drop or fix them before resampling")
        ids = pd.unique(tables[anchor_table][id_col])
        resample.n_clusters = len(ids)
        drawn = rng.choice(ids, size=len(ids), replace=True)
        mapping = pd.DataFrame({id_col: drawn, "__new_id": np.arange(len(drawn))})
        out = []
        for t in tables:
            t2 = t.assign(__row=np.arange(len(t)))
            m = t2.merge(mapping, on=id_col, how="inner", sort=False)
            m = m.sort_values(["__new_id", "__row"], kind="stable")
            m[id_col] = m.pop("__new_id")
            out.append(m.drop(columns="__row").reset_index(drop=True))
        if not multi:
            return out[0]
        if hasattr(data, "_fields"):  # namedtuple
            return type(data)(*out)
        return type(data)(out)
    return resample


def row_resampler() -> Callable:
    """Return resample(df, rng) that resamples rows of a DataFrame (independent units)."""
    def resample(df, rng: np.random.Generator):
        resample.n_clusters = len(df)
        idx = rng.integers(0, len(df), size=len(df))
        return df.iloc[np.sort(idx)].reset_index(drop=True)
    return resample


# --------------------------------------------------------------------------- engine

_RESERVED = {"scenario", "fork", "option", "note", "estimate", "ci_low", "ci_high", "delta_abs",
             "delta_rel", "delta_numerator", "delta_denominator", "delta_ci_low", "delta_ci_high",
             "boot_valid", "delta_boot_valid"}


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


def _validate_forks(forks):
    for name, f in forks.items():
        opts = f.get("options")
        if not opts:
            raise ValueError(f"fork '{name}' has no options")
        for a_i, a in enumerate(opts):
            for b in opts[a_i + 1:]:
                if a == b:
                    raise ValueError(f"fork '{name}' has options that compare equal: {a!r} and {b!r}")


def _add_note(res, mask, text):
    res.loc[mask, "note"] = res.loc[mask, "note"].apply(lambda n: f"{n}; {text}" if n else text)


MIN_CLUSTERS = 20   # below this: no classes
WARN_CLUSTERS = 50  # below this: classes reported with a warning


def run_forks(data, compute: Callable, forks: dict, baseline: dict | None = None,
              grid: list[str] | None = None, kind: str = "proportion",
              bootstrap: int = 0, resample: Callable | None = None, seed: int = 0,
              level: float = 0.95, progress: bool = False, subset: list[str] | None = None,
              relative: bool | None = None) -> pd.DataFrame:
    """Run baseline + one-fork-at-a-time (+ optional grid). See module docstring.

    kind: "proportion" (Wilson CI), "rate" (events / person-time, exact Poisson CI),
          "ratio" (ratio of totals, e.g. revenue per user: CI only via bootstrap),
          "mean" (normal CI from n and sd),
          "statistic" (any other scalar returned as "value": median, Kaplan-Meier survival,
          cumulative incidence, a between-group difference, a rank correlation; CI only via
          bootstrap).
    progress: print bootstrap progress and an estimated time remaining to stderr.
    subset: only run these forks one at a time (baseline always included); use it to
          re-run the forks near a materiality boundary with a larger B.
    relative: report Δ rel (default: yes, except kind="statistic"; set True for bounded
          statistics such as a survival probability, False for contrasts).
    Identical configurations (e.g. a grid cell equal to the baseline) are computed once
    and reused; grid cells equal to the baseline are labelled and not classified.
    With fewer than MIN_CLUSTERS resampled clusters the bootstrap is flagged as
    unreliable and no materiality class is assigned; below WARN_CLUSTERS the report warns
    that percentile CIs tend to under-cover. Scenarios identical to the baseline are flagged
    as possible unimplemented forks, except for kind="statistic" (a correct fork can leave a
    statistic such as a rank correlation exactly unchanged).
    """
    if kind not in ("proportion", "rate", "ratio", "mean", "statistic"):
        raise ValueError(f"unknown kind {kind}")
    _validate_forks(forks)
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
        raise ValueError("bootstrap > 0 needs a resample function: cluster_resampler(id) or row_resampler()")

    if subset:
        unknown = set(subset) - set(forks)
        if unknown:
            raise KeyError(f"subset has unknown forks: {unknown}")
    scen = _scenarios(forks, base, grid)
    if subset:
        scen = [sc for sc in scen if sc[1] in ("", "grid") or sc[1] in subset]

    def key(cfg):
        return tuple(sorted((k, repr(v)) for k, v in cfg.items()))

    cache = {}

    def run(d, cfg, store):
        kk = key(cfg)
        if kk not in store:
            try:
                store[kk] = ("ok", compute(d, cfg))
            except NotEvaluable as e:
                store[kk] = ("ne", e)
        return store[kk]

    rows = []
    for label, fork, opt, cfg in scen:
        row = {"scenario": label, "fork": fork, "option": opt, "note": ""}
        status, out = run(data, cfg, cache)
        if status == "ne":
            row.update(estimate=math.nan, ci_low=math.nan, ci_high=math.nan, note=f"not evaluable: {out}")
            rows.append(row)
            continue
        out = dict(out)
        clash = _RESERVED & set(out)
        if clash:
            raise ValueError(f"compute() returned reserved keys {sorted(clash)}; rename them")
        est = _estimate(out, kind)
        lo, hi = _analytic_ci(out, kind, level)
        row.update(estimate=est, ci_low=lo, ci_high=hi)
        num = out.get("numerator")
        if (kind in ("proportion", "rate") and num is not None and math.isfinite(num)
                and abs(num - round(num)) > 1e-9):
            row.update(ci_low=math.nan, ci_high=math.nan,
                       note="non-integer numerator: analytic CI not valid, use bootstrap")
        row.update(out)
        rows.append(row)
    res = pd.DataFrame(rows)

    base_row = res.iloc[0]
    if base_row["note"].startswith("not evaluable"):
        raise NotEvaluable(f"baseline definition is not evaluable: {base_row['note']}")
    b = base_row["estimate"]
    if _isnan(b):
        raise NotEvaluable("baseline estimate is undefined (e.g. zero denominator)")

    # units: either every evaluable scenario returns "unit", or none does
    comparable = pd.Series(True, index=res.index)
    evaluable = ~res["note"].str.startswith("not evaluable")
    if "unit" in res:
        has_unit = res["unit"].notna()
        if not has_unit[evaluable].all():
            raise ValueError('compute() returned "unit" for some scenarios but not others; '
                             'return "unit" in every scenario (including the baseline)')
        base_unit = base_row["unit"]
        comparable = res["unit"].eq(base_unit) | ~evaluable
        _add_note(res, ~comparable, "unit differs from baseline: not compared")

    res["delta_abs"] = (res["estimate"] - b).where(comparable)
    use_rel = (kind != "statistic") if relative is None else relative
    if not use_rel or not b:
        res["delta_rel"] = math.nan   # not meaningful for contrasts or a zero baseline
    else:
        res["delta_rel"] = (res["estimate"] / b - 1).where(comparable)
    for c in ("numerator", "denominator"):
        if c in res:
            res[f"delta_{c}"] = (res[c] - base_row[c]).where(comparable)

    # grid cells that are the baseline configuration
    base_key = key(base)
    is_base_cfg = pd.Series([key(sc[3]) == base_key for sc in scen], index=res.index)
    dup_base = is_base_cfg & (res["fork"] == "grid")
    _add_note(res, dup_base, "= baseline")

    # possible no-op forks: an OFAT scenario identical to the baseline
    keys = [c for c in ("numerator", "denominator", "value") if c in res]
    if keys:
        same = pd.Series(True, index=res.index)
        for c in keys:
            same &= res[c].eq(base_row[c])
        noop = same & (res["fork"] != "") & (res["fork"] != "grid") & (kind != "statistic")
        _add_note(res, noop, "identical to baseline: check the fork is implemented")

    res.attrs["ci_method"] = ("analytic (assumes independent units)" if kind not in ("ratio", "statistic")
                              else "none without bootstrap")
    if bootstrap:
        import sys
        import time
        rng = np.random.default_rng(seed)
        boot = np.full((bootstrap, len(scen)), np.nan)
        t0 = time.time()
        for i in range(bootstrap):
            if progress and i and (i % max(1, bootstrap // 10) == 0):
                el = time.time() - t0
                print(f"bootstrap {i}/{bootstrap}, ~{el / i * (bootstrap - i):.0f}s left", file=sys.stderr)
            d = resample(data, rng)
            store = {}
            for j, (_, _, _, cfg) in enumerate(scen):
                if not evaluable.iloc[j]:
                    continue
                status, out = run(d, cfg, store)
                if status == "ok":
                    boot[i, j] = _estimate(out, kind)
        a = (1 - level) / 2 * 100

        def pct(m, q):
            return np.array([np.nanpercentile(col, q) if np.isfinite(col).any() else np.nan for col in m.T])

        diff = boot - boot[:, [0]]
        res["ci_low"], res["ci_high"] = pct(boot, a), pct(boot, 100 - a)
        res["delta_ci_low"] = pd.Series(pct(diff, a)).where(comparable)
        res["delta_ci_high"] = pd.Series(pct(diff, 100 - a)).where(comparable)
        res["note"] = res["note"].str.replace("analytic CI not valid, use bootstrap",
                                              "bootstrap CI shown", regex=False)
        res["boot_valid"] = np.isfinite(boot).sum(axis=0)
        res["delta_boot_valid"] = np.isfinite(diff).sum(axis=0)
        short = evaluable & (res["delta_boot_valid"] < bootstrap)
        _add_note(res, short, "some bootstrap replicates failed: CI conditional on success")
        res.attrs["ci_method"] = f"percentile bootstrap, {bootstrap} resamples (paired across scenarios)"
        k = getattr(resample, "n_clusters", None)
        if k is not None:
            res.attrs["n_clusters"] = k
            res.attrs["ci_method"] += f"; {k} clusters"
            if k < MIN_CLUSTERS:
                res.attrs["few_clusters"] = k
                res.attrs["ci_method"] += "; UNRELIABLE with so few clusters: no classes assigned"
            elif k < WARN_CLUSTERS:
                res.attrs["ci_method"] += (f"; fewer than {WARN_CLUSTERS} clusters: percentile CIs tend to be "
                                           "too narrow, so classes are anti-conservative")

    res.attrs["baseline"] = base
    res.attrs["kind"] = kind
    res.attrs["level"] = level
    res.attrs["bootstrap"] = bootstrap
    res.attrs["is_base_cfg"] = is_base_cfg.tolist()
    return res


# --------------------------------------------------------------------------- reporting

def _isnan(x):
    if x is None:
        return True
    try:
        return bool(pd.isna(x))
    except (TypeError, ValueError):
        return False


def _fmt(x, kind, scale, unit=""):
    if _isnan(x):
        return ""
    if kind == "proportion":
        return f"{100 * x:.2f}%"
    suffix = "%" if unit == "%" else ""
    return f"{x * scale:.3f}{suffix}"


def _cell(v):
    if _isnan(v):
        return ""
    if isinstance(v, (float, np.floating)) and float(v).is_integer():
        return str(int(v))
    return str(v)


_CORE = {"scenario", "fork", "option", "note", "estimate", "ci_low", "ci_high", "numerator",
         "denominator", "value", "n", "sd", "unit", "delta_abs", "delta_rel", "delta_numerator",
         "delta_denominator", "delta_ci_low", "delta_ci_high", "boot_valid", "delta_boot_valid"}


def classify(delta_abs, ci_low, ci_high, materiality, has_ci=True):
    """Materiality class of one change; see to_markdown. Returns '' when not applicable."""
    if materiality is None or _isnan(delta_abs):
        return ""
    m = materiality * (1 - 1e-12)      # tolerance for floating-point error
    if not has_ci or _isnan(ci_low) or _isnan(ci_high):
        return "point >= m, uncertainty not assessed" if abs(delta_abs) >= m else ""
    tol = 1e-12 * max(1.0, abs(delta_abs))
    if delta_abs < ci_low - tol or delta_abs > ci_high + tol:
        # percentile CIs of non-smooth statistics (quantiles of discrete data, extremes)
        # can exclude the point estimate; no class can be trusted then
        return "indeterminate (point outside bootstrap CI)"
    if ci_low >= m or ci_high <= -m:
        return "material"
    if ci_low > -m and ci_high < m:
        return "negligible"
    return "indeterminate"


def to_markdown(res: pd.DataFrame, forks: dict, title: str, rate_scale: float = 1.0,
                rate_unit: str = "", materiality: float | None = None,
                scale: float | None = None, unit: str | None = None) -> str:
    """Markdown report.

    materiality m: smallest |change| (in estimate units) that matters for the decision.
    With a paired bootstrap CI of the change, each scenario is classified by where the
    CI sits relative to +-m:
      [material]       CI entirely beyond m (or beyond -m)
      [negligible]     CI entirely inside (-m, m)
      [indeterminate]  CI overlaps the threshold
    Without a bootstrap only the point change is known: [point >= m, uncertainty not assessed].
    scale / unit: display multiplier and unit for any kind (e.g. scale=100, unit="%" for a
    survival probability); rate_scale / rate_unit are kept as aliases.
    """
    if scale is not None:
        rate_scale = scale
    if unit is not None:
        rate_unit = unit
    kind = res.attrs.get("kind", "proportion")
    base = res.attrs.get("baseline", {})
    level = res.attrs.get("level", 0.95)
    unit = " pp" if kind == "proportion" else (
        " pp" if rate_unit == "%" else (f" {rate_unit}" if rate_unit else ""))
    dscale = 100 if kind == "proportion" else rate_scale
    L = [f"# {title}", "", "## Baseline definition", ""]
    L += [f"- **{k}** = `{base.get(k)}`: {f['description']}" for k, f in forks.items()]
    L += ["", f"CI method: {res.attrs.get('ci_method', 'analytic')}, level {level:.0%}."]
    has_nd = "numerator" in res
    has_dci = "delta_ci_low" in res and not res.attrs.get("few_clusters")
    head = f"| Scenario | Estimate | {level:.0%} CI |"
    if has_nd:
        head += " Num | Den | Δ num | Δ den |"
    head += f" Δ abs{unit} |" + (f" Δ {level:.0%} CI |" if has_dci else "") + " Δ rel | Note |"
    L += ["", "## Results", "", head, "|" + "---|" * (head.count("|") - 1)]
    for _, r in res.iterrows():
        flag = ""
        if r.scenario != "BASELINE" and "= baseline" not in r.note:
            cls = classify(r.delta_abs, r.get("delta_ci_low"), r.get("delta_ci_high"), materiality, has_dci)
            flag = f" [{cls}]" if cls else ""
        ci = ("" if _isnan(r.ci_low) or res.attrs.get("few_clusters") else
              f"{_fmt(r.ci_low, kind, rate_scale, rate_unit)} to {_fmt(r.ci_high, kind, rate_scale, rate_unit)}")
        cells = [f"{r.scenario}{flag}", _fmt(r.estimate, kind, rate_scale, rate_unit), ci]
        if has_nd:
            if _isnan(r.get("numerator")):
                cells += ["", "", "", ""]
            else:
                dd = "" if _isnan(r.delta_denominator) else f"{r.delta_denominator:+.6g}"
                dn = "" if _isnan(r.delta_numerator) else f"{r.delta_numerator:+.6g}"
                cells += [f"{r.numerator:.6g}", f"{r.denominator:.6g}", dn, dd]
        cells.append("" if _isnan(r.delta_abs) else f"{dscale * r.delta_abs:+.2f}")
        if has_dci:
            cells.append("" if _isnan(r.delta_ci_low) or r.scenario == "BASELINE"
                         else f"{dscale * r.delta_ci_low:+.2f} to {dscale * r.delta_ci_high:+.2f}")
        cells.append("" if _isnan(r.delta_rel) else f"{100 * r.delta_rel:+.1f}%")
        cells.append(r.note)
        L.append("| " + " | ".join(cells) + " |")
    if materiality is not None:
        L += ["", f"Materiality m = {dscale * materiality:g}{unit}. Classes use the paired CI of the change: "
                  "[material] CI entirely beyond ±m; [negligible] CI entirely within ±m; "
                  "[indeterminate] CI overlaps ±m. Without bootstrap only point changes ≥ m are marked. "
                  "Classifications near a boundary can flip with bootstrap noise: use ≥ 1000 resamples "
                  "for reported classes."]
    extra = [c for c in res.columns if c not in _CORE]
    if extra:
        L += ["", "## Diagnostics", "", "| Scenario | " + " | ".join(extra) + " |", "|" + "---|" * (len(extra) + 1)]
        for _, r in res.iterrows():
            L.append(f"| {r.scenario} | " + " | ".join(_cell(r[c]) for c in extra) + " |")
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
        rel = "" if _isnan(x.delta_rel) else f"{100 * x.delta_rel:+.1f}%"
        L.append(f"| {x.fork} | {x.option} | {x.estimate * scale:.2f} | {x.delta_abs * scale:+.2f} | {rel} |")
    return "\n".join(L)
