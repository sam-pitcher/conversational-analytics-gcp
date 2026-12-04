# Conversational Analytics on Google Cloud (`conversational-analytics-gcp`)

An end-to-end **Open Knowledge Format (OKF) v0.2 Knowledge Bundle**, **Interactive Enterprise Option Advisor**, and **Production Reference Boilerplates** for evaluating, architecting, writing Technical Design Documents (TDDs), and deploying **all 3 Options of Conversational Analytics on Google Cloud** across **Looker**, **BigQuery**, **Google Cloud Knowledge Catalog (Dataplex)**, **Cloud Databases (AlloyDB, Spanner, Cloud SQL)**, **Google Agent Development Kit (`google-adk`)**, and **Vertex AI Agent Engine**.

---

## Quickstart: Choose Your Option & Generate a Setup Runbook in 60 Seconds

Not sure whether your team needs **Option 1 (OOTB)**, **Option 2 (Direct CA API)**, or **Option 3 (Custom `google-adk` Multi-Agent Platform)**? Run the interactive **Enterprise Option Advisor CLI** (or follow the [Assess & Setup Option Skill](okf-bundles/conversational-analytics-gcp/references/skills/assess-and-setup-option.md)):

```bash
# 1. Interactive 8-question enterprise qualification wizard:
python3 scripts/ca_option_advisor.py

# 2. Or non-interactive CLI generating a customized Markdown setup runbook:
python3 scripts/ca_option_advisor.py \
  --surface custom_portal \
  --sources ca_api_sources \
  --ops-appetite stateless_proxy \
  --project-id your-gcp-project-id \
  --output SETUP_RUNBOOK.md
```

### Spin Up Option 2 or Option 3 Locally in 2 Minutes

```bash
# Option 2 (Native Looker 4.0 API — uses your existing Looker Agents/Explores, zero GCP CA API setup):
cd templates/option-2-ca-api-backend
cp .env.example .env   # Set CA_DATASOURCE_TYPE=looker, LOOKER_CA_ENGINE=looker_api, LOOKER_INSTANCE_URI, LOOKER_CLIENT_ID/SECRET (or pass X-Looker-Token)
make install && make dev # Starts FastAPI SSE backend on http://localhost:8080 (Swagger UI at /docs)

# Option 2 (Google Cloud CA API — BigQuery, Looker Explores, or Cloud Databases):
cd templates/option-2-ca-api-backend
cp .env.example .env   # Set GCP_PROJECT_ID and CA_DATASOURCE_TYPE=bigquery|looker (LOOKER_CA_ENGINE=gcp_ca_api)
make install && make dev # Starts FastAPI SSE backend on http://localhost:8080

# Option 3: Custom Multi-Agent Platform (google-adk + Knowledge Catalog + Looker MCP / BigQuery SQL)
cd templates/option-3-custom-agent-backend
cp .env.example .env   # Set GCP_PROJECT_ID, Looker or BigQuery targets, and Knowledge Catalog settings
make install && make dev # Starts custom ADK multi-agent backend on http://localhost:8080
```


---

## Three Consumption Personas & Two Agent Consumption Streams

An enterprise conversational analytics and semantic architecture serves **three consumption personas** and organizes agentic interactions with Looker and BigQuery into **two distinct streams**:

1. **Human Conversational Consumers (The 3 Options):** Business executives, Finance/Purchasing/Supply Chain analysts, and operational users asking natural-language questions over governed Looker Explores and BigQuery Gold Data Products via **Option 1 (OOTB)**, **Option 2 (CA API)**, or **Option 3 (Custom `google-adk` Agent)**.
2. **Autonomous & Custom Agent Consumers (Looker MCP + Knowledge Catalog MCP):** AI agents built in **Vertex AI / `google-adk`**, **Gemini Enterprise**, or developer IDEs/CLIs (`Antigravity`, `Gemini CLI`) that programmatically discover certified data assets via **Knowledge Catalog MCP** (`https://dataplex.googleapis.com/mcp`) and execute governed semantic queries via **Looker MCP Server** (`https://<LOOKER>/mcp` or MCP Toolbox `--prebuilt looker`).
3. **Non-Looker Consumers:** Data science teams, ML pipelines, and external BI/analytics tools that query **BigQuery Gold Data Products** directly, governed by the exact same IAM, per-user OAuth 2.0 credentials, and BigQuery Row-Level Security (RLS) / Column-Level Security (CLS) policies.

---

## The 3 Options of Conversational Analytics on Google Cloud

Across this entire repository—both in the **OKF v0.2 Knowledge Bundle** and the **Production Reference Templates**—every guide, architecture pattern, and Technical Design Document (TDD) is organized around **three distinct implementation options**:

