# Semantic Layer POC — dbt vs SQLMesh

A proof-of-concept comparing **dbt** and **SQLMesh** as the semantic layer for production BI at DataGuild. Two ARR models are built in *both* tools from the *same* Snowflake source tables, driven by the requirements of two production Tableau dashboards.

> **Bottom line:** for a queryable semantic layer that drives Tableau, **dbt wins decisively** — it has a working, governed, BI-consumable metrics layer. SQLMesh's `METRIC()` layer is **not BI-queryable** in v0.235.4, so it collapses to "write SQL against mart tables." That verdict is narrow, though — SQLMesh's real strength is the transformation/deployment workflow, which this POC deliberately pointed away from. See [poc/docs/recommendation.md](poc/docs/recommendation.md).

---

## The two models

| Model | Grain | Dashboard |
|---|---|---|
| **ARR Waterfall** | account × date × product × sub_product × class_name × ht_lt × signupsource | Waterfalls Summary |
| **Account Daily ARR** | account × validity_date × invoice_id × item_line | Accounts' ARR (Last 12 Months) |

Shared dimension: `account_id` (the cross-model join key).

```
SOURCE_ARR_WATERFALL_OFFICIAL ──► mart_waterfall_arr ──► ending_arr, new/expansion/shrink/churn/graduation, net_new_arr …
SOURCE_ARR_DAILY_ARR          ──► mart_daily_arr     ──► daily_arr
                                         shared: account_id
```

## Status

| Phase | State |
|---|---|
| 0 — Synthetic data into `POC_DB.DWH` | ✅ |
| 1 — dbt build + semantic layer (Fusion) | ✅ all smoke tests + cross-model T-X1 green |
| 2 — SQLMesh build | ✅ marts built; `METRIC()` confirmed not BI-queryable |
| 3 — Parity harness | ⏹️ POC stopped early |
| 4 — Dev-workflow timing | ⏹️ POC stopped early |
| 5 — Recommendation | ✅ written |

Full checklist: [poc/docs/plan.md](poc/docs/plan.md).

## Repository layout

```
poc/
  docs/
    plan.md             # the plan + execution checklist
    notes.md            # running findings log (gotchas, decisions)
    recommendation.md   # final comparison + alternative tools
    source-schemas/     # production DDL for the two source tables
  dbt/                  # LOCAL MIRROR of the dbt project (the live project is in dbt Cloud)
    models/
      marts/            # mart_waterfall_arr, mart_daily_arr, dim_accounts
      semantic/         # new-spec semantic models (sem_*.yml)
      utils/            # metricflow_time_spine
  sqlmesh/              # SQLMesh project (staging, mart, metrics)
  scripts/
    generate_synthetic.py
```

## Key findings

- **dbt Semantic Layer on Fusion has 5 non-obvious setup gates** before the first green query: legacy→new YAML spec, `version: 2` required, `account` can't be `primary` in two facts (surrogate `_pk` + foreign `account`), a time spine model is required, and cross-model queries need a `dim_accounts`. Details in [notes.md](poc/docs/notes.md).
- **SQLMesh `METRIC()` is not BI-consumable in v0.235.4** — `__semantic.__table` is resolved only during `sqlmesh plan`; `fetchdf`, views, and worksheets all bypass the rewriter. No SQL path for Tableau/Hex.
- **Governance is dbt's headline advantage** — business rules (e.g. synthetic-row exclusion, contracted/on-demand splits) are encoded once in a metric and consumers can't bypass them; in SQLMesh-as-used they must be re-added in every query.
- **Worth evaluating next:** dedicated/headless semantic layers — **Cube** and **Snowflake Semantic Views + Cortex Analyst** (native to the existing Snowflake stack). See [recommendation.md](poc/docs/recommendation.md).

## Running it

Requires Python 3.12 (see `.python-version`), a Snowflake account, and a dbt Cloud project.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install "sqlmesh[snowflake]" dbt-snowflake
```

- **SQLMesh:** create `poc/sqlmesh/config.yaml` with your Snowflake connection (gitignored — holds credentials), then `cd poc/sqlmesh && sqlmesh plan`.
- **dbt:** the live project is in dbt Cloud (Fusion engine); the files under `poc/dbt/` are the paste-source mirror.

> ⚠️ `poc/sqlmesh/config.yaml` is **gitignored** because it contains Snowflake credentials. Recreate it locally; never commit it.
