---
name: dbt vs SQLMesh Semantic Layer POC
overview: >
  Build two semantic models – ARR Waterfall and Account Daily ARR – in both dbt and SQLMesh,
  starting from the same two source tables. Each tool builds its own DWH models.
  Requirements are defined by two Tableau dashboards: Waterfalls Summary and Accounts' ARR (Last 12 Months).
  The POC validates which tool better serves these two use cases across parity, dev workflow, and maintainability.
source_tables:
  - BI_PREPROD.DWH.SOURCE_ARR_WATERFALL_OFFICIAL
  - BI_PREPROD.DWH.SOURCE_ARR_DAILY_ARR
target_account: POC Snowflake account (separate from production)
---

# dbt vs SQLMesh Semantic Layer POC

## Goal

Build the same two semantic models in both tools, driven by real dashboard requirements,
and determine which tool better serves production use.

**Two models, two dashboards, two tools. Same source data for both.**

```
SOURCE_ARR_WATERFALL_OFFICIAL  ───►  Model 1: ARR Waterfall
                                        dbt:      sem_waterfall_arr
                                        SQLMesh:  waterfall_arr metrics

SOURCE_ARR_DAILY_ARR           ───►  Model 2: Account Daily ARR
                                        dbt:      sem_daily_arr
                                        SQLMesh:  daily_arr metrics

Shared dimension: account_id, product
```

---

## Execution steps

Complete checklist — work through these in order. Each step links to the relevant section below.

| # | Step | Phase | Status |
|---|---|---|---|
| 1 | Sign up for Snowflake trial, create `POC_WH`, `POC_DB.DWH`, `POC_ENGINEER` role | PR.1 | ✅ |
| 2 | Create Python venv, activate it | PR.2 | ✅ |
| 3 | Sign up for dbt Cloud (free Developer plan), connect to Snowflake + git repo | PR.3 | ✅ |
| 4 | `pip install "sqlmesh[snowflake]"` | PR.4 | ✅ |
| 5 | Scaffold repo directory structure | P0 | ✅ |
| 6 | Extract DDL from `BI_PREPROD` for both source tables, save to `poc/docs/source-schemas/` | P0.1 | ✅ |
| 7 | Write and run `generate_synthetic.py` — load 10k + 50k rows into `POC_DB.DWH` | P0.2 | ✅ |
| 8 | Validate load — row counts, no-null account_id, ≥80% overlap | P0.3 | ✅ |
| 9 | `dbt init` inside `poc/dbt/`, verify `dbt debug` passes | P1 | ✅ |
| 10 | Build dbt staging models: `stg_waterfall_arr`, `stg_daily_arr` | P1.1 | ✅ |
| 11 | Build dbt mart models: `mart_waterfall_arr` (with movement columns), `mart_daily_arr` | P1.1–1.2 | ✅ |
| 12 | Write semantic model YAML: `sem_waterfall_arr.yml`, `sem_daily_arr.yml` | P1.1–1.2 | ✅ |
| 13 | Smoke test dbt SL — `dbt build`, `dbt sl query` for each model, cross-model query | P1.3 | ✅ all single-model + cross-model T-X1 (via dim_accounts) green on Fusion |
| 14 | `sqlmesh init` inside `poc/sqlmesh/`, configure `config.yaml` | P2.1 | ✅ |
| 15 | Build SQLMesh staging + mart models for both sources | P2.2–2.3 | ✅ |
| 16 | Write `METRIC()` definitions for all 13+ metrics across both models | P2.2–2.3 | ⚠️ METRIC() layer not queryable in v0.235.4 — pivoting to direct mart SQL for parity tests |
| 17 | Smoke test SQLMesh — `sqlmesh plan dev`, `sqlmesh fetchdf` for each query model | P2.4 | ✅ |
| 18 | Write `compare_tools.py` parity harness | P3.2 | ⏹️ not done — POC stopped early |
| 19 | Run parity tests T-W1 through T-D3, document failures as findings | P3.1 | ⏹️ not done — POC stopped early |
| 20 | Run cross-model test T-X1 in both tools | P3.1 | 🟡 dbt T-X1 done ✅ · SQLMesh side not run |
| 21 | Time the change cycle for each tool | P4 | ⏹️ not done — POC stopped early |
| 22 | Write `poc/docs/recommendation.md` | P5 | ✅ written (2026-06-27) with early-stop caveats |

