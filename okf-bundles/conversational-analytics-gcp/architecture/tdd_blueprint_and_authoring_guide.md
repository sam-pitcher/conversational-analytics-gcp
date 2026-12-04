---
type: Playbook
title: "Conversational Analytics Technical Design Document (TDD) Blueprint & Option Comparison Guide"
description: "Complete Google Cloud Enterprise Technical Design Document (TDD) blueprint showing the exact architectural differences when authoring a TDD for Option 1 (OOTB), Option 2 (Direct CA API Backend — no ADK/Firestore), and Option 3 (Custom ADK Multi-Agent Platform with Dual-MCP & Firestore Vector Memory)."
tags: [tdd, technical-design-document, architecture, option-1, option-2, option-3, 3-project-model, dual-mcp, firestore-vector-memory, agentops]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-28T11:00:00Z }
verified: { by: human:architecture-board, at: 2026-10-28T11:00:00Z }
stale_after: 2027-04-28T00:00:00Z
sources:
  - id: ca-overview
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview
    title: Conversational Analytics API overview
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: kc-lookup-context
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/lookup-context
    title: Retrieve active context with Knowledge Catalog lookupContext
    author: google-cloud-docs/1.0
    last_modified: 2026-10-22T00:00:00Z
---

# Conversational Analytics Technical Design Document (TDD) Blueprint & Option Comparison Guide

A Technical Design Document (TDD) for Conversational Analytics on Google Cloud **must be tailored to the selected implementation option**. Authoring a single generic TDD causes severe architectural confusion—for example, introducing `google-adk` or Firestore vector databases into a **Option 2 (CA API)** deployment where Google Cloud already manages the agent loop and conversation state natively.

Use this blueprint alongside the executable [Author a Conversational Analytics TDD (`write-ca-tdd`)](../references/skills/write-ca-tdd.md) skill to produce a rigorous, option-accurate TDD.

---

## 1. Master Comparison Matrix: How TDD Chapters Differ Across Option 1, Option 2, and Option 3

Before writing a single section of a TDD, align every chapter with the target option:

