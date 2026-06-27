MODEL (
  name POC_DB.DWH.mart_waterfall_arr,
  kind FULL,
  cron '@daily',
  grain (account_id, date, product, sub_product, class_name, ht_lt, signupsource)
);

WITH lagged AS (
  SELECT
    *,
    -- Prior ARR within same grain (same tier) — used for new/expansion/shrink/churn
    LAG(arr) OVER (
      PARTITION BY account_id, product, sub_product, class_name, ht_lt, signupsource
      ORDER BY date
    ) AS prev_arr,

    -- Prior ht_lt regardless of current tier — used to detect graduations
    LAG(ht_lt) OVER (
      PARTITION BY account_id, product, sub_product, class_name, signupsource
      ORDER BY date
    ) AS prev_ht_lt,

    -- Prior ARR regardless of tier — used to size the graduation amount
    LAG(arr) OVER (
      PARTITION BY account_id, product, sub_product, class_name, signupsource
      ORDER BY date
    ) AS prev_arr_any_tier

  FROM POC_DB.DWH.stg_waterfall_arr
),

classified AS (
  SELECT
    *,
    CASE WHEN prev_ht_lt IS NOT NULL AND prev_ht_lt <> ht_lt THEN TRUE ELSE FALSE END AS is_graduation
  FROM lagged
)

SELECT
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
  CASE
    WHEN prev_arr IS NULL AND arr > 0 AND NOT is_graduation THEN arr
    ELSE 0
  END AS new_arr,

  -- Expansion: grew within same tier
  CASE
    WHEN prev_arr > 0 AND arr > prev_arr AND NOT is_graduation THEN arr - prev_arr
    ELSE 0
  END AS expansion_arr,

  -- Shrink: declined within same tier (negative value)
  CASE
    WHEN prev_arr > 0 AND arr < prev_arr AND arr > 0 AND NOT is_graduation THEN arr - prev_arr
    ELSE 0
  END AS shrink_arr,

  -- Churn: dropped to zero within same tier (negative value)
  CASE
    WHEN prev_arr > 0 AND arr = 0 AND NOT is_graduation THEN -prev_arr
    ELSE 0
  END AS churn_arr,

  -- Graduation: tier changed between periods
  CASE
    WHEN is_graduation THEN arr - COALESCE(prev_arr_any_tier, 0)
    ELSE 0
  END AS graduation_arr

FROM classified