---

## Prerequisites

These must be completed before any modeling work starts.

### PR.1 — Snowflake trial account

The POC requires a dedicated Snowflake account isolated from production (`BI_PREPROD`).

**Steps:**

1. Go to [snowflake.com/try-snowflake](https://www.snowflake.com/try-snowflake/)
2. Sign up with your work email. Choose **AWS** as the cloud provider and **US East (N. Virginia)** as the region (or the region closest to you). Trial gives 30 days and $400 of free credits.
3. After email verification, log in and note down:
   - **Account identifier** — shown in the URL: `https://<orgname>-<accountname>.snowflakecomputing.com`
   - **Username** and **password** you set during signup
4. Create a warehouse (used by both dbt and SQLMesh):
   ```sql
   CREATE WAREHOUSE IF NOT EXISTS POC_WH
     WAREHOUSE_SIZE = 'X-SMALL'
     AUTO_SUSPEND = 60
     AUTO_RESUME = TRUE;
   ```
5. Create the POC database and schema:
   ```sql
   CREATE DATABASE IF NOT EXISTS POC_DB;
   CREATE SCHEMA IF NOT EXISTS POC_DB.DWH;
   ```
6. Create a role for POC work and grant it to your user:
   ```sql
   CREATE ROLE IF NOT EXISTS POC_ENGINEER;
   GRANT USAGE ON WAREHOUSE POC_WH TO ROLE POC_ENGINEER;
   GRANT ALL ON DATABASE POC_DB TO ROLE POC_ENGINEER;
   GRANT ALL ON SCHEMA POC_DB.DWH TO ROLE POC_ENGINEER;
   GRANT ROLE POC_ENGINEER TO USER <your_username>;
   ```
7. Verify by running `SELECT CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_DATABASE()` — should return `POC_ENGINEER`, `POC_WH`, `POC_DB`.

**What you'll need later:** account identifier, username, password, warehouse name (`POC_WH`), database (`POC_DB`), schema (`DWH`), role (`POC_ENGINEER`).

---

### PR.2 — Python environment

Both dbt and SQLMesh are Python packages. You need Python 3.9+ with a virtual environment.

**Steps:**

1. Check your Python version:
   ```bash
   python3 --version   # must be 3.9, 3.10, 3.11, or 3.12
   ```
2. Create and activate a virtual environment for the POC:
   ```bash
   cd /path/to/sl-poc
   python3 -m venv .venv
   source .venv/bin/activate      # macOS / Linux
   # .venv\Scripts\activate       # Windows
   ```
3. Upgrade pip:
   ```bash
   pip install --upgrade pip
   ```

Keep this venv active for all POC work. Both dbt and SQLMesh will be installed into it.

---

### PR.3 — dbt Cloud (free Developer plan)

dbt Cloud is used instead of dbt Core for this POC. It provides a hosted IDE, git integration, and a proper deployment environment that mirrors production — validating the real setup, not just a local install. The **Developer plan is free forever** (1 seat, 1 project) and includes the `dbt sl query` CLI which is all the POC needs.

Note: the hosted **Semantic Layer API** (what Tableau connects to in production) requires the Team plan. That is a post-POC decision — for now, `dbt sl query` via CLI is sufficient to validate parity.

**Steps:**

1. Sign up at [cloud.getdbt.com](https://cloud.getdbt.com). Choose the free Developer plan.

2. Create a new project. When prompted to connect a warehouse, choose **Snowflake** and enter the credentials from PR.1:
   - Account: `<orgname>-<accountname>` (from the Snowflake URL)
   - Database: `POC_DB`
   - Warehouse: `POC_WH`
   - Role: `POC_ENGINEER`
   - Schema: `DWH`

3. Connect dbt Cloud to a git repository (GitHub, GitLab, or Azure DevOps). Create a new repo called `sl-poc-dbt` if you don't have one yet.

4. In dbt Cloud, open the IDE and verify the connection:
   ```bash
   dbt debug
   # All checks should pass against POC_DB
   ```

5. For running `dbt sl query` locally (needed for the parity harness in Phase 3), also install dbt Core + the Snowflake adapter locally:
   ```bash
   pip install dbt-snowflake
   ```
   This is the local CLI only — the project code lives in dbt Cloud / git.

**What you'll need later:** dbt Cloud project ID, service token (for API access if needed), and the git repo URL.

---

### PR.4 — SQLMesh

SQLMesh is fully open source — there is no SaaS tier, no trial, and no account to create. It is a pure Python package. The only thing required beyond the Python environment (PR.2) is the package install.

**Steps:**

1. Install SQLMesh with the Snowflake extra:
   ```bash
   pip install "sqlmesh[snowflake]"
   ```
   This installs `sqlmesh` and `snowflake-connector-python` together.

2. Verify the installation:
   ```bash
   sqlmesh --version
   # Expected: sqlmesh, version 0.x.x
   ```

3. No credentials file is needed at this stage. The Snowflake connection is configured per-project inside `config.yaml` (created in Phase 2). For reference, the connection block will look like:
   ```yaml
   gateways:
     poc:
       connection:
         type: snowflake
         account: <orgname>-<accountname>
         user: <your_username>
         password: <your_password>
         role: POC_ENGINEER
         warehouse: POC_WH
         database: POC_DB
         schema: DWH
   ```

4. SQLMesh also ships a local web UI (optional but useful for visualising model lineage):
   ```bash
   sqlmesh ui   # opens http://localhost:8000
   ```

**Key difference from dbt:** SQLMesh uses virtual environments for dev/staging/prod isolation — every `sqlmesh plan dev` previews changes against a `dev` virtual environment without touching the `prod` schema. No separate Snowflake environment or branch is needed.

---

### Prerequisites success gate

Before starting Phase 0, confirm all four items below:

| Check | Command | Expected result |
|---|---|---|
| Snowflake connection | Log in to Snowflake UI | `POC_DB.DWH` schema exists, `POC_WH` is running |
| Python venv | `which python` | Points to `.venv/bin/python` |
| dbt install | `dbt --version` | `dbt-core 1.6+` and `dbt-snowflake 1.6+` |
| SQLMesh install | `sqlmesh --version` | Any version prints successfully |

---

## Phase 0 — Synthetic data

Provision a fully isolated POC environment before any modeling work starts.

### P0.1 — Extract schemas

```sql
-- Run in BI_PREPROD
SELECT GET_DDL('TABLE', 'BI_PREPROD.DWH.SOURCE_ARR_WATERFALL_OFFICIAL');
SELECT GET_DDL('TABLE', 'BI_PREPROD.DWH.SOURCE_ARR_DAILY_ARR');

SELECT table_name, column_name, ordinal_position, data_type,
       character_maximum_length, numeric_precision, numeric_scale, is_nullable
FROM BI_PREPROD.INFORMATION_SCHEMA.COLUMNS
WHERE table_schema = 'DWH'
  AND table_name IN ('SOURCE_ARR_WATERFALL_OFFICIAL', 'SOURCE_ARR_DAILY_ARR')
ORDER BY table_name, ordinal_position;
```

Commit DDL output and column inventory to `poc/docs/source-schemas/`.

### P0.2 — Generate and load synthetic data

Write `poc/scripts/generate_synthetic.py`. Generation rules:

| Column type | Strategy |
|---|---|
| VARCHAR ID (account_id, invoice_id) | `uuid4()` — generate a shared pool of 200 account IDs reused across both tables to make joins work |
| VARCHAR dimension (account_name, product, region…) | Random pick from a fixed 20–50 item vocabulary of plausible-but-fake values |
| NUMERIC / FLOAT (arr) | `random.uniform(1000, 500000)` rounded to 2dp |
| DATE (date, validity_date, date_key) | Sequential monthly dates within `2022-01-01` – `2024-12-31` |
| BOOLEAN / flag | `random.choice` with documented null rate |
| NULLABLE columns | 5% null rate |

Row count targets: 10,000 rows for `SOURCE_ARR_WATERFALL_OFFICIAL`, 50,000 rows for `SOURCE_ARR_DAILY_ARR`.

Load with `snowflake.connector.pandas_tools.write_pandas()` into `POC_DB.DWH`.

### P0.3 — Validate

- Row counts meet minimums
- No null `account_id` in either table
- ≥ 80% of `account_id` values in `SOURCE_ARR_DAILY_ARR` exist in `SOURCE_ARR_WATERFALL_OFFICIAL`
- Column types match production DDL (no silent coercions from pandas)

### P0 success gate

Both tables exist in `POC_DB.DWH` with correct schema, minimum row counts, and cross-table account_id overlap confirmed.

---

## Phase 1 — dbt build

Both semantic models built in dbt, pointing at `POC_DB.DWH` source tables.

### 1.1 — Waterfall mart

**Source:** `POC_DB.DWH.SOURCE_ARR_WATERFALL_OFFICIAL`

Build a staging model that cleans and types the raw source, then a mart model
`mart_waterfall_arr` that applies the movement logic required by the dashboard:

- Add `is_last_month_redis_q` flag (can come from a date spine seed or be computed from `date`)
- Add `month_of_calendar` and `redis_quarter_in_calendar` (date dimension joins or computed)
- Compute `cohort_month_of_calendar` and `cohort_redis_quarter_in_calendar` for the cohort-lag pattern
- Keep grain at `account_id × date × product × sub_product × class_name × ht_lt × signupsource`
- Add `src` column for the version-switch filter (`v_mrr_joined_n` gate logic)

Note: the `is_transfer` flag and `first_paid_period` calculations are mart-level computed
columns, not semantic layer concerns — compute them here so the SL definitions stay clean.

**Semantic model `sem_waterfall_arr.yml`:**

```yaml
semantic_models:
  - name: sem_waterfall_arr
    model: ref('mart_waterfall_arr')
    defaults:
      agg_time_dimension: date_key
    entities:
      - name: account
        type: primary
        expr: account_id
    dimensions:
      - name: date_key
        type: time
        type_params:
          time_granularity: month
      - name: product
        type: categorical
      - name: sub_product
        type: categorical
      - name: class_name
        type: categorical
      - name: ht_lt
        type: categorical
      - name: region
        type: categorical
      - name: tam
        type: categorical
      - name: sales_rep
        type: categorical
      - name: segment
        type: categorical
      - name: signupsource
        type: categorical
        label: Channel
    measures:
      - name: ending_arr
        agg: sum
        expr: arr
      - name: ending_arr_contracted
        agg: sum
        expr: "case when class_id = 1 then arr else 0 end"
      - name: ending_arr_on_demand
        agg: sum
        expr: "case when class_id = 2 then arr else 0 end"
      - name: ending_arr_ht
        agg: sum
        expr: "case when ht_lt = 'HT' then arr else 0 end"
      - name: ending_arr_lt
        agg: sum
        expr: "case when ht_lt = 'LT' then arr else 0 end"
      - name: new_arr
        agg: sum
        expr: new_arr
      - name: expansion_arr
        agg: sum
        expr: expansion_arr
      - name: shrink_arr
        agg: sum
        expr: shrink_arr
      - name: churn_arr
        agg: sum
        expr: churn_arr
      - name: graduation_arr
        agg: sum
        expr: graduation_arr

metrics:
  - name: ending_arr
    type: simple
    type_params:
      measure: ending_arr
  - name: net_new_arr
    type: derived
    type_params:
      expr: new_arr + expansion_arr + shrink_arr + churn_arr + graduation_arr
      metrics:
        - new_arr
        - expansion_arr
        - shrink_arr
        - churn_arr
        - graduation_arr
  - name: arr_growth_pct
    type: ratio
    type_params:
      numerator: net_new_arr
      denominator: prev_arr
```

### 1.2 — Daily ARR mart

**Source:** `POC_DB.DWH.SOURCE_ARR_DAILY_ARR`

Build `mart_daily_arr` that applies the enrichment logic from the dashboard SQL:

- Join to an accounts dimension for `account_name`, `sfdc_account_id`, `sfdc_account_name`
- Classify `product` and `sub_product` from `product_group_category_id` buckets
- Derive `channel` from `source_tab` / `channel_id` priority logic
- Add `class_name` (Contracted / On-Demand from `class_id`)
- Add `is_ps` flag, `is_essential` flag, `ns_invoice_desc`
- Add `is_last_day_of_month` flag for the monthly date view filter
- Keep grain at `account_id × validity_date × invoice_id × item_line`

**Semantic model `sem_daily_arr.yml`:**

```yaml
semantic_models:
  - name: sem_daily_arr
    model: ref('mart_daily_arr')
    defaults:
      agg_time_dimension: validity_date
    entities:
      - name: account
        type: primary
        expr: account_id
    dimensions:
      - name: validity_date
        type: time
        type_params:
          time_granularity: day
      - name: product
        type: categorical
      - name: sub_product
        type: categorical
      - name: channel
        type: categorical
      - name: class_name
        type: categorical
      - name: sfdc_account_id
        type: categorical
      - name: is_ps
        type: categorical
      - name: is_essential
        type: categorical
      - name: invoice_id
        type: categorical
    measures:
      - name: arr
        agg: sum
        expr: arr

metrics:
  - name: daily_arr
    type: simple
    type_params:
      measure: arr
```

### 1.3 — Cross-model entity link

```bash
dbt sl query \
  --metrics ending_arr,daily_arr \
  --group-by account__account_id,metric_time__month \
  --limit 10
```

### Phase 1 success gate

- `dbt build --target poc` completes cleanly for both mart models
- `dbt sl query --metrics ending_arr` returns non-zero rows
- `dbt sl query --metrics daily_arr` returns non-zero rows
- Cross-model query (ending_arr + daily_arr by account) returns results without errors

---

## Phase 2 — SQLMesh build

Same two models built independently in SQLMesh from the same two source tables.

### 2.1 — Project structure

```
poc/sqlmesh/
  config.yaml
  models/
    staging/
      stg_waterfall_arr.sql
      stg_daily_arr.sql
    mart/
      mart_waterfall_arr.sql
      mart_daily_arr.sql
  metrics/
    waterfall_arr_metrics.sql
    daily_arr_metrics.sql
```

### 2.2 — Waterfall model

`models/mart/mart_waterfall_arr.sql`:

```sql
MODEL (
  name poc.mart_waterfall_arr,
  kind FULL,
  grain (account_id, date_key, product, sub_product, class_name, ht_lt, signupsource)
);

SELECT
  s.date_key,
  s.account_id,
  s.account_name,
  s.product,
  s.sub_product,
  s.class_name,
  s.class_id,
  s.ht_lt,
  s.signupsource,
  s.region,
  s.tam,
  s.sales_rep,
  s.segment,
  s.src,
  s.arr,
  s.month_of_calendar,
  s.redis_quarter_in_calendar,
  s.is_last_month_redis_q
FROM poc.stg_waterfall_arr AS s
```

### 2.3 — Daily ARR model

`models/mart/mart_daily_arr.sql` with `grain (account_id, validity_date, invoice_id, item_line)`.

### 2.4 — Cross-model query

```sql
MODEL (
  name queries.cross_model_arr,
  kind VIEW
);

SELECT
  w.account_id,
  DATE_TRUNC('month', w.date_key) AS month,
  METRIC(ending_arr),
  METRIC(daily_arr)
FROM __semantic.__table
WHERE w.date_key >= '2023-01-01'
GROUP BY w.account_id, DATE_TRUNC('month', w.date_key)
```

### Phase 2 success gate

- `sqlmesh plan dev --gateway poc` completes without errors for all models
- `sqlmesh fetchdf` queries return rows for both metric models
- No reference to `BI_PREPROD` in any model when running against POC gateway

---

## Phase 3 — Parity testing

### Test matrix

| Test ID | Query shape | Metrics | Dimensions | Source |
|---|---|---|---|---|
| T-W1 | Monthly portfolio ARR | ending_arr, prev_arr, net_new_arr | date_key (month) | Model 1 |
| T-W2 | Monthly by product | ending_arr, new_arr, churn_arr | date_key, product | Model 1 |
| T-W3 | Monthly by region | ending_arr, expansion_arr, shrink_arr | date_key, region | Model 1 |
| T-W4 | Contracted vs On-Demand split | ending_arr_contracted, ending_arr_on_demand | date_key | Model 1 |
| T-W5 | HT/LT split | ending_arr_ht, ending_arr_lt | date_key, ht_lt | Model 1 |
| T-D1 | Daily ARR by account (last 30 days) | daily_arr | validity_date, account_id | Model 2 |
| T-D2 | Monthly ARR by product | daily_arr | validity_date (month), product | Model 2 |
| T-D3 | ARR by channel | daily_arr | validity_date, channel | Model 2 |
| T-X1 | Cross-model: ending ARR + daily ARR per account | ending_arr, daily_arr | account_id, month | Both |

### Compare harness

Write `poc/scripts/compare_tools.py`:

1. Run dbt SL query → export to CSV
2. Run SQLMesh fetchdf for equivalent query model → export to CSV
3. Join on dimension keys, diff metric columns with `±0.01` float tolerance
4. Output: pass/fail per test, with diff rows highlighted

### Phase 3 success gate

All T-W* and T-D* tests pass. T-X1 runs without errors in both tools.

---

## Phase 4 — Dev workflow comparison

| Scenario | Steps to measure | dbt | SQLMesh |
|---|---|---|---|
| Add a new metric | Edit YAML/SQL → parse → query | Time from edit to first query result | Time from edit to first query result |
| Change a mart column | Edit model → build → query | Full `dbt build` + SL parse | `sqlmesh plan dev` |
| Isolate change from prod | Branch + dbt Cloud env | Virtual environment — no prod impact |
| Rollback a bad change | Re-run prior version | Pointer swap |
| Cross-model join setup | Entity YAML on both models | `references` on model grain |

---

## Phase 5 — Recommendation

Write `poc/docs/recommendation.md` covering:

| Criterion | Weight | dbt score | SQLMesh score |
|---|---|---|---|
| Dashboard parity (T-W1–W5, T-D1–D3) | High | / 5 | / 5 |
| Cross-model query (T-X1) | High | / 5 | / 5 |
| Dev workflow speed | Medium | / 5 | / 5 |
| Movement metric expressiveness | Medium | / 5 | / 5 |
| BI tool integration (Hex/Tableau) | Medium | / 5 | / 5 |
| Production readiness of metrics API | High | / 5 | / 5 |
| Team skill fit | Low | / 5 | / 5 |

**Outcome options:** dbt wins / SQLMesh wins / Hybrid / Wait

---

## Recommended timeline

| Week | Work |
|---|---|
| 0 | Prerequisites (PR.1–PR.4) + Phase 0: synthetic data, POC account provisioning, schema validation |
| 1 | Phase 1: dbt staging + mart models for both sources; smoke test `dbt sl query` |
| 2 | Phase 1: semantic model YAML + cross-model entity test; Phase 2: SQLMesh staging + mart models |
| 3 | Phase 2: SQLMesh metrics + query models; Phase 3: parity harness T-W1 through T-D3 |
| 4 | Phase 3: cross-model test T-X1; Phase 4: dev workflow timing; Phase 5: recommendation |

---

## Key reference files

- Dashboard 1 requirements: `Waterfalls Summary` sheet in `Waterfalls_Dashboard.twbx`
- Dashboard 2 requirements: `Accounts' ARR (Last 12 Months)` sheet in `Daily_ARR.twbx`
- Source table 1: `BI_PREPROD.DWH.SOURCE_ARR_WATERFALL_OFFICIAL`
- Source table 2: `BI_PREPROD.DWH.SOURCE_ARR_DAILY_ARR`
- Shared dimension: `account_id`, `product`
