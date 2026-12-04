---
type: Service
title: Native Looker 4.0 ConversationalAnalytics REST API
description: Complete reference and implementation guide for consuming Option 2 via Looker's native 4.0.26.24 ConversationalAnalytics API (/agents, /golden_queries, /conversations, /messages, /agents/lookml, and streaming /conversational_analytics/chat with mandatory turn persistence).
tags: [option-2, looker-api, conversational-analytics, golden-queries, lookml, agents, dashboard-agents, conversations, streaming]
status: stable
generated: { by: jetski/gemini-2.5-pro, at: 2026-11-26T14:10:00Z }
verified: { by: human:architecture-board, at: 2026-11-26T14:10:00Z }
stale_after: 2027-05-26T00:00:00Z
sources:
  - id: looker-ca-api-40
    resource: https://docs.cloud.google.com/looker/docs/reference/looker-api/latest/methods/ConversationalAnalytics
    title: "Looker API 4.0.26.24 Reference — ConversationalAnalytics Methods"
    author: google-cloud-docs/1.0
    last_modified: 2026-11-20T00:00:00Z
  - id: looker-ca-best-practices
    resource: https://docs.cloud.google.com/looker/docs/best-practices/ca-apis-in-looker-api-best-practices
    title: "Best practices for using the ConversationalAnalytics API endpoints in Looker's API"
    author: google-cloud-docs/1.0
    last_modified: 2026-11-20T00:00:00Z
  - id: looker-ca-demo
    resource: https://github.com/looker-open-source/ca-demos-and-tools
    title: "Looker Conversational Analytics API Reference Demo (looker-api-ca-demo)"
    author: looker-open-source/1.0
    last_modified: 2026-11-18T00:00:00Z
  - id: ca-looker-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-looker
    title: Define data agent context for Looker data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-integration
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/integration-patterns
    title: Integration patterns and scaling strategies
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Native Looker 4.0 `ConversationalAnalytics` REST API

## Overview

In **Option 2**, applications can consume Conversational Analytics through **two distinct API surfaces**:[^ca-integration][^looker-ca-api-40]

1. **Google Cloud Conversational Analytics API (`geminidataanalytics.googleapis.com`)**: Google Cloud-native gRPC/REST service (`DataAgentService`, `DataChatService`, `DataA2AService`) that orchestrates across BigQuery, Looker, and Cloud Databases (`AlloyDB`, `Spanner`, `Cloud SQL`) using Google Cloud IAM.[^ca-integration]
2. **Native Looker 4.0 `ConversationalAnalytics` API (`/api/4.0/...`, Version `4.0.26.24`)**: Looker-hosted REST endpoints that mirror the Looker Conversational Analytics UI—managing **Looker-native Explore & Dashboard Agents**, **Looker Conversations & Messages**, **Looker Golden Queries** (backed by canonical Explore URLs), **Python Code Interpreter (`code_interpreter`)**, **User-Defined Agent (UDD) LookML exports**, and **streaming chat** directly inside the Looker instance.[^looker-ca-api-40][^looker-ca-best-practices]

---

## When to Use Google Cloud CA API vs. Native Looker 4.0 CA API

