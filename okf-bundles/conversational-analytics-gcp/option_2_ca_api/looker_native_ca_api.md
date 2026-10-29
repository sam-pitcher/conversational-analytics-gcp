---
type: Service
title: Native Looker 4.0 ConversationalAnalytics REST API
description: Complete reference and implementation guide for consuming Option 2 via Looker's native 4.0 ConversationalAnalytics API (/agents, /golden_queries, /conversations, /messages, /agents/lookml, and /conversational_analytics/chat).
tags: [option-2, looker-api, conversational-analytics, golden-queries, lookml, agents, conversations]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T17:28:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T17:28:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: looker-ca-api-40
    resource: https://cloud.google.com/looker/docs/reference/looker-api/latest/methods/ConversationalAnalytics
    title: "Looker API 4.0 Reference — ConversationalAnalytics: Manage Conversations, Agents and Messages"
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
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

In **Option 2**, applications can consume Conversational Analytics through **two distinct API surfaces** [^ca-integration] [^looker-ca-api-40]:

1. **Google Cloud Conversational Analytics API (`geminidataanalytics.googleapis.com`)**: Google Cloud-native gRPC/REST service (`DataAgentService`, `DataChatService`, `DataA2AService`) that orchestrates across BigQuery, Looker, and Cloud Databases (`AlloyDB`, `Spanner`, `Cloud SQL`) using Google Cloud IAM [^ca-integration].
2. **Native Looker 4.0 `ConversationalAnalytics` API (`/api/4.0/...`)**: Looker-hosted REST endpoints that manage **Looker-native Agents**, **Looker Conversations & Messages**, **Looker Golden Queries** (backed by canonical Explore URLs), **Python Code Interpreter toggles**, and **User-Defined Agent (UDD) LookML exports** directly inside the Looker instance [^looker-ca-api-40].

---

## When to Use Google Cloud CA API vs. Native Looker 4.0 CA API

| Architectural Dimension | Google Cloud CA API (`geminidataanalytics.googleapis.com`) | Native Looker 4.0 CA API (`/api/4.0/conversational_analytics/*`) |
|---|---|---|
| **Primary Data Sources** | Multi-source: BigQuery + Looker + AlloyDB + Spanner + Cloud SQL [^ca-integration] | Looker-exclusive (`model` + `explore` pairs on the Looker instance) [^looker-ca-api-40] |
| **Agent Storage & Sync** | Stored in GCP (`projects/{p}/locations/{l}/dataAgents/{id}`); not visible in Looker UI | Stored directly in Looker's internal database; visible in Looker **Conversational Analytics** UI and exportable to **LookML** (`GET /agents/lookml/{agent_id}`) [^looker-ca-api-40] |
| **Golden Queries Format** | Structured `LookerQuery` fields/filters (`LookerGoldenQuery`) in agent context [^ca-looker-context] | Managed `/api/4.0/golden_queries` entities where `answer` is a canonical **Looker Explore URL** linked via `golden_query_ids` [^looker-ca-api-40] |
| **Code Interpreter** | Enabled automatically by Gemini reasoning loop | Explicitly controllable per agent via `"code_interpreter": true` on `POST /agents` and `PATCH /agents/{agent_id}` [^looker-ca-api-40] |
| **Authentication & Governance** | Google Cloud IAM + Looker `Credentials` payload [^ca-integration] | Native Looker 4.0 Bearer token (`/api/4.0/login` API keys or Looker OAuth); automatically inherits all Looker Roles, Model Sets, and `access_filter` RLS [^looker-ca-api-40] |

---

## Complete Catalog of the 21 Native Looker 4.0 Endpoints

All endpoints are under the Looker API 4.0 `ConversationalAnalytics` tag (status: `beta`, rate-limited) [^looker-ca-api-40]:

### 1. Agents Management (`/agents`)

