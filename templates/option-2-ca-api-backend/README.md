# Option 2: Conversational Analytics API Production Backend (`option-2-ca-api-backend`)

Enterprise production reference backend for **Option 2 (Direct Conversational Analytics API)** — built with **zero `google-adk`, zero Firestore, and zero direct Knowledge Catalog API/MCP calls from the backend**:
1. **Surface A — Google Cloud Conversational Analytics API (`geminidataanalytics.googleapis.com`):** Cloud `DataAgent` lifecycle (`staging`/`prod`), IAM sharing, stateful (`locations/global`) & stateless regional SSE `chat` streaming, `ConversationOptions` (`chart`, `analysis`, `datasource`), and operational database `queryData` (`AlloyDB`, `Spanner`, `Cloud SQL`) with `context_set_id`.
2. **Surface B — Native Looker 4.0 `ConversationalAnalytics` API (`/api/4.0/...`):** All **21** Looker-native REST endpoints for managing Looker Agents, Golden Queries, Conversations, Messages, and Chat.
3. **Automatic Background Knowledge Catalog Resolution:** When you call `chat` or `queryData`, Google's managed Conversational Analytics API automatically resolves **Google Cloud Knowledge Catalog** table/column descriptions, **BigQuery Data Insights**, **Business Glossaries**, and **Context Sets** in the background under the caller's IAM identity—no custom Knowledge Catalog API or MCP calls are needed in your Option 2 backend.
4. **Native CA API Conversation Memory (`app/memory.py`):** Multi-turn conversation state is managed 100% natively by Google Cloud (`projects/*/locations/global/conversations/*`) or Looker (`/api/4.0/conversations/*`) `ConversationReference` (no Firestore needed).
5. **Dual-Export OpenTelemetry Cloud Trace (`app/observability/telemetry.py`):** Exports distributed spans (`init_tracing`) to both the local team project and an optional central governance project, paired with structured Cloud Logging and automated BigQuery LookML gap logging (`app/bq_logger.py`).

> **Technical Design Document (TDD):** See [docs/TECHNICAL_DESIGN_DOCUMENT.md](docs/TECHNICAL_DESIGN_DOCUMENT.md) for the complete 8-Chapter Option 2 Architecture & Design Specification.

---

## Enterprise Production Folder Structure

```text
option-2-ca-api-backend/
├── .env.example                 # Documented environment variables for local dev vs. prod
├── Dockerfile                   # Multi-stage production container image
├── Makefile                     # Local dev (.venv auto-setup), Docker Compose, Cloud Build, and Terraform targets
├── docker-compose.yml           # Local development stack (FastAPI hot-reload + Redis)
├── pyproject.toml               # Pure CA API dependencies (NO google-adk, NO google-cloud-firestore)
├── requirements.txt
├── docs/
│   └── TECHNICAL_DESIGN_DOCUMENT.md # Complete 8-Chapter Option 2 Technical Design Document (TDD)
├── app/
│   ├── main.py                  # FastAPI application + init_tracing + middleware & route registration
│   ├── config.py                # Typed Pydantic settings
│   ├── agent_manager.py         # Cloud DataAgent CRUD & IAM policy management
│   ├── auth.py                  # Per-user OAuth pass-through & Looker credential helpers
│   ├── bq_logger.py             # Async BigQuery audit logger (`interaction_logs`, `lookml_gaps`)
│   ├── db_query.py              # Operational DB `queryData` (`AlloyDB`, `Spanner`, `Cloud SQL`)
│   ├── evaluator.py             # Gemini LLM-as-a-Judge evaluation suite (`/v1/tests/evaluate`)
│   ├── looker_native_ca.py      # All 21 Native Looker 4.0 ConversationalAnalytics endpoints
│   ├── memory.py                # Native CA API Stateful (`ConversationReference`), Stateless & Inline context manager
│   ├── streaming.py             # SSE event parser (`thought`, `generated_sql`, `vega_config`)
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
    └── test_streaming_and_memory.py
```

---

## Running Locally vs. Deploying to Production