| TDD Dimension | **Option 1: Out-of-the-Box (OOTB) Agents** | **Option 2: Direct CA API Backend** (`templates/option-2-ca-api-backend`) | **Option 3: Custom Multi-Agent Platform (CADP)** (`templates/option-3-custom-agent-backend`) |
| :--- | :--- | :--- | :--- |
| **Primary Goal of the TDD** | **Data & Semantic Readiness TDD**: Preparing LookML Explores, BigQuery tables, Knowledge Catalog enrichment, and IAM for native GCP/Looker consoles. | **Stateless API Gateway TDD**: Embedding Google Cloud CA API (`geminidataanalytics`) and/or Native Looker 4.0 CA API into a custom UI with **no `google-adk` and no Firestore**. | **Full Custom Agent Platform TDD**: Multi-agent orchestration (`google-adk`), **Dual-MCP (`Looker MCP` + `Knowledge Catalog MCP`)**, custom SQL/Python tools, and Two-Tier Firestore Vector Memory. |
| **Compute & Runtime** | **100% Google-Managed SaaS UI** (Looker Conversational Analytics UI & BigQuery Studio UI). Zero custom backend code. | **Lightweight FastAPI Proxy on Cloud Run** (`app/main.py`, `app/ca_service.py`, `app/looker_native_ca.py`). No ADK `Runner` loop. | **Stateful ADK Runtime on Cloud Run or Vertex AI Agent Engine** (`app/agents/root_agent.py`, `specialist_agents.py`) across a **3-Project GCP Topology**. |
| **Agent Orchestration & Tooling** | Managed internally by Google Cloud Data Agents. Configured via UI instructions and Golden Queries. | **Managed by the CA API Engine**: `DataChatServiceClient.chat()` or Looker `/api/4.0/conversational_analytics/chat` handles NL2SQL, Looker queries, Python code execution, and charting natively. | **Hierarchical ADK Multi-Agent Topology**:<br>- `root_agent` (Orchestrator + Memory Tools)<br>- `looker_agent` (**Looker MCP** + `looker-mcp-analyst` skill)<br>- `query_agent` (**Knowledge Catalog MCP** + BigQuery `run_sql_query` + `sql-analyst` skill)<br>- `visualization_agent` (**Apache ECharts** & **Vega-Lite**). |
| **Conversation Memory & State** | Managed automatically inside the Looker or BigQuery Studio console. | **100% Native CA API State (`ConversationReference`)**: Stored by Google Cloud (`projects/*/locations/global/conversations/*`) or Looker (`/api/4.0/conversations/*`). **Zero Firestore or external session DB.** | **Two-Tier Firestore Native + KNN Vector Memory (or Vertex AI Memory Bank)**:<br>- **Short-Term**: `FirestoreSessionService` (`adk_sessions`)<br>- **Long-Term**: `users/{user_id}/memories` with 768-dim `text-embedding-005` Cosine KNN (`GLOBAL` vs `AGENT_SPECIFIC`). |
| **Knowledge Catalog & Looker Integration** | - **Looker**: LookML field descriptions, synonyms, `fields` scoping, Aggregate Awareness.<br>- **BigQuery**: Knowledge Catalog Automated Enrichment, Data Insights, Knowledge Studio Context Sets. | **Automatic Background Resolution by CA API**: Google's managed `chat` and `queryData` endpoints automatically resolve Knowledge Catalog metadata, BigQuery Data Insights, Business Glossaries, and Context Sets (`agent_context_reference.context_set_id` for DBs) in the background under the caller's IAM identity. **Zero Knowledge Catalog API or MCP calls from the backend.** | **On-Demand Dual-MCP & Tool Discovery**:<br>- **Knowledge Catalog MCP** (`https://dataplex.googleapis.com/mcp`): `search_entries` across `system=BIGQUERY` and `system=Looker`, plus `lookup_context`.<br>- **Looker MCP** (`https://<LOOKER>/mcp`): 3-tier `tool_filter` (`get_models` $\rightarrow$ `get_explores` $\rightarrow$ `query`).<br>- Two-Tier Glossary **`[SQL MAPPING RULE]`** parser. |
| **Visualization & Frontend Contract** | Native Looker Visualizations & BigQuery Studio Charts in console. | **SSE Stream Relay (`POST /v1/chat/stream`)**: Emits native CA API events (`thought`, `sql_query`, `looker_query`, `data_result`, `chart_spec` **Vega-Lite v5 JSON**, `final_response`). | **Multi-Agent SSE Stream (`POST /v1/chat/stream`)**: Emits sub-agent delegations, MCP tool calls, Looker `query_url`/`generate_embed_url` links, and **Apache ECharts** (`generate_echarts_config`) + **Vega-Lite** specs. |
| **Observability & Telemetry** | **Warehouse & Instance Audit Only**:<br>- BigQuery `INFORMATION_SCHEMA.JOBS_BY_PROJECT`<br>- Looker `system__activity` (`history.source = 'conversational_analytics'`). | **API Tracing + LookML Gap Loop**:<br>- **Dual-Export OpenTelemetry Cloud Trace (`init_tracing`)**<br>- Structured JSON Cloud Logging<br>- **LookML Gap Logger (`gap_logger.py`)** to BigQuery<br>- Warehouse `INFORMATION_SCHEMA` & Looker `system__activity`. | **Full 4-Pillar AgentOps Lifecycle**:<br>1. Golden `.evalset.json` + `sync_evals_to_bigquery.py` (`dim_metric_runs`)<br>2. Dual-Export OpenTelemetry `CloudTraceSpanExporter`<br>3. `BigQueryAgentAnalyticsPlugin` + 22 Views + Cross-Project Authorized Views<br>4. `LoggingPlugin` + LookML Gap Logger. |
| **Security & Guardrails** | IAM roles, BigQuery RLS/CLS, Looker `access_filter` / `access_grant`. | - Per-User OAuth Passthrough (`X-User-Token` / `X-Looker-Token`)<br>- **Google Cloud Model Armor** prompt/response screening<br>- Token-bucket Rate Limiting + `TTLCache`. | All of Option 2 **plus**:<br>- **3-Layer Deterministic SQL Guardrails** (`sqlglot` AST check, 10 GB dry-run gate, 45s timeout, OKF Attested Computations)<br>- **Zero-Trust Dataset Silo Guardrail (`_is_permitted`)**<br>- **3-Tier Looker MCP `tool_filter`**. |

