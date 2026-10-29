---
type: Reference
title: Quotas, Limits, Locations & Error Troubleshooting
description: Comprehensive reference of Conversational Analytics API quotas, structural limits, supported Google Cloud locations, data retention policies, and HTTP/gRPC error resolution steps.
generated:
  by: antigravity-agent/1.0
  at: "2026-10-27T15:20:00Z"
verified:
  by: human:architecture-board
  at: "2026-10-27T15:20:00Z"
sources:
  - id: ca-quotas
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/quotas
  - id: ca-limits
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/known-limitations
  - id: ca-locations
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/locations
  - id: ca-retention
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/retention-deletion
  - id: ca-troubleshoot
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/troubleshoot-ca-errors
---

# Quotas, Limits, Locations & Error Troubleshooting

## 1. Quotas & Structural Limits

| Resource / Constraint | Limit / Quota | Notes |
|---|---|---|
| **Chat API Requests (`ChatRequest` per minute per project)** | **300 RPM** | Default quota per Google Cloud project; adjustable via Cloud Quotas (`geminidataanalytics.googleapis.com`) [^ca-quotas] |
| **Streaming Response Timeout** | **300 seconds (5 minutes)** | Single `chat` stream closes after 300s; use asynchronous `Client` or shorten underlying query execution [^ca-limits] |
| **Looker Explores per DataAgent / InlineContext** | **Maximum 5 Explores** | Across all `looker_explore_references` in a single request or agent [^ca-limits] |
| **Looker Query Cell Limit** | **50,000 cells** (`rows * columns <= 50,000`) | Queries exceeding 50,000 cells are truncated or rejected [^ca-limits] |
| **Looker Chart Series Limit** | **Maximum 50 series** | Charts with >50 distinct series fail visualization rendering [^ca-limits] |
| **Recommended BigQuery Table Columns** | **<= 200 columns per table** | Wide tables (>200 columns) degrade prompt token efficiency; create curated views or use `schema.fields` subsets [^ca-limits] |
| **System Instruction Length** | **<= 400 lines recommended** | Excessively long YAML instructions dilute instruction adherence [^ca-limits] |

## 2. Supported Locations & Endpoint Routing

The Conversational Analytics API supports **Global**, **Multi-region**, and **Regional** locations [^ca-locations]:
- **Global**: `global` (Required for **Stateful Mode** `ConversationReference` and **A2A** `DataA2AServiceClient` [^ca-locations])
- **Multi-regions**: `us`, `eu`
- **Regions**: `us-central1`, `us-east1`, `us-east4`, `us-west1`, `northamerica-northeast1`, `southamerica-east1`, `europe-west1`, `europe-west2`, `europe-west3`, `europe-west4`, `europe-north1`, `asia-east1`, `asia-northeast1`, `asia-south1`, `asia-southeast1`, `australia-southeast1` [^ca-locations]

> **Critical Endpoint Rule**: Even when specifying a regional or multi-regional `parent` (`projects/{project}/locations/eu`), the gRPC/HTTP hostname **always** remains `geminidataanalytics.googleapis.com` [^ca-locations]. Do **not** prefix the hostname with `{region}-geminidataanalytics.googleapis.com`.

## 3. Data Retention & Deletion

- **Stateful Conversations**: Persisted until explicitly deleted via `DeleteConversation` (`delete_conversation`) or until the parent Google Cloud project is deleted [^ca-retention]. Deleting a `DataAgent` does **not** automatically delete associated `Conversation` threads [^ca-retention].
- **Stateless Requests**: Prompts and responses in stateless calls (`inline_context` or `data_agent_context` without `conversation_reference`) are **not** stored after the request completes [^ca-retention].

## 4. Error Troubleshooting Catalog

| Error Code / Symptom | Root Cause | Resolution |
|---|---|---|
| `403 PERMISSION_DENIED` on `CreateDataAgent` / `Chat` | Missing `geminidataanalytics` IAM role or missing `bigquery.jobs.create` / `bigquery.tables.getData` on the target dataset [^ca-troubleshoot] | Grant `roles/geminidataanalytics.dataAgentViewer` + `roles/bigquery.user` + `roles/bigquery.dataViewer` (see [IAM Roles Matrix](iam_roles_matrix.md)). |
| `400 INVALID_ARGUMENT`: *More than 5 Looker explores* | `looker_explore_references` contains >5 items [^ca-limits] | Split into domain-specific DataAgents (max 5 Explores each) and route via [Option 3 Multi-Agent Orchestrator](../option_3_custom_agent/custom_agent_architecture.md). |
| `504 DEADLINE_EXCEEDED` after 300s | Underlying BigQuery or Looker query took longer than 5 minutes, or synchronous client timed out [^ca-troubleshoot] | Optimize partitioning/clustering ([LookML Playbook](../option_1_ootb/lookml_optimization_playbook.md) / [BigQuery Playbook](../option_1_ootb/bigquery_metadata_playbook.md)) and use async streaming (`DataChatServiceAsyncClient`). |
| `ErrorMessage` in stream: *Looker authentication failed* | Expired Looker OAuth access token or invalid Looker API `client_id` / `client_secret` [^ca-troubleshoot] | Refresh user OAuth token prior to calling `chat` or verify Secret Manager credentials. |
| Inaccurate SQL aggregation / fanout in Looker | Missing `primary_key: yes` on joined LookML views [^ca-troubleshoot] | Define unique primary keys on all views ([LookML Optimization Playbook](../option_1_ootb/lookml_optimization_playbook.md)). |

## Related Concepts

- [IAM Roles & Permissions Matrix](iam_roles_matrix.md)
- [CA API Overview](../option_2_ca_api/ca_api_overview.md)
- [Memory & State Management](../memory/ca_api_session_and_context.md)
