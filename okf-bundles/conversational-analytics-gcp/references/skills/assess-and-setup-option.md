---
type: Playbook
title: "Assess & Setup the Right Conversational Analytics Option (assess-and-setup-option)"
description: "Executable decision framework and production setup playbook for evaluating enterprise requirements across 8 architectural dimensions, selecting Option 1 (OOTB), Option 2 (Direct CA API Backend), or Option 3 (Custom ADK Multi-Agent Platform), and executing the production setup checklist."
tags: [skill, decision-matrix, onboarding, setup, option-1, option-2, option-3, enterprise-readiness]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-28T11:30:00Z }
verified: { by: human:architecture-board, at: 2026-10-28T11:30:00Z }
stale_after: 2027-04-28T00:00:00Z
sources:
  - id: ca-overview
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview
    title: Build data agents and chat with your data | Conversational Analytics API
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-integration-patterns
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/integration-patterns
    title: Integration patterns for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Assess & Setup the Right Conversational Analytics Option (`assess-and-setup-option`)

Use this skill whenever an enterprise team asks **"Which Conversational Analytics option should we use?"** or **"Help us set up Conversational Analytics for our business."**

> **Automated CLI Companion:**
> Teams and agents can run `python3 scripts/ca_option_advisor.py` (interactively or via CLI flags) to score these 8 dimensions automatically and generate a tailored `SETUP_RECOMMENDATION.md` runbook.

---

## Step 1: Run the 8-Dimension Enterprise Qualification Questionnaire

Ask or evaluate the following 8 architectural questions before recommending an architecture or provisioning infrastructure:

| # | Qualification Dimension | Leads to **Option 1 (OOTB)** | Leads to **Option 2 (Direct CA API)** | Leads to **Option 3 (Custom `google-adk`)** |
| :--- | :--- | :--- | :--- | :--- |
| **1. Primary User Surface** | Where will users interact with the assistant? | Inside **Looker UI**, **BigQuery Studio**, **Gemini Enterprise**, or a **Looker Iframe Embed** | Custom web portal, customer/supplier portal, Slack, Microsoft Teams, or Google Chat | Custom multi-agent copilot, IDE/CLI via MCP, or cross-domain workflow app |
| **2. Data Sources** | Which systems must be queried in a single turn? | Looker Explores **or** BigQuery tables (within native console) | Looker (up to 5 Explores/agent), BigQuery, AlloyDB, Spanner, or Cloud SQL (`queryData`) | **Cross-platform in one turn** (Looker + BigQuery + Knowledge Catalog + unstructured RAG / external REST APIs) |
| **3. Orchestration & Tooling** | Do you need custom sub-agent routing or external tools? | No — single managed domain agent | No — Google Cloud CA API or Looker 4.0 CA API handles NL2SQL, Python interpreter, and charting | **Yes** — Hierarchical specialist agents (`root_agent`, `looker_agent`, `query_agent`, `visualization_agent`) + **Dual-MCP** |
| **4. Memory & Personalization** | How should conversation history and user preferences be stored? | Native console thread history | **100% Native CA API `ConversationReference`** (`locations/global` or `/api/4.0/conversations/*`) or stateless payload | **Two-Tier Firestore KNN Vector Memory** (`users/{uid}/memories` with `GLOBAL` vs `AGENT_SPECIFIC` scopes) or **Vertex AI Memory Bank** |
| **5. SQL Guardrails & Determinism** | Do compliance rules require pre-execution AST checks or byte caps before running SQL? | Standard BigQuery quotas & Looker `always_filter` rules | Managed CA API safety + parameterized secure views (`queryData`) | **3-Layer Deterministic Guardrails** (`sqlglot` read-only AST check, `10 GB` dry-run byte cap, `45s` timeout, OKF Attested Computations) + `_is_permitted` dataset silo |
| **6. Visualization Format** | Which chart rendering engine does the frontend require? | Native Looker / BigQuery Studio charts | Native **Vega-Lite v5** (`chart_spec` streamed directly from CA API) | Interactive **Apache ECharts** (`generate_echarts_config`), **Vega-Lite**, and Looker `query_url` / `generate_embed_url` links |
| **7. Security & RLS/CLS Model** | How is row-level and column-level security enforced? | Logged-in user's Looker session (`access_filter`, `access_grant`) & BigQuery OAuth (`SESSION_USER()`) | Per-request OAuth passthrough (`Authorization: Bearer` / `X-Looker-Token`) + **Model Armor** | Per-request `ContextVar` OAuth passthrough (`bq_user_token`, `looker_user_token`) across **3-Project Separation of Duties** + 3-tier Looker MCP `tool_filter` |
| **8. Engineering & Ops Appetite** | What level of custom backend infrastructure will the team maintain? | **Zero custom code** (Data & LookML modeling only) | **Thin stateless FastAPI proxy** on Cloud Run (**zero `google-adk`, zero Firestore**) | **Full AgentOps platform** on Cloud Run Multi-Container or Vertex AI Agent Engine with CI `.evalset.json` suites |

---

## Step 2: Apply the Deterministic Selection Rules

1. **Choose Option 1 (OOTB) if:**
   - Users work directly in Looker or BigQuery Studio (or an iframe embed of Looker), AND
   - They do not require a custom white-labeled chat API, multi-agent tool chaining, or custom pre-execution AST guardrails.
   - **Target Template:** `templates/option-1-ootb-setup/` + [Option 1 OOTB Playbooks](../../option_1_ootb/index.md).

