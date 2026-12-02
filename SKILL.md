---
name: metric-definition-advisor
description: Use when choosing, comparing or auditing how a research or analytics metric is defined, or why two reports of it differ: maps definitional choices and quantifies how each changes the result.
---

# Metric Definition Advisor

Most wrong metrics are not coding bugs. They are definitional decisions nobody made on purpose.
This skill turns a metric into explicit **decision forks**, shows **how much each fork moves the number**, and recommends a definition **justified by the purpose of the metric**, not by habit.

**What you deliver**: a decision report that opens with the bottom line (the number, its range across reasonable definitions, how many decisions really change it), then the decisions that change the result with a recommendation for each, a decision tree showing how they combine, what can be settled by convention, and what the data cannot check. Methods and tables go to an appendix.

There is no universally "correct" definition. The right one depends on the **estimand**: what the number is supposed to mean and what decision it will feed. Every recommendation must be traced back to that.

## When to use

- "How should I define / operationalise X?", "What is the right case definition / code list / phenotype for X?"
- "Which is better, A or B?" for two definitions (e.g. PDC vs MPR, 30 vs 60-day inactivity)
- Two reports give "the same" metric different values, or a definition changed over time
- Designing a study, protocol, indicator or dashboard; reviewing someone's definition
- Testing how sensitive a result is to its definition

**Not for**: simply computing a metric whose definition is already fixed and not in question. Compute it directly.

## Choose the depth and the mode

**Depth**
- **Quick answer**: a narrow question about one or two forks ("PDC or MPR?"). Answer in a few paragraphs: estimand assumption, the fork, mechanism, direction, recommendation with reason, and one verified reference if one exists (otherwise say none was verified). No class (material / negligible / indeterminate) without a paired CI. Offer the full analysis.
- **Full analysis**: a metric to define or audit end to end. Follow the whole workflow and the output template.

**Mode**
| Mode | When | What it produces |
|---|---|---|
| **Data** | Record-level data attached or reachable | Every fork run on the data with the engine: estimate, numerator, denominator, deltas, CIs |
| **Aggregate** | Only counts / summary tables, or data too large to load | Framework §3 formulas fed with the real subgroup counts (e.g. share excluded and its rate) |
| **Planning** | No data yet (protocol, grant, design) | Expected direction per fork, the formula that sets the size, and ready-to-run code |

Use the richest mode the data allow: the size of an effect in a specific dataset often surprises even experts. In planning mode never invent magnitudes.

If the user says they have data but has not provided it (e.g. "I have a claims extract"), ask for the file, or at least the column list, row count and date range. In the same reply, deliver planning mode with `compute` written against the stated or most likely columns, so the work continues without waiting.

## Workflow

### Step 1. Pin the estimand
Establish:
1. **Purpose**: comparing units (quality), describing burden (planning), individual risk (prediction), evaluating an intervention (causal), or monitoring a trend.
2. **Unit of inference**: event, person, provider, population.
3. **Population and period**.
4. **Comparisons** the number must support. If it must match an external benchmark, the benchmark's definition wins by default; deviations must be justified.
5. **Materiality**: the smallest change that would matter for the decision (e.g. the gap between providers, a target, a year-on-year change).

**Ask or infer?** Ask only about items that would change the recommendation and cannot be inferred, usually purpose and materiality, in at most 2 short questions in one message.
- Full analysis on data: ask and wait for the answer before running the analysis.
- Quick answer or planning mode: state the assumptions, give the answer, and append the questions at the end.
- If the answer never comes (or the session is unattended), proceed with the stated assumptions and show how the recommendation would change under the main alternative purpose.

**Materiality when the user gives none**: prefer an external anchor (the gap between providers or groups being compared, a target, the usual year-on-year change). Only as a last resort use the baseline CI half-width, label it in the output as a precision-based fallback, and also report each fork's relative change (Δ rel; not for contrasts or near-zero baselines), because with very large data the half-width approaches zero and every fork would look material.

**Comparison purposes**: when the metric exists to compare units, years or groups, a fork that shifts everyone equally leaves the comparison unchanged, and a fork that acts differently across units can reverse a ranking while the overall rate barely moves. Then quantify the contrast itself, not only the overall estimate: have `compute` return the group difference, ratio, trend slope or a rank statistic as `value` (see `references/sensitivity-pattern.md` §7) and apply materiality to that.

