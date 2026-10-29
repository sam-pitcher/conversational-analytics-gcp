---
type: Architecture
title: "Google Cloud Knowledge Catalog: Active Context Graph, Context Sets & Looker Integration"
description: "End-to-end architecture for grounding Conversational Analytics (Option 1, Option 2, and Option 3) and autonomous agents using Google Cloud Knowledge Catalog, Looker Core live sync, Business Glossaries, regional Context Sets (type='context-set'), LookupContext API, and Stateless MCP Servers."
tags: [architecture, knowledge-catalog, dataplex, context-sets, lookup-context, remote-mcp, business-glossary, data-products, data-insights, bigquery, looker]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-28T11:45:00Z }
verified: { by: human:architecture-board, at: 2026-10-28T11:45:00Z }
stale_after: 2027-04-28T00:00:00Z
sources:
  - id: kc-intro
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/introduction
    title: Google Cloud Knowledge Catalog overview
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-context-sets
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/context-sets
    title: Context sets overview | Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-knowledge-studio
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/knowledge-studio
    title: Knowledge Studio overview | Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-looker-core
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/manage-looker-core-metadata
    title: Manage Looker (Google Cloud core) resources with Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-lookup-context
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context
    title: Retrieve context for data assets (LookupContext API)
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-mcp-overview
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview
    title: About Model Context Protocol (MCP) in Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-data-products
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview
    title: Data products overview | Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
---

# 1. Overview: From Passive Metadata to Active Context Orchestration

**Google Cloud Knowledge Catalog** (evolved from Dataplex Universal Catalog while retaining `dataplex.googleapis.com` API endpoints, `google-cloud-dataplex` SDKs, and `roles/dataplex.*` IAM roles) serves as the **semantic orchestration plane** of Google's Agentic Data Cloud.[^kc-intro]

While LookML defines *how tables are joined* and *how measures are calculated*, AI agents frequently fail when business terminology, domain acronyms, data freshness, SOP exclusion rules, and cross-system lineage live outside the semantic model. Knowledge Catalog bridges this gap by unifying technical metadata and business semantics across structured and unstructured data into an **Active Context Graph** through a three-pillar lifecycle:[^kc-intro][^kc-knowledge-studio]

1. **Aggregation (Discover & Ingest):** Automatically crawls and indexes technical schemas, partitioning/clustering keys, column-level **Data Lineage**, **BigQuery Data Products**, operational databases (**AlloyDB**, **Spanner**, **Cloud SQL**), unstructured files in **Cloud Storage**, and **Looker (Google Cloud Core)** BI assets without moving underlying data.[^kc-intro][^kc-looker-core]
2. **Enrichment (Curate Context & Verify Trust):** Attaches business meaning and trust signals using Gemini-powered **Data Insights** (mining query logs to propose descriptions, joins, and golden queries), **Knowledge Studio Enrichment Tasks**, **Business Glossaries**, **Custom Trust Aspects** (including the `guidelines` aspect), **Data Profiling**, and **Automated Data Quality** scores, governed by human-in-the-loop review workflows (`Manage requests`).[^kc-intro][^kc-knowledge-studio][^kc-lookup-context]
3. **Consumption & Agent Grounding:** Packages curated domain semantics into regional **Context Sets (`type="context-set"`)** and serves them to AI agents and analytics tools via **Model Context Protocol (MCP)** (`https://dataplex.googleapis.com/mcp`), the token-budgeted **`lookupContext` API**, and **Data Products**.[^kc-intro][^kc-context-sets][^kc-lookup-context]

---

# 2. Three Consumption Personas & Two Agentic Consumption Streams

An enterprise analytics and agentic architecture serves **three consumption personas** across **two agentic streams** plus direct warehouse consumers:

