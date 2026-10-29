---
type: Architecture
title: Conversational Analytics Memory Taxonomy
description: "The four architectural tiers of agent memory: Working (Session), Episodic (Cross-Session), Semantic (Authored Context), and Procedural (Verified Queries)."
tags: [memory, state-management, adk, agent-engine, ca-api, rag, pgvector]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:22:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:22:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-state-mgmt
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/state-management
    title: State management for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-retention
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/retention-deletion
    title: Data retention and deletion for Conversational Analytics API
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: bq-authored-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq
    title: Define data agent context for BigQuery data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Why Memory Is Critical in Conversational Analytics

Analytical conversations are inherently stateful and iterative. Users rarely ask a single isolated question; they ask follow-ups (*"Now filter that to EMEA and show YoY growth as a line chart"*), expect the agent to remember their role and metric preferences across sessions (*"When I ask for revenue, always use net recognized revenue excluding tax"*), and expect deterministic execution of complex business formulas.[^ca-state-mgmt]

To design production-ready systems across [Option 1 (OOTB)](/option_1_ootb/looker_conversational_analytics.md), [Option 2 (CA API)](/option_2_ca_api/ca_api_overview.md), and [Option 3 (Custom Agent)](/option_3_custom_agent/custom_agent_architecture.md), architects must separate memory into **four distinct tiers**:

# The 4-Tier Memory Architecture

| Memory Tier | Scope & Lifetime | What It Stores | GCP Implementation in Option 2 (CA API) | GCP Implementation in Option 3 (ADK & Agent Engine) |
| :--- | :--- | :--- | :--- | :--- |
| **1. Working / Short-Term Memory** | Single conversation thread (multi-turn) | Prior `UserMessage` and `SystemMessage` turns (`DataQuery`, `DataResult`, `ChartResult`), active filters, and in-flight tool outputs (`temp:`).[^ca-state-mgmt] | **Stateful:** Native `ConversationReference` (`projects/*/locations/global/conversations/*` or Looker `/api/4.0/conversations/*`) — **Zero Firestore needed**<br>**Stateless:** Client-supplied `messages[]` list passed to `DataAgentContext` or `InlineContext`.[^ca-state-mgmt] | **ADK Session State** (`FirestoreSessionService` `adk_sessions` or `VertexAiSessionService` on Agent Engine) + `temp:` invocation state for streaming sub-agents.[^ca-state-mgmt] |
| **2. Episodic / User Long-Term Memory** | Cross-session, per-user (`user:`) | User's past questions, preferred chart types, department/region defaults, and summarized insights from prior sessions. | N/A in standard Option 2 (**no Firestore / vector DB required**; upgrade to Option 3 if cross-session semantic user memory is needed). | **Two-Tier Firestore KNN Vector Memory** (`users/{uid}/memories` with `GLOBAL` vs `AGENT_SPECIFIC` scopes) or **Vertex AI Agent Engine Memory Bank** (`VertexAiMemoryBankService`).[^ca-state-mgmt] |
| **3. Semantic / Domain Memory** | Application-wide (`app:`), curated by data owners | Table/column descriptions, synonyms, join `relationships`, business `glossaries`, and database `contextSets`.[^bq-authored-context] | `DataAgent` `published_context` or `inline_context`, plus **automatic background Knowledge Catalog resolution** by the `chat` / `queryData` endpoint.[^bq-authored-context] | Explicit **Knowledge Catalog MCP** (`https://dataplex.googleapis.com/mcp`) + **Looker MCP** + ADK `app:` state.[^bq-authored-context] |
| **4. Procedural / Verified Query Memory** | Application-wide (`app:`), deterministic | Sanctioned SQL/Looker templates (`example_queries`, `looker_golden_queries`, UDFs) and [Attested Computations](/computations/bq_ca_cost_and_job_audit.md). | `example_queries` (static & parameterized `{var}` -> `@var`), `looker_golden_queries` (30–50 pairs), and `user_functions`.[^bq-authored-context] | Semantic vector lookup ([Custom Memory Stores](/memory/custom_memory_stores.md)) + OKF [Deterministic Guardrails and Attestation](/option_3_custom_agent/deterministic_guardrails_and_attestation.md). |

# Critical Architectural Boundary: API State vs. ADK State

When combining the Conversational Analytics API with the **Agent Development Kit (ADK)**, the **CA API state layer** and the **ADK session state layer** operate **independently**:[^ca-state-mgmt]

* **Prebuilt ADK Toolsets (`BigQueryToolset.ask_data_insights` and `DataAgentToolset.ask_data_agent`):** Each tool call to the Conversational Analytics API executes in **stateless mode** at the API level, while ADK maintains the multi-turn conversation history in its own `Session` object.[^ca-state-mgmt] Therefore, the root ADK LLM must resolve coreferences (e.g., rewriting *"What about last quarter?"* into a self-contained analytical question) before invoking `ask_data_agent`, or you must use a custom sub-agent that passes `ConversationReference` / `messages[]`.
* **Custom Streaming Sub-Agents in ADK:** A custom ADK sub-agent can store a persistent CA API `conversation_id` inside ADK session state (`session.state["ca_conversation_id"]`) and write incremental `SystemMessage` chunks to `temp:last_query_result` so downstream visualization or email sub-agents can read the structured output within the same turn.[^ca-state-mgmt]

See detailed guides for each memory layer:
* [CA API Session State & Context Modes](/memory/ca_api_session_and_context.md)
* [ADK Session Scopes & Vertex AI Agent Engine Memory Bank](/memory/agent_engine_memory_bank.md)
* [Custom Memory Stores (AlloyDB pgvector & Firestore)](/memory/custom_memory_stores.md)

[^ca-state-mgmt]: State management for data agents
[^ca-retention]: Data retention and deletion for Conversational Analytics API
[^bq-authored-context]: Define data agent context for BigQuery data sources
