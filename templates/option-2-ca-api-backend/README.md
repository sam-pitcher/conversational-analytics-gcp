# Option 2: Conversational Analytics API Production Backend (`option-2-ca-api-backend`)

Enterprise production reference backend for **Option 2 (Direct Conversational Analytics API)** — built with **zero `google-adk`, zero Firestore, and zero direct Knowledge Catalog API/MCP calls from the backend**.

It exposes **two managed Conversational Analytics API surfaces** behind a single stateless FastAPI server (`http://127.0.0.1:8080`, Swagger UI at `/docs`):

| Which Engine Should I Use? | **Surface B — Native Looker 4.0 API** (`LOOKER_CA_ENGINE=looker_api`) | **Surface A — Google Cloud CA API** (`LOOKER_CA_ENGINE=gcp_ca_api`) |
| :--- | :--- | :--- |
| **Use When** | Your data lives in **Looker** and you want agents, golden queries, and conversations **natively stored in Looker & visible in the Looker UI** (including **Dashboard Agents** and **LookML UDD export**). | You query **BigQuery**, **Looker Explores**, **Looker Studio**, or **AlloyDB / Spanner / Cloud SQL (`queryData`)** and want GCP IAM-managed `DataAgent` resources. |
| **Upstream API** | Looker API `4.0.26.24` (`/api/4.0/conversational_analytics/chat` + all 21 `ConversationalAnalytics` endpoints) | `geminidataanalytics.googleapis.com` (`DataAgentService`, `DataChatService`) |
| **Auth Needed** | Looker OAuth (`X-Looker-Token`) or API3 keys (`LOOKER_CLIENT_ID`/`SECRET`). **No `gcloud` ADC or GCP CA API needed** (set `ENABLE_BQ_LOGGING=false`). | `gcloud auth application-default login` / GCP SA IAM (`Authorization: Bearer`) + Looker credentials if querying Looker. |
| **Multi-Turn Memory** | Native Looker `/api/4.0/conversations/*` with **automatic post-turn persistence** (`LOOKER_AUTO_PERSIST_MESSAGES=true` $\rightarrow$ `POST /api/4.0/conversations/{id}/messages`). | Native GCP `ConversationReference` (`projects/*/locations/global/conversations/*`) or stateless `messages[]`. |
| **Backend Routes** | Unified `POST /v1/chat/stream` & `/v1/chat`, **plus** all 21 direct Looker routes under `/v1/looker-native/*` and `POST /v1/looker-native/chat/stream`. | Unified `POST /v1/chat/stream` & `/v1/chat`, `/v1/agents`, `/v1/conversations`, `/v1/db/query-data`. |

> **Technical Design Document (TDD):** See [docs/TECHNICAL_DESIGN_DOCUMENT.md](docs/TECHNICAL_DESIGN_DOCUMENT.md) for the complete 8-Chapter Option 2 Architecture & Design Specification.  
> **Deep-Dive OKF Reference:** See [Native Looker 4.0 ConversationalAnalytics REST API](../../okf-bundles/conversational-analytics-gcp/option_2_ca_api/looker_native_ca_api.md).

---

## Quickstart: Pick Your Minimal `.env` Recipe & Start in 60 Seconds

### Recipe 1: Native Looker 4.0 API (`LOOKER_CA_ENGINE=looker_api`)
No GCP Conversational Analytics API enablement or `gcloud` login is required if you set `ENABLE_BQ_LOGGING=false`:

```ini
# templates/option-2-ca-api-backend/.env
CA_DATASOURCE_TYPE=looker
LOOKER_CA_ENGINE=looker_api
LOOKER_INSTANCE_URI=https://your-instance.looker.app
LOOKER_AUTO_PERSIST_MESSAGES=true

# Option 1a (Recommended for per-user RLS): pass X-Looker-Token header on each request
LOOKER_AUTH_TYPE=oauth

# Option 1b (Service/dev API3 keys): exchange via /api/4.0/login (cached automatically)
# LOOKER_AUTH_TYPE=api_key
# LOOKER_CLIENT_ID=your-client-id
# LOOKER_CLIENT_SECRET=your-client-secret

# Bind to an existing Looker Agent UUID (or leave blank to auto-create conversations over LOOKER_MODEL/LOOKER_EXPLORE)
LOOKER_AGENT_ID=
LOOKER_MODEL=thelook
LOOKER_EXPLORE=order_items
ENABLE_BQ_LOGGING=false
```

