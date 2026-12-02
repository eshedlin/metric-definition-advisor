---
name: metric-definition-advisor
description: Use when choosing how to define or calculate a metric or variable for research or analytics in any field (e.g. incidence, prevalence, mortality, length of stay, adherence, readmission, churn, conversion, completion rates). Maps every definitional fork, quantifies how each choice moves the result, and justifies a recommendation logically, mathematically and from the literature.
---

# Metric Definition Advisor

Most wrong metrics are not coding bugs. They are definitional decisions nobody made on purpose.
This skill turns a metric into an explicit set of **decision forks**, shows **how much each fork moves the number**, and recommends a definition **justified by the research question**, not by habit.

There is no universally "correct" definition. The right one depends on the **estimand**: what the number is supposed to mean and what decision it will feed. Every recommendation must be traced back to that.

## When to use

- "How should I calculate X?" / "What is the right definition of X?"
- Two sources report "the same" metric with different values
- Designing a study, protocol, dashboard or indicator before building it
- Reviewing someone else's metric definition

## Two modes (choose automatically)

| Mode | When | What it produces |
|---|---|---|
| **Data mode** | A dataset is attached or reachable | Runs every fork on the real data: rate, numerator, denominator, delta vs baseline, CI |
| **Planning mode** | No data yet (protocol, grant, design) | Expected direction of each fork, analytic bounds from formulas, and the exact code to run later |

If data exists, always use data mode: the size of an effect in a specific dataset often surprises even experts (e.g. censoring at the data end can be negligible in a 10-year file and large in a 1-year file). In planning mode, never invent magnitudes; give direction, the formula, and what determines size.

## Workflow

### Step 1. Pin the estimand (do not skip)
Ask, or infer and state explicitly:
1. **Purpose**: comparing providers (quality), describing burden (planning), individual risk (clinical/prediction), evaluating an intervention (causal), or monitoring a trend.
2. **Unit of inference**: event, person, provider, population.
3. **Population and period**.
4. **Comparisons** the number must support (over time, between units, against a benchmark). If it must be compared to an external benchmark, the external definition wins by default; deviations must be justified.

Write one sentence: *"The metric is meant to estimate ___ among ___ during ___, in order to ___."*

### Step 2. Load the domain reference
- Read `references/framework.md` (always): the 11 generic fork dimensions and the mathematics of how forks move a ratio.
- Read `references/domains/catalog.md` and find the metric family (health, business, education/social). Use its fork list as a starting checklist, then still walk all 11 framework dimensions: the catalog is never exhaustive.
- If the metric is not in the catalog, derive the forks from the framework dimensions and say that the domain is not pre-documented.
- For a fully worked pattern, look at `examples/` (incidence, churn, readmission). They are illustrations, not the scope of this skill.

### Step 3. Enumerate the forks
For each fork list: options, **mechanism** (does it change numerator, denominator, or both, and for whom), **expected direction**, what determines **magnitude**, and which **purpose** each option serves. Drop forks that are irrelevant to this dataset, but say why.

### Step 4. Quantify
**Data mode**
- Use `scripts/fork_engine.py` for any metric, following `references/sensitivity-pattern.md`: write one `compute(data, cfg)` function and a `FORKS` dict; the engine runs the baseline, flips one fork at a time (OFAT), optionally runs a small grid of interacting forks, and returns a Markdown report with deltas and naive CIs.
- Map the user's column names inside `compute`; never rename or modify their file.
- Pre-specify the baseline (the definition you would recommend before seeing results).
- If units are clustered (several events per person, people per site), run with `bootstrap=` and `cluster_resampler(id)` and report the paired CI of each delta. Analytic CIs assume independence.
- Use `NotEvaluable` for configurations that cannot be computed validly, and return `"unit"` when an option changes the metric's unit.
- Always report numerator and denominator, not just the rate. A rate that stays flat while both parts move is a finding.
- First profile the fields each fork depends on (missingness, date validity, duplicate keys, overlapping stays). A fork cannot be evaluated on a field that is 40% missing; report that instead.

**Planning mode**
- Use the formulas in `framework.md` §3 to give direction and bounds.
- Provide the code the user will run once data arrives.

### Step 5. Recommend and justify
For every fork give the chosen option with three layers of justification:
1. **Logical**: why this option matches the estimand from Step 1.
2. **Mathematical**: what it does to the numerator/denominator and the direction/size of bias avoided or accepted.
3. **Conventional**: what established measures or guidelines do, with full APA references. Only cite sources you have verified; if unsure, search, or say the convention is unverified.

Then state **what the metric cannot tell you** (limits of inference) and which forks remain sensitive (results that change conclusions under a reasonable alternative).

### Step 6. QA before returning
- Facts: every convention attributed to a source was checked against that source.
- Arithmetic: rates recomputed from numerator/denominator; deltas recomputed.
- Consistency: the recommended definition in the summary matches the one in the fork table and the code.

## Output format

Use `references/output-template.md`. Order:
1. Estimand sentence
2. Recommended definition (one precise paragraph a programmer could implement without asking)
3. Fork table (fork, options, mechanism, direction, chosen, why)
4. Sensitivity table (data mode) or expected-direction table (planning mode)
5. Which forks change the conclusion
6. Limits of inference
7. Reporting checklist (what must be written in the methods section)
8. References (APA)

Write in the user's language. Keep code, column names and formulas in English.

## Principles

- **Purpose before convention, convention before preference.** Deviate from a standard definition only for a stated reason, and report the standard version as a sensitivity result.
- **Never hide a denominator change.** Exclusions that shrink the denominator are the most common silent bias.
- **Competing events are not "no event".** Death, emigration, loss of coverage before the outcome can occur must be handled explicitly.
- **Incomplete follow-up is not "no event".** Censoring at data end must be handled.
- **Grain first.** Decide event-level vs person-level before computing anything; mixing grains produces fan-out and double counting.
- **Be neutral.** Do not pick the definition that gives the "nicest" number. If the user's preferred definition is weaker, say so and show the numbers.
