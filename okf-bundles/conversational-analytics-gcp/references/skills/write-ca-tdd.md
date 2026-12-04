---
type: Playbook
title: "Author a Conversational Analytics Technical Design Document (write-ca-tdd)"
description: "Executable skill for AI coding agents and solutions architects to generate a option-specific Google Cloud Enterprise Technical Design Document (TDD) for Track A (Option 1 OOTB), Track B (Option 2 Pure CA API Backend without ADK/Firestore), or Track C (Option 3 Custom ADK Multi-Agent & Dual-MCP Platform)."
tags: [skill, tdd, technical-design-document, authoring, option-1, option-2, option-3]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-28T11:02:00Z }
verified: { by: human:architecture-board, at: 2026-10-28T11:02:00Z }
stale_after: 2027-04-28T00:00:00Z
sources:
  - id: ca-overview
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview
    title: Conversational Analytics API overview
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Author a Conversational Analytics Technical Design Document (`write-ca-tdd`)

Use this skill whenever a user asks you to write, generate, or customize a **Technical Design Document (TDD)** for a Conversational Analytics implementation on Google Cloud.

> **Golden Rule of TDD Authoring:**
> Never use a single generic template for all three options. You **must** first select **Track A (Option 1 OOTB)**, **Track B (Option 2 Direct CA API Backend)**, or **Track C (Option 3 Custom ADK Multi-Agent Platform)** from [Conversational Analytics TDD Blueprint & Option Comparison Guide](../../architecture/tdd_blueprint_and_authoring_guide.md) so that the TDD matches the exact runtime, memory model, and tooling of that option.

---

## Step 1: Select the Option Track & Enforce Architectural Guardrails

Identify which of the 3 options the user is designing for:

### Track A — Option 1 (Out-of-the-Box Conversational Analytics in Looker or BigQuery Studio)
* **Use when:** Users interact directly inside the Looker UI or BigQuery Studio Console with zero custom backend code.
* **What to include:** LookML semantic layer hygiene (descriptions, synonyms, `always_filter` partition pruning, `aggregate_table` rollups), BigQuery Data Insights & Knowledge Catalog Automated Enrichment, Knowledge Studio Context Sets, `golden_queries`, RLS/CLS/access_filters, and `INFORMATION_SCHEMA` / `system__activity` FinOps auditing.
* **What to EXCLUDE:** Custom FastAPI servers, Cloud Run services, `google-adk`, MCP servers, or Firestore.

### Track B — Option 2 (Direct Conversational Analytics API Backend — `templates/option-2-ca-api-backend`)
* **Use when:** Embedding the managed **Google Cloud CA API (`geminidataanalytics`)** and/or **Native Looker 4.0 CA API (`/api/4.0/conversational_analytics/chat`)** into a custom web app, portal, Slack, or Teams bot via a lightweight FastAPI proxy.
* **What to include:**
  - Stateless FastAPI SSE proxy (`POST /v1/chat/stream`, `POST /v1/agents`, `POST /v1/conversations`, `POST /v1/db/query-data`, `/v1/looker-native/*`)
  - Dual-Engine support (`DataChatServiceAsyncClient` + Looker 4.0 `ConversationalAnalytics`)
  - **100% Native CA API Conversation Memory (`ConversationReference`)** managed by Google Cloud (`projects/*/locations/global/conversations/*`) or Looker 4.0 (`/api/4.0/conversations/*`, persisting user + system messages via `POST /api/4.0/conversations/{id}/messages` after each streaming `POST /api/4.0/conversational_analytics/chat` turn) — **zero Firestore needed**
  - **Automatic Background Knowledge Catalog Resolution** by the managed `chat` / `queryData` endpoint (reads Knowledge Catalog metadata, BigQuery Data Insights, Business Glossaries, and Context Sets automatically — **zero Knowledge Catalog API or MCP calls from the backend**)
  - Native **Vega-Lite v5** chart streaming from the CA API
  - Per-user OAuth passthrough (`Authorization: Bearer` / `X-Looker-Token`), **Google Cloud Model Armor**, Dual-Export OpenTelemetry Cloud Trace (`init_tracing`), and **LookML Gap Logger** (`app/bq_logger.py`).