| Architectural Dimension | Google Cloud CA API (`geminidataanalytics.googleapis.com`) | Native Looker 4.0 CA API (`/api/4.0/conversational_analytics/*`) |
|---|---|---|
| **Primary Data Sources** | Multi-source: BigQuery + Looker + AlloyDB + Spanner + Cloud SQL[^ca-integration] | Looker-exclusive: Explore Agents (up to 5 `model` + `explore` pairs) and **Dashboard Agents** (`dashboard_id` + `project_name`)[^looker-ca-api-40] |
| **Agent Storage & UI Sync** | Stored in GCP (`projects/{p}/locations/{l}/dataAgents/{id}`); not visible in Looker UI | Stored directly in Looker; visible in Looker **Conversational Analytics** UI and exportable to **LookML** (`GET /agents/lookml/{agent_id}`)[^looker-ca-api-40] |
| **Golden Queries Format** | Structured `LookerQuery` fields/filters (`LookerGoldenQuery`) in agent context[^ca-looker-context] | First-class `/api/4.0/golden_queries` entities (max 50/agent) where `answer` is a full **Looker Explore URL** (`?qid=...` or `/x/...`) linked via `golden_query_ids`[^looker-ca-api-40] |
| **Code Interpreter (Python)** | Enabled via `ConversationOptions.analysis.python.enabled` | Explicitly controllable per agent via `"code_interpreter": true` on `POST /agents` and `PATCH /agents/{agent_id}`; emits `AnalysisMessage` blocks[^looker-ca-api-40] |
| **Thinking Mode** | `ChatRequest.thinking_mode` (`FAST` default for Looker sources when omitted, or `THINKING`) | `ConversationalAnalyticsChatRequest.thinking_mode` (`"FAST"` default when omitted, or `"THINKING"`)[^looker-ca-best-practices] |
| **Multi-Turn Persistence** | Automatic in Stateful mode (`ConversationReference`); manual array replay in Stateless mode | **Manual persistence required**: `POST /conversational_analytics/chat` does **not** auto-persist turns; callers **must** call `POST /conversations/{id}/messages` after each turn[^looker-ca-best-practices][^looker-ca-demo] |
| **Authentication & Governance** | Google Cloud IAM + Looker `Credentials` payload[^ca-integration] | Native Looker OAuth (`Authorization: Bearer <token>`) or API3 login (`POST /api/4.0/login` $\rightarrow$ `Authorization: token <token>`); inherits Looker Roles, Model Sets, and `access_filter` RLS[^looker-ca-api-40][^looker-ca-demo] |

---

## Complete Catalog of the 21 Native Looker 4.0.26.24 Endpoints

All 21 endpoints are grouped under the Looker API 4.0 `ConversationalAnalytics` tag:[^looker-ca-api-40]

### 1. Agents Management (`/agents` — 6 Endpoints)

| Method & Path | Operation ID | Purpose & Key Parameters |
|---|---|---|
| `GET /api/4.0/agents/search` | `search_agents` | Search Looker Agents by `id`, `name`, `description`, `created_by_user_id`, `category` (`conversation`, `dashboard`), `dashboard_id`, `project_name`, `primary_agent_id`, `not_owned_by`, `deleted`, `filter_or`, `fields`, `limit`, `offset`, `sorts`.[^looker-ca-api-40] |
| `POST /api/4.0/agents` | `create_agent` | Create an Explore or Dashboard Agent. Required: `name`, `description`, `sources` (`[{"model": "...", "explore": "..."}]`). Optional: `category`, `dashboard_id` (UDD numeric/slug or `model::dashboard`), `project_name`, `code_interpreter` (`bool`), `context.instructions`, `golden_query_ids` (`int[]`), `workflow_params`.[^looker-ca-api-40] |
| `GET /api/4.0/agents/{agent_id}` | `get_agent` | Fetch full definition of a Looker Agent by `agent_id`, including resolved `golden_queries[]`, `is_lookml`, `lookml_agent_id`, and `content_metadata_id`.[^looker-ca-api-40] |
| `PATCH /api/4.0/agents/{agent_id}` | `update_agent` | Partially update Agent instructions, sources, `dashboard_id`, `code_interpreter`, `golden_query_ids`, or soft-delete state (`deleted`).[^looker-ca-api-40] |
| `DELETE /api/4.0/agents` | `delete_agent` | Delete one or more Agents via query parameter **`id`** (single ID or comma-separated list of IDs). Returns `204 No Content`.[^looker-ca-api-40] |
| `GET /api/4.0/agents/lookml/{agent_id}` | `agent_lookml` | **Get LookML of a UDD Agent**: Returns `AgentLookml` (`{"agent_id": "...", "lookml": "..."}`) to export a UI/API-created User-Defined Agent into declarative LookML for Git version control.[^looker-ca-api-40] |

