# Technical Design Document (TDD): Conversational Analytics API Backend (Option 2)

> **Architecture Track:** **Option 2 (Direct Conversational Analytics API Backend)**  
> **Reference Implementation:** `templates/option-2-ca-api-backend/`  
> **Key Architectural Boundary:** This design intentionally uses **zero `google-adk`, zero Firestore, and zero direct Knowledge Catalog API/MCP calls from the backend**. Google Cloud's managed Conversational Analytics API (`geminidataanalytics.googleapis.com`) and Looker 4.0's Native Conversational Analytics endpoint (`/api/4.0/conversational_analytics/chat`) act as the complete agent reasoning, query generation, chart rendering, multi-turn conversation memory (`ConversationReference`), and **background Knowledge Catalog resolution engine**.

---

## 1. Executive Summary & Dual-Engine Architecture

### 1.1 Purpose & When to Select Option 2
**Option 2** is designed for engineering teams that want to embed governed conversational analytics (natural language to SQL/Looker queries, interactive **Vega-Lite** charts, and Python code interpreter insights) directly into a custom web application, customer/supplier portal, Slack bot, or Microsoft Teams app **without** building or maintaining a custom multi-agent orchestration framework (`google-adk`), custom Knowledge Catalog MCP toolsets, or an external session/vector database (Firestore).

| Architectural Dimension | Option 2 (Direct CA API Backend) | Option 3 (Custom ADK Multi-Agent Backend) |
| :--- | :--- | :--- |
| **Agent Reasoning Loop** | **Managed by Google Cloud / Looker CA API** (`DataChatServiceAsyncClient.chat`) | Self-hosted `google-adk` `Runner` (`root_agent`, `looker_agent`, `query_agent`, `visualization_agent`) |
| **Multi-Turn Memory** | **100% Native CA API `ConversationReference`** (`projects/*/locations/global/conversations/*` or `/api/4.0/conversations/*`). **No Firestore.** | Two-Tier Firestore Native (`adk_sessions` + 768-dim KNN vector `users/{uid}/memories`) or Vertex AI Memory Bank |
| **Knowledge Catalog Integration** | **Automatic Background Resolution by the `chat` Endpoint**: The managed CA API `chat` (and `queryData`) service automatically reads Knowledge Catalog table/column metadata, Data Insights, Business Glossaries, and Context Sets in the background. **Zero Knowledge Catalog API or MCP calls from your backend.** | **On-Demand Agentic MCP & Tool Calls**: Custom agents explicitly call `Knowledge Catalog MCP` (`https://dataplex.googleapis.com/mcp`) / `lookupContext` API + `Looker MCP` (`https://<LOOKER>/mcp`) |
| **Chart Generation** | **Native Vega-Lite v5 JSON** streamed directly by the CA API (`ChartResult`) | Custom **Apache ECharts** (`generate_echarts_config`) & **Vega-Lite** via `visualization_agent` |
| **Telemetry & Observability** | **Managed CA AgentOps (GA — Zero Instrumentation)** across BigQuery Studio (`Agents > Monitoring`) & Cloud Trace + Dual-Export Container OpenTelemetry (`init_tracing`) & **LookML Gap Logger** (`app/bq_logger.py`) | Full 4-Pillar AgentOps (`.evalset.json` sync, Dual-Export Cloud Trace, `BigQueryAgentAnalyticsPlugin` 22 views, `LoggingPlugin`) |

### 1.2 Supported Analytics Engines (`LOOKER_CA_ENGINE=gcp_ca_api | looker_api`)
`templates/option-2-ca-api-backend` supports both official Conversational Analytics API engines behind unified `POST /v1/chat/stream` (SSE) and `POST /v1/chat` (JSON) endpoints. When using **Looker** as a data source (`CA_DATASOURCE_TYPE=looker`), operators configure `LOOKER_CA_ENGINE` in `.env`:
1. **Engine 1 — Google Cloud Conversational Analytics API (`LOOKER_CA_ENGINE=gcp_ca_api` $\rightarrow$ `geminidataanalytics.googleapis.com` via `app/agent_manager.py` & `app/streaming.py`):**
   - Connects to **BigQuery**, **Looker Explores** (up to 5 Explores per Data Agent via `LookerExploreReferences` + `ChatRequest.credentials`), **Looker Studio**, **AlloyDB**, **Cloud SQL**, and **Spanner**.
