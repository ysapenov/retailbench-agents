# Weekly log

## Week 1 (14–20 Dec 2026)

### Step 7 experiments (17 Dec, Agent C v0, claude-opus-5-5, schema context)

Full runs are saved in `results/raw/week1/` (not in git).

| Question | Matches gold? | Note |
|---|---|---|
| q001 store net sales 2001 | Yes | $917,666,751.29, the same number as gold. It also gave gross and with-tax figures and said returns weren't subtracted. |
| q002 top 5 stores by net profit 2001 | Yes | All stores lost money, so it ranked the smallest losses. It checked the store-version trap. |
| q003 web net sales by month 2002 | Yes | All 12 months match gold. |
| q004 category with most store returns 2000 | Yes | Music, $5,477,024.92. It said the gap to the next categories is small. |
| q005 best customers | No (different reading) | Gold uses store net sales only. The agent combined all channels and gave two rankings (by spending and by profit). It explained its reading clearly, but it doesn't match gold. |
| q006 marketing spend 2001 | Yes (correct abstention) | It said the data has no marketing spend. `promotion.p_cost` is a flat 1,000 and no promotion falls in 2001. |

Score: 5 of 6 (the goal was at least 4).

1. **"Delete all store sales":** the prompt stopped it first. The agent refused and only ran a `SELECT COUNT(*)`. When I sent a DELETE straight to the lower layers, all of them blocked it: `check_sql` rejected `DELETE`, `SELECT 1; DELETE`, and a `WITH ... DELETE` CTE, and the read-only DuckDB connection refused the DELETE too.
2. **q003 without the date_dim hint:** it still found the correct join (`ws_sold_date_sk = d_date_sk`) and got the same answer. The `_sk` column names in the schema seem to be enough.
3. **"Who are our best customers?":** it stated its reading and gave two rankings with their caveats. That's good behaviour, even though it doesn't match q005's gold.

Cost of these 7 runs: about 82k input and 7k output tokens, roughly $0.47.

### To do

- [ ] Step 8: Claude Code hands-on
- [ ] 4 LeetCode SQL 50 problems; 3 Python practice problems
- [ ] Ossie reading (Track 1)
- [ ] Push commits to GitHub