### Recipe 2: Google Cloud CA API over BigQuery (`CA_DATASOURCE_TYPE=bigquery`)
```ini
# templates/option-2-ca-api-backend/.env
GCP_PROJECT_ID=your-gcp-project-id
CA_DATASOURCE_TYPE=bigquery
CA_DEFAULT_MODE=inline
BQ_TABLES=bigquery-public-data.thelook_ecommerce.order_items,bigquery-public-data.thelook_ecommerce.products
```

### Recipe 3: Google Cloud CA API over Looker (`LOOKER_CA_ENGINE=gcp_ca_api`)
```ini
# templates/option-2-ca-api-backend/.env
GCP_PROJECT_ID=your-gcp-project-id
CA_DATASOURCE_TYPE=looker
LOOKER_CA_ENGINE=gcp_ca_api
LOOKER_INSTANCE_URI=https://your-instance.looker.app
LOOKER_MODEL=thelook
LOOKER_EXPLORE=order_items
LOOKER_AUTH_TYPE=oauth   # Pass X-Looker-Token header (or set api_key + LOOKER_CLIENT_ID/SECRET)
```

### Start the Server Locally (`make dev` or `make docker-up`)
```bash
# Only needed for Recipe 2 / Recipe 3 (Google Cloud CA API or BigQuery logging):
# gcloud auth application-default login

# Run FastAPI with hot-reload on http://127.0.0.1:8080 (auto-creates .venv and .env)
make install && make dev

# Or run with Docker Compose (FastAPI + Redis):
make docker-up
```

---

## Walkthrough A: Native Looker 4.0 API End-to-End (`curl`)

Works immediately with **Recipe 1** (`LOOKER_CA_ENGINE=looker_api`) or directly via `/v1/looker-native/*` regardless of `.env` defaults:

```bash
export LOOKER_TOKEN="<user-looker-oauth-token>"   # Omit header if using LOOKER_CLIENT_ID/SECRET in .env

# 1. Search existing Looker Agents (Explore & Dashboard) — or create a new one:
curl -s "http://127.0.0.1:8080/v1/looker-native/agents/search?category=conversation" \
  -H "X-Looker-Token: ${LOOKER_TOKEN}" | jq .

AGENT_ID=$(curl -s -X POST http://127.0.0.1:8080/v1/looker-native/agents \
  -H "Content-Type: application/json" \
  -H "X-Looker-Token: ${LOOKER_TOKEN}" \
  -d '{
    "name": "Executive Revenue Agent",
    "description": "Governed revenue & margin analytics over order_items.",
    "category": "conversation",
    "code_interpreter": true,
    "instructions": "Use net_revenue and exclude Cancelled/Returned orders.",
    "sources": [{"model": "thelook", "explore": "order_items"}]
  }' | jq -r '.id')

# 2. (Optional) Create a Golden Query backed by a Looker Explore URL and attach it to the agent:
GQ_ID=$(curl -s -X POST http://127.0.0.1:8080/v1/looker-native/golden-queries \
  -H "Content-Type: application/json" \
  -H "X-Looker-Token: ${LOOKER_TOKEN}" \
  -d '{
    "questions": ["What was net revenue by category last month?"],
    "answer_explore_url": "https://your-instance.looker.app/explore/thelook/order_items?qid=YOUR_QID"
  }' | jq -r '.id')

curl -s -X PATCH "http://127.0.0.1:8080/v1/looker-native/agents/${AGENT_ID}" \
  -H "Content-Type: application/json" \
  -H "X-Looker-Token: ${LOOKER_TOKEN}" \
  -d "{\"golden_query_ids\": [${GQ_ID}]}" | jq .

# 3. Create a Looker-persisted Conversation thread bound to the agent:
CONV_ID=$(curl -s -X POST http://127.0.0.1:8080/v1/looker-native/conversations \
  -H "Content-Type: application/json" \
  -H "X-Looker-Token: ${LOOKER_TOKEN}" \
  -d "{\"name\": \"Q4 Margin Review\", \"agent_id\": \"${AGENT_ID}\"}" | jq -r '.id')

# 4. Stream multi-turn chat as SSE (automatically persists user + system messages to Looker!):
#    Emits: thought -> progress -> schema_resolved -> data_query (with explore_url) ->
#           generated_sql -> data_result -> analysis -> chart_result -> final_response -> done
curl -N -X POST http://127.0.0.1:8080/v1/looker-native/chat/stream \
  -H "Content-Type: application/json" \
  -H "X-Looker-Token: ${LOOKER_TOKEN}" \
  -d "{
    \"conversation_id\": \"${CONV_ID}\",
    \"user_message\": \"What are the top 5 product categories by net revenue?\",
    \"thinking_mode\": \"FAST\",
    \"persist_messages\": true
  }"

#    Or use the unified /v1/chat/stream endpoint when CA_DATASOURCE_TYPE=looker & LOOKER_CA_ENGINE=looker_api
#    (auto-creates the Looker conversation if needed and auto-persists every turn):
curl -N -X POST http://127.0.0.1:8080/v1/chat/stream \
  -H "Content-Type: application/json" \
  -H "X-Looker-Token: ${LOOKER_TOKEN}" \
  -d "{
    \"question\": \"Now break the top category down by month and plot a chart.\",
    \"conversation_id\": \"${CONV_ID}\",
    \"thinking_mode\": \"THINKING\"
  }"

# 5. Export a UI/API-created Looker Agent to declarative LookML for Git version control:
curl -s "http://127.0.0.1:8080/v1/looker-native/agents/${AGENT_ID}/lookml" \
  -H "X-Looker-Token: ${LOOKER_TOKEN}" | jq .
```

### Complete Native Looker 4.0 Route Map (`/v1/looker-native/*`)

All **21** official Looker API `4.0.26.24` `ConversationalAnalytics` endpoints are exposed 1-to-1 (plus a dedicated SSE stream route):