2. **Engine 2 — Native Looker 4.0 Conversational Analytics API (`LOOKER_CA_ENGINE=looker_api` $\rightarrow$ `/api/4.0/conversational_analytics/chat`, API `4.0.26.24` via `app/looker_native_ca.py` & `stream_looker_native_chat_sse`):**
   - Streams incrementally via `httpx.AsyncClient.stream("POST", ...)` against `/api/4.0/conversational_analytics/chat` (supporting `thinking_mode`: `"FAST"` default | `"THINKING"`, Explore & Dashboard Agents, Python Code Interpreter `AnalysisMessage` blocks, and Looker Explore deep-link URLs) and exposes all **21** official Looker 4.0.26.24 `ConversationalAnalytics` endpoints under `/v1/looker-native/*` (plus `POST /v1/looker-native/chat/stream`), inheriting native Looker `user_attributes`, row-level `access_filter`, and `access_grant` rules while emitting the exact same SSE events (`thought`, `progress`, `schema_resolved`, `data_query`, `generated_sql`, `data_result`, `analysis`, `chart_result`, `final_response`).
   - **Mandatory Turn Persistence (`LOOKER_AUTO_PERSIST_MESSAGES=true`):** Because Looker's `POST /api/4.0/conversational_analytics/chat` endpoint does **not** auto-persist messages, `stream_looker_native_chat_sse` automatically persists the user prompt and all non-error `ChatMessage` system responses via `POST /api/4.0/conversations/{conversation_id}/messages` (`WriteConversationMessages`) upon stream completion so multi-turn memory is preserved natively inside Looker.

---

## 2. High-Level System Architecture & Request Lifecycle

```mermaid
flowchart LR
    Client["Custom Web UI / Slack / Teams\n(+ Authorization Bearer / X-Looker-Token)"] -->|"POST /v1/chat/stream\n{question, conversation_id}"| Middleware["FastAPI Middleware\n(Rate Limiter + Model Armor)"]
    
    Middleware --> Router["CA API Router\n(app/main.py)"]
    
    Router -->|"1a. Google Cloud CA API\n(+ ConversationReference)"| GCP_CA["Google Cloud CA API\n(geminidataanalytics.googleapis.com)"]
    Router -->|"1b. Native Looker 4.0 CA API"| Looker_CA["Looker 4.0 Native CA API\n(/api/4.0/conversational_analytics/chat)"]
    
    GCP_CA -.->|"2. Automatic Background Resolution\n(Zero Backend Code)"| KC["Google Cloud Knowledge Catalog\n(Glossaries, Data Insights, Context Sets)"]
    
    GCP_CA -->|"3. Executes Governed SQL / LookML\n+ Streams Vega-Lite Spec"| Sources["BigQuery / Looker / AlloyDB / Spanner"]
    Looker_CA -->|"3. Executes LookML Query"| Sources
    
    GCP_CA -.->|"4a. Managed CA AgentOps (GA)\n(Zero Instrumentation, Privacy-Safe)"| AgentOps["BigQuery Studio Agents Monitoring\n+ Cloud Trace + Linked BQ Dataset"]
    Router -.->|"4b. Async Container Trace Spans"| Trace["Cloud Trace\n(Dual-Export: Local & Central)"]
    Router -.->|"5. Opt-In Interaction & Gap Logs"| Gap["BigQuery conversation_logs\n(app/bq_logger.py)"]
```

### 2.1 Core FastAPI Endpoints & Configuration Separation (`app/main.py` & `app/config.py`)
* **Server Environment Config (`.env` / `app/config.py`)**: Controls `CA_DATASOURCE_TYPE` (`bigquery`|`looker`), `LOOKER_CA_ENGINE` (`gcp_ca_api`|`looker_api`), `LOOKER_AUTO_PERSIST_MESSAGES` (`true`|`false`), `CA_DEFAULT_MODE` (`stateful`|`stateless_agent`|`inline`), `CA_THINKING_MODE` (`THINKING`|`FAST`), `CA_SYSTEM_INSTRUCTION`, `CA_ENABLE_PYTHON_ANALYSIS`, `BQ_MAX_BILLED_BYTES`, `LOOKER_ENABLE_DEV_MODE`, and `DB_PARAMETERIZED_SECURE_VIEWS_ONLY`.
* **HTTP Headers**: Per-user OAuth tokens are passed strictly via `Authorization: Bearer <google-token>` and `X-Looker-Token: <looker-token>` (never in JSON request bodies).
* `GET /healthz` & `GET /metrics`: Liveness probe and live P50/P95 route latency histograms.
* `POST /v1/agents`, `GET /v1/agents`, `DELETE /v1/agents/{agent_id}`, `POST /v1/agents/{agent_id}/share`: Admin provisioning endpoints to create, update, list, or IAM-share a cloud-persisted `DataAgent` (`DataAgentServiceClient`) with authored `system_instruction_yaml`, `example_queries`, and BigQuery/Looker `DatasourceReferences`.
* `POST /v1/conversations`, `GET /v1/conversations/{id}/messages`, `DELETE /v1/conversations/{id}`: Manages persistent multi-turn `Conversation` resources in Google Cloud (`projects/{project}/locations/global/conversations/{conversation_id}`).
* `POST /v1/chat/stream` & `POST /v1/chat`: Accept `{question, conversation_id, agent_id?, thinking_mode?}` and either stream Server-Sent Events (SSE) in real time or return an aggregated JSON response.
* `POST /v1/db/query-data`: Calls `v1beta:queryData` for operational databases (`AlloyDB`, `Spanner`, `Cloud SQL`) with server-enforced `DB_PARAMETERIZED_SECURE_VIEWS_ONLY=true`.
* `/v1/looker-native/*`: All **21** official Looker API `4.0.26.24` `ConversationalAnalytics` endpoints (Explore & Dashboard Agents, LookML UDD export, Golden Queries, Conversations, Messages & Responses, and JSON + SSE streaming Chat at `/v1/looker-native/chat` and `/v1/looker-native/chat/stream`).

