---
type: Playbook
title: Deterministic Guardrails & Attested Computations
description: Enforcing SQL AST validation, dry-run byte gates, and OKF v0.2 Attested Computation verification in custom ADK agents.
tags: [option-3, guardrails, attestation, sqlglot, attested-computation, bigquery, looker, playbook]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:30:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:30:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-manage-costs
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs
    title: Manage BigQuery costs for Conversational Analytics API agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: bq-authored-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq
    title: Define data agent context for BigQuery data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Why Deterministic Guardrails Matter in Financial & Executive Analytics

Generative AI models can produce SQL queries that are syntactically valid but semantically wrong (e.g., omitting a mandatory filter on `status != 'Cancelled'` or joining a one-to-many table without deduplication).

In **Option 3** (`templates/option-3-custom-agent-backend`), you control the agent execution loop and can enforce **three deterministic verification gates** before and after query execution:

# Gate 1: Pre-Execution SQL AST & Read-Only Validation (`sqlglot`)

When a custom ADK agent generates or intercepts SQL prior to BigQuery execution:
1. Parse the SQL into an Abstract Syntax Tree (AST) using `sqlglot.parse_one(sql, read="bigquery")`.
2. Reject any statement containing DML/DDL nodes (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `MERGE`, `GRANT`).
3. Verify that all referenced table names belong to the allowlisted dataset catalog.

# Gate 2: Pre-Execution BigQuery Dry-Run Byte Cap

In addition to setting `big_query_max_billed_bytes` on `DataAgent` contexts,[^ca-manage-costs] enforce a programmatic dry-run check in custom BigQuery tool executions:

```python
from google.cloud import bigquery

def execute_guarded_bq_query(client: bigquery.Client, sql: str, max_bytes: int = 500_000_000):
    dry_config = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    dry_job = client.query(sql, job_config=dry_config)
    if dry_job.total_bytes_processed > max_bytes:
        raise ValueError(
            f"Query blocked by dry-run guardrail: estimated {dry_job.total_bytes_processed} bytes "
            f"exceeds limit of {max_bytes} bytes."
        )
    run_config = bigquery.QueryJobConfig(maximum_bytes_billed=max_bytes)
    job = client.query(sql, job_config=run_config)
    rows = [dict(r) for r in job.result()]
    return {
        "job_id": job.job_id,
        "executed_sql": job.query,
        "bytes_billed": job.total_bytes_billed,
        "result": rows,
    }
```

# Gate 3: Post-Execution Attestation via OKF v0.2 `Attested Computation`

For board-level metrics or compliance audits (such as [BigQuery Conversational Analytics Cost & Job Audit](/computations/bq_ca_cost_and_job_audit.md) and [Looker Conversational Analytics Query Telemetry](/computations/looker_ca_query_telemetry.md)), use OKF v0.2 **Attested Computations**:

1. **Parameter-Only Binding:** The LLM agent is only allowed to supply typed parameter values (e.g., `{"project_id": "my-proj", "lookback_days": 7}`). It **cannot** author or mutate the SQL template.
2. **Receipt Capture:** The executor ([run-on-bq.md](/references/skills/run-on-bq.md)) runs the bound query and returns a runtime receipt `[job_id, executed_sql, result]`.
3. **Deterministic Attester Check:** The consumer runs [sql-equality.py](/references/attesters/sql-equality.py) (zero LLM involvement) to verify that `executed_sql` AST-matches the sanctioned computation template bound with the declared parameters. If attestation fails, the UI refuses to badge the figure as verified.

[^ca-manage-costs]: Manage BigQuery costs for Conversational Analytics API agents
[^bq-authored-context]: Define data agent context for BigQuery data sources
