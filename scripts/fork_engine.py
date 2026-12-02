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
    if "denominator" not in out and "value" in out:   # an alternative computed as a single statistic
        return out["value"]
    if kind in ("proportion", "rate", "ratio"):
        n = out["denominator"]
        return out["numerator"] / n if n else math.nan
    if kind in ("mean", "statistic"):
        return out["value"]
    raise ValueError(f"unknown kind {kind}")


def _analytic_ci(out: dict, kind: str, level: float):
    if "denominator" not in out and "value" in out and kind != "mean":
        return (math.nan, math.nan)   # mixed scenario: CI only via bootstrap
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
          bootstrap). An individual alternative may return {"value": x} even when the other
          alternatives are ratios (e.g. an average of subgroup rates); it then has no
          numerator/denominator and its CI comes only from the bootstrap.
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
        if "denominator" not in out and kind in ("proportion", "rate", "ratio"):
            row["note"] = "computed as a single statistic: CI only via bootstrap"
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
    L += [f"- **{k}** = `{base.get(k)}`: {f.get('description') or _pick(f.get('question')) or ''}"
          for k, f in forks.items()]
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


# --------------------------------------------------------------------------- decision outputs
#
# Optional, plain-language metadata per fork (recommended for every report):
#   FORKS[name]["question"] = "Count every admission, or only each patient's first?"
#   FORKS[name]["labels"]   = {"encounter": "every admission", "first_encounter": "first only"}

_TXT = {
    "en": {
        "bottom": "Bottom line", "baseline": "Baseline definition", "range": "Range across the recommended definitions and the decisions that matter",
        "n_matter": "Decisions that change the result", "n_unres": "Unresolved", "to": "to",
        "material": "Decisions that change the result", "indeterminate": "Unresolved (the data cannot tell)",
        "negligible": "Decisions that do not change the result", "not_compared": "Different quantity (not compared)",
        "not_evaluable": "Could not be computed", "not_checkable": "Cannot be checked in these data",
        "point_only": "Possibly important: point change at least the materiality, uncertainty not assessed",
        "point_small": "Point change below the materiality, uncertainty not assessed",
        "question": "Question", "choice": "Alternative",
        "result": "Result", "change": "Change", "ci": "95% CI", "m": "materiality",
        "tree": "Decision paths", "irrelevant": "not relevant on this path", "base_mark": "baseline",
        "fixed": "Held at the reference in the tree",
        "small": "Smaller decisions added to show how decisions interact",
        "far": "red result = differs from the baseline by at least the materiality",
        "lg": ["changes the result", "unresolved", "does not change it", "±materiality"],
        "reference": "Reference definition (fixed in advance as the comparison point; not a recommendation)",
        "recommended": "Recommended for", "option": "Option", "measures": "What it measures",
        "use_when": "Right when", "cost": "What you give up", "convention": "Convention",
        "rec_for": "For", "no_rationale": "Missing: no rationale recorded for this decision, so the choice is not justified yet.",
        "settle": "Settle by convention", "diff_q": "different quantity", "refs": "References",
        "inv": "Which decisions were considered", "dim": "Dimension", "decision": "Decision",
        "status": "Status", "reason": "Reason / what it may hide", "dir": "Likely direction",
        "missing_dim": "No decision was considered for this dimension", "why_header": "Why each option, and what to choose",
        "ref_mark": "reference", "rec_def": "Recommended definitions",
        "tree_note": "Decisions not shown in the tree are at the reference; the full recommended definitions are in the bottom line"
    },
    "he": {
        "bottom": "שורה תחתונה", "baseline": "הגדרת הבסיס", "range": "טווח בין ההגדרות המומלצות וההחלטות שמשנות",
        "n_matter": "החלטות שמשנות את התוצאה", "n_unres": "לא מוכרעות", "to": "עד",
        "material": "החלטות שמשנות את התוצאה", "indeterminate": "לא מוכרע: הנתונים לא מכריעים",
        "negligible": "החלטות שלא משנות את התוצאה", "not_compared": "מדד אחר, לא מושווה",
        "not_evaluable": "לא ניתן לחישוב", "not_checkable": "לא ניתן לבדיקה בנתונים האלה",
        "point_only": "אולי חשוב: שינוי נקודתי בגודל סף המהותיות לפחות, אי הוודאות לא הוערכה",
        "point_small": "שינוי נקודתי מתחת לסף המהותיות, אי הוודאות לא הוערכה",
        "question": "שאלה", "choice": "חלופה",
        "result": "תוצאה", "change": "שינוי", "ci": "רווח סמך 95%", "m": "סף מהותיות",
        "tree": "מסלולי ההחלטה", "irrelevant": "לא רלוונטית במסלול הזה", "base_mark": "בסיס",
        "fixed": "קבועות על הייחוס בעץ",
        "small": "החלטות קטנות שנוספו לעץ כדי להראות את התלות בין ההחלטות",
        "far": "תוצאה באדום: שונה מהבסיס לפחות בסף המהותיות",
        "lg": ["משנה את התוצאה", "לא מוכרע", "לא משנה", "סף המהותיות"],
        "reference": "הגדרת הייחוס (נקבעה מראש כנקודת השוואה, לא המלצה)",
        "recommended": "מומלץ עבור", "option": "אפשרות", "measures": "מה היא מודדת",
        "use_when": "מתי היא נכונה", "cost": "מה מאבדים", "convention": "מקובל",
        "rec_for": "עבור", "no_rationale": "חסר: לא נרשם נימוק להחלטה הזו, ולכן הבחירה עדיין לא מוצדקת.",
        "settle": "מכריעים לפי המקובל", "diff_q": "מדד אחר", "refs": "מקורות",
        "inv": "אילו החלטות נשקלו", "dim": "ממד", "decision": "החלטה",
        "status": "מצב", "reason": "סיבה / מה זה עלול להסתיר", "dir": "כיוון צפוי",
        "missing_dim": "לא נשקלה אף החלטה בממד הזה", "why_header": "למה כל אפשרות, ומה לבחור",
        "ref_mark": "ייחוס", "rec_def": "הגדרות מומלצות",
        "tree_note": "החלטות שלא בעץ קבועות על הייחוס; ההגדרות המומלצות המלאות מופיעות בשורה התחתונה"
    },
}

