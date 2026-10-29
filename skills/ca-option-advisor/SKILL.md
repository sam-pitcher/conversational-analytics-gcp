---
name: ca-option-advisor
description: >-
  Evaluates enterprise requirements across 8 architectural dimensions to recommend
  Option 1 (OOTB), Option 2 (Direct Conversational Analytics API Backend), or Option 3
  (Custom google-adk Multi-Agent Platform with Dual-MCP) and generates a tailored setup runbook.
  Use when a user asks which Conversational Analytics option to choose or how to compare Options 1, 2, and 3.
---

# Conversational Analytics Option Advisor (`ca-option-advisor`)

Use this skill to help teams determine whether **Option 1 (OOTB)**, **Option 2 (Direct CA API Backend)**, or **Option 3 (Custom `google-adk` Multi-Agent Platform)** fits their use case, and generate an executable setup plan.

## 1. Quick Decision Summary

| Dimension | **Option 1: OOTB** (`templates/option-1-ootb-setup`) | **Option 2: Direct CA API Backend** (`templates/option-2-ca-api-backend`) | **Option 3: Custom `google-adk` Platform** (`templates/option-3-custom-agent-backend`) |
| :--- | :--- | :--- | :--- |
| **User Surface** | Looker UI, BigQuery Studio, Gemini Enterprise, Looker Iframe Embed | Custom Web Portal, Looker Extension, Slack / Teams Bot | Multi-Agent Enterprise Copilot, IDE/CLI via MCP, Cross-Domain App |
| **Reasoning Engine** | Managed Google Cloud / Looker UI | Managed `geminidataanalytics.googleapis.com` (`gcp_ca_api`) **or** Native Looker 4.0 `/api/4.0/conversational_analytics/chat` (`looker_api`) | Self-hosted `google-adk` `Runner` (`root_agent`, `looker_agent`, `query_agent`, `visualization_agent`) |
| **Knowledge Catalog** | Automatic background resolution | **Automatic background resolution** by `chat` / `queryData` (**zero backend KC API/MCP calls**) | Explicit **Knowledge Catalog Remote MCP** (`https://dataplex.googleapis.com/mcp`) & `lookupContext` tools |
| **Memory & State** | Native UI thread history | **100% Native CA API `ConversationReference`** or stateless `messages[]` (**zero Firestore**) | **Two-Tier Firestore KNN Vector Memory** (`adk_sessions` + 768-dim `users/{uid}/memories`) or Vertex AI Memory Bank |
| **SQL Guardrails** | BigQuery quotas & Looker `always_filter` | Managed CA API + `bq_max_billed_bytes` + parameterized secure views (`queryData`) | **3-Layer Deterministic Guardrails** (`sqlglot` AST, 10 GB dry-run gate, 45s timeout, OKF Attested SQL) + `_is_permitted` dataset silo |

## 2. Run the Automated Option Advisor CLI

Execute [`scripts/ca_option_advisor.py`](scripts/ca_option_advisor.py) with the user's requirements to generate a deterministic recommendation and `SETUP_RUNBOOK.md`:

```bash
python3 scripts/ca_option_advisor.py \
  --surface custom_portal \
  --sources ca_api_sources \
  --multi-agent false \
  --memory native_thread \
  --sql-guardrails managed \
  --charts native_or_vega \
  --project-id your-gcp-project-id \
  --output SETUP_RUNBOOK.md
```

## 3. Deep-Dive OKF References (Progressive Disclosure)
* [3-Option Decision Matrix & 11 Official Integration Patterns](okf-bundles/conversational-analytics-gcp/architecture/decision_matrix.md)
* [Knowledge Catalog & Active Context Graph Architecture](okf-bundles/conversational-analytics-gcp/architecture/knowledge_catalog_and_context_graph.md)
* [Security Defense-in-Depth (RLS/CLS, OAuth Passthrough & Model Armor)](okf-bundles/conversational-analytics-gcp/architecture/security_defense_in_depth.md)
