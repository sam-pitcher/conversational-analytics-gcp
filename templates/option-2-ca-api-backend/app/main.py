"""FastAPI Application for Option 2: Google Cloud & Native Looker Conversational Analytics API Backend."""

from __future__ import annotations

from typing import Any, Literal, Optional
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agent_manager import (
    create_or_update_data_agent,
    delete_cloud_data_agent,
    get_cloud_data_agent,
    grant_data_agent_iam_role,
    list_cloud_data_agents,
)
from app.config import settings
from app.core.cache import metadata_cache
from app.db_query import query_cloud_database
from app.looker_native_ca import looker_native_client
from app.memory import memory_manager
from app.observability.telemetry import (
    ObservabilityMiddleware,
    configure_structured_logging,
    init_tracing,
    metrics_collector,
)
from app.security.middleware import (
    PromptSecurityViolationError,
    SecurityAndRateLimitMiddleware,
    screen_prompt_with_model_armor,
)
from app.streaming import stream_chat_sse, stream_looker_native_chat_sse

configure_structured_logging(
    project_id=settings.gcp_project_id,
    json_logs=settings.enable_structured_json_logs,
)
init_tracing(
    service_name="ca-api-option2-backend",
    project_id=settings.gcp_project_id,
    central_trace_project_id=settings.central_trace_project_id,
)

app = FastAPI(
    title="GCP & Looker Conversational Analytics API Backend (Option 2)",
    version="0.2.0",
    description=(
        "Production reference backend for Option 2 supporting both "
        "Google Cloud Conversational Analytics API (geminidataanalytics.googleapis.com) "
        "and Native Looker 4.0 ConversationalAnalytics REST API (/api/4.0/...). "
        "Knowledge Catalog metadata, Data Insights, and Context Sets are resolved "
        "automatically in the background by the managed chat/queryData endpoints."
    ),
)

app.add_middleware(ObservabilityMiddleware)
app.add_middleware(SecurityAndRateLimitMiddleware)


class ProvisionAgentRequest(BaseModel):
    agent_id: str = Field(default=settings.ca_data_agent_id)
    display_name: str = Field(default="Enterprise Sales Analytics Agent")
    description: str = Field(
        default="Answers revenue, order, and product questions over BigQuery / Looker."
    )
    system_instruction_yaml: str = Field(
        default=(
            "role: You are an enterprise analytics assistant.\n"
            "guidelines:\n"
            "  - Always exclude Cancelled and Returned orders when calculating revenue.\n"
        )
    )
    example_queries: list[tuple[str, str]] = Field(default_factory=list)
    publish_to_prod: bool = False


class ShareAgentRequest(BaseModel):
    member: str = Field(
        ..., description="IAM principal, e.g. 'user:analyst@example.com'"
    )
    role: str = Field(default="roles/geminidataanalytics.dataAgentUser")


class CreateConversationRequestModel(BaseModel):
    conversation_id: Optional[str] = None
    agent_id: Optional[str] = None


class ChatStreamRequest(BaseModel):
    """User chat request payload.

    Infrastructure, data source (`CA_DATASOURCE_TYPE`, `LOOKER_CA_ENGINE`), memory mode
    (`CA_DEFAULT_MODE`), and system instructions (`CA_SYSTEM_INSTRUCTION`) are configured
    server-side via `.env` (or on the provisioned DataAgent) rather than passed by clients.
    Per-user credentials are passed strictly via HTTP headers (`Authorization`, `X-Looker-Token`).
    """

    question: str = Field(..., min_length=1, description="Natural language question")
    conversation_id: str = Field(
        ...,
        min_length=1,
        description=(
            "CA API Conversation ID (`projects/*/locations/global/conversations/{conversation_id}` "
            "or Looker `/api/4.0/conversations/{conversation_id}`)"
        ),
    )
    agent_id: Optional[str] = Field(
        default=None,
        description="Optional DataAgent ID if the portal exposes multiple agents (defaults to CA_DATA_AGENT_ID in .env).",
    )
    thinking_mode: Optional[Literal["UNSPECIFIED", "FAST", "THINKING"]] = Field(
        default=None,
        description="Optional UI toggle for 'FAST' vs 'THINKING' mode (defaults to CA_THINKING_MODE in .env).",
    )


class DatabaseQueryRequest(BaseModel):
    """Operational database (`queryData`) request payload.

    Security guardrails (`DB_PARAMETERIZED_SECURE_VIEWS_ONLY`) are enforced server-side via `.env`.
    """

    prompt: str = Field(..., min_length=1)
    datasource_references: dict[str, Any]



