"""Dual-MCP Architecture for Option 3: Looker MCP, Knowledge Catalog MCP, Data Lineage MCP & MCP Toolbox.

Implements both deployment patterns from `looker-mcp-skill` and Google Cloud Knowledge Catalog docs:

1. **Looker MCP Server (`build_looker_mcp_toolset`)**:
   - **Mode A (`looker_managed_remote`)**: Connects directly to the Looker-Managed Remote MCP Server
     at `https://<LOOKER_INSTANCE_URL>/mcp` over Streamable HTTP using the caller's Looker OAuth Bearer
     token (`looker_user_token` ContextVar or `bq_user_token`). Automatically enforces per-user Looker
     Access Grants, Model Sets, and Row-Level Security (`access_filter`).
   - **Mode B (`mcp_toolbox_sidecar`)**: Connects to the local/sidecar MCP Toolbox container
     (`http://127.0.0.1:5000/mcp`, launched with `--prebuilt=looker`).
   - **Role-Based Tool Scoping (`tool_filter`)**: Filters Looker's 45 MCP tools down to safe,
     read-only semantic discovery and query tools (`LOOKER_ANALYTICS_MCP_TOOLS`) by default,
     blocking destructive LookML/Git mutation tools (`delete_project_file`, `delete_git_branch`).

2. **Google Cloud Knowledge Catalog MCP Server (`build_knowledge_catalog_mcp_toolset`)**:
   - **Mode A (`cloud_remote`)**: Connects to `https://dataplex.googleapis.com/mcp` (and optionally
     `https://dataplex.googleapis.com/mcp/data-products`) over Streamable HTTP (`MCP-Protocol-Version: 2026-07-28`)
     with `Authorization: Bearer <token>` and `X-Goog-User-Project: {effective_data_project_id}`.
   - **Mode B (`mcp_toolbox_sidecar`)**: Connects to the local/sidecar MCP Toolbox container
     (`--prebuilt=dataplex` with `DATAPLEX_PROJECT`).
   - **Read-Only Tool Scoping (`KNOWLEDGE_CATALOG_MCP_TOOLS`)**: Exposes the 9 read-only discovery,
     active context, entry link, glossary, and semantic model query tools (`search_entries`,
     `lookup_context`, `lookup_entry`, `lookup_entry_links`, `list_entries`, `get_glossary`,
     `compile_query`, `execute_query`, `search_aspect_types`) while blocking write/mutation tools
     (`delete_entry`, `delete_entry_link`, `upsert_entry`, `set_entry_group_iam_policy`).

3. **Google Cloud Data Lineage Remote MCP Server (`build_data_lineage_mcp_toolset`)**:
   - Connects to `https://datalineage.googleapis.com/mcp` (`search_lineage` BFS upstream/downstream
     entity and column-level lineage tool) when `ENABLE_DATA_LINEAGE_MCP=true`.
"""

from __future__ import annotations

import logging
from typing import Any, Optional
from app.agents.knowledge_catalog_tools import _get_adc_bearer_token
from app.config import Settings, bq_user_token, looker_user_token, settings

logger = logging.getLogger(__name__)

# Tier 1: Safe Read-Only Looker Semantic Discovery & Query Execution Tools (Default for `looker_agent`)
LOOKER_ANALYTICS_MCP_TOOLS: list[str] = [
    "get_models",
    "get_explores",
    "get_dimensions",
    "get_measures",
    "get_filters",
    "get_parameters",
    "query",
    "query_sql",
    "query_url",
    "run_look",
    "run_dashboard",
    "get_looks",
    "get_dashboards",
    "generate_embed_url",
]

# Tier 2: Self-Service Look/Dashboard Creation Tools (Gated by `enable_looker_mcp_content_creation`)
LOOKER_CONTENT_MCP_TOOLS: list[str] = [
    "make_look",
    "make_dashboard",
    "add_dashboard_element",
    "add_dashboard_filter",
]

# Tier 3: Read-Only LookML Validation & Instance Health Diagnostics (Gated by `enable_looker_mcp_dev_tools`)
# Note: Destructive tools (`delete_project_file`, `delete_git_branch`, `delete_project_directory`) are NEVER exposed.
LOOKER_DIAGNOSTICS_MCP_TOOLS: list[str] = [
    "health_pulse",
    "health_analyze",
    "health_vacuum",
    "get_projects",
    "get_project_files",
    "get_project_file",
    "validate_project",
    "get_lookml_tests",
    "run_lookml_tests",
]

# Official Read-Only Knowledge Catalog MCP Tools (`https://dataplex.googleapis.com/mcp` & `--prebuilt=dataplex`)
# Blocks write/mutation tools (`create_entry_group`, `upsert_entry`, `delete_entry`, `set_entry_group_iam_policy`).
KNOWLEDGE_CATALOG_MCP_TOOLS: list[str] = [
    "search_entries",
    "lookup_context",
    "lookup_entry",
    "lookup_entry_links",
    "list_entries",
    "get_glossary",
    "compile_query",
    "execute_query",
    "search_aspect_types",
]

# Official Read-Only Knowledge Catalog Data Products MCP Tools (`https://dataplex.googleapis.com/mcp/data-products`)
KNOWLEDGE_CATALOG_DATA_PRODUCTS_MCP_TOOLS: list[str] = [
    "search_entries",
    "lookup_context",
    "list_data_products",
    "get_data_product",
    "list_data_assets",
    "get_data_asset",
    "list_data_product_aspect_types",
]


