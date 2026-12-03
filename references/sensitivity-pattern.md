# Sensitivity pattern: quantifying forks on real data

Use `scripts/fork_engine.py` for any metric. You write one function; the engine does the rest.

## 1. Profile first
Before any fork, report for the fields each fork depends on: missingness, invalid or reversed dates, duplicate keys, overlapping records, data start and end, coverage. If a fork's driver field is unusable, mark the fork **not evaluable** and say why. Do not silently drop it.

## 2. Declare the forks
```python
FORKS = {
    "washout_years": {"options": [2, 0, 1, 5],      # first option = reference
                      "description": "Years without a diagnosis before a case counts as new"},
    "case_def":      {"options": ["1dx", "2dx"],
                      "description": "One record vs confirmed by a second within 365 days"},
}
```
The first option of every fork forms the **reference definition** (called the baseline in the code and the full table): a comparison point fixed in advance, usually the convention or benchmark definition. It is not a recommendation: recommendations are recorded per purpose in `recommend` and can differ from the reference. Never choose the reference, or any option, after seeing which gives the preferred number.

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
         "recommend": {"quality": {"option": "admission", "why": "A hospital is accountable for each discharge.",
                                   "basis": "convention and design logic", "certainty": "high"},   # basis/certainty optional
                       "risk": {"option": "first_admission", "why": "Independent observations, patient-level risk."}},
         "convention": "Hospital-wide measures count per index admission (Horwitz et al., 2014)."},
```
A recommendation may carry `note` (a caveat printed under that purpose in the bottom line, e.g. "sensitivity of this figure not examined"), `basis` (data shown / external evidence / assumption) and `certainty` (high / moderate / low); the card prints them, and the bottom line lists low-certainty choices. Give a recommendation for **every** fork and every purpose (the report lists forks left without one, and uses the reference for them). Pass `purposes={"quality": "comparing hospital quality", "risk": "patient risk research"}` and the full APA `references` to `report_bundle`. Text fields can be strings or `{"en": ..., "he": ...}`; labels can also be `{option: {"en": ..., "he": ...}}`. The report's own words are translated; your text fields are shown as written, so supply them in the report language (`report_bundle` warns about fields with no text in that language).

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
- **Choosing `kind` and `unit`.** Pick the `kind` of the reference definition (a share of units: `proportion`; events per person-time: `rate`; a ratio of totals such as revenue per user: `ratio`). If any option changes the type of quantity (per admission vs per patient; customers vs dollars; a share of the starting headcount vs leavers per average headcount, which is events per person-time and can exceed 1), return `"unit": "..."` in **every** scenario with a different unit for those options. They are shown as different quantities, never compared with the reference. An option that is the same quantity computed differently (e.g. an average of subgroup rates) may return `{"value": x}` with the same unit; its CI then comes only from the bootstrap.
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
                      materiality_note="half the gap between the regions being compared",
                      lang="he", scale=1000, unit="לאלף שנות אדם",
                      purposes=PURPOSES, references=REFERENCES, inventory=INVENTORY,
                      bootstrap=1000, resample=cluster_resampler("pid"), seed=1)
print(paths["warnings"])   # resolve or state each one
```
Writes `report.md`, `forest.png`, `tree.png` and `full_table.md` (appendix); `references/output-template.md` lists what the report contains and what you add. The pieces are also available separately: `ranked_decisions`, `decision_report`, `forest_plot`, `decision_tree`, `tree_markdown`, `tree_plot`, `recommended_config`, `estimate_config`. Decisions the data cannot check go in the inventory with `"status": "not_evaluable"` (the older `not_checkable=[...]` list still works but has no reason or direction).

- **Groups and sorting**: changes the result (material) > unresolved (CI crosses ±m) > possibly important (point change ≥ m, no CI) > compared without a materiality > does not change it > point change below m (no CI) > different quantity > could not be computed; within a group by the size of the change regardless of sign.
- **Decision tree**: all combinations of the decisions that change the result or are unresolved (up to `tree_forks`, default 3), computed jointly so interactions show. If fewer decisions matter, the largest remaining ones are added and labelled, so dependencies can still be seen. The order of the decisions is chosen to give the most compact tree; a decision that makes no difference given the earlier ones on a path is shown as "not relevant on this path". Decisions not in the tree stay at the reference; when a purpose's recommendation also changes decisions outside the tree, its highlighted leaf is labelled as the closest path, with the value of the full recommended definition. Cost: one `compute` per combination per bootstrap replicate.
- Hebrew text in the images is shaped for right-to-left reading; install `python-bidi` for full bidirectional support.