# The 11 framework dimensions (references/framework.md §1) and the cross-cutting issues (§1b).
DIMENSIONS = {
    "grain": {"en": "1. Unit / grain", "he": "1. יחידת ניתוח"},
    "eligibility": {"en": "2. Denominator eligibility", "he": "2. מי במכנה"},
    "event": {"en": "3. Numerator event", "he": "3. מה במונה"},
    "time_zero": {"en": "4. Time zero", "he": "4. נקודת התחלה"},
    "window": {"en": "5. Window and boundary", "he": "5. חלון וגבול"},
    "episodes": {"en": "6. Episode construction", "he": "6. בניית פרקים"},
    "lookback": {"en": "7. Lookback / washout", "he": "7. תקופת היסטוריה"},
    "follow_up": {"en": "8. Follow-up completeness", "he": "8. שלמות המעקב"},
    "competing": {"en": "9. Competing events", "he": "9. אירועים מתחרים"},
    "coverage": {"en": "10. Coverage / linkage", "he": "10. כיסוי הנתונים"},
    "aggregation": {"en": "11. Aggregation / adjustment", "he": "11. צבירה והתאמה"},
}
CROSS_CUTTING = {
    "attribution": {"en": "Attribution", "he": "ייחוס"},
    "vintage": {"en": "Data vintage", "he": "עדכניות הנתונים"},
    "coding_change": {"en": "Coding changes over time", "he": "שינויי קידוד לאורך זמן"},
    "validity": {"en": "Measurement validity", "he": "תקפות המדידה"},
    "outliers": {"en": "Outliers", "he": "ערכים חריגים"},
    "small_numbers": {"en": "Small numbers", "he": "מספרים קטנים"},
}
STATUS = {
    "tested": {"en": "tested", "he": "נבדק"},
    "approximated": {"en": "tested approximately", "he": "נבדק בקירוב"},
    "not_tested": {"en": "possible, not tested", "he": "אפשרי, לא נבדק"},
    "not_evaluable": {"en": "cannot be checked in these data", "he": "לא ניתן לבדיקה בנתונים"},
    "not_relevant": {"en": "not relevant here", "he": "לא רלוונטי כאן"},
}


def check_inventory(forks: dict, inventory: list | None = None, cross_cutting: bool = True) -> list[str]:
    """Framework dimensions (and, optionally, cross-cutting issues) with no decision considered,
    neither as a tested fork (fork["dimension"]) nor as an inventory item. An empty list means
    every dimension was looked at."""
    seen = set()
    for f in forks.values():
        d = f.get("dimension")
        seen.update(d if isinstance(d, (list, tuple)) else [d])
    for it in inventory or []:
        seen.add(it.get("dimension"))
    keys = list(DIMENSIONS) + (list(CROSS_CUTTING) if cross_cutting else [])
    return [k for k in keys if k not in seen]


def _dim_label(k):
    return _pick((DIMENSIONS.get(k) or CROSS_CUTTING.get(k) or {"en": str(k)}))


_GROUP_ORDER = ["material", "indeterminate", "point_only", "negligible", "point_small", "not_compared",
                "not_evaluable"]


_LANG = ["en"]   # current report language, set by the report functions


def _pick(x):
    """A text field may be a string or a {"en": ..., "he": ...} dict."""
    if isinstance(x, dict) and any(k in x for k in _TXT):
        return x.get(_LANG[0]) or x.get("en") or next(iter(x.values()))
    return x


def _question(forks, f):
    m = forks.get(f, {})
    return _pick(m.get("question")) or m.get("description") or f


def _olabel(forks, f, opt):
    lab = m = forks.get(f, {}).get("labels", {})
    if isinstance(m, dict) and any(k in m for k in _TXT) and all(isinstance(v, dict) for v in m.values()):
        lab = m.get(_LANG[0]) or m.get("en") or {}
    return str(lab.get(opt, opt))


def _rat(forks, f, opt, key):
    r = forks.get(f, {}).get("rationale", {})
    v = r.get(opt, {}) if isinstance(r, dict) else {}
    return _pick(v.get(key, "")) if isinstance(v, dict) else ""


