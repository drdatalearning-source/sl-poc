MODEL (
  name POC_DB.DWH.stg_waterfall_arr,
  kind FULL,
  cron '@daily',
  grain (account_id, date, product, sub_product, class_name, ht_lt, signupsource)
);

SELECT
  DATE                          AS date,
  MONTH_OF_CALENDAR             AS month_of_calendar,
  REDIS_QUARTER_IN_CALENDAR     AS redis_quarter_in_calendar,
  IS_LAST_MONTH_REDIS_Q         AS is_last_month_redis_q,
  SM_ACCOUNT_ID                 AS sm_account_id,
  ACCOUNT_ID                    AS account_id,
  ACCOUNT_NAME                  AS account_name,
  SEGMENT                       AS segment,
  SEGMENT_SCD                   AS segment_scd,
  TAM                           AS tam,
  TAM_EMAIL                     AS tam_email,
  REGION                        AS region,
  SUB_REGION                    AS sub_region,
  SALES_REP                     AS sales_rep,
  SALES_REP_EMAIL               AS sales_rep_email,
  BILLING_COUNTRY_CODE          AS billing_country_code,
  BILLING_COUNTRY_NAME          AS billing_country_name,
  INDUSTRY                      AS industry,
  PRODUCT                       AS product,
  SUB_PRODUCT                   AS sub_product,
  CLASS_ID                      AS class_id,
  CLASS_NAME                    AS class_name,
  HT_LT                         AS ht_lt,
  SOURCE_TAB                    AS source_tab,
  SIGNUPSOURCE                  AS signupsource,
  SRC                           AS src,
  NON_DATA_TRANSFER             AS non_data_transfer,
  ARR                           AS arr,
  DW_INSERT_TIMESTAMP           AS dw_insert_timestamp
FROM POC_DB.DWH.SOURCE_ARR_WATERFALL_OFFICIAL