| Domain | Option 2 FastAPI Route | Upstream Looker API 4.0.26.24 Endpoint |
| :--- | :--- | :--- |
| **Agents (6)** | `GET /v1/looker-native/agents/search` | `GET /api/4.0/agents/search` (`category`, `dashboard_id`, `project_name`, `limit`, `offset`, …) |
| | `POST /v1/looker-native/agents` | `POST /api/4.0/agents` (Explore & Dashboard Agents, `code_interpreter`, `golden_query_ids`) |
| | `GET /v1/looker-native/agents/{agent_id}` | `GET /api/4.0/agents/{agent_id}` (includes `golden_queries[]` & `is_lookml`) |
| | `PATCH /v1/looker-native/agents/{agent_id}` | `PATCH /api/4.0/agents/{agent_id}` |
| | `DELETE /v1/looker-native/agents?id=...` | `DELETE /api/4.0/agents?id=...` |
| | `GET /v1/looker-native/agents/{agent_id}/lookml` | `GET /api/4.0/agents/lookml/{agent_id}` (`AgentLookml`) |
| **Golden Queries (3)** | `POST /v1/looker-native/golden-queries` | `POST /api/4.0/golden_queries` (max 50/agent; `is_active` is read-only) |
| | `PATCH /v1/looker-native/golden-queries/{golden_query_id}` | `PATCH /api/4.0/golden_queries/{golden_query_id}` |
| | `DELETE /v1/looker-native/golden-queries/{golden_query_id}` | `DELETE /api/4.0/golden_queries/{golden_query_id}` |
| **Conversations (5)** | `GET /v1/looker-native/conversations/search` | `GET /api/4.0/conversations/search` (`category=explore\|dashboard`, `agent_id`) |
| | `POST /v1/looker-native/conversations` | `POST /api/4.0/conversations` |
| | `GET /v1/looker-native/conversations/{conversation_id}` | `GET /api/4.0/conversations/{conversation_id}` |
| | `PATCH /v1/looker-native/conversations/{conversation_id}` | `PATCH /api/4.0/conversations/{conversation_id}` |
| | `DELETE /v1/looker-native/conversations?id=...` | `DELETE /api/4.0/conversations?id=...` |
| **Messages (6)** | `GET /v1/looker-native/conversations/{conversation_id}/messages` | `GET /api/4.0/conversations/{conversation_id}/messages` |
| | `POST /v1/looker-native/conversations/{conversation_id}/messages` | `POST /api/4.0/conversations/{conversation_id}/messages` (`WriteConversationMessages`) |
| | `GET /v1/looker-native/conversations/{conversation_id}/messages/{message_id}` | `GET /api/4.0/conversations/{conversation_id}/messages/{message_id}` |
| | `PATCH /v1/looker-native/conversations/{conversation_id}/messages/{message_id}` | `PATCH /api/4.0/conversations/{conversation_id}/messages/{message_id}` |
| | `DELETE /v1/looker-native/conversations/{conversation_id}/messages?id=...` | `DELETE /api/4.0/conversations/{conversation_id}/messages?id=...` |
| | `GET /v1/looker-native/conversations/{conversation_id}/messages/{user_message_id}/responses` | `GET /api/4.0/conversations/{conversation_id}/messages/{user_message_id}/responses` |
| **Chat (1)** | `POST /v1/looker-native/chat` | `POST /api/4.0/conversational_analytics/chat` (aggregated JSON + optional `persist_messages`) |
| | `POST /v1/looker-native/chat/stream` | `POST /api/4.0/conversational_analytics/chat` (live SSE stream + auto-persistence) |

---

## Walkthrough B: Google Cloud CA API (`geminidataanalytics` — BigQuery, Looker, Cloud DBs)

### 0. Phase 0: Audit Semantic Layer & Seed Knowledge Catalog (Optional One-Time Setup)
Before users query your GCP Data Agent, curate LookML / BigQuery metadata and seed Business Glossaries & Context Sets in Knowledge Catalog so the managed CA API `chat` endpoint resolves them automatically in the background:
```bash
python3 ../option-1-ootb-setup/scripts/audit_semantic_readiness.py --sample
python3 ../option-1-ootb-setup/scripts/bootstrap_knowledge_catalog.py \
  --config ../option-1-ootb-setup/config/knowledge_catalog_seed.yaml \
  --dry-run
```

### 1. Minute-1 Smoke Test (`curl`)
```bash
# A. Healthcheck & Observability Metrics (confirms datasource_type and looker_ca_engine)
curl -s http://127.0.0.1:8080/healthz | jq .
curl -s http://127.0.0.1:8080/metrics | jq .

# B. Instant Zero-Provisioning SSE Chat (CA_DEFAULT_MODE=inline in .env)
curl -N -X POST http://127.0.0.1:8080/v1/chat/stream \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What are the top 5 product categories by total revenue?",
    "conversation_id": "demo-inline-conv-1"
  }'

# C. Full Stateful Cloud DataAgent + ConversationReference Lifecycle (set CA_DEFAULT_MODE=stateful in .env)
curl -s -X POST http://127.0.0.1:8080/v1/agents \
  -H "Content-Type: application/json" \
  -d '{"agent_id": "sales_analytics_agent", "publish_to_prod": true}' | jq .

curl -s -X POST http://127.0.0.1:8080/v1/conversations \
  -H "Content-Type: application/json" \
  -d '{"conversation_id": "conv-001", "agent_id": "sales_analytics_agent"}' | jq .

curl -N -X POST http://127.0.0.1:8080/v1/chat/stream \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Break that down by month for the past year and plot a chart.",
    "conversation_id": "conv-001",
    "agent_id": "sales_analytics_agent"
  }'
```

---

## Enterprise Production Folder Structure