---

## 2. Track A: Option 1 (OOTB Conversational Analytics) TDD Blueprint

When writing a TDD for **Option 1 (OOTB Looker or BigQuery Conversational Analytics)**, there is **no custom backend repository to deploy**. The TDD focuses 100% on **Semantic Layer Engineering, Knowledge Catalog Enrichment, Access Governance, and Cost/Performance Auditing**:

1. **Chapter 1: Executive Summary & OOTB Persona Mapping** (Self-service business users in Looker UI vs. Data Analysts in BigQuery Studio).
2. **Chapter 2: Platform Enablement & IAM Architecture** (`geminidataanalytics.googleapis.com`, `dataplex.googleapis.com`, `roles/geminidataanalytics.dataAgentUser`, `roles/dataplex.catalogViewer`).
3. **Chapter 3: Looker Semantic Layer Readiness (LookML Rubric)**:
   - Curated Explores (`hidden: yes` on legacy fields, explicit `description` and `tags`/`synonyms` on every dimension/measure, mandatory `always_filter` / `sql_always_where` partition pruning, and `aggregate_table` rollups).
4. **Chapter 4: BigQuery & Knowledge Catalog Readiness**:
   - Running **BigQuery Data Insights** & **Knowledge Catalog Automated Description Generation** (with human steward acceptance), publishing **Two-Tier Business Glossaries**, and grouping certified tables/glossaries into **Knowledge Studio Context Sets** (`EntryGroup.type = "context-set"`).
5. **Chapter 5: Agent Authoring & Golden Verified Queries**:
   - Authoring structured YAML `system_instruction` prompts and curating 10–25 `golden_queries` per Domain Agent.
6. **Chapter 6: Data Security (RLS, CLS & Looker Access Filters)**:
   - How OOTB agents automatically inherit the logged-in user's BigQuery Row-Level Security / Policy Tags and Looker `access_filter` / `access_grant` rules.
7. **Chapter 7: FinOps, Quota Management & Telemetry Auditing**:
   - Auditing cost and latency via [BigQuery CA Cost & Job Audit (`bq_ca_cost_and_job_audit`)](../computations/bq_ca_cost_and_job_audit.md) and [Looker CA Query Telemetry (`looker_ca_query_telemetry`)](../computations/looker_ca_query_telemetry.md).

---

## 3. Track B: Option 2 (Direct Conversational Analytics API Backend) TDD Blueprint

> **Reference Implementation:** `templates/option-2-ca-api-backend/` (and its companion `templates/option-2-ca-api-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md`).

> **Critical Architectural Rule for Option 2 TDDs:**
> **Do NOT include `google-adk`, `FirestoreSessionService`, Firestore vector subcollections, `BigQueryAgentAnalyticsPlugin`, or custom Knowledge Catalog API/MCP calls in an Option 2 TDD.** In Option 2, the Conversational Analytics API (`geminidataanalytics` or Looker 4.0 `ConversationalAnalytics`) **is** the agent engine: it natively persists multi-turn conversation history via `ConversationReference` and automatically resolves Knowledge Catalog metadata, Data Insights, Business Glossaries, and Context Sets in the background during `chat` execution.

### The 8-Chapter Option 2 TDD Structure

