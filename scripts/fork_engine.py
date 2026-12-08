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
    res.attrs["resample"] = resample
    res.attrs["seed"] = seed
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
        # The percentile CI excludes the point estimate. This happens with non-smooth
        # statistics (quantiles of discrete data, extremes) and with biased ones, such as a
        # mean absolute shift, whose bootstrap distribution sits above the point because
        # resampling noise always adds a positive amount. Neither the point nor the CI can be
        # trusted alone, so a class is assigned only when the percentile interval and the
        # basic interval (the percentile interval reflected about the point, which corrects
        # for that bias) both lie on the same side of the threshold.
        if ci_high - ci_low <= tol:
            return "indeterminate (point outside bootstrap CI)"   # degenerate: the bootstrap failed
        # union of the percentile interval and the basic (bias-reflected) interval
        lo2, hi2 = min(ci_low, 2 * delta_abs - ci_high), max(ci_high, 2 * delta_abs - ci_low)
        if lo2 >= m or hi2 <= -m:
            return "material (point outside bootstrap CI)"
        if lo2 > -m and hi2 < m:
            return "negligible (point outside bootstrap CI)"
        return "indeterminate (point outside bootstrap CI)"
    if ci_low >= m or ci_high <= -m:
        return "material"
    if ci_low > -m and ci_high < m:
        return "negligible"
    return "indeterminate"


