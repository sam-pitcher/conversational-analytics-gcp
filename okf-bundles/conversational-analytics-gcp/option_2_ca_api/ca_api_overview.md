---
type: Service
title: Conversational Analytics API Overview & Operations
description: Core REST/gRPC endpoints (v1 and v1beta), SDK clients (DataAgentServiceClient, DataChatServiceClient, DataA2AServiceClient), and queryData for operational databases.
tags: [option-2, ca-api, geminidataanalytics, rest, grpc, querydata, sdk]
status: stable
resource: https://geminidataanalytics.googleapis.com
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:26:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:26:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-overview
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview
    title: Build data agents and chat with your data | Conversational Analytics API
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-key-concepts
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/key-concepts
    title: Conversational Analytics API architecture and key concepts
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: db-authored-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-databases
    title: Define data agent context for database data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Service Architecture

The **Conversational Analytics API** (`geminidataanalytics.googleapis.com`) exposes Google's managed data reasoning loop—equipped with SQL generation, Looker Explore querying, a secure Google-managed Python code sandbox, and Vega-Lite chart synthesis—as programmable REST and gRPC endpoints.[^ca-overview][^ca-key-concepts]

## Python SDK Client Classes (`google-cloud-geminidataanalytics`)
* **`DataAgentServiceClient`:** Creates, retrieves, lists (`list_data_agents`, `list_accessible_data_agents`), updates (`FieldMask`), deletes, and manages IAM policies (`get_iam_policy`, `set_iam_policy`) for `DataAgent` resources.[^ca-overview]
* **`DataChatServiceClient`:** Manages persistent `Conversation` resources (`create_conversation`, `get_conversation`, `list_conversations`, `list_messages`, `delete_conversation`), streams multi-turn `chat` responses, and executes `query_data` against operational databases.[^ca-overview]
* **`DataA2AServiceClient` (`geminidataanalytics_v1`):** Discovers agent capability cards (`get_agent_card`) and sends synchronous (`send_message`) or streaming (`send_streaming_message`) tasks over the open Agent-to-Agent (A2A) protocol.[^ca-overview] See [A2A Multi-Agent Orchestration](/option_3_custom_agent/a2a_multi_agent_orchestration.md).

# Core API Endpoints (`v1` and `v1beta`)

Use `/v1/` paths for **BigQuery**, **Looker**, and **Looker Studio** data sources. Because operational database sources (**AlloyDB**, **GoogleSQL for Spanner**, **Cloud SQL for MySQL**, and **Cloud SQL for PostgreSQL**) are in Preview in `v1beta`, use `/v1beta/` paths when connecting to databases.[^ca-overview]

| Operation | HTTP Method & Path | SDK Method | Description |
| :--- | :--- | :--- | :--- |
| **Create Agent (Async / Sync)** | `POST /v1/projects/*/locations/*/dataAgents` (`:createSync`) | `create_data_agent` / `create_data_agent_sync` | Provisions a new `DataAgent` resource.[^ca-overview] |
| **Get / List Agents** | `GET /v1/projects/*/locations/*/dataAgents` (`/*`) | `get_data_agent` / `list_data_agents` | Fetches agent configuration or lists project agents.[^ca-overview] |
| **List Accessible Agents** | `GET /v1/projects/*/locations/*/dataAgents:listaccessible` | `list_accessible_data_agents` | Lists agents where caller has `get` permission (`creator_filter`: `NONE`, `CREATOR_ONLY`, `NOT_CREATOR_ONLY`).[^ca-overview] |
| **Update Agent (Async / Sync)** | `PATCH /v1/projects/*/locations/*/dataAgents/*` (`:updateSync`) | `update_data_agent` / `update_data_agent_sync` | Updates fields specified in `update_mask`.[^ca-overview] |
| **Delete Agent (Async / Sync)** | `DELETE /v1/projects/*/locations/*/dataAgents/*` (`:deleteSync`) | `delete_data_agent` / `delete_data_agent_sync` | Soft-deletes an agent (30-day retention).[^ca-overview] |
| **Agent IAM Policy** | `POST /v1/projects/*/locations/*/dataAgents/*:getIamPolicy` (`:setIamPolicy`) | `get_iam_policy` / `set_iam_policy` | Reads or overwrites agent-level IAM bindings.[^ca-overview] |
| **Create Conversation** | `POST /v1/projects/*/locations/*/conversations` | `create_conversation` | Starts a persistent stateful conversation.[^ca-overview] |
| **Chat (Stateful or Stateless)** | `POST /v1/projects/*/locations/*:chat` | `chat` | Streams `Message` responses using `ConversationReference`, `DataAgentContext`, or `InlineContext`.[^ca-overview] |
| **Manage Conversations** | `GET` / `DELETE /v1/projects/*/locations/*/conversations/*` (`/messages`) | `get_conversation`, `list_conversations`, `list_messages`, `delete_conversation` | Inspects or deletes stateful conversation threads.[^ca-overview] |
| **Query Database Data (`v1beta`)** | `POST /v1beta/projects/*/locations/*/conversations:queryData` | `query_data` | Executes natural language to SQL against AlloyDB, Spanner, and Cloud SQL.[^ca-overview][^db-authored-context] |
| **A2A Protocol (`v1`)** | `GET .../v1/card`, `POST .../v1/message:send`, `POST .../v1/message:stream` | `get_agent_card`, `send_message`, `send_streaming_message` | Open A2A discovery and task delegation.[^ca-overview] |

# `chat` vs. `queryData` for Operational Databases

When querying **AlloyDB**, **GoogleSQL for Spanner**, **Cloud SQL for MySQL**, or **Cloud SQL for PostgreSQL**, the API provides a specialized `queryData` method (`POST /v1beta/projects/*/locations/*/conversations:queryData`) requiring `roles/geminidataanalytics.queryDataUser`:[^ca-overview][^db-authored-context]

* **Input (`QueryDataRequest`):** Takes `parent`, `prompt`, `context.datasource_references` (`alloydb`, `spanner_reference`, or `cloud_sql_reference` with `database_reference` and `agent_context_reference.context_set_id`), and `generation_options` (`generate_query_result`, `generate_natural_language_answer`, `generate_explanation`, `generate_disambiguation_question`).[^db-authored-context]
* **Output (`QueryDataResponse`):** Returns `generated_query` (SQL), `intent_explanation`, `query_result` (`columns`, `rows`, `total_row_count` up to 1,000 rows), and `natural_language_answer`. Unlike `chat` over BigQuery/Looker, `queryData` does not generate Vega-Lite chart visualizations.[^ca-overview][^db-authored-context]

# Consuming Option 2 via the Native Looker 4.0 `ConversationalAnalytics` API

When your data sources live in Looker and you want Explore/Dashboard Agents, Golden Queries (backed by Explore URLs, up to 50/agent), and Conversations to be natively stored inside Looker and visible in the Looker UI (with User-Defined Agent LookML export via `GET /api/4.0/agents/lookml/{agent_id}`), you can consume Option 2 directly through Looker's 21 official `4.0.26.24` `/api/4.0/` endpoints—remembering to stream `POST /api/4.0/conversational_analytics/chat` (with optional `thinking_mode`: `"FAST"` default | `"THINKING"`) and persist each completed turn via `POST /api/4.0/conversations/{conversation_id}/messages`. See [Native Looker 4.0 ConversationalAnalytics REST API](looker_native_ca_api.md) for the complete reference and schemas.

[^ca-overview]: Build data agents and chat with your data | Conversational Analytics API
[^ca-key-concepts]: Conversational Analytics API architecture and key concepts
[^db-authored-context]: Define data agent context for database data sources