* **What to STRICTLY EXCLUDE:** **Do NOT include `google-adk`, `LlmAgent`, `FirestoreSessionService`, Firestore vector subcollections (`users/{uid}/memories`), `BigQueryAgentAnalyticsPlugin`, or custom Knowledge Catalog API (`lookupContext`) / MCP calls in an Option 2 TDD.**

### Track C — Option 3 (Custom ADK Multi-Agent Platform / CADP — `templates/option-3-custom-agent-backend`)
* **Use when:** Building a custom multi-agent system requiring specialist agent routing, **Dual-MCP (`Looker MCP` + `Knowledge Catalog MCP`)**, deterministic SQL AST/dry-run guardrails, Apache ECharts, and cross-session semantic user memory.
* **What to include:**
  - 3-Project GCP Separation of Duties (`bq_data_project_id`, `bq_execution_project_id`, `project_id`)
  - Hierarchical ADK Multi-Agent Topology (`root_agent`, `looker_agent`, `query_agent`, `visualization_agent`)
  - **Dual-MCP Integration**: **Looker MCP** (`https://<LOOKER>/mcp` or `--prebuilt=looker` sidecar with 3-tier `tool_filter`) + **Knowledge Catalog MCP** (`https://dataplex.googleapis.com/mcp` or `--prebuilt=dataplex` sidecar)
  - Zero-Trust Dataset Silo Guardrail (`_is_permitted`), 3-Layer SQL Guardrails (`sqlglot` AST, 10 GB dry-run cap, 45s timeout, OKF Attested Computations), and Two-Tier Business Glossary `[SQL MAPPING RULE]` blocks
  - **Two-Tier Firestore Native Memory** (`FirestoreSessionService` `adk_sessions` + 768-dim `text-embedding-005` Cosine KNN `users/{user_id}/memories` with `GLOBAL` vs `AGENT_SPECIFIC` scopes) or Vertex AI Agent Engine Memory Bank
  - **4-Pillar AgentOps Lifecycle** (`.evalset.json` + `sync_evals_to_bigquery.py`, Dual-Export Cloud Trace, `BigQueryAgentAnalyticsPlugin` + 22 Views + Cross-Project Authorized Views, `LoggingPlugin`).

---

## Step 2: Generate the Track-Specific Markdown TDD

### Template for Track B — Option 2 (Direct CA API Backend TDD)
> Reference implementation & full vanilla TDD: `templates/option-2-ca-api-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md`

