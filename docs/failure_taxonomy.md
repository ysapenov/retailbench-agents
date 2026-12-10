# Failure taxonomy (week 8)

Label every wrong answer with exactly one primary type. Add a secondary type only when two causes are clear.

| Code | Type | Definition | Example |
|---|---|---|---|
| F1 | wrong_metric | Used a different formula than the glossary | revenue = ext_sales_price instead of net_paid |
| F2 | wrong_filter | Missing, extra or wrong WHERE condition | forgot to exclude NULL categories |
| F3 | wrong_time_window | Wrong year, month, period or date column | used return date instead of sale date |
| F4 | wrong_join | Missing join, wrong key, or fan-out that double-counts | joined returns at item level and summed sales |
| F5 | wrong_grain | Grouped at the wrong level | grouped by store name instead of store id |
| F6 | hallucinated_schema | Used a table, column or value that does not exist | "marketing_spend" column |
| F7 | refusal | Refused or asked a question when the answer was possible | |
| F8 | false_answer_unanswerable | Answered a question the data cannot answer | made up marketing spend |
| F9 | formatting_only | Right number, but the scorer missed it (rounding, units) | 1.2M vs 1,203,442 |
| F10 | gold_error | The gold answer itself is wrong; fix the test set and log it | |
| F11 | semantic_drift | The platform's converted definition differs from the Ossie model (see `results/parity.md`) | return_rate converted to BLANK() or joined line by line |

F9, F10 and F11 are not agent failures: report them separately. F10 counts feed the annotation-error audit in the paper.

## Counts (fill in)

| Code | Agent A | Agent B | Agent C |
|---|---|---|---|
| F1 | | | |
| ... | | | |
