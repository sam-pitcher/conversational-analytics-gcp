# Option 3: Custom Multi-Agent & Dual-MCP Backend (`option-3-custom-agent-backend`)

Enterprise production reference backend for **Option 3 (Custom Conversational Analytics Development Platform / CADP)**, built with **Google Agent Development Kit (`google-adk`)** and deployable to **Cloud Run Multi-Container** or **Vertex AI Agent Engine**:
1. **Hierarchical Multi-Agent Specialist Topology (`app/agents/`):**
   * **`root_agent` (`root_agent.py`)**: Orchestrator, cross-platform router, and Two-Tier Memory Manager (`save_memory_tool`, `search_memory_tool`).
   * **`looker_agent` (`specialist_agents.py`)**: Curated Looker Semantic Layer specialist powered by **Looker MCP** (`https://<LOOKER>/mcp` or `--prebuilt looker` sidecar with 3-tier `tool_filter`) + native Looker SDK tools (`looker_sdk_tools.py`) + `skills/looker-mcp-analyst/SKILL.md`.
   * **`query_agent` (`specialist_agents.py`)**: Cross-platform discovery & BigQuery SQL specialist powered by **Knowledge Catalog MCP** (`https://dataplex.googleapis.com/mcp` or `--prebuilt dataplex` sidecar) + `knowledge_catalog_tools.py` (`_is_permitted` Zero-Trust Dataset Silo Guardrail, Two-Tier Glossary `[SQL MAPPING RULE]` parser, and 45s-timeout `run_sql_query`) + `skills/knowledge-catalog-mcp/SKILL.md` & `skills/sql-analyst/SKILL.md`.
   * **`visualization_agent` (`specialist_agents.py`)**: Interactive charting specialist generating **Apache ECharts** (`generate_echarts_config`) and **Vega-Lite** (`create_chart`) specs via `skills/graph-generator/SKILL.md`.
2. **3-Layer Deterministic Guardrails & OKF Attestation (`app/guardrails/attestation.py`):** Human-verified OKF **Attested Computations** + deterministic `sqlglot` AST read-only verification + `10 GB` BigQuery dry-run byte cap (`BQ_MAX_BYTES_BILLED`).
3. **Two-Tier Firestore Native Memory & Vertex AI Memory Bank (`app/memory/`):** Short-term `FirestoreSessionService` (`adk_sessions`) + Long-term tenant-isolated KNN Vector Subcollections (`users/{user_id}/memories` with 768-dim `text-embedding-005` Cosine `find_nearest` search and `GLOBAL` vs `AGENT_SPECIFIC` scopes), plus `VertexAiMemoryBankService`.
4. **4-Pillar AgentOps Lifecycle (`app/observability/` & `scripts/sync_evals_to_bigquery.py`):** Golden `.evalset.json` evaluation suites synced to BigQuery (`adk_logs.dim_metric_runs` & `dim_metric_items`), Dual-Export OpenTelemetry `CloudTraceSpanExporter`, `BigQueryAgentAnalyticsPlugin` (22 analytical SQL views + Cross-Project Authorized Views), and trace-correlated `LoggingPlugin`.

> **Technical Design Document (TDD):** See [docs/TECHNICAL_DESIGN_DOCUMENT.md](docs/TECHNICAL_DESIGN_DOCUMENT.md) for the complete 10-Chapter Option 3 CADP Architecture & Design Specification.

---

## Enterprise Production Folder Structure

