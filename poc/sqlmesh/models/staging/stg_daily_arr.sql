MODEL (
  name POC_DB.DWH.stg_daily_arr,
  kind FULL,
  cron '@daily',
  grain (account_id, validity_date, invoice_id, item_line)
);

SELECT
  VALIDITY_DATE           AS validity_date,
  IS_LAST_DAY_OF_MONTH    AS is_last_day_of_month,
  ACCOUNT_ID              AS account_id,
  ACCOUNT_NAME            AS account_name,
  SFDC_ACCOUNT_ID         AS sfdc_account_id,
  SFDC_ACCOUNT_NAME       AS sfdc_account_name,
  CLASS_NAME              AS class_name,
  CHANNEL                 AS channel,
  PRODUCT                 AS product,
  SUB_PRODUCT             AS sub_product,
  INVOICE_ID              AS invoice_id,
  ITEM_LINE               AS item_line,
  GP_IND                  AS gp_ind,
  ARR                     AS arr,
  IS_PS                   AS is_ps,
  IS_ESSENTIAL            AS is_essential,
  NS_INVOICE_DESC         AS ns_invoice_desc
FROM POC_DB.DWH.SOURCE_ARR_DAILY_ARR