#### `POST /api/4.0/agents` Request Body Schema (Explore or Dashboard Agent)
```json
{
  "name": "Executive Revenue Agent",
  "description": "Answers global revenue, margin, and cohort retention questions.",
  "category": "conversation",
  "code_interpreter": true,
  "context": {
    "instructions": "Always use net_revenue rather than gross_sales for executive summaries. Exclude cancelled orders."
  },
  "sources": [
    {
      "model": "thelook_ecommerce",
      "explore": "order_items"
    }
  ],
  "golden_query_ids": [101, 102],
  "dashboard_id": null,
  "project_name": null
}
```
> For **Dashboard Agents** (`category: "dashboard"`), pass `dashboard_id` (UDD numeric/slug ID or `model::dashboard` for LookML dashboards) and optionally `project_name` to disambiguate LookML dashboards across projects.[^looker-ca-api-40]

---

### 2. Golden Queries Management (`/golden_queries` — 3 Endpoints)

Unlike the Google Cloud CA API (which embeds `LookerGoldenQuery` structs inline), the Native Looker API manages Golden Queries as reusable first-class entities whose `answer` is a **full Looker Explore URL** (e.g., `https://<instance>/explore/model/view?qid=...` or `https://<instance>/x/...`, matching the same Looker instance hostname) and links them to agents via `golden_query_ids` (up to **50** active + inactive golden queries per agent).[^looker-ca-api-40]

> **Note:** Looker API 4.0.26.24 exposes **3** Golden Query endpoints (`create`, `update`, `delete`)—there is no standalone search/get endpoint; inspect an agent's golden queries via `GET /api/4.0/agents/{agent_id}` (`golden_queries[]`). The `is_active` field on `GoldenQuery` is **read-only** and automatically toggled by Looker based on Explore authorization.[^looker-ca-api-40]

| Method & Path | Operation ID | Purpose & Key Parameters |
|---|---|---|
| `POST /api/4.0/golden_queries` | `create_golden_query` | Create a Golden Query with `questions` (`string[]` of natural language variations) and `answer` (`string`, full Looker Explore URL).[^looker-ca-api-40] |
| `PATCH /api/4.0/golden_queries/{golden_query_id}` | `update_golden_query` | Update `questions` or `answer` Explore URL for `golden_query_id`.[^looker-ca-api-40] |
| `DELETE /api/4.0/golden_queries/{golden_query_id}` | `delete_golden_query` | Delete a Golden Query by path parameter `golden_query_id` (integer). Returns `204 No Content`.[^looker-ca-api-40] |

#### `POST /api/4.0/golden_queries` Request Body Schema
```json
{
  "questions": [
    "What was our net revenue by product category last month?",
    "Show monthly net sales broken down by category"
  ],
  "answer": "https://your-instance.looker.com/explore/thelook_ecommerce/order_items?qid=QzlxU6GEfWI73OmiLUjOzA"
}
```

---

### 3. Conversations Management (`/conversations` — 5 Endpoints)

Looker persists multi-turn conversation threads natively on the instance, scoped strictly to the authenticated Looker user:[^looker-ca-api-40]

| Method & Path | Operation ID | Purpose & Key Parameters |
|---|---|---|
| `GET /api/4.0/conversations/search` | `search_conversations` | Search caller-owned conversations by `id`, `name`, `agent_id` (accepts `"null"` or `"not null"`), `category` (`"explore"`, `"dashboard"`, or `"explore,dashboard"`; omitted returns Explore conversations only), `deleted`, `filter_or`, `fields`, `limit`, `offset`, `sorts`.[^looker-ca-api-40] |
| `POST /api/4.0/conversations` | `create_conversation` | Create a new conversation. Required: `name`. Optional: `agent_id` (or ad-hoc `sources`: `[{"model": "...", "explore": "..."}]`), `category`, `deleted`.[^looker-ca-api-40] |
| `GET /api/4.0/conversations/{conversation_id}` | `get_conversation` | Retrieve metadata, bound sources/agent (`conversation_agent`), and saved `messages[]`.[^looker-ca-api-40] |
| `PATCH /api/4.0/conversations/{conversation_id}` | `update_conversation` | Rename a conversation, update `agent_id` / `sources`, or soft-delete (`"deleted": true`).[^looker-ca-api-40] |
| `DELETE /api/4.0/conversations` | `delete_conversation` | Delete one or more conversations via query parameter **`id`** (single ID or comma-separated list of IDs). Returns `204 No Content`.[^looker-ca-api-40] |

