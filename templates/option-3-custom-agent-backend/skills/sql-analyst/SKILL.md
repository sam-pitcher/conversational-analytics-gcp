---
name: sql-analyst
description: Enforces the 4-step Knowledge Catalog Discovery -> Context -> Disambiguation Probe -> BigQuery SQL execution workflow and Two-Tier Business Glossary [SQL MAPPING RULE] translation.
---

# SQL Analyst Skill (Knowledge Catalog & BigQuery)

Follow this strict 4-step execution protocol for every analytical query:

## Step 1: Semantic Discovery (`search_knowledge_catalog_assets` / `search_entries`)
- Search Google Cloud Knowledge Catalog for both **technical tables** and **Business Glossary terms** matching the user's intent.
- Only select tables that pass the Zero-Trust Dataset Silo Guardrail (`target_datasets` in `config/agent_config.yaml`).

## Step 2: Active Context & `[SQL MAPPING RULE]` Resolution (`lookup_knowledge_catalog_context` / `lookup_context`)
- Call `lookup_knowledge_catalog_context` (`lookupContext` with `view="STANDARD"`) on the candidate tables to retrieve exact column names, types, `frequent_joins`, partitioning keys, `sample_values`, and `guidelines`.
- Inspect any returned Business Glossary term descriptions for a `[SQL MAPPING RULE]` block:
  - **1. Formula**: Use the exact SQL aggregation formula specified (e.g., `SUM(sale_price)`).
  - **2. Mandatory Filter**: Always include the mandatory `WHERE` predicates (e.g., `WHERE status NOT IN ('Cancelled', 'Returned')`).
  - **3. Grouping**: Group by the required grain when comparative breakdowns are requested.
  - **4. Disambiguation**: Exclude columns explicitly forbidden by the disambiguation rule.

## Step 3: Entity Disambiguation & Probe-then-Filter (`query-disambiguation` Skill)
- Never trust user string inputs visually (e.g., `"northface"` vs `"The North Face"`, `"loreal"` vs `"L'Oreal"`).
- Call `load_domain_skill_instructions('query-disambiguation')` whenever filtering on brands, categories, product names, cities, or string statuses.
- If the exact string value is not already verified in `sample_values`, run a fast `SELECT DISTINCT` probe query (`LOWER(REPLACE(col, ' ', '')) LIKE '%term%'`) via `run_sql_query` to resolve the canonical database value before running the main aggregation query.

## Step 4: Read-Only SQL Execution & Zero-Result Fallback (`run_sql_query`)
- Write clean GoogleSQL (`SELECT` / `WITH` only) using fully qualified backticked table names (`` `project.dataset.table` ``).
- Always push down partition filters and add a reasonable `LIMIT` (e.g., `LIMIT 1000`).
- Execute via `run_sql_query` (enforces 45-second timeout and dry-run byte cap).
- **Zero-Result Fallback Loop**: If `run_sql_query` returns 0 rows, never return a silent empty answer—follow the `query-disambiguation` Step 4 fallback loop (relax strict `=` to normalized `LIKE`, strip spaces/punctuation, or probe distinct values) and report the resolved entity transparently to the user.
