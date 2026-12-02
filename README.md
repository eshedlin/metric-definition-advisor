# metric-definition-advisor

A Claude skill that helps choose **how to define and calculate a metric or variable** in research and analytics, and shows **how much each definitional decision moves the result**.

Most wrong numbers are not coding bugs. They are decisions nobody made on purpose: which rows enter the denominator, when the clock starts, how long the window is, what happens to people who die, leave, or have not been followed long enough. This skill makes every such decision explicit, quantifies it, and justifies a recommendation logically, mathematically and from the literature.

Works for any field: epidemiology and health services (incidence, prevalence, mortality, length of stay, adherence, readmission, screening coverage, survival), business (churn, retention, conversion, ARPU, waiting times), education and survey research.

## What you get

1. **Estimand first**: one sentence stating what the number is supposed to mean and what decision it feeds.
2. **Fork table**: every definitional decision, its options, whether it acts on the numerator or denominator, expected direction, and the reasoning behind the chosen option.
3. **Quantified impact**:
   - *Data mode*: each fork run on your data, with estimate, CI, change in numerator, denominator, absolute and relative change, and forks ranked by impact.
   - *Planning mode* (no data yet): expected direction plus the formula that sets the magnitude, and code ready to run when data arrive.
4. **Forks that change the conclusion**, **limits of inference**, a **methods reporting paragraph**, and **APA references**.

## Structure

```
SKILL.md                         workflow the model follows
references/framework.md          11 fork dimensions + the mathematics of how forks move a ratio
references/domains/catalog.md    key forks by metric family (health, business, education/social)
references/sensitivity-pattern.md how to quantify forks on real data
references/output-template.md    report structure
scripts/fork_engine.py           generic sensitivity engine (numpy + pandas)
tests/                           pytest suite, incl. hand-computed known answers
examples/incidence/              washout, lookback, case confirmation
examples/churn/                  inactivity threshold, "active" definition, returners
examples/readmission/            transfers, competing death, censoring, grain
```

## Install

- **Claude (claude.ai / desktop)**: upload the folder as a skill (zip it with `SKILL.md` at the top level).
- **Claude Code**: copy the folder to `~/.claude/skills/metric-definition-advisor/` (personal) or `.claude/skills/` in a project.

Then ask, for example: *"I have a dispensing file. How should I calculate adherence to statins? Show me how the definition choices change the result."*

## Use the engine directly

```python
from fork_engine import run_forks, to_markdown, rank_markdown

FORKS = {
    "threshold_days": {"options": [60, 30, 90], "description": "Days without activity that define churn"},
    "include_new":    {"options": [False, True], "description": "New customers in the denominator"},
}

def compute(data, cfg):
    ...  # your metric under one definition
    return {"numerator": k, "denominator": n}

res = run_forks(data, compute, FORKS, kind="proportion")
print(to_markdown(res, FORKS, "Monthly churn", materiality=0.01))
print(rank_markdown(res))
```

Clustered data (several events per person): add a paired cluster bootstrap.
```python
from fork_engine import cluster_resampler
res = run_forks(data, compute, FORKS, bootstrap=500, resample=cluster_resampler("patient_id"), seed=1)
```

Run the examples and tests:
```bash
pip install -r requirements-dev.txt
pytest -q
python examples/incidence/run_example.py
python examples/churn/run_example.py
python examples/readmission/make_synthetic_admissions.py --out adm.csv
python examples/readmission/readmission_sensitivity.py adm.csv --status-col discharge_status --planned-col planned --death-col death_date
```

## Principles

- Purpose before convention, convention before preference.
- Never hide a denominator change.
- Competing events and incomplete follow-up are not "no event".
- Grain first.
- Pre-specify the baseline definition; do not choose the definition that gives the nicest number.

## Limitations

- Analytic CIs assume independent units; use the built-in cluster bootstrap for clustered data. The standalone readmission example reports analytic CIs only.
- The catalog is a checklist, not a standard. Conventions differ by country, data source and guideline version; verify against the current source you need to match.
- Example data are synthetic and only illustrate mechanisms. The magnitudes in your data will differ.

## Contributing

New domains are welcome: add a section to `references/domains/catalog.md` and a runnable example in `examples/` using `scripts/fork_engine.py`. References must be verified against the publisher record.

## License

MIT
