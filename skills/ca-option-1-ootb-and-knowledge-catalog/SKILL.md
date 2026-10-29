---
name: ca-option-1-ootb-and-knowledge-catalog
description: >-
  Audits LookML Explores and BigQuery schemas for Conversational Analytics readiness (0-100 rubric),
  bootstraps Google Cloud Knowledge Catalog across all 5 pillars (Foundational Context Aspects & guidelines,
  Two-Tier Business Glossaries with Categories & Column Entry Links, Regional Context Sets with type="context-set",
  Automated Data Profile/Quality Scans & Data Insights, and Data Domains/Data Products/dbt/Looker Lineage),
  and provisions Option 1 OOTB governance. Use when setting up Option 1 OOTB or preparing LookML, BigQuery,
  and Knowledge Catalog for any option.
---

# Option 1 OOTB & Knowledge Catalog Bootstrap (`ca-option-1-ootb-and-knowledge-catalog`)

Use this skill to execute **Phase 0 Semantic Readiness & Knowledge Catalog Curation** (applicable to **Option 1**, **Option 2**, and **Option 3**) and deploy **Option 1 (Out-of-the-Box Conversational Analytics)** using [`templates/option-1-ootb-setup/`](templates/option-1-ootb-setup).

---

## How Conversational Analytics Agents Interact with Knowledge Catalog

| Option | How the Agent Interacts with Knowledge Catalog | Developer Action Required |
| :--- | :--- | :--- |
| **Option 1 (OOTB UI)** & **Option 2 (CA API Backend)** | **100% Automatic in the Background**: Google's managed `geminidataanalytics.googleapis.com` and Gemini in BigQuery / Looker services call Knowledge Catalog (`lookupContext`, Business Glossaries, Data Insights, and Context Sets via `agent_context_reference.context_set_id`) automatically using the caller's IAM identity. **Do NOT call `https://dataplex.googleapis.com/mcp` from Option 1/2 backend code.** | Curate the 5 Knowledge Catalog pillars below and (for Option 2) pass `CA_CONTEXT_SET_ID=projects/{project}/locations/{location}/entryGroups/{id}` in `.env`. |
| **Option 3 (Custom ADK Multi-Agent Backend)** | **Active Dual Path**:<br>1. **Primary Remote MCP (`https://dataplex.googleapis.com/mcp`)**: Connected via `McpToolset` with `tool_filter` scoped to the 9 read-only tools (`search_entries`, `lookup_context`, `lookup_entry`, `lookup_entry_links`, `list_entries`, `get_glossary`, `compile_query`, `execute_query`, `search_aspect_types`), plus optional `/mcp/data-products` and `https://datalineage.googleapis.com/mcp` (`search_lineage`).<br>2. **Complementary Native SDK Tools ([`knowledge_catalog_tools.py`](templates/option-3-custom-agent-backend/app/agents/knowledge_catalog_tools.py))**: Provides single-round-trip `discover_and_lookup_knowledge_catalog_context` with `options.view="STANDARD" \| "BASIC"`, `options.context_budget`, `options.all_schema_fields=True`, Zero-Trust dataset allowlisting (`_is_permitted`), and `TTLCache`. | Curate the 5 Knowledge Catalog pillars below and set `ENABLE_KNOWLEDGE_CATALOG_MCP=true`, `KNOWLEDGE_CATALOG_MCP_MODE=cloud_remote`, and `KNOWLEDGE_CATALOG_CONTEXT_SET_ID` in Option 3 `.env`. |

---

## The 5-Pillar Developer Checklist for Knowledge Catalog (2026 Best Practices)

### Step 1: Audit LookML & BigQuery Semantic Readiness (0–100 Rubric)
Run [`audit_semantic_readiness.py`](templates/option-1-ootb-setup/scripts/audit_semantic_readiness.py) against a LookML project directory or BigQuery schema export (must score $\ge 80/100$):

```bash
# Run against built-in sample to verify:
make -C templates/option-1-ootb-setup audit-sample

# Run against a real LookML directory:
python3 templates/option-1-ootb-setup/scripts/audit_semantic_readiness.py \
  --lookml-dir /path/to/lookml
```

### Step 2: Pillar 1 & 2 & 3 — Foundational Context Aspects, Business Glossaries, Entry Links & Context Sets
Configure [`knowledge_catalog_seed.yaml`](templates/option-1-ootb-setup/config/knowledge_catalog_seed.yaml) (or use the ready-to-run [`thelook_ecommerce_seed.yaml`](templates/option-1-ootb-setup/config/thelook_ecommerce_seed.yaml)) and run [`bootstrap_knowledge_catalog.py`](templates/option-1-ootb-setup/scripts/bootstrap_knowledge_catalog.py):

1. **Pillar 1 — Foundational Table Context (`aspect_types` & `table_context_aspects`)**:
   - Define a Custom Governance Aspect Type (`data-asset-context` with `is_certified`, `data_steward`, `data_sensitivity`, `product_tier`, `agent_guidelines`).
   - Attach `dataplex-types.global.overview`, `dataplex-types.global.contacts`, and **`guidelines`** aspects to BigQuery tables (e.g., *"Always filter by `created_date` partition and exclude Cancelled/Returned orders"*).
