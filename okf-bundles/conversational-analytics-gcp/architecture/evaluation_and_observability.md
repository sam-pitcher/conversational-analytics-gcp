---
type: Architecture
title: Evaluation, Cost Governance, and Observability
description: Golden query benchmarking, BigQuery byte caps, quota unit math, retry mechanics, and production telemetry.
tags: [architecture, evaluation, cost-management, quotas, observability, bigquery, looker]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:20:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:20:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-manage-costs
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs
    title: Manage BigQuery costs for Conversational Analytics API agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-quotas
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/quotas
    title: Quotas and limits for the Conversational Analytics API
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-limitations
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/known-limitations
    title: Conversational Analytics API known limitations
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-agentops-docs
    resource: https://docs.cloud.google.com/bigquery/docs/create-data-agents#monitor_agents_and_conversations
    title: Monitor agents and conversations (Conversational Analytics AgentOps)
    author: google-cloud-docs/1.0
    last_modified: 2026-11-04T00:00:00Z
  - id: ca-agentops-iam
    resource: https://docs.cloud.google.com/bigquery/docs/create-data-agents#required_roles_and_permissions
    title: Required roles and permissions for BigQuery data agents & monitoring
    author: google-cloud-docs/1.0
    last_modified: 2026-11-04T00:00:00Z
  - id: ca-agentops-blog
    resource: https://discuss.google.dev/t/introducing-observability-for-conversational-analytics-in-google-cloud/393924
    title: Introducing Observability for Conversational Analytics in Google Cloud
    author: google-cloud-community/1.0
    last_modified: 2026-11-04T00:00:00Z
---

# Conversational Analytics Monitoring & Observability — CA AgentOps (GA)

**Conversational Analytics AgentOps (Monitoring & Observability)** is **Generally Available (GA)** across **BigQuery Studio**, the **Conversational Analytics API (`geminidataanalytics.googleapis.com` — Option 2)**, **Scoped BigQuery CA agents published to Gemini Enterprise**, and **Looker Conversational Analytics** (GA in Looker 26.12+).[^ca-agentops-docs][^ca-agentops-blog]

Anchored directly on the **Google Cloud Observability Platform** (`Cloud Monitoring` and `Cloud Trace`), CA AgentOps provides zero-instrumentation visibility into active usage, token consumption, execution latency, and end-to-end trace statuses across Option 1 and Option 2 deployments without requiring custom code changes.[^ca-agentops-docs][^ca-agentops-blog]

## 1. Capabilities by Enterprise Persona

| Persona | Native Surface | Key Telemetry & Capabilities |
| :--- | :--- | :--- |
| **Agent Owners & Data Stewards** | **BigQuery Studio Agents Hub (`Agents > Monitoring`)** | Out-of-the-box, zero-configuration dashboard tracking active agents, unique and weekly active users, conversation volume, top agents, top knowledge sources, top users by question volume, daily estimated token usage, BigQuery bytes and slots billed, answer success rates, and turn latency trends (including Scoped BigQuery CA agents published to Gemini Enterprise).[^ca-agentops-docs] |
| **Platform Engineers & Admins** | **Cloud Trace Explorer & Cloud Monitoring** | Step-by-step execution traces breaking down turn latency across **metadata resolution**, **LLM reasoning**, and **SQL execution** to isolate bottlenecks, paired with real-time operational metrics and SLO alerting in Cloud Monitoring.[^ca-agentops-docs][^ca-agentops-blog] |
| **FinOps Teams** | **BigQuery Linked Datasets + `INFORMATION_SCHEMA.JOBS`** | Link the Cloud Trace bucket to a BigQuery dataset to retain telemetry beyond the default 30-day window, join agent trace spans with `INFORMATION_SCHEMA.JOBS`, and attribute Total Cost of Ownership (TCO) across business units, users, and custom labels.[^ca-agentops-docs] |

## 2. Privacy-by-Design vs. Opt-In Turn-Level Conversation Logging

Enterprise deployments distinguish between two complementary telemetry layers:[^ca-agentops-docs]

1. **Layer 1 — Managed CA AgentOps (`Cloud Monitoring` & `Cloud Trace`):**
   * **Privacy-by-Design:** Strictly strips all **Customer Core Content**—raw user prompts, LLM thoughts, generated SQL, and query results are **never** written to Cloud Monitoring or Cloud Trace. Only aggregated operational metrics (usage, latency, token counts, bytes billed, execution status) and sanitized trace metadata are recorded.[^ca-agentops-docs]
   * **Enterprise Controls:** Supports VPC Service Controls (VPC-SC), least-privilege predefined and custom IAM roles, fail-closed Organization Policy checks, and $>99\%$ availability and latency SLOs.[^ca-agentops-docs]
2. **Layer 2 — Turn-Level Conversation Logging (`BigQuery Agent Analytics` / Option 2 `app/bq_logger.py`):**
   * Organizations that also require turn-level auditing of actual user questions, synthesized agent responses, generated SQL, and semantic gaps in their own BigQuery tables can enable **Conversational Analytics Conversation Logging (BigQuery Agent Analytics)** per agent or use the async BigQuery logger (`app/bq_logger.py`) in Option 2.[^ca-agentops-docs]

## 3. Required Read-Only IAM Roles for the Agents Monitoring Dashboard

To grant team members, SREs, or FinOps auditors read-only access to the **Agents > Monitoring** dashboard in BigQuery Studio and Cloud Trace Explorer, assign the following 5 predefined IAM roles on the project:[^ca-agentops-iam]