---

### 4. Conversation Messages & Agent Responses (`/conversations/{conversation_id}/messages` — 6 Endpoints)

Fine-grained CRUD and inspection over every user prompt and system response inside a Looker conversation:[^looker-ca-api-40]

| Method & Path | Operation ID | Purpose & Key Parameters |
|---|---|---|
| `GET /api/4.0/conversations/{conversation_id}/messages` | `all_conversation_messages` | List all persisted `ConversationMessage` records (`id`, `type`, `message`, `order`) in a conversation.[^looker-ca-api-40] |
| `POST /api/4.0/conversations/{conversation_id}/messages` | `create_conversation_message` | Persist a `WriteConversationMessages` payload (`{"messages": [{"type": "user"|"system", "message": {...}}, ...]}`). Message `order` is auto-incremented by Looker.[^looker-ca-api-40] |
| `GET /api/4.0/conversations/{conversation_id}/messages/{message_id}` | `get_conversation_message` | Fetch a single `ConversationMessage` record by `message_id`.[^looker-ca-api-40] |
| `PATCH /api/4.0/conversations/{conversation_id}/messages/{message_id}` | `update_conversation_message` | Update `message` content object or `type` (e.g., recording feedback or annotations).[^looker-ca-api-40] |
| `DELETE /api/4.0/conversations/{conversation_id}/messages` | `delete_conversation_message` | Delete one or more messages via query parameter **`id`** (single ID or comma-separated list of IDs). Returns `204 No Content`.[^looker-ca-api-40] |
| `GET /api/4.0/conversations/{conversation_id}/messages/{user_message_id}/responses` | `get_conversation_message_responses` | Retrieve all structured agent response messages generated in reply to `user_message_id` up to the next user prompt.[^looker-ca-api-40] |

---

### 5. Streaming Chat Execution (`/conversational_analytics/chat` — 1 Endpoint)

| Method & Path | Operation ID | Purpose & Key Parameters |
|---|---|---|
| `POST /api/4.0/conversational_analytics/chat` | `conversational_analytics_chat` | Streams `ChatMessage[]` objects generated in response to `ConversationalAnalyticsChatRequest`: `{"conversation_id": "<uuid>", "user_message": "<question>", "thinking_mode": "FAST" | "THINKING"}` (`thinking_mode` is optional and defaults to `"FAST"`).[^looker-ca-api-40][^looker-ca-best-practices] |

#### Critical Best Practices: True Streaming & Mandatory Turn Persistence

1. **Incremental HTTP Streaming:**
   `POST /api/4.0/conversational_analytics/chat` is a streaming endpoint that emits `ChatMessage` JSON objects (`text`, `schema`, `data`, `analysis`, `chart`, `error`) as the agent reasons. Because not all Looker SDK languages support streaming natively, direct HTTP streaming (e.g., `httpx.AsyncClient.stream("POST", ...)` with an incremental balanced-brace JSON object parser in `templates/option-2-ca-api-backend/app/looker_native_ca.py`) ensures immediate Server-Sent Events (SSE) feedback (`thought`, `progress`, `schema_resolved`, `data_query` with Explore deep-link URL, `generated_sql`, `data_result`, `analysis`, `chart_result`, `final_response`).[^looker-ca-best-practices][^looker-ca-demo]
2. **Mandatory Post-Turn Message Persistence (`POST /api/4.0/conversations/{conversation_id}/messages`):**
   **`POST /api/4.0/conversational_analytics/chat` does NOT automatically persist the user prompt or the returned system messages.**[^looker-ca-best-practices] Failing to persist them causes the agent to lose context on follow-up turns. Immediately after the stream finishes, your backend **must** call `POST /api/4.0/conversations/{conversation_id}/messages` with a `WriteConversationMessages` body containing the user turn followed by all non-error `ChatMessage` objects (handled automatically in `templates/option-2-ca-api-backend` when `LOOKER_AUTO_PERSIST_MESSAGES=true`):[^looker-ca-best-practices][^looker-ca-demo]
   ```json
   POST /api/4.0/conversations/9f8e7d6c-5b4a-3210-fedc-ba9876543210/messages
   {
     "messages": [
       {
         "type": "user",
         "message": {
           "userMessage": {
             "text": "Break down net revenue by region for the last 90 days and forecast the next 30 days."
           },
           "timestamp": "2026-11-26T14:10:00Z"
         }
       },
       {
         "type": "system",
         "message": {
           "systemMessage": {
             "text": {
               "parts": ["Net revenue over the last 90 days was led by North America..."],
               "textType": "FINAL_RESPONSE"
             }
           }
         }
       }
     ]
   }
   ```
