---
type: Architecture
title: "Conversational Analytics on GCP: 3-Option Decision Matrix"
description: Architectural comparison and selection guide across OOTB agents, Conversational Analytics API, and Custom ADK/Agent Engine/MCP/A2A implementations.
tags: [architecture, decision-matrix, looker, bigquery, ca-api, adk, agent-engine, mcp, a2a, memory]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:20:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:20:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-overview
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview
    title: Build data agents and chat with your data | Conversational Analytics API
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-integration-patterns
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/integration-patterns
    title: Integration patterns for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-key-concepts
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/key-concepts
    title: Conversational Analytics API architecture and key concepts
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-state-mgmt
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/state-management
    title: State management for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Overview: The 3 Options of Conversational Analytics on Google Cloud

Google Cloud provides eleven official integration patterns for Conversational Analytics across **Looker**, **BigQuery** (tables, BigQuery Graph, and Apache Iceberg Lakehouse tables), **Looker Studio**, and **Operational Databases** (AlloyDB for PostgreSQL, GoogleSQL for Spanner, Cloud SQL for MySQL, and Cloud SQL for PostgreSQL).[^ca-overview][^ca-integration-patterns]

For enterprise architecture planning, these patterns group cleanly into **three distinct implementation options**:

| Option | Architecture & Description | When to Use | How Security (RLS / CLS) Is Handled |
| :--- | :--- | :--- | :--- |
| **1. Conversational Analytics OOTB** | Native conversational interface built directly into **Looker (Google Cloud Core)** and **BigQuery Studio** (also available in **Gemini Enterprise**). Users select a curated Spoke Explore or BigQuery dataset and ask questions in plain language.[^ca-integration-patterns] | Business users and analysts already working in Looker or BigQuery who need self-service natural language exploration and chart generation with **zero custom frontend or backend development**. | Inherits the logged-in user's **Looker session** (`Model Sets`, `access_grant`, `access_filter`) and passes the user's **OAuth 2.0 token** to BigQuery (`SESSION_USER()`) for BigQuery RLS/CLS. |
| **2. Conversational Analytics API (`CA API`)** | Managed Google Cloud API (`geminidataanalytics.googleapis.com`) and Native Looker 4.0 `ConversationalAnalytics` API that expose Google's conversational reasoning engine over Looker Explores, BigQuery tables, or operational databases via REST/gRPC (`templates/option-2-ca-api-backend` — **no `google-adk` or Firestore needed**).[^ca-overview] | Embedding conversational analytics into an existing **enterprise intranet portal, customer/supplier portal, or chat workspace** using Google's managed reasoning engine. | Stateless or stateful `DataAgent` configuration; the calling application passes the **user's OAuth 2.0 credentials** on each request so Looker and BigQuery enforce RLS/CLS per user. |
| **3. Custom Conversational Analytics (`google-adk`)** | Custom conversational agent built with **Google Agent Development Kit (`google-adk`)**, orchestrating custom prompts, Two-Tier Firestore Vector Memory / Vertex AI Memory Bank, and specialist tools—including **Google Cloud Knowledge Catalog MCP** and **Looker MCP Server** (`templates/option-3-custom-agent-backend`).[^ca-integration-patterns] | Complex conversational workflows requiring **custom multi-step reasoning, cross-tool orchestration, deterministic SQL guardrails, or bespoke UI integration**. | Propagates the **user's OAuth 2.0 identity** (or verified Looker user session) per request to the Looker MCP Server, Knowledge Catalog MCP, and BigQuery. |

# High-Level Comparison Across the 3 Options