## 5. Interpret
- Report numerator and denominator changes, not only the rate.
- A fork **matters** when the paired CI of its change lies beyond the materiality threshold, not merely away from zero (framework §3.7).
- Check direction against the prediction from framework §3. A result in the "wrong" direction is either a bug or a real feature of the data; find out which before reporting.
- If units are clustered (several events per person, people per site), the analytic CIs are too narrow. Use the cluster bootstrap:
  `cluster_resampler` accepts a DataFrame or a tuple of DataFrames sharing the id column; ids are drawn from the first table (`anchor_table=0`, the population), each drawn copy gets a new id, and rows come back ordered by new id. Sort inside `compute` if order matters. Every scenario is computed on the same resamples, so `delta_ci_low/high` are paired CIs for the change vs baseline: the right interval for "does this fork matter?". Cost is bootstrap × scenarios runs of `compute`.

## 6. Planning mode (no data)
Fill the same fork table (with rationale and recommendations) with expected direction and the formula from framework §3 that sets the magnitude, follow the planning-mode sections in `references/output-template.md`, and deliver `FORKS` + a `compute` skeleton so the analysis runs unchanged once data arrive.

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

### Comparison helpers in the engine
The quantities that make a comparison readable are built in; pass them to `report_bundle(..., comparison=...)` and the report gets a section right after the bottom line plus `ranks.png`:

```python
def gaps(data, cfg):                 # each unit's gap from the overall value, under one definition
    d = prepare(data, cfg)
    return (d.groupby("unit").y.mean() - d.y.mean()).reindex(UNITS).dropna()

def rates(data, cfg):                # each unit's own value, for the ranking
    d = prepare(data, cfg)
    return d.groupby("unit").y.mean().reindex(UNITS).dropna()

# records the option removes from what the reference keeps (here the reference keeps all rows);
# if the reference itself drops records, also give "remove" so that it draws only among kept records
removed_per_unit = prepare(data, BASE_CFG).query("lead == 0").groupby("unit").size()

comparison = {                       # every function takes (data, cfg)
    "per_unit": gaps,                                     # required
    "values": rates,
    "purpose": "compare",                                 # whose recommended definition vs the reference
    "floors": {"same_day": ("drop", removed_per_unit)},   # option, and records it removes vs the reference
    "unit_col": "unit",                                   # per unit (a Series): removed at random within units
    "scale": 100, "unit": "pp",                           # display of the shift
    "value_scale": 100, "value_unit": "%",                # display of the values in the ranking chart
    "overall": lambda d, cfg: prepare(d, cfg).y.mean(),   # dashed lines on the chart
    "title": "The 10 units with the highest rate, before and after",
}
```
- `unit_shift(ref, alt)`: mean absolute change of the per-unit gaps; a decision that moves every unit equally gives 0. Use it as `compute`'s value for the comparison purpose, with the reference computed inside `compute` on the same data or replicate: `return {"value": 100 * unit_shift(gaps(data, BASE_CFG), gaps(data, cfg))}` with `kind="statistic"`. `res` is then already in pp: pass `scale=1`, `unit="pp"` and m in pp to `report_bundle`; the comparison dict's `"scale": 100` applies only to its own raw shifts.
- `placebo_floor(data, per_unit, n_remove)`: the shift produced by removing the same number of records **at random**; the null is "the removed records behave like the others". Any removal moves the units somewhat, if only by noise. Pass `n_remove` as a Series of records removed per unit (with `unit_col`) so that records are removed at random **within each unit**: a decision that takes records mostly from a few units thins them, which adds noise by itself, and removing the same total anywhere understates that (in the toy test the floor was more than twice as high within units; the size depends on the data). A decision changes the comparison beyond chance only if its shift is above the upper end of the chance range; the report gives the ratio to that upper end (above 1 = beyond chance). For decisions that remove records, a shift within the chance range does not change the comparison, whatever its class; a shift beyond chance changes it only if it is also material (its class, or a point change of at least m). The counts must be what the option removes compared with the reference; when the reference is the option that removes records, the placebo does not apply. It measures only noise within this sample, not uncertainty about the population.
- `units_lost(ref, alt)`: units that have a value under the reference and none under the alternative. `unit_shift` and the ranking ignore them, so the report lists them and warns.
- `rank_change(ref, alt)`: Spearman correlation of the two rankings, units changing quartile, units entering the top quartile (as many leave it). Quartiles are cut on ranks, so with many tied values some moves are artefacts.
- `rank_table` and `rank_plot`: every unit in the top under either definition (so units that leave the top are shown), with value and rank under each, as a dumbbell chart.

**A mean absolute shift is biased upward under the bootstrap**: resampling noise always adds a positive amount, so its percentile CI can sit entirely above the point estimate. For any statistic whose point lies outside its CI, the engine assigns a class only when both the percentile CI and the basic CI (the percentile CI reflected about the point, which corrects that bias) lie on the same side of the materiality (e.g. 0.54 with CI 0.56 to 0.75 against m = 1 is negligible). It leaves the rest indeterminate, including a CI of zero width, and says so in the Uncertainty line. For decisions that remove records, the placebo check is the better yardstick.

