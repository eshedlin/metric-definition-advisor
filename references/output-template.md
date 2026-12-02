# Output template

Write in the user's language. Keep code, column names and formulas in English. If the user writes Hebrew or Arabic, start every line, list item and first table column with a word in that language so right-to-left rendering stays correct.

```
## 1. Estimand
The metric is meant to estimate ___ among ___ during ___, in order to ___.
Mode: data / planning.

## 2. Recommended definition
One paragraph precise enough to implement without questions:
unit, eligibility, exclusions, event, time zero, window and boundary,
episode rules, washout, censoring rule, competing events, coverage, summary/adjustment.

## 3. Fork table
| Fork | Options | Acts on (num/den, who) | Expected direction | Chosen | Why (logic / math / convention) |

## 4. Quantified impact
Data mode: sensitivity table from fork_engine (estimate, CI, Δ num, Δ den, Δ abs, Δ rel),
then forks ranked by size.
Planning mode: expected direction + the formula that determines magnitude.

## 5. Forks that change the conclusion
Which alternatives would change a decision, ranking, trend or comparison, and by how much
relative to the materiality threshold.

## 6. Limits of inference
What this metric cannot tell you; residual biases with their direction;
what would be needed to remove them (linkage, longer data, risk adjustment).

## 7. Methods reporting checklist
Every fork with its chosen option, in one paragraph suitable for a methods section
(aligned with RECORD for routinely collected health data).

## 8. References (APA 7)
Only verified sources. Mark anything unverified.
```