2. **Pillar 2 — Two-Tier Federated Business Glossaries, Categories & Column Entry Links (`glossaries` & `entry_links`)**:
   - Author Global and Local Domain Glossaries organized into **Glossary Categories** (`revenue_and_margin_kpis`, `fulfillment_and_retention_kpis`).
   - Enforce the 4-part `[SQL MAPPING RULE]` block (`1. Formula`, `2. Mandatory Filter`, `3. Grouping`, `4. Disambiguation`) on every Glossary Term.
   - Link Glossary Terms directly to BigQuery table columns via `projects/dataplex-types/locations/global/entryLinkTypes/definition` so `lookupContext(view="STANDARD")` and `lookup_entry_links` return the business definition on the column.
3. **Pillar 3 — Regional Knowledge Studio Context Sets (`EntryGroup.type = "context-set"`)**:
   - Package curated agent context in a regional EntryGroup (`us-central1`, `us`, `eu`) following the 4 official entry conventions (`query-templates_*` $\rightarrow$ `semantic-models_*` $\rightarrow$ `concepts_*` & `documents_*`).

```bash
# Dry-run validation:
python3 templates/option-1-ootb-setup/scripts/bootstrap_knowledge_catalog.py \
  --config templates/option-1-ootb-setup/config/thelook_ecommerce_seed.yaml \
  --project-id your-gcp-project-id \
  --location us-central1

# Live apply to Google Cloud Knowledge Catalog (via REST + https://dataplex.googleapis.com/mcp):
python3 templates/option-1-ootb-setup/scripts/bootstrap_knowledge_catalog.py \
  --config templates/option-1-ootb-setup/config/thelook_ecommerce_seed.yaml \
  --project-id your-gcp-project-id \
  --location us-central1 \
  --apply
```

### Step 3: Pillar 4 — Enable Data Profile Scans (with Catalog Publishing), Auto Data Quality & Data Insights
`lookupContext` only includes column statistics (`null_ratio`, `distinct_values`, `sample_values`), quality pass rates, and `frequent_joins` / golden queries when **Catalog publishing** (`--publish-to-dataplex-catalog`) and **BigQuery Data Insights** are enabled on your tables. Run [`enable_data_scans_and_insights.sh`](templates/option-1-ootb-setup/scripts/enable_data_scans_and_insights.sh):

```bash
./templates/option-1-ootb-setup/scripts/enable_data_scans_and_insights.sh \
  --project-id your-gcp-project-id \
  --location us-central1 \
  --bigquery-table "//bigquery.googleapis.com/projects/your-gcp-project-id/datasets/thelook_ecommerce/tables/order_items" \
  --apply
```

### Step 4: Pillar 5 — Enterprise Scale (Data Domains, Data Products, dbt + MetricFlow & Looker Lineage)
* **Data Domains (Sept 2026)**: Organize assets into a logical business hierarchy (`Sales` $\rightarrow$ `Online Sales`, `Supply Chain`) decoupled from GCP folders/projects.
* **Data Products (GA Oct 2026)**: Package BigQuery tables/views/routines, Iceberg REST Catalog tables, and **Looker (Google Cloud core) Explores, Dashboards, Looks, LookML models, and views** with default Access Group IAM roles, discoverable via `https://dataplex.googleapis.com/mcp/data-products`.
* **dbt Core / Fusion / Cloud & MetricFlow Semantic Metadata Connector (GA Sept 2026)**: Run `gcloud dataplex dbt metadata-jobs create --include-entry-links` to import dbt models and MetricFlow semantic models into Knowledge Catalog.
* **Looker (Google Cloud core) Catalog & Lineage Sync (GA Oct 2026)**: Enable `--catalog-integration-enabled` on your Looker Core instance to ingest end-to-end lineage across BigQuery $\rightarrow$ LookML Views $\rightarrow$ Explores $\rightarrow$ Dashboards/Looks $\rightarrow$ **Conversational Analytics Agents**.

### Step 5: Provision Option 1 APIs, IAM & FinOps Audit Views
```bash
make -C templates/option-1-ootb-setup tf-init
make -C templates/option-1-ootb-setup tf-apply PROJECT_ID=your-gcp-project-id REGION=us-central1
```

---

## OKF References
* [Knowledge Catalog Domain Overview](okf-bundles/conversational-analytics-gcp/knowledge_catalog/index.md)
* [Context Sets & `lookupContext` API (`BASIC` vs `STANDARD` Views)](okf-bundles/conversational-analytics-gcp/knowledge_catalog/context_sets_and_lookup_api.md)
* [Knowledge Catalog Remote MCP (`dataplex.googleapis.com/mcp`), Data Products MCP & Lineage MCP](okf-bundles/conversational-analytics-gcp/knowledge_catalog/knowledge_catalog_mcp_and_lineage.md)
* [Knowledge Studio Enrichment Tasks, Lightweight Profiling & Trace Self-Learning](okf-bundles/conversational-analytics-gcp/knowledge_catalog/enrichment_tasks_and_self_learning.md)
* [LookML Optimization Playbook](okf-bundles/conversational-analytics-gcp/option_1_ootb/lookml_optimization_playbook.md)
* [BigQuery Metadata Playbook](okf-bundles/conversational-analytics-gcp/option_1_ootb/bigquery_metadata_playbook.md)
