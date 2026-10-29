---
type: Concept
title: "Knowledge Studio, Context Graph & Context Sets (type='context-set')"
description: "Complete architectural guide to Google Cloud Knowledge Catalog Context Sets (https://docs.cloud.google.com/knowledge-catalog/docs/context-sets), the four canonical naming patterns (concepts_*, documents_*, query-templates_*, semantic-models_*), comparisons with Context Graphs, Database Context Sets, and Data Products, and IAM governance."
tags: [knowledge-catalog, knowledge-studio, context-sets, context-graph, data-products, query-templates, semantic-models, concepts, documents]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-28T11:46:00Z }
verified: { by: human:architecture-board, at: 2026-10-28T11:46:00Z }
stale_after: 2027-04-28T00:00:00Z
sources:
  - id: kc-context-sets
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/context-sets
    title: Context sets overview | Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-manage-context-sets
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/manage-context-sets
    title: Create and manage context sets | Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-knowledge-studio
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/knowledge-studio
    title: Knowledge Studio overview | Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-data-products
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview
    title: Data products overview | Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
---

# 1. Knowledge Studio & What Is a Context Set?

**Knowledge Studio** transforms passive metadata into an active context engine across three primary console interfaces:[^kc-knowledge-studio]
1. **New chat (Explore interface):** Conversational chat canvas and visual **Context Graph** for interactive discovery and semantic query validation.
2. **Context sets:** Interface for creating and governing **Context Sets** (`EntryGroup.type = "context-set"`).
3. **Enrichments:** Control center for running autonomous metadata generation tasks, `.jsonl` evaluation benchmarks, and reviewing human-in-the-loop change requests (`Manage requests`).

## Definition of a Context Set (`EntryGroup.type = "context-set"`)
Rather than being created entirely automatically, a **[Context Set](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)** is a human-configured, regional Knowledge Catalog **Entry Group** (`projects/{project}/locations/{location}/entryGroups/{context_set_id}` with `type="context-set"`) that acts as an IAM-governed, hermetic knowledge container to ground AI agents.[^kc-context-sets][^kc-manage-context-sets]

* **Why Context Sets Exist:** Forcing an AI agent to search an entire enterprise catalog at runtime introduces latency, wastes prompt tokens, and risks hallucinated SQL from uncertified sandbox tables. A Context Set establishes a **hermetic, domain-scoped execution boundary** packaging only the certified schemas, KPI definitions, SOP rules, and validated query templates for a domain (e.g., *Finance & Procurement*, *Supply Chain*, or *Online Apparel Store*).[^kc-context-sets]
* **AI-Drafted Proposals + Human Steward Curation:** While background engines, Data Insights, and Knowledge Studio **Enrichment Tasks** automatically ingest physical schemas, map lineage, and draft initial metadata proposals, **Data Stewards actively configure, review, and approve** the entries packaged into a production Context Set.[^kc-context-sets]

---

# 2. The Four Recommended Context Set Naming Conventions

Inside a Context Set Entry Group (`projects/{project}/locations/{location}/entryGroups/{context_set_id}`), entries are organized using four recommended naming patterns, entry types, and system aspects:[^kc-context-sets]

