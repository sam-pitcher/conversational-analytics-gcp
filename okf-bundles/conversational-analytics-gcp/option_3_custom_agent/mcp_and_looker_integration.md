---
type: Component
title: "Vertical Integration: Looker MCP, Knowledge Catalog MCP & MCP Toolbox"
description: Dual-MCP Architecture in Option 3 combining Looker-Managed Remote MCP (or Sidecar) with Knowledge Catalog Remote MCP (or Sidecar), 3-tier tool_filter scoping, and per-user OAuth propagation.
tags: [option-3, mcp, mcp-toolbox, looker-mcp, knowledge-catalog-mcp, bigquery, adk, tool-filter]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-28T10:50:00Z }
verified: { by: human:architecture-board, at: 2026-10-28T10:50:00Z }
stale_after: 2027-04-28T00:00:00Z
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
  - id: kc-remote-mcp
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp
    title: Use the Knowledge Catalog remote MCP server
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Overview: Dual-MCP Architecture in Option 3 (`Looker MCP` + `Knowledge Catalog MCP`)

In **Option 3 (`templates/option-3-custom-agent-backend`)**, the **Model Context Protocol (MCP)** provides a unified, standardized vertical integration layer connecting ADK specialist agents to both **Looker** (governed semantic layer) and **Google Cloud Knowledge Catalog + BigQuery** (governed warehouse & enterprise context graph).[^ca-integration-patterns][^kc-remote-mcp]

Rather than treating Looker and Knowledge Catalog as competing tools, Option 3 wires them together in a **complementary Dual-MCP pattern** across two dedicated ADK specialist sub-agents (`looker_agent` and `query_agent`):

```mermaid
flowchart TD
    User["User Question\n(+ X-User-Token / X-Looker-Token)"] --> Root["root_agent\n(Orchestrator + Two-Tier Memory)"]
    
    Root -->|"1. Cross-Platform Discovery\n(Looker Explores + BQ Tables + Glossaries)"| KC_MCP["Knowledge Catalog MCP\n(https://dataplex.googleapis.com/mcp)"]
    
    Root -->|"2a. Curated BI / Semantic Metric"| LookerAgent["looker_agent\n(Looker Semantic Specialist)"]
    Root -->|"2b. Ad-Hoc Warehouse / Deep SQL"| QueryAgent["query_agent\n(BigQuery + Knowledge Catalog Specialist)"]
    
    LookerAgent -->|"Streamable HTTP / SSE"| LookerMCP["Looker MCP Server\n(https://<LOOKER>/mcp OR Sidecar :5000)"]
    QueryAgent -->|"Streamable HTTP / SSE"| KC_MCP
    QueryAgent -->|"Zero-Trust Silo Guardrail + 45s Timeout"| BQ["BigQuery Engine"]
    
    LookerAgent --> VizAgent["visualization_agent\n(Apache ECharts & Vega-Lite)"]
    QueryAgent --> VizAgent
```

# Prebuilt MCP Servers & Deployment Modes

| MCP Server | Mode A: Managed Remote Endpoint (Zero Infrastructure) | Mode B: Cloud Run Sidecar (`mcp-toolbox`) | What It Exposes | Auth & Governance |
| :--- | :--- | :--- | :--- | :--- |
| **Looker MCP Server** | **`https://<LOOKER_INSTANCE_URL>/mcp`** (`looker_mcp_mode="looker_managed_remote"`, Looker 26.4+) | `http://127.0.0.1:5000/mcp` (`--prebuilt looker`) | 45 tools across Semantic Layer introspection (`get_models`, `get_explores`, `get_dimensions`, `get_measures`), Deterministic Querying (`query`, `query_sql`, `query_url`, `run_look`, `run_dashboard`), Visualization (`generate_embed_url`), and Diagnostics (`health_check`, `health_analyze`). | **Remote Mode:** Per-user OAuth 2.0 Bearer token (`X-Looker-Token`) enforces Looker row-level `access_filter`, `access_grant`, and model sets.<br>**Sidecar Mode:** Looker API3 `LOOKER_CLIENT_ID` / `LOOKER_CLIENT_SECRET`. |
| **Knowledge Catalog MCP Server** | **`https://dataplex.googleapis.com/mcp`** (`knowledge_catalog_mcp_mode="cloud_remote"`)[^kc-remote-mcp] | `http://127.0.0.1:5000/mcp` (`--prebuilt dataplex`) | Cross-platform search (`search_entries` across `system=BIGQUERY` **and** `system=Looker`), rich active context (`lookup_context` for schemas, `frequent_joins`, Data Quality scores, and Two-Tier `[SQL MAPPING RULE]` glossaries), and `lookup_entry`.[^kc-remote-mcp] | Google Cloud OAuth 2.0 (`X-User-Token` or ADC) with `roles/mcp.toolUser` and `roles/dataplex.catalogViewer`, plus optional Model Armor floor protection.[^kc-remote-mcp] |
| **Conversational Analytics API MCP Tools** | N/A | `bigquery-conversational-analytics` & `looker-conversational-analytics` in MCP Toolbox[^ca-integration-patterns] | Wraps the Conversational Analytics API `chat` method as a stateless MCP tool call.[^ca-integration-patterns] | Stateless per tool call; multi-turn state managed in ADK.[^ca-integration-patterns] |

