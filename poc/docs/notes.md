# POC Notes — Issues & Suggestions

Running log of observations, blockers, and decisions made during the POC.
Format: date · step · category · note.

---

## Phase 1 — dbt

### 2026-06-27 · Step 10 (stg_waterfall_arr) · Column name mismatch

**`"date"` (quoted lowercase) in production DDL vs `DATE` (uppercase) in synthetic data.**

The production table defines the column as `"date"` (Snowflake reserved word, forced lowercase via quoting). The synthetic generator loaded it as `DATE` (uppercase, unquoted) because `write_pandas` was used with `quote_identifiers=False`. Referencing `"date"` in dbt staging model fails with `invalid identifier`.

**Fix:** Reference the column as `DATE` (no quotes) in the dbt staging model for the POC. Note this divergence from production when building the real dbt models against `BI_PREPROD`.

---

### 2026-06-27 · Step 13 (dbt sl query) · BLOCKER → resolved by migration

**Legacy semantic YAML is NOT queryable under dbt Fusion.** (Corrects an earlier assumption that it "still works".)

This dbt project runs on **dbt Fusion** (`2.0.0-preview.193`), not classic dbt Core. Every `dbt sl query` — even the simplest `--metrics ending_arr --group-by metric_time` — returns:
`Info: No semantic nodes were selected. The task would list nothing...`
with the warning:
`Warn [SemanticModelDeprecated (dbt1157)]: The package 'sl_poc' defines semantic models and metrics using the legacy YAML. Please migrate to the new YAML to use the semantic layer with dbt Fusion.`

**Root cause:** Fusion parses the legacy `semantic_models:` / `metrics:` top-level YAML for backward compat but does NOT register it as queryable "semantic nodes". The legacy MetricFlow query path is wired to classic dbt Core + dbt-metricflow, not Fusion. So under Fusion the legacy spec produces zero queryable metrics.

**Resolution:** Migrate to the new semantic-layer spec (live on Fusion, coming to dbt Core v1.12). Key structural changes:
- `semantic_model:` embedded under each entry in `models:` (colocated with the model), not a top-level `semantic_models:` block
- entities + dimensions defined under `columns:` (annotate each column)
- `time_granularity` → `granularity` at column level
- `agg_time_dimension` set at model level (overridable per metric)
- `measures` removed → become `type: simple` metrics with `agg:` inline
- `type_params` flattened to top-level keys; derived `metrics:` → `input_metrics:`; ratio `numerator`/`denominator` direct keys

Migration tool: `dbt-autofix deprecations --semantic-layer` (run locally via `uvx dbt-autofix ...` or in dbt Studio).

**CRITICAL GOTCHA:** the new-spec YAML files must start with `version: 2`. Without it, Fusion silently falls back to treating the file as legacy → keeps emitting `dbt1157` AND registers zero semantic nodes (so `dbt sl query` returns "No semantic nodes were selected"). Adding `version: 2` made Fusion parse the new spec and surface real validation errors. This is undocumented/easy to miss — log for the recommendation as a dbt SL onboarding friction point.

**Two more required steps surfaced after `version: 2` got the new spec parsing (both are standard MetricFlow, but each was a hard error gate):**
1. **Entities:** `account` cannot be `primary` in both fact models (it is not unique per row). MetricFlow rejects duplicate (dimension + primary entity) pairings across models. Fix: give each fact its own surrogate `_pk` primary entity (md5 of the grain) and make `account` a `foreign` entity. Cross-model query (T-X1) will later need a `dim_accounts` where `account` is primary.
2. **Time spine:** MetricFlow requires a configured time spine model (`metricflow_time_spine`, daily grain, via `dbt.date_spine`) or every `sl query` errors with `dbt1015: At least one time spine must be configured`.

**RESULT (2026-06-27 15:39):** `dbt sl query --metrics ending_arr --group-by metric_time__month` returns 36 months of correct ARR. dbt SL fully working on Fusion. Total blockers to first green query: legacy→new spec migration, `version: 2`, entity redesign, time spine. ~5 non-obvious gates — capture as dbt SL onboarding friction in the recommendation.

