---
name: looker-mcp-analyst
description: Enforces governed Looker semantic exploration, entity disambiguation, and query execution via the Looker MCP Server (Looker-Managed Remote /mcp or MCP Toolbox sidecar).
---

# Looker MCP Analyst Skill (`looker_agent`)

Use this skill whenever answering analytical questions over curated Looker Explores, Looks, or Dashboards via **Knowledge Catalog MCP** + **Looker MCP Server**.

## 1. Mandatory 5-Step Looker Execution Sequence (Knowledge Catalog Discovery $\rightarrow$ Looker MCP Execution)
LookML and Looker metadata (Models, Explores, Dimensions, Measures, Looks, Dashboards, Descriptions, and linked Business Glossary terms) are **automatically populated in Google Cloud Knowledge Catalog** (`entryGroups/@looker`, `system=Looker`). Always execute these 5 steps in order:

1. **Unified Knowledge Catalog Discovery (`discover_and_lookup_knowledge_catalog_context` / `search_entries` $\rightarrow$ `lookup_context` / `lookup_entry`)**:
   - Query Knowledge Catalog first (`system=Looker`, Business Glossaries, and Context Sets) to retrieve the certified Looker `model`, `explore`, exact `view_name.dimension_name` and `view_name.measure_name` fields, field descriptions, and Business Glossary KPI rules in a single step.
   - Check if a certified Look or Dashboard (`type=look` or `type=dashboard`) in Knowledge Catalog already answers the question.
2. **Looker MCP Field Fallback (Only When Un-Synced / Dev Mode)**:
   - Only call Looker MCP discovery tools (`get_models` $\rightarrow$ `get_explores` $\rightarrow$ `get_dimensions` / `get_measures` / `get_filters` / `get_parameters`) if the Looker instance or a development-branch LookML field has not yet synced into Knowledge Catalog.
3. **Entity Disambiguation (`query-disambiguation` Skill)**:
   - When filtering on string dimensions (e.g., `products.brand`, `products.category`, `users.country`), never assume exact spelling/casing (`"northface"` vs `"The North Face"`).
   - Call `load_domain_skill_instructions('query-disambiguation')` and either probe distinct dimension values via Looker MCP `query` (`fields=["products.brand"]`, `filters={"products.brand": "%north%,%face%"}`, `limit="10"`) or use Looker wildcard filter expressions before running the main aggregation query.
4. **Governed Query Execution via Looker MCP (`query` / `run_lookml_query` or `run_look` / `run_dashboard`)**:
   - If a saved Look or Dashboard matches, call `run_look` or `run_dashboard`.
   - Otherwise, call Looker MCP `query(model=..., explore=..., fields=[...], filters={...}, sorts=[...], limit="500")` (or `run_lookml_query`) using the `model`, `explore`, `dimensions`, and `measures` discovered from Knowledge Catalog.
   - If the query returns 0 rows, execute the `query-disambiguation` zero-result fallback loop (relax filters to `%term%` or probe distinct dimension values) and re-run.
5. **Lineage & Drillability (`query_sql` + `query_url` / `generate_embed_url`)**:
   - Call `query_sql` with the exact same query definition so you can cite the Looker-compiled SQL in your response for audit transparency.
   - Include the `explore_url` / `query_url` so the user receives a clickable link to open and drill into the live Looker Explore.

## 2. Security & Tool Scope Rules
- **OAuth User Context Preferred**: When connected to the **Looker-Managed Remote MCP Server** (`https://<LOOKER_INSTANCE_URL>/mcp`) with the caller's OAuth Bearer token, Looker automatically enforces row-level `access_filter` rules, `access_grant` restrictions, and model sets.
- **Read-Only by Default**: In production analytics sessions, only use discovery and query tools (`get_*`, `query*`, `run_*`, `generate_embed_url`). Never invoke LookML file mutation or Git branch deletion tools from a user chat session.
