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
- Raise an error rather than returning a number when a configuration cannot be computed validly (e.g. a window running past the data end).

## 4. Run
```python
from fork_engine import run_forks, to_markdown, rank_markdown
res = run_forks(data, compute, FORKS, grid=["washout_years", "case_def"], kind="rate")
print(to_markdown(res, FORKS, "Incidence 2024", rate_scale=1000, rate_unit="per 1,000 PY", materiality=0.5/1000))
print(rank_markdown(res, scale=1000, unit="per 1,000 PY"))
```
- `kind`: `proportion` (Wilson CI), `rate` (events / person-time, log-scale Poisson CI), `mean`.
- **OFAT** (one fork at a time) shows each fork's own effect. Add a **grid** only for 2–4 forks you expect to interact (e.g. washout × case definition), since grids grow multiplicatively.
- `materiality`: the change that would matter for the decision (a between-provider difference, a target gap, the year-on-year change). Flags forks that matter.

## 5. Interpret
- Report numerator and denominator changes, not only the rate.
- A fork **matters** when its change is large relative to the CI and to the differences the metric must detect (framework §3.7).
- Check direction against the prediction from framework §3. A result in the "wrong" direction is either a bug or a real feature of the data; find out which before reporting.
- If units are clustered (several events per person, people per site), the naive CIs are too narrow. Use cluster bootstrap for formal inference.

## 6. Planning mode (no data)
Fill the same fork table with expected direction and the formula from framework §3 that sets the magnitude, and deliver `FORKS` + a `compute` skeleton so the analysis runs unchanged once data arrive.
