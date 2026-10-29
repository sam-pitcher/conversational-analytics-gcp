"""FastAPI SSE & REST Application for Option 3: Custom Conversational Analytics Agent Backend."""

from __future__ import annotations

import json
from typing import Any, AsyncIterator, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from google.adk.runners import Runner
from google.genai import types as genai_types
from pydantic import BaseModel, Field

from app.agents.a2a_subagent import get_a2a_agent_card
from app.agents.root_agent import build_root_agent, list_attested_computations
from app.config import settings
from app.core.cache import knowledge_catalog_cache
from app.guardrails.attestation import (
    SqlGuardrailViolationError,
    attest_sql_equivalence,
    verify_sql_is_readonly,
)
from app.memory.session_and_memory_bank import (
    APP_NAME,
    build_memory_service,
    build_session_service,
    format_scoped_state_keys,
)
from app.observability.telemetry import (
    ObservabilityMiddleware,
    build_adk_observability_plugins,
    configure_structured_logging,
    init_tracing,
    metrics_collector,
)
from app.security.middleware import (
    PromptSecurityViolationError,
    SecurityAndRateLimitMiddleware,
    screen_prompt_with_model_armor,
)

configure_structured_logging(
    project_id=settings.gcp_project_id,
    json_logs=settings.enable_structured_json_logs,
)
init_tracing(
    service_name="conversational-analytics-option3",
    platform_project_id=settings.gcp_project_id,
    central_trace_project_id=settings.central_trace_project_id,
)

app = FastAPI(
    title="GCP Custom Conversational Analytics Agent Backend (Option 3)",
    version="0.2.0",
    description=(
        "Production reference backend for Option 3 combining Google ADK, "
        "Vertex AI Agent Engine, Firestore KNN Vector Memory / Memory Bank, "
        "Knowledge Catalog MCP, Looker MCP, BigQuery SQL, Configurable Domain Skills, "
        "A2A protocol, and OKF Attested Computations."
    ),
)

app.add_middleware(ObservabilityMiddleware)
app.add_middleware(SecurityAndRateLimitMiddleware)

session_service = build_session_service(settings)
memory_service = build_memory_service(settings)
root_agent = build_root_agent(settings)
adk_plugins = build_adk_observability_plugins(settings)
try:
    runner = Runner(
        app_name=APP_NAME,
        agent=root_agent,
        session_service=session_service,
        memory_service=memory_service,
        plugins=adk_plugins,
    )
except TypeError:
    runner = Runner(
        app_name=APP_NAME,
        agent=root_agent,
        session_service=session_service,
        memory_service=memory_service,
    )


class CreateSessionRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    session_id: Optional[str] = None
    user_preferences: dict[str, Any] = Field(default_factory=dict)


class AgentStreamRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    session_id: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)


class SqlVerifyRequest(BaseModel):
    candidate_sql: str
    golden_sql: Optional[str] = None


@app.get("/healthz")
async def healthz() -> dict[str, Any]:
    """Liveness and capability check."""
    return {
        "status": "ok",
        "project": settings.gcp_project_id,
        "location": settings.gcp_location,
        "model": settings.gemini_model,
        "vertex_memory_bank_enabled": settings.enable_vertex_memory_bank,
        "mcp_toolbox_enabled": settings.enable_mcp_toolbox,
        "knowledge_catalog_mcp_enabled": settings.enable_knowledge_catalog_mcp,
        "data_lineage_mcp_enabled": settings.enable_data_lineage_mcp,
        "attested_computations_loaded": len(list_attested_computations()),
    }


@app.get("/metrics")
async def runtime_metrics() -> dict[str, Any]:
    """Observability endpoint returning P50/P95 route latencies and Knowledge Catalog cache hit rates."""
    return {
        "http": metrics_collector.snapshot(),
        "knowledge_catalog_cache": knowledge_catalog_cache.stats(),
    }


@app.get("/v1/attestation/computations")
async def get_computations() -> dict[str, Any]:
    """Return all human-verified OKF Attested Computations loaded from the bundle."""
    return {"computations": list_attested_computations()}