```text
option-3-custom-agent-backend/
├── .env.example                 # Documented environment variables for local dev vs. prod
├── Dockerfile                   # Production container image
├── Makefile                     # Local dev, Docker Compose, Agent Engine, Cloud Run & Terraform targets
├── deploy_agent_engine.py       # Deploys Root Orchestrator to Vertex AI Agent Engine + Memory Bank
├── docker-compose.yml           # Local stack: FastAPI + MCP Toolbox (--prebuilt looker --prebuilt dataplex) + Redis
├── pyproject.toml
├── requirements.txt
├── config/
│   └── agent_config.yaml        # Declarative "Clone-Configure-Deploy" configuration (3-Project IDs, MCP, Glossaries)
├── docs/
│   └── TECHNICAL_DESIGN_DOCUMENT.md # Complete 10-Chapter Option 3 CADP Technical Design Document (TDD)
├── skills/                      # Configurable Markdown Domain Skills loaded by specialist agents
│   ├── query-disambiguation/SKILL.md # Intelligent entity probing, fuzzy matching & zero-result fallback loop
│   ├── looker-mcp-analyst/SKILL.md   # Governed LookML exploration & Looker MCP query execution
│   ├── knowledge-catalog-mcp/SKILL.md # Knowledge Catalog MCP discovery, lookup_context & [SQL MAPPING RULE]
│   ├── sql-analyst/SKILL.md          # BigQuery SQL generation, partitioning & safety rules
│   └── graph-generator/SKILL.md      # Apache ECharts & Vega-Lite chart specification rules
├── app/
│   ├── main.py                  # FastAPI `/chat` & `/v1/agent/stream` SSE server, `/v1/skills`, A2A `/.well-known/agent.json`, `/metrics`
│   ├── config.py                # Typed Pydantic settings + ContextVars (`current_user_id`, `bq_user_token`, `looker_user_token`)
│   ├── bq_logger.py             # Async BigQuery audit logger (`conversations`, `messages`, `lookml_gaps`)
│   ├── evaluator.py             # Gemini LLM-as-a-Judge evaluation suite (`/v1/tests/evaluate`)
│   ├── agents/
│   │   ├── root_agent.py        # ADK Root Orchestrator Agent delegating to specialist sub-agents
│   │   ├── specialist_agents.py # `looker_agent`, `query_agent`, `visualization_agent`, skill loader & Apache ECharts generator
│   │   ├── mcp_toolsets.py      # Dual-MCP: Looker MCP (3-tier `tool_filter`) + Knowledge Catalog MCP + Lineage MCP
│   │   ├── knowledge_catalog_tools.py # `_is_permitted` Dataset Silo Guardrail, `[SQL MAPPING RULE]` parser & `run_sql_query`
│   │   ├── looker_sdk_tools.py  # Native Looker SDK semantic tools & Vega-Lite `create_chart`
│   │   └── a2a_subagent.py      # Agent2Agent (A2A) protocol card discovery (`/.well-known/agent.json`)
│   ├── core/
│   │   └── cache.py             # Thread-safe TTL + LRU cache for Knowledge Catalog context
│   ├── guardrails/
│   │   └── attestation.py       # SQLGlot AST read-only validation, dry-run byte cap & OKF Attested Computations
│   ├── memory/
│   │   ├── firestore_memory.py  # `FirestoreSessionService` (`adk_sessions`) + 768-dim `text-embedding-005` KNN (`users/{uid}/memories`)
│   │   └── session_and_memory_bank.py # ADK scoped state (`user:`, `app:`, `temp:`) & Vertex AI Memory Bank
│   ├── observability/
│   │   └── telemetry.py         # Dual-Export OpenTelemetry Cloud Trace (`init_tracing`), `BigQueryAgentAnalyticsPlugin` & `/metrics`
│   └── security/
│       └── middleware.py        # Sliding-window rate limiter, IAP/JWT/OAuth ContextVar injection & Model Armor
├── scripts/
│   └── sync_evals_to_bigquery.py # Syncs `.evalset.json` evaluation runs to `adk_logs.dim_metric_runs` & `dim_metric_items`
├── deploy/
│   ├── cloudbuild.yaml          # CI/CD pipeline (unit tests -> Artifact Registry -> Cloud Run)
│   └── cloudrun-service.yaml    # Multi-container Cloud Run v2 YAML (FastAPI + MCP Toolbox sidecar)
├── infra/
│   ├── bigquery_views/
│   │   └── adk_analytics_views.sql # 22 BigQuery AgentOps analytical views & Cross-Project Authorized Views
│   └── terraform/               # 3-Project Terraform IaC (Firestore 768-dim Vector Index, Cloud Run + Eval Job, IAM)
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── tests/
    ├── test_guardrails_and_memory.py
    └── eval/
        └── domain_easy_kpis.evalset.json
```

---

## Developer Setup: Choosing Your Datasource Track (`DATASOURCE_MODE`)

When building your own agent from this template, you choose **Looker**, **BigQuery**, or **Hybrid** via a single switch (`DATASOURCE_MODE` in `.env` or `datasource_mode` in `config/agent_config.yaml`). Both tracks share **Knowledge Catalog MCP** for business glossary terms (`[SQL MAPPING RULE]`), Context Sets, and cross-platform metadata discovery, plus **`visualization_agent`** for Apache ECharts & Vega-Lite charts:

| Track | `DATASOURCE_MODE` | Active Sub-Agents | Tooling & MCP Stack |
| :--- | :--- | :--- | :--- |
| **Track A: Looker** | `looker` | `looker_agent` + `visualization_agent` | **Knowledge Catalog MCP** (Business Glossaries & Context Sets) + **Looker MCP** (`https://<LOOKER>/mcp` or `--prebuilt=looker` + Looker 4.0 SDK tools) |
| **Track B: BigQuery** | `bigquery` | `query_agent` + `visualization_agent` | **Knowledge Catalog MCP** (Table discovery, Business Glossaries & `lookupContext`) + **BigQuery SQL / `bq`** (`list_bigquery_tables`, `get_bigquery_table_schema`, `run_sql_query` with 3-layer `sqlglot` + dry-run guardrails) |
| **Track C: Hybrid** | `hybrid` | `looker_agent` + `query_agent` + `visualization_agent` | Both **Track A** and **Track B** active simultaneously (`root_agent` routes governed KPIs to Looker and ad-hoc table joins to BigQuery) |