| Naming Pattern | Entry Type (`entryType`) | Attached System Aspects | Description & Grounding Purpose |
| :--- | :--- | :--- | :--- |
| **1. Business Concepts**<br>`concepts_<id>` | `generic` | `dataplex-types.global.glossary-term-aspect`<br>`contacts` | Standardized business glossary terms, metric definitions, domain acronyms (e.g., `PPV`, `OTIF`, `DPO`, `NRR`, `AOV`), mathematical KPI formulas, and steward ownership (`contacts`).[^kc-context-sets] |
| **2. Documents & SOPs**<br>`documents_<path>` | `document` | `Document`<br>`dataplex-types.global.overview` *(Markdown & external wiki links)* | Narrative context, standard operating procedures (SOPs), compliance policies (GDPR/HIPAA), exception criteria (e.g., return exclusions), and URI pointers to external wikis (Google Docs, Confluence, Notion, GitHub).[^kc-context-sets] |
| **3. Query Templates**<br>`query-templates_<path>` | `query-template` | `dataplex-types.global.query-template` *(fields: `sources`, `intent`, `nlQuery`, `parameters`, `query`)* | Human-verified, parameterized SQL query templates (e.g., `@season`, `@start_date`, `@limit`), high-frequency join logic, and aggregation patterns mapped to natural-language intents.[^kc-context-sets] |
| **4. Semantic Models**<br>`semantic-models_<id>` | `semantic-model`<br>`semantic-entity`<br>`semantic-metric` | `dataplex-types.global.semantic-model`<br>`semantic-entity`<br>`semantic-metric` | Formal relational models, primary/foreign key join cardinalities (`MANY_TO_ONE`, `ONE_TO_MANY`), business dimension hierarchies, and reusable measures that abstract raw ER complexity.[^kc-context-sets] |

> **Automatic Context Entry Links (`entryLinkTypes/context`):**
> Unlike manual entry links, `entryLinkTypes/context` links between a Context Set's semantic entries and underlying target `@bigquery` assets are created automatically based on the context aspect attached to the target asset.[^kc-context-sets]

---

# 3. Canonical Resource Representations & End-to-End Resolution Walkthrough

Consider a domain Context Set at `projects/cymbal-style/locations/us-central1/entryGroups/online-apparel-store` (`EntryGroup.type = "context-set"`):[^kc-context-sets]

```text
EntryGroup: projects/cymbal-style/locations/us-central1/entryGroups/online-apparel-store
(EntryGroup.type = "context-set")
│
├── concepts_* (Business concepts)
│   ├── concepts_net_items_sold
│   │     Formula: SUM(orders.quantity) - SUM(returns.quantity)
│   └── concepts_bestseller
│         Definition: Any item with >= 500 net units sold within a 30-day window
│
├── documents_* (Documents and SOPs)
│   ├── documents_return_policy_rules
│   │     Markdown SOP: Exclude items marked 'FINAL_SALE' or 'DAMAGED_IN_TRANSIT' from standard return rates
│   └── documents_size_chart_guide
│         Markdown guide: Sizing conversions across US, UK, and EU labels
│
├── query-templates_* (Golden SQL queries)
│   └── query-templates_top_categories_by_season
│         Verified SQL template with parameters: @season, @limit
│
└── semantic-models_* (Semantic models)
    └── semantic-models_apparel_sales_model
          Join keys: orders.product_id = products.product_id (MANY_TO_ONE)
                     orders.order_id = returns.order_id (ONE_TO_MANY)
```

### Canonical YAML Resource Payloads

```yaml
# 1. Business Concept (concepts_*)
name: projects/cymbal-style/locations/us-central1/entryGroups/online-apparel-store/entries/concepts_net_items_sold
entryType: generic
aspects:
  dataplex-types.global.glossary-term-aspect:
    definition: "Calculates the absolute number of items sold minus customer returns in a given time period."
---
# 2. Document / SOP (documents_*)
name: projects/cymbal-style/locations/us-central1/entryGroups/online-apparel-store/entries/documents_return_policy_rules
entryType: document
aspects:
  dataplex-types.global.overview:
    content: "## Return Policy Rules\nItems marked FINAL_SALE or DAMAGED_IN_TRANSIT are excluded from return rates..."
---
# 3. Parameterized Query Template (query-templates_*)
name: projects/cymbal-style/locations/us-central1/entryGroups/online-apparel-store/entries/query-templates_top_categories_by_season
entryType: query-template
aspects:
  dataplex-types.global.query-template:
    intent: "Which e-commerce product categories performed best this season?"
    query: "SELECT category, SUM(revenue) FROM sales WHERE season = @season GROUP BY category ORDER BY 2 DESC LIMIT @limit"
    parameters:
      - name: "season"
        type: "STRING"
      - name: "limit"
        type: "INTEGER"
---
# 4. Semantic Model (semantic-models_*)
name: projects/cymbal-style/locations/us-central1/entryGroups/online-apparel-store/entries/semantic-models_apparel_sales_model
entryType: semantic-model
aspects:
  dataplex-types.global.semantic-model:
    entities:
      - name: "products"
      - name: "orders"
    relationships:
      - sourceEntity: "orders"
        foreignKey: "product_id"
        targetEntity: "products"
        primaryKey: "id"
        type: "MANY_TO_ONE"
```

