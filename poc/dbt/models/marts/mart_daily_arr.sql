{{
  config(
    materialized = 'table',
    tags = ['daily_arr']
  )
}}

-- Mart: Account Daily ARR at invoice-line grain.
-- Mirrors the SQLMesh model POC_DB.DWH.mart_daily_arr. Straight pass-through
-- from staging for the POC (enrichment joins are already baked into the source).
-- Grain: account_id x validity_date x invoice_id x item_line

select
    -- surrogate primary key for the grain (MetricFlow primary entity)
    md5(concat_ws('|',
        account_id, cast(validity_date as varchar), invoice_id, cast(item_line as varchar)
    )) as daily_pk,
    validity_date,
    is_last_day_of_month,
    account_id,
    account_name,
    sfdc_account_id,
    sfdc_account_name,
    class_name,
    channel,
    product,
    sub_product,
    invoice_id,
    item_line,
    gp_ind,
    arr,
    is_ps,
    is_essential,
    ns_invoice_desc

from {{ ref('stg_daily_arr') }}
