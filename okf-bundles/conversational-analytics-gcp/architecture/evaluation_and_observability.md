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
---

# BigQuery Cost Governance

Conversational Analytics agents execute real SQL queries against BigQuery. Because a single natural language question may trigger up to **3 automatic self-correction retries** if a generated SQL query fails validation or execution, cost guardrails are mandatory in production.[^ca-manage-costs][^ca-limitations]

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