### 0. Phase 0: Audit Semantic Layer & Seed Knowledge Catalog (One-Time Data Steward Setup)
Before users query your Data Agent, curate LookML / BigQuery metadata and seed Business Glossaries & Context Sets in Knowledge Catalog so the CA API `chat` endpoint can resolve them automatically in the background:
```bash
python3 ../option-1-ootb-setup/scripts/audit_semantic_readiness.py --sample
python3 ../option-1-ootb-setup/scripts/bootstrap_knowledge_catalog.py \
  --config ../option-1-ootb-setup/config/knowledge_catalog_seed.yaml \
  --dry-run
```

### 1. Local Development (`make dev` or `make docker-up`)
```bash
# Edit .env (auto-copied from .env.example on first run) and set GCP_PROJECT_ID=your-gcp-project-id
gcloud auth application-default login

# Option A: Run directly with Uvicorn hot-reload on http://127.0.0.1:8080 (auto-creates .venv)
make dev

# Option B: Run local Docker Compose stack (FastAPI + Redis)
make docker-up
```

### 2. Minute-1 Smoke Test (`curl` Walkthrough)
Once the server is running on `http://127.0.0.1:8080` (Swagger UI at `http://127.0.0.1:8080/docs`):

```bash
# A. Healthcheck & Observability Metrics
curl -s http://127.0.0.1:8080/healthz | jq .
curl -s http://127.0.0.1:8080/metrics | jq .

# B. Instant Zero-Provisioning SSE Chat (CA_DEFAULT_MODE=inline in .env — queries BigQuery immediately;
#    Knowledge Catalog metadata and Data Insights are resolved automatically by the CA API chat endpoint)
curl -N -X POST http://127.0.0.1:8080/v1/chat/stream \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What are the top 5 product categories by total revenue?",
    "conversation_id": "demo-inline-conv-1"
  }'

# C. Full Stateful Cloud DataAgent + ConversationReference Lifecycle (set CA_DEFAULT_MODE=stateful in .env)
#    1) Create/update the cloud-persisted DataAgent in GCP:
curl -s -X POST http://127.0.0.1:8080/v1/agents \
  -H "Content-Type: application/json" \
  -d '{"agent_id": "sales_analytics_agent", "publish_to_prod": true}' | jq .

#    2) Create a cloud-persisted Conversation thread in locations/global:
curl -s -X POST http://127.0.0.1:8080/v1/conversations \
  -H "Content-Type: application/json" \
  -d '{"conversation_id": "conv-001", "agent_id": "sales_analytics_agent"}' | jq .

#    3) Stream multi-turn chat (returns SSE events: thought -> generated_sql -> data_result -> chart_result -> final_response):
curl -N -X POST http://127.0.0.1:8080/v1/chat/stream \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Break that down by month for the past year and plot a chart.",
    "conversation_id": "conv-001",
    "agent_id": "sales_analytics_agent"
  }'

# D. Querying Looker: Configure CA_DATASOURCE_TYPE=looker and LOOKER_CA_ENGINE=gcp_ca_api|looker_api in .env
#    Pass the user's Looker OAuth token strictly via the X-Looker-Token HTTP header:
curl -N -X POST http://127.0.0.1:8080/v1/chat/stream \
  -H "Content-Type: application/json" \
  -H "X-Looker-Token: <user-looker-oauth-token>" \
  -d '{
    "question": "What is total revenue by category?",
    "conversation_id": "looker-conv-1"
  }'
```

### 3. Production Deployment (`Terraform` + `Cloud Build` / `Cloud Run`)
```bash
# Step 1: Provision least-privilege IAM Service Account, Secret Manager, BigQuery `conversation_logs`, and Cloud Run
make tf-init
make tf-apply PROJECT_ID=your-gcp-project-id REGION=us-central1

# Step 2: Run CI/CD build, test, and Cloud Run deployment
make deploy-cloudrun PROJECT_ID=your-gcp-project-id
```

---

## Configuration Boundaries: `.env` vs. HTTP Headers vs. Request Payloads

