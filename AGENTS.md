# Agent Instructions & Workspace Rules (`conversational-analytics-gcp`)

This repository is the enterprise reference architecture, **Open Knowledge Format (OKF v0.2) Knowledge Bundle**, and **Production Deployment Kit** for **Google Cloud & Looker Conversational Analytics**.

---

## 1. Terminology & Core Architectural Boundaries (Non-Negotiable)

1. **Always use "Option" (`Option 1`, `Option 2`, `Option 3`):**
   - **Option 1: Out-of-the-Box (OOTB)** (`templates/option-1-ootb-setup/`) — Native Looker Conversational Analytics UI, BigQuery Studio UI, and Looker Iframe Embeds. Zero custom backend code.
   - **Option 2: Direct Conversational Analytics API Backend** (`templates/option-2-ca-api-backend/`) — Thin stateless FastAPI SSE proxy calling Google's managed `geminidataanalytics.googleapis.com` API and/or Native Looker 4.0 `/api/4.0/conversational_analytics/chat` API.
   - **Option 3: Custom Multi-Agent Platform (`google-adk` + Dual-MCP)** (`templates/option-3-custom-agent-backend/`) — Custom hierarchical `google-adk` multi-agent system with **Looker MCP**, **Knowledge Catalog MCP**, deterministic SQL guardrails, and Two-Tier Firestore KNN Vector Memory / Vertex AI Memory Bank.

2. **Strict Option 2 Guardrails (`templates/option-2-ca-api-backend/`):**
   - **NO `google-adk`:** The managed Conversational Analytics API (`geminidataanalytics` or Looker 4.0 `ConversationalAnalytics`) *is* the reasoning and query engine.
   - **NO Firestore:** Multi-turn conversation state is persisted 100% natively via `ConversationReference` (`projects/*/locations/global/conversations/{conversation_id}` for GCP CA API, or Looker `/api/4.0/conversations/{conversation_id}` with mandatory post-turn `POST /api/4.0/conversations/{id}/messages` persistence when `LOOKER_CA_ENGINE=looker_api`) or passed via stateless `messages[]`.
   - **NO Direct Knowledge Catalog API (`lookupContext`) or MCP Calls from the Backend:** In Option 1 and Option 2, the managed `chat` and `queryData` endpoints automatically resolve Knowledge Catalog metadata, BigQuery Data Insights, Business Glossaries, and Context Sets (`agent_context_reference.context_set_id`) in the background under the caller's IAM identity. Only **Option 3** makes explicit Knowledge Catalog MCP or `lookupContext` calls from the backend.
   - **Strict Separation Between `.env`, HTTP Headers, Admin Provisioning, and User Chat Requests:**
     - **`.env` (`app/config.py`)**: Holds all deployment/architecture settings (`CA_DATASOURCE_TYPE=bigquery|looker`, `LOOKER_CA_ENGINE=gcp_ca_api|looker_api`, `LOOKER_AUTO_PERSIST_MESSAGES=true|false`, `CA_DEFAULT_MODE=stateful|stateless_agent|inline`, `CA_THINKING_MODE=THINKING|FAST`, `CA_SYSTEM_INSTRUCTION`, `CA_ENABLE_PYTHON_ANALYSIS`, `BQ_MAX_BILLED_BYTES`, `LOOKER_ENABLE_DEV_MODE`, `DB_PARAMETERIZED_SECURE_VIEWS_ONLY`).
     - **HTTP Headers**: Per-user tokens are passed strictly via `Authorization: Bearer <google-token>` and `X-Looker-Token: <looker-token>` (never in JSON request bodies).
     - **Admin Provisioning (`POST /v1/agents`)**: Used by data stewards to author `system_instruction_yaml`, `example_queries`, and `publish_to_prod` on a cloud `DataAgent`.
     - **User Chat Requests (`POST /v1/chat/stream` & `POST /v1/chat`)**: Accept only per-turn user inputs (`question`, `conversation_id`, and optional `agent_id` or `thinking_mode`).

---

## 2. How Workspace Skills (`skills/`) and the OKF Bundle (`okf-bundles/`) Work Together

* **Workspace Skills (`skills/<skill-name>/SKILL.md`):** Actionable, progressive-disclosure runbooks that tell you *how* to assess, design, spin up, test, and deploy each option.
* **OKF Knowledge Bundle (`okf-bundles/conversational-analytics-gcp/`):** Deep, source-cited reference documentation, attested SQL computations, and governance rubrics that the skills link into on demand.

| Skill | Path | When to Activate |
| :--- | :--- | :--- |
| **`ca-option-advisor`** | [`skills/ca-option-advisor/SKILL.md`](skills/ca-option-advisor/SKILL.md) | User asks *"Which option should we use?"* or wants to evaluate enterprise requirements across Option 1, Option 2, and Option 3. |
| **`ca-tdd-generator`** | [`skills/ca-tdd-generator/SKILL.md`](skills/ca-tdd-generator/SKILL.md) | User asks to write, review, or customize a Technical Design Document (TDD) for Option 1 (Track A), Option 2 (Track B), or Option 3 (Track C). |
| **`ca-option-1-ootb-and-knowledge-catalog`** | [`skills/ca-option-1-ootb-and-knowledge-catalog/SKILL.md`](skills/ca-option-1-ootb-and-knowledge-catalog/SKILL.md) | User wants to audit LookML/BigQuery readiness, bootstrap Knowledge Catalog Business Glossaries & Context Sets (`type="context-set"`), or set up Option 1 OOTB. |
| **`ca-option-2-api-deployer`** | [`skills/ca-option-2-api-deployer/SKILL.md`](skills/ca-option-2-api-deployer/SKILL.md) | User wants to configure `.env`, run locally (`make dev`), test, or deploy the pre-built enterprise Option 2 CA API backend (`templates/option-2-ca-api-backend/`) over BigQuery, Looker, or operational DBs. |
| **`ca-option-3-adk-multi-agent-deployer`** | [`skills/ca-option-3-adk-multi-agent-deployer/SKILL.md`](skills/ca-option-3-adk-multi-agent-deployer/SKILL.md) | User wants to configure, test, or deploy the pre-built enterprise Option 3 Custom ADK Multi-Agent & Dual-MCP backend (`templates/option-3-custom-agent-backend/`). |
| **`conversational-analytics-app`** | [`skills/conversational-analytics-app/SKILL.md`](skills/conversational-analytics-app/SKILL.md) | User wants to scaffold a **new lightweight / greenfield** conversational analytics app from scratch (custom stacks such as Next.js, Node.js/Express, Streamlit local-only, or minimal FastAPI SSE + React starter with 5-star BigQuery feedback, formatted CSV export, live `smoke_test.py`, or quick ADK `DataAgentToolset` + `adk deploy cloud_run`) instead of deploying the full enterprise templates in `templates/`. Must still enforce the Option 2 vs. Option 3 guardrails in §1 (no `google-adk` or Firestore in Option 2). |
