---
type: Playbook
title: BigQuery Metadata & Authored Context Playbook
description: Structuring table/column descriptions, synonyms, parameterized ExampleQuery templates, and BigQuery UDFs.
tags: [option-1, option-2, bigquery, authored-context, example-queries, udfs, playbook]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:25:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:25:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: bq-authored-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq
    title: Define data agent context for BigQuery data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-limitations
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/known-limitations
    title: Conversational Analytics API known limitations
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: kc-lookup-context
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context
    title: Retrieve context for data assets (LookupContext API)
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Objective

Configure BigQuery schemas, structured context, parameterized `ExampleQuery` templates, custom routines (`BigQueryRoutine`), YAML `system_instruction` definitions, and **Google Cloud Knowledge Catalog** enrichment for maximum SQL accuracy.[^bq-authored-context][^kc-lookup-context]

# Step 1: Curate Table & Column Structured Context

Although the Conversational Analytics API has no hard limit on the number of connected BigQuery tables, connecting too many raw tables degrades join accuracy and consumes input tokens.[^bq-authored-context]

1. **Prefer Denormalized Marts or Curated Star Schemas:** Connect 3–10 core analytical tables per specialized `DataAgent`.
2. **Annotate Table & Column `Schema`:** Populate `description`, `synonyms`, and `tags` on `BigQueryTableReference.schema` and its `fields` list.[^bq-authored-context]
3. **Avoid Unsupported Column Features:** BigQuery flexible column names are not supported, and deeply nested `STRUCT` fields can intermittently fail during SQL generation.[^ca-limitations]

```python
from google.cloud import geminidataanalytics

orders_ref = geminidataanalytics.BigQueryTableReference(
    project_id="bigquery-public-data",
    dataset_id="thelook_ecommerce",
    table_id="orders",
    schema=geminidataanalytics.Schema(
        description="One row per customer order in The Look ecommerce store.",
        synonyms=["sales", "purchases"],
        tags=["sale", "order", "sales_order"],
        fields=[
            geminidataanalytics.Field(
                name="status",
                description="Order lifecycle status: Complete, Shipped, Processing, Cancelled, Returned.",
                synonyms=["order_state"],
            ),
            geminidataanalytics.Field(
                name="num_of_items",
                description="Total item quantity in the order.",
            ),
        ],
    ),
)
```

# Step 2: Define Static & Parameterized `ExampleQuery` Templates

When a user question semantically matches an `ExampleQuery`, the agent executes the verified SQL template directly and returns a `matched_query` attribution.[^bq-authored-context]

* Use `{param_name}` placeholders in `natural_language_question`.
* Use `@param_name` BigQuery named parameter syntax in `sql_query`.
* Define each parameter's `name`, `data_type` (`STRING`, `FLOAT64`, `INT64`), and `description` in `parameters`.[^bq-authored-context]

```python
example_queries = [
    geminidataanalytics.ExampleQuery(
        natural_language_question="How many airports are in {state} with an elevation greater than {elevation}?",
        sql_query=(
            "SELECT COUNT(*) FROM `bigquery-public-data.faa.us_airports` "
            "WHERE LOWER(state_abbreviation) = @state AND elevation > @elevation"
        ),
        parameters=[
            geminidataanalytics.QueryParameter(
                name="state",
                data_type="STRING",
                description="Two-letter US state abbreviation in lowercase.",
            ),
            geminidataanalytics.QueryParameter(
                name="elevation",
                data_type="FLOAT64",
                description="Minimum airport elevation in feet.",
            ),
        ],
    )
]
```

# Step 3: Register Custom BigQuery UDFs (`user_functions`)

Encapsulate complex fiscal calendars or proprietary metric formulas into BigQuery User-Defined Functions (UDFs) and register them via `user_functions.bq_routines`:[^bq-authored-context]

```python
bq_routine = geminidataanalytics.BigQueryRoutine(
    routine_reference={
        "project_id": "my-analytics-project",
        "dataset_id": "finance_mart",
        "routine_id": "calculate_net_arr",
    },
    description="Calculates Net ARR excluding one-time implementation fees and churn adjustments.",
)
context.user_functions = geminidataanalytics.UserFunctions(bq_routines=[bq_routine])
```

# Step 4: Define Join `relationships` and `glossaries` in `system_instruction`

Provide explicit table join cardinality (`many-to-one`, `one-to-many`, `one-to-one`), join type (`left`, `inner`), and default column aggregations in the YAML `system_instruction`:[^bq-authored-context]

```yaml
- system_instruction: >-
    You are an expert ecommerce financial analyst. Keep answers concise and cite SQL logic.
- tables:
  - table:
      - name: bigquery-public-data.thelook_ecommerce.orders
      - fields:
          - field:
              - name: num_of_items
              - aggregations: 'sum, avg'
- relationships:
  - relationship:
      - name: orders_to_users
      - description: Joins orders to customer demographics on user_id = id.
      - relationship_type: many-to-one
      - join_type: left
      - left_table: bigquery-public-data.thelook_ecommerce.orders
      - right_table: bigquery-public-data.thelook_ecommerce.users
      - relationship_columns:
          - left_column: user_id
          - right_column: id
- glossaries:
  - glossary:
      - term: complete
      - description: Order status indicating full fulfillment and recognized revenue.
      - synonyms: 'finish, done, fulfilled'
```

# Step 5: Enrich with Knowledge Catalog (Data Insights, Glossaries & `lookupContext`)

Rather than authoring every description and join relationship by hand, leverage **Google Cloud Knowledge Catalog** (see [Knowledge Catalog: Active Context Graph](/architecture/knowledge_catalog_and_context_graph.md)):[^kc-lookup-context]

1. **Generate BigQuery Data Insights & Dataset Insights:** Run Data Profile scans and Gemini Data Insights to auto-discover column descriptions, `frequent_joins`, and verified SQL queries.
2. **Attach Business Glossaries & Custom Aspects:** Link columns (e.g., `gmv`) to Business Glossary terms (*Gross Merchandise Value*) and attach `guidelines` or trust aspects (`Data Steward`, `Data Sensitivity`).
3. **Automatic Resolution (Option 1 & 2) vs. Explicit `lookupContext` / MCP (Option 3):** In **Option 1 (OOTB)** and **Option 2 (CA API)**, the managed `chat` / `queryData` endpoint automatically resolves Knowledge Catalog metadata, Data Insights, and Business Glossaries in the background. For **Option 3 (`google-adk` custom agents)**, call the Knowledge Catalog Remote MCP server (`https://dataplex.googleapis.com/mcp`) or `dataplex_v1.CatalogServiceClient().lookup_context()` across up to 10 BigQuery tables/routines to retrieve a token-budgeted YAML payload of schemas, joins, glossaries, data profile statistics, and quality rules.[^kc-lookup-context]

[^bq-authored-context]: Define data agent context for BigQuery data sources
[^ca-limitations]: Conversational Analytics API known limitations
[^kc-lookup-context]: Retrieve context for data assets (LookupContext API)
