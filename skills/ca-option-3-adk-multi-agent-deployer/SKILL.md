---
name: ca-option-3-adk-multi-agent-deployer
description: >-
  Configures, tests, and deploys the Option 3 Custom google-adk Multi-Agent Platform
  (templates/option-3-custom-agent-backend) with Dual-MCP (Looker MCP + Knowledge Catalog MCP),
  3-Project GCP separation of duties, 3-layer deterministic SQL guardrails, and Two-Tier
  Firestore KNN Vector Memory or Vertex AI Memory Bank.
  Use when building, testing, or deploying the enterprise Option 3 boilerplate.
  Don't use for quick greenfield prototyping with DataAgentToolset or custom stacks
  (use conversational-analytics-app).
---

# Option 3 Custom `google-adk` Multi-Agent Deployer (`ca-option-3-adk-multi-agent-deployer`)

Use this skill to configure, test, and deploy [`templates/option-3-custom-agent-backend/`](templates/option-3-custom-agent-backend).

## 1. Core Architectural Pillars of Option 3
1. **3-Project GCP Separation of Duties ([`config/agent_config.yaml`](templates/option-3-custom-agent-backend/config/agent_config.yaml)):**
   - `bq_data_project_id` (`bq_project`): Storage-only project holding governed BigQuery Gold tables.
   - `bq_execution_project_id` (`bq_execution_project`): Compute project with dedicated BigQuery Enterprise slot reservations.
   - `project_id`: Agent platform project hosting Cloud Run / Vertex AI Agent Engine, Firestore Native + 768-dim KNN Vector Index, and BigQuery `adk_logs`.
2. **Hierarchical `google-adk` Topology + Dual-MCP ([`app/agents/`](templates/option-3-custom-agent-backend/app/agents)):**
   - `root_agent`: Orchestrator & Two-Tier Memory Manager (`save_memory_tool`, `search_memory_tool`).
   - `looker_agent`: Connects to **Looker MCP** (`https://<LOOKER>/mcp` or `--prebuilt=looker` sidecar) with a 3-tier `tool_filter` (`LOOKER_ANALYTICS_MCP_TOOLS`).
   - `query_agent`: Connects to **Knowledge Catalog MCP** (`https://dataplex.googleapis.com/mcp` or `--prebuilt=dataplex` sidecar) + `lookup_context` + BigQuery `run_sql_query`.
   - `visualization_agent`: Generates interactive **Apache ECharts** (`generate_echarts_config`) and **Vega-Lite** specifications.
3. **Deterministic Guardrails:**
   - Zero-Trust Dataset Silo (`_is_permitted`), Two-Tier Business Glossary `[SQL MAPPING RULE]` parser, and 3-layer SQL guardrails (`sqlglot` read-only AST check, 10 GB dry-run byte cap, 45s timeout, OKF Attested Computations).

## 2. Choosing Your Datasource Track (`DATASOURCE_MODE`)

Set `DATASOURCE_MODE` in `.env` (or `datasource_mode` in [`config/agent_config.yaml`](templates/option-3-custom-agent-backend/config/agent_config.yaml)):
1. **Track A — Looker (`DATASOURCE_MODE=looker`):**
   - **Active Sub-Agents:** `looker_agent` + `visualization_agent`
   - **Stack:** **Knowledge Catalog MCP** (`search_knowledge_catalog_assets`, `consult_knowledge_catalog_context_set` for Business Glossaries & Context Sets) + **Looker MCP** (`https://<LOOKER>/mcp` or `--prebuilt=looker` sidecar + Looker 4.0 SDK tools).
   - **CLI Onboarding:** Use `looker-cli` (`looker-cli session login`) to authenticate and obtain a user OAuth token (`X-Looker-Token`), or configure `LOOKER_CLIENT_ID` / `LOOKER_CLIENT_SECRET`.
2. **Track B — BigQuery (`DATASOURCE_MODE=bigquery`):**
   - **Active Sub-Agents:** `query_agent` + `visualization_agent`
   - **Stack:** **Knowledge Catalog MCP** (Table discovery, Business Glossaries with `[SQL MAPPING RULE]`, `lookupContext`) + **BigQuery SQL** (`list_bigquery_tables`, `get_bigquery_table_schema`, `run_sql_query` with `_is_permitted` `TARGET_DATASETS` Dataset Silo, `sqlglot` read-only AST check, and `BQ_MAX_BYTES_BILLED` dry-run byte cap).
   - **CLI Onboarding:** Use `gcloud auth application-default login` and `bq` CLI (`bq ls`, `bq show --schema`, `bq query --dry_run`) to inspect target datasets and populate `TARGET_DATASETS`.
3. **Track C — Hybrid (`DATASOURCE_MODE=hybrid`):**
   - Enables both `looker_agent` and `query_agent` simultaneously under `root_agent`.

## 3. Local Verification & Testing

```bash
# Run unit tests for SQL guardrails, Dataset Silo, Two-Tier Memory, and ECharts:
make -C templates/option-3-custom-agent-backend test

# Start local ADK FastAPI server on http://127.0.0.1:8080:
make -C templates/option-3-custom-agent-backend dev
```

## 3. Production Deployment (Cloud Run Multi-Container or Vertex AI Agent Engine)

```bash
# Provision 3-Project IAM, Firestore 768-dim Vector Index, BigQuery adk_logs & Cloud Run:
make -C templates/option-3-custom-agent-backend tf-init
make -C templates/option-3-custom-agent-backend tf-apply PROJECT_ID=your-gcp-platform-project-id REGION=us-central1

# Deploy to Cloud Run Multi-Container (FastAPI + MCP Toolbox Sidecar):
make -C templates/option-3-custom-agent-backend deploy-cloudrun PROJECT_ID=your-gcp-platform-project-id

# Or deploy to Vertex AI Agent Engine + Managed Memory Bank:
make -C templates/option-3-custom-agent-backend deploy-agent-engine
```

## OKF & TDD References
* [Option 3 Technical Design Document (10-Chapter CADP TDD)](templates/option-3-custom-agent-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md)
* [Custom ADK Multi-Agent Architecture](okf-bundles/conversational-analytics-gcp/option_3_custom_agent/custom_agent_architecture.md)
* [Dual-MCP: Looker MCP & Knowledge Catalog MCP](okf-bundles/conversational-analytics-gcp/option_3_custom_agent/mcp_and_looker_integration.md)
