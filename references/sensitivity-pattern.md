# Sensitivity pattern: quantifying forks on real data

Use `scripts/fork_engine.py` for any metric. You write one function; the engine does the rest.

## 1. Profile first
Before any fork, report for the fields each fork depends on: missingness, invalid or reversed dates, duplicate keys, overlapping records, data start and end, coverage. If a fork's driver field is unusable, mark the fork **not evaluable** and say why. Do not silently drop it.

## 2. Declare the forks
```python
FORKS = {
    "washout_years": {"options": [2, 0, 1, 5],      # first option = baseline
                      "description": "Years without a diagnosis before a case counts as new"},
    "case_def":      {"options": ["1dx", "2dx"],
                      "description": "One record vs confirmed by a second within 365 days"},
}
```
The baseline is the definition you would recommend before seeing results (pre-specify it). Never pick the baseline after looking at which option gives the preferred number.

Give every fork a plain-language question and option labels; the decision report, the forest plot and the tree show these instead of the identifiers. Either a string or one text per language:
```python
"washout_years": {"options": [2, 0, 1, 5],
                  "question": {"en": "How many years without a diagnosis make a case new?",
                               "he": "כמה שנים בלי אבחנה נדרשות כדי שמקרה ייחשב חדש?"},
                  "labels": {"en": {2: "2 years", 0: "none", 1: "1 year", 5: "5 years"},
                             "he": {2: "שנתיים", 0: "בלי", 1: "שנה", 5: "5 שנים"}}},
```

Before running anything, also record the rationale on the forks that could matter (the report shows it as a card; forks without it are flagged as not yet justified):
```python
"unit": {"options": ["admission", "first_admission"],
         "rationale": {"admission": {"measures": "share of discharges followed by a readmission",
                                     "use_when": "the question is about hospitals or the system",
                                     "cost": "frequent admitters weigh more"},
                       "first_admission": {"measures": "risk of a patient after an admission",
                                           "use_when": "the question is about patients",
                                           "cost": "drops repeat admissions; lower rate by design"}},
         "recommend": {"quality": {"option": "admission", "why": "A hospital is accountable for each discharge."},
                       "risk": {"option": "first_admission", "why": "Independent observations, patient-level risk."}},
         "convention": "Hospital-wide measures count per index admission (Horwitz et al., 2014)."},
```
Pass `purposes={"quality": "comparing hospital quality", "risk": "patient risk research"}` and the full APA `references` to `report_bundle`. Text fields can be strings or `{"en": ..., "he": ...}`.

Tag each fork with its framework dimension (`"dimension": "event"`; optionally `"status": "approximated"` with a `"status_note"`), and list everything not tested as an inventory:
```python
INVENTORY = [
    {"dimension": "coverage", "question": "Readmissions outside the network?", "status": "not_evaluable",
     "reason": "the flag covers the provider's network only", "direction": "down"},
    {"dimension": "lookback", "question": "History before the index admission?", "status": "not_relevant",
     "reason": "readmission needs no washout"},
]
check_inventory(FORKS, INVENTORY)   # -> dimensions with nothing considered; aim for []
```

## 3. Write `compute(data, cfg)`
Return the metric under one definition:
```python
def compute(data, cfg):
    ...
    return {"numerator": k, "denominator": n, "excluded_short_lookback": m}   # extras become diagnostics
```
Rules:
- Every fork in `cfg` must actually change the computation; a no-op fork is a bug.
- Keep exclusion counts as extra keys: they explain *why* the denominator moved.
- When a configuration cannot be computed validly (e.g. a window running past the data end), `raise NotEvaluable("reason")`. The scenario is reported as not evaluable and the run continues. If the baseline itself is not evaluable, the run stops.
- If any option changes the unit of the metric (per admission vs per patient, customers vs revenue), return `"unit": "..."` in **every** scenario. Scenarios whose unit differs from the baseline are shown but not compared (no delta).
- Do not return keys that the engine uses itself (`note`, `estimate`, `delta_*`, ...); the engine rejects them. A scenario identical to the baseline is flagged as a possible unimplemented fork.