| Chapter | Title | Option 2 Specific Architecture (`templates/option-2-ca-api-backend`) |
| :--- | :--- | :--- |
| **Chapter 1** | **Executive Summary & Dual-Engine Selection** | Choosing between **Engine 1: Google Cloud CA API** (`geminidataanalytics.googleapis.com` for BigQuery, Looker, AlloyDB, Cloud SQL, Spanner) and **Engine 2: Native Looker 4.0 CA API** (`/api/4.0/conversational_analytics/chat` for Looker-first embeds). |
| **Chapter 2** | **Stateless FastAPI Architecture & SSE Streaming** | Cloud Run FastAPI service (`app/main.py`) exposing `POST /v1/chat/stream`, `POST /v1/agents/sync`, and `POST /v1/conversations`. No ADK runner loop and no custom Knowledge Catalog API calls. |
| **Chapter 3** | **Frontend SSE Contract & Native Vega-Lite Rendering** | Real-time Server-Sent Events (`thought`, `sql_query`, `looker_query`, `data_result`, `chart_spec` containing **Vega-Lite v5 JSON** generated natively by the CA API, and `final_response`). |
| **Chapter 4** | **Data Agent Context Modes (`Published` vs. `Inline`) & Background Knowledge Catalog Resolution** | Declarative `DataAgent` provisioning (`app/agent_manager.py`) and how Google's managed `chat` / `queryData` endpoints automatically resolve Knowledge Catalog metadata, BigQuery Data Insights, Business Glossaries, and Context Sets (`agent_context_reference.context_set_id` for DBs) in the background under the caller's IAM identity—with **zero custom Knowledge Catalog API or MCP calls from the backend**. |
| **Chapter 5** | **Native CA API Conversation Memory (`ConversationReference`)** | Explaining how `app/memory.py` creates and references persistent conversations directly in `DataChatServiceClient` (`projects/{project}/locations/global/conversations/{id}`, retained 365 days of inactivity), how `app/looker_native_ca.py` persists Looker 4.0 turns via `POST /api/4.0/conversations/{id}/messages` (`LOOKER_AUTO_PERSIST_MESSAGES=true`) after each streaming `/conversational_analytics/chat` turn, vs. Stateless mode (`ClientManagedContext`). **Zero Firestore required.** |
| **Chapter 6** | **Security, Per-User OAuth Passthrough & Model Armor** | Forwarding `X-User-Token` (GCP OAuth Bearer token) or `X-Looker-Token` (Looker OAuth token) so BigQuery RLS/CLS and Looker `access_filter` rules apply per user; screening prompts/responses via **Google Cloud Model Armor** (`app/security/model_armor.py`); token-bucket rate limiting (`app/core/middleware.py`). |
| **Chapter 7** | **Observability: Dual-Export Cloud Trace & LookML Gap Logger** | Dual-Export OpenTelemetry `init_tracing()` (`app/core/telemetry.py` exporting spans to local team & central governance projects), `CloudLoggingJsonFormatter` (`app/core/logging.py`), **LookML Semantic Gap Logger** (`app/gap_logger.py` streaming unanswered questions to BigQuery), and warehouse `INFORMATION_SCHEMA` / Looker `system__activity` SQL audits. |
| **Chapter 8** | **Terraform IaC, Cloud Run Deployment & CI/CD** | Provisioning Cloud Run (`min_instances=1`, `--no-cpu-throttling`), Secret Manager, and IAM (`roles/geminidataanalytics.dataAgentStatelessUser`, `roles/dataplex.catalogViewer`) via `infra/terraform/main.tf` and `cloudbuild.yaml`. |

---

## 4. Track C: Option 3 (Custom ADK Multi-Agent Platform / CADP) TDD Blueprint

> **Reference Implementation:** `templates/option-3-custom-agent-backend/` (and its companion `templates/option-3-custom-agent-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md`).

When requirements exceed a single managed CA API agent—requiring **multi-agent specialist delegation**, **Dual-MCP (`Looker MCP` + `Knowledge Catalog MCP`)**, **deterministic pre-execution AST/dry-run guardrails**, **custom Apache ECharts**, or **cross-session semantic user memory**—author the full **10-Chapter Option 3 CADP TDD**:

### The 10-Chapter Option 3 TDD Structure

