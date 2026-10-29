---
type: Concept
title: ADK Session Scopes & Vertex AI Agent Engine Memory Bank
description: Managing ADK state prefixes (Session, user:, app:, temp:), VertexAiSessionService, and long-term VertexAiMemoryBankService.
tags: [memory, adk, agent-engine, session-service, memory-bank, vertex-ai, state-management]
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
  - id: ca-integration-patterns
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/integration-patterns
    title: Integration patterns for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: vertex-agent-engine
    resource: https://cloud.google.com/vertex-ai/generative-ai/docs/agent-engine/overview
    title: Vertex AI Agent Engine & Memory Bank Documentation
    author: google-cloud-docs/1.0
    last_modified: 2026-10-15T00:00:00Z
---

# ADK State Key Prefix Conventions

When orchestrating Conversational Analytics with the **Google Agent Development Kit (ADK)**, ADK manages its own state dictionary (`context.state` / `session.state`) using **four key prefix scopes**:[^ca-state-mgmt]

| Key Prefix | Scope | Lifetime | Visibility | Conversational Analytics Use Cases |
| :--- | :--- | :--- | :--- | :--- |
| **(no prefix)** | **Session** | Current session only | All agents/sub-agents in the session | Active `ca_conversation_id`, active date range filter, last executed SQL (`last_sql`), or current topic.[^ca-state-mgmt] |
| **`user:`** | **User** | Across **all sessions** for the same `user_id` | All agents and sessions for that user | User's default currency (`user:preferred_currency`), fiscal calendar preference, default Looker Explore or `DataAgent` ID (`user:default_agent_id`), and role persona.[^ca-state-mgmt] |
| **`app:`** | **Application** | Across **all sessions for all users** | All agents and all users | Shared production `DataAgent` resource paths (`app:sales_data_agent`), global feature flags, and BigQuery `max_billed_bytes` thresholds.[^ca-state-mgmt] |
| **`temp:`** | **Invocation** | Current single turn/invocation only | Agents within the active invocation | Streaming chunks (`temp:latest_data_json`, `temp:vega_lite_spec`, `temp:generated_sql`) written by a custom CA streaming sub-agent and consumed immediately by a downstream synthesizer or chart agent.[^ca-state-mgmt][^ca-integration-patterns] |

# Bridging ADK Session State with CA API State

Because the ADK state layer and the Conversational Analytics API state layer operate independently, you must choose one of two synchronization patterns in [Option 3](/option_3_custom_agent/custom_agent_architecture.md):[^ca-state-mgmt]

## Pattern A: Stateless Tool Calls + ADK Session History (`BigQueryToolset` / `DataAgentToolset`)
* When using ADK's built-in `ask_data_insights` or `ask_data_agent` tools, each call to `geminidataanalytics.googleapis.com` is **stateless**.[^ca-state-mgmt]
* **Requirement:** Configure the root ADK `LlmAgent` instruction so that whenever it calls `ask_data_agent`, it resolves pronouns and implicit filters from the ADK session history into a **fully self-contained natural language question** (e.g., transforming *"Now break that down by brand"* into *"Break down 2025 EMEA gross margin by product brand"*).

## Pattern B: Dual-Stateful Bridge (Custom ADK Sub-Agent + `ConversationReference`)
* In a custom ADK sub-agent (see `templates/option-3-custom-agent-backend`), inspect `tool_context.state.get("ca_conversation_id")`.
* On Turn 1, call `DataChatServiceClient.create_conversation` and store the returned ID in `tool_context.state["ca_conversation_id"]`.
* On Turn 2+, call `DataChatServiceClient.chat` with `ConversationReference(conversation=tool_context.state["ca_conversation_id"])`, and write extracted SQL and Vega-Lite specs into `tool_context.state["temp:chart_spec"]` and `tool_context.state["last_sql"]`.[^ca-state-mgmt][^ca-integration-patterns]

# Long-Term Episodic Memory with Vertex AI Agent Engine Memory Bank

When deploying ADK agents to **Vertex AI Agent Engine** (or running ADK on Cloud Run connected to Vertex AI), pair `VertexAiSessionService` with `VertexAiMemoryBankService`:[^vertex-agent-engine]

1. **`VertexAiSessionService` (Short-Term Working Memory):**
   Persists multi-turn ADK `Session` events, tool calls, and `user:`/`app:` state in managed Google Cloud storage without requiring self-hosted Redis or Postgres.
2. **`VertexAiMemoryBankService` (Long-Term Episodic & Semantic Memory):**
   Automatically extracts durable user facts and analytical preferences from completed sessions (e.g., *"User manages the DACH region and defines 'active customer' as >=2 orders in 90 days"*) and retrieves relevant memories via `PreloadMemoryTool` or `LoadMemoryTool` at the start of future sessions.[^vertex-agent-engine]

```python
from google.adk.runners import Runner
from google.adk.sessions import VertexAiSessionService
from google.adk.memory import VertexAiMemoryBankService
from google.adk.tools.preload_memory_tool import PreloadMemoryTool

session_service = VertexAiSessionService(
    project=PROJECT_ID, location=LOCATION, agent_engine_id=AGENT_ENGINE_ID
)
memory_service = VertexAiMemoryBankService(
    project=PROJECT_ID, location=LOCATION, agent_engine_id=AGENT_ENGINE_ID
)

# Attach PreloadMemoryTool to the Root Analytics Agent so user memories
# are automatically injected into the system prompt on every turn.
runner = Runner(
    app_name="conversational_analytics_gcp",
    agent=root_agent,
    session_service=session_service,
    memory_service=memory_service,
)
```

# Persisting Memories at Session End

In your FastAPI or Agent Engine callback (`after_agent_callback`), invoke `await memory_service.add_session_to_memory(session)` whenever a user completes a meaningful analytical thread or bookmarks an insight so `VertexAiMemoryBankService` consolidates the new episodic facts.[^vertex-agent-engine]

[^ca-state-mgmt]: State management for data agents
[^ca-integration-patterns]: Integration patterns for data agents
[^vertex-agent-engine]: Vertex AI Agent Engine & Memory Bank Documentation