@app.post("/v1/attestation/verify")
async def verify_sql_endpoint(req: SqlVerifyRequest) -> dict[str, Any]:
    """Verify read-only AST compliance and optional equivalence against a golden SQL query."""
    try:
        normalized = verify_sql_is_readonly(req.candidate_sql)
        matches_golden = (
            attest_sql_equivalence(req.golden_sql, req.candidate_sql)
            if req.golden_sql
            else None
        )
        return {
            "read_only_valid": True,
            "normalized_sql": normalized,
            "matches_golden_sql": matches_golden,
        }
    except SqlGuardrailViolationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/v1/memory/sessions")
async def create_session_endpoint(req: CreateSessionRequest) -> dict[str, Any]:
    """Create an ADK session initialized with `user:` scoped state preferences."""
    initial_state = format_scoped_state_keys(user_values=req.user_preferences)
    session = await session_service.create_session(
        app_name=APP_NAME,
        user_id=req.user_id,
        session_id=req.session_id,
        state=initial_state,
    )
    return {
        "session_id": session.id,
        "user_id": session.user_id,
        "state": dict(session.state),
    }


@app.get("/v1/a2a/card")
@app.get("/.well-known/agent.json")
async def a2a_card_endpoint(agent_id: Optional[str] = None) -> dict[str, Any]:
    """Discover the A2A Agent Card for the Option 3 Custom ADK Orchestrator."""
    try:
        return get_a2a_agent_card(agent_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


async def _stream_adk_events(
    user_id: str,
    session_id: str,
    question: str,
    user_token_val: Optional[str] = None,
    looker_token_val: Optional[str] = None,
) -> AsyncIterator[str]:
    """Run the ADK Root Orchestrator and stream text, tool calls, SQL, and Vega-Lite charts as SSE."""
    from app.config import bq_user_token, current_user_id, looker_user_token

    tok_user = current_user_id.set(user_id or "anonymous")
    tok_bq = bq_user_token.set(user_token_val)
    tok_lkr = looker_user_token.set(looker_token_val)
    try:
        existing = await session_service.get_session(
            app_name=APP_NAME,
            user_id=user_id,
            session_id=session_id,
        )
        if existing is None:
            await session_service.create_session(
                app_name=APP_NAME,
                user_id=user_id,
                session_id=session_id,
            )

        content = genai_types.Content(
            role="user",
            parts=[genai_types.Part.from_text(text=question)],
        )

        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=content,
        ):
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if getattr(part, "function_call", None) and part.function_call:
                        fc_payload = json.dumps(
                            {
                                "author": event.author,
                                "tool": part.function_call.name,
                                "args": dict(part.function_call.args or {}),
                            },
                            default=str,
                        )
                        yield f"event: tool_call\ndata: {fc_payload}\n\n"
                    if getattr(part, "function_response", None) and part.function_response:
                        fr_payload = json.dumps(
                            {
                                "author": event.author,
                                "tool": part.function_response.name,
                                "response": dict(part.function_response.response or {}),
                            },
                            default=str,
                        )
                        yield f"event: tool_response\ndata: {fr_payload}\n\n"
                    if part.text:
                        payload = json.dumps(
                            {
                                "author": event.author,
                                "text": part.text,
                                "is_final": event.is_final_response(),
                            }
                        )
                        yield f"event: agent_message\ndata: {payload}\n\n"

        # Check if a specialist sub-agent stored a Vega-Lite spec or SQL in temp: state
        updated_session = await session_service.get_session(
            app_name=APP_NAME,
            user_id=user_id,
            session_id=session_id,
        )
        if updated_session:
            latest_sql = updated_session.state.get("temp:latest_sql")
            if latest_sql:
                yield f"event: generated_sql\ndata: {json.dumps({'sql': latest_sql})}\n\n"
            latest_vega = updated_session.state.get("temp:latest_vega_spec")
            if latest_vega:
                yield f"event: chart_result\ndata: {json.dumps({'vega_lite_spec': latest_vega})}\n\n"

        yield "event: done\ndata: {}\n\n"
    except Exception as exc:
        yield f"event: error\ndata: {json.dumps({'message': str(exc)})}\n\n"
    finally:
        current_user_id.reset(tok_user)
        bq_user_token.reset(tok_bq)
        looker_user_token.reset(tok_lkr)