| Method & Path | Operation ID | Purpose & Key Parameters |
|---|---|---|
| `GET /api/4.0/agents/search` | `search_agents` | Search Looker Agents by `name`, `category` (`conversation`, `dashboard`), `created_by_user_id`, or `deleted` [^looker-ca-api-40]. |
| `POST /api/4.0/agents` | `create_agent` | Create a Looker Agent with `name`, `description`, `category`, `code_interpreter` (`bool`), `context.instructions`, `sources` (`[{"model": "...", "explore": "..."}]`), `golden_query_ids` (`[int64]`), and `workflow_params` [^looker-ca-api-40]. |
| `GET /api/4.0/agents/{agent_id}` | `get_agent` | Fetch full definition of a Looker Agent by `agent_id` [^looker-ca-api-40]. |
| `PATCH /api/4.0/agents/{agent_id}` | `update_agent` | Partially update Agent instructions, sources, `code_interpreter`, `golden_query_ids`, or soft-delete state (`deleted`) [^looker-ca-api-40]. |
| `DELETE /api/4.0/agents` | `delete_agent` | Permanently or soft-delete Agents matching query parameter `ids` [^looker-ca-api-40]. |
| `GET /api/4.0/agents/lookml/{agent_id}` | `agent_lookml` | **Get LookML of a UDD Agent**: Exports a UI/API-created User-Defined Agent into declarative LookML code for Git version control [^looker-ca-api-40]. |

