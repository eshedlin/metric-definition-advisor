---
name: metric-definition-advisor
description: Use when defining, comparing or auditing a research or analytics metric or KPI, or explaining why two reports of it differ: maps definitional choices and quantifies how each changes the result.
---

# Metric Definition Advisor

Most wrong metrics are not coding bugs. They are definitional decisions nobody made on purpose.
This skill turns a metric into explicit **decision forks**, shows **how much each fork moves the number**, and recommends a definition **justified by the purpose of the metric**, not by habit.

**What you deliver**: a plain-language reader's report, finding first: the recommended definition for each purpose with its number, the decisions that really change it and why, what the data cannot check. The engine's decision package (bottom line, rationale cards, decision tree, inventory, full tables) is attached as the appendix; see `references/output-template.md`, "Two deliverables".

There is no universally "correct" definition. The right one depends on the **estimand**: what the number is supposed to mean and what decision it will feed. Every recommendation must be traced back to that.

## When to use

- "How should I define / operationalise X?", "What is the right case definition / code list / phenotype for X?"
- "Which is better, A or B?" for two definitions (e.g. PDC vs MPR, 30 vs 60-day inactivity)
- Two reports give "the same" metric different values, or a definition changed over time
- Designing a study, protocol, indicator, KPI or dashboard; reviewing someone's definition
- Testing how sensitive a result is to its definition

**Not for**: simply computing a metric whose definition is already fixed and not in question. Compute it directly.

## Choose the depth and the mode