**Discrepancies** ("why do X and Y report different values?"): before enumerating forks, (1) put each source's *actual* definition side by side, fork by fork; (2) recompute both under one common definition and, where possible, under each other's definition; (3) report how much of the gap the definitions explain. The residual is not explained by definition (case-mix, real differences in care, and coding intensity when the common definition is code-based; a definition based on clinical criteria can test coding intensity), and this skill cannot attribute it further.

**Per-period series** (monthly reports, trends): stress-test the quantity the report is used for, e.g. the latest period, the period-to-period change or the slope, returned as `value` (`references/sensitivity-pattern.md` §7).

Write one sentence: *"The metric is meant to estimate ___ among ___ during ___, in order to ___."*

### Step 2. Load the references
- Read `references/framework.md` (always): the generic fork dimensions, the mathematics of how forks move a ratio, and the cross-cutting issues (attribution, data vintage, coding changes, measurement validity, outliers, small numbers).
- Read `references/domains/catalog.md` and find the metric family. Use its forks as a starting checklist, then still walk every framework dimension: the catalog is never exhaustive.
- If the metric is not in the catalog, derive the forks from the framework and say the domain is not pre-documented.
- `examples/` holds runnable worked examples (incidence, churn, readmission). They illustrate the pattern; they are not the scope of the skill.

### Step 3. Enumerate the forks
For each fork: options, **mechanism** (numerator, denominator, or both, and for whom), **expected direction**, what determines **magnitude**, and which **purpose** each option serves. Drop forks irrelevant to this data, but say why.

Write each fork as a **plain-language question** with plain-language options, in the user's language (e.g. "Count every admission, or only each patient's first?"), and store them on the fork as `question` and `labels`. The reader sees these, never the code identifiers.

**Make the inventory complete.** Tag every fork with its framework dimension (`dimension`: grain, eligibility, event, time_zero, window, episodes, lookback, follow_up, competing, coverage, aggregation, or a cross-cutting issue: attribution, vintage, coding_change, validity, outliers, small_numbers). For every dimension that has no tested fork, add an `inventory` item with its status (`approximated`, `not_tested`, `not_evaluable`, `not_relevant`), the reason, and the likely direction of the bias it may hide. Check the columns again before declaring something not evaluable: a decision is often partly testable (e.g. planned readmissions from the admission type of readmissions that appear in the file), and an approximation with its coverage stated is better than silence. `check_inventory()` lists dimensions with nothing considered, and `report_bundle` warns about them.

**Record the rationale before computing anything** (it must not be fitted to the numbers afterwards). For every fork that could plausibly matter, store on the fork:
- `rationale`: for each option, what it **measures**, when it is the **right** choice, and what you **give up** with it;
- `recommend`: for each purpose the metric may serve, the recommended option and **why**;
- `convention`: what established measures do, with a verified citation (pass the full APA entries as `references`).

The numbers then show how much each choice costs; they never decide which option is right. A higher or lower value is not a reason to choose an option. If the purpose is unknown, give a recommendation for each plausible purpose (e.g. comparing quality vs describing burden; patient risk vs system workload).

### Step 4. Quantify
**Data mode**
- First profile the fields each fork depends on (missingness, invalid or reversed dates, duplicate keys, overlapping records, data start/end, coverage). A fork whose driver field is largely missing is reported as not evaluable, not silently dropped.
- Use the engine as described in `references/sensitivity-pattern.md` (API, kinds, `NotEvaluable`, `unit`, resamplers, cost). Import it with this skill's absolute path:
  ```python
  import sys; sys.path.insert(0, "<absolute path of this skill>/scripts")
  from fork_engine import (run_forks, report_bundle, cluster_resampler, row_resampler,
                           NotEvaluable, km_at, aj_cif_at)
  ```
