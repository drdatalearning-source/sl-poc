# dbt vs SQLMesh — Semantic Layer POC: Comparison & Recommendation

**Date:** 2026-06-27
**Status:** POC stopped early by decision. dbt side fully validated end-to-end; SQLMesh side built and its semantic-layer limitation confirmed. Full parity harness (Phase 3) and dev-workflow timing (Phase 4) were **not** completed — scores below reflect what was directly observed, with that caveat noted.

---

## TL;DR

> **For the stated goal — a queryable semantic layer to drive Tableau dashboards — dbt wins decisively.** dbt has a working, governed, BI-consumable semantic layer. SQLMesh's `METRIC()` layer is **not queryable** in v0.235.4, so it collapses to "write SQL against mart tables," with no central place to govern business rules.
>
> **This verdict is narrow and somewhat unfair to SQLMesh.** SQLMesh's real strength is the *transformation & deployment lifecycle* (virtual environments, column-level lineage, pointer-swap rollback), not metrics. If the requirement were "best dev/deployment workflow for transformations" rather than "semantic layer for BI," the comparison would be much closer.

---

## What was actually built

Both tools, same two source tables, same two models:

| | dbt | SQLMesh |
|---|---|---|
| Staging models | (in dbt Cloud) | `poc/sqlmesh/models/staging/` |
| Mart models (incl. ARR movement logic) | ✅ built, identical SQL | ✅ built, identical SQL |
| Semantic/metric definitions | ✅ new-spec semantic models, **queryable** | ⚠️ `METRIC()` files exist, **not queryable** |
| Single-model metric queries | ✅ `dbt sl query` returns correct data | ➖ via hand-written SQL on marts |
| Cross-model query (T-X1) | ✅ via `dim_accounts` | ➖ via hand-written SQL join |
| Engine | dbt **Fusion** (v2.0.0-preview.193) | SQLMesh v0.235.4 |

The mart SQL is identical across tools, so the **numbers match**. The difference is entirely in *how metrics are defined, governed, and consumed*.

---

## Scorecard

Scale 1–5 (5 = best). ⚠️ = inferred (not fully tested due to early stop).

| Criterion | Weight | dbt | SQLMesh | Notes |
|---|---|---|---|---|
| **Queryable semantic layer for BI** | High | **5** | **1** | dbt SL is BI-consumable; SQLMesh `METRIC()` not queryable in this version |
| **Business-rule governance** (e.g. synthetic-row exclusion, splits) | High | **5** | **2** | dbt encodes rules once in metrics; SQLMesh pushes them into every query or a physical model |
| **Cross-model metrics (T-X1)** | High | **4** | **2** ⚠️ | dbt works (needs `dim_accounts`); SQLMesh only via manual SQL joins |
| **Movement-metric expressiveness** | Medium | **4** | **4** | Equal — both compute it in mart SQL |
| **Dashboard parity (numbers correct)** | High | **5** | **5** ⚠️ | Identical mart SQL → numbers match (full harness not run) |
| **Dev / deployment workflow** | Medium | **3** | **5** ⚠️ | SQLMesh's virtual environments + pointer-swap rollback are best-in-class (not timed) |
| **Production readiness of metrics API** | High | **3** | **1** | dbt SL API works but needs Team plan + spec is mid-migration (legacy→Fusion); SQLMesh has no usable API |
| **Onboarding friction (semantic layer)** | Medium | **2** | **4** | dbt SL took 5 non-obvious gates to first query (see below); SQLMesh has no semantic layer to fight with |
| **Team skill fit** | Low | — | — | Org-specific; dbt more widely known |

---

## Key findings

