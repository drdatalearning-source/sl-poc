MODEL (
  name POC_DB.DWH.mart_daily_arr,
  kind FULL,
  cron '@daily',
  grain (account_id, validity_date, invoice_id, item_line)
);

SELECT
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
FROM POC_DB.DWH.stg_daily_arr