| Option | Architecture & Description | When to Use | How Security (RLS / CLS) Is Handled | What Is Included in This Repo |
| :--- | :--- | :--- | :--- | :--- |
| **Option 1: Conversational Analytics OOTB** | Native conversational interface built directly into **Looker (Google Cloud Core)** and **BigQuery Studio** (also available in **Gemini Enterprise**). Users select a curated Looker Explore or BigQuery dataset/agent and ask questions in plain language. | Business users and analysts already working in Looker or BigQuery Studio who need self-service natural language exploration and chart generation with **zero custom frontend or backend development**. | Inherits the logged-in user's **Looker session** (`Model Sets`, `access_grant`, `access_filter`) and passes the user's **OAuth 2.0 token** to BigQuery (`SESSION_USER()`) for BigQuery Row-Level Security (RLS) and Column-Level Security (CLS). | **Production Setup Template & Track A TDD** ([templates/option-1-ootb-setup/](templates/option-1-ootb-setup/README.md) + [Option 1 TDD](templates/option-1-ootb-setup/docs/TECHNICAL_DESIGN_DOCUMENT.md)): 0–100 LookML Readiness Auditor, Knowledge Catalog Glossary & Context Set Bootstrapper, Terraform IaC, and **OKF Playbooks** ([option_1_ootb/](okf-bundles/conversational-analytics-gcp/option_1_ootb/index.md)). |
| **Option 2: Conversational Analytics API (`CA API`)** | Managed Google Cloud API (`geminidataanalytics.googleapis.com`) and Native Looker 4.0 `ConversationalAnalytics` API (`/api/4.0/conversational_analytics/chat`) that expose Google's conversational reasoning engine over Looker Explores, BigQuery tables, or operational DBs via REST/gRPC. | Embedding conversational analytics into an **existing enterprise intranet portal, customer/supplier portal, or chat workspace (Slack / Teams / custom web app)** using Google's managed reasoning engine (**zero `google-adk` and zero Firestore required**). | Stateless or stateful `DataAgent` configuration; the calling application passes the **user's OAuth 2.0 credentials** (`Authorization: Bearer` / `X-Looker-Token`) on each request so Looker and BigQuery enforce RLS/CLS per user. | **Standalone Production Boilerplate & Track B TDD** ([templates/option-2-ca-api-backend/](templates/option-2-ca-api-backend/README.md) + [Option 2 TDD](templates/option-2-ca-api-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md)) + **OKF Guides** ([option_2_ca_api/](okf-bundles/conversational-analytics-gcp/option_2_ca_api/index.md)). |
| **Option 3: Custom Conversational Analytics (`google-adk`)** | Custom multi-agent system built with **Google Agent Development Kit (`google-adk`)**, orchestrating custom prompts, Two-Tier Firestore Vector Memory (or Vertex AI Memory Bank), and specialist tools—including **Google Cloud Knowledge Catalog MCP** (`https://dataplex.googleapis.com/mcp`) and **Looker MCP Server** (`https://<LOOKER>/mcp`). | Complex conversational workflows requiring **custom multi-step reasoning, cross-tool orchestration (Looker + Knowledge Catalog + BigQuery + external APIs), deterministic SQL guardrails, or bespoke UI integration**. | Propagates the **user's OAuth 2.0 identity** (or verified Looker user session) per request via request-isolated `ContextVar`s (`bq_user_token`, `looker_user_token`) to the Looker MCP Server, Knowledge Catalog MCP, and BigQuery. | **Standalone Production Boilerplate & Track C TDD** ([templates/option-3-custom-agent-backend/](templates/option-3-custom-agent-backend/README.md) + [Option 3 TDD](templates/option-3-custom-agent-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md)) + **OKF Guides** ([option_3_custom_agent/](okf-bundles/conversational-analytics-gcp/option_3_custom_agent/index.md)). |

---

## How Google Cloud Knowledge Catalog Works with Looker, BigQuery & Agents

**Google Cloud Knowledge Catalog** (formerly Dataplex Universal Catalog) acts as the enterprise metadata, governance, and semantic context plane across BigQuery and Looker ([Architecture Overview](okf-bundles/conversational-analytics-gcp/architecture/knowledge_catalog_and_context_graph.md)):

1. **Automated Looker Core Metadata & Lineage Harvesting (11 Entity Levels):**
   * Looker (Google Cloud Core) includes a 1P live connector (`--catalog-integration-enabled`) that automatically indexes **11 Looker entity types** (`Looker instance`, `Agent`, `Dashboard`, `Dashboard element`, `Explore`, `Look`, `LookML dashboard`, `LookML dashboard element`, `LookML project`, `Model`, and `View`) alongside `reference` and `schema-join` entry links (`BigQuery Silver -> BigQuery Gold Data Product -> Looker Explore -> Looker Dashboard / Agent`).
