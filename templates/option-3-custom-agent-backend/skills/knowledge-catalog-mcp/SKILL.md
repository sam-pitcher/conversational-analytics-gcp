---
name: knowledge-catalog-mcp
description: Governs cross-platform discovery across BigQuery tables, Looker Explores, Knowledge Studio Context Sets, and Two-Tier Business Glossaries via the Google Cloud Knowledge Catalog MCP Server.
---

# Knowledge Catalog MCP Skill (`query_agent`, `looker_agent`, & `root_agent`)

Use this skill to ground analytical reasoning in **Google Cloud Knowledge Catalog** (via the Remote MCP Server at `https://dataplex.googleapis.com/mcp` or the local MCP Toolbox `--prebuilt=dataplex` sidecar).

## 1. Unified Cross-Platform Discovery (`search_entries` / `discover_and_lookup_knowledge_catalog_context`)
Knowledge Catalog automatically indexes **Looker & LookML metadata** (`entryGroups/@looker`, `system=Looker`), **BigQuery tables & views** (`entryGroups/@bigquery`, `system=BIGQUERY`), **Knowledge Studio Context Sets** (`type="context-set"`), and **Business Glossary terms** (`entryGroups/@dataplex`):
- **Looker Setup (`looker_agent`) — Discover Models, Explores, Dimensions, Measures, Looks & Dashboards**:
  - Looker Explores (`type=explore`), LookML dimensions/measures, Looks (`type=look`), and Dashboards (`type=dashboard`) are automatically synced into Knowledge Catalog with their schema fields, descriptions, linked Business Glossary terms, and upstream BigQuery lineage.
  - Call `discover_and_lookup_knowledge_catalog_context` (or `search_entries(query="system=Looker ...")` $\rightarrow$ `lookup_context` / `lookup_entry`) to retrieve the target Looker `model`, `explore`, `dimensions`, and `measures` directly from Knowledge Catalog before executing via Looker MCP (`query`, `run_look`, `run_dashboard`).
- **BigQuery Setup (`query_agent`) — Discover Certified Tables, Schemas & Join Paths**:
  - Call `discover_and_lookup_knowledge_catalog_context` (or `search_entries` $\rightarrow$ `lookup_context`) to discover candidate BigQuery tables and verify that every table belongs to the approved `target_datasets` (`_is_permitted` Zero-Trust Dataset Silo Guardrail).
- **Two-Tier Business Glossary Terms (Both Setups)**:
  - Search the Local Team Glossary (`local_glossary_id`) and Global Enterprise Glossary (`global_glossary_id`).
  - Inspect term descriptions for `[SQL MAPPING RULE]` blocks (`1. Formula`, `2. Mandatory Filter`, `3. Grouping`, `4. Disambiguation`) and linked technical assets (`lookup_entry_links`).

## 2. Active Context, Schema & Join Path Retrieval (`lookup_context` & `lookup_entry`)
- Call `lookup_context` (or `lookup_entry`) on the discovered Knowledge Catalog entry resource names (`projects/{project}/locations/{location}/entryGroups/@looker/entries/...` or `.../entryGroups/@bigquery/entries/...`):
  1. **For Looker Entries (`@looker`)**: Retrieve the synced LookML Explore schema (`view_name.dimension_name`, `view_name.measure_name`, types, descriptions), linked glossary terms, and upstream BigQuery table lineage—avoiding redundant `get_models` $\rightarrow$ `get_explores` $\rightarrow$ `get_dimensions` round-trips against Looker MCP unless a dev-mode field is un-synced.
  2. **For BigQuery Entries (`@bigquery`)**: Retrieve exact column names, data types, AI Data Insights descriptions, `null_ratio` / `sample_values` from Data Profiling, `frequent_joins` join keys, partitioning/clustering `guidelines`, and Data Quality scores.
- When a Knowledge Studio Context Set (`type="context-set"`) is configured, call `consult_knowledge_catalog_context_set` / `lookup_entry` and follow the 3-tier hierarchy:
  - **Tier 1**: `query-templates_*` (Parameterized Golden SQL / Looker query patterns)
  - **Tier 2**: `semantic-models_*` (Verified PK/FK join keys, dimensions & measures)
  - **Tier 3**: `concepts_*` & `documents_*` (Business Glossary formulas & Markdown SOPs)