1. **Human Conversational Analytics Consumers (The 3 Options):** Business users, executives, and analysts asking natural-language questions over Finance, Purchasing, Supply Chain, or Commerce Data Products via **Option 1 (OOTB in Looker & BigQuery Studio)**, **Option 2 (Conversational Analytics API)**, or **Option 3 (Custom `google-adk` Multi-Agent Platform)**.
2. **Autonomous & Multi-Agent Consumers (Dual-MCP Stream):** Custom `google-adk` orchestrators, background enrichment/data-quality agents, and IDE/CLI copilots interacting programmatically via the **Knowledge Catalog MCP Server** (`https://dataplex.googleapis.com/mcp`), **Data Lineage MCP Server** (`https://datalineage.googleapis.com/mcp`), and **Looker MCP Server** (`https://<LOOKER>/mcp`).[^kc-intro][^kc-mcp-overview]
3. **Non-Looker Data Product Consumers:** Data science teams, ML training pipelines, and external BI tools querying **BigQuery Gold Data Products** directly—governed by the exact same GCP IAM access groups, OAuth 2.0 delegation, BigQuery Row-Level Security (RLS), and Policy Tag Column-Level Security (CLS) policies, and linked to the same Knowledge Catalog **Context Sets** via the Data Product's `additional_context` reference.[^kc-context-sets][^kc-data-products]

```mermaid
flowchart TB
    subgraph Sources["1. Aggregation: Data Estate & Semantic Sources"]
        BQS["BigQuery Silver Tables"]
        BQG["BigQuery Gold Data Products\n(RLS / CLS + Contracts)"]
        LML["Looker (Google Cloud Core)\n(LookML Models, Explores, Views, Dashboards, Agents)"]
        GCS["Cloud Storage & External Wikis\n(Markdown SOPs, PDFs, Confluence, GitHub)"]
        BQS -->|"Automated Column Lineage"| BQG
        BQG -->|"reference & schema-join links"| LML
    end

    subgraph KC["2. Google Cloud Knowledge Catalog & Knowledge Studio"]
        CG["Active Context Graph\n(Schemas + Lineage + Profiles + Data Quality)"]
        BG["Two-Tier Business Glossaries\n(PPV, OTIF, DPO, Contribution Margin, NRR, AOV)"]
        CS["Regional Context Sets (type='context-set')\n• concepts_*  • query-templates_*\n• semantic-models_*  • documents_*"]
        CG --> CS
        BG --> CS
    end

    subgraph Consumers["3. Enterprise Consumption Streams"]
        O1["Option 1: Conversational Analytics OOTB\n(Looker UI, BigQuery Studio, Gemini Enterprise)"]
        O2["Option 2: Conversational Analytics API\n(geminidataanalytics + Looker 4.0 CA API)"]
        O3["Option 3: Custom Multi-Agent (google-adk)\n(Knowledge Catalog MCP + Looker MCP)"]
        DS["Non-Looker Consumers\n(Data Science, ML Pipelines, External Tools)"]
    end

    BQG --> CG
    LML -->|"1P Live Sync on LookML Push"| CG
    GCS -->|"Knowledge Studio Enrichment Tasks"| CS
    CS -->|"Automatic 1P Background Grounding"| O1
    CS -->|"Automatic Background Resolution by chat / queryData Endpoint"| O2
    CS -->|"Stateless Remote MCP (dataplex.googleapis.com/mcp) & lookupContext"| O3
    BQG -->|"Same IAM / OAuth / RLS / CLS"| DS
```

---

# 3. Four Practical Ways Enterprise Teams Use Knowledge Catalog with Looker, BigQuery & Agents

## Way 1: Automated Looker Core Metadata & End-to-End Lineage Harvesting
Knowledge Catalog automatically harvests metadata from both **BigQuery** (datasets, Gold tables, columns, Policy Tags, data profiles, and data quality scores) and **Looker (Google Cloud Core)** via a built-in first-party live connector (`--catalog-integration-enabled`).[^kc-looker-core]
* **Zero-Config Live Sync on Production Push:** Whenever LookML updates are pushed to production, Looker publishes metadata to regional Cloud Storage repositories for immediate Knowledge Catalog indexing across **11 entity levels**: **Looker instance**, **Agent** (creator, description, data source), **Dashboard**, **Dashboard element**, **Explore** (label, default queries, foreign key, join conditions `sql_on`/`relationship`/`type`, filters `always_filter`/`conditionally_filter`/`access_filter`/`sql_always_where`/`sql_always_having`, dimensions, measures, and synonyms), **Look**, **LookML dashboard**, **LookML dashboard element**, **LookML project**, **Model**, and **View** (derived tables, cluster keys, primary key, schema).[^kc-looker-core]
* **End-to-End Lineage Graph (`reference` & `schema-join` Entry Links):** Knowledge Catalog constructs an automated lineage and relationship graph (**BigQuery Silver $\rightarrow$ BigQuery Gold Data Product $\rightarrow$ Looker View / Explore $\rightarrow$ Looker Dashboard / Conversational Agent**), allowing Data Stewards and Data Engineers to trace exactly which Looker Explores, dashboards, and AI agents depend on each BigQuery table and column.[^kc-looker-core]

