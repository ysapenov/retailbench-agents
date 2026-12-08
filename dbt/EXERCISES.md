# dbt hands-on exercises (weeks 9-10, about 5 hours)

You build a small, tested dbt layer on the same TPC-DS data, with the glossary metrics as models.
Exercise 10 then uses it in the flagship: does Agent C answer better on clean marts than on raw tables?

Setup (once):
```bash
pip install dbt-duckdb            # from the repo's virtual environment
cd dbt
dbt debug --profiles-dir .        # "All checks passed!"
dbt build --profiles-dir .        # runs the 2 example models and their tests
```
Every exercise ends with `dbt build --profiles-dir .` passing. Solutions are in `solutions/`: try first, then compare.

| # | Task | Concept | Time |
|---|---|---|---|
| 1 | Run the project. Open `target/compiled/` and `target/run/` and find the SQL dbt actually ran for `stg_store_sales`. Change `stg_date` to a table with a `config()` block, rebuild, then change it back. | sources, `ref`/`source`, materializations, compiled SQL | 20 min |
| 2 | Write `models/staging/stg_store.sql` and `stg_item.sql`. Keep only the current version of each store and item (`s_rec_end_date is null`, `i_rec_end_date is null`). Rename columns like the examples. | staging layer, slowly changing dimensions | 40 min |
| 3 | In `_staging.yml`, add `unique` + `not_null` on `stg_store.store_id` and `stg_item.item_sk`, and `accepted_values` on `stg_item.category` (run a query to list the values). First put `unique` on the raw `s_store_id` with no filter and watch it fail: that failure is the reason the glossary says "group stores by id". | generic data tests | 30 min |
| 4 | Write `models/marts/fct_store_sales.sql`: `stg_store_sales` joined to `stg_date`, the store's `store_id`, and the item's `category`. Grain stays one row per receipt line. Add a test that the row count equals `stg_store_sales` (hint: a singular test in `tests/`). | facts, joins, fan-out check | 40 min |
| 5 | Write `models/marts/mart_store_monthly.sql`: one row per `year`, `month`, `store_id` with `net_sales`, `gross_sales`, `net_profit`, `units_sold`, `transactions`, `average_basket_value`, exactly as in `glossary/glossary.yaml`. | aggregation, metric definitions | 40 min |
| 6 | Write the macro `macros/safe_divide.sql` (`{% macro safe_divide(n, d) %}`) that returns NULL when the denominator is 0. Use it for `average_basket_value` and add `discount_rate`. | Jinja macros | 30 min |
| 7 | Put q001's gold answer in `dbt_project.yml` (`vars: q001_gold_net_sales`). Write `tests/assert_q001_matches_gold.sql` that returns a row when the mart's 2001 net sales differs from it by more than 0.5%. | singular tests, `var()`, tying dbt to the test set | 30 min |
| 8 | Add descriptions to every model and column (copy them from the glossary). Run `dbt docs generate --profiles-dir .` and `dbt docs serve --profiles-dir .`; open the lineage graph. | documentation, lineage | 30 min |
| 9 | Make `fct_store_sales` incremental on `sold_date_sk` (`is_incremental()`). Run it twice and check the second run adds nothing. | incremental models | 30 min |
| 10 | Flagship experiment: point Agent C at the marts. In `agents/sql_tools.py` set `DB_PATH` to `dbt/retailbench_dbt.duckdb`, and in the agent call `describe_schema(tables=['fct_store_sales', 'mart_store_monthly'])` (the staging views need the attached raw file, so leave them out). Run testset_v1 and compare `result_match` with the raw-schema run. Write 3 sentences for the blog. | semantic layer vs raw schema | 45 min |

Reference docs: [dbt-duckdb adapter](https://github.com/duckdb/dbt-duckdb) · [dbt data tests](https://docs.getdbt.com/docs/build/data-tests) · [Jinja and macros](https://docs.getdbt.com/docs/build/jinja-macros) · [Incremental models](https://docs.getdbt.com/docs/build/incremental-models).
Extra playground: [jaffle_shop_duckdb](https://github.com/dbt-labs/jaffle_shop_duckdb), dbt Labs' self-contained demo project on DuckDB.