---

## 3. Real-Time SSE Streaming Contract & Native Vega-Lite Charts

When a frontend calls `POST /v1/chat/stream`, `stream_chat_sse` (`app/streaming.py`) iterates over the streaming `ChatMessage` chunks from `DataChatServiceAsyncClient.chat()`, filters out internal Looker `_sample_values` helper queries, recursively converts `proto-plus` `MapComposite` objects into plain JSON dicts, and emits normalized SSE events:

```json
{"event": "thought", "data": {"text": "Resolving revenue and product category fields from order_items and products..."}}
{"event": "generated_sql", "data": {"sql": "SELECT category, SUM(sale_price) AS revenue FROM `bigquery-public-data.thelook_ecommerce.order_items` GROUP BY 1"}}
{"event": "data_result", "data": {"name": "revenue_by_category", "row_count": 2, "rows": [{"category": "Outerwear & Coats", "revenue": 1420500.0}, {"category": "Jeans", "revenue": 2190300.0}]}}
{"event": "chart_result", "data": {"vega_lite_spec": {"$schema": "https://vega.github.io/schema/vega-lite/v5.json", "mark": "bar", "encoding": {"x": {"field": "category"}, "y": {"field": "revenue"}}}}}
{"event": "final_response", "data": {"text": "Jeans led net revenue with $2.19M, followed by Outerwear & Coats at $1.42M."}}
```

---

## 4. Data Agent Context Modes & Background Knowledge Catalog Resolution

### 4.1 Published Context (`DataAgentContext`) vs. Inline Context (`InlineContext`)
`app/memory.py` supports all three official CA API context binding modes:
1. **Mode 1 — Stateful (`stateful`):** References a cloud-persisted `ConversationReference` (`projects/{project}/locations/global/conversations/{conversation_id}`) + `DataAgentContext`.
2. **Mode 2 — Stateless Published Agent (`stateless_agent`):** References a versioned `DataAgentContext` (`STAGING` or `PUBLISHED`) and replays a bounded sliding window of prior messages.
3. **Mode 3 — Stateless Inline Context (`inline`):** Passes `DatasourceReferences` (`bq.table_references` or `looker.explore_references`), `system_instruction`, and optional dynamic `ExampleQuery` pairs per request.

### 4.2 How Knowledge Catalog Works in Option 2 (Zero Backend API/MCP Calls)
Unlike Option 3 (where custom `google-adk` agents must explicitly call Knowledge Catalog MCP or `lookupContext`), **in Option 2 the Conversational Analytics API `chat` endpoint automatically resolves Knowledge Catalog metadata in the background**:
* When data stewards publish table/column descriptions, **BigQuery Data Insights**, **Business Glossaries**, or **Knowledge Studio Context Sets** in Google Cloud Knowledge Catalog (via `templates/option-1-ootb-setup/`), the managed `DataChatService.chat` and `queryData` endpoints automatically consume that context under the caller's IAM identity.
* Additionally, `geminidataanalytics.Context` natively supports structured `glossary_terms` and `schema_relationships` fields directly on the `DataAgent` definition.

---

## 5. Native CA API Conversation Memory (`ConversationReference` — Zero Firestore)

Unlike Option 3 (which self-hosts an ADK `Runner` and stores sessions/vectors in Firestore), **Option 2 delegates all conversation memory natively to the Conversational Analytics API (`app/memory.py`)**:

| Memory Mode | Configuration (`CA_DEFAULT_MODE`) | How Multi-Turn Context Is Persisted | Retention & Deletion Policy |
| :--- | :--- | :--- | :--- |
| **1. Stateful Cloud-Managed Mode (Recommended)** | `CA_DEFAULT_MODE=stateful` | Backend passes `ConversationReference(conversation="projects/{p}/locations/global/conversations/{id}")` for GCP CA API (Google Cloud auto-appends each turn), or Looker `/api/4.0/conversations/{id}` with automatic post-turn `POST /api/4.0/conversations/{id}/messages` persistence (`LOOKER_AUTO_PERSIST_MESSAGES=true`) for Native Looker 4.0. | Retained by Google Cloud until **365 days of inactivity** or explicit `DELETE /v1/conversations/{id}` (`delete_conversation`) / `DELETE /v1/looker-native/conversations?id=...`. |
| **2. Stateless Client-Managed Mode** | `CA_DEFAULT_MODE=stateless_agent` or `inline` | Backend sends the prior turn array in `messages` along with `DataAgentContext` or `InlineContext`. | Zero server-side conversation storage in Google Cloud (`roles/geminidataanalytics.dataAgentStatelessUser`). |

---

## 6. Security, Per-User RLS/CLS Enforcement & Model Armor

1. **Per-User OAuth Token Propagation (`Authorization: Bearer` & `X-Looker-Token`):**
   - When the frontend forwards the caller's Google Cloud OAuth access token in `Authorization: Bearer <token>`, `app/auth.py` constructs `DataChatServiceAsyncClient(credentials=Credentials(token=user_oauth_token))` so BigQuery Row-Level Security (`SESSION_USER()`), Column-Level Policy Tags, and Knowledge Catalog permissions are evaluated strictly as the end user.
   - For Looker Explores, top-level `ChatRequest.credentials` (`OAuthCredentials.TokenBased` for OAuth tokens or `OAuthCredentials.SecretBased` for Looker API keys) enforce Looker `access_filter` and `access_grant` rules.
2. **Google Cloud Model Armor (`app/security/middleware.py`):**
   - Screens incoming user prompts (`screen_prompt_with_model_armor`) against prompt injection, jailbreaks, and sensitive data leaks before calling the CA API.
3. **Sliding-Window Rate Limiting (`app/security/middleware.py`):**
   - Protects the CA API quota (default 300 QPM for `Chat`) with per-principal sliding-window rate limiting (`60 req/min`).

---

## 7. Observability: Managed CA AgentOps (GA), Dual-Export Cloud Trace & LookML Gap Loop

Option 2 combines **Google Cloud's Generally Available (GA) Conversational Analytics AgentOps** with container-level OpenTelemetry and opt-in LookML gap logging:

### 7.1 Layer 1: Managed Conversational Analytics AgentOps (GA — Zero Code Instrumentation)
Every request sent through the Conversational Analytics API (`geminidataanalytics.googleapis.com`) and Looker Conversational Analytics (Looker 26.12+) is automatically instrumented by Google Cloud's native **CA AgentOps** pipeline (`https://docs.cloud.google.com/bigquery/docs/create-data-agents#monitor_agents_and_conversations`):
1. **Agent Owners — Out-of-the-Box Monitoring Dashboard (`BigQuery Studio > Agents > Monitoring`):**
   - Tracks total active agents, unique/weekly active users, conversation volume, top agents, top knowledge sources, top users by question volume, daily estimated token usage, BigQuery bytes/slots billed, answer success rates, and turn latency trends across API-driven and UI-driven agents.
2. **Platform Engineers & Admins — Cloud Trace Execution Spans & Cloud Monitoring Alerting:**
   - Step-by-step execution traces in **Cloud Trace Explorer** isolate turn latency across internal Conversational Analytics stages (metadata resolution, LLM reasoning, and SQL execution) alongside **Cloud Monitoring** metrics for proactive alerting on latency spikes, error rates, and quota pressure.
3. **FinOps Teams — Cloud Trace Linked BigQuery Dataset & TCO Attribution (Token Billing Readiness):**
   - By creating a **BigQuery Linked Dataset** on the Cloud Trace storage bucket, FinOps teams retain telemetry beyond the default 30-day window and join trace spans directly with `INFORMATION_SCHEMA.JOBS` to attribute both token consumption and BigQuery slot/byte compute costs across business units, users, and custom labels ahead of commercial Conversational Analytics token billing (**effective January 1, 2027**; Trial SKUs carry a 100% promotional discount until then).
