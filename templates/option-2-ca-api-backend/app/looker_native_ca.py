"""Native Looker 4.0 `ConversationalAnalytics` REST API Client.

Implements all 21 Looker 4.0 `ConversationalAnalytics` endpoints documented in
`okf-bundles/conversational-analytics-gcp/option_2_ca_api/looker_native_ca_api.md`:

- Agents:
  - `GET    /api/4.0/agents/search` (`search_agents`)
  - `POST   /api/4.0/agents` (`create_agent`)
  - `DELETE /api/4.0/agents` (`delete_agent`)
  - `GET    /api/4.0/agents/{agent_id}` (`get_agent`)
  - `PATCH  /api/4.0/agents/{agent_id}` (`update_agent`)
  - `GET    /api/4.0/agents/lookml/{agent_id}` (`agent_lookml`)
- Golden Queries:
  - `POST   /api/4.0/golden_queries` (`create_golden_query`)
  - `PATCH  /api/4.0/golden_queries/{golden_query_id}` (`update_golden_query`)
  - `DELETE /api/4.0/golden_queries/{golden_query_id}` (`delete_golden_query`)
- Conversations:
  - `GET    /api/4.0/conversations/search` (`search_conversations`)
  - `POST   /api/4.0/conversations` (`create_conversation`)
  - `DELETE /api/4.0/conversations` (`delete_conversation`)
  - `GET    /api/4.0/conversations/{conversation_id}` (`get_conversation`)
  - `PATCH  /api/4.0/conversations/{conversation_id}` (`update_conversation`)
- Conversation Messages & Responses:
  - `GET    /api/4.0/conversations/{conversation_id}/messages` (`all_conversation_messages`)
  - `POST   /api/4.0/conversations/{conversation_id}/messages` (`create_conversation_message`)
  - `DELETE /api/4.0/conversations/{conversation_id}/messages` (`delete_conversation_message`)
  - `GET    /api/4.0/conversations/{conversation_id}/messages/{message_id}` (`get_conversation_message`)
  - `PATCH  /api/4.0/conversations/{conversation_id}/messages/{message_id}` (`update_conversation_message`)
  - `GET    /api/4.0/conversations/{conversation_id}/messages/{user_message_id}/responses` (`get_conversation_message_responses`)
- Chat:
  - `POST   /api/4.0/conversational_analytics/chat` (`conversational_analytics_chat`)
"""

from __future__ import annotations

import json
from typing import Any, Optional
import httpx

from app.config import Settings, settings