* **Gemini Data Analytics Viewer:** `roles/geminidataanalytics.viewer`
* **Monitoring Viewer:** `roles/monitoring.viewer`
* **Cloud Trace User:** `roles/cloudtrace.user`
* **Logs Viewer:** `roles/logging.viewer`
* **Gemini for Google Cloud User:** `roles/cloudaicompanion.user`

---

# BigQuery Cost Governance & Token Billing Readiness (Jan 1, 2027)

* **Commercial Token Billing Timeline:** Conversational Analytics commercial token pricing takes effect on **January 1, 2027** (until then, Trial SKUs carry a 100% promotional discount so organizations can enable CA AgentOps to baseline token consumption and forecast spend at no token cost). Standard Google Cloud Observability (`Cloud Monitoring` and `Cloud Trace`) pricing applies to telemetry storage/ingestion.[^ca-agentops-docs]
* **Warehouse Execution Guardrails:** Conversational Analytics agents execute real SQL queries against BigQuery. Because a single natural language question may trigger up to **3 automatic self-correction retries** if a generated SQL query fails validation or execution, cost guardrails are mandatory in production.[^ca-manage-costs][^ca-limitations]

## 1. Three-Tier Cost Protection Strategy

| Control Tier | Mechanism | Configuration Target | Behavior When Exceeded |
| :--- | :--- | :--- | :--- |
| **1. Per-Query Cap** | `big_query_max_billed_bytes` | `published_context.options.datasource.big_query_max_billed_bytes` or `inline_context.options.datasource.big_query_max_billed_bytes` | Agent runs a BigQuery dry-run before execution; if estimated bytes > cap, the query aborts with **$0 billed**.[^ca-manage-costs] |
| **2. Per-User Daily Quota** | BigQuery API `Query usage per day per user` | Dedicated Agent Billing Project (`IAM & Admin > Quotas`) | Hard-stops individual runaway users (e.g., 1 TiB/user/day).[^ca-manage-costs] |
| **3. Project Daily Quota** | BigQuery API `Query usage per day` | Dedicated Agent Billing Project (`IAM & Admin > Quotas`) | Hard-stops aggregate daily project spend (e.g., 10 TiB/day).[^ca-manage-costs] |

> **Important Limitations:**
> * BigQuery byte caps (`big_query_max_billed_bytes`) and daily usage quotas apply only to **on-demand billing** projects, not projects using BigQuery Editions slot reservations.[^ca-manage-costs]
> * Per-agent BigQuery job labels are not natively injected by the Conversational Analytics API; isolate high-volume agents into dedicated GCP billing projects to track and cap spend per agent.[^ca-manage-costs]

## 2. Auditing Costs via Attested Computations
Use the sanctioned computations in this bundle to monitor agent query costs and performance deterministically:
* [BigQuery Conversational Analytics Cost & Job Audit](/computations/bq_ca_cost_and_job_audit.md)
* [Looker Conversational Analytics Query Telemetry](/computations/looker_ca_query_telemetry.md)

# Quota Math & Concurrency Planning

When sizing Cloud Run or Vertex AI Agent Engine concurrency, account for the Conversational Analytics API's **8x quota unit multiplier** on `chat` requests:[^ca-quotas][^ca-limitations]

| API Surface | Effective Limit | Console Quota Display | Notes |
| :--- | :--- | :--- | :--- |
| **All API Requests (Project)** | 1,800 QPM (30 QPS) | 1,800 RPM | Covers management + chat calls.[^ca-quotas] |
| **All API Requests (Per User)** | 600 QPM (10 QPS) | 600 RPM | Per user per project.[^ca-quotas] |
| **`chat` Requests (Project & Per User)** | **30 QPM** | **240 quota units/min** | Each `chat` call consumes **8 quota units**.[^ca-quotas][^ca-limitations] |
| **A2A Requests (`message:send` / `:stream`)** | 600 QPM (10 QPS) | 600 RPM | Per project per agent.[^ca-limitations] |
| **Database `queryData` Requests** | 50 QPM | 50 RPM | Per project across AlloyDB, Spanner, Cloud SQL.[^ca-limitations] |

See [Quotas, Limits, and Errors Reference](/references/quotas_limits_and_errors.md) for complete payload truncation and row limits.

# Accuracy Evaluation Framework

1. **Golden Dataset Curating:** Maintain a benchmark suite of 50–100 representative business questions paired with verified SQL or Looker Explore queries.
2. **Matched Query Verification:** When testing questions covered by `example_queries`, verify that the stream emits a `matched_query` reference confirming semantic match against the verified template.
3. **AST Equivalence Attestation:** For novel generated queries, compare the emitted `DataQuery.generated_sql` against expected SQL ASTs using [sql-equality.py](/references/attesters/sql-equality.py) and [Deterministic Guardrails and Attestation](/option_3_custom_agent/deterministic_guardrails_and_attestation.md).

[^ca-manage-costs]: Manage BigQuery costs for Conversational Analytics API agents
[^ca-quotas]: Quotas and limits for the Conversational Analytics API
[^ca-limitations]: Conversational Analytics API known limitations
[^ca-agentops-docs]: Monitor agents and conversations (Conversational Analytics AgentOps)
[^ca-agentops-iam]: Required roles and permissions for BigQuery data agents & monitoring
[^ca-agentops-blog]: Introducing Observability for Conversational Analytics in Google Cloud