- `run_forks(...)` computes every alternative; `report_bundle(..., purposes=..., references=...)` then writes the decision report (`report.md`, with a rationale card per decision that matters and the recommended definition for each purpose), the forest plot (`forest.png`), the decision tree (`tree.png`, recommended path per purpose highlighted, reference marked as reference only) and the full table (`full_table.md`) in the user's language (`lang="en"` or `"he"`).
- The **reference** definition (first option of each fork) is only the comparison point for the changes. Name it as such; never present it, or the highest or lowest result, as the answer.
- Write one `compute(data, cfg)` and a `FORKS` dict; map the user's column names inside `compute` and never modify their file. Pre-specify the baseline (the definition you would recommend before seeing results).
- Always bootstrap: `cluster_resampler(id)` when there are several rows per unit of inference, `row_resampler()` otherwise. B = 200 to explore, B ≥ 1000 for reported figures and classes; state B and the number of clusters. With fewer than 50 clusters (e.g. sites) classes are anti-conservative; treat them cautiously.
- Report numerator and denominator, not just the estimate. A flat estimate with moving parts is a finding.

**Aggregate mode**: apply framework §3 with the real counts and show the arithmetic.

**Planning mode**: framework §3 for direction and bounds, plus `FORKS` and a `compute` skeleton that will run unchanged on the data.

### Step 5. Recommend and justify
Sensitivity shows that a number **moves**, not which option is **closer to the truth**. Keep these apart.

For every fork give the chosen option with:
1. **Logic**: why it matches the estimand.
2. **Mathematics**: what it does to numerator/denominator, and the direction/size of bias avoided or accepted.
3. **Convention and evidence**: what established measures do, and any validation evidence (PPV, sensitivity against a gold standard), with full APA references. Cite only sources you have verified. If search is unavailable, give the logic and mathematics, and list the references to verify instead of citing from memory.
4. **Basis and certainty**: whether the choice rests on the data shown, on external evidence, or on an assumption, and a certainty grade (high / moderate / low).

Then state the **limits of inference** and, where a paired CI exists, classify every fork by where the paired CI of its change sits relative to the materiality m: **material** (CI entirely beyond ±m), **negligible** (CI entirely within ±m), or **indeterminate** (CI overlaps ±m; more data or a better design is needed). A CI that merely excludes zero is not enough to call a fork material, and a point change below m with a wide CI is indeterminate, not negligible. Without a paired CI (aggregate or planning mode, quick answers) report the point change against m, labelled "uncertainty not assessed"; do not assign a class.

### Step 6. QA before returning
- Facts: every attributed convention checked against its source.
- Arithmetic: estimates recomputed from numerator/denominator; deltas recomputed. For statistics without a numerator (survival, medians, contrasts), cross-check against an independent route: e.g. KM without censoring equals the simple proportion, KM against an established library if available, a contrast against the two estimates it is built from.
- Consistency: the recommended definition matches the fork table and the code.

## Output format

Full analysis: follow `references/output-template.md`, in this order:
1. **Bottom line**: the number under the recommended definition for each purpose (with its CI), the reference, the range across the decisions that matter, how many decisions change it. Then the forest plot.
2. **Decisions that change the result**, largest first, each as a rationale card: every option with what it measures, when it is right, what it costs and its result; the recommendation per purpose and why; the convention. Then unresolved ones and what would resolve them.
3. **Decision paths**: the tree of the important decisions in decision order (never sorted by value), the recommended path for each purpose highlighted, with a sentence on where decisions interact.
4. **Decisions that do not change the result**: one line each, settle by convention.
5. **What cannot be checked** in these data: each item with the reason and the direction of the bias it may hide.
5b. **Which decisions were considered**: the inventory by dimension, so the reader sees what was tested, approximated, not tested, not checkable or not relevant, and why.
6. **Recommended definition** and a methods paragraph.
7. **Appendix**: full table, CI method, B, clusters, profile, references.

Sort decisions everywhere by group (changes the result, unresolved, does not change it) and within a group by the size of the change regardless of sign. Write in the user's language; keep code, column names and formulas in English.

## Principles

- **Purpose before convention, convention before preference.** Deviate from a standard definition only for a stated reason, and report the standard version as a sensitivity result.
- **Never hide a denominator change.** Exclusions that shrink the denominator are the most common silent bias.
- **Competing events are not "no event".** Death, emigration, loss of coverage must be handled explicitly.
- **Incomplete follow-up is not "no event".** Censoring at data end must be handled.
- **Grain first.** Decide event-level vs person-level before computing; mixing grains causes fan-out and double counting.
- **Moving is not wrong.** A large sensitivity is a reason to justify the choice carefully, not proof that one option is biased.
- **Be neutral.** Do not pick the definition that gives the "nicest" number. If the user's preferred definition is weaker, say so and show the numbers.
