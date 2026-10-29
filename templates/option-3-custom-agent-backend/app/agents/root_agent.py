"""Root ADK Multi-Agent Orchestrator for Option 3 Custom Conversational Analytics.

Combines:
1. Specialist Multi-Agent Delegation with Dual-MCP Integration:
   - `looker_agent`: Curated Looker Semantic Layer Specialist powered by **Knowledge Catalog MCP** + **Looker MCP**
     (`https://<LOOKER_INSTANCE_URL>/mcp` or `--prebuilt=looker` sidecar: `get_models`, `get_explores`,
     `get_dimensions`, `get_measures`, `query`, `query_sql`, `query_url`, `run_look`, `run_dashboard`,
     `generate_embed_url`) and native Looker SDK tools + `looker-mcp-analyst` & `query-disambiguation` skills.
   - `query_agent`: Cross-Platform Discovery & BigQuery Specialist powered by **Google Cloud Knowledge Catalog MCP**
     (`https://dataplex.googleapis.com/mcp` or `--prebuilt=dataplex`: `search_entries`, `lookup_context`,
     `lookup_entry`, `lookup_entry_links`, `compile_query`, `execute_query`), Two-Tier Business Glossary
     `[SQL MAPPING RULE]` parser, `query-disambiguation` Probe-then-Filter, and 45s `run_sql_query`.
   - `visualization_agent`: Interactive Charting Specialist (`generate_echarts_config` for Apache ECharts & Vega-Lite).
2. Configurable Domain Skills (`skills/<skill-name>/SKILL.md`):
   - `query-disambiguation`, `sql-analyst`, `looker-mcp-analyst`, `knowledge-catalog-mcp`, `graph-generator`
     (discoverable via `list_domain_skills` and loaded via `load_domain_skill_instructions`).
3. Two-Tier Firestore Native KNN Vector Memory (`save_memory_tool` & `search_memory_tool`
   supporting `GLOBAL` and `AGENT_SPECIFIC` scopes, per TDD Chapter 7) + Vertex AI Memory Bank.
4. OKF Attested Computation Execution (`run_attested_computation` & `list_attested_computations`)
   so Tier-1 regulated metrics always use human-verified SQL/Looker definitions.
"""

from __future__ import annotations

from typing import Any
from google.adk.agents import LlmAgent
from google.adk.tools.preload_memory_tool import PreloadMemoryTool

from app.agents.knowledge_catalog_tools import (
    consult_knowledge_catalog_context_set,
    discover_and_lookup_knowledge_catalog_context,
    get_bigquery_table_schema,
    list_bigquery_tables,
    lookup_knowledge_catalog_context,
    run_sql_query,
    search_knowledge_catalog_assets,
)
from app.agents.looker_sdk_tools import (
    get_explore_metadata,
    get_looker_dashboard_details,
    get_model_explores,
    list_lookml_models,
    run_lookml_query,
    search_looker_dashboards,
)
from app.agents.mcp_toolsets import load_mcp_toolbox_tools
from app.agents.specialist_agents import (
    build_looker_agent,
    build_query_agent,
    build_visualization_agent,
    generate_echarts_config,
    list_domain_skills,
    load_domain_skill_instructions,
)
from app.config import Settings, settings
from app.guardrails.attestation import (
    dry_run_validate_bytes,
    load_attested_computations,
    verify_sql_is_readonly,
)
from app.memory.firestore_memory import save_memory_tool, search_memory_tool
from app.memory.session_and_memory_bank import persist_session_to_memory_bank


def list_attested_computations() -> list[dict[str, str]]:
    """List all human-verified OKF Attested Computations available in the knowledge bundle."""
    comps = load_attested_computations()
    return [
        {
            "id": item["id"],
            "title": item["title"],
            "description": item["description"],
            "runtime": item["runtime"],
            "verified_by": item["verified_by"],
        }
        for item in comps.values()
    ]


def run_attested_computation(computation_id: str) -> dict[str, Any]:
    """Retrieve and validate a human-verified OKF Attested Computation by ID.

    Always prefer an Attested Computation when the user's question matches a
    governed audit or KPI query.
    """
    comps = load_attested_computations()
    if computation_id not in comps:
        return {
            "error": f"Unknown computation_id '{computation_id}'. Call list_attested_computations() first."
        }
    target = comps[computation_id]
    if target["runtime"].lower() == "bigquery":
        normalized_sql = verify_sql_is_readonly(target["computation"])
        return {
            "id": computation_id,
            "runtime": "bigquery",
            "verified_by": target["verified_by"],
            "validated_sql": normalized_sql,
        }
    return {
        "id": computation_id,
        "runtime": target["runtime"],
        "verified_by": target["verified_by"],
        "computation_spec": target["computation"],
    }


