# Output template (full analysis)

The reader is deciding how to define a metric. Lead with the decision, not the method.
Every section answers one question the reader has, in this order:

| # | Section | The reader's question |
|---|---|---|
| 1 | Bottom line | What is the number, how much does it depend on the definition, and how many decisions really matter? |
| 2 | Decisions that change the result | Which choices must I make carefully, what does each option actually measure, what do you recommend for my purpose, and why? |
| 3 | Decision paths (tree) | How do the important choices combine, and which path leads to which number? |
| 4 | Decisions that do not change the result | What can I settle by convention without debate? |
| 5 | What cannot be checked | Which choices were made for me by the data, and what could they hide? |
| 5b | Which decisions were considered | Did the analysis look at everything, and why were some decisions left out? |
| 6 | Recommended definition | What exactly do I implement? |
| 7 | Appendix | How was this computed, and can I verify it? |

Language: write in the user's language. Every decision is shown as a **plain-language question** with **plain-language options** (set `question` and `labels` on each fork), never as a code identifier. In Hebrew or Arabic, start every line, list item and first table column with a word in that language; code blocks and formulas are exempt.

**Sorting rule** (everywhere decisions are listed, and in the forest plot): first by group (changes the result, then unresolved, then does not change the result), and within a group by the **size** of the change regardless of its sign. A clear −2.4 comes before an uncertain +0.1.

## Data mode: let the engine write it

`report_bundle()` (in `scripts/fork_engine.py`) writes sections 1–5 and the appendix table:
`report.md`, `forest.png` (every alternative's change with its CI, sorted as above, with the ±materiality band) and `tree.png` (decision tree, baseline path highlighted). Then add sections 1b, 2's "why", 6 and 7's prose yourself, as below. Show the images inline or attach them.

## Section contents

```
## 1. Bottom line                                   (3 lines, no more)
- The number under the recommended definition, with its 95% CI.
- Range across the decisions that change the result or are unresolved.
- How many decisions change the result; how many are unresolved; the materiality m and where it came from
  (user / gap between compared units / precision fallback = CI half-width, then also judge by relative change).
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
- Basis: data shown here / external evidence / assumption. Certainty: high / moderate / low.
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

## Aggregate and planning mode

Same order. There is no paired CI, so no decision is classed as changing or not changing the result: list decisions by the size of the point change (aggregate mode, arithmetic shown) or by expected direction and the formula that sets the size (planning mode), labelled "uncertainty not assessed". Skip the tree unless the joint combinations can be computed.

## Quick answer

Two to five sentences: the recommendation for the one or two decisions asked about, the reason, the expected direction and size of the difference, one verified reference if one exists. No class without a paired CI. Offer the full analysis.