## Way 2: Standardized Business Glossaries & Unified Semantic Graph
* **Governed Domain Glossaries:** Data Stewards maintain governed **Business Glossaries** in Knowledge Catalog for Finance, Purchasing, Supply Chain, and Commerce terms (e.g., defining authoritative corporate formulas and acronyms for **PPV** [Purchase Price Variance], **OTIF** [On-Time In-Full], **DPO** [Days Payable Outstanding], **Contribution Margin**, **NRR**, and **AOV**).[^kc-intro]
* **Unifying LookML Semantics with Physical Metadata:** Curated business semantics—including dimensions, measures, descriptions, and synonyms—are authored directly in LookML and automatically synced up into Knowledge Catalog.[^kc-looker-core] This curated semantic layer is combined with physical and technical metadata automatically extracted from underlying BigQuery Gold tables (partition keys, `null_ratio`, `sample_values`, and Data Quality pass rates) to build a unified enterprise semantic graph. Conversational Analytics (**Option 1 OOTB** and **Option 2 CA API**) automatically resolve this context in the background during `chat` execution, while **Option 3 Custom Agents** query it on demand via MCP/`lookupContext`.[^kc-intro][^kc-looker-core]

## Way 3: Human-Configured Regional Context Sets (`concepts_*`, `query-templates_*`, `semantic-models_*`, `documents_*`)
Rather than being created entirely automatically, **[Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)** are human-configured, regional Knowledge Catalog **Entry Groups** (`EntryGroup.type = "context-set"`, URI: `projects/{project}/locations/{location}/entryGroups/{context_set_id}`) created in **Knowledge Studio** that act as IAM-governed, hermetic knowledge containers to ground AI agents.[^kc-context-sets]
* **AI Proposal + Human Steward Curation:** While background Knowledge Studio **Enrichment Tasks** and **Data Insights** automatically ingest physical schemas, map lineage, and use Gemini to draft initial metadata proposals (staged as reviewable change requests with `.jsonl` evaluation benchmark scores), Data Stewards actively configure, review, and approve these sets (`Manage requests`).[^kc-context-sets][^kc-knowledge-studio]
* **The Four Recommended Naming Conventions:** Assets inside a Context Set are organized into four standardized entry naming patterns:[^kc-context-sets]
  1. **Business Concepts (`concepts_<id>`)** (`entryType: generic`, aspects: `dataplex-types.global.glossary-term-aspect`, `contacts`): Standardized KPI definitions, business acronyms, and mathematical calculation formulas.
  2. **Verified Query Templates (`query-templates_<path>`)** (`entryType: query-template`, aspect: `dataplex-types.global.query-template`): Pre-validated, parameterized SQL queries (`@season`, `@start_date`, `@limit`) mapped to natural-language analytical intents (`intent`, `nlQuery`, `parameters`, `query`).
  3. **Semantic Models (`semantic-models_<id>`)** (`entryType: semantic-model`, `semantic-entity`, `semantic-metric`, aspect: `dataplex-types.global.semantic-model`): Formal relational models, primary/foreign key join cardinalities (`MANY_TO_ONE`, `ONE_TO_MANY`), dimensional hierarchies, and measures.
  4. **SOP Documents (`documents_<path>`)** (`entryType: document`, aspect: `dataplex-types.global.overview`, `Document`): Unstructured qualitative policies, business runbooks, compliance exclusions, and links to external wikis (Google Docs, Confluence, Notion, GitHub).