#### `POST /api/4.0/agents` Request Body Schema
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
  "workflow_params": {
    "primary_agent": "executive_revenue_agent",
    "polling_frequency_cron": "0 8 * * 1-5",
    "destination": {
      "type": "slack",
      "parameters": "{\"channel\": \"#exec-metrics\"}"
    }
  }
}
```

---

### 2. Golden Queries Management (`/golden_queries`)

Unlike the Google Cloud CA API (which embeds `LookerGoldenQuery` structs inline), the Native Looker API manages Golden Queries as reusable first-class entities whose `answer` is a **Looker Explore URL** (e.g., `/explore/thelook_ecommerce/order_items?fields=...&f[...]`) and links them to agents via `golden_query_ids` [^looker-ca-api-40]:

| Method & Path | Operation ID | Purpose & Key Parameters |
|---|---|---|
| `POST /api/4.0/golden_queries` | `create_golden_query` | Create a Golden Query with `questions` (`list[str]` of natural language variations), `answer` (`str` Explore URL), and `is_active` (`bool`) [^looker-ca-api-40]. |
| `PATCH /api/4.0/golden_queries/{golden_query_id}` | `update_golden_query` | Update `questions`, `answer` Explore URL, or toggle `is_active` [^looker-ca-api-40]. |
| `DELETE /api/4.0/golden_queries/{golden_query_id}` | `delete_golden_query` | Delete a Golden Query by ID [^looker-ca-api-40]. |

#### `POST /api/4.0/golden_queries` Request Body Schema
```json
{
  "questions": [
    "What was our net revenue by product category last month?",
    "Show monthly net sales broken down by category"
  ],
  "answer": "https://your-instance.looker.com/explore/thelook_ecommerce/order_items?fields=products.category,order_items.net_revenue&f[order_items.created_date]=last+month&f[order_items.status]=-Cancelled,-Returned",
  "is_active": true
}
```

---

### 3. Conversations Management (`/conversations`)

Looker persists multi-turn conversation threads natively on the instance, scoped to the authenticated Looker user [^looker-ca-api-40]:

| Method & Path | Operation ID | Purpose & Key Parameters |
|---|---|---|
| `GET /api/4.0/conversations/search` | `search_conversations` | Search conversations by `agent_id`, `category`, `name`, or `deleted` [^looker-ca-api-40]. |
| `POST /api/4.0/conversations` | `create_conversation` | Create a new conversation bound to an `agent_id` (or ad-hoc `sources`: `[{"model": "...", "explore": "..."}]`), `name`, and `category` [^looker-ca-api-40]. |
| `GET /api/4.0/conversations/{conversation_id}` | `get_conversation` | Retrieve metadata and bound sources/agent for `conversation_id` [^looker-ca-api-40]. |
| `PATCH /api/4.0/conversations/{conversation_id}` | `update_conversation` | Rename a conversation, switch `agent_id` / `sources`, or soft-delete (`"deleted": true`) [^looker-ca-api-40]. |
| `DELETE /api/4.0/conversations` | `delete_conversation` | Delete one or more conversations via query parameter `ids` [^looker-ca-api-40]. |

#### `POST /api/4.0/conversations` Request Body Schema
```json
{
  "name": "Q4 Margin Review",
  "agent_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "category": "conversation",
  "deleted": false,
  "sources": [
    {
      "model": "thelook_ecommerce",
      "explore": "order_items"
    }
  ]
}
```

---

### 4. Conversation Messages & Agent Responses (`/conversations/{conversation_id}/messages`)

Fine-grained CRUD and inspection over every user prompt and agent response inside a Looker conversation [^looker-ca-api-40]:

| Method & Path | Operation ID | Purpose & Key Parameters |
|---|---|---|
| `GET /api/4.0/conversations/{conversation_id}/messages` | `all_conversation_messages` | List all messages (user prompts, agent thoughts, data payloads, charts) in a conversation [^looker-ca-api-40]. |
| `POST /api/4.0/conversations/{conversation_id}/messages` | `create_conversation_message` | Persist an array of messages (`{"messages": [...]}`) into the conversation thread [^looker-ca-api-40]. |
| `GET /api/4.0/conversations/{conversation_id}/messages/{message_id}` | `get_conversation_message` | Fetch a single message record by `message_id` [^looker-ca-api-40]. |
| `PATCH /api/4.0/conversations/{conversation_id}/messages/{message_id}` | `update_conversation_message` | Update `message` content dict or `type` (e.g., recording user thumbs-up/down feedback or annotations) [^looker-ca-api-40]. |
| `DELETE /api/4.0/conversations/{conversation_id}/messages` | `delete_conversation_message` | Delete specific messages from a conversation [^looker-ca-api-40]. |
| `GET /api/4.0/conversations/{conversation_id}/messages/{user_message_id}/responses` | `get_conversation_message_responses` | Retrieve all structured agent responses (SQL/Explore query, chart config, text summary) generated in reply to `user_message_id` [^looker-ca-api-40]. |

---

### 5. Direct Chat Execution (`/conversational_analytics/chat`)

| Method & Path | Operation ID | Purpose & Key Parameters |
|---|---|---|
| `POST /api/4.0/conversational_analytics/chat` | `conversational_analytics_chat` | Execute a conversational turn against Looker's native engine. Requires `{"conversation_id": "<uuid>", "user_message": "<question>"}` [^looker-ca-api-40]. |

#### End-to-End Native Looker Chat Flow
1. **Create (or Reuse) an Agent**: `POST /api/4.0/agents` -> returns `agent_id`.
2. **Start a Conversation**: `POST /api/4.0/conversations` with `{"agent_id": "<agent_id>", "name": "Session 1", "sources": [...]}` -> returns `conversation_id`.
3. **Send User Message to Chat**:
   ```json
   POST /api/4.0/conversational_analytics/chat
   {
     "conversation_id": "9f8e7d6c-5b4a-3210-fedc-ba9876543210",
     "user_message": "Break down net revenue by region for the last 90 days and forecast the next 30 days."
   }
   ```
4. **Fetch Structured Agent Responses**: Call `GET /api/4.0/conversations/{conversation_id}/messages` or `GET /api/4.0/conversations/{conversation_id}/messages/{user_message_id}/responses` to retrieve the generated Looker query URL, visualization configuration, and narrative explanation [^looker-ca-api-40].

---

## CLI Automation with `looker-cli`

You can also inspect and invoke all native Looker Conversational Analytics endpoints from the terminal or CI/CD pipelines using `looker-cli` [^looker-ca-api-40]:

```bash
# 1. Search existing Looker Data Agents
looker-cli api conversationalanalytics search_agents --profile prod

# 2. Export a UI-created Looker Agent to LookML for Git version control
curl -X GET "${LOOKER_BASE_URL}/api/4.0/agents/lookml/${AGENT_ID}" \
  -H "Authorization: token ${LOOKER_ACCESS_TOKEN}"

# 3. Run a chat turn via looker-cli
looker-cli api conversationalanalytics conversational_analytics_chat \
  --body '{"conversation_id": "conv-123", "user_message": "Top 10 customers by LTV?"}'
```

---

## Related Concepts

- [Option 2: Conversational Analytics API Overview](ca_api_overview.md)
- [Data Agent Provisioning & Context Management](data_agent_provisioning.md)
- [Option 1: Looker Conversational Analytics (UI & Iframe Embed)](../option_1_ootb/looker_conversational_analytics.md)
- [CA API Session & Context State Management](../memory/ca_api_session_and_context.md)
- [Architectural Decision Matrix](../architecture/decision_matrix.md)