class LookerNativeConversationalAnalyticsClient:
    """Async client for the Native Looker 4.0 `ConversationalAnalytics` REST API."""

    def __init__(self, cfg: Settings = settings) -> None:
        self.cfg = cfg
        self._resolved_conversations: dict[str, str] = {}

    @property
    def base_api_url(self) -> str:
        if not self.cfg.looker_instance_uri:
            raise ValueError("LOOKER_INSTANCE_URI must be configured in settings/.env")
        return f"{self.cfg.looker_instance_uri.rstrip('/')}/api/4.0"

    async def _resolve_access_token(
        self,
        client: httpx.AsyncClient,
        looker_access_token: Optional[str] = None,
    ) -> str:
        """Use caller-provided Looker OAuth/Bearer token or exchange API3 credentials via `/api/4.0/login`."""
        if looker_access_token:
            token = looker_access_token.removeprefix("Bearer ").removeprefix("token ").strip()
            return token

        if not self.cfg.looker_client_id or not self.cfg.looker_client_secret:
            raise ValueError(
                "Provide a Looker access token or set LOOKER_CLIENT_ID and LOOKER_CLIENT_SECRET."
            )

        resp = await client.post(
            f"{self.base_api_url}/login",
            data={
                "client_id": self.cfg.looker_client_id,
                "client_secret": self.cfg.looker_client_secret,
            },
        )
        resp.raise_for_status()
        return resp.json()["access_token"]

    async def _request(
        self,
        method: str,
        path: str,
        looker_access_token: Optional[str] = None,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
    ) -> Any:
        """Execute an authenticated HTTP request against Looker API 4.0."""
        async with httpx.AsyncClient(timeout=self.cfg.ca_stream_timeout_seconds) as client:
            token = await self._resolve_access_token(client, looker_access_token)
            url = f"{self.base_api_url}/{path.lstrip('/')}"
            resp = await client.request(
                method=method,
                url=url,
                headers={
                    "Authorization": f"token {token}",
                    "Content-Type": "application/json",
                },
                params=params,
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
    # 1. Agents (/api/4.0/agents)
    # -------------------------------------------------------------------------

    async def search_agents(
        self,
        name: Optional[str] = None,
        category: Optional[str] = None,
        looker_access_token: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """GET /api/4.0/agents/search — Search Looker Agents."""
        params = {k: v for k, v in {"name": name, "category": category}.items() if v is not None}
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
        workflow_params: Optional[dict[str, Any]] = None,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """POST /api/4.0/agents — Create a Looker Native Agent."""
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
        if workflow_params is not None:
            body["workflow_params"] = workflow_params
        return await self._request("POST", "/agents", looker_access_token, json_body=body)

    async def get_agent(
        self,
        agent_id: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """GET /api/4.0/agents/{agent_id} — Get Looker Agent by ID."""
        return await self._request("GET", f"/agents/{agent_id}", looker_access_token)

    async def update_agent(
        self,
        agent_id: str,
        patch_body: dict[str, Any],
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """PATCH /api/4.0/agents/{agent_id} — Update Looker Agent."""
        return await self._request(
            "PATCH", f"/agents/{agent_id}", looker_access_token, json_body=patch_body
        )

    async def delete_agent(
        self,
        ids: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """DELETE /api/4.0/agents — Delete Looker Agent(s) by comma-separated IDs."""
        return await self._request(
            "DELETE", "/agents", looker_access_token, params={"ids": ids}
        )

    async def get_agent_lookml(
        self,
        agent_id: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """GET /api/4.0/agents/lookml/{agent_id} — Export LookML of a User-Defined (UDD) Agent."""
        return await self._request("GET", f"/agents/lookml/{agent_id}", looker_access_token)

    # -------------------------------------------------------------------------
    # 2. Golden Queries (/api/4.0/golden_queries)
    # -------------------------------------------------------------------------

    async def create_golden_query(
        self,
        questions: list[str],
        answer_explore_url: str,
        is_active: bool = True,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """POST /api/4.0/golden_queries — Create a Looker Golden Query backed by an Explore URL."""
        body = {
            "questions": questions,
            "answer": answer_explore_url,
            "is_active": is_active,
        }
        return await self._request("POST", "/golden_queries", looker_access_token, json_body=body)

    async def update_golden_query(
        self,
        golden_query_id: str,
        patch_body: dict[str, Any],
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """PATCH /api/4.0/golden_queries/{golden_query_id} — Update a Golden Query."""
        return await self._request(
            "PATCH",
            f"/golden_queries/{golden_query_id}",
            looker_access_token,
            json_body=patch_body,
        )

    async def delete_golden_query(
        self,
        golden_query_id: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """DELETE /api/4.0/golden_queries/{golden_query_id} — Delete a Golden Query."""
        return await self._request(
            "DELETE", f"/golden_queries/{golden_query_id}", looker_access_token
        )

    # -------------------------------------------------------------------------
    # 3. Conversations (/api/4.0/conversations)
    # -------------------------------------------------------------------------

    async def search_conversations(
        self,
        agent_id: Optional[str] = None,
        category: Optional[str] = None,
        name: Optional[str] = None,
        looker_access_token: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """GET /api/4.0/conversations/search — Search Looker Conversations."""
        params = {
            k: v
            for k, v in {"agent_id": agent_id, "category": category, "name": name}.items()
            if v is not None
        }
        return await self._request(
            "GET", "/conversations/search", looker_access_token, params=params
        )

    async def create_conversation(
        self,
        name: str,
        agent_id: Optional[str] = None,
        sources: Optional[list[dict[str, str]]] = None,
        category: str = "conversation",
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """POST /api/4.0/conversations — Create a Looker Conversation (must pass either `agent_id` or `sources`)."""
        body: dict[str, Any] = {
            "name": name,
            "category": category,
            "deleted": False,
        }
        if agent_id:
            body["agent_id"] = agent_id
        else:
            body["sources"] = sources or []
        return await self._request("POST", "/conversations", looker_access_token, json_body=body)

    async def get_conversation(
        self,
        conversation_id: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """GET /api/4.0/conversations/{conversation_id} — Get Looker Conversation."""
        return await self._request(
            "GET", f"/conversations/{conversation_id}", looker_access_token
        )

    async def update_conversation(
        self,
        conversation_id: str,
        patch_body: dict[str, Any],
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """PATCH /api/4.0/conversations/{conversation_id} — Update Looker Conversation."""
        return await self._request(
            "PATCH",
            f"/conversations/{conversation_id}",
            looker_access_token,
            json_body=patch_body,
        )

    async def delete_conversation(
        self,
        ids: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """DELETE /api/4.0/conversations — Delete Looker Conversation(s) by IDs."""
        return await self._request(
            "DELETE", "/conversations", looker_access_token, params={"ids": ids}
        )

    # -------------------------------------------------------------------------
    # 4. Messages & Agent Responses (/api/4.0/conversations/{conversation_id}/messages)
    # -------------------------------------------------------------------------

    async def all_conversation_messages(
        self,
        conversation_id: str,
        looker_access_token: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """GET /api/4.0/conversations/{conversation_id}/messages — Get all messages in a conversation."""
        return await self._request(
            "GET", f"/conversations/{conversation_id}/messages", looker_access_token
        )

    async def create_conversation_message(
        self,
        conversation_id: str,
        messages: list[Any],
        looker_access_token: Optional[str] = None,
    ) -> Any:
        """POST /api/4.0/conversations/{conversation_id}/messages — Create conversation messages."""
        return await self._request(
            "POST",
            f"/conversations/{conversation_id}/messages",
            looker_access_token,
            json_body={"messages": messages},
        )

    async def get_conversation_message(
        self,
        conversation_id: str,
        message_id: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """GET /api/4.0/conversations/{conversation_id}/messages/{message_id} — Get single message."""
        return await self._request(
            "GET",
            f"/conversations/{conversation_id}/messages/{message_id}",
            looker_access_token,
        )

    async def update_conversation_message(
        self,
        conversation_id: str,
        message_id: str,
        message_content: dict[str, Any],
        message_type: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """PATCH /api/4.0/conversations/{conversation_id}/messages/{message_id} — Update message."""
        return await self._request(
            "PATCH",
            f"/conversations/{conversation_id}/messages/{message_id}",
            looker_access_token,
            json_body={"message": message_content, "type": message_type},
        )

    async def delete_conversation_message(
        self,
        conversation_id: str,
        ids: str,
        looker_access_token: Optional[str] = None,
    ) -> dict[str, Any]:
        """DELETE /api/4.0/conversations/{conversation_id}/messages — Delete messages by IDs."""
        return await self._request(
            "DELETE",
            f"/conversations/{conversation_id}/messages",
            looker_access_token,
            params={"ids": ids},
        )

    async def get_conversation_message_responses(
        self,
        conversation_id: str,
        user_message_id: str,
        looker_access_token: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """GET /api/4.0/conversations/{conversation_id}/messages/{user_message_id}/responses."""
        return await self._request(
            "GET",
            f"/conversations/{conversation_id}/messages/{user_message_id}/responses",
            looker_access_token,
        )

    # -------------------------------------------------------------------------
    # 5. Native Looker Chat (/api/4.0/conversational_analytics/chat)
    # -------------------------------------------------------------------------

    async def conversational_analytics_chat(
        self,
        conversation_id: str,
        user_message: str,
        looker_access_token: Optional[str] = None,
    ) -> Any:
        """POST /api/4.0/conversational_analytics/chat — Execute a turn on Looker's native CA engine."""
        return await self._request(
            "POST",
            "/conversational_analytics/chat",
            looker_access_token,
            json_body={
                "conversation_id": conversation_id,
                "user_message": user_message,
            },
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
        sources = (
            [{"model": self.cfg.looker_model, "explore": self.cfg.looker_explore}]
            if (self.cfg.looker_model and self.cfg.looker_explore)
            else []
        )
        created = await self.create_conversation(
            name=conversation_id,
            agent_id=target_agent_id,
            sources=sources,
            looker_access_token=looker_access_token,
        )
        conv_id = str(created.get("id") or conversation_id)
        self._resolved_conversations[conversation_id] = conv_id
        return conv_id


def parse_looker_chat_to_sse_events(chat_response: Any) -> list[dict[str, Any]]:
    """Normalize Looker 4.0 `/api/4.0/conversational_analytics/chat` JSON into canonical SSE events."""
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
        sys_msg = item.get("systemMessage") or item.get("system_message")
        if isinstance(sys_msg, dict):
            # 1. Text / Reasoning (`THOUGHT`, `PROGRESS`, `FINAL_RESPONSE`)
            if isinstance(sys_msg.get("text"), dict):
                t_obj = sys_msg["text"]
                parts = t_obj.get("parts") or []
                text_str = "\n".join(str(p) for p in parts if p)
                text_type = str(t_obj.get("textType") or t_obj.get("text_type") or "").upper()
                if text_str:
                    if text_type in ("THOUGHT", "PROGRESS"):
                        events.append({"event": "thought", "data": {"text": text_str}})
                    else:
                        events.append({"event": "final_response", "data": {"text": text_str}})

            # 2. Schema resolution
            if isinstance(sys_msg.get("schema"), dict):
                s_obj = sys_msg["schema"]
                if isinstance(s_obj.get("query"), dict) and s_obj["query"].get("question"):
                    events.append(
                        {
                            "event": "thought",
                            "data": {"text": f"Resolving schema: {s_obj['query']['question']}"},
                        }
                    )

            # 3. Data query, generated SQL, & result rows
            if isinstance(sys_msg.get("data"), dict):
                d_obj = sys_msg["data"]
                if isinstance(d_obj.get("query"), dict):
                    events.append({"event": "data_query", "data": d_obj["query"]})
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

            # 4. Chart (Vega-Lite v5 specification)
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

            # 5. Error
            if isinstance(sys_msg.get("error"), dict):
                events.append({"event": "error", "data": sys_msg["error"]})
            continue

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