## Way 4: MCP & Context Retrieval for Custom & Autonomous Agents (`Knowledge Catalog MCP` + `Looker MCP`)
When a **Custom Conversational Analytics (`google-adk`, Option 3)** or Autonomous Agent receives a complex cross-domain question, it combines **Knowledge Catalog MCP** (`https://dataplex.googleapis.com/mcp`, built on the **Stateless MCP Core `2026-07-28`**) or the **`lookupContext` API** with the **Looker MCP Server** (`https://<LOOKER>/mcp`):[^kc-lookup-context][^kc-mcp-overview]
1. **Resolve Semantics & Trust Signals in Knowledge Catalog:** The agent queries Knowledge Catalog (`search_entries`, `lookup_entry` on the domain Context Set, or `lookup_context` with `context_budget`) to disambiguate acronyms, read SOP filter rules (`documents_*`), check Data Quality/freshness scores, and identify the certified Gold Data Product or Looker Explore.
2. **Execute Governed Calculation via Looker MCP or BigQuery:** Once grounded, the agent invokes the **Looker MCP Server** (`query` / `run_inline_query`) for curated LookML measures or executes a guardrail-verified BigQuery query against the certified Gold table.

---

# 4. How All 3 Conversational Analytics Options Consume Knowledge Catalog

| Option | Consumption Pattern | Integration Mechanism | Required IAM Roles |
| :--- | :--- | :--- | :--- |
| **Option 1: Conversational Analytics OOTB** | **Automatic 1P Background Grounding** | Looker OOTB and BigQuery Studio agents automatically ground on Knowledge Catalog Business Glossaries, Looker Core synced metadata, Data Insights, and pre-configured **Context Set** resource URIs in the background.[^kc-context-sets] | `roles/dataplex.catalogViewer`<br>`roles/looker.schemaViewer`<br>`roles/bigquery.dataViewer` |
| **Option 2: Conversational Analytics API (`CA API`)** | **Automatic Background Resolution by the `chat` / `queryData` Endpoint** | **Zero Knowledge Catalog API or MCP calls from your backend.** When your backend calls `DataChatService.chat` (or `queryData` with `context_set_id`), Google's managed CA API automatically resolves Knowledge Catalog table/column metadata, Data Insights, Business Glossaries, and Context Sets in the background under the caller's IAM identity.[^kc-context-sets] | `roles/dataplex.catalogViewer`<br>`roles/looker.schemaViewer`<br>`roles/bigquery.dataViewer` |
| **Option 3: Custom Conversational Analytics (`google-adk`)** | **Explicit Agentic Dual-MCP & `lookupContext` Calls** | 1. **Knowledge Catalog Remote MCP / `lookupContext` API:** Custom `google-adk` agents explicitly call `https://dataplex.googleapis.com/mcp` (`search_entries`, `lookup_context`, `lookup_entry`, `search_aspect_types`) + **Data Lineage MCP** (`https://datalineage.googleapis.com/mcp`).[^kc-mcp-overview][^kc-lookup-context]<br>2. **Looker MCP Server:** Executes governed queries on Looker Explores (`https://<LOOKER>/mcp`). | `roles/dataplex.catalogViewer`<br>`roles/looker.schemaViewer`<br>`roles/datalineage.viewer`<br>`roles/mcp.toolUser` |

---

# Related Knowledge Catalog Guides in This Bundle

* [Knowledge Studio, Context Graph & Context Sets (`type="context-set"`)](../knowledge_catalog/knowledge_studio_and_context_sets.md)
* [Autonomous Enrichment Tasks, Evaluation Sets & Self-Learning](../knowledge_catalog/enrichment_tasks_and_self_learning.md)
* [LookupContext API, Discovery Agent & Looker Core Metadata Sync](../knowledge_catalog/lookup_context_and_discovery_agent.md)
* [Knowledge Catalog MCP Servers, Data Lineage MCP & Antigravity CLI Testing](../knowledge_catalog/knowledge_catalog_mcp_and_lineage.md)
* [3-Option Decision Matrix](decision_matrix.md)

[^kc-intro]: Google Cloud Knowledge Catalog overview
[^kc-context-sets]: Context sets overview | Knowledge Catalog
[^kc-knowledge-studio]: Knowledge Studio overview | Knowledge Catalog
[^kc-looker-core]: Manage Looker (Google Cloud core) resources with Knowledge Catalog
[^kc-lookup-context]: Retrieve context for data assets (LookupContext API)
[^kc-mcp-overview]: About Model Context Protocol (MCP) in Knowledge Catalog
[^kc-data-products]: Data products overview | Knowledge Catalog
