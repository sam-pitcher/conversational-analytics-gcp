---
type: Component
title: "Horizontal Orchestration: Agent-to-Agent (A2A) Protocol"
description: Discovering agent cards and streaming SQL/chart artifacts across built-in (bigquery-ca, looker-ca) and custom data agents via DataA2AServiceClient.
tags: [option-3, a2a, agent-to-agent, multi-agent, streaming, bigquery-ca, looker-ca]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:30:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:30:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-a2a
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/orchestrate-agents-a2a
    title: Orchestrate data agents with A2A
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-overview
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview
    title: Build data agents and chat with your data | Conversational Analytics API
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-limitations
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/known-limitations
    title: Conversational Analytics API known limitations
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Overview: Open Agent-to-Agent (A2A) Protocol Support

The Conversational Analytics API natively implements the open **Agent-to-Agent (A2A) protocol** (`protocolVersion: "1.0"`) via `geminidataanalytics_v1.DataA2AServiceClient`.[^ca-a2a] This enables distributed multi-agent systems (across ADK, LangGraph, Vertex AI Agent Engine, or external clouds) to dynamically discover capability cards, delegate analytical tasks, and stream structured SQL and Vega-Lite chart artifacts without custom adapter code.[^ca-a2a]

## Built-In vs. Custom A2A Target Agents

| Target Type | Resource Path (`tenant`) | Context Passing Mechanism |
| :--- | :--- | :--- |
| **Built-in BigQuery Agent** | `projects/{project}/locations/{location}/agents/bigquery-ca` | Pass `datasource_references.bq.tableReferences` in `metadata` under extension URI `.../a2a/extensions/bigquery_context/v1`.[^ca-a2a] |
| **Built-in Looker Agent** | `projects/{project}/locations/{location}/agents/looker-ca` | Pass Looker Explore references in `metadata` under extension URI `.../a2a/extensions/looker_context/v1`.[^ca-a2a] |
| **Custom Governed Data Agent** | `projects/{project}/locations/{location}/dataAgents/{data_agent_id}` | **Omit `metadata` datasource references**—schemas, golden queries, and instructions are pre-configured on the `DataAgent` resource.[^ca-a2a] |

# Supported A2A Extensions

Include extension URIs in `SendMessageRequest.metadata` (and the `A2A-Extensions` HTTP header when calling REST):[^ca-a2a]
* **`bigquery_context/v1`:** `https://docs.cloud.google.com/gemini/docs/conversational-analytics-api/reference/a2a/extensions/bigquery_context/v1`
* **`looker_context/v1`:** `https://docs.cloud.google.com/gemini/docs/conversational-analytics-api/reference/a2a/extensions/looker_context/v1`
* **`stateless/v1`:** `https://docs.cloud.google.com/gemini/docs/conversational-analytics-api/reference/a2a/extensions/stateless/v1` (Processes queries without storing conversation history in Google Cloud; requires `roles/geminidataanalytics.dataAgentStatelessUser`).[^ca-a2a]
* **`kms/v1`:** `https://docs.cloud.google.com/gemini/docs/conversational-analytics-api/reference/a2a/extensions/kms/v1` (Encrypts conversation history and metadata with `{"kmsKey": "projects/.../cryptoKeys/..."}`).[^ca-a2a]

# Step 1: Discover Agent Capabilities (`get_agent_card`)

```python
from google.cloud import geminidataanalytics_v1

a2a_client = geminidataanalytics_v1.DataA2AServiceClient()
card = a2a_client.get_agent_card(
    request=geminidataanalytics_v1.GetAgentCardRequest(
        tenant=f"projects/{project_id}/locations/{location}/agents/bigquery-ca"
    )
)
```

# Step 2: Stream Tasks & Structured Artifacts (`send_streaming_message`)

A2A streaming (`POST /v1/a2a/projects/*/locations/*/agents/*/v1/message:stream`, rate limit **10 QPS / 600 QPM** per project per agent)[^ca-limitations] emits two event types:[^ca-a2a]
1. **`statusUpdate`:** Emits `TASK_STATE_WORKING` or `TASK_STATE_COMPLETED` along with intermediate thought/progress parts (`role: "ROLE_AGENT"`).
2. **`artifactUpdate`:** Emits structured artifacts including `Generated SQL` (`mediaType: "text/x-sql"`), `Chart result` (Vega-Lite JSON in `parts[].data`), `Data result`, and `Final response`, with `lastChunk: true` marking completion.[^ca-a2a]

```python
BQ_EXT = "https://docs.cloud.google.com/gemini/docs/conversational-analytics-api/reference/a2a/extensions/bigquery_context/v1"

request = geminidataanalytics_v1.SendMessageRequest(
    tenant=f"projects/{project_id}/locations/{location}/agents/bigquery-ca",
    message=geminidataanalytics_v1.Message(
        role="ROLE_USER",
        # Pass context_id from prior task.contextId to continue a stateful conversation
        # context_id=f"projects/{project_id}/locations/{location}/conversations/{conv_id}",
        parts=[geminidataanalytics_v1.Part(text="Top 5 countries by user count as a pie chart")],
    ),
    metadata={
        BQ_EXT: {
            "datasource_references": {
                "bq": {
                    "tableReferences": [
                        {
                            "projectId": "bigquery-public-data",
                            "datasetId": "thelook_ecommerce",
                            "tableId": "users",
                        }
                    ]
                }
            }
        }
    },
)

for event in a2a_client.send_streaming_message(request=request):
    print(event)
```

[^ca-a2a]: Orchestrate data agents with A2A
[^ca-overview]: Build data agents and chat with your data | Conversational Analytics API
[^ca-limitations]: Conversational Analytics API known limitations