3. **Choosing `thinking_mode` (`"FAST"` vs. `"THINKING"`):**
   Pass `"thinking_mode": "FAST"` (or omit it, as `"FAST"` is the default) for lower-latency standard KPI lookups, and `"thinking_mode": "THINKING"` for multi-step analytical or Python Code Interpreter (`AnalysisMessage`) workflows.[^looker-ca-best-practices]

#### End-to-End Native Looker Multi-Turn Chat Flow
1. **Create (or Reuse) an Agent**: `POST /api/4.0/agents` $\rightarrow$ returns `agent_id`.
2. **Start a Conversation**: `POST /api/4.0/conversations` with `{"agent_id": "<agent_id>", "name": "Session 1"}` $\rightarrow$ returns `conversation_id`.
3. **Stream User Turn**: `POST /api/4.0/conversational_analytics/chat` with `{"conversation_id": "<id>", "user_message": "...", "thinking_mode": "FAST"}` $\rightarrow$ incrementally parse streamed `ChatMessage` objects (`text`, `schema`, `data`, `analysis`, `chart`).
4. **Persist Turn History**: `POST /api/4.0/conversations/{conversation_id}/messages` with `{"messages": [{"type": "user", ...}, {"type": "system", ...}]}` so turn 2+ retains full context.[^looker-ca-best-practices][^looker-ca-demo]

---

## CLI Automation with `looker-cli`

You can inspect and invoke native Looker Conversational Analytics endpoints from the terminal or CI/CD pipelines:[^looker-ca-api-40]

```bash
# 1. Search existing Looker Data Agents (Explore & Dashboard)
looker-cli api conversationalanalytics search_agents --profile prod

# 2. Export a UI-created Looker Agent to LookML for Git version control
curl -X GET "${LOOKER_BASE_URL}/api/4.0/agents/lookml/${AGENT_ID}" \
  -H "Authorization: Bearer ${LOOKER_ACCESS_TOKEN}"

# 3. Delete Looker Agent(s) using the official `id` query parameter
curl -X DELETE "${LOOKER_BASE_URL}/api/4.0/agents?id=${AGENT_ID}" \
  -H "Authorization: Bearer ${LOOKER_ACCESS_TOKEN}"

# 4. Run a chat turn with thinking_mode via looker-cli
looker-cli api conversationalanalytics conversational_analytics_chat \
  --body '{"conversation_id": "conv-123", "user_message": "Top 10 customers by LTV?", "thinking_mode": "FAST"}'
```

---

## Related Concepts

- [Option 2: Conversational Analytics API Overview](ca_api_overview.md)
- [Streaming Responses, UI Views, and Vega-Lite Rendering](streaming_and_chart_rendering.md)
- [Data Agent Provisioning & Context Management](data_agent_provisioning.md)
- [Option 1: Looker Conversational Analytics (UI & Iframe Embed)](../option_1_ootb/looker_conversational_analytics.md)
- [CA API Session & Context State Management](../memory/ca_api_session_and_context.md)
- [Architectural Decision Matrix](../architecture/decision_matrix.md)

[^looker-ca-api-40]: Looker API 4.0.26.24 Reference — ConversationalAnalytics Methods
[^looker-ca-best-practices]: Best practices for using the ConversationalAnalytics API endpoints in Looker's API
[^looker-ca-demo]: Looker Conversational Analytics API Reference Demo (looker-open-source/ca-demos-and-tools)
[^ca-looker-context]: Define data agent context for Looker data sources
[^ca-integration]: Integration patterns and scaling strategies