2. **Standardized Business Glossaries & Enriched Metadata:**
   * Centralizes governed Business Glossaries for Finance, Purchasing, Supply Chain, and Commerce KPIs (e.g., *Purchase Price Variance (PPV)*, *On-Time In-Full (OTIF)*, *Net Revenue Retention (NRR)*, *Average Order Value (AOV)*) with deterministic `[SQL MAPPING RULE]` blocks linked directly to BigQuery columns and Looker Explores.
3. **Regional Context Sets (`EntryGroup.type = "context-set"`):**
   * Created in **Knowledge Studio** or via the Catalog API ([Context Sets Deep Dive](okf-bundles/conversational-analytics-gcp/knowledge_catalog/knowledge_studio_and_context_sets.md)), a Context Set (`projects/{project}/locations/{location}/entryGroups/{id}`) packages four structured entry conventions into an IAM-governed (`dataplex.entryGroups.setIamPolicy`), hermetic grounding container linked to **Data Products** (`additional_context`):
     * `concepts_<id>` (`entryType: generic`, aspect `dataplex-types.global.glossary-term-aspect`)
     * `query-templates_<path>` (`entryType: query-template`, aspect `dataplex-types.global.query-template`)
     * `semantic-models_<id>` (`entryType: semantic-model`, aspect `dataplex-types.global.semantic-model`)
     * `documents_<path>` (`entryType: document`, aspect `dataplex-types.global.overview`)
4. **Automatic Background Resolution (Options 1 & 2) vs. Stateless MCP (`2026-07-28`) & `lookupContext` API (Option 3):**
   * **In Option 1 (OOTB) and Option 2 (CA API):** The managed Google Cloud `chat` and `queryData` endpoints **automatically** resolve Knowledge Catalog metadata, Data Insights, Business Glossaries, and Context Sets in the background—your Option 2 backend makes **zero** direct Knowledge Catalog API or MCP calls.
   * **In Option 3 (Custom `google-adk` Agent):** Custom and autonomous agents connect to the **Knowledge Catalog Remote MCP Server** (`https://dataplex.googleapis.com/mcp`), **Data Lineage Remote MCP Server** (`https://datalineage.googleapis.com/mcp`), or the two-step **`search_entries(semantic_search=True)` $\rightarrow$ `lookup_context` API** to retrieve token-budgeted schemas, `frequent_joins`, data quality scores, Business Glossaries, and Context Sets before generating SQL or routing to **Looker MCP**.

---

## Repository Structure

```text
conversational-analytics-gcp/
├── README.md                                    # Master overview of all 3 Options of Conversational Analytics on GCP
├── AGENTS.md                                    # AI Agent instructions & architectural guardrails across Options 1, 2 & 3
├── plugin.json                                  # Agent plugin manifest (enables ~/.gemini/config/plugins symlink)
├── skills/                                      # Workspace Agent Skills (SKILL.md) paired with the OKF v0.2 Knowledge Bundle
│   ├── ca-option-advisor/                       # Skill: Interactive 8-dimension Option 1/2/3 qualification & runbook generator
│   ├── ca-tdd-generator/                        # Skill: Track A (Option 1), Track B (Option 2) & Track C (Option 3) TDD author
│   ├── ca-option-1-ootb-and-knowledge-catalog/  # Skill: LookML 0-100 readiness audit & Knowledge Catalog bootstrapper
│   ├── ca-option-2-api-deployer/                # Skill: Pure CA API backend (bq / looker via gcp_ca_api or looker_api)
│   ├── ca-option-3-adk-multi-agent-deployer/    # Skill: Custom google-adk + Looker/Knowledge Catalog MCP + Firestore KNN
│   └── conversational-analytics-app/            # Skill: Lightweight greenfield app scaffolder (references/ + minimal starter templates/)
├── scripts/
│   └── ca_option_advisor.py                     # Interactive & CLI 8-Dimension Enterprise Option Advisor & Setup Generator
├── okf-bundles/
│   ├── conversational-analytics-gcp/            # Validated OKF v0.2 Knowledge Bundle (52 files, 41 concepts)
│   │   ├── index.md                             # Root OKF v0.2 entrypoint & knowledge graph index
│   │   ├── log.md                               # Chronological bundle provenance & activity log
│   │   ├── architecture/                        # 3-Option Decision Matrix, TDD Blueprints (Track A/B/C), Security, Perf
│   │   ├── knowledge_catalog/                   # lookupContext API, Enrichment, Context Sets, Lineage MCP
│   │   ├── memory/                              # 4-Tier Memory Taxonomy, CA API Native State, Agent Engine, Firestore KNN
│   │   ├── option_1_ootb/                       # Option 1 (OOTB): Looker & BigQuery Studio Agents + Readiness Playbooks
│   │   ├── option_2_ca_api/                     # Option 2 (CA API): Google Cloud CA API + Native Looker 4.0 CA API (21 endpoints)
│   │   ├── option_3_custom_agent/               # Option 3 (google-adk): Dual-MCP (Looker + Knowledge Catalog), A2A, Guardrails
│   │   ├── computations/                        # OKF Attested Computations (BigQuery JOBS cost audit & Looker telemetry)
│   │   └── references/                          # IAM Roles Matrix, Quotas, SQL Attester & Reference Skills
│   └── conversational-analytics-gcp-okf.zip     # Portable packaged OKF v0.2 archive
└── templates/
    ├── option-1-ootb-setup/                     # Option 1 Setup: LookML 0-100 Readiness Auditor, Knowledge Catalog Bootstrapper & Terraform
    ├── option-2-ca-api-backend/                 # Option 2 Boilerplate: Pure CA API Backend (NO google-adk, NO Firestore, NO custom KC client)
    ├── option-3-custom-agent-backend/           # Option 3 Boilerplate: Custom google-adk + Dual-MCP + Firestore Vector Memory
    └── frontend-web-and-looker-extension/       # Shared Frontend: React Web App & Looker Extension (for Option 2 or Option 3)
```

