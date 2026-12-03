# metric-definition-advisor

**A Claude skill for deciding how to define a metric.** Give it a metric (30-day readmission, incidence, churn, adherence...) and, ideally, your data. It finds every definitional decision hidden in the metric, measures how much each one moves the number, and tells you which decisions actually matter, which you can settle by convention, and what your data cannot check.

Most wrong numbers are not coding bugs. They are decisions nobody made on purpose: who is in the denominator, when the clock starts, what happens to people who die or leave, whether a transfer is a readmission.

## What you get

Two deliverables: a short **reader's report** in plain language (the finding first, two or three charts, a table of what was chosen and why, what the data cannot answer, the recommended definition), and the **technical package** behind it, described below. See [an example reader's report](examples/noshow_neighbourhoods/output/reader_report.md).

**1. The bottom line.** For each purpose, the recommended definition, every way it differs from the reference definition, its number with a CI, and how many decisions really change the result.

**2. The reasoning behind every decision that matters.** The numbers show what each choice costs; they never decide which option is right. For each decision the report shows what every option actually measures, when it is the right choice, what you give up with it, and the recommendation for each purpose with its reasons and the established convention. The rationale is written before the results are computed, so it cannot be fitted to the numbers.

| Option | What it measures | Right when | What you give up |
|---|---|---|---|
| every admission | share of discharges followed by a readmission | the question is about hospitals or the system | frequent admitters weigh more |
| each patient's first admission | risk of a patient after an admission | the question is about patients | drops repeat admissions; lower rate by design |

**3. Every decision, sorted by how much it matters.** Each alternative's change in the number with its 95% CI. The shaded band is the materiality threshold, the smallest change that would matter for your decision:

![Forest plot of definitional decisions](docs/img/forest.png)

- **Changes the result**: the CI lies entirely outside the band. Choose carefully, using the reasoning above.
- **Does not change it**: the CI lies entirely inside the band. Settle by convention.
- **Unresolved**: the CI crosses the band edge. The data cannot tell; the report says what would resolve it.

**4. The decision tree.** How the important decisions combine, and which path leads to which number. The path recommended for each purpose is highlighted in its own colour; the reference definition is only the comparison point. Paths appear in decision order, never sorted by value, so a higher number never looks like a better one.

![Decision tree](docs/img/tree.png)

**5. What was considered, and what cannot be checked.** An inventory across every dimension of the definition (who is in the denominator, what counts as an event, when the clock starts, follow-up, competing events, coverage...), showing what was tested, approximated, left out or impossible to check with these data, with the reason and the likely direction of the bias, so the reader knows what the number may hide.

**6. The recommended definition**, precise enough to implement, a methods paragraph, and an appendix with every number, CI, the bootstrap details and references.

Reports are written in the user's language, with every decision phrased as a plain-language question. The engine's own report text exists in English and Hebrew; the questions, labels and rationale you write are shown as written, so supply them in the report language (the engine warns about any that are missing).

Works for any field: epidemiology and health services (incidence, prevalence, mortality, length of stay, adherence, persistence, readmission, screening, test positivity, survival), business (churn, retention, conversion, engagement, ARPU), education and survey research. Without data, it works in planning mode: expected directions, the formulas that set the size, and code ready for when the data arrive.

## Structure

```
SKILL.md                         workflow the model follows
references/framework.md          11 fork dimensions, cross-cutting issues, the mathematics of forks
references/domains/catalog.md    key forks by metric family (health, business, education/social)
references/sensitivity-pattern.md how to quantify forks on real data
references/output-template.md    reader's report and technical package structure
scripts/fork_engine.py           engine: sensitivity, bootstrap, decision report, forest plot, decision tree
tests/                           pytest suite, incl. hand-computed known answers
examples/incidence/              washout, lookback, case confirmation (synthetic)
examples/churn/                  inactivity threshold, churn month, returners (synthetic)
examples/readmission/            transfers, competing death, censoring, grain (synthetic; CLI on any admissions file)
examples/repeat_purchase/        real data (CDNOW): repeat purchase rate, rationale, inventory, two purposes
examples/diabetes_readmission/   real data (UCI, 130 US hospitals): 30-day readmission, three purposes
examples/noshow_neighbourhoods/  real data (Vitória, Brazil): no-show rate to compare neighbourhoods; comparison helpers, EN + HE
```

