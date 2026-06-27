{{
  config(
    materialized = 'table',
    tags = ['waterfall']
  )
}}

-- Mart: ARR Waterfall movement metrics.
-- Mirrors the SQLMesh model POC_DB.DWH.mart_waterfall_arr exactly so the two
-- tools stay at parity. Movement columns (new/expansion/shrink/churn/graduation)
-- are computed HERE so the semantic-layer definitions stay clean simple sums.
-- Grain: account_id x date x product x sub_product x class_name x ht_lt x signupsource

with lagged as (

    select
        *,

        -- Prior ARR within the same grain (same tier) -> new/expansion/shrink/churn
        lag(arr) over (
            partition by account_id, product, sub_product, class_name, ht_lt, signupsource
            order by date
        ) as prev_arr,

        -- Prior ht_lt regardless of current tier -> detect graduations
        lag(ht_lt) over (
            partition by account_id, product, sub_product, class_name, signupsource
            order by date
        ) as prev_ht_lt,

        -- Prior ARR regardless of tier -> size the graduation amount
        lag(arr) over (
            partition by account_id, product, sub_product, class_name, signupsource
            order by date
        ) as prev_arr_any_tier

    from {{ ref('stg_waterfall_arr') }}

),

classified as (

    select
        *,
        case
            when prev_ht_lt is not null and prev_ht_lt <> ht_lt then true
            else false
        end as is_graduation
    from lagged

)

select
    -- surrogate primary key for the grain (MetricFlow primary entity)
    md5(concat_ws('|',
        account_id, cast(date as varchar), product, sub_product,
        class_name, ht_lt, signupsource
    )) as waterfall_pk,
    date,
    month_of_calendar,
    redis_quarter_in_calendar,
    is_last_month_redis_q,
    sm_account_id,
    account_id,
    account_name,
    segment,
    segment_scd,
    tam,
    tam_email,
    region,
    sub_region,
    sales_rep,
    sales_rep_email,
    billing_country_code,
    billing_country_name,
    industry,
    product,
    sub_product,
    class_id,
    class_name,
    ht_lt,
    source_tab,
    signupsource,
    src,
    non_data_transfer,
    arr,
    prev_arr,

    -- New: first appearance in this grain bucket, not a graduation
    case
        when prev_arr is null and arr > 0 and not is_graduation then arr
        else 0
    end as new_arr,

    -- Expansion: grew within same tier
    case
        when prev_arr > 0 and arr > prev_arr and not is_graduation then arr - prev_arr
        else 0
    end as expansion_arr,

    -- Shrink: declined within same tier (negative value)
    case
        when prev_arr > 0 and arr < prev_arr and arr > 0 and not is_graduation then arr - prev_arr
        else 0
    end as shrink_arr,

    -- Churn: dropped to zero within same tier (negative value)
    case
        when prev_arr > 0 and arr = 0 and not is_graduation then -prev_arr
        else 0
    end as churn_arr,

    -- Graduation: tier (ht_lt) changed between periods
    case
        when is_graduation then arr - coalesce(prev_arr_any_tier, 0)
        else 0
    end as graduation_arr

from classified
