-- Returns a row (= test fails) when the fact table gained or lost rows through the joins.
select a.n as fct_rows, b.n as stg_rows
from (select count(*) as n from {{ ref('fct_store_sales') }}) a
cross join (select count(*) as n from {{ ref('stg_store_sales') }}) b
where a.n <> b.n