Every example folder has an `output/` folder with the results of its run: a plain-language **reader's report** (`reader_report.md`, the deliverable) and the **technical package** from `report_bundle` (`report.md`, `forest.png`, `tree.png`, `full_table.md`, and `ranks.png` for a comparison).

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

PURPOSES = {"retention": "triggering retention action", "reporting": "monthly management reporting"}
FORKS = {   # first option of each fork = the reference definition (a comparison point, not a recommendation)
    "threshold_days": {
        "options": [60, 30, 90], "dimension": "window",
        "question": "After how many days without activity is a customer churned?",
        "labels": {60: "60 days", 30: "30 days", 90: "90 days"},
        # written BEFORE computing anything:
        "rationale": {60: {"measures": "customers silent for two months", "use_when": "most return within weeks",
                           "cost": "seasonal customers count as churned"},
                      30: {"measures": "customers silent for a month", "use_when": "early warning",
                           "cost": "many false churners"},
                      90: {"measures": "customers silent for a quarter", "use_when": "reporting real losses",
                           "cost": "churn is known later"}},
        "recommend": {"retention": {"option": 60, "why": "Early enough to act, fewer false alarms than 30."},
                      "reporting": {"option": 90, "why": "A loss should be real before it is reported."}}},
    # ... one entry per decision, each with a dimension, rationale and recommendation
}
INVENTORY = [   # every framework dimension with no tested fork
    {"dimension": "competing", "question": "Accounts closed by the company?", "status": "not_evaluable",
     "reason": "no closure reason in the logs", "direction": "up"},
]

def compute(data, cfg):
    ...  # your metric under one definition
    return {"numerator": k, "denominator": n}

rs = cluster_resampler("customer_id")      # or row_resampler() when rows are independent
res = run_forks(data, compute, FORKS, bootstrap=1000, resample=rs, seed=1)
out = report_bundle(data, compute, FORKS, res, "out/", "Monthly churn", materiality=0.01,
                    materiality_note="the month-to-month change the retention team acts on",
                    purposes=PURPOSES, inventory=INVENTORY, lang="en", bootstrap=1000, resample=rs, seed=1)
print(out["warnings"])   # missing dimensions, recommendations, translations
# out/report.md  out/forest.png  out/tree.png  out/full_table.md
```

Run the examples and tests:
```bash
pip install -r requirements-dev.txt
pytest -q
python examples/incidence/run_example.py --bootstrap 200 --report out_incidence       # a few minutes
python examples/churn/run_example.py --bootstrap 100 --report out_churn --lang he     # ~10 min
python examples/readmission/make_synthetic_admissions.py --out adm.csv
python examples/readmission/readmission_sensitivity.py adm.csv --status-col discharge_status \
    --planned-col planned --death-col death_date --bootstrap 100 --materiality 1 --report out_readm   # ~8 min
pip install lifetimes   # ships the CDNOW data
python examples/repeat_purchase/run_example.py 1000 out_repeat                         # ~10 min
# download diabetic_data.csv from the UCI page linked in examples/diabetes_readmission/README.md
python examples/diabetes_readmission/run_example.py diabetic_data.csv 1000 out_diabetes  # ~25 min
# download KaggleV2-May-2016.csv from the Kaggle page linked in examples/noshow_neighbourhoods/README.md
python examples/noshow_neighbourhoods/run_example.py KaggleV2-May-2016.csv 1000 out_noshow   # ~12 min
```

## Principles

- Purpose before convention, convention before preference.
- Never hide a denominator change.
- Competing events and incomplete follow-up are not "no event".
- Grain first.
- Fix the reference definition and write the rationale before computing; never choose the definition that gives the nicest number.

## Limitations

- Analytic CIs assume independent units; use the built-in cluster bootstrap for clustered data.
- Sensitivity shows how much a number moves under each definition, not which definition is closer to the truth. That needs validation evidence or design logic, which the skill asks for explicitly.
- The catalog is a checklist, not a standard. Conventions differ by country, data source and guideline version; verify against the current source you need to match.
- Except for the CDNOW, diabetes and no-show examples, example data are synthetic and only illustrate mechanisms. The magnitudes in your data will differ.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). New domains are welcome: a catalog section plus, ideally, a runnable example built on `scripts/fork_engine.py`, with tests.

## License

MIT
