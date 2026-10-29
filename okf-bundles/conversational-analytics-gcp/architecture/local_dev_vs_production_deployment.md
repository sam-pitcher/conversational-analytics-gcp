---
type: Playbook
title: "Local Development vs. Production Deployment Across All 3 Options"
description: Side-by-side comparison and step-by-step instructions for running Conversational Analytics locally versus deploying to production on Cloud Run, Vertex AI Agent Engine, and Terraform.
tags: [architecture, deployment, local-development, cloud-run, agent-engine, terraform, docker-compose, ci-cd]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-28T10:10:00Z }
verified: { by: human:architecture-board, at: 2026-10-28T10:10:00Z }
stale_after: 2027-04-28T00:00:00Z
sources:
  - id: ca-overview
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview
    title: Conversational Analytics API overview
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-auth
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/authentication
    title: Authenticate user identity and connect to a data source
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: kc-mcp-toolbox
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/pre-built-tools-with-mcp-toolbox
    title: Use pre-built tools with MCP Toolbox for Databases
    author: google-cloud-docs/1.0
    last_modified: 2026-10-22T00:00:00Z
---

# Local Development vs. Production Deployment Matrix

| Dimension | Option 1: Out-of-the-Box (OOTB) | Option 2: Conversational Analytics API Backend | Option 3: Custom Agent Backend (ADK / Agent Engine) |
| :--- | :--- | :--- | :--- |
| **Local Runtime** | Looker IDE Development Mode + BigQuery Studio Console + Antigravity CLI (`agy`) for testing Knowledge Catalog context.[^kc-mcp-toolbox] | `uvicorn app.main:app --reload` or `docker compose up` with local ADC (`gcloud auth application-default login`) and `.env`. | `adk web` / `uvicorn app.main:app --reload` + local MCP Toolbox binary (`./toolbox --prebuilt looker --prebuilt dataplex`).[^kc-mcp-toolbox] |
| **Production Compute** | 100% Google-managed (Looker Core / BigQuery Studio / Looker Iframe Embed). | **Cloud Run v2 Service** (stateless autoscaling HTTP/SSE proxy with `--no-cpu-throttling` and `--timeout=300`). | **Option A:** **Vertex AI Agent Engine** (managed ADK runtime + Memory Bank).<br>**Option B:** **Cloud Run Multi-Container** (FastAPI + MCP Toolbox sidecar). |
| **Authentication (Local)** | Developer's interactive Google Account / Looker personal API key. | Developer ADC (`gcloud auth application-default login`) + local `.env` Looker test credentials. | Developer ADC + local `.env` + local MCP Toolbox stdio/HTTP. |
| **Authentication (Prod)** | Looker OAuth / SAML / OIDC or Signed SSO Embed; BigQuery IAM. | Cloud Run dedicated Service Account + **Secret Manager** mounts + End-User OAuth Bearer / IAP JWT pass-through.[^ca-auth] | Agent Engine Service Agent or Cloud Run SA + **Secret Manager** + End-User OAuth pass-through. |
| **Session & Memory (Local)** | Managed in Looker/BigQuery UI. | In-memory sliding window (`ConversationMemoryManager`) or local Redis container (`docker-compose.yml`). | ADK `InMemorySessionService` + local OKF bundle path. |
| **Session & Memory (Prod)** | Managed in Looker/BigQuery UI. | Cloud CA API Stateful Conversations (`locations/global`) + Redis/Firestore cache + BigQuery `conversation_logs`.[^ca-overview] | `VertexAiSessionService` + `VertexAiMemoryBankService` + Redis TTL cache for Knowledge Catalog `lookupContext`. |
| **Infrastructure as Code** | LookML Git integration + `gcloud dataplex` aspect registration scripts. | `infra/terraform/` (Cloud Run, Secret Manager, least-privilege IAM, BigQuery audit dataset) + `deploy/cloudbuild.yaml`. | `infra/terraform/` + `deploy_agent_engine.py` + `deploy/cloudrun-service.yaml` + `deploy/cloudbuild.yaml`. |

# Step-by-Step: Running Locally vs. Production by Option

## Option 1: Out-of-the-Box (Looker & BigQuery Agents)
1. **Local / Dev Mode Validation:**
   * In Looker, switch to **Development Mode** to test LookML dimension/measure `description:` tags, `synonyms:`, and Explore joins before pushing to production.
   * For BigQuery + Knowledge Catalog, test custom governance aspects (`OfficialDataProductSpec`) locally in Cloud Shell or your terminal using the **Antigravity CLI (`agy`)**:[^kc-mcp-toolbox]
     ```bash
     export DATAPLEX_PROJECT="your-gcp-project-id"
     agy plugin install https://github.com/gemini-cli-extensions/dataplex
     agy
     ```
2. **Production Promotion:**
   * Merge LookML changes to your production branch; Looker (Google Cloud core) automatically live-syncs updated Explores, Views, and Dashboards to Knowledge Catalog.[^ca-overview]
   * Share Looker Conversational Analytics agents via Looker Groups/Roles or embed via `<iframe src="https://<instance>/embed/conversations/<id>">`.

## Option 2: Conversational Analytics API Backend (`templates/option-2-ca-api-backend`)
1. **Running Locally (`make dev` or `docker compose up`):**
   ```bash
   cd templates/option-2-ca-api-backend
   cp .env.example .env
   gcloud auth application-default login
   make dev          # Runs uvicorn on http://127.0.0.1:8080 with hot reload
   # Or run with local Redis cache via Docker Compose:
   make docker-up
   ```
2. **Deploying to Production (`Terraform` + `Cloud Build` / `Cloud Run`):**
   ```bash
   # 1. Provision IAM, Secret Manager, BigQuery audit dataset, and Cloud Run via Terraform
   cd infra/terraform
   terraform init && terraform apply -var="project_id=your-gcp-project-id"

   # 2. Or deploy via Cloud Build CI/CD pipeline
   gcloud builds submit --config=deploy/cloudbuild.yaml .
   ```

## Option 3: Custom Agent Backend (`templates/option-3-custom-agent-backend`)
1. **Running Locally (`make dev` + Local MCP Toolbox):**
   ```bash
   cd templates/option-3-custom-agent-backend
   cp .env.example .env
   gcloud auth application-default login
   # Start FastAPI + MCP Toolbox sidecar (--prebuilt looker / dataplex) via Docker Compose:
   make docker-up
   ```
2. **Deploying to Production (Vertex AI Agent Engine OR Cloud Run Multi-Container):**
   * **Option A — Vertex AI Agent Engine (Managed ADK + Memory Bank):**
     ```bash
     python3 deploy_agent_engine.py
     ```
   * **Option B — Cloud Run Multi-Container (FastAPI + MCP Toolbox Sidecar):**
     ```bash
     gcloud run services replace deploy/cloudrun-service.yaml --region=us-central1
     ```

See also:
* [Performance & Latency Engineering](performance_and_latency_engineering.md)
* [Enterprise Security & Defense-in-Depth](security_defense_in_depth.md)
* [Production Deployment Playbook (Option 2)](/option_2_ca_api/ca_api_deployment_playbook.md)
* [Deploying on Vertex AI Agent Engine (Option 3)](/option_3_custom_agent/vertex_ai_agent_engine_deployment.md)
* [Deploying on Cloud Run (Option 3)](/option_3_custom_agent/cloud_run_custom_deployment.md)

[^ca-overview]: Conversational Analytics API overview
[^ca-auth]: Authenticate user identity and connect to a data source
[^kc-mcp-toolbox]: Use pre-built tools with MCP Toolbox for Databases
