---
type: Guide
title: "LookupContext API, Discovery Agent, Data Domains, Data Products, dbt & Looker Core Sync"
description: "Grounding Option 3 custom ADK and autonomous agents using the two-step search_entries (semantic_search=True) + lookup_context (view=BASIC|STANDARD, all_schema_fields) pattern, LookupEntryLinks, Data Domains, Data Products, dbt + MetricFlow semantic connector, and Looker Core live sync."
tags: [knowledge-catalog, lookup-context, search-entries, semantic-search, data-domains, data-products, dbt, metricflow, looker-core, adk]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-29T12:12:00Z }
verified: { by: human:architecture-board, at: 2026-10-29T12:12:00Z }
stale_after: 2027-04-29T00:00:00Z
sources:
  - id: kc-retrieve-context
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context
    title: Retrieve context for data assets (LookupContext API)
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-about-context
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/about-context
    title: About context in Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-establish-context
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/establish-foundational-data-context
    title: Establish foundational data context in Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-data-domains
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview
    title: Data domains overview
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-data-products
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview
    title: Data products overview
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-dbt-transfer
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/dbt-transfer
    title: Import metadata from dbt to Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-looker-core
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/manage-looker-core-metadata
    title: Manage Looker (Google Cloud core) resources with Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
---

# Two-Step Discovery & Active Context Retrieval Pattern

When an AI agent receives a natural-language question (e.g., *"Which product categories had the highest net retention last quarter?"*) and does not yet know which tables to query, it executes the official two-step **Search $\rightarrow$ LookupContext** workflow using `google-cloud-dataplex`:[^kc-retrieve-context][^kc-about-context]

1. **Step 1 — Semantic Discovery (`search_entries` with `semantic_search=True`):** Search across `projects/{project_id}/locations/global` using natural language to discover candidate BigQuery tables, datasets, routines, Data Domains, or Looker Explores.[^kc-retrieve-context]
2. **Step 2 — Rich Context Assembly (`lookup_context`):** Pass up to **10** discovered `result.dataplex_entry.name` resource strings into `client.lookup_context()`. Knowledge Catalog returns a token-budgeted YAML/XML bundle containing schemas, column descriptions, data profiles (`null_ratio`, `distinct_values`, `sample_values`), data quality pass rates, linked Business Glossary terms, custom governance aspects, `guidelines`, and **`frequent_joins` + verified golden queries**.[^kc-retrieve-context][^kc-about-context]

## Configurable `lookupContext` Options (`view: BASIC | STANDARD` & `all_schema_fields`)

Per the 2026 `lookupContext` specification, callers can configure the depth and breadth of context retrieval via the `options` map:[^kc-retrieve-context][^kc-about-context]

| `options` Key | Supported Values | Behavior |
| :--- | :--- | :--- |
| **`format`** | `"yaml"` (default) \| `"xml"` | Controls the LLM serialization format of the returned `context` string.[^kc-retrieve-context] |
| **`context_budget`** | Integer string (e.g., `"6000"`) | Caps total token count across all 10 requested resources (`1 token ≈ 4 chars`).[^kc-retrieve-context] |
| **`view`** | **`"STANDARD"`** (default) \| **`"BASIC"`** | • **`BASIC`**: Returns schema, column descriptions, overview markdown, and table `guidelines` aspect.<br>• **`STANDARD`**: Traverses the Knowledge Catalog context graph to also include multi-table join relationships (`frequent_joins`), column-linked Business Glossary terms/synonyms, and verified sample queries ("golden queries").[^kc-retrieve-context][^kc-about-context] |
| **`all_schema_fields`** | `"true"` \| `"false"` (default) | When `"true"`, forces `lookupContext` to return **all** table columns regardless of `context_budget` truncation.[^kc-retrieve-context] |

### Supported Target Resource Types for `lookupContext`
* **BigQuery Tables & Views**: `projects/{project}/locations/{location}/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/{project}/datasets/{dataset}/tables/{table}`[^kc-retrieve-context]
* **BigQuery Datasets**: `projects/{project}/locations/{location}/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/{project}/datasets/{dataset}`[^kc-retrieve-context]
* **BigQuery Routines (UDFs/TVFs/Procedures)**: `projects/{project}/locations/{location}/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/{project}/datasets/{dataset}/routines/{routine}`[^kc-retrieve-context]
* **Data Domains**: `projects/{project}/locations/{location}/entryGroups/@dataplex/entries/...`[^kc-data-domains]

---

# Prerequisite: Catalog Publishing for Data Profiling, Data Quality & Data Insights

`lookupContext` only includes column statistics (`null_ratio`, `distinct_values`, `sample_values`), data quality scorecards, and `frequent_joins` / golden queries when the underlying scans and insights are published to Knowledge Catalog:[^kc-retrieve-context][^kc-establish-context]