# Models for Native Looker 4.0 ConversationalAnalytics API
class LookerNativeCreateAgentRequest(BaseModel):
    name: str
    description: str
    sources: list[dict[str, str]] = Field(
        ..., description="List of {'model': '...', 'explore': '...'} dicts"
    )
    instructions: str = ""
    code_interpreter: bool = False
    golden_query_ids: Optional[list[int]] = None
    category: str = "conversation"
    workflow_params: Optional[dict[str, Any]] = None


class LookerNativeGoldenQueryRequest(BaseModel):
    questions: list[str]
    answer_explore_url: str
    is_active: bool = True


class LookerNativeCreateConversationRequest(BaseModel):
    name: str
    agent_id: Optional[str] = None
    sources: Optional[list[dict[str, str]]] = None
    category: str = "conversation"


class LookerNativeChatRequest(BaseModel):
    conversation_id: str
    user_message: str


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    """Liveness and configuration health check."""
    return {
        "status": "ok",
        "project": settings.gcp_project_id,
        "location": settings.gcp_location,
        "default_mode": settings.ca_default_mode,
        "datasource_type": settings.ca_datasource_type,
        "looker_ca_engine": settings.looker_ca_engine,
    }


@app.get("/metrics")
async def runtime_metrics() -> dict[str, Any]:
    """Observability endpoint returning P50/P95 route latencies and metadata cache hit rates."""
    return {
        "http": metrics_collector.snapshot(),
        "metadata_cache": metadata_cache.stats(),
    }


# ---------------------------------------------------------------------------
# Surface A: Google Cloud Conversational Analytics API (geminidataanalytics)
# ---------------------------------------------------------------------------