@app.post("/v1/agent/stream")
async def stream_agent(req: AgentStreamRequest) -> StreamingResponse:
    """Stream custom multi-agent responses, SQL lineage, and Vega-Lite specs over SSE."""
    from app.config import bq_user_token, looker_user_token

    try:
        screen_prompt_with_model_armor(user_prompt=req.question)
    except PromptSecurityViolationError as sec_exc:
        raise HTTPException(status_code=400, detail=str(sec_exc)) from sec_exc

    return StreamingResponse(
        _stream_adk_events(
            user_id=req.user_id,
            session_id=req.session_id,
            question=req.question,
            user_token_val=bq_user_token.get(),
            looker_token_val=looker_user_token.get(),
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


class LookMLGapLogRequest(BaseModel):
    conversation_id: str
    agent_id: str
    query: str
    reason: Optional[str] = None
    missing_fields: Optional[str] = None
    message_id: Optional[str] = None


class EvaluateResponseRequest(BaseModel):
    question: str
    response: str
    expected_criteria: str


@app.post("/v1/logs/gap")
async def log_lookml_gap_endpoint(req: LookMLGapLogRequest) -> dict[str, str]:
    """Record a semantic/LookML modeling gap in BigQuery (`conversation_logs.lookml_gaps`)."""
    from app.bq_logger import bq_logger

    bq_logger.log_lookml_gap(
        conversation_id=req.conversation_id,
        agent_id=req.agent_id,
        query=req.query,
        reason=req.reason,
        missing_fields=req.missing_fields,
        source="manual",
        message_id=req.message_id,
    )
    return {"status": "logged"}


@app.post("/v1/tests/evaluate")
async def evaluate_response_endpoint(req: EvaluateResponseRequest) -> dict[str, Any]:
    """Evaluate an agent response against expected criteria using Gemini LLM-as-a-Judge."""
    from app.evaluator import evaluator

    return evaluator.evaluate(
        question=req.question,
        response=req.response,
        expected_criteria=req.expected_criteria,
    )


class KnowledgeCatalogLookupRequest(BaseModel):
    table_fqns: list[str] = Field(
        ...,
        description="Up to 10 BigQuery table FQNs ('project.dataset.table') to retrieve active context and join paths for.",
    )
    routine_fqns: Optional[list[str]] = None
    location: Optional[str] = None
    context_budget: Optional[int] = None
    output_format: str = "yaml"


class KnowledgeCatalogSearchRequest(BaseModel):
    query: str = Field(
        ...,
        description="Natural language query, e.g. 'Find tables with the Gross Merchandise Value term attached'",
    )
    page_size: int = 10


@app.post("/v1/knowledge-catalog/lookup-context")
async def knowledge_catalog_lookup_endpoint(
    req: KnowledgeCatalogLookupRequest,
) -> dict[str, Any]:
    """Retrieve LLM-ready active context (schemas, joins, glossaries, profiles, quality) from Knowledge Catalog."""
    from app.agents.knowledge_catalog_tools import lookup_knowledge_catalog_context

    try:
        return lookup_knowledge_catalog_context(
            table_fqns=req.table_fqns,
            routine_fqns_csv=",".join(req.routine_fqns or []),
            location=req.location or "",
            context_budget=req.context_budget or 0,
            output_format=req.output_format,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/knowledge-catalog/search-assets")
async def knowledge_catalog_search_endpoint(
    req: KnowledgeCatalogSearchRequest,
) -> dict[str, Any]:
    """Search Knowledge Catalog for certified BigQuery tables by Business Glossary term or Custom Aspect."""
    from app.agents.knowledge_catalog_tools import search_knowledge_catalog_assets

    try:
        return search_knowledge_catalog_assets(
            query=req.query,
            page_size=req.page_size,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Surface D: CADP Canonical `/chat` SSE, Two-Tier Vector Memory, ECharts & SQL
# ---------------------------------------------------------------------------


class CanonicalChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    user_id: str = Field(default="anonymous")
    session_id: str = Field(default="default-session")


class SaveMemoryFactRequest(BaseModel):
    fact: str = Field(..., min_length=1)
    scope: str = Field(default="GLOBAL")
    category: str = Field(default="preference")
    agent_id: str = Field(default="")


class EChartsGenerateRequest(BaseModel):
    title: str
    categories: list[str]
    series_name: str
    values: list[float]
    chart_type: str = "bar"
    subtitle: str = ""


class ExecuteSqlRequest(BaseModel):
    sql: str = Field(..., min_length=1)


@app.post("/chat")
async def canonical_chat_sse(req: CanonicalChatRequest) -> StreamingResponse:
    """Canonical `POST /chat` SSE endpoint (TDD §2.1.2 & §3.1) with `ContextVar` user isolation."""
    from app.config import bq_user_token, current_user_id, looker_user_token

    if req.user_id and req.user_id != "anonymous":
        current_user_id.set(req.user_id)

    try:
        screen_prompt_with_model_armor(user_prompt=req.message)
    except PromptSecurityViolationError as sec_exc:
        raise HTTPException(status_code=400, detail=str(sec_exc)) from sec_exc

    return StreamingResponse(
        _stream_adk_events(
            user_id=req.user_id,
            session_id=req.session_id,
            question=req.message,
            user_token_val=bq_user_token.get(),
            looker_token_val=looker_user_token.get(),
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.post("/v1/memory/facts")
async def save_user_memory_fact(req: SaveMemoryFactRequest) -> dict[str, Any]:
    """Save a long-term user fact in Firestore KNN Vector Memory (`users/{user_id}/memories`)."""
    from app.memory.firestore_memory import save_memory_tool

    return save_memory_tool(
        fact=req.fact,
        scope=req.scope,
        category=req.category,
        agent_id=req.agent_id,
    )


@app.get("/v1/memory/facts")
async def search_user_memory_facts(
    query: str,
    agent_id: str = "",
    limit: int = 3,
) -> dict[str, Any]:
    """Semantic KNN Cosine search over `users/{user_id}/memories` (`GLOBAL` + `AGENT_SPECIFIC`)."""
    from app.memory.firestore_memory import search_memory_tool

    return search_memory_tool(query=query, agent_id=agent_id, limit=limit)


@app.post("/v1/visualization/echarts")
async def create_echarts_spec(req: EChartsGenerateRequest) -> dict[str, Any]:
    """Generate an interactive Apache ECharts JSON configuration (TDD §4.1 & §4.3)."""
    from app.agents.specialist_agents import generate_echarts_config

    return generate_echarts_config(
        title=req.title,
        categories=req.categories,
        series_name=req.series_name,
        values=req.values,
        chart_type=req.chart_type,
        subtitle=req.subtitle,
    )


@app.get("/v1/skills")
async def list_domain_skills_endpoint() -> dict[str, Any]:
    """List all configurable domain skills (`skills/<skill-name>/SKILL.md`) available to the agent."""
    from app.agents.specialist_agents import list_domain_skills

    return {"skills": list_domain_skills()}


@app.get("/v1/skills/{skill_name}")
async def get_domain_skill(skill_name: str) -> dict[str, str]:
    """Retrieve a configurable domain skill playbook (e.g., `query-disambiguation`, `sql-analyst`, `looker-mcp-analyst`, `knowledge-catalog-mcp`, `graph-generator`)."""
    from app.agents.specialist_agents import load_domain_skill_instructions

    res = load_domain_skill_instructions(skill_name)
    if "error" in res:
        raise HTTPException(status_code=404, detail=res["error"])
    return res


@app.post("/v1/bigquery/query")
async def execute_governed_bigquery_sql(req: ExecuteSqlRequest) -> dict[str, Any]:
    """Execute read-only BigQuery SQL against Project #2 (`bq_execution_project_id`) with a 45s timeout."""
    from app.agents.knowledge_catalog_tools import run_sql_query
    from app.guardrails.attestation import SqlGuardrailViolationError

    try:
        return run_sql_query(sql=req.sql)
    except (ValueError, SqlGuardrailViolationError) as val_exc:
        raise HTTPException(status_code=400, detail=str(val_exc)) from val_exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