## 4. Run
The engine is in this skill's `scripts/` folder. Import it with the skill's absolute path:
```python
import sys; sys.path.insert(0, "<absolute path of this skill>/scripts")
from fork_engine import (run_forks, to_markdown, rank_markdown, cluster_resampler, row_resampler,
                         NotEvaluable, km_at, aj_cif_at)
res = run_forks(data, compute, FORKS, grid=["washout_years", "case_def"], kind="rate",
                bootstrap=500, resample=cluster_resampler("pid"), seed=1)
print(to_markdown(res, FORKS, "Incidence 2024", rate_scale=1000, rate_unit="per 1,000 PY", materiality=0.5/1000))
print(rank_markdown(res, scale=1000, unit="per 1,000 PY"))
```
- `run_forks` returns a DataFrame; `to_markdown` and `rank_markdown` render it. `to_markdown(..., scale=100, unit="%")` displays a probability as a percentage.
- Percentile bootstrap CIs are unreliable for quantiles of discrete data (e.g. median length of stay in whole days) and for extremes: they can exclude the point estimate, and the engine then reports the class as indeterminate. Prefer smooth summaries (mean, trimmed mean) or report the point change without a class.
- Few clusters: the report states the number of resampled clusters. Below 50 the paired percentile CIs tend to be too narrow and classes are anti-conservative; below 20 no class is assigned. With few clusters (e.g. sites), treat classes as indeterminate, use aggregate mode, or a small-sample method.
- Survival quantities: use `km_at(t, time, event)` and `aj_cif_at(t, time, cause, k)` from `fork_engine` (tested) rather than writing estimators by hand.
- Identical configurations are computed once (grid cells equal to the baseline are labelled `= baseline` and not classified).
- Re-running forks near a materiality boundary with a larger B: `run_forks(..., subset=["fork_a", "fork_b"], bootstrap=1000)`. `progress=True` prints progress and time left.
- `kind`: `proportion` (Wilson CI), `rate` (events / person-time, exact Poisson CI), `ratio` (ratio of totals such as revenue per user: CI only via bootstrap), `mean` (normal CI from n and sd), `statistic` (any other scalar returned as `value`: median, percentile, Kaplan-Meier survival, cumulative incidence, a contrast or rank statistic; CI only via bootstrap).
- **OFAT** (one fork at a time) shows each fork's own effect. Add a **grid** only for 2–4 forks you expect to interact (e.g. washout × case definition), since grids grow multiplicatively.
- `materiality` (m): the change that would matter for the decision (a between-provider difference, a target gap, the year-on-year change). With a bootstrap, each scenario is classified by its paired CI: `[material]` (CI entirely beyond ±m), `[negligible]` (CI entirely within ±m), `[indeterminate]` (CI overlaps ±m). Without a bootstrap only point changes ≥ m are marked, as uncertain.
- Always bootstrap: `cluster_resampler(id)` when the data have several rows per unit of inference (events or fills per person, people per site), `row_resampler()` when each row is an independent unit. Without it, deltas have no CI and no scenario can be classified. Cost is B × scenarios × one `compute` run: B = 200 to explore, B ≥ 1000 for reported figures and classes (classes near a boundary flip with bootstrap noise); explore on a random subsample of clusters if needed, fall back to aggregate mode if even that is too slow, and state the B used.

## 4b. Produce the decision outputs
```python
from fork_engine import report_bundle
paths = report_bundle(data, compute, FORKS, res, "out/", "Incidence 2024", materiality=0.5/1000,
                      lang="he", scale=1000, unit="לאלף שנות אדם",
                      not_checkable=["Date of diagnosis vs date of recording"],
                      bootstrap=1000, resample=cluster_resampler("pid"), seed=1)
```
Writes `report.md` (bottom line, decisions grouped and sorted, what cannot be checked, tree), `forest.png`, `tree.png` and `full_table.md` (appendix). The pieces are also available separately: `ranked_decisions`, `decision_report`, `forest_plot`, `decision_tree`, `tree_markdown`, `tree_plot`.