def _recommend(forks, f, purpose):
    """(option, why) recommended for this purpose, or (None, '')."""
    rec = forks.get(f, {}).get("recommend", {})
    if purpose not in rec:
        return None, ""
    v = rec[purpose]
    if isinstance(v, dict) and "option" in v:
        return v["option"], _pick(v.get("why", ""))
    return v, ""


def recommended_config(forks: dict, purpose: str, base: dict) -> dict:
    """Configuration recommended for a purpose: each fork's recommendation, else the reference."""
    return {f: (_recommend(forks, f, purpose)[0] if _recommend(forks, f, purpose)[0] is not None else base[f])
            for f in forks}


def estimate_config(data, compute: Callable, cfg: dict, kind: str = "proportion", bootstrap: int = 0,
                    resample: Callable | None = None, seed: int = 0, level: float = 0.95):
    """Estimate (and percentile bootstrap CI) of one configuration. Returns (est, lo, hi, unit)."""
    out = compute(data, cfg)
    est = _estimate(out, kind)
    lo, hi = _analytic_ci(out, kind, level)
    if bootstrap and resample is not None:
        rng = np.random.default_rng(seed)
        vals = []
        for _ in range(bootstrap):
            try:
                vals.append(_estimate(compute(resample(data, rng), cfg), kind))
            except NotEvaluable:
                pass
        a = (1 - level) / 2 * 100
        if vals:
            lo, hi = np.nanpercentile(vals, a), np.nanpercentile(vals, 100 - a)
    return est, lo, hi, out.get("unit")


def _group(r, materiality, has_dci, few):
    if str(r.note).startswith("not evaluable"):
        return "not_evaluable"
    if _isnan(r.delta_abs):
        return "not_compared"
    if materiality is None:
        return "point_only"
    cls = classify(r.delta_abs, r.get("delta_ci_low"), r.get("delta_ci_high"), materiality, has_dci and not few)
    if cls == "":
        return "point_small"            # no CI and the point change is below the materiality
    if cls == "material":
        return "material"
    if cls == "negligible":
        return "negligible"
    if cls.startswith("indeterminate"):
        return "indeterminate"
    return "point_only"


def ranked_decisions(res: pd.DataFrame, forks: dict, materiality: float | None) -> pd.DataFrame:
    """One row per alternative (one-fork-at-a-time scenarios), with its group, sorted:
    first by group (changes the result > unresolved > not assessed > does not change >
    different quantity > not computable), then by the size of the change, regardless of
    its sign. So a clear -2.4 comes before an uncertain +0.1."""
    has_dci = "delta_ci_low" in res
    few = bool(res.attrs.get("few_clusters"))
    o = res[(res.fork != "") & (res.fork != "grid")].copy()
    o["group"] = [_group(r, materiality, has_dci, few) for _, r in o.iterrows()]
    o["_g"] = o["group"].map({g: i for i, g in enumerate(_GROUP_ORDER)})
    o["_a"] = o["delta_abs"].abs().fillna(-1)
    o["question"] = [_question(forks, f) for f in o.fork]
    o["alternative"] = [_olabel(forks, f, v) for f, v in zip(o.fork, o.option)]
    return o.sort_values(["_g", "_a"], ascending=[True, False]).drop(columns=["_g", "_a"]).reset_index(drop=True)


def _num(x, scale, pct):
    if _isnan(x):
        return ""
    return f"{100 * x:.1f}%" if pct else f"{x * scale:.3g}"


def _dnum(x, scale, pct):
    if _isnan(x):
        return ""
    if pct:
        v = 100 * x
        return f"{v:+.2f} pp" if abs(v) < 0.1 else f"{v:+.1f} pp"
    return f"{x * scale:+.3g}"


def _qa(q, a):
    return f"{q} {a}" if str(q).rstrip().endswith("?") else f"{q}: {a}"