```text
option-2-ca-api-backend/
├── .env.example                 # Copy-paste recipes for Native Looker 4.0, GCP CA API (Looker), and BigQuery
├── Dockerfile                   # Multi-stage production container image
├── Makefile                     # Local dev (.venv auto-setup), unit tests, Docker Compose, Cloud Build, Terraform
├── docker-compose.yml           # Local development stack (FastAPI hot-reload + Redis)
├── pyproject.toml               # Pure CA API dependencies (NO google-adk, NO google-cloud-firestore)
├── requirements.txt
├── docs/
│   └── TECHNICAL_DESIGN_DOCUMENT.md # Complete 8-Chapter Option 2 Technical Design Document (TDD)
├── app/
│   ├── main.py                  # FastAPI application + init_tracing + Surface A & Surface B routes
│   ├── config.py                # Typed Pydantic settings (`LOOKER_CA_ENGINE`, `LOOKER_AUTO_PERSIST_MESSAGES`, …)
│   ├── agent_manager.py         # Cloud DataAgent CRUD & IAM policy management (Surface A)
│   ├── auth.py                  # Per-user OAuth pass-through & Looker credential helpers
│   ├── bq_logger.py             # Async BigQuery audit logger (`interaction_logs`, `lookml_gaps`)
│   ├── db_query.py              # Operational DB `queryData` (`AlloyDB`, `Spanner`, `Cloud SQL`)
│   ├── evaluator.py             # Gemini LLM-as-a-Judge evaluation suite (`/v1/tests/evaluate`)
│   ├── looker_native_ca.py      # All 21 Native Looker 4.0.26.24 endpoints + streaming & turn persistence (Surface B)
│   ├── memory.py                # Native CA API Stateful (`ConversationReference`), Stateless & Inline context manager
│   ├── streaming.py             # Unified SSE event parser (`thought`, `generated_sql`, `analysis`, `vega_config`)
│   ├── core/
│   │   └── cache.py             # Thread-safe TTL + LRU cache for DataAgent metadata & auth tokens
│   ├── observability/
│   │   └── telemetry.py         # Dual-Export OpenTelemetry Cloud Trace (`init_tracing`), JSON logs & `/metrics`
│   └── security/
│       └── middleware.py        # Sliding-window rate limiter, IAP/JWT principal extraction & Model Armor screening
├── deploy/
│   ├── cloudbuild.yaml          # CI/CD pipeline (unit tests -> Artifact Registry -> Cloud Run)
│   └── cloudrun-service.yaml    # Production Cloud Run v2 YAML (--min-instances=1, --no-cpu-throttling, Secret Manager)
├── infra/
│   └── terraform/               # Terraform IaC (APIs, Least-Privilege SA, IAM, Secret Manager, BQ dataset, Cloud Run)
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── tests/
    ├── test_looker_native_ca.py # Unit tests for Looker 4.0.26.24 streaming, turn persistence & routes
    └── test_streaming_and_memory.py
```

---

## Production Deployment (`Terraform` + `Cloud Build` / `Cloud Run`)

```bash
# Step 1: Provision least-privilege IAM Service Account, Secret Manager, BigQuery `conversation_logs`, and Cloud Run
make tf-init
make tf-apply PROJECT_ID=your-gcp-project-id REGION=us-central1

# Step 2: Run CI/CD build, unit tests, and Cloud Run deployment
make deploy-cloudrun PROJECT_ID=your-gcp-project-id
```

---

## Configuration Boundaries: `.env` vs. HTTP Headers vs. Request Payloads

To prevent prompt-injection overrides and credential leaks in request logs, Option 2 enforces a strict 4-way separation of concerns:

| Layer | What Lives Here | Purpose |
| :--- | :--- | :--- |
| **1. Environment Variables (`.env` / `app/config.py`)** | `GCP_PROJECT_ID`, `GCP_LOCATION`, `CA_DATASOURCE_TYPE` (`bigquery`\|`looker`), `LOOKER_CA_ENGINE` (`gcp_ca_api`\|`looker_api`), `LOOKER_AUTO_PERSIST_MESSAGES` (`true`\|`false`), `CA_DEFAULT_MODE` (`stateful`\|`stateless_agent`\|`inline`), `CA_CONTEXT_VERSION` (`STAGING`\|`PUBLISHED`), `CA_THINKING_MODE` (`THINKING`\|`FAST`), `CA_SYSTEM_INSTRUCTION`, `CA_ENABLE_PYTHON_ANALYSIS`, `BQ_MAX_BILLED_BYTES`, `BQ_TABLES`, `LOOKER_*`, `DB_PARAMETERIZED_SECURE_VIEWS_ONLY`, `ENABLE_BQ_LOGGING`, `ENABLE_MODEL_ARMOR`, `RATE_LIMIT_REQUESTS_PER_MINUTE` | Server-side infrastructure, data source routing, system prompt guardrails, and cost caps that end-user chat clients cannot override. |
| **2. HTTP Headers** | `Authorization: Bearer <google-oauth-token>`, `X-Looker-Token: <looker-oauth-token>`, `X-Request-Id` | Per-user OAuth credentials for BigQuery RLS/CLS and Looker `access_filter` enforcement (never passed in JSON request bodies). |
| **3. Admin Agent Provisioning (`POST /v1/agents` or `/v1/looker-native/agents`)** | `agent_id`, `display_name`, `description`, `system_instruction_yaml`, `example_queries`, `publish_to_prod` (or Looker `sources`, `dashboard_id`, `code_interpreter`, `golden_query_ids`) | Data steward authoring of GCP `DataAgent` or Looker-native Explore/Dashboard Agents and Golden Queries. |
| **4. User Chat Requests (`POST /v1/chat/stream`, `/v1/chat`, `/v1/looker-native/chat/stream`)** | `question` / `user_message` *(required)*, `conversation_id` *(required)*, `agent_id` *(optional)*, `thinking_mode` *(optional: `"FAST"`\|`"THINKING"`)* | Minimal per-turn user chat payload for streaming SSE or aggregated JSON. |

---

## Production Pillars: Performance, Security, Memory & Observability

* **Performance (`app/core/cache.py` & SSE Tuning):**
  * Configures `X-Accel-Buffering: no`, `Cache-Control: no-cache`, `--min-instances=1`, and `--no-cpu-throttling` on Cloud Run for sub-second Time-to-First-Token (TTFT), plus expiry-aware Looker `/api/4.0/login` token caching.
* **Security (`app/security/middleware.py`):**
  * **Per-Principal Sliding-Window Rate Limiting** (`RATE_LIMIT_REQUESTS_PER_MINUTE=60`) with `X-Goog-Authenticated-User-Email` (IAP) and `Authorization` header extraction.
  * **Google Cloud Model Armor Integration** (`ENABLE_MODEL_ARMOR=true`, `sanitizeUserPrompt`) + fast local prompt-injection heuristics across both `/v1/chat/*` and `/v1/looker-native/chat*`.
  * **Per-User Identity Pass-Through** for BigQuery RLS/CLS and Looker `access_filter` enforcement.
* **Memory (`app/memory.py` & `app/looker_native_ca.py` — 100% Native, Zero Firestore):**
  * Supports all 3 GCP CA API memory modes (**`stateful`** via `ConversationReference`, **`stateless_agent`**, **`inline`**) plus **Native Looker 4.0** conversation persistence (`/api/4.0/conversations/*` with automatic post-turn `POST /api/4.0/conversations/{id}/messages`).
* **Observability (`app/observability/telemetry.py` & `app/bq_logger.py`):**
  * **Dual-Export OpenTelemetry Distributed Tracing (`init_tracing`)** to local team and central governance projects.
  * Structured Google Cloud Logging JSON with `logging.googleapis.com/trace` correlation and live P50/P95 route latency metrics at `GET /metrics`.
  * Asynchronous BigQuery conversation telemetry (`conversation_logs.interaction_logs`) and automated LookML gap detection (`conversation_logs.lookml_gaps`).