---

### Track A Setup: Looker (`Knowledge Catalog MCP + Looker MCP`)

1. **Authenticate Google Cloud & Looker CLI (Local Dev):**
   ```bash
   gcloud auth application-default login
   # Authenticate to Looker via OAuth (`looker-cli`) or configure API3 credentials:
   looker-cli --profile my-looker session login
   ```
2. **Configure `.env` for Looker (`DATASOURCE_MODE=looker`):**
   ```dotenv
   DATASOURCE_MODE=looker
   GCP_PROJECT_ID=your-gcp-project-id
   GCP_LOCATION=us-central1

   # 1. Knowledge Catalog MCP (Business Glossaries & Context Sets)
   ENABLE_KNOWLEDGE_CATALOG_MCP=true
   KNOWLEDGE_CATALOG_MCP_MODE=cloud_remote
   KNOWLEDGE_CATALOG_MCP_URL=https://dataplex.googleapis.com/mcp
   GLOBAL_GLOSSARY_ID=projects/your-gcp-project-id/locations/global/glossaries/enterprise-glossary

   # 2. Looker MCP + Looker Instance
   ENABLE_LOOKER_MCP=true
   LOOKER_MCP_MODE=looker_managed_remote
   LOOKER_INSTANCE_URI=https://your-instance.looker.app
   # Either set LOOKER_CLIENT_ID / LOOKER_CLIENT_SECRET or pass per-user X-Looker-Token header
   ```
3. **Run & Test Track A (`POST /chat`):**
   ```bash
   make install && make dev
   LOOKER_TOKEN=$(python3 -c "import yaml, os; d=yaml.safe_load(open(os.path.expanduser('~/.config/looker-cli/config.yaml'))); print(d['profiles']['my-looker']['token']['access_token'])")

   curl -sN -X POST http://127.0.0.1:8080/chat \
     -H "Content-Type: application/json" \
     -H "X-Looker-Token: ${LOOKER_TOKEN}" \
     -d '{"question": "Using Looker, what are the top 5 product categories by total gross margin?"}'
   ```

---

### Track B Setup: BigQuery (`Knowledge Catalog MCP + BigQuery SQL / bq`)

1. **Authenticate Google Cloud & Verify Datasets with `bq` CLI:**
   ```bash
   gcloud auth application-default login
   # Inspect target BigQuery dataset/tables with bq CLI:
   bq ls bigquery-public-data:thelook_ecommerce
   bq show --schema --format=prettyjson bigquery-public-data:thelook_ecommerce.order_items
   ```
2. **Configure `.env` for BigQuery (`DATASOURCE_MODE=bigquery`):**
   ```dotenv
   DATASOURCE_MODE=bigquery
   GCP_PROJECT_ID=your-gcp-project-id
   BQ_DATA_PROJECT_ID=bigquery-public-data
   BQ_EXECUTION_PROJECT_ID=your-gcp-project-id
   GCP_LOCATION=us-central1

   # 1. Knowledge Catalog MCP (Table Discovery, Business Glossaries & [SQL MAPPING RULE])
   ENABLE_KNOWLEDGE_CATALOG_MCP=true
   KNOWLEDGE_CATALOG_MCP_MODE=cloud_remote
   KNOWLEDGE_CATALOG_MCP_URL=https://dataplex.googleapis.com/mcp

   # 2. BigQuery Dataset Silo & Deterministic SQL Guardrails
   TARGET_DATASETS=["bigquery-public-data.thelook_ecommerce"]
   BQ_AUTH_MODE=USER_DELEGATION
   BQ_MAX_BYTES_BILLED=10737418240
   ```
3. **Run & Test Track B (`POST /chat`):**
   ```bash
   make install && make dev

   curl -sN -X POST http://127.0.0.1:8080/chat \
     -H "Content-Type: application/json" \
     -d '{"question": "Query BigQuery thelook_ecommerce to find the top 5 product categories by completed revenue and generate an ECharts bar chart."}'
   ```

---

### Production Deployment (Vertex AI Agent Engine OR Cloud Run Multi-Container)
```bash
# Step 1: Provision 3-Project IAM, Firestore 768-dim Vector Index, BigQuery `adk_logs`, and Cloud Run
make tf-init
make tf-apply PROJECT_ID=your-gcp-project-id REGION=us-central1

# Step 2A: Deploy managed ADK Root Agent + Memory Bank to Vertex AI Agent Engine
make deploy-agent-engine

# Step 2B: Or deploy Multi-Container FastAPI + MCP Toolbox sidecar to Cloud Run
make deploy-cloudrun PROJECT_ID=your-gcp-project-id
```