### dbt (the winner for this use case)
- **Working, governed semantic layer.** Define metrics + dimensions once; Tableau/notebooks query by name and cannot bypass business rules. This is the decisive advantage.
- **But onboarding is rough on Fusion.** Five non-obvious gates between the documented YAML and a first green query:
  1. Legacy MetricFlow YAML is **not queryable on Fusion** — must migrate to the new spec.
  2. New-spec YAML **silently falls back to legacy** unless the file starts with `version: 2`.
  3. A shared dimension (`account`) **cannot be `primary` in two fact tables** — needs surrogate `_pk` primaries + `account` as `foreign`.
  4. A **time spine model** is required or every query errors.
  5. Cross-model queries need a **`dim_accounts`** (account as primary).
- **Spec is a moving target.** dbt's semantic layer is mid-rewrite (legacy MetricFlow → Fusion new spec). Most online examples show the legacy format, which silently returns nothing. Factor migration/instability into production planning.
- **Production API needs the Team plan** (the hosted SL API that Tableau connects to). Developer plan only gives the `dbt sl query` CLI.

### SQLMesh
- **`METRIC()` is not BI-consumable in v0.235.4.** `__semantic.__table` is resolved only during `sqlmesh plan`; `fetchdf`, views, and Snowflake worksheets all bypass the rewriter. There is **no SQL path** for Tableau/Hex to consume SQLMesh metrics. This is the hard blocker for the BI use case.
- **Its real value is elsewhere** — the transformation & deployment lifecycle: virtual data environments (zero-copy dev, no warehouse cost), column-level lineage, automatic breaking/non-breaking change categorization, time-based incremental with auto-backfill, and pointer-swap rollback. These were not timed (Phase 4 skipped) but are well-documented strengths.
- **No semantic-layer onboarding pain** — because there's effectively no usable semantic layer to configure.

---

## Recommendation

**Adopt dbt** for the semantic-layer-for-BI requirement. It is the only one of the two with a working, governed, Tableau-consumable metrics layer — and governance of subtle business rules (synthetic-row exclusion, contracted/on-demand splits, grace-period filters) is exactly the value this project needs.

**Caveats to plan for:**
1. Budget for the **dbt Cloud Team plan** (hosted SL API for Tableau).
2. Expect **semantic-layer setup friction** and **spec churn** (legacy→Fusion). Standardize on the new (`version: 2`) spec from day one.
3. Re-tweak synthetic data to exercise churn/graduation before trusting parity numbers for those movements.

**Do not dismiss SQLMesh entirely.** If a future need is "best-in-class transformation dev/deployment workflow" (fast isolated dev environments, cheap previews, instant rollback) and the semantic layer can live elsewhere (BI tool or a dedicated semantic-layer product — see below), SQLMesh is worth re-evaluating on *that* axis.

---

## Alternatives worth evaluating (post-POC)

The POC framed this as dbt-vs-SQLMesh, but a **dedicated/headless semantic layer** may beat both, especially decoupled from the transformation tool:

| Tool | Why look at it | Fit for you |
|---|---|---|
| **Cube (cube.dev)** | Purpose-built headless semantic layer: governed metrics + dimensions exposed via SQL / REST / GraphQL, with caching and pre-aggregations. Tableau connects via its SQL API. This is the *category leader* for exactly this use case. | **Strong** — decouples metrics from dbt/SQLMesh; best-in-class API + caching |
| **Snowflake Semantic Views + Cortex Analyst** | Native to your warehouse — define semantic models *in* Snowflake, no extra infra. Increasingly capable; integrates with Tableau and natural-language querying. | **Strong** — you're already on Snowflake; zero new infrastructure |
| **AtScale** | Enterprise semantic layer with OLAP-style acceleration and first-class Tableau/Excel integration. | Medium — powerful but heavier/commercial |
| **Lightdash** | Open-source BI that consumes dbt metrics directly — could complement a dbt decision. | Medium — only if open-source BI is appealing |
| **Looker / LookML** | Mature semantic layer, but tied to Looker as the BI tool (would compete with Tableau). | Low — unless you'd consider replacing Tableau |

**Suggested next step if continuing:** a focused spike on **Cube** and **Snowflake Semantic Views**, since both target the BI-semantic-layer requirement directly and one is native to your existing Snowflake stack.
