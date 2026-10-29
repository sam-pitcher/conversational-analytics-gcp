---
type: Service
title: BigQuery Conversational Analytics & Agent Catalog
description: Managed data agents in BigQuery Studio, Cloud Console Agent Catalog, BigQuery Graph, and Apache Iceberg Lakehouse tables.
tags: [option-1, bigquery, ootb, agent-catalog, bigquery-graph, lakehouse, dataplex]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:25:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:25:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-integration-patterns
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/integration-patterns
    title: Integration patterns for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-auth
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/authentication
    title: Authenticate user identity and connect to a data source
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: bq-authored-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq
    title: Define data agent context for BigQuery data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: kc-about-context
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/about-context
    title: About data context in Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Overview: Managed Data Agents in BigQuery Studio

BigQuery Conversational Analytics allows data analysts and business users to create, share, and chat with governed **Data Agents** directly through the **Agent Catalog in the Google Cloud console** and **BigQuery Studio**—without writing application backend code.[^ca-integration-patterns]

Crucially, agents created in the BigQuery Agent Catalog are **cloud-level `DataAgent` resources** (`projects/{project}/locations/{location}/dataAgents/{agent_id}`). This means an agent configured visually in the console can be immediately consumed by:
* Business users chatting in BigQuery Studio (**Option 1**)
* Custom web applications via the [Conversational Analytics API](/option_2_ca_api/ca_api_overview.md) (**Option 2**)
* Multi-agent workflows via ADK's `DataAgentToolset` (`ask_data_agent`) or A2A (**Option 3**)[^ca-integration-patterns]

# Core Capabilities of a BigQuery Data Agent

When configuring a Data Agent in the Agent Catalog or via the API, owners equip it with five governed components:[^ca-integration-patterns][^bq-authored-context]

| Component | Purpose | Configuration Details |
| :--- | :--- | :--- |
| **1. Knowledge Sources** | Defines the queryable scope | Standard BigQuery tables, views, materialized views, **BigQuery Graph** (`property_graph_references`), **Apache Iceberg Lakehouse tables** (`P.C.N.T` syntax where `dataset_id = catalog.namespace`), and **User-Defined Functions (UDFs)** (`bq_routines`).[^ca-auth][^bq-authored-context] |
| **2. Structured Context** | Disambiguates schema semantics | Table and column `description`, `synonyms` (e.g., `orders` -> `["sales"]`), and `tags`.[^bq-authored-context] |
| **3. System Instructions** | Defines persona, joins, and defaults | YAML-structured instructions defining agent role, explicit `relationships` (`left_table`, `right_table`, `relationship_type`, `join_type`), and default column `aggregations`.[^bq-authored-context] |
| **4. Verified Queries** |Sanctioned SQL examples | Static and parameterized `example_queries` (`{state}` -> `@state`) that the agent executes directly or cites via `matched_query`.[^bq-authored-context] |
| **5. Business Glossary** | Domain terminology mapping | Definitions of business statuses, acronyms, and KPIs (`glossaries` with `term`, `description`, `synonyms`).[^bq-authored-context] |

# Built-in 1P Grounding via Google Cloud Knowledge Catalog

When users submit natural-language prompts in BigQuery Studio, **Gemini in BigQuery** automatically queries **Google Cloud Knowledge Catalog** (formerly Dataplex Universal Catalog) in the background—consuming attached **Business Glossary** definitions, column descriptions, **Data Insights** / **Dataset Insights**, and historical query join relationships to generate accurate SQL.[^kc-about-context] See [Google Cloud Knowledge Catalog: Active Context Graph](/architecture/knowledge_catalog_and_context_graph.md).

# Governance & Sharing Workflow

1. **Creator Setup:** A Senior Data Analyst with `roles/geminidataanalytics.dataAgentCreator` creates the Data Agent in BigQuery Studio / Agent Catalog and automatically inherits `roles/geminidataanalytics.dataAgentOwner` on that agent.
2. **Context Curation:** Junior Data Analysts granted `roles/geminidataanalytics.dataAgentEditor` refine verified queries, table joins, and glossary terms using the [BigQuery Metadata Playbook](/option_1_ootb/bigquery_metadata_playbook.md).
3. **Consumer Rollout:** The owner shares the agent with business users via `roles/geminidataanalytics.dataAgentUser` (plus `roles/bigquery.dataViewer`, `roles/bigquery.jobUser`, and `roles/dataplex.catalogViewer` on the target dataset/project).

[^ca-integration-patterns]: Integration patterns for data agents
[^ca-auth]: Authenticate user identity and connect to a data source
[^bq-authored-context]: Define data agent context for BigQuery data sources
[^kc-about-context]: About data context in Knowledge Catalog