### How an AI Agent Resolves a User Prompt Through the Context Set
When a user asks: *"What were our top 5 bestselling winter jacket styles, excluding damaged returns?"*, the agent resolves the question in four deterministic steps:[^kc-context-sets]
1. **Tier 1 — Query Template Lookup (`query-templates_*`):** Checks `query-templates_top_categories_by_season` and binds `@season = 'Winter'` and `@limit = 5`.
2. **Tier 2 — Concept Verification (`concepts_*`):** Inspects `concepts_net_items_sold` and `concepts_bestseller` to confirm returned items must be subtracted from gross order quantities.
3. **Tier 3 — SOP Rule Enforcement (`documents_*`):** Reads `documents_return_policy_rules` and injects `WHERE return_reason != 'DAMAGED_IN_TRANSIT'`.
4. **Tier 4 — Schema & Join Validation (`semantic-models_*`):** Uses `semantic-models_apparel_sales_model` and linked `@bigquery` tables to join `store.orders`, `store.products`, and `store.returns` on verified foreign keys.

---

# 4. How Context Sets Compare to Related Knowledge Catalog Constructs

| Comparison | Construct A | Construct B | Architectural Relationship |
| :--- | :--- | :--- | :--- |
| **1. Context Set vs. Context Graph** | **Context Graph** | **Context Set (`type="context-set"`)** | The **Context Graph** is the live, organization-wide semantic topology explored interactively in Knowledge Studio's *Explore* canvas. A **Context Set** is a bounded, regional, curated Entry Group that extracts a hermetic, high-density sub-graph for downstream agents to query via MCP or Catalog APIs.[^kc-context-sets] |
| **2. Knowledge Studio Context Sets vs. Database Context Sets** | **Knowledge Catalog Context Sets (Knowledge Studio)** | **Database Context Sets (`QueryData`)** | Both are stored natively as Knowledge Catalog context sets (`EntryGroup.type = "context-set"`). **Database Context Sets** serve operational DBs (`AlloyDB`, `Cloud SQL`, `Spanner`) via CA API `queryData` (`agent_context_reference.context_set_id`). **Knowledge Studio Context Sets** serve analytical estates (`BigQuery`, `Lakehouse`, `Data Products`, `Looker`) with multi-modal `concepts_*`, `documents_*`, `query-templates_*`, and `semantic-models_*` via MCP and `ListEntries`/`LookupEntry`.[^kc-context-sets] |
| **3. Context Sets vs. Data Products** | **Data Products** | **Context Sets** | **Data Products** bundle concrete physical assets (BigQuery Gold tables/views, GCS buckets, streams), Reader/Writer access groups, and SLA contracts for data-plane access control. **Context Sets** bundle conversational semantics and **never grant underlying data access** (*Zero-Copy Security*). Data Stewards link a Context Set to a Data Product via the Data Product's `additional_context` reference.[^kc-context-sets][^kc-data-products] |
| **4. Pre-Configured Binding vs. Dynamic Discovery** | **Pre-Configured Context Set URI** | **Dynamic MCP / API Discovery** | Dedicated agents can be pre-configured with an explicit Context Set resource URI for deterministic grounding with zero runtime search overhead (Google recommends **Gemini 3.8 Flash or later** in Gemini Enterprise / Agent Studio). Alternatively, Option 2/3 agents discover and query Context Sets dynamically via `ListEntries`, `LookupEntry`, and MCP.[^kc-context-sets] |

---

# 5. Enterprise Security, IAM, Governance & Preview Boundaries