**Recommendation implication (HIGH IMPACT):** dbt's semantic layer spec is mid-rewrite (legacy MetricFlow → Fusion new spec). Anyone adopting Fusion must use the new spec; the format most online examples/tutorials show (legacy) silently returns nothing. Factor migration cost + spec instability into the production-readiness score. Still far ahead of SQLMesh, whose METRIC() layer was not BI-queryable at all in v0.235.4 (see Phase 2 finding) — but dbt's SL is a moving target right now.

---

### 2026-06-27 · Step 13 (smoke tests) · Synthetic data gap

**`churn_arr` and `graduation_arr` are 0 across all 36 months** — synthetic data never drops ARR to exactly 0 (no churn) and never changes `ht_lt` within a cohort (no graduations). Movement SQL is correct; data doesn't exercise these paths.

**Action (Phase 0 follow-up):** tweak `generate_synthetic.py` to force some grains to 0 in a later month (churn) and some `ht_lt` flips within a cohort (graduation), so parity tests T-W* actually validate those branches. Low priority — does not affect tool parity (both tools compute 0 identically on current data).

### 2026-06-27 · Step 13 (daily_arr) · Query semantics

**`daily_arr` summed over a month is ~30× inflated** (monthly values ~$330-385M vs waterfall ~$67M). `mart_daily_arr` is invoice-line grain per day; summing `arr` across a month double-counts each invoice ~daily. Correct for the dashboard: filter `daily__is_last_day_of_month = 'true'` (or a point-in-time date) before summing. Plumbing is correct — this is a query-construction rule for the parity tests T-D*, not a model bug.

---

### 2026-06-27 · Governance · Concrete illustration (synthetic-row exclusion)

**Scenario:** a mart contains flagged synthetic/adjustment rows (`is_synthetic = true`) that must be excluded from Ending ARR in most—but not all—use cases.

- **SQLMesh (metric layer unusable → query marts directly):** the rule `WHERE is_synthetic = false` must be re-added in *every* query / BI report / notebook. It is tribal knowledge, not encoded anywhere queryable; forget it once and ARR is silently wrong. No way to govern across a BI team.
- **dbt semantic layer:** encode once as a metric-level `filter: "{{ Dimension('waterfall__is_synthetic') }} = false"`. Every consumer (Tableau, notebook, teammate) queries `ending_arr` and the rule is applied automatically — they physically cannot bypass it. Want both variants? Define a second metric.
- **Fair caveat:** you can centralize in *both* tools by baking the filter into a `_clean` model — but only if the rows are *always* excluded. The moment some uses need them and others don't, the model layer forces a physical split while the semantic layer handles it as one governed surface.

**Takeaway:** subtle business rules that are catastrophic to forget (synthetic-row exclusion, grace-period filters, contracted/on-demand splits) are exactly what a queryable semantic layer governs. This is a concrete, headline advantage of dbt over SQLMesh for the BI use case.

---

## Phase 2 — SQLMesh

### 2026-06-17 · Step 9 (sqlmesh init) · API change

**`sqlmesh init -t snowflake` is not a valid template in SQLMesh 0.235.4.**

Valid templates are: `default`, `dbt`, `empty`, `dlt`. Use `empty` and configure Snowflake manually in `config.yaml`.

### 2026-06-17 · Step 16 (METRIC definitions) · Architecture finding

**SQLMesh metrics are query-time, not materialized objects.**

`__semantic.__table` is a virtual construct resolved by SQLMesh's rewriter at execution time. It does not exist as a real Snowflake schema. Using `kind VIEW` with METRIC() fails because SQLMesh sends `CREATE VIEW ... FROM POC_DB.__SEMANTIC.__TABLE` to Snowflake, which rejects it (`Schema 'POC_DB.__SEMANTIC' does not exist`).

**Confirmed deeper:** `sqlmesh fetchdf` also fails with the same error — it sends SQL to Snowflake without running the metric rewriter. The METRIC() layer is not accessible via any direct SQL path (VIEW, fetchdf, or Snowflake worksheet).

