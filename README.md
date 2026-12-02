# metric-definition-advisor

**A Claude skill for deciding how to define a metric.** Give it a metric (30-day readmission, incidence, churn, adherence...) and, ideally, your data. It finds every definitional decision hidden in the metric, measures how much each one moves the number, and tells you which decisions actually matter, which you can settle by convention, and what your data cannot check.

Most wrong numbers are not coding bugs. They are decisions nobody made on purpose: who is in the denominator, when the clock starts, what happens to people who die or leave, whether a transfer is a readmission.

## What you get

**1. The bottom line.** The number, how much it depends on the definition, and how many decisions really change it:

> 30-day readmission: **19.2%** (95% CI 18.4% to 20.2%, synthetic data). Across the decisions that matter it ranges from **15.9% to 24.3%**. **4** decisions change the result; 5 do not.

**2. Every decision, sorted by how much it matters.** Each alternative's change in the number with its 95% CI. The shaded band is the materiality threshold, the smallest change that would matter for your decision:

![Forest plot of definitional decisions](docs/img/forest.png)

- **Changes the result**: the CI lies entirely outside the band. Choose carefully; the report gives a recommendation and the reasoning for each.
- **Does not change it**: the CI lies entirely inside the band. Settle by convention.
- **Unresolved**: the CI crosses the band edge. The data cannot tell; the report says what would resolve it.

**3. The decision tree.** How the important decisions combine, and which path leads to which number. The baseline path is highlighted. Decisions interact: here the lowest result (14.6%) comes from three choices that each look modest on their own.

![Decision tree](docs/img/tree.png)

**4. What cannot be checked.** Decisions your data do not allow testing (no dates, precomputed flags, no linkage), so the reader knows what the number may hide.

**5. The recommended definition**, precise enough to implement, a methods paragraph, and an appendix with every number, CI, the bootstrap details and references.

Reports are written in the user's language (English and Hebrew built in), with every decision phrased as a plain-language question.

Works for any field: epidemiology and health services (incidence, prevalence, mortality, length of stay, adherence, persistence, readmission, screening, test positivity, survival), business (churn, retention, conversion, engagement, ARPU), education and survey research. Without data, it works in planning mode: expected directions, the formulas that set the size, and code ready for when the data arrive.

## Structure

```
SKILL.md                         workflow the model follows
references/framework.md          11 fork dimensions, cross-cutting issues, the mathematics of forks
references/domains/catalog.md    key forks by metric family (health, business, education/social)
references/sensitivity-pattern.md how to quantify forks on real data
references/output-template.md    decision report structure
scripts/fork_engine.py           engine: sensitivity, bootstrap, decision report, forest plot, decision tree
tests/                           pytest suite, incl. hand-computed known answers
examples/incidence/              washout, lookback, case confirmation
examples/churn/                  inactivity threshold, "active" definition, returners
examples/readmission/            transfers, competing death, censoring, grain (CLI on any admissions file)
```

## Install

**Claude (claude.ai / desktop app)**: upload a ZIP whose root is the skill folder (see [How to create custom skills](https://support.claude.com/en/articles/12512198-how-to-create-custom-skills)):
```bash
git clone https://github.com/eshedlin/metric-definition-advisor.git
zip -r metric-definition-advisor.zip metric-definition-advisor -x '*/.git/*' '*/.github/*' '*/tests/*' '*/__pycache__/*'
```

**Claude Code**: clone into your skills folder:
```bash
git clone https://github.com/eshedlin/metric-definition-advisor.git ~/.claude/skills/metric-definition-advisor
# or, for one project: .claude/skills/metric-definition-advisor
```

Then ask, for example: *"I have a dispensing file. How should I define adherence to statins? Show me how the definition choices change the result."*

## Use the engine directly

```python
import sys; sys.path.insert(0, "path/to/metric-definition-advisor/scripts")
from fork_engine import run_forks, report_bundle, cluster_resampler

FORKS = {
    "threshold_days": {"options": [60, 30, 90],
                       "question": "After how many days without activity is a customer churned?",
                       "labels": {60: "60 days", 30: "30 days", 90: "90 days"}},
    "include_new":    {"options": [False, True],
                       "question": "Do customers who joined this month count?",
                       "labels": {False: "no", True: "yes"}},
}

def compute(data, cfg):
    ...  # your metric under one definition
    return {"numerator": k, "denominator": n}

rs = cluster_resampler("customer_id")      # or row_resampler() when rows are independent
res = run_forks(data, compute, FORKS, bootstrap=1000, resample=rs, seed=1)
report_bundle(data, compute, FORKS, res, "out/", "Monthly churn", materiality=0.01,
              lang="en", bootstrap=1000, resample=rs, seed=1)
# out/report.md  out/forest.png  out/tree.png  out/full_table.md
```

Run the examples and tests:
```bash
pip install -r requirements-dev.txt
pytest -q
python examples/incidence/run_example.py --bootstrap 200 --report out_incidence       # a few minutes
python examples/churn/run_example.py --bootstrap 100 --report out_churn --lang he     # ~15 min
python examples/readmission/make_synthetic_admissions.py --out adm.csv
python examples/readmission/readmission_sensitivity.py adm.csv --status-col discharge_status \
    --planned-col planned --death-col death_date --bootstrap 100 --materiality 1 --report out_readm   # ~8 min
```

## Principles

- Purpose before convention, convention before preference.
- Never hide a denominator change.
- Competing events and incomplete follow-up are not "no event".
- Grain first.
- Pre-specify the baseline definition; do not choose the definition that gives the nicest number.

## Limitations

- Analytic CIs assume independent units; use the built-in cluster bootstrap for clustered data.
- Sensitivity shows how much a number moves under each definition, not which definition is closer to the truth. That needs validation evidence or design logic, which the skill asks for explicitly.
- The catalog is a checklist, not a standard. Conventions differ by country, data source and guideline version; verify against the current source you need to match.
- Example data are synthetic and only illustrate mechanisms. The magnitudes in your data will differ.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). New domains are welcome: a catalog section plus, ideally, a runnable example built on `scripts/fork_engine.py`, with tests.

## License

MIT