1. **Context Set IAM Roles (`dataplex.entryGroups.setIamPolicy`):**
   - Access is governed by IAM policies applied directly to the `context-set` Entry Group, isolating domain knowledge by region and team ownership.[^kc-context-sets]
   - Creating a Context Set requires `dataplex.entryGroups.setIamPolicy` (granted via **Dataplex Catalog Admin** `roles/dataplex.catalogAdmin` or **Dataplex Entry Group Owner** `roles/dataplex.entryGroupOwner`). Consuming agents require `roles/dataplex.catalogViewer`.[^kc-context-sets]
2. **Zero-Copy Underlying Data Security:**
   - Granting an agent read access to a Context Set exposes only semantic metadata and SQL templates—it **never** bypasses BigQuery Row-Level Security (RLS), Policy Tag Column-Level Security (CLS), or GCS IAM on the underlying physical data assets.[^kc-context-sets]
3. **Human-in-the-Loop Governance & Execution Identity:**
   - Autonomous Knowledge Studio Enrichment Tasks run under a user-managed service account impersonated by the Dataplex Service Agent via `roles/iam.serviceAccountTokenCreator`.[^kc-context-sets]
   - Extracted concepts, SOPs, and query templates are staged as reviewable change requests (`Manage requests`) with diff comparisons and evaluation scores before Data Steward approval.[^kc-context-sets]
4. **Regional Scope, Quotas & Billing:**
   - **Regional Alignment:** Context Sets are regional (`projects/{project}/locations/{location}/entryGroups/{id}`) and must align with the region of the data assets they package (global context sets linked to regional assets are not supported).[^kc-context-sets]
   - **Billing & Quotas:** Knowledge Catalog does not charge a separate standalone SKU for creating Context Set Entry Groups, and they share standard Knowledge Catalog Entry Group resource quotas.[^kc-context-sets]

---

# 6. Programmatic Discovery & Retrieval (`ListEntries` + `GetEntry`)

```python
from google.cloud import dataplex_v1

def consult_context_set(project_id: str, location: str, context_set_id: str) -> dict:
    """Retrieves concepts_*, documents_*, query-templates_*, and semantic-models_* from a regional Context Set."""
    client = dataplex_v1.CatalogServiceClient()
    parent = f"projects/{project_id}/locations/{location}/entryGroups/{context_set_id}"

    grouped = {
        "query_templates": [],
        "semantic_models": [],
        "concepts": [],
        "documents": [],
    }
    for entry in client.list_entries(request={"parent": parent}):
        full_entry = client.get_entry(
            request={"name": entry.name, "view": dataplex_v1.EntryView.ALL}
        )
        short_id = full_entry.name.rsplit("/", 1)[-1]
        if short_id.startswith("query-templates_"):
            grouped["query_templates"].append(full_entry)
        elif short_id.startswith("semantic-models_"):
            grouped["semantic_models"].append(full_entry)
        elif short_id.startswith("concepts_"):
            grouped["concepts"].append(full_entry)
        elif short_id.startswith("documents_"):
            grouped["documents"].append(full_entry)
    return grouped
```

See also:
* [Google Cloud Knowledge Catalog: Active Context Graph, Context Sets & Looker Integration](../architecture/knowledge_catalog_and_context_graph.md)
* [Autonomous Enrichment Tasks, Evaluation Sets & Self-Learning](enrichment_tasks_and_self_learning.md)
* [LookupContext API, Discovery Agent & Looker Core Metadata Sync](lookup_context_and_discovery_agent.md)
* [Knowledge Catalog MCP Servers, Data Lineage MCP & Antigravity CLI Testing](knowledge_catalog_mcp_and_lineage.md)

[^kc-context-sets]: Context sets overview | Knowledge Catalog
[^kc-manage-context-sets]: Create and manage context sets | Knowledge Catalog
[^kc-knowledge-studio]: Knowledge Studio overview | Knowledge Catalog
[^kc-data-products]: Data products overview | Knowledge Catalog
