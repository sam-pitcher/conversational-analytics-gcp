---
type: Architecture
title: "Performance & Latency Engineering for Conversational Analytics"
description: Optimizing end-to-end response latency, Knowledge Catalog lookupContext caching, BigQuery slot/partition efficiency, Looker Aggregate Awareness, and Cloud Run SSE streaming configuration.
tags: [architecture, performance, latency, caching, bigquery, looker, knowledge-catalog, cloud-run, sse]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-28T10:10:00Z }
verified: { by: human:architecture-board, at: 2026-10-28T10:10:00Z }
stale_after: 2027-04-28T00:00:00Z
sources:
  - id: kc-retrieve-context
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context
    title: Retrieve context for data assets (LookupContext API)
    author: google-cloud-docs/1.0
    last_modified: 2026-10-22T00:00:00Z
  - id: ca-quotas
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/quotas-limits
    title: Conversational Analytics API quotas and limits
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-costs
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/cost-management
    title: Manage and optimize BigQuery costs for Conversational Analytics
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# End-to-End Latency Anatomy of a Data Agent Turn

A single conversational analytics turn traverses four distinct latency phases. Optimizing production performance requires targeting each phase specifically:

```
Total Turn Latency (Target: 2.5s – 6.0s TTFT, 5s – 15s Complete)
├── Phase 1: Context & Metadata Resolution (Target: < 50ms cached, 300–600ms uncached)
│   └── Knowledge Catalog `lookupContext`, Context Sets, Looker OAuth token, Memory Bank recall
├── Phase 2: LLM Reasoning & SQL/Looker Query Planning (Target: 1.5s – 3.5s)
│   └── Prompt token size (`context_budget`), few-shot Golden Query matching, Tier-1 template hit
├── Phase 3: Warehouse / BI Execution (Target: 0.5s – 4.0s)
│   └── BigQuery partition pruning & BI Engine, or Looker Aggregate Awareness & datagroup cache
└── Phase 4: Chart Generation & Python Synthesis (Target: 0.5s – 2.0s)
    └── SSE streaming chunk flushing, Vega-Lite spec emission, async background telemetry logging
```

# 1. Caching Knowledge Catalog `lookupContext` & Auth Tokens

Calling Knowledge Catalog's `lookupContext` API or exchanging Looker `client_credentials` on every single HTTP request adds `300ms–800ms` of avoidable network overhead and consumes Dataplex API quota.[^kc-retrieve-context]

* **TTL Caching for `lookupContext` (5–15 Minute TTL):** Table schemas, Business Glossary definitions, and `frequent_joins` change on deployment cadences—not millisecond cadences. Cache `lookupContext` and Context Set responses in an in-memory `TTLCache` or Redis keyed by `(resources_tuple, location, context_budget, format)` with a `300s–900s` TTL.
* **Token-Budget Tuning (`context_budget`):** Larger prompts increase LLM Time-to-First-Token (TTFT). Set `context_budget` in `lookupContext` to `"4000"`–`"6000"` characters (approx. 1,000–1,500 tokens) and keep `all_schema_fields=False` so Knowledge Catalog prunes irrelevant columns automatically.[^kc-retrieve-context]
* **Published Context over Inline Context:** In Option 2, bind `published_context` on the `DataAgent` resource rather than sending megabytes of `inline_context` on every `chat` request.

# 2. Three-Tier Context Set Short-Circuiting

In Knowledge Studio [Context Sets](/knowledge_catalog/knowledge_studio_and_context_sets.md), enforce the **Three-Tier Agent Consultation Hierarchy**:
1. **Tier 1 (`query-templates_*`) Short-Circuit:** Matching a parameterized Golden SQL query template skips multi-step schema exploration and LLM join synthesis entirely, cutting LLM reasoning latency by **50–70%**.
2. **Tier 2 (`semantic-models_*`):** Pre-defined join keys (`MANY_TO_ONE`) prevent the agent from running exploratory `SELECT DISTINCT` queries to guess foreign keys.

# 3. BigQuery & Looker Execution Acceleration

* **BigQuery Partitioning & Clustering:** Always Partition large fact tables by date/timestamp and enable `require_partition_filter = true`. Document the partition column in the Knowledge Catalog `guidelines` aspect so the agent always includes a `WHERE` filter.[^ca-costs][^kc-retrieve-context]
* **BigQuery BI Engine & Materialized Views:** Enable BI Engine reservation on datasets queried by executive data agents for sub-second in-memory scan acceleration.[^ca-costs]
* **Looker Aggregate Awareness & Datagroup Caching:** Define `aggregate_table:` blocks inside LookML Explores for common time/category rollups and set `persist_with:` datagroup policies so repeated conversational questions hit Looker's in-memory cache in `<100ms`.
* **Disable Python Code Interpreter When Not Needed:** In Option 2 `ConversationOptions`, set `analysis.python.disabled = True` unless the user explicitly requires Python post-processing; this eliminates container sandbox spin-up overhead.

# 4. Cloud Run & SSE Streaming Tuning

* **Eliminate Cold Starts (`--min-instances=1`):** Keep at least 1 warm instance on Cloud Run so the first user turn does not pay Python + gRPC client initialization latency.
* **CPU Always Allocated (`--no-cpu-throttling`):** Enable `--no-cpu-throttling` so background BigQuery audit logging threads (`bq_logger.py`) and async SSE streams are never throttled between HTTP frames.
* **Disable Proxy Buffering (`X-Accel-Buffering: no`):** Always return `X-Accel-Buffering: no` and `Cache-Control: no-cache` on SSE endpoints so `thought` chunks render immediately in the browser (`<500ms` perceived latency).
* **Concurrency & Quotas:** Cloud CA API enforces per-project RPM quotas (`Chat` requests per minute).[^ca-quotas] Configure Cloud Run `--concurrency=40` and apply sliding-window per-user rate limiting in FastAPI middleware.

See also:
* [Local Development vs. Production Deployment](local_dev_vs_production_deployment.md)
* [Enterprise Security & Defense-in-Depth](security_defense_in_depth.md)
* [Attested Computation: BigQuery Cost & Job Audit](/computations/bq_ca_cost_and_job_audit.md)

[^kc-retrieve-context]: Retrieve context for data assets (LookupContext API)
[^ca-quotas]: Conversational Analytics API quotas and limits
[^ca-costs]: Manage and optimize BigQuery costs for Conversational Analytics