| Chapter | Title | Option 3 Specific Architecture (`templates/option-3-custom-agent-backend`) |
| :--- | :--- | :--- |
| **Chapter 1** | **Executive Summary & Business Value** | Why Option 3 (Custom ADK Multi-Agent Platform) was selected over Option 1/2, target personas, and latency/accuracy SLAs. |
| **Chapter 2** | **High-Level System Architecture & 3-Project Topology** | Separation of duties across **Project #1 (`bq_data_project_id`)**, **Project #2 (`bq_execution_project_id`)**, and **Project #3 (`project_id`)**, plus concurrent request isolation via `ContextVar` (`current_user_id`, `bq_user_token`, `looker_user_token`). |
| **Chapter 3** | **User Experience & Frontend Streaming Contract** | Canonical `POST /chat` and `POST /v1/chat/stream` SSE payloads (`thought`, `tool_call`, `tool_response`, `chart_result` with **Apache ECharts** / **Vega-Lite**, Looker `query_url`/`generate_embed_url` links, `final_response`). |
| **Chapter 4** | **Multi-Agent Topology, Dual-MCP Integration & Domain Skills** | - `root_agent`: Orchestrator & Two-Tier Memory Manager (`save_memory_tool`, `search_memory_tool`)<br>- `looker_agent`: **Looker MCP** (`https://<LOOKER>/mcp` or `--prebuilt=looker` sidecar with 3-tier `tool_filter`) + `skills/looker-mcp-analyst/SKILL.md`<br>- `query_agent`: **Knowledge Catalog MCP** (`https://dataplex.googleapis.com/mcp` or `--prebuilt=dataplex` sidecar) + BigQuery `run_sql_query` + `skills/knowledge-catalog-mcp/SKILL.md` & `skills/sql-analyst/SKILL.md`<br>- `visualization_agent`: `generate_echarts_config` & `create_chart` + `skills/graph-generator/SKILL.md`. |
| **Chapter 5** | **Data & Analytics Execution Layer & Deterministic Guardrails** | BigQuery slot reservation routing (`bq_execution_project_id`), 3-layer deterministic SQL guardrails (`sqlglot` AST read-only check, 10 GB dry-run byte cap, 45s timeout, OKF Attested Computations `app/guardrails/attestation.py`), and Looker Explore Aggregate Awareness. |
| **Chapter 6** | **Semantic Layer, Dataset Silo Guardrail & Two-Tier Business Glossary** | Cross-platform Knowledge Catalog discovery (`system=BIGQUERY` and `system=Looker`), 3-tier Knowledge Studio Context Sets, Zero-Trust Dataset Silo Guardrail (`_is_permitted`), and Two-Tier Federated Business Glossaries with `[SQL MAPPING RULE]` blocks. |
| **Chapter 7** | **Two-Tier Memory Architecture (Firestore KNN Vector & Vertex Memory Bank)** | Short-term `FirestoreSessionService` (`adk_sessions`) + Long-term tenant-isolated KNN Vector subcollections (`users/{user_id}/memories` with `text-embedding-005` 768-dim Cosine search and `GLOBAL` vs `AGENT_SPECIFIC` scopes) or Vertex AI Agent Engine Memory Bank. |
| **Chapter 8** | **AgentOps 4-Pillar Lifecycle (Evals, Dual-Export Traces, BQ Analytics & Logs)** | 1. Golden `.evalset.json` suites synced via `sync_evals_to_bigquery.py` to `adk_logs.dim_metric_runs`/`dim_metric_items`<br>2. Dual-Export OpenTelemetry `CloudTraceSpanExporter`<br>3. `BigQueryAgentAnalyticsPlugin` + 22 Virtual Views + Cross-Project Authorized Views<br>4. `LoggingPlugin` + `CloudLoggingJsonFormatter`. |
| **Chapter 9** | **Security, IAM & Pluggable Authentication** | Pluggable `BQ_AUTH_MODE` (`USER_DELEGATION` OAuth Bearer passthrough via `bq_user_token` and `looker_user_token` vs `SERVICE_ACCOUNT`), 3-tier Looker MCP `tool_filter` (blocking LookML deletion tools), Google Cloud IAP, and Model Armor. |
| **Chapter 10** | **CI/CD, Terraform IaC & "Clone-Configure-Deploy" Onboarding** | Declarative `config/agent_config.yaml` onboarding workflow, Cloud Build pipelines, and Terraform provisioning (`infra/terraform/main.tf`). |

---

## Related Documents

- [Author a Conversational Analytics TDD (`write-ca-tdd`)](../references/skills/write-ca-tdd.md)
- [Conversational Analytics on GCP: 3-Option Decision Matrix](decision_matrix.md)
- [Vertical Integration: Looker MCP, Knowledge Catalog MCP & MCP Toolbox](../option_3_custom_agent/mcp_and_looker_integration.md)
- [Local Development vs. Production Deployment Across All 3 Options](local_dev_vs_production_deployment.md)
