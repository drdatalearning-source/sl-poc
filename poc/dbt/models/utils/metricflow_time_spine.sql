{{
  config(materialized = 'table')
}}

-- Required by MetricFlow: one row per day, anchors all time-based metrics.
-- Fixed range 2020-01-01 .. 2027-01-01 fully covers the POC data (2022-2024).
with base_dates as (
    {{ dbt.date_spine('day', "DATE('2020-01-01')", "DATE('2027-01-01')") }}
)

select cast(date_day as date) as date_day
from base_dates
