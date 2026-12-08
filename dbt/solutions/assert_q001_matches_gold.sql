{% set gold = var('q001_gold_net_sales') %}
select sum(net_sales) as mart_value, {{ gold }} as gold_value
from {{ ref('mart_store_monthly') }}
where year = 2001
having abs(sum(net_sales) - {{ gold }}) > 0.005 * abs({{ gold }})