1. **Lightweight Data Profiling Mode (April 2026) + Catalog Publishing**:
   - Create Data Profile scans with `--publish-to-dataplex-catalog` enabled (`gcloud dataplex datascans create data-profile ... --publish-to-dataplex-catalog`). Lightweight profiling mode computes column profiles in seconds for up to 10,000 columns (1 MB profile aspect size) and supports custom execution identities (BYOSA / End-User Credentials).[^kc-establish-context]
2. **Auto Data Quality Scans + Catalog Publishing**:
   - Enable `--publish-to-dataplex-catalog` on Data Quality scans so `lookupContext` surfaces rule pass percentages and `debug_queries` directly to the agent.[^kc-establish-context]
3. **BigQuery Data Insights (Structured & Unstructured)**:
   - Mines historical query logs to generate verified sample queries ("golden queries") and `frequent_joins` on structured BigQuery tables, and extracts entity/relationship aspects from unstructured PDFs on BigQuery object tables.[^kc-about-context]
4. **Foundational Table `guidelines` Aspect**:
   - Attach the `guidelines` aspect and `dataplex-types.global.overview` aspect to BigQuery table entries to capture mandatory partition filters (e.g., *"Always filter by `created_date` to optimize query costs"*) and disambiguation rules.[^kc-retrieve-context]

---

# Enterprise Scale: Data Domains, Data Products, dbt + MetricFlow & Looker Core Lineage

## 1. Data Domains (Preview — Sept 2026)
**Data Domains** organize data assets into a logical business hierarchy (e.g., `Sales` $\rightarrow$ `Online Sales`, `Supply Chain`, `Marketing`) decoupled from physical GCP organizations, folders, and projects. Agents can scope discovery to a specific Data Domain and retrieve domain-level context via `lookupContext`.[^kc-data-domains]

## 2. Data Products for BigQuery, Iceberg REST Catalogs & Looker (Google Cloud core) (GA — Sept/Oct 2026)
**Data Products** package curated assets into governed consumption contracts with default IAM roles on Access Groups and a dedicated Remote MCP endpoint (`https://dataplex.googleapis.com/mcp/data-products`):[^kc-data-products]
* **Supported Assets**: BigQuery tables/views/routines/models, **Iceberg REST Catalog tables** (GA Aug 2026), and **Looker (Google Cloud core) dashboards, Looks, Explores, LookML models, and views** (GA Oct 5, 2026).[^kc-data-products]

## 3. dbt Core / Fusion / Cloud & MetricFlow Semantic Metadata Connector (GA — Sept 2026)
Import `manifest.json` (including **MetricFlow semantic models, metrics, and saved queries**), `catalog.json`, `run_results.json`, and `sources.json` from Cloud Storage into Knowledge Catalog using `gcloud dataplex dbt metadata-jobs create --include-entry-links`. Creates `reference` and `schema-join` EntryLinks connecting dbt models to physical BigQuery tables for `lookup_entry_links` and `lookupContext`.[^kc-dbt-transfer]

## 4. Looker (Google Cloud core) Live Metadata & Conversational Analytics Agent Lineage (GA — Oct 26, 2026)
Enabling `--catalog-integration-enabled` on a Looker (Google Cloud core) instance indexes **11 Looker entity types** (`instance`, `agent`, `dashboard`, `dashboard_element`, `explore`, `look`, `lookml_dashboard`, `lookml_dashboard_element`, `lookml_project`, `model`, `view`) and ingests end-to-end lineage across BigQuery $\rightarrow$ LookML Views $\rightarrow$ Explores $\rightarrow$ Dashboards/Looks $\rightarrow$ **Conversational Analytics Agents**.[^kc-looker-core]

## 5. Near Real-Time Metadata Change Feeds via Pub/Sub (Feb 2026)
Knowledge Catalog can publish near real-time Pub/Sub notifications whenever catalog entries, aspects, or Business Glossaries are created, updated, or deleted—ideal for invalidating Option 3's in-process `TTLCache` (`app/core/cache.py`).[^kc-about-context]

See also:
* [Knowledge Studio, Context Graph & Context Sets](knowledge_studio_and_context_sets.md)
* [Knowledge Catalog MCP Servers, Data Lineage MCP & Antigravity CLI Testing](knowledge_catalog_mcp_and_lineage.md)
* [Autonomous Enrichment Tasks, Evaluation Sets & Self-Learning](enrichment_tasks_and_self_learning.md)

[^kc-retrieve-context]: Retrieve context for data assets (LookupContext API)
[^kc-about-context]: About context in Knowledge Catalog
[^kc-establish-context]: Establish foundational data context in Knowledge Catalog
[^kc-data-domains]: Data domains overview
[^kc-data-products]: Data products overview
[^kc-dbt-transfer]: Import metadata from dbt to Knowledge Catalog
[^kc-looker-core]: Manage Looker (Google Cloud core) resources with Knowledge Catalog
