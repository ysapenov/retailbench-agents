-- Example (done): a staging model renames and keeps only the columns we use.
select
    d_date_sk  as date_sk,
    d_date     as calendar_date,
    d_year     as year,
    d_qoy      as quarter,
    d_moy      as month
from {{ source('tpcds', 'date_dim') }}