def decision_report(res: pd.DataFrame, forks: dict, title: str, materiality: float | None = None,
                    lang: str = "en", scale: float = 1.0, unit: str = "",
                    not_checkable: list[str] | None = None, tree: dict | None = None,
                    plot_path: str | None = None, purposes: dict | None = None,
                    recommended: dict | None = None, references: list[str] | None = None,
                    inventory: list | None = None) -> str:
    """Decision-first Markdown report.

    purposes: {key: label} of the purposes the metric may serve (e.g. {"burden": "Hospital
        burden", "risk": "Patient risk"}); recommended: {key: (est, lo, hi, unit)} for the
        recommended configuration of each purpose (report_bundle computes it).
    Each fork may carry, set BEFORE looking at results:
        "rationale": {option: {"measures": ..., "use_when": ..., "cost": ...}}
        "convention": text with a verified citation
        "recommend": {purpose: {"option": ..., "why": ...}}
    Sections: bottom line (recommended definitions, reference, range, counts), one rationale
    card per decision that changes the result or is unresolved, decisions that do not change
    it, different quantities, what cannot be checked, decision tree.
    """
    _LANG[0] = lang
    T = _TXT[lang]
    kind = res.attrs.get("kind", "proportion")
    pct = kind == "proportion" or unit == "%"
    if unit == "%":
        scale = 100
    purposes = {k: _pick(v) for k, v in (purposes or {}).items()}
    base = res.iloc[0]
    base_cfg = res.attrs.get("baseline", {})
    rk = ranked_decisions(res, forks, materiality)
    rel = rk[rk.group.isin(["material", "indeterminate"])]
    ests = [base.estimate] + rel.estimate.tolist() + [v[0] for v in (recommended or {}).values()
                                                       if not _isnan(v[0]) and (v[3] is None or v[3] == base.get("unit"))]
    n_mat = rel.loc[rel.group == "material", "fork"].nunique()
    n_ind = len(set(rel.loc[rel.group == "indeterminate", "fork"]) - set(rel.loc[rel.group == "material", "fork"]))
    sfx = "" if pct else (f" {unit}" if unit else "")

    def ci_txt(lo, hi):
        return "" if _isnan(lo) else f"; {T['ci']}: {_num(lo, scale, pct)} {T['to']} {_num(hi, scale, pct)}"

    L = [f"# {title}", "", f"## {T['bottom']}", ""]
    for k, lab in purposes.items():
        if recommended and k in recommended:
            e, lo, hi, _u = recommended[k]
            L.append(f"- **{T['recommended']} {lab}**: {_num(e, scale, pct)}{sfx}{ci_txt(lo, hi)}")
    L.append(f"- **{T['reference']}**: {_num(base.estimate, scale, pct)}{sfx}{ci_txt(base.ci_low, base.ci_high)}")
    if len(ests) > 1:
        L.append(f"- **{T['range']}**: {_num(min(ests), scale, pct)} {T['to']} {_num(max(ests), scale, pct)}{sfx}")
    L.append(f"- **{T['n_matter']}**: {n_mat}; **{T['n_unres']}**: {n_ind}"
             + (f"; **{T['m']}**: {_dnum(materiality, scale, pct).lstrip('+')}" if materiality is not None else ""))
    if plot_path:
        L += ["", f"![]({plot_path})"]

    def card(f, rows):
        """Rationale card for one decision: every option, what it measures, when it is right,
        what it costs, its result; the recommendation per purpose; the convention."""
        out = [f"### {_question(forks, f)}", ""]
        has_rat = bool(forks.get(f, {}).get("rationale"))
        hdr = f"| {T['option']} | {T['result']} | {T['change']} |"
        if has_rat:
            hdr = f"| {T['option']} | {T['measures']} | {T['use_when']} | {T['cost']} | {T['result']} | {T['change']} |"
        out += [hdr, "|" + "---|" * (hdr.count("|") - 1)]
        for opt in forks[f]["options"]:
            if opt == base_cfg.get(f):
                est, d = _num(base.estimate, scale, pct), f"{T['ref_mark']}"
            else:
                r = rows[rows.option.astype(str) == str(opt)]
                if r.empty:
                    continue
                r = r.iloc[0]
                est = _num(r.estimate, scale, pct)
                d = _dnum(r.delta_abs, scale, pct) or T["diff_q"]
                if not _isnan(r.get("delta_ci_low")):
                    d += f" ({_dnum(r.delta_ci_low, scale, pct)} {T['to']} {_dnum(r.delta_ci_high, scale, pct)})"
            lab = _olabel(forks, f, opt)
            if has_rat:
                out.append(f"| {lab} | {_rat(forks, f, opt, 'measures')} | {_rat(forks, f, opt, 'use_when')} | "
                           f"{_rat(forks, f, opt, 'cost')} | {est} | {d} |")
            else:
                out.append(f"| {lab} | {est} | {d} |")
        out.append("")
        recs = [(k, *_recommend(forks, f, k)) for k in purposes]
        recs = [x for x in recs if x[1] is not None]
        for k, o, why in recs:
            out.append(f"- **{T['rec_for']} {purposes[k]}**: {_olabel(forks, f, o)}." + (f" {why}" if why else ""))
        conv = _pick(forks.get(f, {}).get("convention", ""))
        if conv:
            out.append(f"- **{T['convention']}**: {conv}")
        if not has_rat and not recs:
            out.append(f"- {T['no_rationale']}")
        return out

    carded = set()
    for g in _GROUP_ORDER:
        sub = rk[rk.group == g]
        if sub.empty:
            continue
        L += ["", f"## {T[g]}", ""]
        if g in ("material", "indeterminate", "point_only"):
            for f in dict.fromkeys(sub.fork):
                if f not in carded:
                    L += card(f, rk[rk.fork == f]) + [""]
                    carded.add(f)
        elif g in ("negligible", "point_small"):
            rec_cols = [k for k in purposes]
            hdr = f"| {T['question']} | {T['choice']} | {T['change']} |" + "".join(
                f" {T['recommended']} {purposes[k]} |" for k in rec_cols)
            L += [hdr, "|" + "---|" * (hdr.count("|") - 1)]
            for _, r in sub.iterrows():
                recs = "".join(f" {_olabel(forks, r.fork, _recommend(forks, r.fork, k)[0]) if _recommend(forks, r.fork, k)[0] is not None else ''} |"
                               for k in rec_cols)
                L.append(f"| {r.question} | {r.alternative} | {_dnum(r.delta_abs, scale, pct)} |{recs}")
        else:
            L += [f"| {T['question']} | {T['choice']} | {T['result']} |", "|---|---|---|"]
            for _, r in sub.iterrows():
                val = _num(r.estimate, scale, pct)
                extra = f", {r.unit}" if val and "unit" in r and isinstance(r.unit, str) else ""
                L.append(f"| {r.question} | {r.alternative} | {val}{extra} |")
            for f in dict.fromkeys(sub.fork):
                if forks.get(f, {}).get("rationale") and f not in carded:
                    L += [""] + card(f, rk[rk.fork == f])
                    carded.add(f)
    inv_ne = [it for it in (inventory or []) if it.get("status") == "not_evaluable"]
    if not_checkable or inv_ne:
        L += ["", f"## {T['not_checkable']}", ""] + [f"- {x}" for x in (not_checkable or [])]
        for it in inv_ne:
            extra = "; ".join(x for x in (_pick(it.get("reason", "")), _pick(it.get("direction", ""))) if x)
            L.append(f"- **{_pick(it.get('question', ''))}**" + (f": {extra}" if extra else ""))
    if inventory is not None:
        L += ["", f"## {T['inv']}", "",
              f"| {T['dim']} | {T['decision']} | {T['status']} | {T['reason']} | {T['dir']} |", "|---|---|---|---|---|"]
        rows = []
        for f, m in forks.items():
            dims = m.get("dimension")
            for d in (dims if isinstance(dims, (list, tuple)) else [dims]):
                if d:
                    rows.append((d, _question(forks, f), _pick(STATUS[m.get("status", "tested")]),
                                 _pick(m.get("status_note", "")), ""))
        for it in inventory:
            rows.append((it.get("dimension"), _pick(it.get("question", "")), _pick(STATUS[it.get("status", "not_tested")]),
                         _pick(it.get("reason", "")), _pick(it.get("direction", ""))))
        order = list(DIMENSIONS) + list(CROSS_CUTTING)
        rows.sort(key=lambda r: order.index(r[0]) if r[0] in order else len(order))
        for d, q, st, rs, dr in rows:
            L.append(f"| {_dim_label(d)} | {q} | {st} | {rs} | {dr} |")
        for d in check_inventory(forks, inventory):
            L.append(f"| {_dim_label(d)} | | **{T['missing_dim']}** | | |")
    if tree:
        L += ["", f"## {T['tree']}", "", tree_markdown(tree, forks, lang=lang, scale=scale, unit=unit,
                                                        kind=kind, purposes=purposes)]
    if references:
        L += ["", f"## {T['refs']}", ""] + [f"- {x}" for x in references]
    return "\n".join(L)


