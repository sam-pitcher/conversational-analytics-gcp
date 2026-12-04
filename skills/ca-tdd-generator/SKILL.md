---
name: ca-tdd-generator
description: >-
  Generates or reviews an option-specific Google Cloud Technical Design Document (TDD)
  for Track A (Option 1 OOTB), Track B (Option 2 Direct CA API Backend without google-adk or Firestore),
  or Track C (Option 3 Custom google-adk Multi-Agent & Dual-MCP Platform).
  Use when a user asks to write, generate, review, or customize a TDD or architecture document.
---

# Conversational Analytics TDD Generator (`ca-tdd-generator`)

Use this skill whenever a user asks to write, generate, or audit a **Technical Design Document (TDD)** for Conversational Analytics on Google Cloud.

## 1. Strict Track Selection & Architectural Guardrails

Never mix components across options when writing a TDD:

* **Track A — Option 1 (OOTB in Looker or BigQuery Studio):**
  - Base template: [`templates/option-1-ootb-setup/docs/TECHNICAL_DESIGN_DOCUMENT.md`](templates/option-1-ootb-setup/docs/TECHNICAL_DESIGN_DOCUMENT.md)
  - Focus: LookML semantic readiness rubric, BigQuery Data Insights, Knowledge Catalog Business Glossaries & Context Sets (`type="context-set"`), Golden Verified Queries, and native RLS/CLS.
  - **Exclude:** Custom FastAPI servers, Cloud Run services, `google-adk`, or Firestore.

* **Track B — Option 2 (Direct Conversational Analytics API Backend):**
  - Base template: [`templates/option-2-ca-api-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md`](templates/option-2-ca-api-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md)
  - Focus: Stateless FastAPI SSE proxy (`POST /v1/chat/stream`), Dual-Engine support (`LOOKER_CA_ENGINE=gcp_ca_api` for `geminidataanalytics.googleapis.com` vs `LOOKER_CA_ENGINE=looker_api` for Looker 4.0.26.24 `/api/4.0/conversational_analytics/chat` streaming with `thinking_mode` and automatic post-turn persistence via `POST /api/4.0/conversations/{id}/messages`), 100% native CA API `ConversationReference` / Looker `/api/4.0/conversations/*` memory, automatic background Knowledge Catalog resolution, native **Vega-Lite v5** charts, Dual-Export OpenTelemetry Cloud Trace (`init_tracing`), and BigQuery `conversation_logs` (`interaction_logs` & `lookml_gaps`).
  - **Strictly Exclude:** **Do NOT include `google-adk`, `FirestoreSessionService`, Firestore vector subcollections, `BigQueryAgentAnalyticsPlugin`, or custom Knowledge Catalog API (`lookupContext`) / MCP calls from the backend.**

* **Track C — Option 3 (Custom `google-adk` Multi-Agent & Dual-MCP Platform):**
  - Base template: [`templates/option-3-custom-agent-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md`](templates/option-3-custom-agent-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md)
  - Focus: 3-Project GCP separation of duties (`bq_data_project_id`, `bq_execution_project_id`, `project_id`), hierarchical `google-adk` specialist agents (`root_agent`, `looker_agent`, `query_agent`, `visualization_agent`), **Dual-MCP (`Looker MCP` + `Knowledge Catalog MCP`)**, 3-layer deterministic SQL guardrails (`sqlglot` AST, 10 GB dry-run cap, 45s timeout, OKF Attested Computations), Two-Tier Firestore 768-dim KNN Vector Memory (`GLOBAL` vs `AGENT_SPECIFIC`), and 4-Pillar AgentOps telemetry.

## 2. OKF Blueprint References
* [TDD Blueprint & Master Comparison Guide](okf-bundles/conversational-analytics-gcp/architecture/tdd_blueprint_and_authoring_guide.md)
* [Detailed TDD Chapter Outlines (`write-ca-tdd`)](okf-bundles/conversational-analytics-gcp/references/skills/write-ca-tdd.md)