- **Sorting**: by group (changes the result > unresolved > not assessed > does not change it > different quantity > not computable), then by the size of the change regardless of sign.
- **Decision tree**: all combinations of the decisions that change the result or are unresolved (up to `tree_forks`, default 3), computed jointly so interactions show. If fewer decisions matter, the largest remaining ones are added and labelled, so dependencies can still be seen. The order of the decisions is chosen to give the most compact tree; a decision that makes no difference given the earlier ones on a path is shown as "not relevant on this path". Decisions not in the tree stay at baseline. Cost: one `compute` per combination per bootstrap replicate.
- Hebrew text in the images is shaped for right-to-left reading; install `python-bidi` for full bidirectional support.

## 5. Interpret
- Report numerator and denominator changes, not only the rate.
- A fork **matters** when the paired CI of its change lies beyond the materiality threshold, not merely away from zero (framework §3.7).
- Check direction against the prediction from framework §3. A result in the "wrong" direction is either a bug or a real feature of the data; find out which before reporting.
- If units are clustered (several events per person, people per site), the analytic CIs are too narrow. Use the cluster bootstrap:
  `cluster_resampler` accepts a DataFrame or a tuple of DataFrames sharing the id column; ids are drawn from the first table (`anchor_table=0`, the population), each drawn copy gets a new id, and rows come back ordered by new id. Sort inside `compute` if order matters. Every scenario is computed on the same resamples, so `delta_ci_low/high` are paired CIs for the change vs baseline: the right interval for "does this fork matter?". Cost is bootstrap × scenarios runs of `compute`.

## 6. Planning mode (no data)
Fill the same fork table with expected direction and the formula from framework §3 that sets the magnitude, and deliver `FORKS` + a `compute` skeleton so the analysis runs unchanged once data arrive.

## 7. When the purpose is comparison
If the metric exists to compare providers, regions, groups or years, the overall estimate is the wrong quantity to stress-test: a fork that shifts every unit equally does not change the comparison, and a fork that acts differently across units can reverse a ranking with almost no change in the overall rate. Make the contrast the output:

```python
BASE_CFG = {k: f["options"][0] for k, f in FORKS.items()}

def compute(data, cfg):                                # contrast between two named units
    rates = per_unit_rates(data, cfg)                  # Series indexed by hospital name
    return {"value": float(rates["A"] - rates["B"])}   # or a ratio, or a trend slope

def compute_ranking(data, cfg):                        # stability of a league table
    base = per_unit_rates(data, BASE_CFG)              # baseline ranking on THE SAME data/replicate
    alt = per_unit_rates(data, cfg)
    return {"value": float(alt.rank().corr(base.rank()))}   # Spearman vs baseline ranking

res = run_forks(data, compute_ranking, FORKS, kind="statistic", bootstrap=500,
                resample=cluster_resampler("patient_id"), seed=1)
```
Rules:
- **Never resample by the units being compared.** `cluster_resampler` gives each drawn cluster a new id, so resampling hospitals would destroy the hospital labels the contrast depends on. Resample the units nested inside them (patients, or rows); the hospital column is carried along unchanged.
- Compute the baseline inside `compute` on the same data, as above, rather than against a fixed full-data global: each replicate then compares like with like.
- Useful contrast statistics: difference or ratio between two groups; trend slope; for a per-period report, the latest period's value or its change from the previous period; Spearman correlation with the baseline ranking (baseline = 1 by construction); number of units changing quartile or crossing a benchmark. Apply materiality to the contrast (e.g. the smallest gap that would change a decision).
- A correct fork can leave a statistic such as a rank correlation exactly unchanged, so the engine does not flag identical results as possible no-ops for `kind="statistic"`.
- Relative change (Δ rel) is not meaningful for contrasts that can be near zero or change sign; the engine leaves it blank for `kind="statistic"` unless you pass `relative=True` (sensible for bounded statistics such as a survival probability).