---

## Detailed Breakdown of Each Part of the Repository

### 0. Workspace Agent Skills (`skills/*/SKILL.md` + `AGENTS.md`) + OKF v0.2 Knowledge Bundle (`okf-bundles/`)
This repository pairs **executable Workspace Agent Skills** ([AGENTS.md](AGENTS.md) and `skills/*/SKILL.md`) with the **Open Knowledge Format (OKF) v0.2 Knowledge Bundle** (`okf-bundles/conversational-analytics-gcp/`):
* **Why Both?**
  * **Workspace Agent Skills (`skills/*/SKILL.md` + `AGENTS.md`)** provide **Progressive Disclosure & Actionable Runbooks**: AI coding agents (Antigravity, Gemini CLI, Claude Code, Cursor) automatically index the lightweight YAML frontmatter (`name` + `description`) of each skill and enforce the strict architectural boundaries in [AGENTS.md](AGENTS.md) (e.g., never adding `google-adk` or Firestore to Option 2) without bloating the context window.
  * **OKF v0.2 Knowledge Bundle (`okf-bundles/conversational-analytics-gcp/`)** provides the **deep, source-attested Reference Knowledge Graph** (41 concepts, 52 Markdown files, attested SQL computations, and citations) that each skill selectively loads on demand.
* **Included Workspace Skills:**
  1. [`ca-option-advisor`](skills/ca-option-advisor/SKILL.md) — Qualify requirements across 8 enterprise dimensions and generate a tailored `SETUP_RUNBOOK.md`.
  2. [`ca-tdd-generator`](skills/ca-tdd-generator/SKILL.md) — Generate a Track A (Option 1), Track B (Option 2), or Track C (Option 3) Technical Design Document.
  3. [`ca-option-1-ootb-and-knowledge-catalog`](skills/ca-option-1-ootb-and-knowledge-catalog/SKILL.md) — Audit LookML readiness (`0–100`) and bootstrap Knowledge Catalog Glossaries & Context Sets.
  4. [`ca-option-2-api-deployer`](skills/ca-option-2-api-deployer/SKILL.md) — Configure, run, test, and deploy the pure Option 2 CA API backend across BigQuery and Looker (`LOOKER_CA_ENGINE=gcp_ca_api` or `looker_api`).
  5. [`ca-option-3-adk-multi-agent-deployer`](skills/ca-option-3-adk-multi-agent-deployer/SKILL.md) — Configure, evaluate, and deploy the Option 3 `google-adk` multi-agent system with Looker MCP, Knowledge Catalog MCP, and Firestore Vector Memory.
  6. [`conversational-analytics-app`](skills/conversational-analytics-app/SKILL.md) — Scaffold a lightweight, greenfield conversational analytics app from scratch (React + Vite, Next.js, Node.js/Express, Streamlit local-only, or minimal FastAPI SSE + ADK `DataAgentToolset`), bundled with on-demand `references/` (API quirks, 5-star BigQuery feedback capture, UX patterns) and minimal starter `templates/` (formatted `DataTable` + UTF-8 BOM CSV export, `Feedback` widget, live `smoke_test.py`).
* **Use as a Local Agent Plugin:** To make all workspace skills available globally across projects, symlink this repository into your agent's local plugins directory:
  ```bash
  mkdir -p ~/.gemini/config/plugins
  ln -s "$(pwd)" ~/.gemini/config/plugins/conversational-analytics-gcp
  ```

