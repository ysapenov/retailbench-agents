-- Join stores and items on their business ids through ALL versions, so sales of older versions keep a store_id.
with store_versions as (
    select s_store_sk as store_sk, s_store_id as store_id from {{ source('tpcds', 'store') }}
),
item_versions as (
    select i_item_sk as item_sk, i_category as category from {{ source('tpcds', 'item') }}
)
select
    s.ticket_number, s.item_sk, s.customer_sk,
    d.calendar_date, d.year, d.quarter, d.month,
    st.store_id,
    it.category,
    s.quantity, s.ext_sales_price, s.ext_list_price, s.ext_discount_amt,
    s.ext_wholesale_cost, s.net_paid, s.net_profit
from {{ ref('stg_store_sales') }} s
join {{ ref('stg_date') }} d on s.sold_date_sk = d.date_sk
left join store_versions st on s.store_sk = st.store_sk
left join item_versions it on s.item_sk = it.item_sk
