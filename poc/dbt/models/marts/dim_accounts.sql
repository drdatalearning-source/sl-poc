{{
  config(materialized = 'table')
}}

-- Account dimension: exactly one row per account_id, the PRIMARY entity that
-- lets MetricFlow join the two fact models for cross-model metric queries (T-X1).
-- Union both staging sources so the dim is a superset covering every account in
-- either fact (avoids dropped rows on join).
with accounts as (
    select account_id, account_name from {{ ref('stg_waterfall_arr') }}
    union all
    select account_id, account_name from {{ ref('stg_daily_arr') }}
)

select
    account_id,
    max(account_name) as account_name
from accounts
group by account_id