### 1. Open Knowledge Format (OKF) v0.2 Bundle (`okf-bundles/conversational-analytics-gcp/`)
A human-and-machine-verifiable knowledge base ([index.md](okf-bundles/conversational-analytics-gcp/index.md)) that any engineer or AI coding assistant (Antigravity, Gemini CLI, Cursor, Claude Code) can load to evaluate options, audit readiness, or generate Technical Design Documents across all 3 Options:
* **`architecture/` — 3-Option Strategy, TDD Blueprints, Security & Performance**
  * [3-Option Decision Matrix](okf-bundles/conversational-analytics-gcp/architecture/decision_matrix.md): Side-by-side comparison of **Option 1 (OOTB)**, **Option 2 (CA API)**, and **Option 3 (`google-adk` Custom Agent)**.
  * [TDD Blueprint & Option Comparison Guide](okf-bundles/conversational-analytics-gcp/architecture/tdd_blueprint_and_authoring_guide.md): Defines the distinct Technical Design Document structures for **Track A (Option 1 OOTB)**, **Track B (Option 2 CA API Backend)**, and **Track C (Option 3 Custom `google-adk` Platform)**.
  * [Knowledge Catalog & Context Graph Architecture](okf-bundles/conversational-analytics-gcp/architecture/knowledge_catalog_and_context_graph.md), [Local Dev vs. Production Deployment](okf-bundles/conversational-analytics-gcp/architecture/local_dev_vs_production_deployment.md), [Performance & Latency Engineering](okf-bundles/conversational-analytics-gcp/architecture/performance_and_latency_engineering.md), [Enterprise Security Defense-in-Depth](okf-bundles/conversational-analytics-gcp/architecture/security_defense_in_depth.md), [Authentication & RLS](okf-bundles/conversational-analytics-gcp/architecture/authentication_and_rls.md), [Semantic Layer Readiness](okf-bundles/conversational-analytics-gcp/architecture/semantic_layer_readiness.md), and [Evaluation & Observability](okf-bundles/conversational-analytics-gcp/architecture/evaluation_and_observability.md).
* **`knowledge_catalog/` — Google Cloud Knowledge Catalog (Dataplex) Across All 3 Options**
  * [Knowledge Studio, Context Graph & Context Sets](okf-bundles/conversational-analytics-gcp/knowledge_catalog/knowledge_studio_and_context_sets.md), [LookupContext API, Discovery Agent & Looker Core Sync](okf-bundles/conversational-analytics-gcp/knowledge_catalog/lookup_context_and_discovery_agent.md), [Automated Enrichment & Self-Learning](okf-bundles/conversational-analytics-gcp/knowledge_catalog/enrichment_tasks_and_self_learning.md), and [Remote MCP (`2026-07-28`), Toolbox & Data Lineage MCP](okf-bundles/conversational-analytics-gcp/knowledge_catalog/knowledge_catalog_mcp_and_lineage.md).
* **`memory/` — Memory & State Management (Option 1 UI State vs. Option 2 `ConversationReference` vs. Option 3 Firestore KNN / Memory Bank)**
  * [Memory Taxonomy](okf-bundles/conversational-analytics-gcp/memory/memory_taxonomy.md), [CA API Native Session & Context](okf-bundles/conversational-analytics-gcp/memory/ca_api_session_and_context.md), [Vertex AI Agent Engine Memory Bank](okf-bundles/conversational-analytics-gcp/memory/agent_engine_memory_bank.md), and [Custom Vector Memory Stores](okf-bundles/conversational-analytics-gcp/memory/custom_memory_stores.md).
* **`computations/` & `references/skills/` — Attested SQL Computations & Executable Agent Skills**
  * Includes [Assess & Setup Option (`assess-and-setup-option`)](okf-bundles/conversational-analytics-gcp/references/skills/assess-and-setup-option.md), [Author a Conversational Analytics TDD (`write-ca-tdd`)](okf-bundles/conversational-analytics-gcp/references/skills/write-ca-tdd.md), [Run on BigQuery (`run-on-bq`)](okf-bundles/conversational-analytics-gcp/references/skills/run-on-bq.md), and [Run on Looker (`run-on-looker`)](okf-bundles/conversational-analytics-gcp/references/skills/run-on-looker.md).

---