def get_allowed_looker_mcp_tools(cfg: Settings = settings) -> list[str]:
    """Return the scoped list of Looker MCP tools permitted for the current runtime configuration."""
    allowed = list(LOOKER_ANALYTICS_MCP_TOOLS)
    if cfg.enable_looker_mcp_content_creation:
        allowed.extend(LOOKER_CONTENT_MCP_TOOLS)
    if cfg.enable_looker_mcp_dev_tools:
        allowed.extend(LOOKER_DIAGNOSTICS_MCP_TOOLS)
    return allowed


def _build_streamable_mcp_toolset(
    mcp_url: str,
    headers: dict[str, str],
    tool_filter: Optional[list[str]] = None,
) -> Any:
    """Create an ADK `McpToolset` connected over Streamable HTTP (or SSE fallback) with optional `tool_filter`."""
    from google.adk.tools.mcp_tool import McpToolset

    try:
        from google.adk.tools.mcp_tool.mcp_session_manager import (
            StreamableHTTPConnectionParams,
        )

        conn_params = StreamableHTTPConnectionParams(url=mcp_url, headers=headers)
    except ImportError:
        from google.adk.tools.mcp_tool import SseServerParams

        conn_params = SseServerParams(url=mcp_url, headers=headers)

    if tool_filter:
        try:
            return McpToolset(connection_params=conn_params, tool_filter=tool_filter)
        except TypeError:
            return McpToolset(connection_params=conn_params)
    return McpToolset(connection_params=conn_params)


def build_looker_mcp_toolset(cfg: Settings = settings) -> Optional[Any]:
    """Build the Looker MCP toolset for `looker_agent` (Looker-Managed Remote `/mcp` or MCP Toolbox sidecar)."""
    if not cfg.enable_looker_mcp:
        return None

    target_url = cfg.effective_looker_mcp_url
    if not target_url:
        return None

    allowed_tools = get_allowed_looker_mcp_tools(cfg)
    headers: dict[str, str] = {}
    token = looker_user_token.get() or bq_user_token.get()
    if token:
        raw = token[7:].strip() if token.lower().startswith("bearer ") else token.strip()
        headers["Authorization"] = f"Bearer {raw}"

    try:
        return _build_streamable_mcp_toolset(
            mcp_url=target_url,
            headers=headers,
            tool_filter=allowed_tools,
        )
    except Exception as exc:
        logger.debug("Looker MCP toolset initialization skipped: %s", exc)
        return None


def build_knowledge_catalog_mcp_toolset(cfg: Settings = settings) -> Optional[Any]:
    """Build the Google Cloud Knowledge Catalog MCP toolset (`https://dataplex.googleapis.com/mcp` or Sidecar)."""
    if not cfg.enable_knowledge_catalog_mcp:
        return None

    if cfg.knowledge_catalog_mcp_mode == "mcp_toolbox_sidecar":
        target_url = f"{cfg.mcp_toolbox_url.rstrip('/')}/mcp"
        headers: dict[str, str] = {}
        allowed = KNOWLEDGE_CATALOG_MCP_TOOLS
    else:
        target_url = cfg.knowledge_catalog_mcp_url
        token = _get_adc_bearer_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "X-Goog-User-Project": cfg.effective_data_project_id,
        }
        allowed = (
            KNOWLEDGE_CATALOG_DATA_PRODUCTS_MCP_TOOLS
            if target_url.rstrip("/").endswith("/data-products")
            else KNOWLEDGE_CATALOG_MCP_TOOLS
        )

    try:
        return _build_streamable_mcp_toolset(
            mcp_url=target_url,
            headers=headers,
            tool_filter=allowed,
        )
    except Exception as exc:
        logger.debug("Knowledge Catalog MCP toolset initialization skipped: %s", exc)
        return None


def build_data_lineage_mcp_toolset(cfg: Settings = settings) -> Optional[Any]:
    """Build the Google Cloud Data Lineage Remote MCP toolset (`https://datalineage.googleapis.com/mcp`)."""
    if not cfg.enable_data_lineage_mcp:
        return None

    token = _get_adc_bearer_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Goog-User-Project": cfg.effective_data_project_id,
    }
    try:
        return _build_streamable_mcp_toolset(
            mcp_url=cfg.data_lineage_mcp_url,
            headers=headers,
            tool_filter=["search_lineage"],
        )
    except Exception as exc:
        logger.debug("Data Lineage MCP toolset initialization skipped: %s", exc)
        return None


def load_mcp_toolbox_tools(cfg: Settings = settings) -> list[Any]:
    """Load all enabled MCP toolsets (Looker MCP, Knowledge Catalog MCP, Data Lineage MCP, and Toolbox)."""
    loaded_tools: list[Any] = []

    if cfg.enable_mcp_toolbox:
        try:
            from google.adk.tools.toolbox_toolset import ToolboxToolset

            loaded_tools.append(ToolboxToolset(server_url=cfg.mcp_toolbox_url))
        except Exception:
            pass

    looker_mcp = build_looker_mcp_toolset(cfg)
    if looker_mcp is not None:
        loaded_tools.append(looker_mcp)

    kc_mcp = build_knowledge_catalog_mcp_toolset(cfg)
    if kc_mcp is not None:
        loaded_tools.append(kc_mcp)

    lineage_mcp = build_data_lineage_mcp_toolset(cfg)
    if lineage_mcp is not None:
        loaded_tools.append(lineage_mcp)

    return loaded_tools