@app.get("/v1/agents")
async def list_agents(accessible_only: bool = True) -> dict[str, Any]:
    """List cloud-persisted DataAgents in the project."""
    try:
        agents = list_cloud_data_agents(accessible_only=accessible_only)
        return {"agents": agents, "count": len(agents)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/agents/{agent_id}")
async def get_agent_endpoint(agent_id: str) -> dict[str, str]:
    """Fetch a cloud-persisted DataAgent by ID."""
    try:
        agent = get_cloud_data_agent(agent_id=agent_id)
        return {
            "name": agent.name,
            "display_name": agent.display_name,
            "description": agent.description,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/agents")
async def upsert_agent(req: ProvisionAgentRequest) -> dict[str, str]:
    """Create or update a cloud-persisted DataAgent with staging/published context."""
    try:
        agent = create_or_update_data_agent(
            agent_id=req.agent_id,
            display_name=req.display_name,
            description=req.description,
            system_instruction_yaml=req.system_instruction_yaml,
            example_queries=req.example_queries,
            publish_to_prod=req.publish_to_prod,
        )
        return {"name": agent.name, "display_name": agent.display_name}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/v1/agents/{agent_id}")
async def delete_agent_endpoint(agent_id: str) -> dict[str, str]:
    """Soft-delete a cloud-persisted DataAgent (30-day retention)."""
    try:
        delete_cloud_data_agent(agent_id=agent_id)
        return {"deleted": agent_id}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/agents/{agent_id}/share")
async def share_agent(agent_id: str, req: ShareAgentRequest) -> dict[str, Any]:
    """Grant an IAM role on a DataAgent using read-modify-write IAM policy update."""
    try:
        policy = grant_data_agent_iam_role(
            agent_id=agent_id,
            member=req.member,
            role=req.role,
        )
        return {
            "agent_id": agent_id,
            "bindings": [
                {"role": b.role, "members": list(b.members)} for b in policy.bindings
            ],
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/conversations")
async def create_conversation(
    req: CreateConversationRequestModel,
    authorization: Optional[str] = Header(default=None),
) -> dict[str, str]:
    """Create a stateful Conversation thread in `locations/global`."""
    try:
        conv = memory_manager.create_cloud_conversation(
            conversation_id=req.conversation_id,
            agent_id=req.agent_id,
            user_google_access_token=authorization,
        )
        return {"name": conv.name}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/conversations/{conversation_id}/messages")
async def list_conversation_messages_endpoint(
    conversation_id: str,
    authorization: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    """List persisted turns from a stateful Conversation in `locations/global`."""
    try:
        msgs = memory_manager.list_cloud_conversation_messages(
            conversation_id=conversation_id,
            user_google_access_token=authorization,
        )
        return {"conversation_id": conversation_id, "message_count": len(msgs)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/v1/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    authorization: Optional[str] = Header(default=None),
) -> dict[str, str]:
    """Delete a cloud-persisted Conversation thread (GDPR / retention management)."""
    try:
        memory_manager.delete_cloud_conversation(
            conversation_id=conversation_id,
            user_google_access_token=authorization,
        )
        return {"deleted": conversation_id}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/chat/stream")
async def chat_stream(
    req: ChatStreamRequest,
    authorization: Optional[str] = Header(default=None),
    x_looker_token: Optional[str] = Header(default=None),
) -> StreamingResponse:
    """Stream Conversational Analytics API responses as Server-Sent Events (SSE).

    When `datasource_type == 'looker'`, routes to either:
    - `gcp_ca_api`: Google Cloud `geminidataanalytics.googleapis.com` with `LookerExploreReference`
    - `looker_api`: Native Looker 4.0 `/api/4.0/conversational_analytics/chat`
    """
    try:
        screen_prompt_with_model_armor(
            user_prompt=req.question,
            user_google_access_token=authorization,
        )
    except PromptSecurityViolationError as sec_exc:
        raise HTTPException(status_code=400, detail=str(sec_exc)) from sec_exc

    sse_headers = {
        "Cache-Control": "no-cache, no-transform",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    }

    # Engine 2: Native Looker 4.0 Conversational Analytics API (/api/4.0/conversational_analytics/chat)
    if (
        settings.ca_datasource_type == "looker"
        and settings.looker_ca_engine == "looker_api"
    ):
        return StreamingResponse(
            stream_looker_native_chat_sse(
                conversation_id=req.conversation_id,
                question=req.question,
                agent_id=req.agent_id,
                looker_user_access_token=x_looker_token,
            ),
            media_type="text/event-stream",
            headers=sse_headers,
        )

    # Engine 1: Google Cloud Conversational Analytics API (geminidataanalytics.googleapis.com)
    chat_request = memory_manager.build_chat_request(
        question=req.question,
        conversation_id=req.conversation_id,
        agent_id=req.agent_id,
        thinking_mode=req.thinking_mode,
        looker_user_access_token=x_looker_token,
    )
    return StreamingResponse(
        stream_chat_sse(
            chat_request=chat_request,
            conversation_id=req.conversation_id,
            question=req.question,
            is_stateless=(settings.ca_default_mode != "stateful"),
            user_google_access_token=authorization,
        ),
        media_type="text/event-stream",
        headers=sse_headers,
    )


@app.post("/v1/chat")
async def chat_sync(
    req: ChatStreamRequest,
    authorization: Optional[str] = Header(default=None),
    x_looker_token: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    """Non-streaming chat endpoint returning an aggregated JSON payload (`thoughts`, `sql_queries`, `data_results`, `charts`, `final_response`)."""
    try:
        screen_prompt_with_model_armor(
            user_prompt=req.question,
            user_google_access_token=authorization,
        )
    except PromptSecurityViolationError as sec_exc:
        raise HTTPException(status_code=400, detail=str(sec_exc)) from sec_exc

    if (
        settings.ca_datasource_type == "looker"
        and settings.looker_ca_engine == "looker_api"
    ):
        raw_stream = stream_looker_native_chat_sse(
            conversation_id=req.conversation_id,
            question=req.question,
            agent_id=req.agent_id,
            looker_user_access_token=x_looker_token,
        )
    else:
        chat_request = memory_manager.build_chat_request(
            question=req.question,
            conversation_id=req.conversation_id,
            agent_id=req.agent_id,
            thinking_mode=req.thinking_mode,
            looker_user_access_token=x_looker_token,
        )
        raw_stream = stream_chat_sse(
            chat_request=chat_request,
            conversation_id=req.conversation_id,
            question=req.question,
            is_stateless=(settings.ca_default_mode != "stateful"),
            user_google_access_token=authorization,
        )

    import json as _json

    thoughts: list[str] = []
    sql_queries: list[str] = []
    data_results: list[dict[str, Any]] = []
    charts: list[dict[str, Any]] = []
    final_chunks: list[str] = []

    async for sse_frame in raw_stream:
        lines = [ln for ln in sse_frame.strip().splitlines() if ln]
        ev_type = ""
        ev_data: dict[str, Any] = {}
        for ln in lines:
            if ln.startswith("event: "):
                ev_type = ln[len("event: ") :].strip()
            elif ln.startswith("data: "):
                try:
                    ev_data = _json.loads(ln[len("data: ") :])
                except Exception:
                    ev_data = {}
        if ev_type == "thought" and ev_data.get("text"):
            thoughts.append(ev_data["text"])
        elif ev_type == "generated_sql" and ev_data.get("sql"):
            sql_queries.append(ev_data["sql"])
        elif ev_type == "data_result":
            data_results.append(ev_data)
        elif ev_type == "chart_result":
            charts.append(ev_data)
        elif ev_type == "final_response" and ev_data.get("text"):
            final_chunks.append(ev_data["text"])
        elif ev_type == "error":
            raise HTTPException(status_code=500, detail=ev_data.get("message", "CA API error"))

    return {
        "conversation_id": req.conversation_id,
        "thoughts": thoughts,
        "generated_sql": sql_queries,
        "data_results": data_results,
        "charts": charts,
        "final_response": "\n".join(final_chunks),
    }


@app.post("/v1/db/query-data")
async def db_query_data(
    req: DatabaseQueryRequest,
    authorization: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    """Execute parameterized natural-language-to-SQL against AlloyDB, Spanner, or Cloud SQL."""
    try:
        screen_prompt_with_model_armor(
            user_prompt=req.prompt,
            user_google_access_token=authorization,
        )
        return await query_cloud_database(
            prompt=req.prompt,
            datasource_references=req.datasource_references,
            parameterized_secure_views_only=settings.db_parameterized_secure_views_only,
            user_google_access_token=authorization,
        )
    except PromptSecurityViolationError as sec_exc:
        raise HTTPException(status_code=400, detail=str(sec_exc)) from sec_exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Surface B: Native Looker 4.0 ConversationalAnalytics REST API (/api/4.0/*)
# ---------------------------------------------------------------------------


@app.get("/v1/looker-native/agents/search")
async def looker_search_agents(
    name: Optional[str] = None,
    category: Optional[str] = None,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """GET /api/4.0/agents/search — Search Looker-native Agents."""
    try:
        return await looker_native_client.search_agents(
            name=name, category=category, looker_access_token=x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/looker-native/agents")
async def looker_create_agent(
    req: LookerNativeCreateAgentRequest,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """POST /api/4.0/agents — Create a Looker-native Agent with Code Interpreter & Golden Queries."""
    try:
        return await looker_native_client.create_agent(
            name=req.name,
            description=req.description,
            sources=req.sources,
            instructions=req.instructions,
            code_interpreter=req.code_interpreter,
            golden_query_ids=req.golden_query_ids,
            category=req.category,
            workflow_params=req.workflow_params,
            looker_access_token=x_looker_token,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/looker-native/agents/{agent_id}")
async def looker_get_agent(
    agent_id: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """GET /api/4.0/agents/{agent_id} — Fetch Looker-native Agent."""
    try:
        return await looker_native_client.get_agent(agent_id, x_looker_token)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.patch("/v1/looker-native/agents/{agent_id}")
async def looker_update_agent(
    agent_id: str,
    updates: dict[str, Any],
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """PATCH /api/4.0/agents/{agent_id} — Update Looker-native Agent."""
    try:
        return await looker_native_client.update_agent(
            agent_id, updates, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/v1/looker-native/agents")
async def looker_delete_agents(
    ids: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """DELETE /api/4.0/agents?ids=... — Delete Looker-native Agent(s)."""
    try:
        return await looker_native_client.delete_agent(ids, x_looker_token)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/looker-native/agents/{agent_id}/lookml")
async def looker_get_agent_lookml(
    agent_id: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """GET /api/4.0/agents/lookml/{agent_id} — Export LookML of a User-Defined (UDD) Looker Agent."""
    try:
        return await looker_native_client.get_agent_lookml(agent_id, x_looker_token)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/looker-native/golden-queries/search")
async def looker_search_golden_queries(
    question: Optional[str] = None,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """GET /api/4.0/golden_queries/search — Search Looker Golden Queries."""
    try:
        return await looker_native_client.search_golden_queries(
            question=question, looker_access_token=x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/looker-native/golden-queries")
async def looker_create_golden_query(
    req: LookerNativeGoldenQueryRequest,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """POST /api/4.0/golden_queries — Create a Looker Golden Query backed by an Explore URL."""
    try:
        return await looker_native_client.create_golden_query(
            questions=req.questions,
            answer_explore_url=req.answer_explore_url,
            is_active=req.is_active,
            looker_access_token=x_looker_token,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/looker-native/golden-queries/{golden_query_id}")
async def looker_get_golden_query(
    golden_query_id: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """GET /api/4.0/golden_queries/{golden_query_id}."""
    try:
        return await looker_native_client.get_golden_query(
            golden_query_id, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.patch("/v1/looker-native/golden-queries/{golden_query_id}")
async def looker_update_golden_query(
    golden_query_id: str,
    updates: dict[str, Any],
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """PATCH /api/4.0/golden_queries/{golden_query_id}."""
    try:
        return await looker_native_client.update_golden_query(
            golden_query_id, updates, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/v1/looker-native/golden-queries")
async def looker_delete_golden_queries(
    ids: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """DELETE /api/4.0/golden_queries?ids=..."""
    try:
        return await looker_native_client.delete_golden_query(ids, x_looker_token)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/looker-native/conversations/search")
async def looker_search_conversations(
    agent_id: Optional[str] = None,
    category: Optional[str] = None,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """GET /api/4.0/conversations/search — Search Looker-native Conversations."""
    try:
        return await looker_native_client.search_conversations(
            agent_id=agent_id, category=category, looker_access_token=x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/looker-native/conversations")
async def looker_create_conversation(
    req: LookerNativeCreateConversationRequest,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """POST /api/4.0/conversations — Create a Looker-native Conversation."""
    try:
        return await looker_native_client.create_conversation(
            name=req.name,
            agent_id=req.agent_id,
            sources=req.sources,
            category=req.category,
            looker_access_token=x_looker_token,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/looker-native/conversations/{conversation_id}")
async def looker_get_conversation(
    conversation_id: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """GET /api/4.0/conversations/{conversation_id}."""
    try:
        return await looker_native_client.get_conversation(
            conversation_id, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.patch("/v1/looker-native/conversations/{conversation_id}")
async def looker_update_conversation(
    conversation_id: str,
    updates: dict[str, Any],
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """PATCH /api/4.0/conversations/{conversation_id}."""
    try:
        return await looker_native_client.update_conversation(
            conversation_id, updates, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/v1/looker-native/conversations")
async def looker_delete_conversations(
    ids: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """DELETE /api/4.0/conversations?ids=..."""
    try:
        return await looker_native_client.delete_conversation(ids, x_looker_token)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/looker-native/conversations/{conversation_id}/messages")
async def looker_list_conversation_messages(
    conversation_id: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """GET /api/4.0/conversations/{conversation_id}/messages — Get all messages in a Looker conversation."""
    try:
        return await looker_native_client.all_conversation_messages(
            conversation_id, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/looker-native/conversations/{conversation_id}/messages")
async def looker_create_conversation_message(
    conversation_id: str,
    body: dict[str, Any],
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """POST /api/4.0/conversations/{conversation_id}/messages."""
    try:
        return await looker_native_client.create_conversation_message(
            conversation_id, body, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/looker-native/conversations/{conversation_id}/messages/{message_id}")
async def looker_get_conversation_message(
    conversation_id: str,
    message_id: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """GET /api/4.0/conversations/{conversation_id}/messages/{message_id}."""
    try:
        return await looker_native_client.get_conversation_message(
            conversation_id, message_id, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.patch("/v1/looker-native/conversations/{conversation_id}/messages/{message_id}")
async def looker_update_conversation_message(
    conversation_id: str,
    message_id: str,
    updates: dict[str, Any],
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """PATCH /api/4.0/conversations/{conversation_id}/messages/{message_id}."""
    try:
        return await looker_native_client.update_conversation_message(
            conversation_id, message_id, updates, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.delete("/v1/looker-native/conversations/{conversation_id}/messages/{message_id}")
async def looker_delete_conversation_message(
    conversation_id: str,
    message_id: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """DELETE /api/4.0/conversations/{conversation_id}/messages/{message_id}."""
    try:
        return await looker_native_client.delete_conversation_message(
            conversation_id, message_id, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get(
    "/v1/looker-native/conversations/{conversation_id}/messages/{user_message_id}/responses"
)
async def looker_get_message_responses(
    conversation_id: str,
    user_message_id: str,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """GET /api/4.0/conversations/{conversation_id}/messages/{user_message_id}/responses."""
    try:
        return await looker_native_client.get_conversation_message_responses(
            conversation_id, user_message_id, x_looker_token
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/looker-native/chat")
async def looker_native_chat(
    req: LookerNativeChatRequest,
    x_looker_token: Optional[str] = Header(default=None),
) -> Any:
    """POST /api/4.0/conversational_analytics/chat — Execute a chat turn via Looker's native engine."""
    try:
        return await looker_native_client.conversational_analytics_chat(
            conversation_id=req.conversation_id,
            user_message=req.user_message,
            looker_access_token=x_looker_token,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Telemetry, LookML Gap Logging & Gemini Evaluation Suite
# ---------------------------------------------------------------------------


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
