---
type: Guide
title: "Knowledge Catalog MCP Servers, Data Lineage MCP & Antigravity CLI Testing"
description: "Connecting agents to Knowledge Catalog via Remote MCP (dataplex.googleapis.com/mcp with 17 tools and dataplex.googleapis.com/mcp/data-products with 13 tools), Data Lineage Remote MCP (datalineage.googleapis.com/mcp), Local MCP Toolbox (--prebuilt dataplex), and Antigravity CLI (agy)."
tags: [knowledge-catalog, mcp, mcp-toolbox, remote-mcp, data-products, data-lineage, semantic-models, model-armor]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-29T12:12:00Z }
verified: { by: human:architecture-board, at: 2026-10-29T12:12:00Z }
stale_after: 2027-04-29T00:00:00Z
sources:
  - id: kc-mcp-overview
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview
    title: About MCP servers in Knowledge Catalog
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-remote-mcp
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp
    title: Use the Knowledge Catalog remote MCP server
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-mcp-ref
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp
    title: "MCP Reference: dataplex.googleapis.com"
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
  - id: kc-mcp-toolbox
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/pre-built-tools-with-mcp-toolbox
    title: Use pre-built tools with MCP Toolbox for Databases
    author: google-cloud-docs/1.0
    last_modified: 2026-10-22T00:00:00Z
  - id: kc-lineage-mcp
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/use-lineage-mcp
    title: Use the data lineage remote MCP server
    author: google-cloud-docs/1.0
    last_modified: 2026-10-26T00:00:00Z
---

# How Agents Interact with Knowledge Catalog Across Option 1, Option 2 & Option 3

1. **Option 1 (OOTB UI) & Option 2 (Direct CA API Backend):**
   - **Never call `https://dataplex.googleapis.com/mcp` from backend code.** Google's managed `geminidataanalytics.googleapis.com` and Gemini in BigQuery / Looker services call Knowledge Catalog (`lookupContext`, Business Glossaries, Data Insights, and Context Sets via `agent_context_reference.context_set_id`) **automatically in the background** under the caller's IAM identity.
2. **Option 3 (Custom ADK Multi-Agent Backend):**
   - **Primary Path (`https://dataplex.googleapis.com/mcp` via `McpToolset`)**: Zero-infrastructure Google-managed Streamable HTTP MCP server (`MCP-Protocol-Version: 2026-07-28` Stateless Core).[^kc-mcp-overview][^kc-remote-mcp]
   - **Complementary Native SDK Path ([`knowledge_catalog_tools.py`](templates/option-3-custom-agent-backend/app/agents/knowledge_catalog_tools.py))**: Provides single-round-trip `discover_and_lookup_knowledge_catalog_context` with `options.view="STANDARD" | "BASIC"`, `options.context_budget`, `options.all_schema_fields="true"`, Zero-Trust dataset allowlisting (`_is_permitted`), and `TTLCache` (plus air-gapped VPC-SC support when `KNOWLEDGE_CATALOG_MCP_MODE=mcp_toolbox_sidecar`).

---

# Comparing Knowledge Catalog & Lineage MCP Server Endpoints

| MCP Server | Endpoint / Command | Transport | Required IAM Roles | OAuth 2.0 Scopes |
| :--- | :--- | :--- | :--- | :--- |
| **Knowledge Catalog Remote MCP (Discovery, Context, Semantic Models & Curation)** | `https://dataplex.googleapis.com/mcp` | Streamable HTTP (`2026-07-28` Stateless Core) | `roles/dataplex.catalogViewer`<br>`roles/mcp.toolUser` | `https://www.googleapis.com/auth/dataplex.readonly` (or `.read-write`)[^kc-remote-mcp] |
| **Knowledge Catalog Remote MCP (Data Products)** | `https://dataplex.googleapis.com/mcp/data-products` | Streamable HTTP (`2026-07-28` Stateless Core) | `roles/dataplex.catalogViewer`<br>`roles/mcp.toolUser` | `https://www.googleapis.com/auth/dataplex.readonly`[^kc-remote-mcp][^kc-mcp-ref] |
| **Data Lineage Remote MCP Server** | `https://datalineage.googleapis.com/mcp` | Streamable HTTP (`2026-07-28` Stateless Core) | `roles/datalineage.viewer`<br>`roles/mcp.toolUser` | `https://www.googleapis.com/auth/datalineage.readonly`[^kc-lineage-mcp] |
| **MCP Toolbox Local/Sidecar (`v0.31.0+`)** | `./toolbox --prebuilt dataplex --stdio`<br>*(Env: `DATAPLEX_PROJECT=PROJECT_ID`)* | `stdio` or HTTP (`:5000`) | `roles/dataplex.viewer` (or `catalogViewer`) | ADC (`gcloud auth application-default login`)[^kc-mcp-toolbox] |

---

# Complete Tool Catalog on `https://dataplex.googleapis.com/mcp` (17 Tools)

## A. Read-Only Discovery, Context, Glossary & Semantic Model Tools (Allowed in Option 3 `KNOWLEDGE_CATALOG_MCP_TOOLS`)

Option 3 scopes its `McpToolset` `tool_filter` strictly to these **read-only** tools so user-facing analytics agents cannot mutate or delete catalog metadata:[^kc-mcp-ref]

