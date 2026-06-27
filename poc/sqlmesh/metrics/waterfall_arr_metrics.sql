-- Model 1: ARR Waterfall metrics
-- Source: POC_DB.DWH.mart_waterfall_arr

METRIC (
  name ending_arr,
  expression SUM(POC_DB.DWH.mart_waterfall_arr.arr)
);

METRIC (
  name ending_arr_contracted,
  expression SUM(IF(POC_DB.DWH.mart_waterfall_arr.class_id = 1, POC_DB.DWH.mart_waterfall_arr.arr, 0))
);

METRIC (
  name ending_arr_on_demand,
  expression SUM(IF(POC_DB.DWH.mart_waterfall_arr.class_id = 2, POC_DB.DWH.mart_waterfall_arr.arr, 0))
);

METRIC (
  name ending_arr_ht,
  expression SUM(IF(POC_DB.DWH.mart_waterfall_arr.ht_lt = 'HT', POC_DB.DWH.mart_waterfall_arr.arr, 0))
);

METRIC (
  name ending_arr_lt,
  expression SUM(IF(POC_DB.DWH.mart_waterfall_arr.ht_lt = 'LT', POC_DB.DWH.mart_waterfall_arr.arr, 0))
);

METRIC (
  name new_arr,
  expression SUM(POC_DB.DWH.mart_waterfall_arr.new_arr)
);

METRIC (
  name expansion_arr,
  expression SUM(POC_DB.DWH.mart_waterfall_arr.expansion_arr)
);

METRIC (
  name shrink_arr,
  expression SUM(POC_DB.DWH.mart_waterfall_arr.shrink_arr)
);

METRIC (
  name churn_arr,
  expression SUM(POC_DB.DWH.mart_waterfall_arr.churn_arr)
);

METRIC (
  name graduation_arr,
  expression SUM(POC_DB.DWH.mart_waterfall_arr.graduation_arr)
);

METRIC (
  name net_new_arr,
  expression new_arr + expansion_arr + shrink_arr + churn_arr + graduation_arr
);

METRIC (
  name prev_arr,
  expression SUM(POC_DB.DWH.mart_waterfall_arr.prev_arr)
);
