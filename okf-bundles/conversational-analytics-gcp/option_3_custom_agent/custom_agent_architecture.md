---
type: Architecture
title: Custom Multi-Agent Architecture & Orchestration Patterns
description: Comparing Custom Orchestrator (Function Calling), ADK BigQueryToolset, ADK DataAgentToolset, and ADK Custom Streaming Sub-Agents.
tags: [option-3, adk, custom-agent, bigquery-toolset, data-agent-toolset, streaming, multi-agent]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:30:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:30:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-integration-patterns
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/integration-patterns
    title: Integration patterns for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-state-mgmt
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/state-management
    title: State management for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Overview: Why Build a Option 3 Custom Orchestrated Agent?

While [Option 2 (Direct CA API)](/option_2_ca_api/ca_api_overview.md) is ideal for single-agent analytical chat, enterprise copilots frequently need to:[^ca-integration-patterns]
1. **Route across multiple domains and action tools** (e.g., *"Query Q3 churn in Looker, search Jira for outage tickets in that month, and draft an executive summary email"*).
2. **Enforce deterministic pre/post-execution guardrails** ([Deterministic Guardrails and Attestation](/option_3_custom_agent/deterministic_guardrails_and_attestation.md)).
3. **Maintain cross-session user memory** via [ADK Session Scopes & Vertex AI Agent Engine Memory Bank](/memory/agent_engine_memory_bank.md).

Google Cloud documents **four core code-first orchestration patterns** (plus [MCP](/option_3_custom_agent/mcp_and_looker_integration.md) and [A2A](/option_3_custom_agent/a2a_multi_agent_orchestration.md)):[^ca-integration-patterns]

# Comparison of the 4 Code-First Orchestration Patterns

| Pattern | Tool / Mechanism | Semantic Governance | Streaming & Charts | State Behavior | When to Use |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Custom Orchestrator (Direct Function Calling)** | Standard Gemini model with `FunctionDeclaration` calling CA API | Governed if calling a saved `DataAgent` | Manual implementation required | Manual loop & state management | Framework-free microservices needing custom Gemini tool routing.[^ca-integration-patterns] |
| **2. ADK Schema-Driven (`BigQueryToolset`)** | Prebuilt `ask_data_insights` tool | **None** (raw schema inference only via `InlineContext`) | **Blocking, text-only** (no Vega-Lite charts) | Stateless at CA API level; session state in ADK | Rapid prototyping on BigQuery tables where semantic governance is not required.[^ca-integration-patterns] |
| **3. ADK Governed (`DataAgentToolset`)** | Prebuilt `ask_data_agent` tool referencing `DataAgent` ID | **Full** (uses verified queries, glossary, structured context) | **Blocking, text-only** (no Vega-Lite charts) | Stateless at CA API level; session state in ADK | Multi-agent ADK workflows needing governed answers from BigQuery, Looker, or DBs without chart streaming.[^ca-integration-patterns] |
| **4. ADK Custom Streaming Sub-Agent** | Custom ADK `BaseAgent` subclass calling `DataChatServiceClient.chat` | **Full** (supports `ConversationReference` or `DataAgentContext`) | **Real-time streaming** of `THOUGHT`, `PROGRESS`, SQL, JSON data, and Vega-Lite charts | Writes parsed artifacts to `temp:` state for downstream sub-agents | **Recommended for production UX** requiring low latency, interactive charts, and multi-agent composition.[^ca-integration-patterns][^ca-state-mgmt] |

# Deep Dive: Pattern 4 — ADK Custom Streaming Sub-Agent

Because ADK's prebuilt `BigQueryToolset` (`ask_data_insights`) and `DataAgentToolset` (`ask_data_agent`) treat the Conversational Analytics API as a blocking function call that returns only final text, users wait with no progress feedback during complex queries and do not receive Vega-Lite chart objects.[^ca-integration-patterns]

In `templates/option-3-custom-agent-backend`, we implement **both** the prebuilt ADK toolsets **and** a **Custom Streaming Sub-Agent** (`ConversationalAnalyticsStreamingAgent`) that:
1. Connects directly to `DataChatServiceClient.chat` (or `DataA2AServiceClient.send_streaming_message`).
2. Yields incremental `Event` objects (`THOUGHT`, `PROGRESS`, `DataQuery` SQL/Looker query, `DataResult` rows, `ChartResult` Vega-Lite JSON, `FINAL_RESPONSE`) to the user in real time.[^ca-integration-patterns]
3. Writes structured outputs into ADK invocation state (`context.session.state["temp:last_query_sql"]`, `context.session.state["temp:last_query_data"]`, `context.session.state["temp:last_chart_spec"]`) so downstream sub-agents (e.g., an Attestation Agent or Report Writer Agent) can inspect them immediately within the same turn.[^ca-state-mgmt]

[^ca-integration-patterns]: Integration patterns for data agents
[^ca-state-mgmt]: State management for data agents
