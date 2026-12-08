select
    i_item_sk    as item_sk,
    i_item_id    as item_id,
    i_category   as category,
    i_brand      as brand,
    i_class      as class
from {{ source('tpcds', 'item') }}
where i_rec_end_date is null
