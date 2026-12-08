select
    s_store_sk   as store_sk,
    s_store_id   as store_id,
    s_store_name as store_name,
    s_city       as city,
    s_state      as state
from {{ source('tpcds', 'store') }}
where s_rec_end_date is null