4. **Enterprise Privacy-by-Design Guarantee:**
   - Managed CA AgentOps **strips all Customer Core Content**—raw user prompts, internal LLM reasoning text, generated SQL, and query result rows are **never** written to Cloud Monitoring or Cloud Trace. The pipeline enforces VPC Service Controls (VPC-SC), least-privilege IAM, and fail-closed Organization Policy checks.
5. **Required Read-Only IAM Roles for Monitoring Viewers (`infra/terraform/main.tf`):**
   - Principals viewing the **Agents Monitoring Dashboard** require five read-only roles (`https://docs.cloud.google.com/bigquery/docs/create-data-agents#required_roles_and_permissions`): `roles/geminidataanalytics.viewer`, `roles/monitoring.viewer`, `roles/cloudtrace.user`, `roles/logging.viewer`, and `roles/cloudaicompanion.user`.

### 7.2 Layer 2: Container-Level OpenTelemetry & Opt-In Turn/Gap Logging (`app/observability/` & `app/bq_logger.py`)
1. **Dual-Export OpenTelemetry Distributed Tracing (`app/observability/telemetry.py`):**
   - `init_tracing(service_name)` attaches up to two `CloudTraceSpanExporter` processors to the FastAPI container (`GCP_PROJECT_ID` for local team debugging and `CENTRAL_TRACE_PROJECT_ID` for central SRE governance).
2. **Trace-Correlated Structured JSON Logging (`app/observability/telemetry.py`):**
   - Formats all container logs as single-line JSON with `logging.googleapis.com/trace` correlation and exposes live P50/P95 route latency histograms at `GET /metrics`.
3. **Opt-In Turn-Level Audit & LookML Semantic Gap Logger (`app/bq_logger.py`):**
   - Because managed CA AgentOps strips Customer Core Content by design, teams that explicitly require full prompt/SQL audit trails or unanswered question capture (`POST /v1/logs/gap`) stream records into their own governed BigQuery dataset (`conversation_logs.lookml_gaps`) or enable Conversational Analytics Conversation Logging.

---

## 8. Terraform IaC, Cloud Run Deployment & CI/CD

### 8.1 Repository Structure (`templates/option-2-ca-api-backend/`)
```text
templates/option-2-ca-api-backend/
├── app/
│   ├── main.py                  # Stateless FastAPI application & 30 REST/SSE endpoints
│   ├── config.py                # Pydantic Settings (no google-adk, no firestore, no custom KC client)
│   ├── agent_manager.py         # Cloud DataAgent CRUD & IAM policy management
│   ├── auth.py                  # Per-user OAuth pass-through & Looker TokenBased/SecretBased credentials
│   ├── bq_logger.py             # BigQuery audit logger (`interaction_logs`, `lookml_gaps`)
│   ├── db_query.py              # Operational DB `queryData` (`AlloyDB`, `Spanner`, `Cloud SQL`)
│   ├── evaluator.py             # Gemini LLM-as-a-Judge evaluation suite (`/v1/tests/evaluate`)
│   ├── looker_native_ca.py      # All 21 Native Looker 4.0 ConversationalAnalytics endpoints
│   ├── memory.py                # Native CA API Stateful (`ConversationReference`), Stateless & Inline context manager
│   ├── streaming.py             # SSE event parser (`thought`, `generated_sql`, `chart_result`)
│   ├── core/
│   │   └── cache.py             # Thread-safe TTL + LRU cache for DataAgent metadata & auth tokens
│   ├── observability/
│   │   └── telemetry.py         # Dual-Export OpenTelemetry Cloud Trace (`init_tracing`), JSON logs & `/metrics`
│   └── security/
│       └── middleware.py        # Sliding-window rate limiter, IAP/JWT principal extraction & Model Armor screening
├── deploy/
│   ├── cloudbuild.yaml          # CI/CD pipeline (unit tests -> Artifact Registry -> Cloud Run)
│   └── cloudrun-service.yaml    # Production Cloud Run v2 YAML (--min-instances=1, --no-cpu-throttling, Secret Manager)
├── infra/terraform/
│   └── main.tf                  # Cloud Run v2, Secret Manager & least-privilege IAM
├── tests/
│   ├── test_looker_native_ca.py
│   └── test_streaming_and_memory.py
├── Dockerfile
├── Makefile
└── pyproject.toml
```

### 8.2 Deployment Commands
```bash
# 1. Local Development (auto-creates .venv and .env)
make dev

# 2. Production Deployment via Terraform + Cloud Build
make tf-init
make tf-apply PROJECT_ID=my-ca-api-project REGION=us-central1
make deploy-cloudrun PROJECT_ID=my-ca-api-project
```