```markdown
# Technical Design Document: [Project Name] — Conversational Analytics API Backend (Option 2)

## 1. Executive Summary & Dual-Engine Architecture
- 1.1 Why Option 2 (Direct CA API Backend — Zero `google-adk`, Zero Firestore, Zero Backend KC Calls)
- 1.2 Engine 1: Google Cloud Conversational Analytics API (`geminidataanalytics.googleapis.com`)
- 1.3 Engine 2: Native Looker 4.0 Conversational Analytics API (`/api/4.0/conversational_analytics/chat`)

## 2. Stateless FastAPI Proxy & Request Lifecycle
- 2.1 High-Level Component Architecture (Mermaid Diagram)
- 2.2 API Surface (`/v1/chat/stream`, `/v1/agents`, `/v1/conversations`, `/v1/db/query-data`, `/v1/looker-native/*`)
- 2.3 Request-Scoped Identity & OAuth Passthrough (`Authorization: Bearer` & `X-Looker-Token`)

## 3. Real-Time SSE Streaming Contract & Native Vega-Lite Charts
- 3.1 Normalized SSE Event Stream (`thought`, `generated_sql`, `data_query`, `data_result`, `chart_result`, `final_response`)
- 3.2 Rendering Native Vega-Lite v5 Specifications & Looker Drill Links

## 4. Data Agent Context Modes & Automatic Background Knowledge Catalog Resolution
- 4.1 Published Context (`DataAgentContext`) vs. Inline Context (`InlineContext`)
- 4.2 Automatic Background Knowledge Catalog Resolution by the Managed `chat` / `queryData` Endpoint (Zero Backend API/MCP Calls)
- 4.3 Knowledge Studio Context Sets (`agent_context_reference.context_set_id`) & Business Glossaries
- 4.4 High-Concurrency `TTLCache` Agent Metadata Caching (`app/core/cache.py`)

## 5. Native CA API Conversation Memory (`ConversationReference` — Zero Firestore)
- 5.1 Stateful Cloud-Managed Mode (`projects/*/locations/global/conversations/*` — Zero Firestore Needed)
- 5.2 Native Looker 4.0 Conversation Persistence (`/api/4.0/conversations/*`)
- 5.3 Stateless Client-Managed Mode (`DataAgentContext` / `InlineContext`) & 365-Day Retention Policy

## 6. Security, Per-User RLS/CLS Enforcement & Model Armor
- 6.1 End-User OAuth Token Propagation for BigQuery RLS/CLS & Looker `access_filter` (`app/auth.py`)
- 6.2 Prompt Injection & Sensitive Data Screening via Google Cloud Model Armor (`app/security/middleware.py`)
- 6.3 Sliding-Window Rate Limiting & CORS (`app/security/middleware.py`)

## 7. Observability: Dual-Export Cloud Trace & LookML Semantic Gap Loop
- 7.1 Dual-Export OpenTelemetry Distributed Tracing (`init_tracing` in `app/observability/telemetry.py`)
- 7.2 Trace-Correlated Structured JSON Logging (`CloudLoggingJsonFormatter` & `GET /metrics`)
- 7.3 Automated LookML & Semantic Gap Logger (`app/bq_logger.py` -> BigQuery)
- 7.4 Warehouse & Instance FinOps Auditing (`INFORMATION_SCHEMA.JOBS_BY_PROJECT` & Looker `system__activity`)

## 8. Terraform IaC, Cloud Run Deployment & CI/CD
- 8.1 Production Repository Structure (`templates/option-2-ca-api-backend`)
- 8.2 Cloud Run Sizing (`min_instances=1`, `--no-cpu-throttling`) & Least-Privilege IAM
- 8.3 Cloud Build & Terraform Deployment Runbook
```

---

### Template for Track C — Option 3 (Custom ADK Multi-Agent & Dual-MCP Platform TDD)
> Reference implementation & full vanilla TDD: `templates/option-3-custom-agent-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md`

```markdown
# Technical Design Document: [Project Name] — Custom Multi-Agent Analytics Platform (Option 3)

## 1. Executive Summary & Architectural Decision
- 1.1 Business Objectives, Target Personas & Why Option 3 (CADP)
- 1.2 Non-Functional Requirements (Latency SLAs, Cost Caps, Compliance)

## 2. High-Level System Architecture & 3-Project Topology
- 2.1 End-to-End Component Architecture (Mermaid Diagram)
- 2.2 Concurrent Request Isolation (`ContextVar`: `current_user_id`, `bq_user_token`, `looker_user_token`)
- 2.3 Three-Project Separation of Duties (`bq_data_project_id`, `bq_execution_project_id`, `project_id`)

## 3. User Experience & Frontend Integration Contract
- 3.1 Canonical `POST /chat` & `POST /v1/chat/stream` SSE Event Schema
- 3.2 Reasoning Transparency (`thought`, `tool_call`, `tool_response`)
- 3.3 Interactive Chart Rendering (Apache ECharts & Vega-Lite + Looker `query_url` / `generate_embed_url`)

## 4. Multi-Agent Topology, Dual-MCP Integration & Domain Skills
- 4.1 Orchestrator (`root_agent`) & Specialist Sub-Agents (`looker_agent`, `query_agent`, `visualization_agent`)
- 4.2 Dual-MCP Architecture: Looker MCP (`https://<LOOKER>/mcp` or Sidecar) + Knowledge Catalog MCP (`https://dataplex.googleapis.com/mcp` or Sidecar)
- 4.3 3-Tier Looker MCP `tool_filter` Policy (`LOOKER_ANALYTICS_MCP_TOOLS`, `LOOKER_CONTENT_MCP_TOOLS`, `LOOKER_DIAGNOSTICS_MCP_TOOLS`)
- 4.4 Domain Skills (`looker-mcp-analyst`, `knowledge-catalog-mcp`, `sql-analyst`, `graph-generator`)

## 5. Data & Analytics Execution Layer & Deterministic Guardrails
- 5.1 BigQuery Slot Reservation Routing (`bq_execution_project_id`)
- 5.2 3-Layer Deterministic Execution Guardrails (`sqlglot` Read-Only AST, 10 GB Dry-Run Cap, 45s Timeout, OKF Attested Computations)

## 6. Semantic Layer, Dataset Silo Guardrail & Two-Tier Business Glossary
- 6.1 Cross-Platform Discovery Across BigQuery (`system=BIGQUERY`) & Looker (`system=Looker`)
- 6.2 Zero-Trust Dataset Silo Guardrail (`_is_permitted(resource_name)`)
- 6.3 Two-Tier Federated Business Glossary & `[SQL MAPPING RULE]` Specification

## 7. Two-Tier Memory Architecture (Firestore KNN Vector & Vertex AI Memory Bank)
- 7.1 Short-Term Session Persistence (`FirestoreSessionService` / `adk_sessions`)
- 7.2 Long-Term Semantic KNN Vector Memory (`users/{user_id}/memories`, `text-embedding-005` 768-dim Cosine Search)
- 7.3 Two-Tier Memory Scope (`GLOBAL` vs. `AGENT_SPECIFIC`) & Terraform Vector Index Provisioning

## 8. AgentOps 4-Pillar Lifecycle (Evaluation, Traces, Observability & Logging)
- 8.1 Pillar 1 — Automated Evaluation Suites (`.evalset.json`, `sync_evals_to_bigquery.py`, Cloud Run Eval Job)
- 8.2 Pillar 2 — Dual-Export OpenTelemetry Distributed Tracing (`CloudTraceSpanExporter`)
- 8.3 Pillar 3 — BigQuery Production Telemetry (`BigQueryAgentAnalyticsPlugin`, 22 Views & Cross-Project Authorized Views)
- 8.4 Pillar 4 — Structured Cloud Logging (`LoggingPlugin` & Trace Correlation)

## 9. Security, IAM & Pluggable Authentication
- 9.1 Pluggable `BQ_AUTH_MODE` (`USER_DELEGATION` vs. `SERVICE_ACCOUNT`) & Per-User Looker OAuth (`X-Looker-Token`)
- 9.2 Cross-Project Least-Privilege IAM Role Matrix (including `roles/mcp.toolUser`)
- 9.3 Google Cloud IAP & Model Armor Prompt/Response Screening

## 10. CI/CD, Terraform IaC & "Clone-Configure-Deploy" Onboarding
- 10.1 Repository Structure (`templates/option-3-custom-agent-backend`)
- 10.2 5-Step "Clone-Configure-Deploy" Onboarding Checklist (`config/agent_config.yaml`)
```

---

## Step 3: Option-Specific Verification Checklist

Before delivering the completed TDD, verify:
- [ ] **If Track B (Option 2):** Confirm there are **zero** mentions of `google-adk`, `FirestoreSessionService`, or Firestore vector subcollections, and that conversation memory is documented via native CA API `ConversationReference`.
- [ ] **If Track C (Option 3):** Confirm that `root_agent`, `looker_agent` (**Looker MCP** with 3-tier `tool_filter`), `query_agent` (**Knowledge Catalog MCP** + BigQuery `run_sql_query` + `_is_permitted` silo guardrail + `[SQL MAPPING RULE]`), `visualization_agent` (**Apache ECharts** & **Vega-Lite**), Two-Tier Firestore Vector Memory, and the 4-Pillar AgentOps lifecycle are all documented.

---

## Related Documents

- [Conversational Analytics TDD Blueprint & Option Comparison Guide](../../architecture/tdd_blueprint_and_authoring_guide.md)
- [Conversational Analytics on GCP: 3-Option Decision Matrix](../../architecture/decision_matrix.md)
- [Vertical Integration: Looker MCP, Knowledge Catalog MCP & MCP Toolbox](../../option_3_custom_agent/mcp_and_looker_integration.md)
- [Execution Skills Index](index.md)
