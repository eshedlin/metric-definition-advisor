# Output template (full analysis)

The reader is deciding how to define a metric. Lead with the decision, not the method.
Every section answers one question the reader has, in this order:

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

## Data mode: let the engine write it

`report_bundle()` (in `scripts/fork_engine.py`) writes `report.md` with sections 1, 2, 3, 4, 4b, 5, 5b and the references, in that order: the bottom line (each recommended definition with its number, CI and every departure from the reference, any fork that has no recommendation, the reference, the range across the recommended definitions, the counts, the materiality and its basis), a rationale card per decision that matters (options, what each measures, when it is right, what it costs, result, change with CI, recommendation per purpose, convention, approximation note), the tree with each purpose's recommended path, the decisions that do not change the result with the reason for the recommended option, and the inventory. It also writes `forest.png`, `tree.png` and `full_table.md`. Do not rewrite these sections: add 1b, what would resolve each unresolved decision in 2, a sentence on interactions in 3, section 6 and the rest of 7, and resolve or state every warning `report_bundle` returns. Show the images inline or attach them.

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
