---
type: Playbook
title: Execute Attested Computation on BigQuery
description: Step-by-step instructions for executing BigQuery SQL attested computations safely with dry-run cost estimation and JSON output formatting.
generated:
  by: antigravity-agent/1.0
  at: "2026-10-27T15:20:00Z"
verified:
  by: human:architecture-board
  at: "2026-10-27T15:20:00Z"
sources:
  - id: ca-manage-costs
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs
---

# Execute Attested Computation on BigQuery (`run-on-bq`)

Use this playbook whenever executing an `Attested Computation` with `runtime: bigquery` (such as [BigQuery Conversational Analytics Cost & Job Audit](../../computations/bq_ca_cost_and_job_audit.md)) [^ca-manage-costs].

## Step 1: Perform a Dry Run First

Always verify the query syntax and estimated bytes processed using `--dry_run` before executing:

```bash
bq query \
  --use_legacy_sql=false \
  --dry_run \
  --project_id="${GCP_PROJECT_ID}" \
  "<SQL_FROM_COMPUTATION_BLOCK>"
```

## Step 2: Execute with Maximum Bytes Billed Guardrail

Execute the query with `--maximum_bytes_billed=10737418240` (10 GB cap) and `--format=prettyjson`:

```bash
bq query \
  --use_legacy_sql=false \
  --maximum_bytes_billed=10737418240 \
  --format=prettyjson \
  --project_id="${GCP_PROJECT_ID}" \
  "<SQL_FROM_COMPUTATION_BLOCK>"
```

## Related Concepts

- [BigQuery Conversational Analytics Cost & Job Audit](../../computations/bq_ca_cost_and_job_audit.md)
- [Deterministic Guardrails & OKF Attested Computations](../../option_3_custom_agent/deterministic_guardrails_and_attestation.md)
