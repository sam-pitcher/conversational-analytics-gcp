---
type: Attested Computation
title: BigQuery Conversational Analytics Cost & Job Audit
description: Deterministic BigQuery INFORMATION_SCHEMA.JOBS query that audits all SQL jobs executed by the Conversational Analytics API (capi_ prefix), calculating total bytes billed, slot time, and failure rate per user and day.
generated:
  by: antigravity-agent/1.0
  at: "2026-10-27T15:20:00Z"
verified:
  by: human:architecture-board
  at: "2026-10-27T15:20:00Z"
runtime: bigquery
skills:
  - ../references/skills/run-on-bq.md
attesters:
  - ../references/attesters/sql-equality.py
sources:
  - id: ca-manage-costs
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs
  - id: ca-troubleshoot
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/troubleshoot-ca-errors
---

# Summary

The Conversational Analytics API (`geminidataanalytics.googleapis.com`) prefixes every BigQuery query job it initiates with `job_id LIKE 'capi_%'` [^ca-manage-costs]. This attested computation queries `region-us.INFORMATION_SCHEMA.JOBS_BY_PROJECT` over the trailing 30 days to provide deterministic visibility into per-user query volume, total terabytes billed, slot-hours consumed, and job failure rates [^ca-manage-costs] [^ca-troubleshoot].

## Parameters & Execution

Execute this computation using the [BigQuery Execution Skill (`run-on-bq`)](../references/skills/run-on-bq.md). Adjust the region qualifier (`region-us`) to match your BigQuery dataset location.

# Computation

```sql
SELECT
   DATE(creation_time) AS query_date,
   user_email,
   COUNT(1) AS total_ca_jobs,
   COUNTIF(error_result IS NOT NULL) AS failed_ca_jobs,
   ROUND(SAFE_DIVIDE(COUNTIF(error_result IS NOT NULL), COUNT(1)) * 100, 2) AS error_rate_pct,
   ROUND(SUM(total_bytes_billed) / POW(1024, 4), 6) AS total_tb_billed,
   ROUND(SUM(total_bytes_billed) / POW(1024, 4) * 6.25, 4) AS estimated_on_demand_cost_usd,
   ROUND(SUM(total_slot_ms) / (1000 * 60 * 60), 4) AS total_slot_hours,
   APPROX_QUANTILES( TIMESTAMP_DIFF(end_time, start_time, MILLISECOND), 100 )[OFFSET(95)] AS p95_execution_latency_ms
FROM
  `region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE
  creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
  AND job_id LIKE 'capi_%'
  AND job_type = 'QUERY'
GROUP BY
  query_date,
  user_email
ORDER BY
  query_date DESC,
  total_tb_billed DESC;
```

## Related Concepts

- [Evaluation, Telemetry & Cost Governance](../architecture/evaluation_and_observability.md)
- [Deterministic Guardrails & OKF Attested Computations](../option_3_custom_agent/deterministic_guardrails_and_attestation.md)
- [Looker Conversational Analytics Query Telemetry](looker_ca_query_telemetry.md)
