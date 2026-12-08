Solutions for EXERCISES.md. Copy a file into the right folder only after you have tried the exercise:
- stg_store.sql, stg_item.sql -> models/staging/
- fct_store_sales.sql, mart_store_monthly.sql -> models/marts/
- safe_divide.sql -> macros/
- assert_*.sql -> tests/
dbt does not read this folder, so the files here never run by themselves.
