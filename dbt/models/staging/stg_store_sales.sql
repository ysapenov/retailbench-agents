-- Example (done): one row per receipt line. Names follow glossary/glossary.yaml.
select
    ss_ticket_number      as ticket_number,
    ss_item_sk            as item_sk,
    ss_sold_date_sk       as sold_date_sk,
    ss_store_sk           as store_sk,
    ss_customer_sk        as customer_sk,
    ss_quantity           as quantity,
    ss_ext_sales_price    as ext_sales_price,
    ss_ext_list_price     as ext_list_price,
    ss_ext_discount_amt   as ext_discount_amt,
    ss_ext_wholesale_cost as ext_wholesale_cost,
    ss_net_paid           as net_paid,
    ss_net_profit         as net_profit
from {{ source('tpcds', 'store_sales') }}
where ss_sold_date_sk is not null
