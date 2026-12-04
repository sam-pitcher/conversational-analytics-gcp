"""Native Looker 4.0 `ConversationalAnalytics` REST API Client (API 4.0.26.24).

Implements all 21 official Looker 4.0 `ConversationalAnalytics` endpoints documented in
`okf-bundles/conversational-analytics-gcp/option_2_ca_api/looker_native_ca_api.md`:

- Agents (6):
  - `GET    /api/4.0/agents/search` (`search_agents`)
  - `POST   /api/4.0/agents` (`create_agent`)
  - `DELETE /api/4.0/agents?id=...` (`delete_agent`)
  - `GET    /api/4.0/agents/{agent_id}` (`get_agent`)
  - `PATCH  /api/4.0/agents/{agent_id}` (`update_agent`)
  - `GET    /api/4.0/agents/lookml/{agent_id}` (`agent_lookml`)
- Golden Queries (3):
  - `POST   /api/4.0/golden_queries` (`create_golden_query`)
  - `PATCH  /api/4.0/golden_queries/{golden_query_id}` (`update_golden_query`)
  - `DELETE /api/4.0/golden_queries/{golden_query_id}` (`delete_golden_query`)
- Conversations (5):
  - `GET    /api/4.0/conversations/search` (`search_conversations`)
  - `POST   /api/4.0/conversations` (`create_conversation`)
  - `DELETE /api/4.0/conversations?id=...` (`delete_conversation`)
  - `GET    /api/4.0/conversations/{conversation_id}` (`get_conversation`)
  - `PATCH  /api/4.0/conversations/{conversation_id}` (`update_conversation`)
- Conversation Messages & Agent Responses (6):
  - `GET    /api/4.0/conversations/{conversation_id}/messages` (`all_conversation_messages`)
  - `POST   /api/4.0/conversations/{conversation_id}/messages` (`create_conversation_message`)
  - `DELETE /api/4.0/conversations/{conversation_id}/messages?id=...` (`delete_conversation_message`)
  - `GET    /api/4.0/conversations/{conversation_id}/messages/{message_id}` (`get_conversation_message`)
  - `PATCH  /api/4.0/conversations/{conversation_id}/messages/{message_id}` (`update_conversation_message`)
  - `GET    /api/4.0/conversations/{conversation_id}/messages/{user_message_id}/responses` (`get_conversation_message_responses`)
- Streaming Chat (1):
  - `POST   /api/4.0/conversational_analytics/chat` (`conversational_analytics_chat` & `stream_conversational_analytics_chat`)

Per Looker's official best practices (`ca-apis-in-looker-api-best-practices`):
1. `POST /api/4.0/conversational_analytics/chat` streams `ChatMessage` JSON objects over HTTP
   chunked transfer encoding and does NOT auto-persist conversation history.
2. Callers MUST persist both the user message and all non-error system messages via
   `POST /api/4.0/conversations/{conversation_id}/messages` (`persist_turn_messages`) after each turn.
3. Optional `thinking_mode` (`"FAST"` | `"THINKING"`) defaults to `"FAST"` when omitted.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import time
from typing import Any, AsyncIterator, Literal, Optional
from urllib.parse import quote, urlencode
import httpx

from app.config import Settings, settings


def extract_json_objects_from_buffer(buffer: str) -> tuple[list[dict[str, Any]], str]:
    """Incrementally extract complete top-level JSON objects from a streaming text buffer.

    Handles streamed JSON arrays (`[{...}, {...}]`), NDJSON (`{...}\\n{...}`), and
    pretty-printed multi-line JSON objects split across arbitrary HTTP chunk boundaries.

    Returns:
        A tuple of `(parsed_objects, remaining_unparsed_buffer)`.
    """
    objects: list[dict[str, Any]] = []
    start_idx = buffer.find("{")

    while start_idx != -1:
        brace_count = 0
        end_idx = -1
        in_string = False
        escaped = False

        for i in range(start_idx, len(buffer)):
            ch = buffer[i]
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue

            if ch == '"':
                in_string = True
            elif ch == "{":
                brace_count += 1
            elif ch == "}":
                brace_count -= 1
                if brace_count == 0:
                    end_idx = i
                    break

        if end_idx == -1:
            # Incomplete JSON object; keep from start_idx so leading '[' or ',' is discarded
            return objects, buffer[start_idx:]

        raw_obj = buffer[start_idx : end_idx + 1]
        try:
            parsed = json.loads(raw_obj)
            if isinstance(parsed, dict):
                objects.append(parsed)
        except json.JSONDecodeError:
            pass

        buffer = buffer[end_idx + 1 :]
        start_idx = buffer.find("{")

    # Discard consumed trailing brackets/commas/whitespace once no '{' remains
    return objects, ""


def build_looker_explore_url(
    looker_query: dict[str, Any],
    looker_instance_uri: Optional[str] = None,
) -> Optional[str]:
    """Construct a deep-link Looker Explore URL from a `DataQuery.looker` object."""
    if not looker_instance_uri or not isinstance(looker_query, dict):
        return None

    model = looker_query.get("model")
    explore = looker_query.get("explore") or looker_query.get("view")
    if not model or not explore:
        return None

    query_params: list[tuple[str, str]] = []
    fields = looker_query.get("fields")
    if isinstance(fields, list) and fields:
        query_params.append(("fields", ",".join(str(f) for f in fields)))

    sorts = looker_query.get("sorts")
    if isinstance(sorts, list) and sorts:
        query_params.append(("sorts", ",".join(str(s) for s in sorts)))

    pivots = looker_query.get("pivots")
    if isinstance(pivots, list) and pivots:
        query_params.append(("pivots", ",".join(str(p) for p in pivots)))

    limit = looker_query.get("limit")
    if limit is not None and str(limit) != "":
        query_params.append(("limit", str(limit)))

    base = f"{looker_instance_uri.rstrip('/')}/explore/{quote(str(model))}/{quote(str(explore))}"
    qs = urlencode(query_params)
    url = f"{base}?{qs}" if qs else base

    filters = looker_query.get("filters")
    filter_parts: list[str] = []
    if isinstance(filters, list):
        for item in filters:
            if isinstance(item, dict) and item.get("field") and item.get("value") is not None:
                filter_parts.append(
                    f"f[{item['field']}]={quote(str(item['value']), safe='')}"
                )
    elif isinstance(filters, dict):
        for field_name, expr in filters.items():
            if expr is not None:
                filter_parts.append(
                    f"f[{field_name}]={quote(str(expr), safe='')}"
                )

    if filter_parts:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}{'&'.join(filter_parts)}"

    return url


def _is_internal_sample_values_query(query_name: Optional[str]) -> bool:
    """Return True if the DataQuery is an internal Looker helper query (`_sample_values`)."""
    if not query_name:
        return False
    return str(query_name).strip().endswith("_sample_values")


class LookerNativeConversationalAnalyticsClient:
    """Async client for the Native Looker 4.0 `ConversationalAnalytics` REST API (v4.0.26.24)."""

    def __init__(self, cfg: Settings = settings) -> None:
        self.cfg = cfg
        self._resolved_conversations: dict[str, str] = {}
        self._cached_login_token: Optional[tuple[str, float]] = None

    @property
    def base_api_url(self) -> str:
        if not self.cfg.looker_instance_uri:
            raise ValueError("LOOKER_INSTANCE_URI must be configured in settings/.env")
        base = self.cfg.looker_instance_uri.rstrip("/")
        if base.endswith("/api/4.0"):
            return base
        return f"{base}/api/4.0"

    async def _resolve_auth_header(
        self,
        client: httpx.AsyncClient,
        looker_access_token: Optional[str] = None,
    ) -> str:
        """Build the Looker `Authorization` header for OAuth Bearer or API3 login tokens.

        - Per-user OAuth tokens passed via `X-Looker-Token` use `Bearer <token>` (unless an
          explicit `token ` or `Bearer ` prefix is already present).
        - Service API3 credentials (`LOOKER_CLIENT_ID`/`LOOKER_CLIENT_SECRET`) are exchanged
          via `POST /api/4.0/login`, cached until 60s before `expires_in`, and sent as `token <token>`.
        """
        if looker_access_token:
            raw = looker_access_token.strip()
            if raw.lower().startswith("bearer "):
                return f"Bearer {raw[7:].strip()}"
            if raw.lower().startswith("token "):
                return f"token {raw[6:].strip()}"
            return f"Bearer {raw}"

        now = time.monotonic()
        if self._cached_login_token is not None:
            cached_token, expires_at = self._cached_login_token
            if now < expires_at:
                return f"token {cached_token}"

        if not self.cfg.looker_client_id or not self.cfg.looker_client_secret:
            raise ValueError(
                "Provide a Looker access token (X-Looker-Token) or set LOOKER_CLIENT_ID and LOOKER_CLIENT_SECRET."
            )

        resp = await client.post(
            f"{self.base_api_url}/login",
            data={
                "client_id": self.cfg.looker_client_id,
                "client_secret": self.cfg.looker_client_secret,
            },
        )
        resp.raise_for_status()
        payload = resp.json()
        access_token = payload["access_token"]
        expires_in = float(payload.get("expires_in", 3600))
        self._cached_login_token = (access_token, now + max(expires_in - 60.0, 30.0))
        return f"token {access_token}"

    async def _request(
        self,
        method: str,
        path: str,
        looker_access_token: Optional[str] = None,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
    ) -> Any:
        """Execute an authenticated HTTP request against Looker API 4.0."""
        clean_params = (
            {k: v for k, v in params.items() if v is not None} if params else None
        )
        async with httpx.AsyncClient(timeout=self.cfg.ca_stream_timeout_seconds) as client:
            auth_header = await self._resolve_auth_header(client, looker_access_token)
            url = f"{self.base_api_url}/{path.lstrip('/')}"
            resp = await client.request(
                method=method,
                url=url,
                headers={
                    "Authorization": auth_header,
                    "Content-Type": "application/json",
                },
                params=clean_params,
                json=json_body,
            )
            resp.raise_for_status()
            if resp.status_code == 204 or not resp.content:
                return {"status": "deleted"}
            content_type = resp.headers.get("content-type", "")
            if "application/json" in content_type:
                return resp.json()
            try:
                return resp.json()
            except Exception:
                return {"lookml": resp.text}

    # -------------------------------------------------------------------------
    # 1. Agents (/api/4.0/agents) — 6 endpoints
    # -------------------------------------------------------------------------

    async def search_agents(
        self,
        id: Optional[str] = None,
        name: Optional[str] = None,
        description: Optional[str] = None,
        created_by_user_id: Optional[str] = None,
        category: Optional[str] = None,
        dashboard_id: Optional[str] = None,
        project_name: Optional[str] = None,
        primary_agent_id: Optional[str] = None,
        not_owned_by: Optional[bool] = None,
        deleted: Optional[bool] = None,
        filter_or: Optional[bool] = None,
        fields: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        sorts: Optional[str] = None,
        looker_access_token: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """GET /api/4.0/agents/search — Search Looker Agents (Explore, Dashboard, and Workflow)."""
        params = {
            "id": id,
            "name": name,
            "description": description,
            "created_by_user_id": created_by_user_id,
            "category": category,
            "dashboard_id": dashboard_id,
            "project_name": project_name,
            "primary_agent_id": primary_agent_id,
            "not_owned_by": not_owned_by,
            "deleted": deleted,
            "filter_or": filter_or,
            "fields": fields,
            "limit": limit,
            "offset": offset,
            "sorts": sorts,
        }
        return await self._request("GET", "/agents/search", looker_access_token, params=params)

    async def create_agent(
        self,
        name: str,
        description: str,
        sources: list[dict[str, str]],
        instructions: str = "",
        code_interpreter: bool = False,
        golden_query_ids: Optional[list[int]] = None,
        category: str = "conversation",
        dashboard_id: Optional[str] = None,
        project_name: Optional[str] = None,
        workflow_params: Optional[dict[str, Any]] = None,
        fields: Optional[str] = None,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """POST /api/4.0/agents — Create a Looker Native Agent (Explore or Dashboard category)."""
        body: dict[str, Any] = {
            "name": name,
            "description": description,
            "category": category,
            "code_interpreter": code_interpreter,
            "context": {"instructions": instructions},
            "sources": sources,
        }
        if golden_query_ids is not None:
            body["golden_query_ids"] = golden_query_ids
        if dashboard_id is not None:
            body["dashboard_id"] = dashboard_id
        if project_name is not None:
            body["project_name"] = project_name
        if workflow_params is not None:
            body["workflow_params"] = workflow_params
        return await self._request(
            "POST",
            "/agents",
            looker_access_token,
            params={"fields": fields},
            json_body=body,
        )

    async def get_agent(
        self,
        agent_id: str,
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> dict[str, Any]:
        """GET /api/4.0/agents/{agent_id} — Get Looker Agent by ID (includes `golden_queries[]`)."""
        return await self._request(
            "GET",
            f"/agents/{agent_id}",
            looker_access_token,
            params={"fields": fields},
        )

    async def update_agent(
        self,
        agent_id: str,
        patch_body: dict[str, Any],
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> dict[str, Any]:
        """PATCH /api/4.0/agents/{agent_id} — Partially update a Looker Agent."""
        return await self._request(
            "PATCH",
            f"/agents/{agent_id}",
            looker_access_token,
            params={"fields": fields},
            json_body=patch_body,
        )

    async def delete_agent(
        self,
        agent_ids: str,
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> dict[str, Any]:
        """DELETE /api/4.0/agents?id=... — Delete Looker Agent(s) by comma-separated `id`."""
        return await self._request(
            "DELETE",
            "/agents",
            looker_access_token,
            params={"id": agent_ids, "fields": fields},
        )

    async def get_agent_lookml(
        self,
        agent_id: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """GET /api/4.0/agents/lookml/{agent_id} — Export LookML (`AgentLookml`) of a UDD Agent."""
        return await self._request("GET", f"/agents/lookml/{agent_id}", looker_access_token)

    # -------------------------------------------------------------------------
    # 2. Golden Queries (/api/4.0/golden_queries) — 3 endpoints
    # -------------------------------------------------------------------------

    async def create_golden_query(
        self,
        questions: list[str],
        answer_explore_url: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """POST /api/4.0/golden_queries — Create a Looker Golden Query backed by a full Explore URL.

        Note: In Looker API 4.0.26.24, `is_active` is read-only and managed by Looker based
        on whether the underlying Explore remains authorized on the parent Agent (max 50 per agent).
        """
        body = {
            "questions": questions,
            "answer": answer_explore_url,
        }
        return await self._request("POST", "/golden_queries", looker_access_token, json_body=body)

    async def update_golden_query(
        self,
        golden_query_id: str | int,
        patch_body: dict[str, Any],
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """PATCH /api/4.0/golden_queries/{golden_query_id} — Update `questions` or `answer` URL."""
        return await self._request(
            "PATCH",
            f"/golden_queries/{golden_query_id}",
            looker_access_token,
            json_body=patch_body,
        )

    async def delete_golden_query(
        self,
        golden_query_id: str | int,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """DELETE /api/4.0/golden_queries/{golden_query_id} — Delete a Golden Query by ID."""
        return await self._request(
            "DELETE", f"/golden_queries/{golden_query_id}", looker_access_token
        )

    # -------------------------------------------------------------------------
    # 3. Conversations (/api/4.0/conversations) — 5 endpoints
    # -------------------------------------------------------------------------

    async def search_conversations(
        self,
        id: Optional[str] = None,
        agent_id: Optional[str] = None,
        category: Optional[str] = None,
        name: Optional[str] = None,
        deleted: Optional[bool] = None,
        filter_or: Optional[bool] = None,
        fields: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        sorts: Optional[str] = None,
        looker_access_token: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """GET /api/4.0/conversations/search — Search Looker Conversations owned by caller.

        `category` accepts `'explore'`, `'dashboard'`, or `'explore,dashboard'` (omitted returns
        Explore conversations only). `agent_id` also accepts `'null'` or `'not null'`.
        """
        params = {
            "id": id,
            "agent_id": agent_id,
            "category": category,
            "name": name,
            "deleted": deleted,
            "filter_or": filter_or,
            "fields": fields,
            "limit": limit,
            "offset": offset,
            "sorts": sorts,
        }
        return await self._request(
            "GET", "/conversations/search", looker_access_token, params=params
        )

    async def create_conversation(
        self,
        name: str,
        agent_id: Optional[str] = None,
        sources: Optional[list[dict[str, str]]] = None,
        category: Optional[str] = None,
        deleted: bool = False,
        fields: Optional[str] = None,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """POST /api/4.0/conversations — Create a Looker Conversation bound to `agent_id` or `sources`."""
        body: dict[str, Any] = {
            "name": name,
            "deleted": deleted,
        }
        if category:
            body["category"] = category
        if agent_id:
            body["agent_id"] = agent_id
        if sources:
            body["sources"] = sources
        elif not agent_id:
            body["sources"] = []
        return await self._request(
            "POST",
            "/conversations",
            looker_access_token,
            params={"fields": fields},
            json_body=body,
        )

    async def get_conversation(
        self,
        conversation_id: str,
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> dict[str, Any]:
        """GET /api/4.0/conversations/{conversation_id} — Get Looker Conversation."""
        return await self._request(
            "GET",
            f"/conversations/{conversation_id}",
            looker_access_token,
            params={"fields": fields},
        )

    async def update_conversation(
        self,
        conversation_id: str,
        patch_body: dict[str, Any],
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> dict[str, Any]:
        """PATCH /api/4.0/conversations/{conversation_id} — Update Looker Conversation."""
        return await self._request(
            "PATCH",
            f"/conversations/{conversation_id}",
            looker_access_token,
            params={"fields": fields},
            json_body=patch_body,
        )

    async def delete_conversation(
        self,
        conversation_ids: str,
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> dict[str, Any]:
        """DELETE /api/4.0/conversations?id=... — Delete Looker Conversation(s) by comma-separated `id`."""
        return await self._request(
            "DELETE",
            "/conversations",
            looker_access_token,
            params={"id": conversation_ids, "fields": fields},
        )

    # -------------------------------------------------------------------------
    # 4. Messages & Agent Responses (/api/4.0/conversations/{id}/messages) — 6 endpoints
    # -------------------------------------------------------------------------

    async def all_conversation_messages(
        self,
        conversation_id: str,
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """GET /api/4.0/conversations/{conversation_id}/messages — Get all messages in a conversation."""
        return await self._request(
            "GET",
            f"/conversations/{conversation_id}/messages",
            looker_access_token,
            params={"fields": fields},
        )

    async def create_conversation_message(
        self,
        conversation_id: str,
        messages: list[dict[str, Any]],
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> Any:
        """POST /api/4.0/conversations/{conversation_id}/messages — Persist `WriteConversationMessages`.

        Each item in `messages` requires `{"type": "user" | "system", "message": {...}}`.
        """
        return await self._request(
            "POST",
            f"/conversations/{conversation_id}/messages",
            looker_access_token,
            params={"fields": fields},
            json_body={"messages": messages},
        )

    async def get_conversation_message(
        self,
        conversation_id: str,
        message_id: str,
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> dict[str, Any]:
        """GET /api/4.0/conversations/{conversation_id}/messages/{message_id} — Get single message."""
        return await self._request(
            "GET",
            f"/conversations/{conversation_id}/messages/{message_id}",
            looker_access_token,
            params={"fields": fields},
        )

    async def update_conversation_message(
        self,
        conversation_id: str,
        message_id: str,
        message_content: Optional[dict[str, Any]] = None,
        message_type: Optional[str] = None,
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> dict[str, Any]:
        """PATCH /api/4.0/conversations/{conversation_id}/messages/{message_id} — Update message."""
        body: dict[str, Any] = {}
        if message_content is not None:
            body["message"] = message_content
        if message_type is not None:
            body["type"] = message_type
        return await self._request(
            "PATCH",
            f"/conversations/{conversation_id}/messages/{message_id}",
            looker_access_token,
            params={"fields": fields},
            json_body=body,
        )

    async def delete_conversation_message(
        self,
        conversation_id: str,
        message_ids: str,
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> dict[str, Any]:
        """DELETE /api/4.0/conversations/{conversation_id}/messages?id=... — Delete message(s)."""
        return await self._request(
            "DELETE",
            f"/conversations/{conversation_id}/messages",
            looker_access_token,
            params={"id": message_ids, "fields": fields},
        )

    async def get_conversation_message_responses(
        self,
        conversation_id: str,
        user_message_id: str,
        looker_access_token: Optional[str] = None,
        fields: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """GET /api/4.0/conversations/{conversation_id}/messages/{user_message_id}/responses."""
        return await self._request(
            "GET",
            f"/conversations/{conversation_id}/messages/{user_message_id}/responses",
            looker_access_token,
            params={"fields": fields},
        )

    # -------------------------------------------------------------------------
    # 5. Native Looker Chat & Turn Persistence (/api/4.0/conversational_analytics/chat) — 1 endpoint
    # -------------------------------------------------------------------------

    async def stream_conversational_analytics_chat(
        self,
        conversation_id: str,
        user_message: str,
        thinking_mode: Optional[Literal["FAST", "THINKING"]] = None,
        looker_access_token: Optional[str] = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """POST /api/4.0/conversational_analytics/chat — True incremental HTTP streaming.

        Yields each parsed `ChatMessage` JSON object immediately as chunks arrive from Looker's
        streaming response (supports streamed JSON arrays and NDJSON).
        """
        body: dict[str, Any] = {
            "conversation_id": conversation_id,
            "user_message": user_message,
        }
        if thinking_mode in ("FAST", "THINKING"):
            body["thinking_mode"] = thinking_mode

        async with httpx.AsyncClient(timeout=self.cfg.ca_stream_timeout_seconds) as client:
            auth_header = await self._resolve_auth_header(client, looker_access_token)
            url = f"{self.base_api_url}/conversational_analytics/chat"
            async with client.stream(
                "POST",
                url,
                headers={
                    "Authorization": auth_header,
                    "Content-Type": "application/json",
                },
                json=body,
            ) as resp:
                resp.raise_for_status()
                buffer = ""
                async for text_chunk in resp.aiter_text():
                    if not text_chunk:
                        continue
                    buffer += text_chunk
                    objs, buffer = extract_json_objects_from_buffer(buffer)
                    for obj in objs:
                        yield obj

                # Flush any final buffered object if the stream ended cleanly
                if buffer.strip():
                    objs, _ = extract_json_objects_from_buffer(buffer)
                    for obj in objs:
                        yield obj

    async def conversational_analytics_chat(
        self,
        conversation_id: str,
        user_message: str,
        thinking_mode: Optional[Literal["FAST", "THINKING"]] = None,
        persist_messages: bool = False,
        looker_access_token: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """POST /api/4.0/conversational_analytics/chat — Collect all `ChatMessage` objects for a turn.

        Set `persist_messages=True` to automatically persist the user prompt and returned system
        messages back to `POST /api/4.0/conversations/{conversation_id}/messages`.
        """
        turn_timestamp = datetime.now(timezone.utc).isoformat()
        collected: list[dict[str, Any]] = []
        async for msg in self.stream_conversational_analytics_chat(
            conversation_id=conversation_id,
            user_message=user_message,
            thinking_mode=thinking_mode,
            looker_access_token=looker_access_token,
        ):
            collected.append(msg)

        if persist_messages and collected:
            await self.persist_turn_messages(
                conversation_id=conversation_id,
                user_message=user_message,
                system_messages=collected,
                timestamp=turn_timestamp,
                looker_access_token=looker_access_token,
            )
        return collected

    async def persist_turn_messages(
        self,
        conversation_id: str,
        user_message: str,
        system_messages: list[dict[str, Any]],
        timestamp: Optional[str] = None,
        looker_access_token: Optional[str] = None,
    ) -> Any:
        """Persist a completed chat turn (`user` + `system` messages) to Looker conversation history.

        Required by Looker's official best practices because `POST /conversational_analytics/chat`
        does not auto-persist messages. Non-error `ChatMessage` objects are wrapped as
        `{"type": "system", "message": msg}`.
        """
        turn_ts = timestamp or datetime.now(timezone.utc).isoformat()
        payload_messages: list[dict[str, Any]] = [
            {
                "type": "user",
                "message": {
                    "userMessage": {"text": user_message},
                    "timestamp": turn_ts,
                },
            }
        ]
        for msg in system_messages:
            if isinstance(msg, dict) and "error" not in msg:
                payload_messages.append({"type": "system", "message": msg})

        return await self.create_conversation_message(
            conversation_id=conversation_id,
            messages=payload_messages,
            looker_access_token=looker_access_token,
        )

    async def ensure_conversation(
        self,
        conversation_id: str,
        agent_id: Optional[str] = None,
        looker_access_token: Optional[str] = None,
    ) -> str:
        """Resolve or auto-create a Looker 4.0 conversation ID."""
        if conversation_id in self._resolved_conversations:
            return self._resolved_conversations[conversation_id]

        # Check if `conversation_id` is already a valid Looker conversation ID
        try:
            existing = await self.get_conversation(conversation_id, looker_access_token)
            if isinstance(existing, dict) and existing.get("id"):
                conv_id = str(existing["id"])
                self._resolved_conversations[conversation_id] = conv_id
                return conv_id
        except Exception:
            pass

        # Otherwise create a new Looker 4.0 conversation bound to LOOKER_AGENT_ID or LOOKER_MODEL/LOOKER_EXPLORE
        target_agent_id = agent_id or self.cfg.looker_agent_id or None
        sources: list[dict[str, str]] = []
        if not target_agent_id and self.cfg.looker_model and self.cfg.looker_explore:
            explores = [e.strip() for e in self.cfg.looker_explore.split(",") if e.strip()]
            sources = [
                {"model": self.cfg.looker_model, "explore": explore_name}
                for explore_name in explores[:5]
            ]
        created = await self.create_conversation(
            name=conversation_id,
            agent_id=target_agent_id,
            sources=sources or None,
            looker_access_token=looker_access_token,
        )
        conv_id = str(created.get("id") or conversation_id)
        self._resolved_conversations[conversation_id] = conv_id
        return conv_id


def parse_looker_chat_to_sse_events(
    chat_response: Any,
    looker_instance_uri: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Normalize Looker 4.0 `/api/4.0/conversational_analytics/chat` payloads into canonical SSE events.

    Accepts either a single streamed `ChatMessage` dict or a list/wrapper of messages.
    Supports all Looker API 4.0.26.24 `SystemMessage` blocks (`text`, `schema`, `data`,
    `analysis` Python Code Interpreter, `chart`, `error`) as well as top-level stream errors.
    """
    events: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []

    if isinstance(chat_response, str):
        try:
            chat_response = json.loads(chat_response)
        except Exception:
            pass
    elif isinstance(chat_response, dict) and isinstance(chat_response.get("lookml"), str):
        try:
            chat_response = json.loads(chat_response["lookml"])
        except Exception:
            pass

    if isinstance(chat_response, list):
        items = [x for x in chat_response if isinstance(x, dict)]
    elif isinstance(chat_response, dict):
        if isinstance(chat_response.get("messages"), list):
            items = [x for x in chat_response["messages"] if isinstance(x, dict)]
        elif isinstance(chat_response.get("responses"), list):
            items = [x for x in chat_response["responses"] if isinstance(x, dict)]
        else:
            items = [chat_response]

    for item in items:
        # Handle top-level stream error frames (e.g. {"error": {"code": 500, "message": "..."}})
        if "error" in item and not (item.get("systemMessage") or item.get("system_message")):
            top_err = item["error"]
            err_msg = (
                top_err.get("message") or top_err.get("text") or str(top_err)
                if isinstance(top_err, dict)
                else str(top_err)
            )
            events.append({"event": "error", "data": {"message": err_msg}})
            continue

        sys_msg = item.get("systemMessage") or item.get("system_message")
        if isinstance(sys_msg, dict):
            # 1. Text / Reasoning (`THOUGHT`, `PROGRESS`, `FINAL_RESPONSE`)
            if isinstance(sys_msg.get("text"), dict):
                t_obj = sys_msg["text"]
                parts = t_obj.get("parts") or []
                text_str = "\n".join(str(p) for p in parts if p)
                text_type = str(t_obj.get("textType") or t_obj.get("text_type") or "").upper()
                if text_str:
                    if text_type == "THOUGHT":
                        events.append({"event": "thought", "data": {"text": text_str}})
                    elif text_type == "PROGRESS":
                        events.append({"event": "progress", "data": {"text": text_str}})
                    else:
                        events.append({"event": "final_response", "data": {"text": text_str}})

            # 2. Schema resolution (`SchemaMessage`)
            if isinstance(sys_msg.get("schema"), dict):
                s_obj = sys_msg["schema"]
                if isinstance(s_obj.get("query"), dict) and s_obj["query"].get("question"):
                    events.append(
                        {
                            "event": "thought",
                            "data": {"text": f"Resolving schema: {s_obj['query']['question']}"},
                        }
                    )
                if isinstance(s_obj.get("result"), dict):
                    raw_ds = s_obj["result"].get("datasources") or []
                    ds_names: list[str] = []
                    for ds in raw_ds:
                        if not isinstance(ds, dict):
                            continue
                        looker_ref = ds.get("lookerExploreReference") or ds.get("looker_explore_reference")
                        bq_ref = ds.get("bigqueryTableReference") or ds.get("bigquery_table_reference")
                        if isinstance(looker_ref, dict) and looker_ref.get("explore"):
                            model = looker_ref.get("lookmlModel") or looker_ref.get("lookml_model") or ""
                            ds_names.append(f"{model}.{looker_ref['explore']}" if model else str(looker_ref["explore"]))
                        elif isinstance(bq_ref, dict) and bq_ref.get("tableId"):
                            ds_names.append(str(bq_ref["tableId"]))
                    if ds_names:
                        events.append(
                            {"event": "schema_resolved", "data": {"datasources": ds_names}}
                        )

            # 3. Data query, generated SQL, Explore URL & result rows (`DataMessage`)
            if isinstance(sys_msg.get("data"), dict):
                d_obj = sys_msg["data"]
                if isinstance(d_obj.get("query"), dict):
                    q_obj = dict(d_obj["query"])
                    if not _is_internal_sample_values_query(q_obj.get("name")):
                        looker_q = q_obj.get("looker")
                        if isinstance(looker_q, dict) and looker_instance_uri:
                            explore_url = build_looker_explore_url(looker_q, looker_instance_uri)
                            if explore_url:
                                q_obj["explore_url"] = explore_url
                        events.append({"event": "data_query", "data": q_obj})
                gen_sql = d_obj.get("generatedSql") or d_obj.get("generated_sql")
                if gen_sql:
                    events.append({"event": "generated_sql", "data": {"sql": str(gen_sql)}})
                if isinstance(d_obj.get("result"), dict):
                    res = d_obj["result"]
                    rows = res.get("data") if isinstance(res.get("data"), list) else []
                    formatted = (
                        res.get("formattedData")
                        or res.get("formatted_data")
                        or []
                    )
                    events.append(
                        {
                            "event": "data_result",
                            "data": {
                                "name": res.get("name", "looker_explore_result"),
                                "row_count": len(rows),
                                "rows": rows[:100],
                                "formatted_rows": formatted[:100] if isinstance(formatted, list) else [],
                            },
                        }
                    )

            # 4. Python Code Interpreter / Advanced Analytics (`AnalysisMessage`)
            if isinstance(sys_msg.get("analysis"), dict):
                a_obj = sys_msg["analysis"]
                if isinstance(a_obj.get("query"), dict) and a_obj["query"].get("question"):
                    events.append(
                        {
                            "event": "thought",
                            "data": {"text": f"Running Python analysis: {a_obj['query']['question']}"},
                        }
                    )
                prog = a_obj.get("progressEvent") or a_obj.get("progress_event")
                if isinstance(prog, dict):
                    planner = prog.get("plannerReasoning") or prog.get("planner_reasoning")
                    if planner:
                        events.append({"event": "thought", "data": {"text": str(planner)}})
                    coder = prog.get("coderInstruction") or prog.get("coder_instruction")
                    if coder:
                        events.append({"event": "progress", "data": {"text": str(coder)}})
                    code_str = prog.get("code")
                    exec_out = prog.get("executionOutput") or prog.get("execution_output")
                    result_nl = prog.get("resultNaturalLanguage") or prog.get("result_natural_language")
                    result_csv = prog.get("resultCsvData") or prog.get("result_csv_data")
                    if any([code_str, exec_out, result_nl, result_csv]):
                        analysis_payload: dict[str, Any] = {}
                        if code_str:
                            analysis_payload["code"] = str(code_str)
                        if exec_out:
                            analysis_payload["execution_output"] = str(exec_out)
                        if result_nl:
                            analysis_payload["result_natural_language"] = str(result_nl)
                        if result_csv:
                            analysis_payload["result_csv_data"] = str(result_csv)
                        events.append({"event": "analysis", "data": analysis_payload})
                    vega_json_str = prog.get("resultVegaChartJson") or prog.get("result_vega_chart_json")
                    if vega_json_str:
                        try:
                            vega_spec = (
                                json.loads(vega_json_str)
                                if isinstance(vega_json_str, str)
                                else vega_json_str
                            )
                            events.append(
                                {"event": "chart_result", "data": {"vega_lite_spec": vega_spec}}
                            )
                        except json.JSONDecodeError:
                            pass
                    exec_err = prog.get("executionError") or prog.get("execution_error") or prog.get("error")
                    if exec_err:
                        events.append({"event": "error", "data": {"message": str(exec_err)}})

            # 5. Chart (Vega-Lite specification — `ChartMessage`)
            if isinstance(sys_msg.get("chart"), dict):
                c_obj = sys_msg["chart"]
                if isinstance(c_obj.get("query"), dict) and c_obj["query"].get("instructions"):
                    events.append(
                        {
                            "event": "thought",
                            "data": {"text": f"Generating chart: {c_obj['query']['instructions']}"},
                        }
                    )
                if isinstance(c_obj.get("result"), dict):
                    vega = (
                        c_obj["result"].get("vegaConfig")
                        or c_obj["result"].get("vega_config")
                    )
                    if vega:
                        events.append({"event": "chart_result", "data": {"vega_lite_spec": vega}})

            # 6. Error (`ErrorMessage`)
            if isinstance(sys_msg.get("error"), dict):
                err_obj = sys_msg["error"]
                err_msg = err_obj.get("text") or err_obj.get("message") or str(err_obj)
                events.append({"event": "error", "data": {"message": str(err_msg)}})
            continue

        # Fallback for flat/mocked response shapes
        msg = item.get("message") if isinstance(item.get("message"), dict) else item
        msg_type = str(item.get("type") or msg.get("type") or "").lower()

        if "thought" in msg and msg["thought"]:
            events.append({"event": "thought", "data": {"text": str(msg["thought"])}})
        elif msg_type == "thought" and msg.get("text"):
            events.append({"event": "thought", "data": {"text": str(msg["text"])}})

        if "query" in msg and isinstance(msg["query"], dict):
            events.append({"event": "data_query", "data": msg["query"]})
        if "sql" in msg and msg["sql"]:
            events.append({"event": "generated_sql", "data": {"sql": str(msg["sql"])}})
        if "data" in msg and isinstance(msg["data"], list):
            events.append(
                {
                    "event": "data_result",
                    "data": {
                        "name": msg.get("name", "looker_explore_result"),
                        "row_count": len(msg["data"]),
                        "rows": msg["data"],
                    },
                }
            )
        if "vega_config" in msg or "chart" in msg:
            spec = msg.get("vega_config") or msg.get("chart")
            events.append({"event": "chart_result", "data": {"vega_lite_spec": spec}})

        text_val = msg.get("text") or msg.get("answer") or msg.get("final_response")
        if text_val and msg_type != "thought":
            events.append({"event": "final_response", "data": {"text": str(text_val)}})

    if not events and chat_response:
        events.append({"event": "final_response", "data": {"text": str(chat_response)}})

    return events


looker_native_client = LookerNativeConversationalAnalyticsClient()
