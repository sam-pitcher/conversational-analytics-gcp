---
type: Playbook
title: CA API Production Backend Deployment Playbook
description: Deploying templates/option-2-ca-api-backend on Cloud Run or Vertex AI Agent Engine with gRPC streaming, project quota isolation, and memory integration.
tags: [option-2, ca-api, cloud-run, agent-engine, deployment, fastapi, playbook]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:26:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:26:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-overview
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview
    title: Build data agents and chat with your data | Conversational Analytics API
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-manage-costs
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs
    title: Manage BigQuery costs for Conversational Analytics API agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-sdk-guide
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-sdk
    title: Build a data agent using the Python SDK
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Architecture of the Option 2 Vanilla Backend (`templates/option-2-ca-api-backend`)

The Option 2 template repository provides a production-ready **FastAPI + `google-cloud-geminidataanalytics`** backend that can be deployed to **Cloud Run** with **zero `google-adk`, zero Firestore, and zero direct Knowledge Catalog API/MCP calls from the backend**.

It supports all four data source tracks and all three native CA API state/context modes, with a strict separation between **Environment Variables (`.env`)**, **HTTP Headers (`Authorization`, `X-Looker-Token`)**, **Admin Provisioning (`POST /v1/agents`)**, and **User Chat Payloads (`POST /v1/chat/stream` & `POST /v1/chat` accepting `{question, conversation_id, agent_id?, thinking_mode?}`)**:
1. **Stateful Conversations (`ConversationReference` & Native Looker 4.0):** Managed 100% natively by Google Cloud (`projects/*/locations/global/conversations/{conversation_id}`) via `POST /v1/conversations` and `POST /v1/chat/stream`, or by Looker 4.0 (`/api/4.0/conversations/{conversation_id}` with automatic post-turn persistence via `POST /api/4.0/conversations/{id}/messages` when `LOOKER_CA_ENGINE=looker_api` and `LOOKER_AUTO_PERSIST_MESSAGES=true`) (**no Firestore required**).
2. **Stateless Multi-Turn with Saved Agent (`DataAgentContext`):** Client-supplied `messages[]` array replayed on each turn with zero server-side session database.
3. **Stateless Inline Context (`InlineContext`):** Server-configured inline context (`CA_DATASOURCE_TYPE`, `BQ_TABLES` / `LOOKER_*`, `CA_SYSTEM_INSTRUCTION`) for zero-provisioning local development or lightweight portals.
4. **Operational Database Natural Language Querying (`queryData`):** Direct `/v1beta` integration for AlloyDB, Spanner, and Cloud SQL (`POST /v1/db/query-data`), with server-enforced `DB_PARAMETERIZED_SECURE_VIEWS_ONLY=true` and automatic background Knowledge Catalog `context_set_id` resolution.

# Production Checklist

## 1. Dedicated Billing Project & API Enablement
Isolate the agent in a dedicated Google Cloud project to enforce project-level and per-user BigQuery daily query usage quotas:[^ca-manage-costs]

```bash
gcloud services enable \
  geminidataanalytics.googleapis.com \
  bigquery.googleapis.com \
  looker.googleapis.com \
  cloudaicompanion.googleapis.com \
  dataplex.googleapis.com \
  run.googleapis.com \
  --project="${PROJECT_ID}"
```

## 2. Service Account & IAM Binding
Grant the backend service account (or end-user OAuth principals) the minimum required roles (see [IAM Roles Matrix](/references/iam_roles_matrix.md)):

```bash
# For stateful/governed agent chat
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${BACKEND_SA}" \
  --role="roles/geminidataanalytics.dataAgentUser"

# For stateless inline chat
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${BACKEND_SA}" \
  --role="roles/geminidataanalytics.dataAgentStatelessUser"

# For operational database queryData (v1beta)
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${BACKEND_SA}" \
  --role="roles/geminidataanalytics.queryDataUser"
```

## 3. Cloud Run Timeout & Streaming Configuration
Because complex multi-Explore or Python-assisted queries can take 30–180 seconds (and the SDK recommends `timeout=300` up to `600` seconds), configure Cloud Run request timeout to `600s` and disable response buffering for Server-Sent Events (SSE):[^ca-sdk-guide]

```bash
gcloud run deploy ca-api-backend \
  --source ./templates/option-2-ca-api-backend \
  --region "${REGION}" \
  --project "${PROJECT_ID}" \
  --service-account "${BACKEND_SA}" \
  --timeout 600 \
  --concurrency 40 \
  --set-env-vars="GCP_PROJECT_ID=${PROJECT_ID},GCP_LOCATION=${LOCATION}"
```

[^ca-overview]: Build data agents and chat with your data | Conversational Analytics API
[^ca-manage-costs]: Manage BigQuery costs for Conversational Analytics API agents
[^ca-sdk-guide]: Build a data agent using the Python SDK