### 2. Option 1: Conversational Analytics OOTB Setup & Readiness (`templates/option-1-ootb-setup/` & `option_1_ootb/`)
Because **Option 1** runs natively inside Looker (Google Cloud Core), BigQuery Studio, and Gemini Enterprise, it requires **zero custom backend code**. This repository provides both the automated readiness/provisioning toolkit and the engineering playbooks:
* **7-Chapter Option 1 (Track A) TDD**: [templates/option-1-ootb-setup/docs/TECHNICAL_DESIGN_DOCUMENT.md](templates/option-1-ootb-setup/docs/TECHNICAL_DESIGN_DOCUMENT.md)
* **Automated 0–100 LookML & Semantic Readiness Auditor**: [scripts/audit_semantic_readiness.py](templates/option-1-ootb-setup/scripts/audit_semantic_readiness.py) gates LookML projects on Primary Key Integrity, Business Descriptions, Synonym Tags, Partition Pruning (`always_filter`/`sql_always_where`), Aggregate Awareness (`aggregate_table`), and Technical Key Hiding (`hidden: yes`).
* **Knowledge Catalog (Dataplex) Bootstrapper**: [scripts/bootstrap_knowledge_catalog.py](templates/option-1-ootb-setup/scripts/bootstrap_knowledge_catalog.py) validates and seeds Two-Tier Business Glossaries (with mandatory 4-part `[SQL MAPPING RULE]` blocks for KPIs like `PPV`, `OTIF`, `NRR`, `AOV`) and Regional Knowledge Studio Context Sets (`EntryGroup.type = "context-set"` with `concepts_*`, `query-templates_*`, `semantic-models_*`, `documents_*`) from [config/knowledge_catalog_seed.yaml](templates/option-1-ootb-setup/config/knowledge_catalog_seed.yaml).
* **Terraform IaC, CA AgentOps (GA) & FinOps Audit View**: [infra/terraform/main.tf](templates/option-1-ootb-setup/infra/terraform/main.tf) enables required APIs, binds persona-based IAM roles (including the 5 read-only **CA AgentOps GA Monitoring Dashboard** roles), and creates the `conversation_logs.v_bq_ca_cost_and_job_audit` view.
* **OKF Playbooks**: [Looker Conversational Analytics Guide](okf-bundles/conversational-analytics-gcp/option_1_ootb/looker_conversational_analytics.md), [LookML Optimization Playbook](okf-bundles/conversational-analytics-gcp/option_1_ootb/lookml_optimization_playbook.md), [BigQuery Conversational Analytics Guide](okf-bundles/conversational-analytics-gcp/option_1_ootb/bigquery_conversational_analytics.md), and [BigQuery Metadata Playbook](okf-bundles/conversational-analytics-gcp/option_1_ootb/bigquery_metadata_playbook.md).

---

### 3. Option 2: Conversational Analytics API (`CA API`) Boilerplate (`templates/option-2-ca-api-backend/`)
A production-ready, stateless FastAPI backend for **Option 2** with **zero `google-adk`, zero Firestore, and zero direct Knowledge Catalog API/MCP calls from the backend**.

#### Choosing Between the Two Option 2 Engines (`LOOKER_CA_ENGINE`)
| Capability | **Native Looker 4.0 API** (`LOOKER_CA_ENGINE=looker_api`) | **Google Cloud CA API** (`LOOKER_CA_ENGINE=gcp_ca_api`) |
| :--- | :--- | :--- |
| **Best For** | Looker-first apps that want **UI-visible Looker Agents**, **Dashboard Agents**, **Explore-URL Golden Queries**, and **LookML UDD export** | Multi-source apps across **BigQuery**, **Looker Explores**, **Looker Studio**, and **AlloyDB / Spanner / Cloud SQL (`queryData`)** |
| **Underlying API** | Looker API `4.0.26.24` (`/api/4.0/conversational_analytics/chat` + all 21 `ConversationalAnalytics` endpoints) | `geminidataanalytics.googleapis.com` (`DataAgentService`, `DataChatService`) |
| **Auth Required** | Looker OAuth (`X-Looker-Token`) or Looker API3 keys (`LOOKER_CLIENT_ID` / `LOOKER_CLIENT_SECRET`) — **no GCP CA API IAM required** | Google Cloud IAM (`Authorization: Bearer` / ADC) + Looker credentials when querying Looker |
| **Multi-Turn Memory** | Stored natively in Looker (`/api/4.0/conversations/*`); backend automatically persists user + system turns via `POST /api/4.0/conversations/{id}/messages` (`LOOKER_AUTO_PERSIST_MESSAGES=true`) | Managed natively by GCP (`ConversationReference` in `locations/global`) or stateless `messages[]` |
| **Endpoints in Option 2** | Unified `POST /v1/chat/stream` & `/v1/chat` **plus** all 21 direct routes under `/v1/looker-native/*` & `POST /v1/looker-native/chat/stream` | Unified `POST /v1/chat/stream` & `/v1/chat`, `/v1/agents`, `/v1/conversations`, `/v1/db/query-data` |

