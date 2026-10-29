# Option 3: Custom Orchestrated Agents (ADK, Agent Engine, MCP, & A2A)

* [Custom Multi-Agent Architecture & Orchestration Patterns](custom_agent_architecture.md) - Comparing Custom Orchestrator (Function Calling), ADK `BigQueryToolset`, ADK `DataAgentToolset`, and ADK Custom Streaming Sub-Agents.
* [Vertex AI Agent Engine Deployment Playbook](vertex_ai_agent_engine_deployment.md) - Deploying ADK conversational analytics agents (`templates/option-3-custom-agent-backend`) to Vertex AI Agent Engine with `VertexAiSessionService` and `VertexAiMemoryBankService`.
* [Cloud Run Custom Agent Deployment Playbook](cloud_run_custom_deployment.md) - Self-hosting FastAPI + ADK + MCP Toolbox sidecars on Cloud Run for custom streaming and multi-cloud networking.
* [Vertical Integration: MCP Toolbox for Databases & Looker MCP](mcp_and_looker_integration.md) - Connecting agents via Model Context Protocol (`bigquery-conversational-analytics`, `looker-conversational-analytics`, `ToolboxToolset`, `McpToolset`, and Looker MCP Server).
* [Horizontal Orchestration: Agent-to-Agent (A2A) Protocol](a2a_multi_agent_orchestration.md) - Discovering agent cards and streaming SQL/chart artifacts across built-in (`bigquery-ca`, `looker-ca`) and custom data agents via `DataA2AServiceClient`.
* [Deterministic Guardrails & Attested Computations](deterministic_guardrails_and_attestation.md) - Enforcing SQL AST validation, dry-run byte gates, and OKF v0.2 `Attested Computation` verification in custom ADK agents.
