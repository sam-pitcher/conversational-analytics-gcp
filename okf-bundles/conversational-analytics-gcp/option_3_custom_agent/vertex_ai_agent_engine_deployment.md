---
type: Playbook
title: Vertex AI Agent Engine Deployment Playbook
description: Deploying ADK conversational analytics agents (templates/option-3-custom-agent-backend) to Vertex AI Agent Engine with VertexAiSessionService and VertexAiMemoryBankService.
tags: [option-3, vertex-ai, agent-engine, adk, memory-bank, session-service, deployment, playbook]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:30:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:30:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: vertex-agent-engine
    resource: https://cloud.google.com/vertex-ai/generative-ai/docs/agent-engine/overview
    title: Vertex AI Agent Engine Documentation
    author: google-cloud-docs/1.0
    last_modified: 2026-10-15T00:00:00Z
  - id: ca-state-mgmt
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/state-management
    title: State management for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-access-control
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/access-control
    title: Conversational Analytics API access control with IAM
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Why Deploy Custom Analytics Agents on Vertex AI Agent Engine?

**Vertex AI Agent Engine** (formerly Reasoning Engine) is Google Cloud's fully managed runtime for hosting **Agent Development Kit (ADK)**, LangGraph, and custom multi-agent applications.[^vertex-agent-engine]

Deploying `templates/option-3-custom-agent-backend` to Vertex AI Agent Engine provides:
1. **Managed Short-Term & Long-Term Memory:** Built-in integration with `VertexAiSessionService` (multi-turn session persistence with `user:`, `app:`, `temp:` scopes) and `VertexAiMemoryBankService` (automatic cross-session user memory extraction and semantic recall).[^vertex-agent-engine][^ca-state-mgmt] See [ADK Session Scopes & Vertex AI Agent Engine Memory Bank](/memory/agent_engine_memory_bank.md).
2. **Zero Container Boilerplate:** Package your ADK `root_agent` and Python dependencies directly via `vertexai.agent_engines.create(...)` (`AdkApp`).
3. **Built-in Cloud Trace & Evaluation:** Automatic OpenTelemetry trace capture for every tool invocation (`ask_data_agent`, `ask_data_insights`, MCP tools, and A2A calls).

# Step 1: Wrap the ADK Root Agent in `AdkApp`

```python
import vertexai
from vertexai.preview import reasoning_engines
from app.agents.root_agent import build_root_analytics_agent

vertexai.init(project=PROJECT_ID, location=LOCATION, staging_bucket=STAGING_BUCKET)

adk_app = reasoning_engines.AdkApp(
    agent=build_root_analytics_agent(),
    enable_tracing=True,
)
```

# Step 2: Deploy to Vertex AI Agent Engine

```python
remote_agent = vertexai.agent_engines.create(
    adk_app,
    requirements=[
        "google-cloud-aiplatform[adk,agent_engines]>=1.88.0",
        "google-adk>=1.0.0",
        "google-cloud-geminidataanalytics>=0.3.0",
        "google-cloud-bigquery>=3.25.0",
        "sqlglot>=25.0.0",
        "pydantic>=2.7.0",
    ],
    extra_packages=["./app"],
    display_name="conversational-analytics-custom-agent",
    description="Multi-agent Conversational Analytics orchestrator with CA API, MCP, and Attestation",
    env_vars={
        "GCP_PROJECT_ID": PROJECT_ID,
        "GCP_LOCATION": LOCATION,
        "CA_DATA_AGENT_ID": DATA_AGENT_ID,
    },
)
print("Deployed Agent Engine Resource:", remote_agent.resource_name)
```

# Step 3: Grant IAM Permissions to the Agent Engine Service Account

When deployed, Vertex AI Agent Engine executes under the **Vertex AI Reasoning Engine Service Agent** (`service-{PROJECT_NUMBER}@gcp-sa-aiplatform-re.iam.gserviceaccount.com`) or a custom service account you specify. Grant it:[^ca-access-control]
* `roles/geminidataanalytics.dataAgentUser` (to call governed `DataAgent` resources)
* `roles/geminidataanalytics.dataAgentStatelessUser` (to call `ask_data_insights` or inline context)
* `roles/bigquery.dataViewer` and `roles/bigquery.jobUser` (to execute BigQuery dry-runs and queries)
* `roles/aiplatform.user` (to invoke Gemini models and Memory Bank)

# Step 4: Query & Stream from the Deployed Agent Engine Instance

```python
# Create a persistent session managed by Vertex AI Agent Engine
session = remote_agent.create_session(
    user_id="analyst_42",
    state={"user:preferred_currency": "GBP", "user:region": "EMEA"},
)

# Stream multi-turn responses
for event in remote_agent.stream_query(
    user_id="analyst_42",
    session_id=session["id"],
    message="What were our top 5 product categories by net revenue last quarter?",
):
    print(event)
```

[^vertex-agent-engine]: Vertex AI Agent Engine Documentation
[^ca-state-mgmt]: State management for data agents
[^ca-access-control]: Conversational Analytics API access control with IAM
