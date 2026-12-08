# Output template (full analysis)

The reader is deciding how to define a metric. Lead with the decision, not the method.
The table below is the structure of the **technical package** (`report_bundle` plus your additions). The reader's report drawn from it is described in "Two deliverables". Every section answers one question the reader has, in this order:

| # | Section | The reader's question | Written by |
|---|---|---|---|
| 1 | Bottom line | What is the recommended definition for my purpose, what number does it give, how does it differ from the reference, and how many decisions really matter? | engine |
| 1b | What this number is for | What is it meant to estimate, and which assumptions were made for me? | you |
| 2 | Decisions that change the result, then unresolved ones | Which choices must I make carefully, what does each option measure, what do you recommend for my purpose, and why? | engine (cards, with basis and certainty from `recommend`); you add what would resolve unresolved ones |
| 3 | Decision paths (tree) | How do the important choices combine, and which path leads to which number? | engine; you add one sentence on interactions |
| 4 | Decisions that do not change the result | What can I settle by convention, and why that option? | engine |
| 4b | Different quantities; could not be computed | Which options measure something else, and which could not be computed? | engine |
| 5 | What cannot be checked | Which choices were made for me by the data, and what could they hide? | engine (from the inventory) |
| 5b | Which decisions were considered | Did the analysis look at everything, and why were some decisions left out? | engine (inventory) |
| 6 | Recommended definition | What exactly do I implement? | you |
| 7 | Appendix | How was this computed, and can I verify it? | engine (full_table.md) plus you (profile, code, references) |

Language: write in the user's language. Every decision is shown as a **plain-language question** with **plain-language options** (set `question` and `labels` on each fork), never as a code identifier. In Hebrew or Arabic, start every line, list item and first table column with a word in that language; code blocks and formulas are exempt.

**Sorting rule** (everywhere decisions are listed, and in the forest plot): first by group, in this order: changes the result; unresolved; possibly important (point change at least m, no CI); compared without a materiality; does not change the result; point change below m (no CI); different quantity; could not be computed. Within a group, by the **size** of the change regardless of its sign. A clear −2.4 comes before an uncertain +0.1.

## Two deliverables: the reader's report and the technical package

`report_bundle` writes the **technical package**: complete and traceable, but dense (long tables, every alternative, engine wording). Do not hand it over as the report. Write a **reader's report** from it, in the user's language, and attach the package as the appendix.

The reader's report (an editable doc when the session offers one, otherwise a document file):
1. **Title phrased as the question or finding**, then one lead paragraph that answers it: how many decisions change the result, the largest with its size against the materiality, and what it does to the number or the ranking. Two or three bullets at most. If no decision changes the result, say so here. For decisions with a chance range, count them by the rule in sensitivity-pattern §7 (within chance = does not change the comparison); where this disagrees with the package's bottom line, follow the chance check and say so in one line.
2. **What we checked and why**: the data in one sentence (records, units, period), then a short table: purpose, materiality and why, units compared, the quantity each decision is judged on (e.g. the overall rate, or how far the units move relative to each other). One sentence on why that quantity fits the purpose.
3. **The decisions that change the result**, one subsection each, largest first: why it moves the number in plain words (the mechanism, with the one or two figures that show it), the chart that shows the consequence (for a comparison, the before/after ranking; otherwise the numerator and denominator under each option, or the paths of the tree), and, when there is one, the shift against the top of the chance range (ratio), in plain words. Then the **unresolved decisions**, one line each with what would resolve them.
4. **The other decisions**: one chart of every decision's change with its CI against the materiality line, then a table: decision · what we chose · why · certainty (one line each, plain words).
5. **What the data cannot answer**: three to five bullets from the inventory, each with what it could hide, plus any warning from `report_bundle` that could not be resolved.
6. **The recommended definition**: one plain sentence per purpose (a block quote each); each with its number and CI; if the recommendations differ, one line on which decision separates them. Then how it was checked (four numbered steps at most), and full APA references.

Rows for the charts: for the change chart, the compared rows of `res` (fork, option, delta_abs, delta_ci_low, delta_ci_high), ordered by the sorting rule (`ranked_decisions(res, forks, materiality)` gives them); for the ranking, `rank_table(values(data, base), values(data, recommended_config(forks, purpose, base)))`, where `base = res.attrs["baseline"]` and `purpose` is the comparison purpose (`comparison["purpose"]`).

Rules: no code identifiers, option codes or engine class names ("negligible", "point outside bootstrap CI") in the reader's report; do not repeat figures across sections, except the headline result, which appears in the lead and in the recommended definition, with the same rounding; in a document that renders live charts, hand it the rows, not the PNG; every chart has a title that states the finding with its number; sentences under 25 words; the method lives in the appendix. Check every number in the reader's report against the technical package before handing over. In a right-to-left language, a markdown reader's report is wrapped with `rtl_markdown()` so that GitHub and other viewers lay out its tables from the right (the engine does this for its own files when `lang="he"`).

## Data mode: let the engine write it