**Depth**
- **Quick answer**: a narrow question about one or two forks ("PDC or MPR?"). Two to five sentences (see the template's "Quick answer"). No class (material / negligible / indeterminate) without a paired CI. Offer the full analysis.
- **Full analysis**: a metric to define or audit end to end. Follow the whole workflow and `references/output-template.md`.

**Mode**
| Mode | When | What it produces |
|---|---|---|
| **Data** | Record-level data attached or reachable | Every fork run on the data with the engine: estimate, numerator, denominator, deltas, CIs |
| **Aggregate** | Only counts / summary tables, or data too large to load | Framework §3 formulas fed with the real subgroup counts (e.g. share excluded and its rate) |
| **Planning** | No data yet (protocol, grant, design, dashboard spec) | Expected direction per fork, the formula that sets the size, and ready-to-run code |

Use the richest mode the data allow: the size of an effect in a specific dataset often surprises even experts. In planning mode never invent magnitudes.

If the user says they have data but has not provided it (e.g. "I have a claims extract"), ask for the file, or at least the column list, row count and date range. In the same reply, deliver planning mode with `compute` written against the stated or most likely columns, so the work continues without waiting.

## Workflow

### Step 1. Pin the estimand
Establish:
1. **Purpose**: comparing units (quality), describing burden (planning), individual risk (prediction), evaluating an intervention (causal), or monitoring a trend.
2. **Unit of inference and type of quantity**: event, person, provider, population; a share, a rate per person-time, an amount. A fork that changes the type of quantity (per admission vs per patient; start vs average headcount) is a question about the estimand: settle it with the user before running, not by the numbers.
3. **Population and period**.
4. **Comparisons** the number must support. If it must match an external benchmark, the benchmark's definition wins by default; deviations must be justified.
5. **Materiality**: the smallest change that would matter for the decision (e.g. the gap between providers, a target, a year-on-year change), and **why** it has that size.

**Ask or infer?** Ask only about items that would change the recommendation and cannot be inferred, usually purpose and materiality, in at most 2 short questions in one message.
- Full analysis on data: ask and wait for the answer before running the analysis.
- Quick answer or planning mode: state the assumptions, give the answer, and append the questions at the end.
- If the answer never comes (or the session is unattended), proceed with the stated assumptions and give a recommendation for each plausible purpose.

**Materiality when the user gives none**: prefer an external anchor (the gap between providers or groups being compared, a target, the usual year-on-year change), and pass the reason as `materiality_note` (the report prints it; label an assumption as an assumption). Only as a last resort use the reference CI half-width, labelled as a precision-based fallback, and also report each fork's relative change, because with very large data the half-width approaches zero and every fork would look material.

**Comparison purposes**: when the metric exists to compare units, years or groups, a fork that shifts everyone equally leaves the comparison unchanged, and a fork that acts differently across units can reverse a ranking while the overall rate barely moves. Quantify the contrast itself (`references/sensitivity-pattern.md` §7) and apply materiality to that. Pass `comparison=` to `report_bundle` for the ranking change and a chance range (placebo) for each decision that removes records that you list in `floors` (§7).

**Discrepancies** ("why do X and Y report different values?"): before enumerating forks, (1) put each source's *actual* definition side by side, fork by fork; (2) recompute both under one common definition and, where possible, under each other's definition; (3) report how much of the gap the definitions explain. The residual is not explained by definition (case-mix, real differences, coding intensity), and this skill cannot attribute it further.

**Per-period series** (monthly reports, trends): stress-test the quantity the report is used for (latest period, change, slope), returned as `value` (§7).

Write one sentence: *"The metric is meant to estimate ___ among ___ during ___, in order to ___."*

### Step 2. Load the references
- `references/framework.md` (always): the fork dimensions, how forks move a ratio, cross-cutting issues.
- `references/domains/catalog.md`: find the metric family and use its forks as a starting checklist, then still walk every framework dimension: the catalog is never exhaustive. If the metric is not there, derive the forks from the framework and say so.
- `references/sensitivity-pattern.md` (data mode): the engine API.
- Complete worked examples to copy: `examples/repeat_purchase/` and `examples/diabetes_readmission/` (real data) and `examples/readmission/`. They illustrate the pattern; they are not the scope of the skill.

### Step 3. Enumerate the forks, the inventory and the rationale
For each fork: options, **mechanism** (numerator, denominator, or both, and for whom), **expected direction**, what determines **magnitude**, and which **purpose** each option serves.

Write each fork as a **plain-language question** with plain-language options in the user's language (`question`, `labels`). The reader sees these, never the code identifiers.

**The reference definition** is the first option of every fork: a comparison point fixed in advance (usually the convention or benchmark definition). It is not a recommendation; recommendations live only in `recommend`. Never choose the reference, or any option, after seeing which gives the preferred number.

**Make the inventory complete.** Tag every fork with its framework dimension (`dimension`). For every dimension or cross-cutting issue with no tested fork, add an `inventory` item with status (`approximated`, `not_tested`, `not_evaluable`, `not_relevant`), reason and likely direction. Check the columns and the data documentation before declaring something not evaluable: a decision is often partly testable, or settled by how the data source was built.

**Record the rationale before computing anything.** For every fork, store:
- `rationale`: for each option, what it **measures**, when it is **right**, what you **give up**. Label assumptions as assumptions;
- `recommend`: for **every** purpose, the recommended option, **why**, and its `basis` (data / external evidence / assumption) and `certainty` (high / moderate / low) (the report lists any fork left without a recommendation, and every low-certainty choice);
- `convention`: what established measures do, with a verified citation (full APA entries in `references`).

The numbers then show how much each choice costs; they never decide which option is right.

### Step 4. Quantify
**Data mode**
- Profile the fields each fork depends on (missingness, invalid dates, duplicate keys, overlaps, data start/end, coverage). A fork whose driver field is unusable is not evaluable, not silently dropped.
- Write one `compute(data, cfg)` and a `FORKS` dict; map the user's column names inside `compute` and never modify their file. Choose `kind` and `unit` as in `references/sensitivity-pattern.md` §3 (an option that changes the type of quantity, e.g. a proportion vs events per person-time, must return a different `unit`).
- Run `run_forks` with a bootstrap (B = 200 to explore, ≥ 1000 for reported figures; cluster resampler when there are several rows per unit), then `report_bundle(..., purposes=, references=, inventory=, materiality=, materiality_note=)`. It writes `report.md`, `forest.png`, `tree.png` and `full_table.md` and returns warnings (missing dimensions, missing recommendations, missing materiality basis, untranslated text): resolve them or state them.

**Aggregate mode**: apply framework §3 with the real counts and show the arithmetic.

**Planning mode**: framework §3 for direction and bounds, plus `FORKS` (with rationale and recommendations) and a `compute` skeleton that will run unchanged on the data.

### Step 5. Recommend and justify
Sensitivity shows that a number **moves**, not which option is **closer to the truth**. For every fork that matters give: **logic** (fit to the estimand), **mathematics** (effect on numerator/denominator, bias avoided or accepted), **convention and evidence** (verified, full APA; if search is unavailable list the references to verify instead of citing from memory), and **basis and certainty** (data shown / external evidence / assumption; high / moderate / low).

Classes, only with a paired CI: **material** (CI entirely beyond ±m), **negligible** (CI entirely within ±m), **indeterminate** (CI crosses ±m). A CI that merely excludes zero is not material; a small point change with a wide CI is indeterminate, not negligible. Without a paired CI report the point change against m, labelled "uncertainty not assessed".

### Step 6. QA before returning
- Facts: every attributed convention checked against its source; every number in the text matches the report.
- Arithmetic: estimates recomputed from numerator/denominator; for statistics without one, an independent cross-check (e.g. KM without censoring equals the proportion).
- Consistency: each recommended definition in the bottom line matches the cards, the tree and the code.

## Output

Full analysis: `references/output-template.md` gives the sections, what the engine writes and what you add (the "what this number is for" paragraph, a sentence on interactions, the recommended definition in prose, the appendix). Basis and certainty come from `recommend`; write them by hand only in aggregate and planning mode. Write in the user's language; keep code, column names and formulas in English.

**Two deliverables.** The engine's `report.md` is the technical package, not the report. Write a reader's report from it (output-template, "Two deliverables"): the finding first, plain language, charts drawn from the rows (the consequence of each decision that changes the result, and every decision's change against the materiality), a table of what was chosen, why and with what certainty, what the data cannot answer, and the recommended definition in one sentence per purpose. Attach the package as the appendix.

## Principles

- **Purpose before convention, convention before preference.** Deviate from a standard definition only for a stated reason, and report the standard version as a sensitivity result.
- **Never hide a denominator change.** Exclusions that shrink the denominator are the most common silent bias.
- **Competing events are not "no event"**, and **incomplete follow-up is not "no event"**.
- **Grain first.** Decide event-level vs person-level before computing.
- **Moving is not wrong.** A large sensitivity is a reason to justify the choice carefully, not proof that one option is biased.
- **Be neutral.** Do not pick the definition that gives the "nicest" number, and never present the reference, the highest or the lowest result as the answer. If the user's preferred definition is weaker, say so and show the numbers.