**Root cause:** SQLMesh's METRIC() rewriter is wired into model evaluation during `sqlmesh plan`, not into ad-hoc query execution. `fetchdf` bypasses the rewriter entirely.

**Workaround for POC:** Skip METRIC() syntax. Query the mart tables directly with standard SQL via `sqlmesh fetchdf`. This validates the mart models are correct and produces comparable numbers to dbt — which is the parity goal. The metric abstraction layer is not the testable surface in SQLMesh at this version.

**POC recommendation implication (HIGH IMPACT):** SQLMesh METRIC() is not a usable semantic layer for BI tools in v0.235.4. There is no path for Tableau or Hex to consume SQLMesh metrics via a standard SQL connection. dbt's MetricFlow/Semantic Layer has a working API endpoint (via dbt Cloud). This is a material difference to call out in the final recommendation.

---

### 2026-06-17 · SQLMesh CLI · Missing `models` command

**`sqlmesh models` does not exist in SQLMesh 0.235.4.**

To inspect models use:
- `sqlmesh info` — count of models
- `sqlmesh render <model_name>` — compiled SQL for a specific model
- `sqlmesh dag` — generates an HTML lineage graph (open in browser)

---

### 2026-06-17 · Step 14 (sqlmesh plan dev) · Warning — state storage

**SQLMesh warns that Snowflake is not recommended for storing state in production.**

SQLMesh stores internal metadata (model versions, environments, run history) in a "state backend". By default it uses the same Snowflake connection, which is slow and consumes credits for small metadata reads/writes. Recommended production alternatives: PostgreSQL, MySQL, or a local SQLite file (configured via `state_connection` in `config.yaml`).

**For the POC:** ignore — state volume is tiny and cost is negligible. Revisit before any production rollout.

---

### 2026-06-17 · Step 9 (config.yaml) · Config issue

**`schema` is not a valid field in SQLMesh's Snowflake connection config.**

Unlike dbt's `profiles.yml`, SQLMesh does not accept `schema` at the connection level — it throws `Extra inputs are not permitted`. Schema is determined by the model name (e.g. `POC_DB.DWH.model_name`) or set via `model_defaults`. Remove `schema` from the connection block entirely.

---

## Prerequisites

### 2026-06-17 · Step 3 (dbt Cloud) · Blocked

**dbt Cloud trial blocked — work email already registered.**

Work email (`domi@dataguild.pro`) is already associated with a dbt account due to a workshop registration. dbt Cloud won't allow a second trial on the same email.

**Resolution:** Attending a dbt workshop on 2026-06-18. Will use that account / sort out access after the workshop. Skipping dbt setup for now and proceeding with SQLMesh (Step 4) to keep momentum.

**Suggestion:** Check if the workshop gives Team plan access — that would include the hosted Semantic Layer API and save setting up a separate trial entirely.

### 2026-06-17 · Step 2 (Python venv) · Compatibility issue

**Python 3.14 not supported by dbt / SQLMesh.**

System Python was 3.14.3. Both dbt-snowflake and SQLMesh officially support up to Python 3.12 — data tooling packages typically lag 1–2 major versions behind Python releases.

**Resolution:** Install Python 3.12 via pyenv and use it for the POC venv. System Python is untouched.

```bash
brew install pyenv
pyenv install 3.12.10
pyenv local 3.12.10        # sets .python-version in the project root
python3.12 -m venv .venv
source .venv/bin/activate
```

**Suggestion for future projects:** Pin the Python version in `.python-version` at project init so all contributors use the same interpreter from day one.

**Update:** The venv was created with Python 3.14 before pyenv was fully wired into the shell. SQLMesh was actually installed into pyenv's global 3.12 environment, not into `.venv`. This caused `sqlmesh: command not found` when the venv was activated.

**Fix:** Delete and recreate the venv using `pyenv exec python -m venv .venv` to ensure it uses Python 3.12. Reinstall all packages. Always use `pyenv exec python` (not `python3` or `python`) when creating venvs in a pyenv-managed project.
