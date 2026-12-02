# Contributing

Thank you for improving the skill. Contributions are judged on correctness first.

## Adding or changing a domain
1. Add a section to `references/domains/catalog.md`: forks mapped to the framework dimensions, with mechanism and typical direction.
2. Prefer a runnable example in `examples/<domain>/` built on `scripts/fork_engine.py`, with synthetic data generated in the script (seeded), a short README, and a test in `tests/`.
3. Every fork in an example carries a `dimension`, a `question` and `labels`, a `rationale` for each option and a `recommend` entry for every purpose, written before the results; every framework dimension without a fork has an `inventory` item; `report_bundle` is called with `purposes`, `inventory` and a `materiality_note`, and returns no warnings. `examples/repeat_purchase/` is the template.
4. If an example claims a direction or a number in its README, the test should check it.

## Code
- `pytest -q` must pass (CI runs Python 3.10 with pandas 2.2 and Python 3.12/3.13 with current pandas).
- Every fork in a `compute` function must change the computation; the engine flags scenarios identical to the baseline.
- Raise `NotEvaluable` instead of returning a number for configurations that cannot be computed validly.

## References checklist
- [ ] Full APA 7 format, complete author list (up to 20 authors)
- [ ] Journal, volume, issue, pages and DOI checked against the publisher, PubMed or Crossref record
- [ ] The cited source actually supports the sentence it is attached to
- [ ] No placeholders and nothing filled in from memory
