---
type: Attested Computation
title: Looker Conversational Analytics Query Telemetry
description: Deterministic Looker System Activity query configuration targeting the History Explore to audit query volume, runtime latency, cache hit rates, and error rates for Conversational Analytics API and OOTB Looker agents.
generated:
  by: antigravity-agent/1.0
  at: "2026-10-27T15:20:00Z"
verified:
  by: human:architecture-board
  at: "2026-10-27T15:20:00Z"
runtime: Looker
skills:
  - ../references/skills/run-on-looker.md
sources:
  - id: ca-render-looker
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/render-looker-data
  - id: ca-troubleshoot
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/troubleshoot-ca-errors
---

# Summary

When Conversational Analytics executes queries against a Looker Explore (in either [Option 1 OOTB](../option_1_ootb/looker_conversational_analytics.md), [Option 2 CA API](../option_2_ca_api/ca_api_overview.md), or [Option 3 Custom Agent](../option_3_custom_agent/mcp_and_looker_integration.md)), Looker records the query execution in the `system__activity` model (`history` Explore) [^ca-render-looker] [^ca-troubleshoot]. This attested computation retrieves per-model and per-explore query counts, average execution runtime, and error statuses over the last 30 days.

## Parameters & Execution

Execute this computation against your Looker instance using the [Looker Execution Skill (`run-on-looker`)](../references/skills/run-on-looker.md).

# Computation

```json
{
  "model": "system__activity",
  "view": "history",
  "fields": [
    "history.created_date",
    "history.source",
    "query.model",
    "query.view",
    "user.email",
    "history.query_run_count",
    "history.average_runtime",
    "history.cache_result_query_count",
    "history.status"
  ],
  "filters": {
    "history.created_date": "30 days",
    "history.source": "conversational_analytics%,api%,mcp%"
  },
  "sorts": [
    "history.created_date desc",
    "history.query_run_count desc"
  ],
  "limit": "500"
}
```

## Related Concepts

- [BigQuery Conversational Analytics Cost & Job Audit](bq_ca_cost_and_job_audit.md)
- [Evaluation, Telemetry & Cost Governance](../architecture/evaluation_and_observability.md)
- [LookML Optimization Playbook](../option_1_ootb/lookml_optimization_playbook.md)