`report_bundle()` (in `scripts/fork_engine.py`) writes `report.md` with sections 1, 2, 3, 4, 4b, 5, 5b and the references, in that order: the bottom line (each recommended definition with its number, CI and every departure from the reference, any fork that has no recommendation, the reference, the range across the recommended definitions, the counts, the materiality and its basis), a rationale card per decision that matters (options, what each measures, when it is right, what it costs, result, change with CI, recommendation per purpose, convention, approximation note), the tree with each purpose's recommended path, the decisions that do not change the result with the reason for the recommended option, and the inventory. It also writes `forest.png`, `tree.png` and `full_table.md`. These rules apply to the technical package. Do not rewrite these sections: add 1b, what would resolve each unresolved decision in 2, a sentence on interactions in 3, section 6 and the rest of 7, and resolve or state every warning `report_bundle` returns. Show the images inline or attach them.

## Section contents

```
## 1. Bottom line
- For each purpose: the recommended definition's number with its CI, and how that definition differs
  from the reference (or "same as the reference"); forks with no recommendation for that purpose.
- The reference definition (a comparison point fixed in advance, not a recommendation).
- Range across the recommended definitions (not across options nobody recommends).
- How many decisions change the result; how many are unresolved; the materiality m and why it has
  that size (owner / gap between compared units / an assumption / precision fallback = CI half-width,
  then also judge by relative change).
Below it: the forest plot.

## 1b. What this number is for                      (2-3 lines)
The metric is meant to estimate ___ among ___ during ___, in order to ___.
Assumptions made without the user's confirmation, and how the recommendation would change
under the main alternative purpose if the user could not be asked.

## 2. Decisions that change the result              (one rationale card per decision, largest first)
Question in plain words. A table with one row per option:
  option | what it measures | right when | what you give up | result | change vs reference (95% CI)
- Recommendation per purpose and why: logic (fits the purpose), mathematics (what it does to
  numerator/denominator, which bias it avoids or accepts), convention/evidence (APA citation).
- The rationale was written before the results were computed; the result column shows the
  cost of each choice, not which one is right.
- Basis: data shown here / external evidence / assumption. Certainty: high / moderate / low (recorded in `recommend`; the engine prints them and lists low-certainty choices in the bottom line).
- What would change if the other option were chosen (decision, ranking, trend).
Then, separately: unresolved decisions (CI overlaps ±m) and what would resolve them.
Sensitivity shows that a number moves, not which option is closer to the truth: say which
option is closer to the truth only when validation evidence or design logic supports it.

## 3. Decision paths
The tree (tree.png and the indented list): the important decisions combined in decision order,
every path's result, the recommended path for each purpose highlighted in its own colour,
the reference outlined as reference only. Point out where one decision makes another irrelevant
or where two decisions together move the number more than either alone.

## 4. Decisions that do not change the result      (one line each, largest first)
Question, alternative, change. "Settle by convention: ___."

## 5. What cannot be checked in these data
Each decision the data do not allow testing (no dates, precomputed flags, no linkage, ...),
what it could hide, and its likely direction.

## 5b. Which decisions were considered
The inventory, one row per decision, ordered by framework dimension:
  dimension | decision | status (tested / tested approximately / possible, not tested /
  cannot be checked / not relevant) | reason or what it may hide | likely direction
Every dimension appears at least once; a dimension with nothing considered is shown as such.

## 6. Recommended definition
One paragraph precise enough to implement without questions: unit, eligibility, exclusions,
event, time zero, window and boundary, episode rules, washout, censoring rule, competing
events, coverage, attribution, summary/adjustment. Then a methods-section paragraph
(aligned with RECORD for routinely collected health data).

## 7. Appendix
Full table (full_table.md: numerators, denominators, CIs, CI method, B, number of clusters),
data profile, code, references (APA 7, only verified sources; mark anything unverified).
```

## Aggregate mode

Same sections. There is no paired CI, so no decision is classed as changing or not changing the result: list decisions by the size of the point change, with the arithmetic shown, labelled "uncertainty not assessed". Skip the tree unless the joint combinations can be computed.

## Planning mode (no data)

Same order, with these contents:
1. **Bottom line**: the recommended definition for each purpose in one or two sentences, the reference (convention) definition, and the two or three decisions expected to move the number most, each with its expected direction and the formula from framework §3 that sets its size (e.g. excluding a share p of units whose own rate is r_S changes the rate r by p·(r − r_S)/(1 − p), framework §3.1; for in-hospital deaths r_S = 0, so excluding them raises the rate by r·p/(1 − p)). No number, no range, no classes.
2. **Decisions expected to matter**: the rationale card without the result columns (option, what it measures, right when, what you give up), the recommendation per purpose and why, the convention.
3. **Tree**: skip, or describe in words which decisions depend on others.
4. **Decisions expected not to matter**: one line each, with the reason.
5 and 5b. **What the data will need, and the inventory**: every dimension with its planned handling and the fields needed to test it; mark what will be not evaluable if a field is missing.
6. **Recommended definition**, then the `FORKS` and `compute` skeleton that will produce the full report once data arrive.

## Quick answer

Two to five sentences: the recommendation for the one or two decisions asked about, the reason, the expected direction and size of the difference, one verified reference if one exists. No class without a paired CI. Offer the full analysis.
