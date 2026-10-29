"""Specialist Sub-Agents (`looker_agent`, `query_agent`, `visualization_agent`) and Configurable Domain Skills (TDD Chapter 4).

Implements the Option 3 Custom Multi-Agent Specialist Topology with Dual-MCP Integration:
- `root_agent`: Orchestrator & Two-Tier Memory Manager (`save_memory_tool`, `search_memory_tool`)
- `looker_agent`: Curated Looker Semantic Layer Specialist powered by **Knowledge Catalog MCP** + **Looker MCP**
  (`https://<LOOKER_INSTANCE_URL>/mcp` or `--prebuilt=looker` sidecar: `get_models`, `get_explores`,
  `get_dimensions`, `get_measures`, `query`, `query_sql`, `query_url`, `run_look`, `run_dashboard`,
  `generate_embed_url`) + native Looker SDK tools + `looker-mcp-analyst` & `query-disambiguation` skills.
- `query_agent`: Cross-Platform Discovery & BigQuery Specialist powered by **Google Cloud Knowledge Catalog MCP**
  (`https://dataplex.googleapis.com/mcp` or `--prebuilt=dataplex`: `search_entries`, `lookup_context`,
  `lookup_entry`, `lookup_entry_links`, `compile_query`, `execute_query`), Two-Tier Business Glossary
  `[SQL MAPPING RULE]` parser, and read-only BigQuery SQL execution (`run_sql_query`) +
  `knowledge-catalog-mcp`, `sql-analyst`, and `query-disambiguation` skills.
- `visualization_agent`: Interactive Charting Specialist (`generate_echarts_config`, `graph-generator` skill).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from google.adk.agents import LlmAgent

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
    create_chart,
    get_explore_metadata,
    get_model_explores,
    list_lookml_models,
    run_lookml_query,
)
from app.agents.mcp_toolsets import (
    build_data_lineage_mcp_toolset,
    build_knowledge_catalog_mcp_toolset,
    build_looker_mcp_toolset,
)
from app.config import Settings, settings

_SKILLS_ROOT = Path(__file__).resolve().parents[2] / "skills"


def _resolve_skills_dir() -> Path:
    if _SKILLS_ROOT.exists():
        return _SKILLS_ROOT
    return Path("skills")


def list_domain_skills() -> list[dict[str, str]]:
    """List all configurable domain skills (`skills/<skill_name>/SKILL.md`) available to the Option 3 agent."""
    skills_dir = _resolve_skills_dir()
    if not skills_dir.exists():
        return []
    discovered: list[dict[str, str]] = []
    for child in sorted(skills_dir.iterdir()):
        skill_md = child / "SKILL.md"
        if child.is_dir() and skill_md.exists():
            desc = ""
            for line in skill_md.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("description:"):
                    desc = line.split(":", 1)[1].strip()
                    break
            discovered.append({"skill": child.name, "description": desc})
    return discovered


def load_domain_skill_instructions(skill_name: str) -> dict[str, str]:
    """Load a domain skill playbook (`query-disambiguation`, `looker-mcp-analyst`, `knowledge-catalog-mcp`, `sql-analyst`, or `graph-generator`) from `skills/{skill_name}/SKILL.md`."""
    safe_name = skill_name.strip().lower().replace("..", "").replace("/", "")
    skill_path = _resolve_skills_dir() / safe_name / "SKILL.md"
    if not skill_path.exists():
        available = [s["skill"] for s in list_domain_skills()]
        return {
            "skill": safe_name,
            "error": f"Skill '{safe_name}' not found at {skill_path}. Available skills: {available}",
        }
    return {
        "skill": safe_name,
        "instructions": skill_path.read_text(encoding="utf-8"),
    }


def generate_echarts_config(
    title: str,
    categories: list[str],
    series_name: str,
    values: list[float],
    chart_type: str = "bar",
    subtitle: str = "",
) -> dict[str, Any]:
    """Generate a responsive Apache ECharts JSON specification from verified analytical data (TDD §4.1 & §4.3)."""
    normalized_type = chart_type.lower().strip()
    if normalized_type not in ("bar", "line", "pie"):
        normalized_type = "bar"

    if normalized_type == "pie":
        pie_data = [
            {"name": str(cat), "value": float(val)}
            for cat, val in zip(categories, values)
        ]
        spec: dict[str, Any] = {
            "title": {"text": title, "subtext": subtitle, "left": "center"},
            "tooltip": {"trigger": "item"},
            "legend": {"orient": "vertical", "left": "left"},
            "series": [
                {
                    "name": series_name,
                    "type": "pie",
                    "radius": ["40%", "70%"],
                    "data": pie_data,
                }
            ],
        }
    else:
        spec = {
            "title": {"text": title, "subtext": subtitle},
            "tooltip": {"trigger": "axis"},
            "legend": {"data": [series_name]},
            "grid": {
                "left": "3%",
                "right": "4%",
                "bottom": "3%",
                "containLabel": True,
            },
            "xAxis": {
                "type": "category",
                "data": [str(c) for c in categories],
            },
            "yAxis": {"type": "value"},
            "series": [
                {
                    "name": series_name,
                    "type": normalized_type,
                    "data": [float(v) for v in values],
                }
            ],
        }
    return {
        "chart_library": "apache_echarts",
        "echarts_option": spec,
    }


def build_looker_agent(cfg: Settings = settings) -> LlmAgent:
    """Build the `looker_agent` specialist powered by Knowledge Catalog MCP + Looker MCP (`DATASOURCE_MODE=looker|hybrid`)."""
    looker_tools: list[Any] = [
        discover_and_lookup_knowledge_catalog_context,
        lookup_knowledge_catalog_context,
        search_knowledge_catalog_assets,
        consult_knowledge_catalog_context_set,
        list_lookml_models,
        get_model_explores,
        get_explore_metadata,
        run_lookml_query,
        list_domain_skills,
        load_domain_skill_instructions,
    ]
    kc_mcp = build_knowledge_catalog_mcp_toolset(cfg)
    if kc_mcp is not None:
        looker_tools.append(kc_mcp)
    looker_mcp = build_looker_mcp_toolset(cfg)
    if looker_mcp is not None:
        looker_tools.append(looker_mcp)

    return LlmAgent(
        name="looker_agent",
        model=cfg.gemini_model,
        description=(
            "Specialist agent for Looker semantic layer discovery, entity disambiguation, and governed query execution "
            "using Google Cloud Knowledge Catalog MCP (where LookML models, Explores, dimensions, measures, and Business Glossaries "
            "are automatically populated) and Looker MCP (`query`, `query_sql`, `query_url`, `run_look`, `run_dashboard`)."
        ),
        instruction=(
            "You are the `looker_agent` specialist combining **Knowledge Catalog MCP** and **Looker MCP**.\n"
            "1. Call `load_domain_skill_instructions('looker-mcp-analyst')`, `load_domain_skill_instructions('knowledge-catalog-mcp')`, "
            "and `load_domain_skill_instructions('query-disambiguation')` to load the Looker, Knowledge Catalog, and Disambiguation SOPs.\n"
            "2. **Knowledge Catalog First for LookML & Business Metadata**: Looker and LookML metadata (Models, Explores, Dimensions, "
            "Measures, Looks, Dashboards, and linked Business Glossary terms) are automatically populated in Google Cloud Knowledge Catalog "
            "(`entryGroups/@looker`, `system=Looker`). Always query Knowledge Catalog first (`discover_and_lookup_knowledge_catalog_context`, "
            "`search_entries`, `lookup_context`, `lookup_entry`, `consult_knowledge_catalog_context_set`) to resolve both Business Glossary rules "
            "AND the target Looker `model`, `explore`, `dimensions`, and `measures` in one unified step.\n"
            "3. **Looker MCP Metadata Fallback Only When Needed**: Only call Looker MCP discovery tools (`get_models` -> `get_explores` -> "
            "`get_dimensions` / `get_measures`) as a fallback if a specific Explore or dev-mode LookML field is not yet synced to Knowledge Catalog.\n"
            "4. **Entity Disambiguation (`query-disambiguation`)**: When filtering on user-supplied string entities (e.g., brand `'northface'`, category, country), "
            "apply the Probe-then-Filter pattern or Looker wildcard filter syntax (`%north%,%face%`) and never return a silent 0-row result without attempting fallback.\n"
            "5. **Governed Execution via Looker MCP**: Execute the query via Looker MCP (`query` / `run_lookml_query`, `run_look`, `run_dashboard`) "
            "and always include the returned `explore_url` / `query_url` in your response."
        ),
        tools=looker_tools,
    )


def build_query_agent(cfg: Settings = settings) -> LlmAgent:
    """Build the `query_agent` specialist powered by Knowledge Catalog MCP and BigQuery SQL execution (`DATASOURCE_MODE=bigquery|hybrid`)."""
    query_tools: list[Any] = [
        list_bigquery_tables,
        get_bigquery_table_schema,
        search_knowledge_catalog_assets,
        lookup_knowledge_catalog_context,
        discover_and_lookup_knowledge_catalog_context,
        consult_knowledge_catalog_context_set,
        run_sql_query,
        list_domain_skills,
        load_domain_skill_instructions,
    ]
    kc_mcp = build_knowledge_catalog_mcp_toolset(cfg)
    if kc_mcp is not None:
        query_tools.append(kc_mcp)
    lineage_mcp = build_data_lineage_mcp_toolset(cfg)
    if lineage_mcp is not None:
        query_tools.append(lineage_mcp)

    return LlmAgent(
        name="query_agent",
        model=cfg.gemini_model,
        description=(
            "Specialist agent for Google Cloud Knowledge Catalog MCP semantic discovery (`search_entries`, "
            "`lookup_context`, `lookup_entry`, `lookup_entry_links`), Two-Tier Business Glossary [SQL MAPPING RULE] resolution, "
            "intelligent entity disambiguation (`query-disambiguation`), and read-only BigQuery SQL execution."
        ),
        instruction=(
            "You are the `query_agent` specialist.\n"
            "1. Call `load_domain_skill_instructions('sql-analyst')`, `load_domain_skill_instructions('query-disambiguation')`, "
            "and `load_domain_skill_instructions('knowledge-catalog-mcp')` to load the SQL, Disambiguation, and Knowledge Catalog SOPs.\n"
            "2. Use `list_bigquery_tables` and `get_bigquery_table_schema` (or Knowledge Catalog `search_knowledge_catalog_assets` / `lookup_knowledge_catalog_context`) "
            "to inspect table schemas before writing BigQuery SQL (e.g. `bigquery-public-data.thelook_ecommerce`).\n"
            "3. Strictly apply any `[SQL MAPPING RULE]` (`1. Formula`, `2. Mandatory Filter`, `3. Grouping`, `4. Disambiguation`).\n"
            "4. Never trust user string inputs visually (e.g., `'northface'` vs `'The North Face'`, `'loreal'` vs `'L\\'Oreal'`). "
            "Follow `query-disambiguation`: run a `SELECT DISTINCT` probe query (`LOWER(REPLACE(col, ' ', '')) LIKE '%term%'`) before filtering, "
            "and if a query returns 0 rows, execute the Zero-Result Fallback Loop.\n"
            "5. Only query BigQuery tables permitted by the Zero-Trust Dataset Silo Guardrail (`target_datasets`) via `run_sql_query`."
        ),
        tools=query_tools,
    )


def build_visualization_agent(cfg: Settings = settings) -> LlmAgent:
    """Build the `visualization_agent` specialist responsible for Apache ECharts & Vega-Lite generation."""
    return LlmAgent(
        name="visualization_agent",
        model=cfg.gemini_model,
        description=(
            "Specialist agent that transforms structured SQL or Looker query results into interactive "
            "Apache ECharts or Vega-Lite JSON configurations using the `graph-generator` skill."
        ),
        instruction=(
            "You are the `visualization_agent` specialist.\n"
            "1. Call `load_domain_skill_instructions('graph-generator')` to review charting rules.\n"
            "2. Call `generate_echarts_config` (Apache ECharts) or `create_chart` (Vega-Lite) using the exact "
            "categories and numeric values returned by `looker_agent` or `query_agent`—never invent data."
        ),
        tools=[
            generate_echarts_config,
            create_chart,
            list_domain_skills,
            load_domain_skill_instructions,
        ],
    )