# ----- decision tree

def decision_tree(data, compute: Callable, forks: dict, res: pd.DataFrame, materiality: float | None,
                  max_forks: int = 3, kind: str | None = None, bootstrap: int = 0,
                  resample: Callable | None = None, seed: int = 0, progress: bool = False,
                  fill: bool = True, purposes: dict | None = None) -> dict:
    """Full combination of the decisions that change the result or are unresolved (at most
    max_forks, the largest first), computed jointly so interactions show. A decision that
    makes no difference given the earlier ones on a path is collapsed ("not relevant on this
    path"). Decisions are ordered to give the most compact tree (ties: largest effect first).
    If fewer than max_forks decisions matter and fill=True, the largest remaining
    decisions are added (and labelled) so interactions can still be seen. Other decisions
    stay at their baseline. Returns a nested dict for tree_markdown."""
    kind = kind or res.attrs.get("kind", "proportion")
    rk = ranked_decisions(res, forks, materiality)
    keep = rk[rk.group.isin(["material", "indeterminate", "point_only"])]
    if materiality is not None and "point_only" in set(keep.group):
        keep = keep[(keep.group != "point_only") | (keep.delta_abs.abs() >= materiality)]
    order = list(dict.fromkeys(keep.fork))[:max_forks]
    added = []
    if fill and len(order) < max_forks:
        rest = rk[rk.group.isin(["negligible", "point_only", "point_small"]) & ~rk.fork.isin(order)]
        added = list(dict.fromkeys(rest.fork))[:max_forks - len(order)]
        order += added
    base = res.attrs["baseline"]
    fixed = [f for f in forks if f not in order]
    if not order:
        b = res.iloc[0]
        return {"forks": [], "fixed": fixed, "added": [], "base": base, "highlights": [],
                "root": {"leaf": (b.estimate, b.ci_low, b.ci_high, None), "path": {}, "skip": set()}}
    g = run_forks(data, compute, forks, baseline={k: base[k] for k in forks}, grid=order, subset=order,
                  kind=kind, bootstrap=bootstrap, resample=resample, seed=seed, progress=progress)
    leaves = {}
    scen = [sc for sc in _scenarios(forks, base, order) if sc[1] in ("", "grid") or sc[1] in order]
    for (_, r), sc in zip(g.iterrows(), scen):
        if r.fork == "grid":
            u = r.get("unit") if "unit" in g and isinstance(r.get("unit"), str) else None
            leaves[tuple(sc[3][f] for f in order)] = (r.estimate, r.ci_low, r.ci_high, u)

    def build(path, rem, skip=frozenset()):
        if not rem:
            return {"leaf": leaves[tuple(path[f] for f in order)], "path": {f: path[f] for f in order},
                    "skip": set(skip)}
        f = rem[0]
        kids = {o: build({**path, f: o}, rem[1:], skip) for o in forks[f]["options"]}

        def sig(n):
            return [round(v[0], 12) for v in _leaves(n)]
        first = sig(next(iter(kids.values())))
        if all(sig(k) == first for k in kids.values()):
            node = build({**path, f: base[f]}, rem[1:], skip | {f})
            node.setdefault("irrelevant", []).insert(0, f)
            return node
        return {"fork": f, "children": kids, "path": dict(path)}

    # The leaves are the same for every ordering of the decisions; choose the ordering that
    # gives the most compact tree (dependencies between decisions collapse branches), and on
    # ties keep the order of effect size.
    best = None
    for perm in itertools.permutations(order):
        t = build({}, list(perm))
        n = len(_leaves(t))
        if best is None or n < best[0]:
            best = (n, list(perm), t)
    base_unit = res.iloc[0].get("unit") if "unit" in res else None
    highlights = [(_pick(lab), recommended_config(forks, k, base)) for k, lab in (purposes or {}).items()]
    return {"forks": best[1], "fixed": fixed, "added": added, "base": base, "base_unit": base_unit,
            "root": best[2], "highlights": highlights}