To prevent prompt-injection overrides and credential leaks in request logs, Option 2 enforces a strict 4-way separation of concerns:

| Layer | What Lives Here | Purpose |
| :--- | :--- | :--- |
| **1. Environment Variables (`.env` / `app/config.py`)** | `GCP_PROJECT_ID`, `GCP_LOCATION`, `CA_DATASOURCE_TYPE` (`bigquery`\|`looker`), `LOOKER_CA_ENGINE` (`gcp_ca_api`\|`looker_api`), `CA_DEFAULT_MODE` (`stateful`\|`stateless_agent`\|`inline`), `CA_CONTEXT_VERSION` (`STAGING`\|`PUBLISHED`), `CA_THINKING_MODE` (`THINKING`\|`FAST`), `CA_SYSTEM_INSTRUCTION`, `CA_ENABLE_PYTHON_ANALYSIS`, `BQ_MAX_BILLED_BYTES`, `BQ_TABLES`, `LOOKER_*`, `DB_PARAMETERIZED_SECURE_VIEWS_ONLY`, `ENABLE_BQ_LOGGING`, `ENABLE_MODEL_ARMOR`, `RATE_LIMIT_REQUESTS_PER_MINUTE` | Server-side infrastructure, data source routing, system prompt guardrails, and cost caps that end-user chat clients cannot override. |
| **2. HTTP Headers** | `Authorization: Bearer <google-oauth-token>`, `X-Looker-Token: <looker-oauth-token>`, `X-Request-Id` | Per-user OAuth credentials for BigQuery RLS/CLS and Looker `access_filter` enforcement (never passed in JSON request bodies). |
| **3. Admin Agent Provisioning (`POST /v1/agents`)** | `agent_id`, `display_name`, `description`, `system_instruction_yaml`, `example_queries`, `publish_to_prod` | Data steward authoring of cloud-persisted `DataAgent` instructions and golden SQL examples. |
| **4. User Chat Requests (`POST /v1/chat/stream` & `POST /v1/chat`)** | `question` *(required)*, `conversation_id` *(required)*, `agent_id` *(optional)*, `thinking_mode` *(optional: `"FAST"`\|`"THINKING"`)* | Minimal per-turn user chat payload for streaming SSE (`/v1/chat/stream`) or aggregated JSON (`/v1/chat`). |

---

## Production Pillars: Performance, Security, Memory & Observability

* **Performance (`app/core/cache.py` & SSE Tuning):**
  * Configures `X-Accel-Buffering: no`, `Cache-Control: no-cache`, `--min-instances=1`, and `--no-cpu-throttling` on Cloud Run for sub-second Time-to-First-Token (TTFT).
* **Security (`app/security/middleware.py`):**
  * **Per-Principal Sliding-Window Rate Limiting** (`RATE_LIMIT_REQUESTS_PER_MINUTE=60`) with `X-Goog-Authenticated-User-Email` (IAP) and `Authorization` header extraction.
  * **Google Cloud Model Armor Integration** (`ENABLE_MODEL_ARMOR=true`, `sanitizeUserPrompt`) + fast local prompt-injection heuristics.
  * **Per-User Identity Pass-Through** for BigQuery RLS/CLS and Looker `access_filter` enforcement.
* **Memory (`app/memory.py` — 100% Native CA API):**
  * Supports all 3 CA API memory modes with zero external database dependencies: **Mode 1 (`stateful`)** via `ConversationReference` in `locations/global` (or `/api/4.0/conversations/*`), **Mode 2 (`stateless_agent`)** regional sliding window, and **Mode 3 (`inline`)**.
* **Observability (`app/observability/telemetry.py` & `app/bq_logger.py`):**
  * **Dual-Export OpenTelemetry Distributed Tracing (`init_tracing`)** to local team and central governance projects.
  * Structured Google Cloud Logging JSON with `logging.googleapis.com/trace` correlation and live P50/P95 route latency metrics at `GET /metrics`.
  * Asynchronous BigQuery conversation telemetry (`conversation_logs.interaction_logs`) and automated LookML gap detection (`conversation_logs.lookml_gaps`).