2. **Choose Option 2 (Direct Conversational Analytics API) if:**
   - You need to embed conversational analytics into a custom web application, Looker Extension, Slack, or Teams bot over Looker, BigQuery, AlloyDB, Spanner, or Cloud SQL, AND
   - A single managed reasoning engine (`geminidataanalytics.googleapis.com` or Looker 4.0 `/api/4.0/conversational_analytics/chat`) satisfies the workflow without cross-tool multi-agent routing or custom vector memory.
   - **Critical Guardrail:** Do **not** introduce `google-adk` or Firestore in Option 2; use native `ConversationReference` state.
   - **Target Template:** `templates/option-2-ca-api-backend/` + `templates/frontend-web-and-looker-extension/`.

3. **Choose Option 3 (Custom `google-adk` Multi-Agent Platform) if ANY of the following are true:**
   - The assistant must orchestrate across multiple specialist domains in a single conversation (e.g., **Looker MCP** + **Knowledge Catalog MCP** + custom BigQuery SQL + external APIs/RAG).
   - Security/FinOps mandates **deterministic pre-execution SQL guardrails** (`sqlglot` AST validation, `10 GB` `--dry_run` byte gate, `_is_permitted` dataset allowlisting, or OKF Attested Computations).
   - Product requirements mandate **cross-session semantic user memory** (Firestore 768-dim KNN vector search with `GLOBAL` vs. `AGENT_SPECIFIC` scopes or Vertex AI Memory Bank) or custom **Apache ECharts** specs.
   - **Target Template:** `templates/option-3-custom-agent-backend/` + `templates/frontend-web-and-looker-extension/`.

---

## Step 3: Execute the Production Setup Runbook for the Selected Option

### Phase 0 (Mandatory for ALL Options): Semantic Layer & Knowledge Catalog Readiness
Before deploying any agent, run the automated readiness auditor and Knowledge Catalog bootstrapper in `templates/option-1-ootb-setup/`:
```bash
# 1. Audit LookML views/models or BigQuery schema metadata for CA readiness (0-100 rubric)
python3 templates/option-1-ootb-setup/scripts/audit_semantic_readiness.py \
  --lookml-dir /path/to/lookml

# 2. Validate & seed Two-Tier Business Glossaries ([SQL MAPPING RULE]) and Context Sets
python3 templates/option-1-ootb-setup/scripts/bootstrap_knowledge_catalog.py \
  --config templates/option-1-ootb-setup/config/knowledge_catalog_seed.yaml \
  --dry-run
```

### Track A Setup — Option 1 (`templates/option-1-ootb-setup/`)
1. **Provision APIs, IAM & FinOps Audit Views via Terraform:**
   ```bash
   make -C templates/option-1-ootb-setup tf-init
   make -C templates/option-1-ootb-setup tf-apply PROJECT_ID=your-gcp-project-id
   ```
2. **Apply Knowledge Catalog Glossaries & Context Sets:**
   ```bash
   make -C templates/option-1-ootb-setup bootstrap-catalog-apply PROJECT_ID=your-gcp-project-id
   ```
3. **Configure OOTB Agent & Golden Verified Queries:** Use `templates/option-1-ootb-setup/config/agent_definition.yaml` and review the 7-Chapter Track A TDD in `templates/option-1-ootb-setup/docs/TECHNICAL_DESIGN_DOCUMENT.md`.

### Track B Setup — Option 2 (`templates/option-2-ca-api-backend/`)
1. **Provision Cloud Run, Least-Privilege SA, Secret Manager & BigQuery Telemetry via Terraform:**
   ```bash
   make -C templates/option-2-ca-api-backend tf-init
   make -C templates/option-2-ca-api-backend tf-apply PROJECT_ID=your-gcp-project-id REGION=us-central1
   ```
2. **Deploy Stateless FastAPI CA API Proxy:**
   ```bash
   make -C templates/option-2-ca-api-backend deploy-cloudrun PROJECT_ID=your-gcp-project-id
   ```
3. **Connect Unified Frontend (Web App or Looker Extension):**
   ```bash
   cd templates/frontend-web-and-looker-extension && npm install && npm run build:web
   ```

### Track C Setup — Option 3 (`templates/option-3-custom-agent-backend/`)
1. **Configure 3-Project Separation of Duties & Dual-MCP in `config/agent_config.yaml`:**
   Set `project_id`, `bq_project`, `bq_execution_project`, `target_datasets`, `looker_instance_uri`, and `global_glossary_id` / `local_glossary_id`.
2. **Provision 3-Project IAM, Firestore 768-Dim Vector Index, BigQuery `adk_logs` & Cloud Run:**
   ```bash
   make -C templates/option-3-custom-agent-backend tf-init
   make -C templates/option-3-custom-agent-backend tf-apply PROJECT_ID=your-gcp-platform-project-id REGION=us-central1
   ```
3. **Deploy to Cloud Run Multi-Container or Vertex AI Agent Engine:**
   ```bash
   # Option A: Cloud Run Multi-Container (FastAPI + MCP Toolbox Sidecar)
   make -C templates/option-3-custom-agent-backend deploy-cloudrun PROJECT_ID=your-gcp-platform-project-id

   # Option B: Vertex AI Agent Engine + Managed Memory Bank
   make -C templates/option-3-custom-agent-backend deploy-agent-engine
   ```

---

## Related Documents

- [Conversational Analytics on GCP: 3-Option Decision Matrix](../../architecture/decision_matrix.md)
- [Conversational Analytics TDD Blueprint & Option Comparison Guide](../../architecture/tdd_blueprint_and_authoring_guide.md)
- [Author a Conversational Analytics TDD (`write-ca-tdd`)](write-ca-tdd.md)
- [Semantic Layer Readiness](../../architecture/semantic_layer_readiness.md)