| Architectural Dimension | Option 1: OOTB & Iframe Embed | Option 2: Direct Conversational Analytics API | Option 3: Custom Agent (ADK / Agent Engine / MCP / A2A) |
| :--- | :--- | :--- | :--- |
| **Primary Surfaces** | Looker UI, BigQuery Studio, or host web app with Looker iframe embed[^ca-integration-patterns] | Custom web apps, Slack/Teams/Google Chat bots, customer portals | Multi-agent enterprise copilots, IDE integrations, cross-domain workflows |
| **Supported Data Sources** | Looker Explores, BigQuery tables, Looker Studio | Looker (up to 5 Explores/agent), BigQuery (tables, Graph, Lakehouse), Looker Studio, AlloyDB, Spanner, Cloud SQL[^ca-overview] | All CA API sources + Unstructured RAG (Vertex AI Search), operational REST APIs, and external MCP servers |
| **Agent Governance** | Managed in Looker or BigQuery Agent Catalog | Cloud-level `DataAgent` resources governed by IAM (`roles/geminidataanalytics.*`)[^ca-key-concepts] | Hybrid: Governed (`DataAgentToolset` / A2A custom agent) or Schema-driven (`BigQueryToolset` / MCP)[^ca-integration-patterns] |
| **Knowledge Catalog Grounding** | Built-in 1P grounding (Business Glossaries, Data Insights, query relationships) | **Automatic Background Resolution** by the managed `chat` / `queryData` endpoint (plus `agent_context_reference.context_set_id` for DBs — **zero backend KC API or MCP calls needed**) | Dynamic `lookupContext` ADK tools + **Knowledge Catalog Remote MCP Server** (`https://dataplex.googleapis.com/mcp`) |
| **State & Memory Model** | Native UI thread persistence | API-managed stateful (`ConversationReference`) or app-managed stateless (`DataAgentContext`, `InlineContext`)[^ca-state-mgmt] | Independent **ADK Session State** (`Session`, `user:`, `app:`, `temp:`) + **Vertex AI Agent Engine Memory Bank** + CA API state[^ca-state-mgmt] |
| **Streaming Support** | Built-in UI streaming | Native gRPC/HTTP stream of `SystemMessage` chunks (`THOUGHT`, `PROGRESS`, `DataQuery`, `DataResult`, `ChartResult`, `FINAL_RESPONSE`) | Blocking in standard `BigQueryToolset`/`DataAgentToolset`; real-time streaming via **ADK Custom Streaming Sub-Agent** or **A2A `:stream`**[^ca-integration-patterns] |
| **Hosting Runtime** | Google-managed SaaS | Thin backend on **Cloud Run** or **Vertex AI Agent Engine** (`templates/option-2-ca-api-backend`) | **Vertex AI Agent Engine** or **Cloud Run** (`templates/option-3-custom-agent-backend`) |

# Complete 11-Pattern Reference Matrix

The following matrix maps all eleven official Google Cloud integration patterns to their complexity, governance, streaming behavior, and target option:[^ca-integration-patterns]

