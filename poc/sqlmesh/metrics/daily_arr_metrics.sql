-- Model 2: Account Daily ARR metrics
-- Source: POC_DB.DWH.mart_daily_arr

METRIC (
  name daily_arr,
  expression SUM(POC_DB.DWH.mart_daily_arr.arr)
);
