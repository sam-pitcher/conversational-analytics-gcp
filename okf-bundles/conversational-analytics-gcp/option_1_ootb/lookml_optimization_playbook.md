---
type: Playbook
title: LookML Optimization Playbook for Data Agents
description: Curating Explores, preventing fanouts, authoring looker_golden_queries, and configuring Looker permissions.
tags: [option-1, option-2, looker, lookml, golden-queries, semantic-layer, playbook]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:25:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:25:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: looker-authored-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-looker
    title: Define data agent context for Looker data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-limitations
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/known-limitations
    title: Conversational Analytics API known limitations
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-auth
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/authentication
    title: Authenticate user identity and connect to a data source
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: lookml-field-synonyms
    resource: https://docs.cloud.google.com/looker/docs/reference/param-field-synonyms
    title: LookML field parameter — synonyms
    author: google-cloud-docs/1.0
    last_modified: 2026-10-29T00:00:00Z
---

# Objective

Prepare LookML models and Explores so [Looker Conversational Analytics](/option_1_ootb/looker_conversational_analytics.md), the [Conversational Analytics API](/option_2_ca_api/ca_api_overview.md), and [Looker MCP Agents](/option_3_custom_agent/mcp_and_looker_integration.md) generate accurate, fanout-free Looker queries.

# Step 1: Respect Looker Explore Limits & Query Mechanics

1. **Maximum 5 Explores per Agent:** A Conversational Analytics API `DataAgent` can connect to at most **5 Looker Explores** (`LookerExploreReference`).[^ca-auth]
2. **Single-Explore Query Execution:** An agent can only execute a single query against **one Explore at a time**; it cannot join across two Explores in a single SQL execution. However, if a user asks a multi-part question spanning two connected Explores (e.g., `cat-explore` and `dog-explore`), the agent sequentially queries each Explore and synthesizes the comparison in Python/text.[^ca-limitations]
3. **Avoid Filter-Only `parameter:` Fields:** The Conversational Analytics API **cannot set the value of a filter-only field defined using the LookML `parameter` parameter**.[^ca-limitations] Expose standard dimensions/measures instead of requiring dynamic `parameter:` inputs for core metrics.
4. **Row Limit:** Looker queries executed by the API return a maximum of **5,000 rows** per query.[^ca-limitations]

# Step 2: Harden LookML Views and Explores

* **Primary Keys & Join Relationships:** Every joined view in an Explore must define a valid `primary_key: yes` dimension and explicit `relationship:` (`many_to_one`, `one_to_many`, `one_to_one`) to prevent wrong aggregations or unnecessary `SUM_DISTINCT` symmetric aggregate fanouts.
* **Curate Field Scope (`fields:`):** Hide deprecated, internal ID, or intermediate staging fields (`hidden: yes` or Explore `fields: [ALL_FIELDS*, -view.internal_set*]`) so the agent's context window is only populated with business-ready dimensions and measures.
* **Rich `description:` and `label:` Metadata:** Add clear `description:` tags on every key dimension and measure, including valid filter formats and business rules.
* **LLM Field `synonyms:` (`synonyms: ["..."]`):** Use the native LookML `synonyms:` parameter on dimensions, dimension groups, and measures (e.g., `synonyms: ["NRR", "net revenue", "recognized revenue"]`) so LLMs and the Looker API (`lookml_model_explore`) receive canonical business aliases directly in the field metadata (`Use Legacy LookML Runtime` must be disabled).[^lookml-field-synonyms]

# Step 3: Author `looker_golden_queries` (30–50 Pairs Recommended)

Provide **30 to 50 diverse question-and-query pairs** in `looker_golden_queries` covering common filters, date ranges, and sorting patterns:[^looker-authored-context]

## How to Extract Exact `LookerQuery` Metadata
1. **Via Looker Explore UI:** Open the Explore -> click the gear icon (**Explore actions**) -> **Get LookML** -> **Dashboard** tab, and copy `model`, `explore`, `fields`, `filters`, `sorts`, and `limit`.[^looker-authored-context]
2. **Via Looker API:** Copy the Explore share URL slug (e.g., `vwGSbfc` from `https://looker.yourcompany/x/vwGSbfc`) and call `GET /queries/slug/{explore_slug}` (`GetQueryForSlug`).[^looker-authored-context]

```python
from google.cloud import geminidataanalytics

looker_golden_queries = [
    geminidataanalytics.LookerGoldenQuery(
        natural_language_questions=[
            "What are the top 10 brands by gross margin this year?",
            "Show highest profit brands in the current year",
        ],
        looker_query=geminidataanalytics.LookerQuery(
            model="thelook",
            explore="order_items",
            fields=[
                "products.brand",
                "order_items.total_sale_price",
                "order_items.total_gross_margin",
            ],
            filters=[
                geminidataanalytics.LookerQuery.Filter(
                    field="order_items.created_year", value="this year"
                ),
                geminidataanalytics.LookerQuery.Filter(
                    field="orders.status", value="-Cancelled,-Returned"
                ),
            ],
            sorts=["order_items.total_gross_margin desc"],
            limit="10",
        ),
    )
]
```

# Step 4: Structure Looker YAML `system_instruction`

Supplement `looker_golden_queries` with a YAML-formatted `system_instruction` specifying default date dimensions, canonical measure mappings, and `glossaries`:[^looker-authored-context]

```yaml
- system_instruction: >-
    You are an expert sales and operations analyst querying the 'Order Items' Explore.
    When asked about 'revenue' or 'sales', use 'order_items.total_sale_price'.
    For 'profit' or 'margin', use 'order_items.total_gross_margin'.
    The default date dimension is 'order_items.created_date' unless specified otherwise.
- glossaries:
  - term: Loyal Customer
    description: >-
      A customer with more than one purchase. Maps to 'user_order_facts.repeat_customer' = 'Yes'.
    synonyms:
      - repeat customer
      - returning customer
- additional_descriptions:
  - text: Exclude cancelled orders unless the user explicitly asks for cancellation metrics.
```

[^looker-authored-context]: Define data agent context for Looker data sources
[^ca-limitations]: Conversational Analytics API known limitations
[^ca-auth]: Authenticate user identity and connect to a data source
[^lookml-field-synonyms]: LookML field parameter — synonyms