| Integration Pattern | Option | Complexity | Agent Governance | Access Control | Multi-Agent | Streaming | Portability |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Native UI & Looker Iframe Embed** | [Option 1](/option_1_ootb/looker_conversational_analytics.md) | Low | Managed in Looker / BQ | Looker / BQ IAM | No | Built-in | Looker / BQ only |
| **2. Looker API & SDKs (`ConversationalAnalytics`)** | [Option 2](/option_1_ootb/looker_conversational_analytics.md) | Medium | Managed in Looker | Looker only | No | Built-in | Looker only |
| **3. CA API with Looker Source** | [Option 2](/option_2_ca_api/ca_api_overview.md) | Varies | Managed through CA API | Looker + GCP IAM | Yes | Yes | Any Google Cloud surface |
| **4. Single-Agent (Direct CA API)** | [Option 2](/option_2_ca_api/ca_api_overview.md) | Medium | Managed through CA API | GCP IAM + Data Source | No | Yes | Any Google Cloud surface |
| **5. Custom Orchestrator (Function Calling)** | [Option 3](/option_3_custom_agent/custom_agent_architecture.md) | High | Managed through CA API | GCP IAM | Manual | Manual | Any Google Cloud surface |
| **6. ADK Schema-Driven (`BigQueryToolset`)** | [Option 3](/option_3_custom_agent/custom_agent_architecture.md) | Low | None (schema inference via `ask_data_insights`) | GCP IAM | Yes (ADK) | No (blocking, text-only) | ADK ecosystem |
| **7. ADK Governed (`DataAgentToolset`)** | [Option 3](/option_3_custom_agent/custom_agent_architecture.md) | Low | Managed through CA API (`ask_data_agent`) | GCP IAM | Yes (ADK) | No (blocking, text-only) | ADK ecosystem |
| **8. ADK Custom Streaming Sub-Agent** | [Option 3](/option_3_custom_agent/custom_agent_architecture.md) | High | Managed through CA API | GCP IAM | Yes (ADK) | Yes (custom `temp:` state) | ADK ecosystem |
| **9. Standalone MCP (`MCP Toolbox`)** | [Option 3](/option_3_custom_agent/mcp_and_looker_integration.md) | Medium | None (or wraps CA API `chat`) | GCP IAM | No | No | Any MCP client (IDEs, CLI) |
| **10. MCP within ADK (`ToolboxToolset` / `McpToolset`)** | [Option 3](/option_3_custom_agent/mcp_and_looker_integration.md) | Medium | None (or wraps CA API `chat`) | GCP IAM | Yes (ADK) | No | ADK and MCP clients |
| **11. A2A Protocol (`DataA2AServiceClient`)** | [Option 3](/option_3_custom_agent/a2a_multi_agent_orchestration.md) | High | Built-in (`bigquery-ca`, `looker-ca`) or Custom `DataAgent` | GCP IAM | Yes | Yes (`message:stream`) | Cross-platform A2A |

# Decision Flow & Graduation Path

1. **Step 1 — Prepare Semantic, Authored, and Knowledge Catalog Context (All Options):**
   Every pattern relies on well-structured metadata. Follow [Semantic Layer Readiness](/architecture/semantic_layer_readiness.md), [Google Cloud Knowledge Catalog: Active Context Graph](/architecture/knowledge_catalog_and_context_graph.md), [LookML Optimization Playbook](/option_1_ootb/lookml_optimization_playbook.md), and [BigQuery Metadata Playbook](/option_1_ootb/bigquery_metadata_playbook.md) first.
2. **Step 2 — Evaluate OOTB or Iframe Embed (Option 1):**
   If users only need standard chat over Looker or BigQuery without custom multi-agent tool chaining, deploy [Looker Conversational Analytics](/option_1_ootb/looker_conversational_analytics.md) (or its signed/private iframe embed) or [BigQuery Conversational Analytics](/option_1_ootb/bigquery_conversational_analytics.md).
3. **Step 3 — Embed via Direct Conversational Analytics API (Option 2):**
   When you need a custom UI, Vega-Lite chart rendering, operational database querying (`queryData`), or stateful/stateless API control without multi-agent routing, deploy [Option 2](/option_2_ca_api/ca_api_overview.md) using the `templates/option-2-ca-api-backend` repository.
4. **Step 4 — Scale to Multi-Agent Orchestration (Option 3):**
   When combining structured data with unstructured RAG, action tools, cross-session [Agent Engine Memory Bank](/memory/agent_engine_memory_bank.md), [MCP](/option_3_custom_agent/mcp_and_looker_integration.md), [A2A](/option_3_custom_agent/a2a_multi_agent_orchestration.md), or [Deterministic Guardrails and Attestation](/option_3_custom_agent/deterministic_guardrails_and_attestation.md), deploy [Option 3](/option_3_custom_agent/custom_agent_architecture.md) on [Vertex AI Agent Engine](/option_3_custom_agent/vertex_ai_agent_engine_deployment.md) or [Cloud Run](/option_3_custom_agent/cloud_run_custom_deployment.md) using the `templates/option-3-custom-agent-backend` repository.

[^ca-overview]: Build data agents and chat with your data | Conversational Analytics API
[^ca-integration-patterns]: Integration patterns for data agents
[^ca-key-concepts]: Conversational Analytics API architecture and key concepts
[^ca-state-mgmt]: State management for data agents