# How `Knowledge Catalog MCP` and `Looker MCP` Work Together

1. **Cross-Platform Discovery (`Knowledge Catalog MCP`):**
   - Knowledge Catalog automatically harvests metadata from **both** BigQuery (`system=BIGQUERY`) and Looker (`system=Looker AND type=explore` / `type=dashboard`), alongside **Two-Tier Business Glossaries** (`[SQL MAPPING RULE]`) and **Knowledge Studio Context Sets** (`EntryGroup.type = "context-set"`).[^kc-remote-mcp]
   - When a user asks for a business metric (e.g., *"What was our net retention rate by cohort last quarter?"*), the agent searches Knowledge Catalog MCP (`search_entries`, `lookup_context`) to see whether a certified Looker Explore already models that metric or if it requires querying BigQuery tables directly.
2. **Curated Semantic Execution (`looker_agent` + `Looker MCP`):**
   - When a certified Looker Explore exists, `root_agent` delegates to `looker_agent`.
   - Following the `looker-mcp-analyst` skill SOP, `looker_agent` never guesses field names: it calls `get_models` $\rightarrow$ `get_explores` $\rightarrow$ `get_dimensions` / `get_measures` / `get_parameters` $\rightarrow$ `query` (data) + `query_sql` (Looker-compiled SQL for verification) + `query_url` / `generate_embed_url` (drill-through verification link).
3. **Ad-Hoc Warehouse Execution (`query_agent` + `Knowledge Catalog MCP` + BigQuery):**
   - When the question requires raw warehouse tables or joins not yet modeled in LookML, `root_agent` delegates to `query_agent`.
   - `query_agent` calls Knowledge Catalog `lookup_context` to retrieve verified table schemas, `frequent_joins`, Data Quality scores, and `[SQL MAPPING RULE]` formulas, validates every table against the Zero-Trust Dataset Silo Guardrail (`_is_permitted`), and executes read-only BigQuery SQL (`run_sql_query`).

# Critical Security Control: 3-Tier `tool_filter` Scoping for Looker MCP

The full Looker MCP Server exposes **45 tools**, including LookML IDE development and branch/file deletion primitives (`dev_mode`, `create_project_file`, `delete_project_file`, `delete_git_branch`). Exposing all 45 tools to a conversational analytics agent violates least privilege and bloats the LLM context window.

In `templates/option-3-custom-agent-backend/app/agents/mcp_toolsets.py`, `build_looker_mcp_toolset(cfg)` enforces a **3-tier `tool_filter` policy**:

1. **Tier 1 — Core Read-Only Analytics & Discovery (`LOOKER_ANALYTICS_MCP_TOOLS`, Always Enabled):**
   - `get_models`, `get_explores`, `get_dimensions`, `get_measures`, `get_filters`, `get_parameters`
   - `query`, `query_sql`, `query_url`
   - `get_looks`, `run_look`, `get_dashboards`, `run_dashboard`, `generate_embed_url`
2. **Tier 2 — Content Creation (`LOOKER_CONTENT_MCP_TOOLS`, Gated by `enable_looker_mcp_content_creation=False`):**
   - `make_look`, `make_dashboard`, `add_dashboard_element`, `add_dashboard_filter`
3. **Tier 3 — Read-Only LookML & Instance Diagnostics (`LOOKER_DIAGNOSTICS_MCP_TOOLS`, Gated by `enable_looker_mcp_dev_tools=False`):**
   - `get_projects`, `get_project_files`, `get_project_file`, `validate_project`, `get_connections`, `get_Connections`, `health_pulse`, `health_check`, `health_analyze`, `health_vacuum`
   - *Note:* Destructive LookML mutation tools (`delete_project_file`, `delete_project_directory`, `delete_git_branch`) are permanently excluded from runtime chat toolsets.

```python
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

# Looker-Managed Remote MCP (https://<LOOKER_INSTANCE_URL>/mcp) with per-user OAuth
# and strict read-only tool_filter scoping
looker_mcp_toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url="https://looker.example.com/mcp",
        headers={"Authorization": f"Bearer {user_looker_oauth_token}"},
    ),
    tool_filter=[
        "get_models", "get_explores", "get_dimensions", "get_measures",
        "get_filters", "get_parameters", "query", "query_sql", "query_url",
        "get_looks", "run_look", "get_dashboards", "run_dashboard",
        "generate_embed_url",
    ],
)
```

[^ca-integration-patterns]: Integration patterns for data agents
[^ca-state-mgmt]: State management for data agents
[^kc-remote-mcp]: Use the Knowledge Catalog remote MCP server