def _outside_ci(res: pd.DataFrame) -> bool:
    """True when some compared alternative has its change outside its own paired CI."""
    if "delta_ci_low" not in res:
        return False
    r = res[(res.fork != "") & (res.fork != "grid") & res.delta_abs.notna() & res.delta_ci_low.notna()]
    if "unit" in res and isinstance(res.iloc[0].get("unit"), str):
        r = r[r["unit"] == res.iloc[0]["unit"]]           # a different quantity is never classified
    tol = 1e-12 * np.maximum(1.0, r.delta_abs.abs())
    return bool(((r.delta_abs < r.delta_ci_low - tol) | (r.delta_abs > r.delta_ci_high + tol)).any())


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
        other_u = ("unit" in res and isinstance(r.get("unit"), str) and isinstance(res.iloc[0].get("unit"), str)
                   and r.get("unit") != res.iloc[0].get("unit"))
        if other_u:                    # a different quantity: unscaled, with its unit
            pct_o = _pct_unit(r.unit)
            est_c = _other_unit(r.estimate, r.unit)
            ci = "" if _isnan(r.ci_low) or res.attrs.get("few_clusters") else \
                f"{_plain(r.ci_low, pct_o, r.estimate)} to {_plain(r.ci_high, pct_o, r.estimate)}"
        else:
            est_c = _fmt(r.estimate, kind, rate_scale, rate_unit)
        cells = [f"{r.scenario}{flag}", est_c, ci]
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
                  "[indeterminate] CI overlaps ±m. When the point lies outside its own CI, the class needs the "
                  "percentile CI and the basic (bias-reflected) CI both on the same side of ±m. Without bootstrap only point changes ≥ m are marked. "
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
        "bottom": "Bottom line", "baseline": "Baseline definition",
        "range": "Spread across the recommended definitions (different purposes, not uncertainty about one number)",
        "range_all": "Range across single alternatives (one decision changed at a time) that change the result or are unresolved, including options the rationale rules out",
        "n_matter": "Decisions that change the result", "n_unres": "Unresolved (CI of the change crosses ±materiality)",
        "n_point": "Possibly important, uncertainty not assessed", "to": "to",
        "material": "Decisions that change the result",
        "indeterminate": "Unresolved: the CI of the change crosses ±materiality (more data or a narrower question would settle it)",
        "no_threshold": "Changes compared without a materiality threshold (set one to classify them)",
        "no_m": "No materiality threshold set: decisions are listed by size but not classified",
        "m_basis": "basis", "m_nobasis": "basis not stated",
        "range_nc": "Range across single alternatives (one decision changed at a time; not classified), including options the rationale rules out",
        "decided": "decided", "near_m": "near the threshold", "approx": "approximated", "rec_in_card": "each has a recommendation in its card", "rec_in_card1": "it has a recommendation in its card",
        "rec_arrow": "recommended", "zoom": "zoomed to ±3 × materiality",
        "tree_sub": "How the decisions that matter combine: each path ends in the result of that full definition; coloured paths are the ones recommended for each purpose.",
        "forest_sub": "How much each alternative moves the result vs the reference, with its 95% CI. Sorted by group, then by size.", "not_decided": "not decided (no recommendation recorded); reference used", "rec_all": "recommended for every purpose", "by_purpose": "differs by purpose, see the recommended definitions above",
        "alt_diff": "Alternatives that measure a different quantity, not compared", "others_ref": "other decisions at the reference",
        "certainty": "certainty", "basis_w": "basis", "low_cert": "recommended with low certainty",
        "boot": "percentile bootstrap, {b} resamples, paired across scenarios", "clusters": "{k} clusters",
        "warn50": "fewer than 50 clusters: intervals tend to be too narrow and classes anti-conservative",
        "analytic": "analytic CI, assumes independent units", "no_ci": "no CI without a bootstrap",
        "same_as_ref": "same as the reference definition",
        "differs": "differs from the reference in",
        "defaulted": "no recommendation recorded, reference used for",
        "not_computable": "could not be computed",
        "boot_failed": "bootstrap replicates failed",
        "path_rec": "Path recommended for", "off_tree": "plus recommended changes outside the tree",
        "rec_value": "recommended value",
        "or": "or", "leaf": "", "pp": "pp", "why": "Why",
        "uncert": "Uncertainty", "rank_was": "rank {a} to {b}", "ref_lbl": "Reference definition", "rank_col": "Rank", "overall_lines": "Overall: {a} reference, {b} recommended", "rec_lbl": "Recommended definition", "cmp_head": "What the recommended definition does to the comparison", "cmp_rank": "Ranking: Spearman correlation with the reference ranking {rho:.2f}; {q} of {n} units change quartile; {t} enter the top quartile and as many leave it", "cmp_few": "Ranking: only {n} units with a value under both definitions, too few to compare rankings", "cmp_dropped": "{k} other units have no value under one of the definitions and are left out of the ranking", "cmp_const": "Ranking: the values are all equal under one of the definitions, so the rankings cannot be compared", "cmp_lost": "{k} units have a value under the reference but none under the recommended definition: {u}", "cmp_yes": "beyond chance", "cmp_no": "within chance", "cmp_floor_intro": "Decisions that remove records, one at a time against the reference, compared with chance: the same number of records removed at random", "cmp_dec": "Decision", "cmp_shift": "Shift", "cmp_floor": "Shift by chance (95% range)", "cmp_ratio": "Times the top of the chance range", "cmp_floor_note": "A decision changes the comparison beyond chance only if its shift is above the upper end of the chance range (ratio above 1). A shift within chance does not change the comparison, whatever its class; a shift beyond chance changes it only if it is also material.", "outside": "for some decisions the estimate lies outside its own bootstrap CI (typical of a mean absolute shift, which noise inflates); these are classed only where both the percentile CI and the bias-reflected (basic) CI fall on the same side of the materiality", "per_dec": "classes are made one decision at a time and are not adjusted for the number of decisions compared",
        "few_note": "too few clusters for reliable intervals: no CIs or classes shown",
        "negligible": "Decisions that do not change the result", "not_compared": "Different quantity (not compared)",
        "not_evaluable": "Could not be computed", "not_checkable": "Cannot be checked in these data",
        "point_only": "Possibly important: point change at least the materiality, uncertainty not assessed",
        "point_small": "Point change below the materiality, uncertainty not assessed",
        "question": "Question", "choice": "Alternative",
        "result": "Result", "change": "Change", "change_ref": "Change vs reference", "ci": "{lv} CI", "m": "materiality",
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
        "tree_note": "Decisions not shown in the tree are at the reference on every path; each recommended definition, in full, is in the bottom line"
    },
    "he": {
        "bottom": "שורה תחתונה", "baseline": "הגדרת הבסיס",
        "range": "פער בין ההגדרות המומלצות (מטרות שונות, לא אי ודאות לגבי מספר אחד)",
        "range_all": "טווח בין חלופות בודדות (החלטה אחת שונתה בכל פעם) שמשנות או לא מוכרעות, כולל אפשרויות שהנימוק פוסל",
        "n_matter": "החלטות שמשנות את התוצאה", "n_unres": "לא מוכרעות: רווח הסמך של השינוי חוצה את סף המהותיות",
        "n_point": "אולי חשובות, אי הוודאות לא הוערכה", "to": "עד",
        "material": "החלטות שמשנות את התוצאה",
        "indeterminate": "לא מוכרע: רווח הסמך של השינוי חוצה את סף המהותיות, ויותר נתונים או שאלה צרה יותר יכריעו",
        "no_threshold": "שינויים שהושוו בלי סף מהותיות, וצריך לקבוע סף כדי לסווג אותם",
        "no_m": "לא נקבע סף מהותיות: ההחלטות מסודרות לפי גודל אבל לא מסווגות",
        "m_basis": "בסיס", "m_nobasis": "הבסיס לא צוין",
        "range_nc": "טווח בין חלופות בודדות (החלטה אחת שונתה בכל פעם, בלי סיווג), כולל אפשרויות שהנימוק פוסל",
        "decided": "הוחלט", "near_m": "קרוב לסף", "approx": "בקירוב", "rec_in_card": "לכל אחת יש המלצה בכרטיס שלה", "rec_in_card1": "יש לה המלצה בכרטיס שלה",
        "rec_arrow": "מומלץ", "zoom": "מוגדל ל-±3 × סף המהותיות",
        "tree_sub": "איך ההחלטות שמשנות את התוצאה מצטרפות: כל מסלול מסתיים בתוצאה של ההגדרה המלאה; המסלולים הצבעוניים הם המומלצים לכל מטרה.",
        "forest_sub": "כמה כל חלופה מזיזה את התוצאה לעומת הייחוס, עם רווח סמך 95%. ממוין לפי קבוצה ואז לפי גודל.", "not_decided": "לא הוחלט (לא נרשמה המלצה); נעשה שימוש בייחוס", "rec_all": "מומלץ לכל המטרות", "by_purpose": "שונה לפי המטרה, ראו את ההגדרות המומלצות למעלה",
        "alt_diff": "חלופות שמודדות מדד אחר, לא מושוות", "others_ref": "שאר ההחלטות לפי הייחוס",
        "certainty": "ודאות", "basis_w": "בסיס", "low_cert": "הומלץ בוודאות נמוכה",
        "boot": "bootstrap אחוזוני, {b} דגימות, מזווגות בין התרחישים", "clusters": "{k} אשכולות",
        "warn50": "פחות מ-50 אשכולות: רווחי הסמך נוטים להיות צרים מדי והסיווג מקל מדי",
        "analytic": "רווח סמך אנליטי, בהנחה של יחידות בלתי תלויות", "no_ci": "אין רווח סמך בלי bootstrap",
        "same_as_ref": "זהה להגדרת הייחוס",
        "differs": "שונה מהייחוס ב",
        "defaulted": "לא נרשמה המלצה, ולכן נלקח הייחוס עבור",
        "not_computable": "לא ניתן לחישוב",
        "boot_failed": "דגימות bootstrap שנכשלו",
        "path_rec": "מסלול מומלץ עבור", "off_tree": "ועוד שינויים מומלצים מחוץ לעץ",
        "rec_value": "ערך מומלץ",
        "or": "או", "leaf": "תוצאה: ", "pp": "נק' אחוז", "why": "למה",
        "uncert": "אי ודאות", "rank_was": "ממקום {a} למקום {b}", "ref_lbl": "הגדרת הייחוס", "rank_col": "מקום בדירוג", "overall_lines": "כלל היחידות: {a} בייחוס, {b} במומלצת", "rec_lbl": "ההגדרה המומלצת", "cmp_head": "מה ההגדרה המומלצת עושה להשוואה", "cmp_rank": "דירוג: מתאם Spearman עם הדירוג בהגדרת הייחוס {rho:.2f}; {q} מתוך {n} יחידות עוברות רבעון; {t} נכנסות לרבע העליון ואותו מספר יוצאות ממנו", "cmp_few": "דירוג: רק {n} יחידות עם ערך בשתי ההגדרות, מעט מדי כדי להשוות דירוגים", "cmp_dropped": "{k} יחידות נוספות בלי ערך באחת ההגדרות ולא נכללות בדירוג", "cmp_const": "דירוג: כל הערכים שווים באחת ההגדרות, ולכן אי אפשר להשוות דירוגים", "cmp_lost": "{k} יחידות עם ערך בהגדרת הייחוס ובלי ערך בהגדרה המומלצת: {u}", "cmp_yes": "מעבר למקרה", "cmp_no": "בתוך טווח המקרה", "cmp_floor_intro": "החלטות שמוציאות רשומות, כל אחת לבד מול הייחוס, בהשוואה למקרה: הוצאה אקראית של אותו מספר רשומות", "cmp_dec": "החלטה", "cmp_shift": "הזזה", "cmp_floor": "הזזה במקרה (טווח 95%)", "cmp_ratio": "פי כמה מהקצה העליון של המקרה", "cmp_floor_note": "החלטה משנה את ההשוואה מעבר למקרה רק אם ההזזה שלה גבוהה מהקצה העליון של טווח המקרה (יחס מעל 1). הזזה בתוך טווח המקרה לא משנה את ההשוואה, יהיה הסיווג שלה אשר יהיה; הזזה מעבר למקרה משנה אותה רק אם היא גם מהותית.", "outside": "בחלק מההחלטות האומדן נמצא מחוץ לרווח הסמך שלו עצמו (אופייני לממוצע של הזזות מוחלטות, שהרעש מנפח), ולכן הן מסווגות רק כשגם רווח הסמך וגם רווח הסמך המשוקף סביב האומדן (שמתקן את ההטיה) נמצאים באותו צד של סף המהותיות", "per_dec": "הסיווג נעשה לכל החלטה בנפרד, בלי תיקון למספר ההחלטות שהושוו",
        "few_note": "מעט מדי אשכולות לרווחי סמך אמינים: לא מוצגים רווחי סמך וסיווגים",
        "negligible": "החלטות שלא משנות את התוצאה", "not_compared": "מדד אחר, לא מושווה",
        "not_evaluable": "לא ניתן לחישוב", "not_checkable": "לא ניתן לבדיקה בנתונים האלה",
        "point_only": "אולי חשוב: שינוי נקודתי בגודל סף המהותיות לפחות, אי הוודאות לא הוערכה",
        "point_small": "שינוי נקודתי מתחת לסף המהותיות, אי הוודאות לא הוערכה",
        "question": "שאלה", "choice": "חלופה",
        "result": "תוצאה", "change": "שינוי", "change_ref": "שינוי לעומת הייחוס", "ci": "רווח סמך {lv}", "m": "סף מהותיות",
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
        "tree_note": "החלטות שלא מופיעות בעץ קבועות על הייחוס בכל מסלול; כל הגדרה מומלצת מופיעה במלואה בשורה התחתונה"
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
        d = it.get("dimension")
        seen.update(d if isinstance(d, (list, tuple)) else [d])
    keys = list(DIMENSIONS) + (list(CROSS_CUTTING) if cross_cutting else [])
    return [k for k in keys if k not in seen]


def _dim_label(k):
    return _pick((DIMENSIONS.get(k) or CROSS_CUTTING.get(k) or {"en": str(k)}))


_GROUP_ORDER = ["material", "indeterminate", "point_only", "no_threshold", "negligible", "point_small", "not_compared",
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
    """Plain-language label of an option. Labels may be {opt: text}, {opt: {"en":..,"he":..}}
    or {"en": {opt: text}, "he": {opt: text}}; a missing translation falls back to English."""
    m = forks.get(f, {}).get("labels", {}) or {}
    if isinstance(m, dict) and any(k in m for k in _TXT) and all(isinstance(v, dict) for v in m.values()):
        cur, en = m.get(_LANG[0]) or {}, m.get("en") or {}
        v = cur[opt] if opt in cur else en.get(opt, opt)
    else:
        v = m.get(opt, opt) if isinstance(m, dict) else opt
    return str(_pick(v))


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


def _rec_meta(forks, f, purpose):
    """(basis, certainty) recorded with a recommendation, or ('', '')."""
    v = forks.get(f, {}).get("recommend", {}).get(purpose)
    if isinstance(v, dict):
        return _pick(v.get("basis", "")) or "", _pick(v.get("certainty", "")) or ""
    return "", ""


def recommended_config(forks: dict, purpose: str, base: dict) -> dict:
    """Configuration recommended for a purpose: each fork's recommendation, else the reference."""
    return {f: (_recommend(forks, f, purpose)[0] if _recommend(forks, f, purpose)[0] is not None else base[f])
            for f in forks}


def estimate_config(data, compute: Callable, cfg: dict, kind: str = "proportion", bootstrap: int = 0,
                    resample: Callable | None = None, seed: int = 0, level: float = 0.95,
                    info: dict | None = None):
    """Estimate (and percentile bootstrap CI) of one configuration. Returns (est, lo, hi, unit).
    If the configuration cannot be computed, returns NaNs and sets info["note"]. With a
    bootstrap, info["boot_valid"] is the number of usable replicates; if none are usable
    the CI is NaN (never the analytic CI silently), and failed replicates are noted."""
    info = {} if info is None else info
    try:
        out = compute(data, cfg)
    except NotEvaluable as e:
        info["note"] = f"not evaluable: {e}"
        return math.nan, math.nan, math.nan, None
    est = _estimate(out, kind)
    lo, hi = _analytic_ci(out, kind, level)
    num = out.get("numerator")
    if (kind in ("proportion", "rate") and num is not None and math.isfinite(num)
            and abs(num - round(num)) > 1e-9):
        lo = hi = math.nan             # analytic CI not valid for a non-integer count
        info["note"] = "non-integer numerator: analytic CI not valid, use bootstrap"
    if bootstrap and resample is not None:
        info.pop("note", None)
        rng = np.random.default_rng(seed)
        vals = []
        for _ in range(bootstrap):
            try:
                v = _estimate(compute(resample(data, rng), cfg), kind)
            except NotEvaluable:
                continue
            if not _isnan(v):
                vals.append(v)
        info["boot_valid"] = len(vals)
        a = (1 - level) / 2 * 100
        if vals:
            lo, hi = np.percentile(vals, a), np.percentile(vals, 100 - a)
        else:
            lo = hi = math.nan
        if len(vals) < bootstrap:
            info["note"] = f"{bootstrap - len(vals)} of {bootstrap} bootstrap replicates failed: CI conditional on success"
    return est, lo, hi, out.get("unit")


def _group(r, materiality, has_dci, few):
    if str(r.note).startswith("not evaluable"):
        return "not_evaluable"
    if _isnan(r.delta_abs):
        return "not_compared"
    if materiality is None:
        return "no_threshold"
    cls = classify(r.delta_abs, r.get("delta_ci_low"), r.get("delta_ci_high"), materiality, has_dci and not few)
    if cls == "":
        return "point_small"            # no CI and the point change is below the materiality
    if cls.startswith("material"):
        return "material"
    if cls.startswith("negligible"):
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


def _num(x, scale, pct, ref=None):
    """An estimate in the metric's unit. Non-percentages get three significant digits of ref
    (the estimate), so an estimate and its CI bounds share the same decimals."""
    if _isnan(x):
        return ""
    if pct:
        return f"{100 * x:.1f}%"
    r = abs((x if ref is None or _isnan(ref) else ref) * scale)
    nd = max(0, 2 - int(math.floor(math.log10(r)))) if r else 2
    return f"{x * scale:,.{nd}f}"


def _dnum(x, scale, pct, nd=None):
    """Signed change; pp for proportions. nd fixes the decimals (to align a change and its CI)."""
    if _isnan(x):
        return ""
    if pct:
        v = 100 * x
        pp = _TXT.get(_LANG[0], _TXT["en"])["pp"]
        nd = nd if nd is not None else (2 if abs(v) < 0.1 else 1)
        if round(v, nd) == 0:
            v = 0.0
        return f"{v:+.{nd}f} {pp}"
    if nd is not None:
        return f"{x * scale:+.{nd}f}"
    return f"{x * scale:+.3g}"


def _dci(d, lo, hi, scale, pct, T, nd=None):
    """Change with its CI, all with the same number of decimals."""
    if nd is None and pct:
        vals = [abs(100 * v) for v in (d, lo, hi) if not _isnan(v)]
        nd = 2 if vals and min(vals) < 0.1 and max(vals) < 1 else 1
    elif nd is None:                   # three significant digits of the largest, same decimals for all
        vals = [abs(v * scale) for v in (d, lo, hi) if not _isnan(v)]
        big = max(vals) if vals else 0
        nd = max(0, 2 - int(math.floor(math.log10(big)))) if big > 0 else 2
    if not _isnan(lo) and nd is not None:
        # more decimals while a bound would print identical to the change (looks like a zero-width CI)
        def zero(v):                   # a nonzero bound that prints as zero hides its sign
            return v != 0 and float(_dnum(v, scale, pct, nd).split()[0].replace(",", "")) == 0
        while nd < 4 and ((lo != d and _dnum(lo, scale, pct, nd) == _dnum(d, scale, pct, nd))
                          or (hi != d and _dnum(hi, scale, pct, nd) == _dnum(d, scale, pct, nd))
                          or zero(lo) or zero(hi)):
            nd += 1
    out = _dnum(d, scale, pct, nd)
    if not _isnan(lo):
        out += f" ({_dnum(lo, scale, pct, nd)} {T['to']} {_dnum(hi, scale, pct, nd)})"
    return out


def _mark_approx(forks, f, label, T):
    """Mark an approximated fork, unless its option label already says so."""
    return (forks.get(f, {}).get("status") == "approximated"
            and not any(w in str(label).lower() for w in ("approximat", "קירוב", "מקורב")))


def _near_nd(lo, hi, m, pct, scale=1.0, d=None):
    """If a CI bound lies within 10% of the materiality m (the class could flip with more
    resamples), the decimals needed to tell that bound from m in the displayed unit
    (pp, or scale for other metrics), starting from the usual decimals; else None."""
    if m is None or _isnan(lo) or _isnan(hi):
        return None
    b = min((lo, hi), key=lambda v: abs(abs(v) - m))
    if abs(abs(b) - m) >= 0.1 * m:
        return None
    f = 100 if pct else scale
    if pct:
        start = 2
    else:                              # the decimals _dci would use, then more if needed
        big = max(abs(v * f) for v in (lo, hi, d if d is not None and not _isnan(d) else lo))
        start = max(0, 2 - int(math.floor(math.log10(big)))) if big > 0 else 2
    for nd in range(start, start + 4):
        if round(abs(b) * f, nd) != round(m * f, nd):
            return nd
    return start + 3


def _plain(x, pct=False, ref=None):
    """A value in another unit, unscaled, with four significant digits of ref (the estimate)
    so an estimate and its CI bounds share the format. pct=True (the unit says "%") shows a
    share as a percentage."""
    ref = x if ref is None else ref
    if _isnan(x):
        return ""
    if pct:
        return f"{100 * x:.1f}%"
    nd = max(0, 3 - int(math.floor(math.log10(abs(ref))))) if ref else 2
    return f"{x:,.{nd}f}"


def _pct_unit(u):
    """A different unit is shown as a percentage only when it says so ("% of patients")."""
    return isinstance(u, str) and "%" in u


def _other_unit(e, u):
    """A value in a different unit, shown with its unit (see _plain)."""
    if _isnan(e):
        return ""
    return f"{_plain(e, _pct_unit(u))} ({u})" if _pct_unit(u) else f"{_plain(e)} {u}"


def _arrow(lang: str) -> str:
    """An arrow that points in the reading direction (arrows are not mirrored in right-to-left text)."""
    return "\u2190" if lang == "he" else "\u2192"


def _qa(q, a):
    return f"{q} {a}" if str(q).rstrip().endswith("?") else f"{q}: {a}"


def _ne_reason(note):
    n = str(note)
    return n.split("not evaluable:", 1)[1].split(";")[0].strip() if "not evaluable:" in n else ""


def decision_report(res: pd.DataFrame, forks: dict, title: str, materiality: float | None = None,
                    lang: str = "en", scale: float = 1.0, unit: str = "",
                    not_checkable: list[str] | None = None, tree: dict | None = None,
                    plot_path: str | None = None, purposes: dict | None = None,
                    recommended: dict | None = None, references: list[str] | None = None,
                    inventory: list | None = None, materiality_note: str | dict | None = None,
                    rec_info: dict | None = None) -> str:
    """Decision-first Markdown report.

    purposes: {key: label} of the purposes the metric may serve (e.g. {"burden": "Hospital
        burden", "risk": "Patient risk"}); recommended: {key: (est, lo, hi, unit)} for the
        recommended configuration of each purpose (report_bundle computes it); rec_info:
        {key: info dict from estimate_config}.
    materiality_note: why the materiality has this size (the decision it protects).
    Each fork may carry, set BEFORE looking at results:
        "rationale": {option: {"measures": ..., "use_when": ..., "cost": ...}}
        "convention": text with a verified citation
        "recommend": {purpose: {"option": ..., "why": ...}}
    Sections: bottom line (each recommended definition in full, the reference, the range
    across the recommended definitions, counts), a rationale card per decision that changes
    the result or is unresolved, decisions that do not change it (with the reason for the
    recommended option), different quantities, what cannot be computed or checked, the
    inventory, the decision tree, references.
    """
    _LANG[0] = _check_lang(lang)
    _validate_inventory(forks, inventory)
    T = _TXT[lang]
    kind = res.attrs.get("kind", "proportion")
    level = res.attrs.get("level", 0.95)
    ci_lab = T["ci"].format(lv=f"{level:.0%}")
    few = bool(res.attrs.get("few_clusters"))
    pct = kind == "proportion" or unit == "%"
    if unit == "%":
        scale = 100
    purposes = {k: _pick(v) for k, v in (purposes or {}).items()}
    recommended = recommended or {}
    rec_info = rec_info or {}
    base = res.iloc[0]
    base_unit = base.get("unit") if "unit" in res else None
    base_cfg = res.attrs.get("baseline", {})
    rk = ranked_decisions(res, forks, materiality)
    sfx = "" if pct else (f" {unit}" if unit else "")

    def same_unit(u):
        return u is None or base_unit is None or _isnan(base_unit) or u == base_unit

    def ci_txt(lo, hi, e=None):
        if few or _isnan(lo):
            return ""
        return f"; {ci_lab}: {_num(lo, scale, pct, e)} {T['to']} {_num(hi, scale, pct, e)}"

    L = [f"# {title}", "", f"## {T['bottom']}", ""]
    rec_vals = []
    for k, lab in purposes.items():
        if k not in recommended:
            continue
        e, lo, hi, u = recommended[k]
        info = rec_info.get(k, {})
        if _isnan(e):
            val = f"{T['not_computable']} ({_ne_reason(info.get('note', '')) or info.get('note', '')})"
        else:
            if not same_unit(u):
                ci = "" if few or _isnan(lo) else (f"; {ci_lab}: {_plain(lo, _pct_unit(u), e)} {T['to']} "
                                                   f"{_plain(hi, _pct_unit(u), e)}" + ("" if _pct_unit(u) else f" {u}"))
                val = f"{_other_unit(e, u)}{ci} ({T['diff_q']})"
            else:
                val = f"{_num(e, scale, pct)}{sfx}{ci_txt(lo, hi, e)}"
                rec_vals.append(e)
            if info.get("note") and not _isnan(e):
                val += f" ({info['note']})"
        L.append(f"- **{T['recommended']} {lab}**: {val}")
        cfg = recommended_config(forks, k, base_cfg)
        diffs = [f"{_question(forks, f)} {_olabel(forks, f, cfg[f])}" if str(_question(forks, f)).rstrip().endswith("?")
                 else f"{_question(forks, f)}: {_olabel(forks, f, cfg[f])}"
                 for f in forks if cfg[f] != base_cfg.get(f)]
        L.append(f"  - {T['differs']}: " + "; ".join(diffs) if diffs else f"  - {T['same_as_ref']}")
        dflt = [_question(forks, f) for f in forks if _recommend(forks, f, k)[0] is None]
        if dflt:
            L.append(f"  - {T['defaulted']}: " + "; ".join(dflt))
        for f in forks:
            v_ = forks[f].get("recommend", {}).get(k)
            if isinstance(v_, dict) and v_.get("note"):
                L.append(f"  - {_pick(v_['note'])}")
        low = [_question(forks, f) for f in forks if str(_rec_meta(forks, f, k)[1]).strip().lower() in ("low", "נמוכה")]
        if low:
            L.append(f"  - {T['low_cert']}: " + "; ".join(low))
    L.append(f"- **{T['reference']}**: {_num(base.estimate, scale, pct)}{sfx}{ci_txt(base.ci_low, base.ci_high, base.estimate)}")
    nc = rk[rk.group == "not_compared"]
    for f in dict.fromkeys(nc.fork):
        recs = {_recommend(forks, f, k)[0] for k in purposes} - {None}
        if len(recs) == 1:
            chosen = f"{_olabel(forks, f, next(iter(recs)))} ({T['rec_all']})"
        elif recs:
            chosen = f"{T['by_purpose']}"
        else:
            chosen = None
        alts = []
        for _, r in nc[nc.fork == f].iterrows():
            u = r.get("unit") if "unit" in r else None
            v = _other_unit(r.estimate, u) if isinstance(u, str) else _num(r.estimate, scale, pct)
            alts.append(f"{r.alternative}: {v}")
        head = (f"{T['decided']}: {chosen}" if chosen else
                f"{T['not_decided']}: {_olabel(forks, f, base_cfg.get(f))}")
        L.append(f"- **{_question(forks, f)}** {head}. {T['alt_diff']}: " + "; ".join(alts)
                 + f" ({T['others_ref']})")
    if purposes:
        if len(rec_vals) > 1 and _num(min(rec_vals), scale, pct) != _num(max(rec_vals), scale, pct):
            L.append(f"- **{T['range']}**: {_num(min(rec_vals), scale, pct)} {T['to']} {_num(max(rec_vals), scale, pct)}{sfx}")
    else:
        rel = rk[rk.group.isin(["material", "indeterminate", "point_only", "no_threshold"])]
        ests = [base.estimate] + rel.estimate.dropna().tolist()
        classified = rel.group.isin(["material", "indeterminate"]).any()
        if len(ests) > 1:
            lab_r = T["range_all"] if classified else T["range_nc"]
            L.append(f"- **{lab_r}**: {_num(min(ests), scale, pct)} {T['to']} {_num(max(ests), scale, pct)}{sfx}")
    mat_f = set(rk.loc[rk.group == "material", "fork"])
    ind_f = set(rk.loc[rk.group == "indeterminate", "fork"]) - mat_f
    pt_f = set(rk.loc[rk.group == "point_only", "fork"]) - mat_f - ind_f
    if materiality is None:
        L.append(f"- **{T['no_m']}**")
    else:
        mn = _pick(materiality_note) if materiality_note else T["m_nobasis"]
        cnt = f"- **{T['n_matter']}**: {len(mat_f)}; **{T['n_unres']}**: {len(ind_f)}"
        if ind_f and purposes and all(_recommend(forks, f, k)[0] is not None for f in ind_f for k in purposes):
            cnt += f" ({T['rec_in_card'] if len(ind_f) > 1 else T['rec_in_card1']})"
        if pt_f:
            cnt += f"; **{T['n_point']}**: {len(pt_f)}"
        cnt += (f"; **{T['m']}**: {_dnum(materiality, scale, pct).lstrip('+')}{sfx} "
                + (f"({T['m_basis']}: {mn})" if materiality_note else f"({T['m_nobasis']})"))
        L.append(cnt)
    B = res.attrs.get("bootstrap", 0)
    k_cl = res.attrs.get("n_clusters")
    if B:
        parts = [T["boot"].format(b=B)] + ([T["clusters"].format(k=k_cl)] if k_cl is not None else [])
        if few:
            parts.append(T["few_note"])
        else:
            if k_cl is not None and k_cl < WARN_CLUSTERS:
                parts.append(T["warn50"])
            if materiality is not None:
                parts.append(T["per_dec"])
                if _outside_ci(res):
                    parts.append(T["outside"])
    else:
        parts = [T["analytic"] if kind not in ("ratio", "statistic") else T["no_ci"]]
    L.append(f"- **{T['uncert']}**: " + "; ".join(parts))
    if plot_path:
        L += ["", f"![]({plot_path})"]

    def card(f, rows, head="###"):
        """Rationale card for one decision: every option, what it measures, when it is right,
        what it costs, its result; the recommendation per purpose; the convention."""
        out = [f"{head} {_question(forks, f)}", ""]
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
                if str(r.note).startswith("not evaluable"):
                    est, d = "", f"{T['not_computable']}: {_ne_reason(r.note)}"
                else:
                    est = _num(r.estimate, scale, pct)
                    if _isnan(r.delta_abs):
                        u = r.get("unit") if "unit" in r else None
                        if isinstance(u, str):
                            est = _other_unit(r.estimate, u)
                        d = T["diff_q"]
                    else:
                        lo_, hi_ = (np.nan, np.nan) if few else (r.get("delta_ci_low"), r.get("delta_ci_high"))
                        nd_n = _near_nd(lo_, hi_, materiality, pct, scale, r.delta_abs)
                        d = _dci(r.delta_abs, lo_, hi_, scale, pct, T, nd=nd_n)
                        if nd_n is not None:
                            d += f"; {T['near_m']}"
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
            b_, c_ = _rec_meta(forks, f, k)
            meta = "; ".join(x for x in ((f"{T['basis_w']}: {b_}" if b_ else ""), (f"{T['certainty']}: {c_}" if c_ else "")) if x)
            out.append(f"- **{T['rec_for']} {purposes[k]}**: {_olabel(forks, f, o)}." + (f" {why}" if why else "")
                       + (f" ({meta})" if meta else ""))
        conv = _pick(forks.get(f, {}).get("convention", ""))
        if conv:
            out.append(f"- **{T['convention']}**: {conv}")
        note = _pick(forks.get(f, {}).get("status_note", ""))
        if note:
            out.append(f"- **{_pick(STATUS[forks[f].get('status', 'tested')])}**: {note}")
        if not has_rat and not recs:
            out.append(f"- {T['no_rationale']}")
        return out

    def why_cell(f):
        whys = {k: _recommend(forks, f, k)[1] for k in purposes}
        opts = {repr(_recommend(forks, f, k)[0]) for k in purposes}
        uniq = set(whys.values())
        if len(opts) <= 1 and len(uniq) == 1:      # same option and same reason for every purpose
            parts = [w for w in uniq if w]
        else:                          # different reasons: say which purpose each one is for
            parts = [f"{purposes[k]}: {w}" + ("" if w.rstrip().endswith(".") else ".") for k, w in whys.items() if w]
        conv = _pick(forks.get(f, {}).get("convention", ""))
        if conv:
            parts.append(f"{T['convention']}: {conv}")
        return " ".join(parts)

    carded = set()
    later_cards = []
    tree_done = [False]

    def put_tree():
        if tree and not tree_done[0]:
            L.extend(["", f"## {T['tree']}", "", tree_markdown(tree, forks, lang=lang, scale=scale, unit=unit,
                                                               kind=kind, purposes=purposes, recommended=recommended)])
        tree_done[0] = True

    for g in _GROUP_ORDER:
        sub = rk[rk.group == g]
        if sub.empty:
            continue
        if g not in ("material", "indeterminate", "point_only", "no_threshold"):
            put_tree()                 # the tree follows the decisions that matter
        L += ["", f"## {T[g]}", ""]
        if g in ("material", "indeterminate", "point_only", "no_threshold"):
            for f in dict.fromkeys(sub.fork):
                if f not in carded:
                    L += card(f, rk[rk.fork == f]) + [""]
                    carded.add(f)
        elif g in ("negligible", "point_small"):
            rec_cols = list(purposes)
            hdr = f"| {T['question']} | {T['choice']} | {T['change']} |" + "".join(
                f" {T['recommended']} {purposes[k]} |" for k in rec_cols) + f" {T['why']} |"
            L += [hdr, "|" + "---|" * (hdr.count("|") - 1)]
            for _, r in sub.iterrows():
                recs = "".join(f" {_olabel(forks, r.fork, _recommend(forks, r.fork, k)[0]) if _recommend(forks, r.fork, k)[0] is not None else ''} |"
                               for k in rec_cols)
                lo_, hi_ = (np.nan, np.nan) if few else (r.get("delta_ci_low"), r.get("delta_ci_high"))
                nd_n = _near_nd(lo_, hi_, materiality, pct, scale, r.delta_abs)
                d = _dci(r.delta_abs, lo_, hi_, scale, pct, T, nd=nd_n)
                if nd_n is not None:
                    d += f"; {T['near_m']}"
                alt = r.alternative + (f" ({T['approx']})" if _mark_approx(forks, r.fork, r.alternative, T) else "")
                L.append(f"| {r.question} | {alt} | {d} |{recs} {why_cell(r.fork)} |")
        else:
            L += [f"| {T['question']} | {T['choice']} | {T['result']} |", "|---|---|---|"]
            for _, r in sub.iterrows():
                if g == "not_evaluable":
                    val = _ne_reason(r.note)
                elif "unit" in r and isinstance(r.unit, str):
                    val = _other_unit(r.estimate, r.unit)
                else:
                    val = _num(r.estimate, scale, pct)
                L.append(f"| {r.question} | {r.alternative} | {val} |")
            for f in dict.fromkeys(sub.fork):
                if forks.get(f, {}).get("rationale") and f not in carded:
                    later_cards.append(f)
                    carded.add(f)
    put_tree()
    if later_cards:
        L += ["", f"## {T['why_header']}: {T['not_compared'].lower() if lang == 'en' else T['not_compared']}"]
    for f in later_cards:
        L += [""] + card(f, rk[rk.fork == f], head="###")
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
                rows.append((d or "", _question(forks, f), _pick(STATUS[m.get("status", "tested")]),
                             _pick(m.get("status_note", "")), ""))
        for it in inventory:
            dims = it.get("dimension")
            for d in (dims if isinstance(dims, (list, tuple)) else [dims]):
                rows.append((d or "", _pick(it.get("question", "")), _pick(STATUS[it.get("status", "not_tested")]),
                             _pick(it.get("reason", "")), _pick(it.get("direction", ""))))
        order = list(DIMENSIONS) + list(CROSS_CUTTING)
        rows.sort(key=lambda r: order.index(r[0]) if r[0] in order else len(order))
        for d, q, st, rs, dr in rows:
            L.append(f"| {_dim_label(d) if d else '?'} | {q} | {st} | {rs} | {dr} |")
        for d in check_inventory(forks, inventory):
            L.append(f"| {_dim_label(d)} | | **{T['missing_dim']}** | | |")
    if references:
        L += ["", f"## {T['refs']}", ""] + [f"- {x}" for x in references]
    return "\n".join(L)


def _check_lang(lang):
    if lang not in _TXT:
        raise ValueError(f"lang must be one of {sorted(_TXT)}, not {lang!r}")
    return lang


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
    keep = rk[rk.group.isin(["material", "indeterminate", "point_only", "no_threshold"])]
    if materiality is not None and "point_only" in set(keep.group):
        keep = keep[(keep.group != "point_only") | (keep.delta_abs.abs() >= materiality)]
    order = list(dict.fromkeys(keep.fork))[:max_forks]
    added = []
    if fill and len(order) < max_forks:
        rest = rk[rk.group.isin(["negligible", "point_only", "point_small", "no_threshold"]) & ~rk.fork.isin(order)]
        added = list(dict.fromkeys(rest.fork))[:max_forks - len(order)]
        order += added
    base = res.attrs["baseline"]
    fixed = [f for f in forks if f not in order]
    if not order:
        b = res.iloc[0]
        return {"forks": [], "fixed": fixed, "added": [], "base": base, "highlights": [],
                "root": {"leaf": (b.estimate, b.ci_low, b.ci_high, None), "path": {}, "skip": set()}}
    g = run_forks(data, compute, forks, baseline={k: base[k] for k in forks}, grid=order, subset=order,
                  kind=kind, bootstrap=bootstrap, resample=resample, seed=seed, progress=progress,
                  level=res.attrs.get("level", 0.95))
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
    highlights = []
    for k, lab in (purposes or {}).items():
        cfg = recommended_config(forks, k, base)
        highlights.append((_pick(lab), cfg, [f for f in fixed if cfg[f] != base[f]], k))
    return {"forks": best[1], "fixed": fixed, "added": added, "base": base, "base_unit": base_unit,
            "root": best[2], "highlights": highlights, "few_clusters": bool(g.attrs.get("few_clusters"))}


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


def _hl_marks(tree, n, forks, T, recommended=None, scale=1.0, pct=True):
    """Labels of the purposes whose recommended path passes through leaf n. When the
    recommendation also changes decisions outside the tree, the leaf is only the closest
    path, and the label says so and gives the value of the full recommended definition."""
    out = []
    for h in tree.get("highlights", []):
        lab, cfg = h[0], h[1]
        off = h[2] if len(h) > 2 else []
        if not _matches(n, cfg):
            continue
        if off:
            txt = f"{T['path_rec']} {lab} ({T['off_tree']}: " + "; ".join(
                _qa(_question(forks, f), _olabel(forks, f, cfg[f])) for f in off)
            key = h[3] if len(h) > 3 else None
            if recommended and key in recommended and not _isnan(recommended[key][0]):
                e, u = recommended[key][0], recommended[key][3]
                v = _other_unit(e, u) if u and u != tree.get("base_unit") else _num(e, scale, pct)
                txt += f"; {T['rec_value']}: {v}"
            out.append(txt + ")")
        else:
            out.append(f"{T['recommended']} {lab}")
    return out


def tree_markdown(tree: dict, forks: dict, lang: str = "en", scale: float = 1.0, unit: str = "",
                  kind: str = "proportion", purposes: dict | None = None,
                  recommended: dict | None = None) -> str:
    """Render a decision_tree() as an indented Markdown list; recommended paths and the
    reference are marked."""
    _LANG[0] = _check_lang(lang)
    T = _TXT[lang]
    pct = kind == "proportion" or unit == "%"
    if unit == "%":
        scale = 100
    base = tree["base"]
    L = []

    def walk(n, depth, path):
        ind = "  " * depth
        for f in n.get("irrelevant", []):
            L.append(f"{ind}- *{_question(forks, f)}: {T['irrelevant']}*")
        if "leaf" in n:
            e, lo, hi, u = n["leaf"]
            if _isnan(e):
                L.append(f"{ind}- *{T['not_computable']}*")
                return
            if u and u != tree.get("base_unit"):              # different quantity
                ci = "" if _isnan(lo) or tree.get("few_clusters") else f" ({_plain(lo, _pct_unit(u), e)} {T['to']} {_plain(hi, _pct_unit(u), e)})"
                L.append(f"{ind}- {T['leaf']}**{_other_unit(e, u)}**{ci} [{T['diff_q']}]"
                         + (f" ← {'; '.join(_hl_marks(tree, n, forks, T, recommended, scale, pct))}"
                            if _hl_marks(tree, n, forks, T, recommended, scale, pct) else ""))
                return
            ci = "" if _isnan(lo) or tree.get("few_clusters") else f" ({_num(lo, scale, pct, e)} {T['to']} {_num(hi, scale, pct, e)})"
            other = ""
            marks = _hl_marks(tree, n, forks, T, recommended, scale, pct)
            if _matches(n, base):
                marks.append(T["ref_mark"])
            mark = f" ← {'; '.join(marks)}" if marks else ""
            L.append(f"{ind}- {T['leaf']}**{_num(e, scale, pct)}**{ci}{other}{mark}")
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
        if tree.get("highlights"):
            L += ["", T["tree_note"]]
    return "\n".join(L)


# ----- forest plot

_HEB = __import__("re").compile(r"[֐-׿]")


_NATIVE_BIDI = []


def _native_bidi() -> bool:
    """True if matplotlib lays out right-to-left text itself (3.11 and later). Decided by
    version once per process; override with the environment variable MDA_NATIVE_BIDI=0 or 1."""
    if not _NATIVE_BIDI:
        import os
        env = os.environ.get("MDA_NATIVE_BIDI")
        if env in ("0", "1"):
            _NATIVE_BIDI.append(env == "1")
        else:
            import matplotlib
            major, minor = (int(x) for x in matplotlib.__version__.split(".")[:2])
            _NATIVE_BIDI.append((major, minor) >= (3, 11))
    return _NATIVE_BIDI[0]


def _rtl(s: str) -> str:
    """Visual order for right-to-left text in matplotlib: nothing to do when matplotlib
    handles bidirectional text itself (3.11+); otherwise python-bidi if installed, else a
    built-in fallback."""
    if not _HEB.search(s) or _native_bidi():
        return s
    try:
        from bidi.algorithm import get_display
        return get_display(s)
    except ImportError:
        import re
        mirror = str.maketrans("()[]{}<>", ")(][}{><")
        heb = "\u0590-\u05FF"
        runs = re.findall(f"[{heb}\\s\"'\u05f3\u05f4]+|[^{heb}\\s]+", s)
        items = []                       # (text, is_ltr) in logical order
        for r in runs:
            m = re.match(r"^(.*?)([$\u20aa\u20ac]?[A-Za-z0-9](?:.*[A-Za-z0-9%])?)(.*)$", r) if not _HEB.search(r) else None
            if m:
                # neutral characters at the edges of a left-to-right run (e.g. "-" in "ב-2020",
                # "?" in "A?") take the paragraph direction, as in the Unicode bidi algorithm
                items += [(m.group(1), False), (m.group(2), True), (m.group(3), False)]
            else:
                items.append((r, False))
        items = [x for x in items if x[0]]
        merged = []                      # "90 days": consecutive LTR runs stay one run
        for t, ltr in items:
            if ltr and len(merged) >= 2 and merged[-1][0].isspace() and merged[-2][1]:
                sp = merged.pop()[0]
                merged[-1] = (merged[-1][0] + sp + t, True)
            else:
                merged.append((t, ltr))
        items = merged
        out = []
        for t, ltr in reversed(items):
            out.append(t if ltr else t[::-1].translate(mirror))
        return "".join(out)


# Chart colours: a validated categorical palette for identity, neutral greys for structure,
# text in text inks (never the series colour).
_C = {"blue": "#257de0", "orange": "#f47230", "aqua": "#00b894", "violet": "#6a4ce2",
      "grey": "#9c9c9c", "grey_dark": "#5f5e5a", "text": "#191919", "text2": "#666666",
      "grid": "#e6e6e6", "band": "#eef3fb", "surface": "#ffffff"}


def _tint(hex_, a=0.16):
    """A light tint of a series colour, for a fill behind text in text ink."""
    r, g, b = (int(hex_[i:i + 2], 16) for i in (1, 3, 5))
    return "#{:02x}{:02x}{:02x}".format(*(round(255 - (255 - c) * a) for c in (r, g, b)))


def _style_axes(a_):
    for sp in ("top", "right", "left"):
        a_.spines[sp].set_visible(False)
    a_.spines["bottom"].set_color(_C["grid"])
    a_.tick_params(colors=_C["text2"], length=0, labelsize=8.5)
    a_.grid(axis="x", color=_C["grid"], lw=0.8)
    a_.set_axisbelow(True)


def forest_plot(res: pd.DataFrame, forks: dict, path: str, materiality: float | None = None,
                lang: str = "en", scale: float | None = None, unit: str = "", max_rows: int = 15,
                title: str | None = None) -> str:
    """PNG of every alternative's change vs the reference with its paired CI, sorted like the
    report (decisions that matter on top), with the ±materiality band and each change
    labelled. Needs matplotlib."""
    _LANG[0] = lang
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    kind = res.attrs.get("kind", "proportion")
    pct = kind == "proportion" or unit == "%"
    s = 100 if pct else (scale or 1.0)
    T = _TXT[lang]
    rtl = lang == "he"
    few = bool(res.attrs.get("few_clusters"))
    rk = ranked_decisions(res, forks, materiality)
    rk = rk[rk.delta_abs.notna()].head(max_rows).iloc[::-1].reset_index(drop=True)
    colors = {"material": _C["blue"], "indeterminate": _C["orange"], "point_only": _C["orange"],
              "negligible": _C["grey"], "point_small": _C["grey"], "no_threshold": _C["grey_dark"]}
    lo_all = [v * s for v in list(rk.delta_abs) + ([] if few else list(rk.get("delta_ci_low", []))) if not _isnan(v)]
    hi_all = [v * s for v in list(rk.delta_abs) + ([] if few else list(rk.get("delta_ci_high", []))) if not _isnan(v)]
    extent = max([abs(v) for v in lo_all + hi_all] + [0])
    m_s = materiality * s if materiality is not None else None
    zoom = m_s is not None and extent > 8 * m_s       # the ±m band would be a sliver: add a zoomed panel
    h_fig = 0.6 * len(rk) + 2.2
    if zoom:
        fig, (ax, az) = plt.subplots(1, 2, figsize=(11, h_fig), dpi=150, sharey=True,
                                     gridspec_kw={"width_ratios": [2.4, 1], "wspace": 0.08})
        axes = [ax, az]
    else:
        fig, ax = plt.subplots(figsize=(9, h_fig), dpi=150)
        axes = [ax]
    fig.patch.set_facecolor(_C["surface"])
    for a_ in axes:
        _style_axes(a_)
        if m_s is not None:
            a_.axvspan(-m_s, m_s, color=_C["band"], zorder=0, lw=0)
        a_.axvline(0, color=_C["grey_dark"], lw=1, zorder=1)
        for i, r in rk.iterrows():
            c = colors.get(r.group, _C["grey"])
            if not few and not _isnan(r.get("delta_ci_low")):
                a_.plot([r.delta_ci_low * s, r.delta_ci_high * s], [i, i], color=c, lw=2.2,
                        solid_capstyle="round", zorder=2)
            near = not few and _near_nd(r.get("delta_ci_low"), r.get("delta_ci_high"), materiality, pct,
                                        s / (100 if pct else 1)) is not None
            a_.plot(r.delta_abs * s, i, "o", color=c, ms=8, zorder=3, mfc=_C["surface"] if near else c,
                    mew=2, mec=c)
    # direct value labels on the main panel, beside each point, in text ink
    span = (max(hi_all + [0]) - min(lo_all + [0])) or 1
    for i, r in rk.iterrows():
        hi_ = r.delta_ci_high * s if (not few and not _isnan(r.get("delta_ci_high"))) else r.delta_abs * s
        lo_ = r.delta_ci_low * s if (not few and not _isnan(r.get("delta_ci_low"))) else r.delta_abs * s
        right = r.delta_abs >= 0
        x = (hi_ if right else lo_) + (0.02 if right else -0.02) * span
        ax.text(x, i, _dnum(r.delta_abs, s / (100 if pct else 1), pct), fontsize=8,
                color=_C["text"] if r.group == "material" else _C["text2"],
                fontweight="bold" if r.group == "material" else "normal",
                ha="left" if right else "right", va="center", zorder=4)
    pad = 0.22 * span                  # room for the value labels
    band = [-1.15 * m_s, 1.15 * m_s] if m_s is not None and not zoom else [0]
    ax.set_xlim(min(lo_all + band) - pad, max(hi_all + band) + pad)
    xl = T["change_ref"] + (f" ({T['pp']})" if pct else (f" ({unit})" if unit else ""))
    ax.set_xlabel(_rtl(xl), color=_C["text2"], fontsize=9)
    if zoom:
        az.set_xlim(-3 * m_s, 3 * m_s)
        az.set_xlabel(_rtl(T["zoom"]), color=_C["text2"], fontsize=9)
        az.tick_params(axis="y", left=False)
        for i, r in rk.iterrows():
            v = r.delta_abs * s
            if abs(v) > 3 * m_s:       # off-scale in the zoom: arrow at the edge
                az.plot(2.7 * m_s * np.sign(v), i, ">" if v > 0 else "<", color=colors.get(r.group, _C["grey"]),
                        ms=8, zorder=4)
    ax.set_yticks(range(len(rk)))
    import textwrap
    ax.set_yticklabels(["\n".join(_rtl(x) for x in textwrap.wrap(
                            f"{q} {_arrow(lang)} {a}" + (f" ({T['approx']})" if _mark_approx(forks, f_, a, T) else ""), 46))
                        for q, a, f_ in zip(rk.question, rk.alternative, rk.fork)], fontsize=8.5, color=_C["text"])
    ax.set_ylim(-0.7, len(rk) - 0.3)
    lg = T["lg"]
    present = set(rk.group)
    spec = [({"material"}, _C["blue"], lg[0]), ({"indeterminate", "point_only"}, _C["orange"], lg[1]),
            ({"negligible", "point_small"}, _C["grey"], lg[2]), ({"no_threshold"}, _C["grey_dark"], T["change"])]
    h = [Line2D([], [], color=c, marker="o", lw=2.2, ms=7, label=_rtl(lb)) for gs, c, lb in spec if gs & present]
    if materiality is not None:
        h.append(Patch(color=_C["band"], label=_rtl(f"±{T['m']} ({_dnum(materiality, s / (100 if pct else 1), pct).lstrip('+')})")))
        if not few and any(_near_nd(r.get("delta_ci_low"), r.get("delta_ci_high"), materiality, pct) is not None
                           for _, r in rk.iterrows()):
            h.append(Line2D([], [], color=_C["grey"], marker="o", mfc=_C["surface"], mew=2, lw=0, label=_rtl(T["near_m"])))
    top = 1 - 0.95 / h_fig
    if title:
        fig.text(0.99 if rtl else 0.01, 1 - 0.18 / h_fig, _rtl(title), fontsize=12, fontweight="bold",
                 color=_C["text"], ha="right" if rtl else "left", va="top")
        fig.text(0.99 if rtl else 0.01, 1 - 0.48 / h_fig, _rtl(T["forest_sub"]), fontsize=9, color=_C["text2"],
                 ha="right" if rtl else "left", va="top")
    fig.legend(handles=h, fontsize=8, loc="lower center", ncol=len(h), frameon=False,
               bbox_to_anchor=(0.5, 0.0), labelcolor=_C["text2"])
    fig.tight_layout(rect=(0, 0.35 / h_fig, 1, top if title else 1 - 0.1 / h_fig))
    fig.canvas.draw()                  # make room for the longest label (tight_layout may not with two panels)
    rend = fig.canvas.get_renderer()
    w_lab = max((t.get_window_extent(rend).width for t in ax.get_yticklabels()), default=0) / fig.dpi
    left = min(0.55, (w_lab + 0.25) / fig.get_figwidth())
    fig.subplots_adjust(left=max(fig.subplotpars.left, left))
    fig.savefig(path, facecolor=_C["surface"])
    plt.close(fig)
    return path


def tree_plot(tree: dict, forks: dict, path: str, lang: str = "en", scale: float = 1.0, unit: str = "",
              kind: str = "proportion", materiality: float | None = None, title: str | None = None) -> str:
    """PNG of a decision_tree(): decisions as nodes, options on the branches (in decision
    order, never sorted by value), results at the leaves. The path recommended for each
    purpose is drawn in its own colour; the reference definition is outlined in gray and
    labelled as a reference, not a recommendation. Needs matplotlib."""
    _LANG[0] = _check_lang(lang)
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
    hl = [(h[0], h[1], col, h[2] if len(h) > 2 else [])
          for h, col in zip(tree.get("highlights", []), [_C["blue"], _C["orange"], _C["aqua"], "#f2a600"])]
    rtl = lang == "he"
    sx = -2.1 if rtl else 2.1          # horizontal space per decision level (room for labels)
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
    fig, ax = plt.subplots(figsize=(5.0 * (depth_max + 1) + 3.0, 0.7 * n_leaf + 2.2 + (1.3 if title else 0)), dpi=150)

    def colours(n):
        return [col for _, cfg, col, _o in hl if any(_matches(lf, cfg) for lf in _leaf_nodes(n))]

    for d0, y0, d1, y1, lab, ch in edges:
        cols = colours(ch)
        if cols:
            for k, col in enumerate(cols):
                off = (k - (len(cols) - 1) / 2) * 0.06
                ax.plot([sx * d0, sx * (d0 + 0.5), sx * (d0 + 0.5), sx * d1], [y0 + off, y0 + off, y1 + off, y1 + off],
                        color=col, lw=2.2, zorder=2)
        else:
            ax.plot([sx * d0, sx * (d0 + 0.5), sx * (d0 + 0.5), sx * d1], [y0, y0, y1, y1], color="#d6d6d6",
                    lw=1, zorder=1)
        ax.text(sx * (d0 + 0.53), y1 - 0.12, "\n".join(_rtl(x) for x in textwrap.wrap(lab, 17)), fontsize=9.5,
                ha="right" if rtl else "left", va="bottom", color=_C["text2"], zorder=4)
    for d, yy, n in nodes:
        lines = textwrap.wrap(_question(forks, n["fork"]), 22)
        ax.text(sx * d, yy, "\n".join(_rtl(x) for x in lines), fontsize=10, ha="center", va="center",
                color=_C["text"], bbox=dict(boxstyle="round,pad=0.4", fc="#f5f5f5", ec="#d6d6d6", lw=0.8), zorder=3)
    for d, yy, n in items:
        e, lo, hi, u = n["leaf"]
        other = u and u != tree.get("base_unit")
        lbl = ((_plain(e, _pct_unit(u)) if other else _num(e, scale, pct)) or "n/a") + ("*" if other else "")
        cols = [col for _, cfg, col, _o in hl if _matches(n, cfg)]
        is_ref = _matches(n, base)
        ec = cols[0] if cols else ("#5f5e5a" if is_ref else "#d3d1c7")
        if is_ref and cols:            # keep the reference visible under a highlight: dashed outer ring
            ax.text(sx * (depth_max + 0.9), yy, lbl, fontsize=12, ha="center", va="center", color="none",
                    bbox=dict(boxstyle="round,pad=0.55", fc="none", ec="#5f5e5a", lw=1.2, ls="--"), zorder=2)
        ax.text(sx * (depth_max + 0.9), yy, lbl, fontsize=12, ha="center", va="center",
                fontweight="bold" if cols else "normal", color=_C["text"],
                bbox=dict(boxstyle="round,pad=0.3", fc=(_tint(cols[0]) if cols else "white"), ec=ec, lw=1.6 if (cols or is_ref) else 0.8,
                          ls="--" if (is_ref and not cols) else "-"))
        side = []                      # text beside the leaf: reference, and the full recommended value
        for lab_h, cfg_h, col_h, off_h in hl:
            key_h = next((h[3] for h in tree.get("highlights", []) if h[0] == lab_h and len(h) > 3), None)
            rv = (tree.get("recommended") or {}).get(key_h)
            if off_h and _matches(n, cfg_h) and rv is not None and not _isnan(rv[0]):
                ru = rv[3]
                v = _other_unit(rv[0], ru) if ru and ru != tree.get("base_unit") else _num(rv[0], scale, pct)
                side.append((f"{_arrow(lang)} {T['rec_arrow']}: {v}", col_h))
        if is_ref:
            side.append((T["ref_mark"], "#5f5e5a"))
        for k_s, (txt, col_s) in enumerate(side):
            ax.text(sx * (depth_max + 0.9) + (-0.42 if rtl else 0.42), yy + (k_s - (len(side) - 1) / 2) * 0.32,
                    _rtl(txt), fontsize=9.5, color=_C["text2"], ha="left" if not rtl else "right", va="center")
        ax.plot([sx * d, sx * (depth_max + 0.6)], [yy, yy], color="#d3d1c7", lw=0.6, ls=":", zorder=0)
    ax.set_xlim(sorted([sx * -0.6, sx * (depth_max + 2.1)]))
    ax.set_ylim(n_leaf - 0.4, -0.8)
    ax.axis("off")
    handles = [Line2D([], [], color=col, lw=2.2,
                      label=_rtl(f"{T['path_rec']} {lab}" + (f" ({T['off_tree']})" if off else "")))
               for lab, _, col, off in hl]
    handles.append(Line2D([], [], color="#5f5e5a", lw=1.2, ls="--", label=_rtl(T["ref_mark"])))
    H = fig.get_figheight()
    y_leg = 1 - 0.15 / H
    if title:
        fig.text(0.99 if rtl else 0.01, 1 - 0.15 / H, _rtl(title), fontsize=14, fontweight="bold", color=_C["text"],
                 ha="right" if rtl else "left", va="top")
        fig.text(0.99 if rtl else 0.01, 1 - 0.5 / H, _rtl(T["tree_sub"]), fontsize=10.5, color=_C["text2"],
                 ha="right" if rtl else "left", va="top")
        y_leg = 1 - 0.85 / H
    ncol = min(len(handles), 2)
    fig.legend(handles=handles, fontsize=10.5, loc="upper right" if rtl else "upper left", ncol=ncol, frameon=False,
               bbox_to_anchor=(0.99 if rtl else 0.005, y_leg), labelcolor=_C["text2"])
    top_used = (1 - y_leg) * H + 0.32 * ((len(handles) + ncol - 1) // ncol) + 0.15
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
        if common or not any(paths):
            where = "; ".join(_qa(_question(forks, k), _olabel(forks, k, v)) for k, v in common.items())
        else:                          # no shared condition: list each path's condition
            alts = list(dict.fromkeys("; ".join(_qa(_question(forks, k), _olabel(forks, k, v)) for k, v in p.items())
                                      for p in paths))
            where = f" {T['or']} ".join(f"[{a}]" for a in alts)
        irr_where.append((f, where))
    for f, where in dict.fromkeys(irr_where):
        notes.append(f"{_question(forks, f)} {T['irrelevant']}" + (f": {where}" if where else ""))
    if any(n["leaf"][3] and n["leaf"][3] != tree.get("base_unit") for _, _, n in items):
        notes.append("* " + T["not_compared"])
    if tree.get("fixed") and hl:
        notes.append(T["tree_note"])
    if notes:
        notes = ["\n".join(_rtl(x) for x in textwrap.wrap(nt, 140)) for nt in notes]
        fig.text(0.99 if rtl else 0.01, 0.005, "\n".join(notes), fontsize=11, color=_C["text2"],
                 ha="right" if rtl else "left", va="bottom")
    n_lines = sum(nt.count("\n") + 1 for nt in notes)
    fig.tight_layout(rect=(0, min(0.45, 0.045 * n_lines), 1, 1 - top_used / H))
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



def _validate_inventory(forks: dict, inventory: list | None):
    """Clear errors for statuses or dimensions the report cannot render."""
    keys = set(DIMENSIONS) | set(CROSS_CUTTING)
    problems = []
    for name, f in forks.items():
        if f.get("status", "tested") not in STATUS:
            problems.append(f"fork {name!r}: unknown status {f.get('status')!r} (use one of {sorted(STATUS)})")
    for i, it in enumerate(inventory or []):
        if it.get("status", "not_tested") not in STATUS:
            problems.append(f"inventory item {i}: unknown status {it.get('status')!r} (use one of {sorted(STATUS)})")
        d = it.get("dimension")
        for x in (d if isinstance(d, (list, tuple)) else [d]):
            if x not in keys:
                problems.append(f"inventory item {i}: unknown dimension {x!r}")
    if problems:
        raise ValueError("; ".join(problems))
    return [n for n, f in forks.items() if not f.get("dimension")]


def _untranslated(forks, purposes, inventory, lang):
    """Text fields that have no entry in lang (they will be shown in English)."""
    if lang == "en":
        return []
    out = []

    def chk(where, x):
        if isinstance(x, str) and x and re_latin(x):
            out.append(where)
        elif isinstance(x, dict) and any(k in x for k in _TXT) and lang not in x:
            out.append(where)
    for n, f in forks.items():
        chk(f"{n}.question", f.get("question"))
        lab = f.get("labels") or {}
        if isinstance(lab, dict) and any(k in lab for k in _TXT) and all(isinstance(v, dict) for v in lab.values()):
            for o in f.get("options", []):
                if o not in (lab.get(lang) or {}):
                    out.append(f"{n}.labels[{lang}][{o!r}]")
        elif isinstance(lab, dict):
            for o, v in lab.items():
                chk(f"{n}.labels[{o!r}]", v)
        for k in ("convention", "status_note"):
            chk(f"{n}.{k}", f.get(k))
        for o, r in (f.get("rationale") or {}).items():
            for k, v in (r or {}).items():
                chk(f"{n}.rationale[{o}].{k}", v)
        for p_, r in (f.get("recommend") or {}).items():
            if isinstance(r, dict):
                for fld in ("why", "note", "basis", "certainty"):
                    chk(f"{n}.recommend[{p_}].{fld}", r.get(fld))
    for k, v in (purposes or {}).items():
        chk(f"purposes[{k}]", v)
    for i, it in enumerate(inventory or []):
        for k in ("question", "reason", "direction"):
            chk(f"inventory[{i}].{k}", it.get(k))
    return out


def re_latin(x):
    """True for text written without a single Hebrew letter (so not translated)."""
    return not _HEB.search(x) and bool(__import__("re").search(r"[A-Za-z]{3}", x))


# --------------------------------------------------------------------------- comparison helpers
# For a metric whose purpose is to compare units (neighbourhoods, providers, years): how far a
# decision moves the units relative to each other, how that compares with chance, and what it
# does to the ranking. See references/sensitivity-pattern.md §7.

def unit_shift(ref: pd.Series, alt: pd.Series) -> float:
    """Mean absolute change, across the units both series share, of a per-unit quantity.
    Pass each unit's gap from the overall value (unit rate minus overall rate) so that a
    decision that moves every unit equally gives 0. Units missing (or NaN) in either series
    are ignored: check units_lost() so that a unit a decision empties is not read as no change."""
    r, a = ref.dropna(), alt.dropna()
    common = r.index.intersection(a.index)
    if not len(common):
        return math.nan
    return float((a[common] - r[common]).abs().mean())


def units_lost(ref: pd.Series, alt: pd.Series) -> list:
    """Units with a value under ref but none under alt (e.g. a decision removed all their records)."""
    return sorted(set(ref.dropna().index) - set(alt.dropna().index), key=str)


def rank_change(ref: pd.Series, alt: pd.Series, higher_first: bool = True) -> dict:
    """How a decision changes a league table of per-unit values: Spearman correlation of
    the two rankings, how many units change quartile, and how many enter the top quartile
    (as many leave it). Quartiles are cut on ranks (ties broken by order), so with many tied
    values some moves are artefacts. Units missing or NaN in either series are left out and
    counted in n_dropped. higher_first: the highest value is the top (e.g. a no-show rate).
    With fewer than 4 units nothing is computed (NaN)."""
    r, a = ref.dropna(), alt.dropna()
    common = r.index.intersection(a.index)
    n_drop = len(set(ref.index) | set(alt.index)) - len(common)
    r, a = r[common], a[common]
    n = len(common)
    if n < 4:
        return {"n_units": n, "spearman": math.nan, "quartile_moves": math.nan, "top_entries": math.nan,
                "n_dropped": n_drop}
    sign = 1 if higher_first else -1
    qr = pd.qcut((sign * r).rank(method="first"), 4, labels=False)
    qa = pd.qcut((sign * a).rank(method="first"), 4, labels=False)
    with np.errstate(all="ignore"):
        rho = float(r.rank().corr(a.rank()))     # NaN when one ranking is constant
    return {"n_units": n, "spearman": rho,
            "quartile_moves": int((qr != qa).sum()), "top_entries": int(((qa == 3) & (qr != 3)).sum()),
            "n_dropped": n_drop}


def _drop_rows(data, rng, k):
    keep = np.ones(len(data), bool)
    keep[rng.choice(len(data), k, replace=False)] = False
    return data[keep]


def _drop_within(unit_col):
    cache = {}

    def remove(data, rng, counts):
        if cache.get("id") != id(data):          # group positions once per data set
            cache["id"] = id(data)
            cache["groups"] = {u: np.asarray(ix) for u, ix in
                               data.reset_index(drop=True).groupby(unit_col, sort=False).indices.items()}
        keep = np.ones(len(data), bool)
        for u, k in counts.items():
            idx = cache["groups"].get(u)
            if idx is None:
                continue
            k = int(min(k, len(idx)))
            if k:
                keep[rng.choice(idx, k, replace=False)] = False
        return data[keep]
    return remove


def placebo_floor(data, per_unit: Callable, n_remove, reps: int = 500, seed: int = 0,
                  level: float = 0.95, remove: Callable | None = None, unit_col: str | None = None) -> dict:
    """Noise floor for a decision that removes records: remove the same number of records
    at random, reps times, and measure unit_shift against the full data each time. The null
    is "the removed records behave like the others". A decision whose shift is not above the
    upper end of this range is not changing the comparison beyond chance.
    n_remove: an int (removed anywhere at random), or a Series of how many records the decision
    removes from each unit, with unit_col naming the unit column: records are then removed at
    random within each unit. Prefer the per-unit form: a decision that takes records mostly
    from a few units thins them, which adds noise by itself, and only this form reproduces it.
    The counts must be what the decision removes compared with the reference definition.
    per_unit(data) -> Series of each unit's gap from the overall value, under the reference.
    remove(data, rng, n_remove) overrides how records are removed.
    Returns {"mean", "low", "high", "n_remove", "reps", "within_units"}. The ends of the range
    rest on reps x (1 - level) / 2 draws each: use reps >= 500 for a reported range."""
    within = isinstance(n_remove, pd.Series)
    total = int(n_remove.sum()) if within else int(n_remove)
    if total <= 0:
        raise ValueError("n_remove must be positive")
    if remove is None:
        if within:
            if unit_col is None:
                raise ValueError("per-unit n_remove needs unit_col")
            remove = _drop_within(unit_col)
        else:
            remove = _drop_rows
    rng = np.random.default_rng(seed)
    ref = per_unit(data)
    vals = np.array([unit_shift(ref, per_unit(remove(data, rng, n_remove))) for _ in range(reps)])
    a = (1 - level) / 2 * 100
    return {"mean": float(np.nanmean(vals)), "low": float(np.nanpercentile(vals, a)),
            "high": float(np.nanpercentile(vals, 100 - a)), "n_remove": total, "reps": int(reps),
            "within_units": within}


def rank_table(ref: pd.Series, alt: pd.Series, top: int = 10, higher_first: bool = True) -> pd.DataFrame:
    """The units in the top `top` under either definition, with value and rank under each,
    sorted by the rank under alt (so units that left the top come last). Units missing or NaN
    in either series are left out. Columns: unit, ref, ref_rank, alt, alt_rank."""
    r, a = ref.dropna(), alt.dropna()
    common = r.index.intersection(a.index)
    r, a = r[common], a[common]
    rr = r.rank(ascending=not higher_first, method="min").astype(int)
    ra = a.rank(ascending=not higher_first, method="min").astype(int)
    units = sorted(set(rr[rr <= top].index) | set(ra[ra <= top].index), key=lambda u: (ra[u], rr[u]))
    return pd.DataFrame({"unit": units, "ref": [r[u] for u in units], "ref_rank": [rr[u] for u in units],
                         "alt": [a[u] for u in units], "alt_rank": [ra[u] for u in units]})


def rank_plot(table: pd.DataFrame, path: str, lang: str = "en", scale: float = 1.0, unit: str = "",
              labels: tuple = ("reference", "recommended"), title: str | None = None,
              reference_lines: tuple | None = None, top: int = 10) -> str:
    """Dumbbell chart of rank_table (every unit in the top under either definition, so
    units that leave the top are shown too): each unit's value under the reference (grey) and the
    recommended definition (blue), its value labelled, and its rank under each in a column
    of its own. reference_lines: optional overall values (ref, alt), drawn as dashed lines in
    the same colours. Needs matplotlib."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    rtl = lang == "he"
    T = _TXT[lang]
    R = (lambda x: _rtl(x)) if rtl else (lambda x: x)
    t = table.sort_values(["alt_rank", "ref_rank"]).iloc[::-1].reset_index(drop=True)
    sfx = "%" if unit == "%" else (f" {unit}" if unit else "")
    fig, ax = plt.subplots(figsize=(9, 0.48 * len(t) + 2.3), dpi=150)
    fig.patch.set_facecolor(_C["surface"])
    _style_axes(ax)
    ax.grid(False)
    y = np.arange(len(t))
    vals = list(t.ref * scale) + list(t.alt * scale) + [v * scale for v in (reference_lines or [])]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    ax.set_xlim(lo - 0.06 * span, hi + 0.45 * span)    # right margin holds value labels and the rank column
    ax.hlines(y, t.ref * scale, t.alt * scale, color=_C["grey"], lw=2, zorder=1)
    ax.scatter(t.ref * scale, y, s=50, color=_C["grey"], zorder=2)
    ax.scatter(t.alt * scale, y, s=70, color=_C["blue"], zorder=3)
    for i, r in t.iterrows():
        ax.text(max(r.alt, r.ref) * scale + 0.02 * span, i, f"{r.alt * scale:.1f}{sfx}", va="center",
                fontsize=8.5, color=_C["text"])
        ax.text(0.995, i, R(T["rank_was"].format(a=int(r.ref_rank), b=int(r.alt_rank))), va="center",
                ha="right", fontsize=8.5, color=_C["text2"], transform=ax.get_yaxis_transform())
    ax.text(0.995, len(t) - 0.35, R(T["rank_col"]), ha="right", va="bottom", fontsize=8, color=_C["text2"],
            transform=ax.get_yaxis_transform())
    handles = [Line2D([], [], marker="o", ls="", color=_C["grey"], label=R(labels[0])),
               Line2D([], [], marker="o", ls="", color=_C["blue"], label=R(labels[1]))]
    if reference_lines:
        for v, c in zip(reference_lines, (_C["grey"], _C["blue"])):
            ax.axvline(v * scale, color=c, lw=1, ls="--", zorder=0, ymax=len(t) / (len(t) + 0.6))
        handles.append(Line2D([], [], ls="--", color=_C["grey_dark"],
                              label=R(T["overall_lines"].format(a=f"{reference_lines[0] * scale:.1f}{sfx}",
                                                                b=f"{reference_lines[1] * scale:.1f}{sfx}"))))
    ax.set_ylim(-0.6, len(t) + 0.3)
    ax.set_yticks(y)
    ax.set_yticklabels([str(u) for u in t.unit], fontsize=9, color=_C["text"])
    if rtl:
        ax.yaxis.tick_right()
    ax.tick_params(axis="y", length=0)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    if title:
        fig.suptitle(R(title), x=0.98 if rtl else 0.02, ha="right" if rtl else "left", fontsize=12,
                     fontweight="bold", color=_C["text"])
    if rtl:
        handles = handles[::-1]          # read right to left: reference first
    fig.tight_layout()
    fig.subplots_adjust(top=ax.get_position().y1 - 0.4 / fig.get_figheight())   # room for the legend
    top_ax = ax.get_position().y1
    fig.legend(handles=handles, loc="lower right" if rtl else "lower left", ncol=len(handles), frameon=False,
               fontsize=8.5, bbox_to_anchor=(0.98 if rtl else 0.02, top_ax + 0.01))
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)
    return path


def comparison_section(stats: dict, floors: dict | None = None, forks: dict | None = None,
                       lang: str = "en", scale: float = 1.0, unit: str = "", plot_path: str | None = None,
                       shifts: dict | None = None, purpose_label: str | None = None, lost: list | None = None) -> str:
    """Markdown section for a comparison purpose: what the recommended definition does to
    the ranking (stats from rank_change), units it leaves without a value (lost), and each
    record-removing decision's shift, one decision at a time against the reference
    (shifts: {fork: value}), beside its chance range (floors: {fork: placebo_floor result})."""
    T = _TXT[lang]
    sfx = "%" if unit == "%" else (f" {unit}" if unit else "")
    head = T["cmp_head"] + (f" ({purpose_label})" if purpose_label else "")
    L = [f"## {head}", ""]
    if stats:
        if stats["n_units"] < 4:
            L.append("- " + T["cmp_few"].format(n=stats["n_units"]))
        elif _isnan(stats.get("spearman")):
            L.append("- " + T["cmp_const"])
        else:
            L.append("- " + T["cmp_rank"].format(rho=stats["spearman"], q=stats["quartile_moves"],
                                                 n=stats["n_units"], t=stats["top_entries"]))
        other = (stats.get("n_dropped") or 0) - len(lost or [])
        if other > 0:
            L.append("- " + T["cmp_dropped"].format(k=other))
    if lost:
        L.append("- " + T["cmp_lost"].format(k=len(lost), u=", ".join(map(str, lost[:8])) + (" ..." if len(lost) > 8 else "")))
    if floors:
        L += ["", T["cmp_floor_intro"], "", f"| {T['cmp_dec']} | {T['cmp_shift']} | {T['cmp_floor']} | {T['cmp_ratio']} |",
              "|---|---|---|---|"]
        for f, fl in floors.items():
            q = _question(forks, f) if forks and f in forks else f
            sh = (shifts or {}).get(f)
            shs = "" if sh is None or _isnan(sh) else f"{sh * scale:.2f}{sfx}"
            flr = (f"{fl['mean'] * scale:.2f}{sfx} ({fl['low'] * scale:.2f}{sfx} {T['to']} "
                   f"{fl['high'] * scale:.2f}{sfx})")
            if sh is None or _isnan(sh) or not fl["high"]:
                ratio = ""
            else:
                ratio = f"×{sh / fl['high']:.1f} ({T['cmp_yes'] if sh > fl['high'] else T['cmp_no']})"
            L.append(f"| {q} | {shs} | {flr} | {ratio} |")
        L += ["", T["cmp_floor_note"]]
    if plot_path:
        L += ["", f"![]({plot_path})"]
    return "\n".join(L)


def _comparison_for_bundle(data, forks, base, purposes, cmp, out_dir, lang, scale, unit, have_plots,
                           paths, warnings):
    import os
    if "per_unit" not in cmp:
        raise ValueError('comparison needs "per_unit": f(data, cfg) -> Series')
    per_unit = cmp["per_unit"]
    values = cmp.get("values", per_unit)
    purpose = cmp.get("purpose")
    if purpose is None and purposes:
        purpose = next(iter(purposes))
        if len(purposes) > 1:
            warnings.append(f"comparison: no purpose given, used the first one ({purpose!r})")
    rec = recommended_config(forks, purpose, base) if purpose else dict(base)
    if rec == base:
        warnings.append("comparison: the recommended definition equals the reference, nothing to compare")
    v0, v1 = values(data, base), values(data, rec)
    hf = cmp.get("higher_first", True)
    stats = rank_change(v0, v1, higher_first=hf)
    lost = units_lost(v0, v1)
    if lost:
        warnings.append(f"comparison: {len(lost)} units have no value under the recommended definition")
    floors, shifts = {}, {}
    g0 = per_unit(data, base)
    for f, (opt, k) in (cmp.get("floors") or {}).items():
        if f not in forks or opt not in forks[f]["options"]:
            raise ValueError(f"comparison floors: unknown fork or option {f}={opt!r}")
        shifts[f] = unit_shift(g0, per_unit(data, {**base, f: opt}))
        floors[f] = placebo_floor(data, lambda d: per_unit(d, base), k, reps=cmp.get("reps", 500),
                                  seed=cmp.get("seed", 0), remove=cmp.get("remove"), unit_col=cmp.get("unit_col"))
        if not floors[f]["within_units"] and cmp.get("remove") is None:
            warnings.append(f"comparison: the chance range for {f} removes records anywhere; pass per-unit "
                            "counts and unit_col so that it matches how the decision removes them")
    plot = None
    if have_plots:
        paths["ranks"] = os.path.join(out_dir, "ranks.png")
        ov = cmp.get("overall")
        rank_plot(rank_table(v0, v1, top=cmp.get("top", 10), higher_first=hf), paths["ranks"], lang=lang,
                  scale=cmp.get("value_scale", 1.0), unit=cmp.get("value_unit", ""),
                  labels=cmp.get("labels", (_TXT[lang]["ref_lbl"], _TXT[lang]["rec_lbl"])),
                  title=cmp.get("title"), top=cmp.get("top", 10),
                  reference_lines=(ov(data, base), ov(data, rec)) if ov else None)
        plot = "ranks.png"
    label = _pick(purposes.get(purpose)) if purposes and purpose in purposes else None
    return comparison_section(stats, floors, forks, lang=lang, scale=cmp.get("scale", scale),
                              unit=cmp.get("unit", unit), plot_path=plot, shifts=shifts,
                              purpose_label=label, lost=lost)


def rtl_markdown(md: str) -> str:
    """Wrap markdown in a right-to-left block, so that GitHub and most markdown viewers lay out
    paragraphs, lists and tables from the right (first column on the right). The blank lines
    keep the markdown inside the HTML block rendered as markdown. Idempotent."""
    if md.lstrip().startswith('<div dir="rtl">'):
        return md
    return '<div dir="rtl">\n\n' + md.strip("\n") + '\n\n</div>'


def report_bundle(data, compute: Callable, forks: dict, res: pd.DataFrame, out_dir: str, title: str,
                  materiality: float | None = None, lang: str = "en", scale: float = 1.0, unit: str = "",
                  not_checkable: list[str] | None = None, tree_forks: int = 3, bootstrap: int | None = None,
                  resample: Callable | None = None, seed: int | None = None, progress: bool = False,
                  purposes: dict | None = None, references: list[str] | None = None,
                  inventory: list | None = None, materiality_note: str | dict | None = None,
                  comparison: dict | None = None) -> dict:
    """Write the full decision package to out_dir and return the file paths:
    report.md (decision-first report), forest.png, tree.png and full_table.md (appendix),
    plus "warnings": dimensions with no decision considered, forks without a dimension,
    a missing materiality, and text fields with no translation into lang.

    comparison (for a comparison purpose, references/sensitivity-pattern.md §7) adds a
    section after the bottom line and ranks.png. Keys:
      "per_unit": f(data, cfg) -> Series of each unit's gap from the overall value (required)
      "values":   f(data, cfg) -> Series of each unit's value, for the ranking (default per_unit)
      "purpose":  whose recommended definition to compare with the reference (default: the first)
      "floors":   {fork: (option, n)} for decisions that remove records, n an int or a Series of
                  records removed per unit (with "unit_col"; preferred);
                  each gets a placebo noise floor (placebo_floor) beside its shift
                  (an option that removes k records compared with the reference; the shift is
                  that option against the reference)
      "remove":   remove(data, rng, n) for placebo_floor; "reps" (500), "seed" (0), "top" (10),
      "higher_first" (True), "labels" (reference, recommended) and "title" for the chart,
      "overall":  f(data, cfg) -> overall value, drawn as dashed lines,
      "scale", "unit": display multiplier and unit of the shift (default: report_bundle's),
      "value_scale", "value_unit": display multiplier and unit of the values in the chart."""
    import os
    import sys
    _check_lang(lang)
    no_dim = _validate_inventory(forks, inventory)
    # the tree and the recommended estimates use the same uncertainty method as res
    early = []
    if bootstrap is not None and bootstrap != res.attrs.get("bootstrap", 0):
        early.append(f"bootstrap={bootstrap} differs from the run ({res.attrs.get('bootstrap', 0)}): "
                     "the run's value is used so that every interval in the report has the same method")
    bootstrap = res.attrs.get("bootstrap", 0)
    resample = resample if resample is not None else res.attrs.get("resample")
    seed = seed if seed is not None else res.attrs.get("seed", 0)
    os.makedirs(out_dir, exist_ok=True)
    kind = res.attrs.get("kind", "proportion")
    paths = {k: os.path.join(out_dir, v) for k, v in
             {"report": "report.md", "forest": "forest.png", "tree": "tree.png", "table": "full_table.md"}.items()}
    _LANG[0] = lang
    tree = decision_tree(data, compute, forks, res, materiality, max_forks=tree_forks, kind=kind,
                         bootstrap=bootstrap, resample=resample, seed=seed, progress=progress,
                         purposes=purposes)
    base = res.attrs["baseline"]
    level = res.attrs.get("level", 0.95)
    rec_info = {k: {} for k in (purposes or {})}
    recommended = {k: estimate_config(data, compute, recommended_config(forks, k, base), kind,
                                      bootstrap, resample, seed, level=level, info=rec_info[k])
                   for k in (purposes or {})}
    tree["recommended"] = recommended
    have_plots = True
    try:
        forest_plot(res, forks, paths["forest"], materiality, lang=lang, scale=scale, unit=unit, title=title)
        tree_plot(tree, forks, paths["tree"], lang=lang, scale=scale, unit=unit, kind=kind, materiality=materiality,
                  title=title)
    except ImportError:
        have_plots = False
        paths.pop("forest"), paths.pop("tree")
    md = decision_report(res, forks, title, materiality, lang=lang, scale=scale, unit=unit,
                         not_checkable=not_checkable, tree=tree, plot_path="forest.png" if have_plots else None,
                         purposes=purposes, recommended=recommended, references=references,
                         inventory=inventory, materiality_note=materiality_note, rec_info=rec_info)
    warnings = list(early)
    cmp_sec = (_comparison_for_bundle(data, forks, base, purposes, comparison, out_dir, lang, scale, unit,
                                      have_plots, paths, warnings) if comparison else None)
    missing = check_inventory(forks, inventory)
    if missing:
        warnings.append("no decision considered for: " + ", ".join(missing))
    if no_dim:
        warnings.append("forks without a dimension: " + ", ".join(no_dim))
    if materiality is None:
        warnings.append("no materiality set: decisions are not classified")
    elif not materiality_note:
        warnings.append("materiality_note missing: say why the materiality has this size")
    if purposes:
        for k in purposes:
            dflt = [f for f in forks if _recommend(forks, f, k)[0] is None]
            if dflt:
                warnings.append(f"no recommendation for purpose {k!r} on: " + ", ".join(dflt))
            nometa = [f for f in forks if _recommend(forks, f, k)[0] is not None
                      and not (isinstance(forks[f]["recommend"][k], dict)
                               and all(forks[f]["recommend"][k].get(x) for x in ("basis", "certainty")))]
            if nometa:
                warnings.append(f"recommendations for purpose {k!r} without basis or certainty: " + ", ".join(nometa))
    tr = _untranslated(forks, purposes, inventory, lang)
    if tr:
        warnings.append(f"{len(tr)} text fields have no {lang!r} text and are shown as written: "
                        + ", ".join(tr[:8]) + (" ..." if len(tr) > 8 else ""))
    for w in warnings:
        print("WARNING: " + w, file=sys.stderr)
    if have_plots:
        md = md.replace(f"## {_TXT[lang]['tree']}\n", f"## {_TXT[lang]['tree']}\n\n![](tree.png)\n", 1)
    if cmp_sec:
        sec = cmp_sec
        cut = md.find("\n## ", md.find("\n## ") + 1)      # after the bottom line
        md = md + "\n\n" + sec if cut < 0 else md[:cut] + "\n\n" + sec + "\n" + md[cut:]
    table = to_markdown(res, forks, title, scale=scale, unit=unit or None, materiality=materiality)
    if lang == "he":
        md, table = rtl_markdown(md), rtl_markdown(table)
    with open(paths["report"], "w", encoding="utf-8") as fh:
        fh.write(md + "\n")
    with open(paths["table"], "w", encoding="utf-8") as fh:
        fh.write(table + "\n")
    paths["warnings"] = warnings
    return paths
