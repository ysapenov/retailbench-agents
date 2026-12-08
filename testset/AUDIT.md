# Test-set self-audit checklist (weeks 3 and 7)

For every question you audit, answer each item. A "no" means fix the question or the gold SQL and log it.

1. **One reading.** Would two analysts write the same SQL? If not, tag it `ambiguous` and add `interpretation`.
2. **Glossary.** Does the gold SQL use the glossary formula for every metric named in the question?
3. **Time.** Is the period explicit (year, quarter, month)? Is the right date key used (sold vs returned)?
4. **Grain.** Are stores grouped by id (not name)? Are NULL keys handled on purpose?
5. **Fan-out.** Does any join multiply rows before a SUM? (Check: compare totals with and without the join.)
6. **Ties.** For top-N questions, are there ties at position N? If yes, change N or add a tie-break.
7. **Answer type.** Does `answer_type` and `ordered` match what the question asks?
8. **Stability.** Does the gold answer depend on the scale factor? (Fine, but note it.)
9. **Second opinion.** Run the question through Agent C. If it disagrees with gold, who is right?

Log every change in the table below; these numbers go into the paper's annotation-error section.

| Date | qid | Problem found | Fix |
|---|---|---|---|