* **8-Chapter Option 2 (Track B) TDD**: [templates/option-2-ca-api-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md](templates/option-2-ca-api-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md)
* **Complete Native Looker 4.0 Walkthrough & 21-Endpoint Reference**: [templates/option-2-ca-api-backend/README.md](templates/option-2-ca-api-backend/README.md) and [OKF Native Looker 4.0 CA API Guide](okf-bundles/conversational-analytics-gcp/option_2_ca_api/looker_native_ca_api.md)
* **Dual Managed CA API Engines**:
  * **Google Cloud CA API (`geminidataanalytics.googleapis.com`)**: `app/agent_manager.py` (Cloud `DataAgent` CRUD & IAM sharing), `app/streaming.py` (SSE streaming of `thought`, `generated_sql`, `data_result`, and native **Vega-Lite** `vega_config` charts), and `app/db_query.py` (`queryData` for AlloyDB, Spanner, Cloud SQL).
  * **Native Looker 4.0 `ConversationalAnalytics` API (`/api/4.0/...`, v4.0.26.24)**: `app/looker_native_ca.py` implementing all **21** official Looker 4.0 endpoints (Explore & Dashboard Agents, LookML UDD exports, Golden Queries, Conversations, Messages, and true incremental HTTP streaming on `/api/4.0/conversational_analytics/chat` with `thinking_mode` and automatic post-turn persistence via `POST /api/4.0/conversations/{id}/messages`).
* **100% Native CA API Conversation Memory (`app/memory.py`)**: Uses Google Cloud (`projects/*/locations/global/conversations/*`) or Looker (`/api/4.0/conversations/*`) `ConversationReference` (or stateless `DataAgentContext` / `InlineContext`)—no Firestore needed.
* **Automatic Background Knowledge Catalog Resolution**: The managed `chat` and `queryData` endpoints automatically consume Knowledge Catalog table/column metadata, Data Insights, Business Glossaries, and Context Sets in the background—requiring zero Knowledge Catalog API or MCP calls from your Option 2 backend.
* **Per-User OAuth RLS/CLS Passthrough & Security (`app/auth.py` & `app/security/middleware.py`)**: Forwards caller OAuth 2.0 tokens (`Authorization: Bearer` / `X-Looker-Token`) so Looker and BigQuery enforce RLS/CLS per user, plus sliding-window rate limiting and **Google Cloud Model Armor** screening.
* **Managed CA AgentOps (GA), Dual-Export OpenTelemetry & LookML Gap Logger (`app/observability/telemetry.py`, `app/bq_logger.py`, `app/evaluator.py`)**: Zero-instrumentation **Conversational Analytics AgentOps (GA)** across BigQuery Studio (`Agents > Monitoring`), Cloud Trace execution spans, and Cloud Trace $\rightarrow$ BigQuery Linked Datasets (privacy-safe with zero Customer Core Content), paired with Dual-Export container OpenTelemetry (`init_tracing`), opt-in LookML gap logging (`conversation_logs.lookml_gaps`), and LLM-as-a-Judge evaluation.
* **Terraform IaC & Cloud Run Deployment**: `infra/terraform/main.tf` and `deploy/cloudrun-service.yaml`.

---

### 4. Option 3: Custom Conversational Analytics (`google-adk`) Boilerplate (`templates/option-3-custom-agent-backend/`)
A production-ready custom multi-agent platform for **Option 3**, built with **Google ADK (`google-adk`)** and deployable to **Cloud Run Multi-Container** or **Vertex AI Agent Engine**:
* **10-Chapter Option 3 (Track C) CADP TDD**: [templates/option-3-custom-agent-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md](templates/option-3-custom-agent-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md)
* **Hierarchical Multi-Agent Specialist Topology (`app/agents/root_agent.py` & `app/agents/specialist_agents.py`)**:
  * **`root_agent`**: Orchestrator, cross-platform router, and Two-Tier Memory Manager (`save_memory_tool`, `search_memory_tool`).
  * **`looker_agent`**: Curated Looker Semantic Layer specialist that queries **Knowledge Catalog (`lookupContext` on `@looker` entries)** first to discover governed LookML Models, Explores, dimensions, measures, and Business Glossaries, then executes verified semantic queries via **Looker MCP** / Looker SDK (`app/agents/looker_sdk_tools.py`) + [skills/looker-mcp-analyst/SKILL.md](templates/option-3-custom-agent-backend/skills/looker-mcp-analyst/SKILL.md).
  * **`query_agent`**: Cross-platform discovery & BigQuery SQL specialist powered by **Knowledge Catalog (`lookupContext` / MCP)** + `app/agents/knowledge_catalog_tools.py` (`_is_permitted` Zero-Trust Dataset Silo Guardrail, Two-Tier Glossary `[SQL MAPPING RULE]` parser, and 45s-timeout `run_sql_query`) + [skills/knowledge-catalog-mcp/SKILL.md](templates/option-3-custom-agent-backend/skills/knowledge-catalog-mcp/SKILL.md), [skills/sql-analyst/SKILL.md](templates/option-3-custom-agent-backend/skills/sql-analyst/SKILL.md), and [skills/query-disambiguation/SKILL.md](templates/option-3-custom-agent-backend/skills/query-disambiguation/SKILL.md).
  * **`visualization_agent`**: Interactive charting specialist generating **Apache ECharts** (`generate_echarts_config`) and **Vega-Lite** (`create_chart`) specs via [skills/graph-generator/SKILL.md](templates/option-3-custom-agent-backend/skills/graph-generator/SKILL.md).
  * **`a2a_subagent.py`**: Agent2Agent (A2A) protocol discovery (`/.well-known/agent.json`) and remote agent delegation.
