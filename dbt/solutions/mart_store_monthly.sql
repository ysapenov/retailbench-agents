select
    year, month, store_id,
    sum(net_paid)                     as net_sales,
    sum(ext_sales_price)              as gross_sales,
    sum(net_profit)                   as net_profit,
    sum(quantity)                     as units_sold,
    count(distinct ticket_number)     as transactions,
    {{ safe_divide('sum(net_paid)', 'count(distinct ticket_number)') }} as average_basket_value,
    {{ safe_divide('sum(ext_discount_amt)', 'sum(ext_list_price)') }}   as discount_rate
from {{ ref('fct_store_sales') }}
group by year, month, store_id
