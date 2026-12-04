---
name: ca-option-2-api-deployer
description: >-
  Configures, runs locally, tests, and deploys the Option 2 Direct Conversational Analytics API
  FastAPI Backend (templates/option-2-ca-api-backend) over BigQuery tables, Looker Explores
  (via either geminidataanalytics.googleapis.com or the Native Looker 4.0 API), and operational databases.
  Use when setting up, running locally, debugging, or deploying the enterprise Option 2 boilerplate.
  Don't use for scaffolding a lightweight greenfield app on custom stacks like Next.js, Node/Express,
  or Streamlit (use conversational-analytics-app).
---

# Option 2 Direct CA API Backend Deployer (`ca-option-2-api-deployer`)

Use this skill to configure, spin up locally, test, and deploy [`templates/option-2-ca-api-backend/`](templates/option-2-ca-api-backend).

## 1. Core Architectural Rules for Option 2
* **Zero `google-adk` & Zero Firestore:** Google's managed `geminidataanalytics.googleapis.com` API (or Looker 4.0 `/api/4.0/conversational_analytics/chat`) is the reasoning engine and natively manages multi-turn state via `ConversationReference` (`projects/*/locations/global/conversations/*` or `/api/4.0/conversations/*`).
* **Zero Backend Knowledge Catalog API / MCP Calls:** The managed `chat` and `queryData` endpoints automatically resolve Knowledge Catalog metadata, BigQuery Data Insights, Business Glossaries, and Context Sets in the background under the caller's IAM identity.
* **Dual Looker Engine Selection (`LOOKER_CA_ENGINE`):** When `CA_DATASOURCE_TYPE=looker`, users can choose:
  - `LOOKER_CA_ENGINE=gcp_ca_api`: Calls `geminidataanalytics.googleapis.com` (`DataChatServiceAsyncClient.chat`) with `LookerExploreReference`.
  - `LOOKER_CA_ENGINE=looker_api`: Streams Looker's native `4.0.26.24` `/api/4.0/conversational_analytics/chat` endpoint ([`app/looker_native_ca.py`](templates/option-2-ca-api-backend/app/looker_native_ca.py)) with `thinking_mode` (`"FAST"` default | `"THINKING"`) and automatically persists user + system messages via `POST /api/4.0/conversations/{conversation_id}/messages` (`LOOKER_AUTO_PERSIST_MESSAGES=true`) so multi-turn context is preserved.

## 2. Configure [`.env`](templates/option-2-ca-api-backend/.env)

Copy [`.env.example`](templates/option-2-ca-api-backend/.env.example) to `.env`:
* **For BigQuery (`CA_DATASOURCE_TYPE=bigquery`):** Only 3 variables are required:
  ```ini
  GCP_PROJECT_ID=your-gcp-project-id
  CA_DATASOURCE_TYPE=bigquery
  BQ_TABLES=bigquery-public-data.thelook_ecommerce.order_items,bigquery-public-data.thelook_ecommerce.products
  ```
* **For Looker (`CA_DATASOURCE_TYPE=looker`):**
  ```ini
  GCP_PROJECT_ID=your-gcp-project-id
  CA_DATASOURCE_TYPE=looker
  LOOKER_CA_ENGINE=gcp_ca_api        # or "looker_api"
  LOOKER_INSTANCE_URI=https://your-instance.looker.app
  LOOKER_MODEL=thelook
  LOOKER_EXPLORE=order_items
  LOOKER_AGENT_ID=                   # Optional Looker-native Agent UUID for looker_api
  LOOKER_AUTO_PERSIST_MESSAGES=true  # Required for multi-turn memory with looker_api
  LOOKER_AUTH_TYPE=api_key           # or "oauth" (pass X-Looker-Token header)
  LOOKER_CLIENT_ID=...
  LOOKER_CLIENT_SECRET=...
  ```

## 3. Separation of Concerns: `.env` vs. HTTP Headers vs. Request Payloads

* **Environment Variables (`.env` / [`app/config.py`](templates/option-2-ca-api-backend/app/config.py)):**
  - Controls all deployment and security settings: `CA_DATASOURCE_TYPE` (`bigquery` | `looker`), `LOOKER_CA_ENGINE` (`gcp_ca_api` | `looker_api`), `LOOKER_AUTO_PERSIST_MESSAGES` (`true` | `false`), `CA_DEFAULT_MODE` (`stateful` | `stateless_agent` | `inline`), `CA_THINKING_MODE` (`THINKING` | `FAST`), `CA_SYSTEM_INSTRUCTION`, `CA_ENABLE_PYTHON_ANALYSIS`, `BQ_MAX_BILLED_BYTES`, `LOOKER_ENABLE_DEV_MODE`, `DB_PARAMETERIZED_SECURE_VIEWS_ONLY`, and `ENABLE_BQ_LOGGING`.
* **HTTP Headers:**
  - Per-user OAuth credentials are passed strictly via `Authorization: Bearer <google-token>` and `X-Looker-Token: <looker-token>` (never in JSON request bodies).
* **Admin Agent Provisioning (`POST /v1/agents` or `/v1/looker-native/agents`):**
  - Authors `system_instruction_yaml`, `example_queries`, and `publish_to_prod` on a GCP `DataAgent` (or Explore/Dashboard Agents & `/v1/looker-native/golden-queries` directly on Looker 4.0).
* **User Chat Requests (`POST /v1/chat/stream`, `POST /v1/chat`, or `POST /v1/looker-native/chat/stream`):**
  - Accepts only `question`, `conversation_id`, and optional `agent_id` or `thinking_mode` (`"FAST"` | `"THINKING"`).

## 4. Run & Verify Locally

```bash
# Run unit test suite (auto-creates .venv):
make -C templates/option-2-ca-api-backend test

# Start FastAPI server on http://127.0.0.1:8080:
make -C templates/option-2-ca-api-backend dev

# Verify health, telemetry, and SSE / JSON chat:
curl -s http://127.0.0.1:8080/healthz
curl -s http://127.0.0.1:8080/metrics
curl -N -X POST http://127.0.0.1:8080/v1/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"question": "What are the top 5 product categories by total revenue?", "conversation_id": "conv-001"}'
```

## 5. Deploy to Cloud Run via Terraform & Cloud Build

```bash
make -C templates/option-2-ca-api-backend tf-init
make -C templates/option-2-ca-api-backend tf-apply PROJECT_ID=your-gcp-project-id REGION=us-central1
make -C templates/option-2-ca-api-backend deploy-cloudrun PROJECT_ID=your-gcp-project-id
```

## OKF & TDD References
* [Option 2 Technical Design Document (TDD)](templates/option-2-ca-api-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md)
* [CA API Overview & Capabilities](okf-bundles/conversational-analytics-gcp/option_2_ca_api/ca_api_overview.md)
* [Native Looker 4.0 CA API Reference](okf-bundles/conversational-analytics-gcp/option_2_ca_api/looker_native_ca_api.md)
