---
type: Concept
title: Published Context vs. Inline Context Configuration
description: Configuring published_context and inline_context, Python sandbox options (options.analysis.python.enabled), BigQuery byte caps, and Database contextSets.
tags: [option-2, ca-api, published-context, inline-context, python-sandbox, cost-control, context-sets]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:26:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:26:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-sdk-guide
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-sdk
    title: Build a data agent using the Python SDK
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: bq-authored-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq
    title: Define data agent context for BigQuery data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: db-authored-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-databases
    title: Define data agent context for database data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: kc-lookup-context
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context
    title: Retrieve context for data assets (LookupContext API)
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# `published_context` vs. `inline_context`

Both `published_context` (stored on a persistent `DataAgent` resource) and `inline_context` (passed per-request in a stateless `ChatRequest`) share the exact same `geminidataanalytics.Context` protobuf schema:[^ca-sdk-guide][^bq-authored-context]

| Feature | `published_context` (Persistent Agent) | `inline_context` (Stateless Per-Request) |
| :--- | :--- | :--- |
| **Where It Lives** | Saved on `DataAgent.data_analytics_agent.published_context` | Passed in `ChatRequest.inline_context` on every turn |
| **Indexing & Latency** | Pre-indexed at agent creation/update time for lower turn latency | Parsed dynamically on each request |
| **Best Use Case** | Canonical enterprise agents shared across Web, Slack, ADK `DataAgentToolset`, and A2A | Multi-tenant SaaS apps injecting tenant-specific table IDs, or dynamic RAG few-shot retrieval from [Custom Memory Stores](/memory/custom_memory_stores.md) |
| **Required Caller Role** | `roles/geminidataanalytics.dataAgentUser` | `roles/geminidataanalytics.dataAgentStatelessUser` |

# Complete `Context` Object Anatomy

A `geminidataanalytics.Context` object combines five configuration surfaces:[^ca-sdk-guide][^bq-authored-context]

1. **`datasource_references` (`DatasourceReferences`):**
   * `bq.table_references` (`list[BigQueryTableReference]`) and/or `bq.property_graph_references` (`list[BigQueryPropertyGraphReference]`)
   * `looker.explore_references` (`list[LookerExploreReference]`, max 5 Explores)
   * `studio.studio_references` (`list[StudioDatasourceReference]`)
   * `alloydb`, `spanner`, or `cloud_sql` (with `database_reference` and optional `agent_context_reference.context_set_id`)[^db-authored-context]
2. **`system_instruction` (`str`):**
   YAML-formatted string containing `system_instruction`, `tables`, `relationships`, `glossaries`, and `additional_descriptions`. See [BigQuery Metadata Playbook](/option_1_ootb/bigquery_metadata_playbook.md) and [LookML Optimization Playbook](/option_1_ootb/lookml_optimization_playbook.md).
3. **`example_queries` / `looker_golden_queries`:**
   Verified question-to-SQL (`ExampleQuery`) or question-to-Looker (`LookerGoldenQuery`) pairs.
4. **`user_functions` (`UserFunctions`):**
   Custom BigQuery routines (`bq_routines`).
5. **`options` (`ConversationOptions`):**
   * **Python Code Interpreter Sandbox:** `context.options.analysis.python.enabled = True` enables the agent to execute Python post-processing and statistical calculations inside Google's secure managed sandbox.[^ca-sdk-guide]
   * **BigQuery Per-Query Cost Guard:** `context.options.datasource.big_query_max_billed_bytes = 104857600` (e.g. 100 MiB) enforces a dry-run byte cap before executing any BigQuery SQL.[^ca-sdk-guide]
   * **Chart Output Options:** `context.options.chart` (`ChartOptions`) configures chart generation preferences.

> **Security Warning on Agent-Generated Python Code:** The Python code emitted by data agents is designed to execute strictly inside Google's managed sandbox. Never `exec()` or `eval()` agent-returned Python code inside your own application container.[^ca-sdk-guide]

# Automatic Background Knowledge Catalog Resolution

When calling `chat` or `queryData` in **Option 2 (Conversational Analytics API)** with `published_context` or `inline_context`, **your backend does not need to call the Knowledge Catalog API (`lookupContext`) or MCP server directly**. Google's managed `chat` / `queryData` endpoint automatically resolves Knowledge Catalog table/column metadata, BigQuery Data Insights, `frequent_joins`, Data Quality pass/fail status, and linked Business Glossary terms in the background under the caller's IAM identity (`roles/dataplex.catalogViewer`).[^kc-lookup-context] See [Google Cloud Knowledge Catalog: Active Context Graph](/architecture/knowledge_catalog_and_context_graph.md).

# Database `contextSets` (AlloyDB, Spanner, Cloud SQL)

For operational databases, authored context (templates, descriptions, glossaries) is stored in a **Context Set** managed via the **Knowledge Catalog API** (requires `roles/dataplex.catalogEditor` or `roles/dataplex.catalogAdmin`) and linked via `agent_context_reference.context_set_id`:[^db-authored-context]

```python
alloydb_ref = geminidataanalytics.AlloyDbReference(
    database_reference=geminidataanalytics.AlloyDbDatabaseReference(
        project_id=project_id,
        region="us-central1",
        cluster_id="prod-cluster",
        instance_id="primary-instance",
        database_id="financial",
        table_ids=["loans", "accounts", "district"],
    ),
    agent_context_reference=geminidataanalytics.AgentContextReference(
        context_set_id=f"projects/{project_id}/locations/us-central1/contextSets/financial_context_v1"
    ),
)
```

[^ca-sdk-guide]: Build a data agent using the Python SDK
[^bq-authored-context]: Define data agent context for BigQuery data sources
[^db-authored-context]: Define data agent context for database data sources
[^kc-lookup-context]: Retrieve context for data assets (LookupContext API)