| Tool Name | Purpose & When the Agent Should Call It |
| :--- | :--- |
| **`search_entries`** | **1. Broad Discovery:** Natural-language + predicate search (`system=BIGQUERY`, `type=(TABLE\|VIEW)`, `system=Looker AND type=explore`) across projects or organization.[^kc-mcp-ref] |
| **`lookup_context`** | **2. Active Context Assembly:** Fetches LLM-ready YAML context (schemas, column stats, quality status, `guidelines`, `frequent_joins`, golden queries) for up to 10 resources returned by `search_entries`.[^kc-mcp-ref] |
| **`lookup_entry`** | **3. Targeted Aspect Inspection:** Inspects a single Entry's raw aspects using `view=CUSTOM` (`contacts`, `overview`, `data-quality-scorecard`, `data-profile`, `refresh-cadence`).[^kc-mcp-ref] |
| **`lookup_entry_links`** | **4. Relationship & Glossary Traversal:** Finds `definition` links (Business Glossary terms attached to tables/columns), `synonym`/`related` links, and dbt `reference`/`schema-join` links.[^kc-mcp-ref] |
| **`list_entries`** | **5. Scoped Enumeration:** Lists entries inside a known `entryGroupId` (e.g., `@bigquery`, `@dataplex`, a Context Set `entry_group_id`, or a custom dbt Entry Group).[^kc-mcp-ref] |
| **`get_glossary`** | **6. Business Glossary Lookup:** Retrieves a Business Glossary (`projects/{project}/locations/{location}/glossaries/{id}`).[^kc-mcp-ref] |
| **`compile_query`** | **7. Semantic Model SQL Compilation:** Compiles dimensions, metrics, Looker-style filter expressions, and sorts against a Knowledge Catalog Semantic Model entry into deterministic SQL without running it.[^kc-mcp-ref] |
| **`execute_query`** | **8. Semantic Model Execution:** Compiles and executes a query against a Knowledge Catalog Semantic Model on BigQuery (honoring `maximumBilledBytes`) and returns both the rows and the compiled SQL.[^kc-mcp-ref] |

## B. Context Set & Catalog Curation Tools (Blocked for Analytics Agents; Used by Stewards & `bootstrap_knowledge_catalog.py --apply`)

* **`create_entry_group`** (with `type="context-set"`), **`update_entry_group`**, **`get_operation`**[^kc-mcp-ref]
* **`upsert_entry`**, **`delete_entry`** (upserts Context Set entries and attaches `dataplex-types.global.overview`, `dataplex-types.global.queries`, `dataplex-types.global.contacts`, `dataplex-types.global.descriptions`)[^kc-mcp-ref]
* **`upsert_entry_link`**, **`delete_entry_link`** (`definition`, `synonym`, `related`, `reference`, `schema-join`)[^kc-mcp-ref]
* **`get_entry_group_iam_policy`**, **`set_entry_group_iam_policy`** (`roles/dataplex.contextSetViewer`, `roles/dataplex.contextSetConsumer`, `roles/dataplex.entryGroupOwner`)[^kc-mcp-ref]

---

# Data Products MCP (`https://dataplex.googleapis.com/mcp/data-products`) & Data Lineage MCP (`https://datalineage.googleapis.com/mcp`)

* **Data Products MCP (`13 tools`)**: Exposes `list_data_products`, `get_data_product`, `list_data_assets`, `get_data_asset`, `list_data_product_aspect_types`, `search_entries`, `lookup_context` (read-only) plus `create_data_product`, `update_data_product`, `create_data_asset`, `update_data_asset`, `update_data_product_aspects`, `get_operation` (steward write tools).[^kc-mcp-ref]
* **Data Lineage MCP (`search_lineage`)**: Performs breadth-first search (upstream or downstream) by asset Fully Qualified Name (FQN), including **Column-Level Lineage (CLL)** and Looker (Google Cloud core) Conversational Analytics Agent lineage.[^kc-lineage-mcp]

---

# Securing Remote MCP Servers with Model Armor

Enable **Model Armor** floor settings on your project to automatically inspect all Google Cloud Remote MCP prompts and tool responses for prompt injection, jailbreaks, and sensitive data leakage:[^kc-remote-mcp]

```bash
gcloud model-armor floorsettings update \
  --full-uri='projects/PROJECT_ID/locations/global/floorSetting' \
  --enable-floor-setting-enforcement=TRUE \
  --add-integrated-services=GOOGLE_MCP_SERVER \
  --google-mcp-server-enforcement-type=INSPECT_AND_BLOCK \
  --enable-google-mcp-server-cloud-logging \
  --malicious-uri-filter-settings-enforcement=ENABLED \
  --add-rai-settings-filters='[{"confidenceLevel": "MEDIUM_AND_ABOVE", "filterType": "DANGEROUS"}]'
```

See also:
* [Knowledge Studio, Context Graph & Context Sets](knowledge_studio_and_context_sets.md)
* [LookupContext API, Discovery Agent, Data Domains, Data Products, dbt & Looker Core Sync](lookup_context_and_discovery_agent.md)
* [Option 3 Vertical Integration: MCP Toolbox for Databases & Looker MCP](/option_3_custom_agent/mcp_and_looker_integration.md)

[^kc-mcp-overview]: About MCP servers in Knowledge Catalog
[^kc-remote-mcp]: Use the Knowledge Catalog remote MCP server
[^kc-mcp-ref]: MCP Reference: dataplex.googleapis.com
[^kc-mcp-toolbox]: Use pre-built tools with MCP Toolbox for Databases
[^kc-lineage-mcp]: Use the data lineage remote MCP server
