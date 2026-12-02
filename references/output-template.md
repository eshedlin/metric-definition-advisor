# Output template (full analysis)

Write in the user's language. Keep code, column names and formulas in English. If the user writes Hebrew or Arabic, start every line, list item and first table column with a word in that language so right-to-left rendering stays correct: in tables put the translated fork label first and the code identifier after it (e.g. "תקופת ניקוי (`washout_years`)"). Code blocks and formulas are exempt.

```
## 1. Estimand and assumptions
The metric is meant to estimate ___ among ___ during ___, in order to ___.
Mode: data / aggregate / planning.
Materiality: ___ (source: user / benchmark or between-unit gap / precision-based fallback = CI half-width; if fallback, also judge by Δ rel).
If the purpose is comparison: the contrast quantified (difference, ratio, slope, rank statistic).
Assumptions made without confirmation: ...
If the user could not be asked: how the recommendation would change under the main alternative purpose.

## 2. Recommended definition
Headline estimate under it, followed by the range across the material forks (so the reader sees how much the number depends on the definition).
One paragraph precise enough to implement without questions:
unit, eligibility, exclusions, event, time zero, window and boundary,
episode rules, washout, censoring rule, competing events, coverage,
attribution, summary/adjustment.

## 3. Fork table
| Fork | Options | Acts on (num/den, who) | Expected direction | Chosen | Why | Basis | Certainty |
Basis = data shown here / external evidence (cite) / assumption.
Certainty = high / moderate / low.

## 4. Quantified impact
Data mode: sensitivity table (estimate, CI, Δ num and Δ den where the metric has them, Δ abs with paired CI, Δ rel where meaningful),
then forks ranked by size. State the CI method.
Aggregate mode: the §3 formula with the real counts, arithmetic shown.
Planning mode: expected direction + the formula that determines magnitude.

## 5. Materiality classification
Using the paired CI of each change and the materiality m:
- Material: CI entirely beyond ±m. Say what decision, ranking or trend would change.
- Indeterminate: CI overlaps ±m. Say what would resolve it (more data, validation).
- Negligible: CI entirely within ±m. Can be settled by convention.
State B; classes near a boundary can flip with bootstrap noise.
Aggregate or planning mode (no paired CI): report the point change vs m, labelled "uncertainty not assessed", as the engine does; do not force a class.

## 6. What sensitivity does and does not show
Which options are known to be closer to the truth (validation evidence, design logic)
versus which only differ. Where no evidence exists, say so.

## 7. Limits of inference
Residual biases with their direction; what would remove them
(linkage, longer data, validation study, risk adjustment).

## 8. Methods reporting paragraph
Every fork with its chosen option, suitable for a methods section
(aligned with RECORD for routinely collected health data).

## 9. References (APA 7)
Only verified sources. Mark anything unverified.
```