* **Dual Production Deployment Tracks**:
  * **Cloud Run (`make deploy-cloudrun`)**: Multi-container [`deploy/cloudrun-service.yaml`](templates/option-3-custom-agent-backend/deploy/cloudrun-service.yaml), [`Dockerfile`](templates/option-3-custom-agent-backend/Dockerfile), [`deploy/cloudbuild.yaml`](templates/option-3-custom-agent-backend/deploy/cloudbuild.yaml), and [`infra/terraform/main.tf`](templates/option-3-custom-agent-backend/infra/terraform/main.tf).
  * **Vertex AI Agent Engine (`make deploy-agent-engine`)**: Managed `ReasoningEngine` deployment via [`deploy_agent_engine.py`](templates/option-3-custom-agent-backend/deploy_agent_engine.py).
* **Dual-MCP Integration (`app/agents/mcp_toolsets.py`)**:
  * **Looker MCP (`build_looker_mcp_toolset`)**: Connects to **Looker-Managed Remote MCP** (`https://<LOOKER_INSTANCE_URL>/mcp` with per-user `X-Looker-Token` OAuth passthrough) or **MCP Toolbox Sidecar** (`--prebuilt looker`), protected by a **3-tier `tool_filter`** (`LOOKER_ANALYTICS_MCP_TOOLS`, `LOOKER_CONTENT_MCP_TOOLS`, `LOOKER_DIAGNOSTICS_MCP_TOOLS`) that blocks LookML file/branch deletion tools.
  * **Knowledge Catalog MCP (`build_knowledge_catalog_mcp_toolset`) & Data Lineage MCP**: Connects to `https://dataplex.googleapis.com/mcp` (or `--prebuilt dataplex` sidecar) to search across both `system=BIGQUERY` tables, `system=Looker` Explores, and regional Context Sets (`EntryGroup.type = "context-set"`).
* **3-Layer Deterministic SQL Guardrails (`app/guardrails/attestation.py`)**: `sqlglot` read-only AST verification, `10 GB` BigQuery `--dry_run` byte cap, and OKF **Attested Computation** loader/verifier.
* **Two-Tier Memory Architecture (`app/memory/firestore_memory.py` & `app/memory/session_and_memory_bank.py`)**:
  * **Short-Term Session Store**: `FirestoreSessionService` (`adk_sessions/{app}_{user}_{session}`).
  * **Long-Term Semantic KNN Vector Memory**: Tenant-isolated `users/{user_id}/memories` subcollection indexed with 768-dimensional Vertex AI `text-embedding-005` Cosine KNN (`find_nearest`) and `GLOBAL` vs. `AGENT_SPECIFIC` memory scopes (plus `VertexAiMemoryBankService`).
* **4-Pillar AgentOps Lifecycle (`app/observability/telemetry.py`, `scripts/sync_evals_to_bigquery.py`, `tests/eval/domain_easy_kpis.evalset.json`)**:
  * Golden `.evalset.json` evaluation suites synced to `adk_logs.dim_metric_runs` & `dim_metric_items`, Dual-Export OpenTelemetry `CloudTraceSpanExporter`, `BigQueryAgentAnalyticsPlugin` (22 analytical SQL views in `infra/bigquery_views/adk_analytics_views.sql` & Cross-Project Authorized Views), and trace-correlated `LoggingPlugin`.
* **3-Project Terraform IaC & Declarative Onboarding (`config/agent_config.yaml`, `infra/terraform/main.tf`)**: Provisions the 3-project separation of duties (`bq_data_project_id`, `bq_execution_project_id`, `project_id`), Firestore Native 768-dim Flat Vector Index, Cloud Run Service + Eval Job, and least-privilege IAM (including `roles/mcp.toolUser`).

---

### 5. Unified Frontend (`templates/frontend-web-and-looker-extension/`)
A dual-build React + Vite + Tailwind CSS frontend ([README.md](templates/frontend-web-and-looker-extension/README.md)) that connects to either **Option 2 (`option-2-ca-api-backend`)** or **Option 3 (`option-3-custom-agent-backend`)**:
* Renders incremental reasoning steps (`thought`, `tool_call`), syntax-highlighted SQL/LookML queries, interactive **Vega-Lite** & **Apache ECharts** visualizations, and live Looker Explore drill-through links (`query_url` / `generate_embed_url`).
* Compiles as both a standalone Web Application (`npm run build:web`) and a single-file **Looker Extension SDK** bundle (`npm run build:looker` $\rightarrow$ `dist/bundle.js`).
