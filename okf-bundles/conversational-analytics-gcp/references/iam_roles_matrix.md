---
type: Reference
title: IAM Roles & Permissions Matrix for Conversational Analytics
description: Complete reference of Google Cloud IAM roles, Looker instance permissions, and Vertex AI Agent Engine service account grants required across all three Conversational Analytics options.
generated:
  by: antigravity-agent/1.0
  at: "2026-10-27T15:20:00Z"
verified:
  by: human:architecture-board
  at: "2026-10-27T15:20:00Z"
sources:
  - id: ca-auth
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/authentication
  - id: ca-access-control
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/access-control
  - id: ca-bq-context
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq
  - id: kc-remote-mcp
    type: doc
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp
---

# IAM Roles & Permissions Matrix

## 1. Gemini Data Analytics (`geminidataanalytics`) IAM Roles

| Role Name | Role ID | Key Permissions | Typical Principal |
|---|---|---|---|
| **Gemini Data Analytics Data Agent Owner** | `roles/geminidataanalytics.dataAgentOwner` | Full CRUD + IAM sharing (`get`, `list`, `create`, `update`, `delete`, `getIamPolicy`, `setIamPolicy`) on DataAgents and Conversations [^ca-access-control] | CI/CD Pipeline SA, Lead Data Architect |
| **Gemini Data Analytics Data Agent Creator** | `roles/geminidataanalytics.dataAgentCreator` | Create new DataAgent resources (`dataAgents.create`) [^ca-access-control] | Data Analysts, Developers |
| **Gemini Data Analytics Data Agent Editor** | `roles/geminidataanalytics.dataAgentEditor` | Modify existing DataAgent context (`get`, `list`, `update`) [^ca-access-control] | Analytics Engineers, Context Curators |
| **Gemini Data Analytics Data Agent Viewer** | `roles/geminidataanalytics.dataAgentViewer` | View DataAgent configuration and interact in chat (`get`, `list`, `chat`) [^ca-access-control] | Application Backend SA, End Users |
| **Gemini Data Analytics Data Agent User** | `roles/geminidataanalytics.dataAgentUser` | Chat with published DataAgents (`chat`, `conversations.*`) [^ca-access-control] | End Users, Peer Agents |
| **Gemini Data Analytics Stateless Chat User** | `roles/geminidataanalytics.dataAgentStatelessUser` | Invoke `chat` with `inline_context` without persisted agent resources [^ca-access-control] | Stateless Custom Agent SAs |

## 2. BigQuery IAM Roles (Required alongside CA API Roles)

Granting `geminidataanalytics` roles alone does **not** grant access to underlying BigQuery tables [^ca-auth]. Every caller (user or service account) must also hold:

| Role Name | Role ID | Purpose |
|---|---|---|
| **BigQuery User** | `roles/bigquery.user` | Required on the billing project to submit `capi_*` query jobs (`bigquery.jobs.create`) [^ca-auth] |
| **BigQuery Data Viewer** | `roles/bigquery.dataViewer` | Required on target datasets/tables to read schema metadata and table rows (`bigquery.tables.getData`, `bigquery.tables.get`) [^ca-auth] |
| **BigQuery Data Editor** | `roles/bigquery.dataEditor` | Required ONLY during `DataAgent` creation/update if `LookerGoldenQuery` conversion is triggered (creates temporary dataset `looker_ca_temp_dataset`) [^ca-bq-context] |
| **BigQuery Resource Viewer** | `roles/bigquery.resourceViewer` | Required for auditing `INFORMATION_SCHEMA.JOBS_BY_PROJECT` cost and slot metrics |

## 3. Looker Permissions (Required for Looker Data Sources)

Whether authenticating via Looker OAuth tokens (`Credentials.oauth.secret`) or Looker API keys (`Credentials.oauth.token`), the Looker user must have a Looker Role containing [^ca-auth]:
- `access_data`
- `explore`
- `see_lookml_dashboards` / `see_looks` (for dashboard drill-through)
- Model-set access covering the target LookML model (`looker_explore_references[].looker_model`).

## 4. Vertex AI Agent Engine & ADK Roles (Option 3)

| Role Name | Role ID | Purpose |
|---|---|---|
| **Vertex AI User** | `roles/aiplatform.user` | Invoke Gemini models, Vertex AI Agent Engine (`ReasoningEngine`), `VertexAiSessionService`, and `VertexAiMemoryBankService` |
| **Storage Object Admin** | `roles/storage.objectAdmin` | Required on the `staging_bucket` during `vertexai.agent_engines.create` deployment |
| **Secret Manager Secret Accessor** | `roles/secretmanager.secretAccessor` | Required by Cloud Run / Agent Engine SAs to read Looker API keys or OAuth client secrets |

## 5. Google Cloud Knowledge Catalog & Remote MCP Roles (All Options)

| Role Name | Role ID | Purpose |
|---|---|---|
| **Dataplex Catalog Viewer** | `roles/dataplex.catalogViewer` | Call `lookupContext` API, search catalog entries, read Business Glossaries, Data Profiles, Data Quality scores, and Custom Aspects [^kc-remote-mcp] |
| **Dataplex Catalog Editor / Admin** | `roles/dataplex.catalogEditor` / `roles/dataplex.catalogAdmin` | Create/update Database `contextSets`, attach custom aspects, and curate Business Glossaries [^kc-remote-mcp] |
| **MCP Tool User** | `roles/mcp.toolUser` | Required (`mcp.tools.call`) to invoke tools on the Knowledge Catalog Remote MCP Server (`https://dataplex.googleapis.com/mcp`) [^kc-remote-mcp] |

## Related Concepts

- [Authentication, IAM & Row-Level Security](../architecture/authentication_and_rls.md)
- [Google Cloud Knowledge Catalog: Active Context Graph](../architecture/knowledge_catalog_and_context_graph.md)
- [Quotas, Limits & Error Troubleshooting](quotas_limits_and_errors.md)
- [Data Agent Provisioning & IAM Sharing](../option_2_ca_api/data_agent_provisioning.md)