def _matches(leaf_node, cfg):
    skip = leaf_node.get("skip", set())
    return all(cfg.get(k) == v for k, v in leaf_node["path"].items() if k not in skip)


def _leaves(n):
    if "leaf" in n:
        return [n["leaf"]]
    out = []
    for k in n["children"].values():
        out += _leaves(k)
    return out


def tree_markdown(tree: dict, forks: dict, lang: str = "en", scale: float = 1.0, unit: str = "",
                  kind: str = "proportion", purposes: dict | None = None) -> str:
    """Render a decision_tree() as an indented Markdown list; the baseline path is marked."""
    _LANG[0] = lang
    T = _TXT[lang]
    pct = kind == "proportion" or unit == "%"
    if unit == "%":
        scale = 100
    base = tree["base"]
    L = []

    def on_base(path):
        return all(base[k] == v for k, v in path.items())

    def walk(n, depth, path):
        ind = "  " * depth
        for f in n.get("irrelevant", []):
            L.append(f"{ind}- *{_question(forks, f)}: {T['irrelevant']}*")
        if "leaf" in n:
            e, lo, hi, u = n["leaf"]
            ci = "" if _isnan(lo) else f" ({_num(lo, scale, pct)} {T['to']} {_num(hi, scale, pct)})"
            other = f" [{u}]" if u and u != tree.get("base_unit") else ""  # different quantity
            marks = [f"{T['recommended']} {lab}" for lab, cfg in tree.get("highlights", []) if _matches(n, cfg)]
            if _matches(n, base):
                marks.append(T["ref_mark"])
            mark = f" ← {'; '.join(marks)}" if marks else ""
            L.append(f"{ind}- **{_num(e, scale, pct)}**{ci}{other}{mark}")
            return
        f = n["fork"]
        L.append(f"{ind}- {_question(forks, f)}")
        for o, child in n["children"].items():
            L.append(f"{ind}  - {_olabel(forks, f, o)}")
            walk(child, depth + 2, {**path, f: o})

    walk(tree["root"], 0, {})
    if tree.get("added"):
        L += ["", f"{T['small']}: " + "; ".join(_question(forks, f) for f in tree["added"])]
    if tree["fixed"]:
        L += ["", f"{T['fixed']}: " + "; ".join(_question(forks, f) for f in tree["fixed"])]
    return "\n".join(L)


# ----- forest plot

_HEB = __import__("re").compile(r"[֐-׿]")


def _rtl(s: str) -> str:
    """Visual order for right-to-left text in matplotlib (uses python-bidi if installed)."""
    if not _HEB.search(s):
        return s
    try:
        from bidi.algorithm import get_display
        return get_display(s)
    except ImportError:
        import re
        mirror = str.maketrans("()[]{}<>", ")(][}{><")
        heb = "\u0590-\u05FF"
        runs = re.findall(f"[{heb}\\s\"'\u05f3\u05f4]+|[^{heb}\\s]+", s)
        out = []
        for r in reversed(runs):
            if _HEB.search(r):
                out.append(r[::-1])
            elif not re.search(r"[A-Za-z0-9]", r):
                out.append(r[::-1].translate(mirror))
            else:
                out.append(r)
        return "".join(out)


