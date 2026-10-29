"""Agent-to-Agent (A2A) Protocol Agent Card Descriptor for Option 3 Custom ADK Multi-Agent Backend.

Publishes the `/.well-known/agent.json` (`/v1/a2a/card`) A2A Agent Card for the
Option 3 Custom ADK Orchestrator, advertising its active `datasource_mode`,
specialist sub-agents (`looker_agent`, `query_agent`, `visualization_agent`),
Dual-MCP connections, and installed domain skills (`query-disambiguation`,
`sql-analyst`, `looker-mcp-analyst`, `knowledge-catalog-mcp`, `graph-generator`).
"""

from __future__ import annotations

from typing import Any
from app.agents.specialist_agents import list_domain_skills
from app.config import settings


def get_a2a_agent_card(agent_id: str | None = None) -> dict[str, Any]:
    """Return the A2A v1 Agent Card for the Option 3 Custom ADK Multi-Agent Orchestrator."""
    sub_agents = ["visualization_agent"]
    if settings.datasource_mode in ("looker", "hybrid"):
        sub_agents.insert(0, "looker_agent")
    if settings.datasource_mode in ("bigquery", "hybrid"):
        sub_agents.insert(0, "query_agent")

    return {
        "name": agent_id or "conversational_analytics_orchestrator",
        "protocol": "a2a/v1",
        "description": (
            "Option 3 Custom ADK Multi-Agent Conversational Analytics Orchestrator "
            "powered by Knowledge Catalog MCP, Looker MCP, BigQuery SQL, and configurable Domain Skills."
        ),
        "datasource_mode": settings.datasource_mode,
        "model": settings.gemini_model,
        "sub_agents": sub_agents,
        "skills": list_domain_skills(),
        "endpoints": {
            "chat_sse": "/chat",
            "agent_stream_sse": "/v1/agent/stream",
            "skills": "/v1/skills/{skill_name}",
        },
    }
