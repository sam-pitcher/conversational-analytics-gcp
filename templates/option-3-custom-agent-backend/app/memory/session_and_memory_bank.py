"""4-Tier Enterprise Memory Architecture for Custom Conversational Analytics Agents.

Implements the memory patterns documented in `memory/agent_engine_memory_bank.md`
and `memory/memory_taxonomy.md`:
1. Tier 1 (Working / Session State): `VertexAiSessionService` or `InMemorySessionService`
   using ADK's 4 state prefixes:
   - Unprefixed (`state["active_explore"]`): Current session only
   - `user:` (`state["user:fiscal_calendar"]`): Persisted across all sessions for the user
   - `app:` (`state["app:semantic_version"]`): Shared globally across all users of the app
   - `temp:` (`state["temp:latest_vega_spec"]`): Single-invocation scratchpad (never persisted)
2. Tier 2 (Episodic Cross-Session Memory): `VertexAiMemoryBankService` paired with
   `after_agent_callback` (`persist_session_to_memory_bank`) so Gemini asynchronously
   extracts durable user facts (e.g., preferred currency, region, KPI definitions).
"""

from __future__ import annotations

from typing import Any
from google.adk.sessions import InMemorySessionService, VertexAiSessionService
from google.adk.memory import InMemoryMemoryService, VertexAiMemoryBankService

from app.config import Settings, settings

APP_NAME = "enterprise_conversational_analytics"


def build_session_service(cfg: Settings = settings) -> Any:
    """Return `VertexAiSessionService` when `agent_engine_id` is configured, else `InMemorySessionService`."""
    if cfg.enable_vertex_memory_bank and cfg.agent_engine_id:
        return VertexAiSessionService(
            project=cfg.gcp_project_id,
            location=cfg.gcp_location,
            agent_engine_id=cfg.agent_engine_id,
        )
    return InMemorySessionService()


def build_memory_service(cfg: Settings = settings) -> Any:
    """Return `VertexAiMemoryBankService` when enabled, else `InMemoryMemoryService`."""
    if cfg.enable_vertex_memory_bank and cfg.agent_engine_id:
        return VertexAiMemoryBankService(
            project=cfg.gcp_project_id,
            location=cfg.gcp_location,
            agent_engine_id=cfg.agent_engine_id,
        )
    return InMemoryMemoryService()


def format_scoped_state_keys(
    session_values: dict[str, Any] | None = None,
    user_values: dict[str, Any] | None = None,
    app_values: dict[str, Any] | None = None,
    temp_values: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build an ADK state dictionary with canonical `user:`, `app:`, and `temp:` prefixes."""
    state: dict[str, Any] = {}
    for k, v in (session_values or {}).items():
        state[k] = v
    for k, v in (user_values or {}).items():
        key = k if k.startswith("user:") else f"user:{k}"
        state[key] = v
    for k, v in (app_values or {}).items():
        key = k if k.startswith("app:") else f"app:{k}"
        state[key] = v
    for k, v in (temp_values or {}).items():
        key = k if k.startswith("temp:") else f"temp:{k}"
        state[key] = v
    return state


async def persist_session_to_memory_bank(callback_context: Any) -> None:
    """ADK `after_agent_callback` that commits the completed turn to Vertex AI Memory Bank."""
    try:
        inv_ctx = getattr(callback_context, "_invocation_context", None)
        if inv_ctx and getattr(inv_ctx, "memory_service", None) and getattr(inv_ctx, "session", None):
            await inv_ctx.memory_service.add_session_to_memory(inv_ctx.session)
    except Exception:
        # Never fail the user response if asynchronous memory extraction encounters a transient error
        pass