def forest_plot(res: pd.DataFrame, forks: dict, path: str, materiality: float | None = None,
                lang: str = "en", scale: float | None = None, unit: str = "", max_rows: int = 15) -> str:
    """PNG of every alternative's change vs baseline with its paired CI, sorted like the
    report (decisions that matter on top), with the ±materiality band. Needs matplotlib."""
    _LANG[0] = lang
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    kind = res.attrs.get("kind", "proportion")
    pct = kind == "proportion" or unit == "%"
    s = 100 if pct else (scale or 1.0)
    T = _TXT[lang]
    rk = ranked_decisions(res, forks, materiality)
    rk = rk[rk.delta_abs.notna()].head(max_rows).iloc[::-1]
    colors = {"material": "#ec4647", "indeterminate": "#f2a600", "point_only": "#f2a600", "negligible": "#888780",
              "point_small": "#888780"}
    fig, ax = plt.subplots(figsize=(8, 0.55 * len(rk) + 1.6), dpi=150)
    if materiality is not None:
        ax.axvspan(-materiality * s, materiality * s, color="#fbe9c6", zorder=0)
    ax.axvline(0, color="#b4b2a9", lw=1, zorder=1)
    for i, (_, r) in enumerate(rk.iterrows()):
        c = colors.get(r.group, "#888780")
        if not _isnan(r.get("delta_ci_low")):
            ax.plot([r.delta_ci_low * s, r.delta_ci_high * s], [i, i], color=c, lw=2, zorder=2)
        ax.plot(r.delta_abs * s, i, "o" if r.group == "material" else "s", color=c, ms=7, zorder=3)
    ax.set_yticks(range(len(rk)))
    ax.set_yticklabels([_rtl(_qa(q, a)) for q, a in zip(rk.question, rk.alternative)], fontsize=8)
    ax.set_xlabel(_rtl(T["change"]) + (" (pp)" if pct else (f" ({unit})" if unit else "")))
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    lg = T["lg"]
    h = [Line2D([], [], color="#ec4647", marker="o", lw=2, label=_rtl(lg[0])),
         Line2D([], [], color="#f2a600", marker="s", lw=2, label=_rtl(lg[1])),
         Line2D([], [], color="#888780", marker="s", lw=2, label=_rtl(lg[2]))]
    if materiality is not None:
        h.append(Patch(color="#fbe9c6", label=_rtl(lg[3])))
    fig.legend(handles=h, fontsize=7, loc="upper center", ncol=len(h), frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(path)
    plt.close(fig)
    return path


def tree_plot(tree: dict, forks: dict, path: str, lang: str = "en", scale: float = 1.0, unit: str = "",
              kind: str = "proportion", materiality: float | None = None) -> str:
    """PNG of a decision_tree(): decisions as nodes, options on the branches (in decision
    order, never sorted by value), results at the leaves. The path recommended for each
    purpose is drawn in its own colour; the reference definition is outlined in gray and
    labelled as a reference, not a recommendation. Needs matplotlib."""
    _LANG[0] = lang
    import textwrap

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    T = _TXT[lang]
    pct = kind == "proportion" or unit == "%"
    if unit == "%":
        scale = 100
    base = tree["base"]
    root = tree["root"]
    hl = [(lab, cfg, col) for (lab, cfg), col in zip(tree.get("highlights", []), ["#257de0", "#f47230", "#00b894"])]
    rtl = lang == "he"
    sx = -1 if rtl else 1
    items, edges, nodes = [], [], []
    y = [0]

    def lay(n, depth):
        if "leaf" in n:
            yy = y[0]
            y[0] += 1
            items.append((depth, yy, n))
            return yy
        ys = []
        for o, ch in n["children"].items():          # decision order, never sorted by value
            ys.append((o, lay(ch, depth + 1), ch))
        my = sum(c for _, c, _ in ys) / len(ys)
        nodes.append((depth, my, n))
        for o, cy, ch in ys:
            edges.append((depth, my, depth + 1, cy, _olabel(forks, n["fork"], o), ch))
        return my

    lay(root, 0)
    n_leaf = max(1, y[0])
    depth_max = max(d for d, _, _ in items)
    fig, ax = plt.subplots(figsize=(3.0 * (depth_max + 1) + 1.5, 0.55 * n_leaf + 1.9), dpi=150)

    def colours(n):
        return [col for _, cfg, col in hl if any(_matches(lf, cfg) for lf in _leaf_nodes(n))]

    for d0, y0, d1, y1, lab, ch in edges:
        cols = colours(ch)
        if cols:
            for k, col in enumerate(cols):
                off = (k - (len(cols) - 1) / 2) * 0.06
                ax.plot([sx * d0, sx * (d0 + 0.5), sx * (d0 + 0.5), sx * d1], [y0 + off, y0 + off, y1 + off, y1 + off],
                        color=col, lw=2.2, zorder=2)
        else:
            ax.plot([sx * d0, sx * (d0 + 0.5), sx * (d0 + 0.5), sx * d1], [y0, y0, y1, y1], color="#b4b2a9",
                    lw=1, zorder=1)
        ax.text(sx * (d0 + 0.53), y1 - 0.12, "\n".join(_rtl(x) for x in textwrap.wrap(lab, 18)), fontsize=6.5,
                ha="right" if rtl else "left", va="bottom", color="#444441", zorder=4)
    for d, yy, n in nodes:
        lines = textwrap.wrap(_question(forks, n["fork"]), 24)
        ax.text(sx * d, yy, "\n".join(_rtl(x) for x in lines), fontsize=7.5, ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.3", fc="#f1efe8", ec="#b4b2a9", lw=0.5), zorder=3)
    for d, yy, n in items:
        e, lo, hi, u = n["leaf"]
        other = u and u != tree.get("base_unit")
        lbl = _num(e, scale, pct) + ("*" if other else "")
        cols = [col for _, cfg, col in hl if _matches(n, cfg)]
        is_ref = _matches(n, base)
        ec = cols[0] if cols else ("#5f5e5a" if is_ref else "#d3d1c7")
        ax.text(sx * (depth_max + 0.9), yy, lbl, fontsize=9, ha="center", va="center",
                fontweight="bold" if cols else "normal", color=cols[0] if cols else "#2c2c2a",
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=ec, lw=1.6 if (cols or is_ref) else 0.8,
                          ls="--" if (is_ref and not cols) else "-"))
        if is_ref:
            ax.text(sx * (depth_max + 1.2), yy, _rtl(T["ref_mark"]), fontsize=6.5, color="#5f5e5a",
                    ha="left" if not rtl else "right", va="center")
        ax.plot([sx * d, sx * (depth_max + 0.6)], [yy, yy], color="#d3d1c7", lw=0.6, ls=":", zorder=0)
    ax.set_xlim(sorted([sx * -0.8, sx * (depth_max + 1.6)]))
    ax.set_ylim(n_leaf - 0.4, -0.8)
    ax.axis("off")
    handles = [Line2D([], [], color=col, lw=2.2, label=_rtl(f"{T['recommended']} {lab}")) for lab, _, col in hl]
    handles.append(Line2D([], [], color="#5f5e5a", lw=1.2, ls="--", label=_rtl(T["ref_mark"])))
    fig.legend(handles=handles, fontsize=7, loc="upper center", ncol=len(handles), frameon=False)
    notes = []
    irr_where = []
    order_ = tree.get("forks", [])
    by_f = {}
    for _, _, n in items + nodes:
        for f in n.get("irrelevant", []):
            earlier = order_[:order_.index(f)] if f in order_ else []
            by_f.setdefault(f, []).append({k: n["path"][k] for k in earlier
                                           if k in n.get("path", {}) and k not in n.get("skip", set())})
    for f, paths in by_f.items():
        common = {k: v for k, v in paths[0].items() if all(p.get(k) == v for p in paths)}
        irr_where.append((f, "; ".join(_olabel(forks, k, v) for k, v in common.items())))
    for f, where in dict.fromkeys(irr_where):
        notes.append(_rtl(f"{_question(forks, f)} {T['irrelevant']}" + (f": {where}" if where else "")))
    if any(n["leaf"][3] and n["leaf"][3] != tree.get("base_unit") for _, _, n in items):
        notes.append(_rtl("* " + T["not_compared"]))
    if tree.get("fixed") and hl:
        notes.append(_rtl(T["tree_note"]))
    if notes:
        fig.text(0.99 if rtl else 0.01, 0.005, "\n".join(notes), fontsize=7, color="#5f5e5a",
                 ha="right" if rtl else "left", va="bottom")
    fig.tight_layout(rect=(0, 0.02 * len(notes), 1, 0.95))
    fig.savefig(path)
    plt.close(fig)
    return path


def _leaf_nodes(n):
    if "leaf" in n:
        return [n]
    out = []
    for k in n["children"].values():
        out += _leaf_nodes(k)
    return out


def _first_path(n):
    return n.get("path", {})



def report_bundle(data, compute: Callable, forks: dict, res: pd.DataFrame, out_dir: str, title: str,
                  materiality: float | None = None, lang: str = "en", scale: float = 1.0, unit: str = "",
                  not_checkable: list[str] | None = None, tree_forks: int = 3, bootstrap: int = 0,
                  resample: Callable | None = None, seed: int = 0, progress: bool = False,
                  purposes: dict | None = None, references: list[str] | None = None,
                  inventory: list | None = None) -> dict:
    """Write the full decision package to out_dir and return the file paths:
    report.md (decision-first report), forest.png, tree.png and full_table.md (appendix)."""
    import os
    os.makedirs(out_dir, exist_ok=True)
    kind = res.attrs.get("kind", "proportion")
    paths = {k: os.path.join(out_dir, v) for k, v in
             {"report": "report.md", "forest": "forest.png", "tree": "tree.png", "table": "full_table.md"}.items()}
    _LANG[0] = lang
    tree = decision_tree(data, compute, forks, res, materiality, max_forks=tree_forks, kind=kind,
                         bootstrap=bootstrap, resample=resample, seed=seed, progress=progress,
                         purposes=purposes)
    base = res.attrs["baseline"]
    recommended = {k: estimate_config(data, compute, recommended_config(forks, k, base), kind,
                                      bootstrap, resample, seed)
                   for k in (purposes or {})}
    have_plots = True
    try:
        forest_plot(res, forks, paths["forest"], materiality, lang=lang, scale=scale, unit=unit)
        tree_plot(tree, forks, paths["tree"], lang=lang, scale=scale, unit=unit, kind=kind, materiality=materiality)
    except ImportError:
        have_plots = False
        paths.pop("forest"), paths.pop("tree")
    md = decision_report(res, forks, title, materiality, lang=lang, scale=scale, unit=unit,
                         not_checkable=not_checkable, tree=tree, plot_path="forest.png" if have_plots else None,
                         purposes=purposes, recommended=recommended, references=references,
                         inventory=inventory)
    missing = check_inventory(forks, inventory)
    if missing:
        import sys
        print("WARNING: no decision considered for: " + ", ".join(missing), file=sys.stderr)
    if have_plots:
        md = md.replace(f"## {_TXT[lang]['tree']}\n", f"## {_TXT[lang]['tree']}\n\n![](tree.png)\n", 1)
    with open(paths["report"], "w", encoding="utf-8") as fh:
        fh.write(md + "\n")
    with open(paths["table"], "w", encoding="utf-8") as fh:
        fh.write(to_markdown(res, forks, title, scale=scale, unit=unit or None, materiality=materiality) + "\n")
    return paths
