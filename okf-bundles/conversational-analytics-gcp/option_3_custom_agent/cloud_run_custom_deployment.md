---
type: Playbook
title: Cloud Run Custom Agent Deployment Playbook
description: Self-hosting FastAPI + ADK + MCP Toolbox sidecars on Cloud Run for custom streaming and multi-cloud networking.
tags: [option-3, cloud-run, adk, fastapi, mcp-toolbox, sidecar, deployment, playbook]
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

# When to Choose Cloud Run Over Vertex AI Agent Engine

While [Vertex AI Agent Engine](/option_3_custom_agent/vertex_ai_agent_engine_deployment.md) is the fastest managed path for pure ADK deployments, deploy `templates/option-3-custom-agent-backend` on **Cloud Run** when you need:
1. **Multi-Container Sidecars:** Running the **MCP Toolbox for Databases** or **Looker MCP Server** as a local sidecar container alongside your FastAPI + ADK container.[^ca-integration-patterns]
2. **Custom SSE / WebSocket Protocols:** Customizing the HTTP wire format for frontend applications, Slack webhooks, or custom authentication middleware (e.g., exchanging a host app JWT for a Looker OAuth `access_token`).
3. **Hybrid Session + Memory Backend:** Combining Cloud Run compute with `VertexAiSessionService` / `VertexAiMemoryBankService` (or AlloyDB `DatabaseSessionService`).[^ca-state-mgmt]

# Multi-Container Cloud Run Architecture (ADK + MCP Toolbox Sidecar)

```yaml
# cloudrun-service.yaml
apiVersion: serving.knative.dev/v1
kind: Service
metadata:
  name: ca-custom-agent-backend
spec:
  template:
    metadata:
      annotations:
        run.googleapis.com/execution-environment: gen2
        run.googleapis.com/container-dependencies: '{"adk-api":["mcp-toolbox"]}'
    spec:
      timeoutSeconds: 600
      containers:
        - name: adk-api
          image: REGION-docker.pkg.dev/PROJECT_ID/ca-repo/option-3-custom-agent:latest
          ports:
            - containerPort: 8080
          env:
            - name: MCP_TOOLBOX_URL
              value: "http://127.0.0.1:5000"
            - name: GCP_PROJECT_ID
              value: "PROJECT_ID"
        - name: mcp-toolbox
          image: us-central1-docker.pkg.dev/database-toolbox/toolbox/toolbox:latest
          args: ["--tools-file=/config/tools.yaml", "--address=127.0.0.1", "--port=5000"]
```

# Connecting Cloud Run ADK to Vertex AI Memory Bank

Even when hosting the compute container on Cloud Run, you can still use **Vertex AI Agent Engine's managed `VertexAiSessionService` and `VertexAiMemoryBankService`** by passing `AGENT_ENGINE_ID` as an environment variable in `templates/option-3-custom-agent-backend`. See [ADK Session Scopes & Vertex AI Agent Engine Memory Bank](/memory/agent_engine_memory_bank.md).

[^ca-integration-patterns]: Integration patterns for data agents
[^ca-state-mgmt]: State management for data agents