def validate_custom_bigquery_sql(candidate_sql: str) -> dict[str, Any]:
    """Validate that a candidate BigQuery SQL statement is read-only and under the dry-run byte cap."""
    normalized = verify_sql_is_readonly(candidate_sql)
    estimated_bytes = dry_run_validate_bytes(normalized)
    return {
        "status": "approved",
        "estimated_bytes": estimated_bytes,
        "normalized_sql": normalized,
    }


def build_root_agent(cfg: Settings = settings) -> LlmAgent:
    """Construct the production ADK Root Orchestrator Agent according to `cfg.datasource_mode` (`looker`, `bigquery`, or `hybrid`)."""
    looker_specialist = build_looker_agent(cfg)
    query_specialist = build_query_agent(cfg)
    visualization_specialist = build_visualization_agent(cfg)

    sub_agents: list[Any] = []
    if cfg.datasource_mode in ("looker", "hybrid"):
        sub_agents.append(looker_specialist)
    if cfg.datasource_mode in ("bigquery", "hybrid"):
        sub_agents.append(query_specialist)
    sub_agents.append(visualization_specialist)

    tools: list[Any] = [
        save_memory_tool,
        search_memory_tool,
        list_attested_computations,
        run_attested_computation,
        consult_knowledge_catalog_context_set,
        discover_and_lookup_knowledge_catalog_context,
        lookup_knowledge_catalog_context,
        search_knowledge_catalog_assets,
        list_bigquery_tables,
        get_bigquery_table_schema,
        run_sql_query,
        generate_echarts_config,
        list_domain_skills,
        load_domain_skill_instructions,
        list_lookml_models,
        get_model_explores,
        get_explore_metadata,
        run_lookml_query,
        search_looker_dashboards,
        get_looker_dashboard_details,
        validate_custom_bigquery_sql,
    ]

    if cfg.enable_vertex_memory_bank:
        tools.append(PreloadMemoryTool())

    tools.extend(load_mcp_toolbox_tools(cfg))

    instruction = (
        f"{cfg.render_system_instruction()}\n\n"
        f"Active Datasource Mode: `{cfg.datasource_mode}`.\n"
        "Follow this strict execution hierarchy across your specialist agents, domain skills, and MCP servers:\n"
        "0. TWO-TIER VECTOR MEMORY FIRST: Use `search_memory_tool` to recall user-specific preferences "
        "(`GLOBAL` and `AGENT_SPECIFIC`) and `save_memory_tool` whenever the user states a standing preference.\n"
        "1. ATTESTED COMPUTATIONS FIRST: Check `list_attested_computations` to see if "
        "a human-verified OKF Attested Computation covers the user's request. If so, "
        "use `run_attested_computation`.\n"
        "2. CONFIGURABLE DOMAIN SKILLS (`skills/<skill-name>/SKILL.md`): Use `load_domain_skill_instructions` "
        "for `query-disambiguation` (Probe-then-Filter & Zero-Result Fallback on string filters like `'northface'` -> `'The North Face'`), "
        "`sql-analyst`, `looker-mcp-analyst`, `knowledge-catalog-mcp`, and `graph-generator`.\n"
        "3. LOOKER PATH (`DATASOURCE_MODE=looker` or `hybrid` -> `looker_agent`):\n"
        "   - Uses **Knowledge Catalog MCP** (Business Glossaries & Explore discovery) + **Looker MCP** "
        "(`get_models` -> `get_explores` -> `get_dimensions`/`get_measures` -> `query` / `run_lookml_query`).\n"
        "4. BIGQUERY PATH (`DATASOURCE_MODE=bigquery` or `hybrid` -> `query_agent`):\n"
        "   - Uses **Knowledge Catalog MCP** (`search_entries`, `lookup_context`, `[SQL MAPPING RULE]` resolution) + "
        "**BigQuery SQL Execution** (`list_bigquery_tables` -> `get_bigquery_table_schema` -> `query-disambiguation` probe -> `run_sql_query`).\n"
        "5. INTERACTIVE VISUALIZATION (`visualization_agent`):\n"
        "   - Delegate chart requests to `visualization_agent` (`generate_echarts_config` or `create_chart`).\n"
        "6. Always cite the data source, compiled SQL query or Looker Explore URL, any disambiguated filter values, and verification tier."
    )

    return LlmAgent(
        name="conversational_analytics_orchestrator",
        model=cfg.gemini_model,
        instruction=instruction,
        tools=tools,
        sub_agents=sub_agents,
        after_agent_callback=persist_session_to_memory_bank,
    )
